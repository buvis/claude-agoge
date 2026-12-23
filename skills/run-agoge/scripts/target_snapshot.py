#!/usr/bin/env python3
"""Snapshot a target repo's git state, then report what changed since.

    target_snapshot.py snapshot <repo> <out.json>
    target_snapshot.py compare <repo> <before.json> [--allow <path>]...

`snapshot` records HEAD, refs, local config, worktrees, the index, dirty
tracked paths, untracked paths with fingerprints and ignored paths by name
only into <out.json>, which must lie outside <repo>. `compare` takes a fresh
snapshot and prints a JSON report of violations (head, ref, config,
worktrees, worktree-head, submodule, index, gitdir, tracked,
untracked-removed, untracked-modified, ignored-removed)
plus newly `touched` untracked paths. `--allow` exempts a repo-relative path
from tracked, untracked-removed, untracked-modified, ignored-removed and
touched only; an allowed directory (with or without a trailing slash)
exempts everything under it. Edits inside ignored files are not checked; only the removal of
an ignored file or directory is. An unreadable untracked file (mode 000, or
owned by another user) makes `snapshot` and `compare` exit 2, same as an
unreadable tracked file: untracked files are fingerprinted too, so failing
closed matches the tracked case.

Each linked worktree's HEAD and each initialized submodule's full state
(commit, refs, config, dirty tree) are checked recursively; an uninitialized
submodule (gitlink with no `.git` on disk) is unchecked, same as an unlisted
worktree outside `worktree list`.

Above 20000 ignored files, the snapshot records only the outermost ignored directories git reports,
plus the file count as `ignored_overflow`, instead of every ignored file; when the before snapshot is
over that cap, compare checks only the removal of the outermost ignored directories git reports
(`--directory`), not of single files or nested directories; when only the after snapshot is over it,
each ignored file the before snapshot listed is checked on disk.

Above 64 MiB a file is fingerprinted by its size and its first and last MiB,
so a same-size edit in the middle of such a file is not detected.

Permission bits of untracked files are not checked; only content, file type
and symlink target are. An untracked path replaced by a fifo, socket or device
reads as untracked-removed, because git does not list such files.

Exit 0 when unchanged, 1 when changed, 2 when the check cannot run (one
`target_snapshot: <reason>` line on stderr, no JSON). Any other unexpected
error also exits 2. Every git call runs with `--no-optional-locks` and nothing
is ever written inside <repo>. Every git call has a 300-second timeout; one
that runs past it also exits 2.

Every git call also refuses to run the target's own `core.fsmonitor` hook, its
`gpg.program` (and `log.showSignature`), and its `clean`/`process` filter
drivers: the drivers effective in the repo and in every initialized submodule
are discovered from git's configuration and disabled through command-scope
configuration, so the target's config can never name a program this script
runs. That is not a claim that nothing a repo configures can run (`core.pager`,
`core.hooksPath` hooks, `diff.external`, `core.alternateRefsCommand` and
credential helpers are out of scope). With a normalizing filter disabled, a file whose worktree bytes
differ from its filtered blob reads as modified, so `dirty` can list more paths
than git itself would.
"""

from __future__ import annotations

import argparse
import errno
import functools
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import sys

VERSION = 5

SAMPLE_ABOVE = 64 * 1024 * 1024

IGNORED_FILE_CAP = 20000

GIT_TIMEOUT = 300

GITDIR_UNCHECKED = frozenset(
    {
        "HEAD",
        "config",
        "index",
        "packed-refs",
        "COMMIT_EDITMSG",
        "FETCH_HEAD",
        "ORIG_HEAD",
        "MERGE_HEAD",
        "MERGE_MSG",
        "MERGE_MODE",
        "SQUASH_MSG",
        "BISECT_LOG",
        "shallow",
        "gc.log",
        "objects",
        "refs",
        "logs",
        "worktrees",
        "description",
        "branches",
        "modules",
    }
)


class Fail(Exception):
    """The check cannot run; exits 2 with a one-line reason."""


_GIT_REPO_VARS = frozenset(
    {
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_COMMON_DIR",
        "GIT_NAMESPACE",
    }
)

_GIT_CONFIG_COUNT_VARS = frozenset({"GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS"})

_GIT_CONFIG_REDIRECT_VARS = frozenset({"GIT_CONFIG"})

_GIT_CONFIG_INDEXED_PREFIXES = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")

_STATIC_OVERRIDES: tuple[tuple[str, str], ...] = (
    ("core.fsmonitor", "false"),
    ("log.showSignature", "false"),
    ("gpg.program", "false"),
    ("gpg.ssh.program", "false"),
    ("gpg.x509.program", "false"),
)

_FILTER_KEY_REGEX = r"^filter\..*\.(clean|process|required)$"

_filter_override_cache: dict[str, tuple[tuple[str, str], ...]] = {}


def _base_env() -> dict[str, str]:
    """The inherited environment with every git repo and command-scope config
    variable removed.

    `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM` and `GIT_CONFIG_NOSYSTEM` are
    deliberately kept: discovery reads through the same environment, so such a
    redirect cannot smuggle a filter past it.

    `GIT_CONFIG` is removed because it is the one redirect that is NOT
    symmetric: `git config` then reads that file alone, while `git status` keeps
    reading the repository's own config, so an inherited `GIT_CONFIG` would hide
    a filter driver from discovery and still let it run.
    """
    return {
        key: value
        for key, value in os.environ.items()
        if key not in _GIT_REPO_VARS
        and key not in _GIT_CONFIG_COUNT_VARS
        and key not in _GIT_CONFIG_REDIRECT_VARS
        and not key.startswith(_GIT_CONFIG_INDEXED_PREFIXES)
    }


def _inherited_config_pairs() -> tuple[tuple[str, str], ...]:
    """Inherited command-scope `(key, value)` pairs that are not filter keys.

    Filter keys are matched case-insensitively on the first and last
    components, the way git compares them.
    """
    try:
        count = int(os.environ.get("GIT_CONFIG_COUNT", ""))
    except ValueError:
        return ()
    pairs: list[tuple[str, str]] = []
    for index in range(max(count, 0)):
        key = os.environ.get(f"GIT_CONFIG_KEY_{index}")
        value = os.environ.get(f"GIT_CONFIG_VALUE_{index}")
        if key is None or value is None:
            continue
        parts = key.split(".")
        if len(parts) >= 3:
            folded = ".".join([parts[0].lower(), *parts[1:-1], parts[-1].lower()])
            if re.match(_FILTER_KEY_REGEX, folded):
                continue
        pairs.append((key, value))
    return tuple(pairs)


def _config_env(overrides: tuple[tuple[str, str], ...]) -> dict[str, str]:
    """`GIT_CONFIG_COUNT`/`KEY`/`VALUE` variables for one git invocation.

    Emits `_inherited_config_pairs()` first, then `overrides`, so the overrides
    sit at later indices and win. `GIT_CONFIG_COUNT` is always set, even to
    `"0"`, so an inherited count can never leak through.
    """
    pairs = _inherited_config_pairs() + overrides
    env = {"GIT_CONFIG_COUNT": str(len(pairs))}
    for index, (key, value) in enumerate(pairs):
        env[f"GIT_CONFIG_KEY_{index}"] = key
        env[f"GIT_CONFIG_VALUE_{index}"] = value
    return env


def _git_subcommand(args: tuple[str, ...]) -> str:
    """The git subcommand in `args`: the first argument that is neither an
    option nor a `-c` value; `args[0]` when none remains, `"?"` when `args`
    is empty.
    """
    if not args:
        return "?"
    i = 0
    while i < len(args):
        if args[i] == "-c":
            i += 2
            continue
        if args[i].startswith("-"):
            i += 1
            continue
        return args[i]
    return args[0]


def _run_git(
    repo: str,
    args: tuple[str, ...],
    overrides: tuple[tuple[str, str], ...],
    allow_fail: bool,
) -> subprocess.CompletedProcess:
    subcommand = _git_subcommand(args)
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(repo), *args],
            capture_output=True,
            env={**_base_env(), **_config_env(overrides)},
            timeout=GIT_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        raise Fail(f"git {subcommand} timed out after {GIT_TIMEOUT} s") from None
    if result.returncode != 0 and not allow_fail:
        reason = result.stderr.decode(errors="replace").strip().splitlines()
        detail = reason[0] if reason else f"exit {result.returncode}"
        raise Fail(f"git {subcommand} failed: {detail}")
    return result


def _own_filter_overrides(repo: str) -> list[tuple[str, str]]:
    """Config overrides that disable every filter driver `repo` itself
    declares (not its submodules').

    Discovery is one unscoped `git config --list`, so local, global, system,
    worktree, included and matching conditional-include files all count. Keys
    are matched here, not with `--get-regexp`, because git's own regexp search
    omits names that are not valid UTF-8. Names are split on NUL and stripped
    of the `filter.` prefix and the final `.<prop>` with `rsplit`, so a driver
    name containing `=`, a space or a dot survives whole. Any non-zero exit
    fails closed to `Fail`.
    """
    found = _run_git(
        repo,
        ("config", "--includes", "--null", "--name-only", "--list"),
        _STATIC_OVERRIDES,
        True,
    )
    if found.returncode != 0:
        reason = found.stderr.decode(errors="replace").strip().splitlines()
        detail = reason[0] if reason else f"exit {found.returncode}"
        raise Fail(f"git config filter discovery failed: {detail}")
    names = {
        key[len("filter.") :].rsplit(".", 1)[0]
        for key in map(os.fsdecode, found.stdout.split(b"\0"))
        if re.match(_FILTER_KEY_REGEX, key)
    }
    overrides: list[tuple[str, str]] = []
    for name in sorted(names):
        overrides.append((f"filter.{name}.clean", ""))
        overrides.append((f"filter.{name}.process", ""))
        overrides.append((f"filter.{name}.required", "false"))
    return overrides


def _submodule_filter_overrides(repo: str) -> list[tuple[str, str]]:
    """The UNION of filter overrides of every initialized submodule of `repo`,
    found recursively: a `filter.*.clean` declared only in a submodule runs
    during the PARENT's `git status` (the parent's submodule-dirtiness check
    runs status machinery inside the submodule), while the parent's own
    config discovery cannot see that key. Disabling a driver a repository
    does not declare is harmless.
    """
    overrides: list[tuple[str, str]] = []
    staged = _run_git(repo, ("ls-files", "--stage", "-z"), _STATIC_OVERRIDES, False)
    for entry in staged.stdout.split(b"\0"):
        if entry.startswith(b"160000 "):
            path = os.path.join(repo, os.fsdecode(entry.split(b"\t", 1)[1]))
            if os.path.exists(os.path.join(path, ".git")):
                overrides.extend(_filter_overrides(path))
    return overrides


def _filter_overrides(repo: str) -> tuple[tuple[str, str], ...]:
    """Config overrides that disable every filter driver effective in `repo`,
    the union of its own (`_own_filter_overrides`) and its submodules'
    (`_submodule_filter_overrides`). Results are memoized under
    `os.path.realpath(repo)`, so each repository discovers once.
    """
    cache_key = os.path.realpath(repo)
    if cache_key in _filter_override_cache:
        return _filter_override_cache[cache_key]
    overrides = _own_filter_overrides(repo) + _submodule_filter_overrides(repo)
    result = tuple(dict.fromkeys(overrides))
    _filter_override_cache[cache_key] = result
    return result


def _git(
    repo: str, *args: str, allow_fail: bool = False
) -> subprocess.CompletedProcess:
    return _run_git(repo, args, _STATIC_OVERRIDES + _filter_overrides(repo), allow_fail)


def _text(result: subprocess.CompletedProcess) -> str:
    return os.fsdecode(result.stdout).rstrip("\n")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@functools.lru_cache(maxsize=None)
def _is_symlink_escaping(repo: str, rel: str) -> bool:
    """True when `rel` itself is a symlink escaping `repo`. Memoized per
    directory, so fingerprinting many files under one directory stats each
    ancestor once per process.
    """
    check = os.path.join(repo, rel)
    if os.path.islink(check):
        real = os.path.realpath(check)
        return os.path.commonpath([real, repo]) != repo
    return False


def _external_symlink_dir(repo: str, rel_dir: str) -> bool:
    """True when `rel_dir` or one of its ancestors is a symlink escaping
    `repo`. Walks ancestors iteratively, not recursively, so a very deep path
    cannot exceed the recursion limit.
    """
    if not rel_dir:
        return False
    prefix = ""
    for part in rel_dir.split(os.sep):
        prefix = part if not prefix else os.path.join(prefix, part)
        if _is_symlink_escaping(repo, prefix):
            return True
    return False


def _fingerprint(repo: str, path: str) -> str:
    if _external_symlink_dir(repo, os.path.dirname(path)):
        return "external-symlink"
    full = os.path.join(repo, path)
    try:
        st = os.lstat(full)
    except OSError:
        return "absent"
    if stat.S_ISLNK(st.st_mode):
        return "link:" + _sha(os.fsencode(os.readlink(full)))
    if stat.S_ISDIR(st.st_mode):
        return "dir"
    if not stat.S_ISREG(st.st_mode):
        return f"special:{stat.S_IFMT(st.st_mode):o}"
    # The path can be swapped after the lstat: do not block on a fifo, do not
    # follow a symlink, and read only the file that the lstat saw.
    try:
        fd = os.open(full, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except PermissionError:
        raise Fail(f"cannot read {path}: permission denied") from None
    except OSError as exc:
        if exc.errno in (errno.ENOENT, errno.ELOOP):
            return "absent"
        raise
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(st, opened):
            return f"special:{stat.S_IFMT(opened.st_mode):o}"
        size = st.st_size
        with open(fd, "rb", closefd=False) as handle:
            if size > SAMPLE_ABOVE:
                mib = 1024 * 1024
                head = handle.read(mib)
                handle.seek(size - mib)
                tail = handle.read(mib)
                return f"sample:{size}:{_sha(head + tail)}"
            digest = hashlib.sha256()
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
            return digest.hexdigest()
    finally:
        os.close(fd)


def _resolve_repo(repo_arg: str) -> str:
    real = os.path.realpath(repo_arg)
    top = os.path.realpath(_text(_git(repo_arg, "rev-parse", "--show-toplevel")))
    if top != real:
        raise Fail(f"{repo_arg} is not the top level of a git work tree")
    return real


def _dirty(repo: str) -> dict[str, str]:
    out = _git(
        repo,
        "-c",
        "core.bigFileThreshold=1m",
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=no",
    ).stdout
    fields = out.split(b"\0")
    dirty: dict[str, str] = {}
    i = 0
    while i < len(fields) and fields[i]:
        entry = fields[i]
        xy, path = entry[:2].decode(), os.fsdecode(entry[3:])
        suffix = ""
        if "R" in xy or "C" in xy:
            i += 1
            suffix = f" from {os.fsdecode(fields[i])}"
        dirty[path] = f"{xy} {_fingerprint(repo, path)}{suffix}"
        i += 1
    return dirty


def _gitdir_files(repo: str) -> dict[str, str]:
    git_dir = _text(
        _git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    )
    files: dict[str, str] = {}
    gitdir_from_repo = os.path.relpath(os.path.realpath(git_dir), repo)
    for root, dirs, names in os.walk(git_dir):
        # os.walk (followlinks=False) lists a symlinked directory in `dirs`
        # without descending into it, so it is never fingerprinted unless
        # handled here explicitly.
        for name in [n for n in dirs if os.path.islink(os.path.join(root, n))] + names:
            path = os.path.join(root, name)
            rel = os.path.relpath(path, git_dir)
            top = rel.split(os.sep)[0]
            if top in GITDIR_UNCHECKED:
                continue
            if os.sep not in rel and rel.startswith("sharedindex."):
                continue
            try:
                files[rel] = _fingerprint(git_dir, rel)
            except Fail:
                shown = os.path.join(gitdir_from_repo, rel)
                raise Fail(f"cannot read {shown}: permission denied") from None
            except OSError as exc:
                shown = os.path.join(gitdir_from_repo, rel)
                raise Fail(f"cannot read {shown}: {exc.strerror}") from exc
    return files


def _snapshot_refs(repo: str) -> dict[str, str]:
    refs = {}
    for line in _text(
        _git(repo, "for-each-ref", "--format=%(refname)%00%(objectname)")
    ).splitlines():
        name, oid = line.split("\0")
        refs[name] = oid
    return refs


def _snapshot_worktrees(repo: str) -> tuple[list[str], dict[str, str]]:
    worktrees: list[str] = []
    worktree_heads: dict[str, str] = {}
    for line in _git(repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith(b"worktree "):
            worktrees.append(os.fsdecode(line[len(b"worktree ") :]))
        elif (
            line.startswith((b"HEAD ", b"branch ", b"detached")) and len(worktrees) > 1
        ):
            worktree_heads[worktrees[-1]] = (
                worktree_heads.get(worktrees[-1], "") + os.fsdecode(line) + "\n"
            )
    return worktrees, worktree_heads


def _snapshot_submodules(repo: str) -> dict[str, dict]:
    submodules = {}
    for entry in _git(repo, "ls-files", "--stage", "-z").stdout.split(b"\0"):
        if entry.startswith(b"160000 "):
            path = os.fsdecode(entry.split(b"\t", 1)[1])
            if os.path.exists(os.path.join(repo, path, ".git")):
                submodules[path] = take_snapshot(os.path.join(repo, path))
    return submodules


def _snapshot_untracked(repo: str) -> list[str]:
    untracked_out = _git(
        repo, "ls-files", "--others", "--exclude-standard", "-z"
    ).stdout
    return sorted(os.fsdecode(p) for p in untracked_out.split(b"\0") if p)


def _snapshot_ignored(repo: str) -> tuple[set[str], dict]:
    ignored: set[str] = set()
    overflow = 0
    for extra in ([], ["--directory"]):
        out = _git(
            repo, "ls-files", "-o", "-i", "--exclude-standard", *extra, "-z"
        ).stdout
        found = [os.fsdecode(p) for p in out.split(b"\0") if p]
        if not extra and len(found) > IGNORED_FILE_CAP:
            overflow = len(found)
            found = [p for p in found if p.endswith("/")]
        ignored.update(found)
    extras = {}
    if overflow:
        ignored = {p for p in ignored if p.endswith("/")}
        extras["ignored_overflow"] = overflow
    return ignored, extras


def take_snapshot(repo: str) -> dict:
    _is_symlink_escaping.cache_clear()
    ref = _git(repo, "symbolic-ref", "-q", "HEAD", allow_fail=True)
    if ref.returncode not in (0, 1):
        raise Fail("git symbolic-ref failed")
    head = _git(repo, "rev-parse", "--verify", "-q", "HEAD^{commit}", allow_fail=True)
    if head.returncode != 0:
        raise Fail("HEAD has no commit")
    refs = _snapshot_refs(repo)
    worktrees, worktree_heads = _snapshot_worktrees(repo)
    submodules = _snapshot_submodules(repo)
    untracked = _snapshot_untracked(repo)
    ignored, extras = _snapshot_ignored(repo)
    config = _sha(_git(repo, "config", "--local", "--list", "-z").stdout)
    index = _sha(_git(repo, "ls-files", "--stage", "-z").stdout)
    dirty = _dirty(repo)
    untracked_fingerprints = {path: _fingerprint(repo, path) for path in untracked}
    gitdir = _gitdir_files(repo)
    return {
        "version": VERSION,
        "repo": repo,
        "head": {
            "ref": _text(ref) if ref.returncode == 0 else None,
            "commit": _text(head),
        },
        "refs": refs,
        "config": config,
        "worktrees": worktrees,
        "worktree_heads": worktree_heads,
        "submodules": submodules,
        "index": index,
        "dirty": dirty,
        "untracked": untracked,
        "untracked_fingerprints": untracked_fingerprints,
        "ignored": sorted(ignored),
        "gitdir": gitdir,
        **extras,
    }


def _shell_quote(word: str) -> str:
    """shlex.quote, but surrogate-escaped bytes become a bash $'...' word."""
    try:
        word.encode("utf-8")
    except UnicodeEncodeError:
        out = "".join(
            chr(b) if 0x20 <= b < 0x7F and b not in b"'\\" else f"\\x{b:02x}"
            for b in os.fsencode(word)
        )
        return f"$'{out}'"
    return shlex.quote(word)


def _ref_violation(repo: str, name: str, before: str | None, after: str | None) -> dict:
    violation: dict = {"kind": "ref", "ref": name, "before": before, "after": after}
    reflog = None
    if after is not None:
        peeled = _git(
            repo, "rev-parse", "--verify", "-q", f"{after}^{{commit}}", allow_fail=True
        )
        if peeled.returncode == 0:
            fmt = "--format=%an <%ae>%x00%cn <%ce>%x00%cI%x00%s"
            author, committer, date, subject = _text(
                _git(repo, "log", "-1", fmt, after)
            ).split("\0")
            violation["commit"] = {
                "author": author,
                "committer": committer,
                "date": date,
                "subject": subject,
            }
        reflog = (
            _text(_git(repo, "reflog", "show", "-n1", "--format=%gn <%ge> | %gs", name))
            or None
        )
    violation["reflog"] = reflog
    if before is None:
        args = ["update-ref", "-d", name, after]
    elif after is None:
        args = ["update-ref", name, before, ""]
    else:
        args = ["update-ref", name, before, after]
    violation["restore"] = " ".join(_shell_quote(a) for a in ["git", "-C", repo, *args])
    return violation


def _allowed(path: str, allow: set[str]) -> bool:
    """True when `path` equals an allowed entry or lies under one as a whole
    path component (so "igndir" exempts "igndir/sub/g" but "ign" does not).
    """
    for entry in allow:
        entry = entry.rstrip("/")
        if path == entry or path.startswith(entry + "/"):
            return True
    return False


def _structural_violations(repo: str, before: dict, after: dict) -> list[dict]:
    """Violations from fields that have no per-path `--allow` exemption: head,
    refs, config, worktrees, worktree heads, submodules, index, gitdir.
    """
    violations: list[dict] = []
    bh, ah = before["head"], after["head"]
    if bh["ref"] != ah["ref"] or (bh["ref"] is None and bh["commit"] != ah["commit"]):
        violations.append({"kind": "head", "before": bh, "after": ah})
    for name in sorted(set(before["refs"]) | set(after["refs"])):
        old, new = before["refs"].get(name), after["refs"].get(name)
        if old != new:
            violations.append(_ref_violation(repo, name, old, new))
    if before["config"] != after["config"]:
        violations.append({"kind": "config"})
    if before["worktrees"] != after["worktrees"]:
        violations.append(
            {
                "kind": "worktrees",
                "before": before["worktrees"],
                "after": after["worktrees"],
            }
        )
    for path in sorted(set(before["worktree_heads"]) & set(after["worktree_heads"])):
        old, new = before["worktree_heads"][path], after["worktree_heads"][path]
        if old != new:
            violations.append(
                {"kind": "worktree-head", "path": path, "before": old, "after": new}
            )
    for path in sorted(set(before["submodules"]) | set(after["submodules"])):
        if before["submodules"].get(path) != after["submodules"].get(path):
            violations.append({"kind": "submodule", "path": path})
    if before["index"] != after["index"]:
        violations.append({"kind": "index"})
    for path in sorted(set(before["gitdir"]) | set(after["gitdir"])):
        old, new = before["gitdir"].get(path), after["gitdir"].get(path)
        if old != new:
            violations.append(
                {"kind": "gitdir", "path": path, "before": old, "after": new}
            )
    return violations


def _tracked_violations(before: dict, after: dict, allow: set[str]) -> list[dict]:
    violations: list[dict] = []
    for path in sorted(set(before["dirty"]) | set(after["dirty"])):
        old, new = before["dirty"].get(path), after["dirty"].get(path)
        if old != new and not _allowed(path, allow):
            violations.append(
                {"kind": "tracked", "path": path, "before": old, "after": new}
            )
    return violations


def _untracked_violations(
    before: dict, after: dict, allow: set[str]
) -> tuple[list[dict], list[str]]:
    """Violations and newly `touched` paths among untracked files."""
    violations: list[dict] = []
    current = set(after["untracked"])
    for path in sorted(set(before["untracked"]) - current):
        if not _allowed(path, allow):
            violations.append({"kind": "untracked-removed", "path": path})
    for path in sorted(set(before["untracked"]) & current):
        if not _allowed(path, allow) and (
            before["untracked_fingerprints"][path]
            != after["untracked_fingerprints"][path]
        ):
            violations.append({"kind": "untracked-modified", "path": path})
    touched = sorted(
        p for p in current - set(before["untracked"]) if not _allowed(p, allow)
    )
    return violations, touched


def _ignored_violations(
    repo: str, before: dict, after: dict, allow: set[str]
) -> list[dict]:
    """A before-recorded ignored path no longer recorded in `after` is
    reported removed, except a file path (not a directory entry) is exempt
    when `after` is over `IGNORED_FILE_CAP` and still exists on disk: in that
    case the file may simply have fallen out of the recorded listing, not
    been removed.
    """
    violations: list[dict] = []
    for path in sorted(set(before["ignored"]) - set(after["ignored"])):
        if _allowed(path, allow):
            continue
        if (
            not path.endswith("/")
            and "ignored_overflow" in after
            and os.path.lexists(os.path.join(repo, path))
        ):
            continue
        violations.append({"kind": "ignored-removed", "path": path})
    return violations


def compare(repo: str, before: dict, allow: set[str]) -> dict:
    after = take_snapshot(repo)
    untracked_violations, touched = _untracked_violations(before, after, allow)
    violations = (
        _structural_violations(repo, before, after)
        + _tracked_violations(before, after, allow)
        + untracked_violations
        + _ignored_violations(repo, before, after, allow)
    )
    status = "changed" if violations else "unchanged"
    return {"status": status, "violations": violations, "touched": touched}


_REQUIRED_FIELD_TYPES = {
    "repo": str,
    "config": str,
    "index": str,
    "head": dict,
    "refs": dict,
    "worktree_heads": dict,
    "submodules": dict,
    "dirty": dict,
    "untracked_fingerprints": dict,
    "gitdir": dict,
    "worktrees": list,
    "untracked": list,
    "ignored": list,
}


_OID_REGEX = r"[0-9a-f]{40}|[0-9a-f]{64}"


def _check_shape(data: dict, path: str) -> None:
    if (
        not isinstance(data, dict)
        or type(data.get("version")) is not int
        or data["version"] != VERSION
    ):
        raise Fail(f"snapshot {path} is not version {VERSION}")
    for key, expected_type in _REQUIRED_FIELD_TYPES.items():
        if key not in data or not isinstance(data[key], expected_type):
            raise Fail(f"snapshot {path} is malformed: {key}")
    if "ignored_overflow" in data and (
        type(data["ignored_overflow"]) is not int
        or data["ignored_overflow"] <= IGNORED_FILE_CAP
    ):
        raise Fail(f"snapshot {path} is malformed: ignored_overflow")
    head = data["head"]
    if "ref" not in head or "commit" not in head:
        raise Fail(f"snapshot {path} is malformed: head")
    ref, commit = head["ref"], head["commit"]
    if not (ref is None or isinstance(ref, str)):
        raise Fail(f"snapshot {path} is malformed: head")
    if not isinstance(commit, str) or not re.fullmatch(_OID_REGEX, commit):
        raise Fail(f"snapshot {path} is malformed: head")
    for key in ("worktrees", "untracked", "ignored"):
        if any(not isinstance(element, str) for element in data[key]):
            raise Fail(f"snapshot {path} is malformed: {key}")
    for key in ("worktree_heads", "dirty", "untracked_fingerprints", "gitdir"):
        if any(not isinstance(value, str) for value in data[key].values()):
            raise Fail(f"snapshot {path} is malformed: {key}")
    if any(p not in data["untracked_fingerprints"] for p in data["untracked"]):
        raise Fail(f"snapshot {path} is malformed: untracked_fingerprints")
    for submodule in data["submodules"].values():
        try:
            _check_shape(submodule, path)
        except Fail:
            raise Fail(f"snapshot {path} is malformed: submodules") from None
    for name, oid in data["refs"].items():
        if (
            not isinstance(name, str)
            or not isinstance(oid, str)
            or not name.startswith("refs/")
            or not re.fullmatch(_OID_REGEX, oid)
        ):
            raise Fail(f"snapshot {path} has a malformed ref")


def _normalize_allow(entry: str) -> str:
    """A `--allow` entry, with any leading `./` components stripped.

    Rejects an absolute path, a `.` component anywhere (including the bare
    entry `.`), and a bare empty path.
    """
    if entry.startswith("/"):
        raise Fail(f"--allow path must be relative: {entry}")
    normalized = entry
    while normalized.startswith("./"):
        normalized = normalized[2:]
    if normalized in ("", ".") or ".." in normalized.split("/"):
        raise Fail(f"--allow path must not contain '.' or '..': {entry}")
    return normalized


def _load(path: str, repo: str) -> dict:
    try:
        with open(path) as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise Fail(f"cannot read snapshot {path}: {exc}") from exc
    _check_shape(data, path)
    if os.path.realpath(data["repo"]) != repo:
        raise Fail(f"snapshot {path} belongs to another repo")
    return data


def run(args: argparse.Namespace) -> int:
    repo = _resolve_repo(args.repo)
    if args.command == "snapshot":
        out = os.path.realpath(args.out)
        if os.path.commonpath([out, repo]) == repo:
            raise Fail(f"{args.out} is inside the target repo")
        data = take_snapshot(repo)
        try:
            with open(out, "w") as handle:
                json.dump(data, handle, indent=2)
        except OSError as exc:
            raise Fail(f"cannot write {args.out}: {exc}") from exc
        return 0
    allow = {_normalize_allow(entry) for entry in args.allow}
    report = compare(repo, _load(args.before, repo), allow)
    print(json.dumps(report, indent=2))
    return 1 if report["violations"] else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="target_snapshot.py")
    sub = parser.add_subparsers(dest="command", required=True)
    snap = sub.add_parser("snapshot")
    snap.add_argument("repo")
    snap.add_argument("out")
    comp = sub.add_parser("compare")
    comp.add_argument("repo")
    comp.add_argument("before")
    comp.add_argument(
        "--allow",
        action="append",
        default=[],
        help="repo-relative path to exempt; an allowed directory, with or "
        "without a trailing slash, exempts everything under it",
    )
    args = parser.parse_args(argv[1:])
    try:
        return run(args)
    except Fail as exc:
        print(f"target_snapshot: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(
            f"target_snapshot: unexpected {type(exc).__name__}: {str(exc)!r}",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
