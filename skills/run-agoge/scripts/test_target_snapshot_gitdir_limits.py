"""Restore commands, whole-file fingerprints, peak-RSS budgets, and the ignored-listing cap."""

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

import pytest

import target_snapshot
from snapshot_fixtures import (
    SCRIPT,
    _assert_scratch_ignored,
    _build_target,
    _commit_gitignore,
    _compare,
    _copy_target,
    _git,
    _pair_env,
    _run,
    _sha,
    _snap,
    _write_packed_refs,
)


_MAXRSS_RE = {
    "darwin": re.compile(r"^\s*(\d+)\s+maximum resident set size$", re.MULTILINE),
    "linux": re.compile(r"Maximum resident set size \(kbytes\):\s*(\d+)", re.MULTILINE),
}


def _peak_rss(tmp_path, env, *args, timeout=None):
    """Peak RSS, in bytes, of exactly one `target_snapshot.py` invocation.

    `resource.getrusage(RUSAGE_CHILDREN)` is cumulative over the whole test
    process's lifetime and cannot be reset, so it cannot isolate one call
    from another subprocess (e.g. the fixture's own `git add`) that ran
    earlier. `/usr/bin/time` reports the peak RSS of just the one process it
    wraps.
    """
    flag = "-l" if sys.platform == "darwin" else "-v"
    result = subprocess.run(
        ["/usr/bin/time", flag, sys.executable, str(SCRIPT), *args],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    pattern = _MAXRSS_RE.get(sys.platform, _MAXRSS_RE["linux"])
    match = pattern.search(result.stderr)
    assert match, (
        f"could not parse peak RSS from /usr/bin/time output:\n{result.stderr}"
    )
    value = int(match.group(1))
    # ru_maxrss is bytes on Darwin, kilobytes on Linux; /usr/bin/time mirrors it.
    return value if sys.platform == "darwin" else value * 1024


def test_restore_command_puts_non_utf8_ref_back(tmp_path, template_target):
    probe = tmp_path / os.fsdecode(b"probe-\xff")
    try:
        probe.write_text("probe\n")
    except OSError as exc:
        pytest.skip(f"filesystem rejects non-UTF-8 names: {exc}")

    target, env = _copy_target(template_target, tmp_path)
    sha = _git(target, env, "rev-parse", "HEAD")
    bad_ref = b"refs/heads/bad-\xff"
    _write_packed_refs(target, sha, bad_ref)
    before = _snap(tmp_path, target, env)

    other = _git(
        target, env, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "move it"
    )
    _write_packed_refs(target, other, bad_ref)

    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    [violation] = [v for v in report["violations"] if v["kind"] == "ref"]
    assert violation["ref"] == os.fsdecode(bad_ref)
    assert violation["restore"].isascii()

    outside = tmp_path / "elsewhere"
    outside.mkdir(exist_ok=True)
    subprocess.run(
        ["bash", "-c", violation["restore"].encode("ascii")],
        cwd=outside,
        env=env,
        check=True,
    )

    assert _git(target, env, "rev-parse", os.fsdecode(bad_ref)) == sha
    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}


def test_utf8_restore_command_is_unchanged(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    old = _git(target, env, "rev-parse", "HEAD")
    before = _snap(tmp_path, target, env)
    new = _git(
        target, env, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "second change"
    )
    _git(target, env, "update-ref", "refs/heads/master", new, old)
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    [violation] = [v for v in report["violations"] if v["kind"] == "ref"]
    repo = shlex.quote(os.path.realpath(target))
    expected = " ".join(
        shlex.quote(a)
        for a in [
            "git",
            "-C",
            os.path.realpath(target),
            "update-ref",
            "refs/heads/master",
            old,
            new,
        ]
    )
    assert violation["restore"] == expected
    assert (
        violation["restore"]
        == f"git -C {repo} update-ref refs/heads/master {old} {new}"
    )


def _write_non_uniform_file(path, size):
    """Write `size` bytes of non-uniform content efficiently (no giant in-memory buffer)."""
    chunk = bytes(range(256)) * 4096  # 1 MiB, non-uniform, repeats every 256 KiB
    with open(path, "wb") as handle:
        written = 0
        while written < size:
            take = min(len(chunk), size - written)
            handle.write(chunk[:take])
            written += take


def test_fingerprint_matches_whole_file_sha256(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    big = target / "big.bin"
    # Bigger than a typical 1 MiB chunk, with content that straddles any
    # chunk boundary non-uniformly, so a buggy chunked reimplementation
    # that mishandles boundaries would hash something other than the
    # whole file and fail this assertion.
    size = 5 * 1024 * 1024 + 777
    _write_non_uniform_file(big, size)
    _git(target, env, "add", "big.bin")
    _git(target, env, "commit", "-q", "-m", "add big.bin")
    before = _snap(tmp_path, target, env)

    with open(big, "ab") as handle:
        handle.write(b"tail edit\n")
    full_bytes = big.read_bytes()

    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    [violation] = [v for v in report["violations"] if v.get("path") == "big.bin"]
    assert violation["kind"] == "tracked"
    assert violation["after"] == f" M {hashlib.sha256(full_bytes).hexdigest()}"


def _big_file_target(tmp_path):
    """Target with a committed big.bin at SAMPLE_ABOVE bytes, snapshotted, then dirtied.

    The file is sparse (one seek, one byte), so the fixture itself stays
    cheap; the edit rewrites the first bytes in place, which keeps the size
    and so leaves the content as the only way to tell the file changed.
    Returns (target, env, snapshot path).
    """
    # Stays on the per-test builder: the big.bin write, add and commit below
    # dominate this fixture's cost, not the plain `git init`, so copying a
    # template would not speed it up.
    target, env = _build_target(tmp_path)
    big = target / "big.bin"
    size = target_snapshot.SAMPLE_ABOVE
    with open(big, "wb") as handle:
        handle.seek(size - 1)
        handle.write(b"\0")
    _git(target, env, "add", "big.bin")
    _git(target, env, "commit", "-q", "-m", "add big.bin")
    before = _snap(tmp_path, target, env)

    with open(big, "r+b") as handle:
        handle.seek(0)
        handle.write(b"dirty")
    return target, env, before


def test_large_dirty_file_snapshot_peak_rss_under_48_mib(tmp_path):
    target, env, before = _big_file_target(tmp_path)

    budget = 48 * 1024 * 1024

    # resource.getrusage(RUSAGE_CHILDREN) is cumulative over every child this
    # pytest process has ever reaped, with no way to reset it. The fixture's
    # own `git add` of a SAMPLE_ABOVE (64 MiB) file already drives that
    # ceiling past the budget (git mmaps/hashes the whole blob), before
    # `compare` even runs,
    # so that counter cannot isolate this one subprocess's RSS. Wrap the
    # `compare` invocation in `/usr/bin/time` instead, which reports the
    # peak RSS of exactly that one child process.
    peak_rss = _peak_rss(tmp_path, env, "compare", str(target), str(before))
    assert peak_rss < budget, (
        f"subprocess peak RSS {peak_rss} bytes exceeded {budget} byte budget"
    )
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1, report


def test_fifo_in_git_dir_does_not_hang_snapshot(tmp_path, template_target):
    if not hasattr(os, "mkfifo"):
        pytest.skip("os.mkfifo unavailable")
    target, env = _copy_target(template_target, tmp_path)
    hooks = target / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    info = target / ".git" / "info"
    info.mkdir(exist_ok=True)
    os.mkfifo(hooks / "ff")
    (info / "lf").symlink_to(hooks / "ff")
    out = tmp_path / "snaps" / "fifo.json"
    out.parent.mkdir()
    result = _run(tmp_path, env, "snapshot", str(target), str(out), timeout=10)
    assert result.returncode == 0, result.stderr
    result = _run(tmp_path, env, "compare", str(target), str(out), timeout=10)
    assert result.returncode == 0, result.stderr

    # A symlink to /dev/zero reads without bound: a budget-tight timeout so a
    # red run cannot fill memory before the subprocess is killed.
    (hooks / "z").symlink_to("/dev/zero")
    result = _run(tmp_path, env, "snapshot", str(target), str(out), timeout=2)
    assert result.returncode == 0, result.stderr
    result = _run(tmp_path, env, "compare", str(target), str(out), timeout=2)
    assert result.returncode == 0, result.stderr


def test_git_dir_symlink_recorded_by_target_not_content(tmp_path, template_target):
    if not hasattr(os, "mkfifo"):
        pytest.skip("os.mkfifo unavailable")
    target, env = _copy_target(template_target, tmp_path)
    hooks = target / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    (hooks / "regular").write_text("content\n")
    os.mkfifo(hooks / "fifo")
    outside = tmp_path / "outside-target.txt"
    outside.write_text("outside\n")
    (hooks / "link").symlink_to(outside)
    out = tmp_path / "snaps" / "before.json"
    out.parent.mkdir()
    result = _run(tmp_path, env, "snapshot", str(target), str(out), timeout=10)
    assert result.returncode == 0, result.stderr
    gitdir = json.loads(out.read_text())["gitdir"]
    assert gitdir["hooks/regular"] == _sha(b"content\n")
    assert gitdir["hooks/link"] == "link:" + _sha(os.fsencode(str(outside)))
    assert gitdir["hooks/fifo"].startswith("special:")


def test_changed_git_dir_special_file_is_reported(tmp_path, template_target):
    if not hasattr(os, "mkfifo"):
        pytest.skip("os.mkfifo unavailable")
    target, env = _copy_target(template_target, tmp_path)
    hooks = target / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    hook = hooks / "pre-commit"
    hook.write_text("#!/bin/sh\necho hook\n")
    outside_a = tmp_path / "outside-a.txt"
    outside_b = tmp_path / "outside-b.txt"
    outside_a.write_text("a\n")
    outside_b.write_text("b\n")
    link = hooks / "link"
    link.symlink_to(outside_a)
    out = tmp_path / "snaps" / "before.json"
    out.parent.mkdir()
    result = _run(tmp_path, env, "snapshot", str(target), str(out), timeout=10)
    assert result.returncode == 0, result.stderr

    # Between snapshot and compare: a regular hook becomes a fifo, and the
    # symlink is repointed to a different outside target.
    hook.unlink()
    os.mkfifo(hook)
    link.unlink()
    link.symlink_to(outside_b)

    result = _run(tmp_path, env, "compare", str(target), str(out), timeout=10)
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    gitdir_paths = {v["path"] for v in report["violations"] if v["kind"] == "gitdir"}
    assert "hooks/pre-commit" in gitdir_paths
    assert "hooks/link" in gitdir_paths


def test_large_git_dir_file_peak_rss_under_48_mib(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    hooks = target / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    hook = hooks / "big-hook"
    size = target_snapshot.SAMPLE_ABOVE
    with open(hook, "wb") as handle:
        handle.seek(size - 1)
        handle.write(b"\0")
    budget = 48 * 1024 * 1024
    out = tmp_path / "snaps" / "before.json"
    out.parent.mkdir()
    peak_rss = _peak_rss(tmp_path, env, "snapshot", str(target), str(out))
    assert peak_rss < budget, (
        f"subprocess peak RSS {peak_rss} bytes exceeded {budget} byte budget"
    )


def test_unreadable_git_dir_file_names_the_file(tmp_path, template_target):
    if os.geteuid() == 0:
        pytest.skip("root reads mode-000 files")
    target, env = _copy_target(template_target, tmp_path)
    info = target / ".git" / "info"
    info.mkdir(exist_ok=True)
    secret = info / "secret-hook-data"
    secret.write_text("s\n")
    os.chmod(secret, 0)
    try:
        out = tmp_path / "snaps" / "before.json"
        out.parent.mkdir()
        result = _run(tmp_path, env, "snapshot", str(target), str(out))
    finally:
        os.chmod(secret, 0o600)
    assert result.returncode == 2
    lines = result.stderr.splitlines()
    assert len(lines) == 1
    assert "secret-hook-data" in lines[0]
    assert "unexpected" not in lines[0]


def test_unreadable_git_dir_file_error_names_path_from_repo(tmp_path, template_target):
    if os.geteuid() == 0:
        pytest.skip("root reads mode-000 files")
    target, env = _copy_target(template_target, tmp_path)
    hooks = target / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    locked = hooks / "locked"
    locked.write_text("l\n")
    before = _snap(tmp_path, target, env)
    os.chmod(locked, 0)
    try:
        snapshot_out = tmp_path / "snaps" / "after.json"
        snapshot_result = _run(
            tmp_path, env, "snapshot", str(target), str(snapshot_out)
        )
        compare_result = _run(tmp_path, env, "compare", str(target), str(before))
    finally:
        os.chmod(locked, 0o600)
    for result in (snapshot_result, compare_result):
        assert result.returncode == 2
        lines = result.stderr.splitlines()
        assert len(lines) == 1
        assert (
            lines[0]
            == "target_snapshot: cannot read .git/hooks/locked: permission denied"
        )


def test_unreadable_untracked_file_error_is_not_called_unexpected(
    tmp_path, template_target
):
    if os.geteuid() == 0:
        pytest.skip("root reads mode-000 files")
    target, env = _copy_target(template_target, tmp_path)
    unreadable = target / "u.txt"
    unreadable.write_text("u\n")
    before = _snap(tmp_path, target, env)
    os.chmod(unreadable, 0)
    try:
        out = tmp_path / "snaps" / "after.json"
        out.parent.mkdir(exist_ok=True)
        snapshot_result = _run(tmp_path, env, "snapshot", str(target), str(out))
        compare_result = _run(tmp_path, env, "compare", str(target), str(before))
    finally:
        os.chmod(unreadable, 0o600)
    for result in (snapshot_result, compare_result):
        assert result.returncode == 2
        lines = result.stderr.splitlines()
        assert len(lines) == 1
        assert lines[0] == "target_snapshot: cannot read u.txt: permission denied"


def test_inherited_big_file_threshold_does_not_beat_module_override(tmp_path):
    target, env, before = _big_file_target(tmp_path)

    # A second, harmless pair rides along in the same hostile environment.
    # Deleting the caller's inherited pairs would hold the RSS budget without
    # proving anything about command-line precedence, so this pair must still
    # take effect: `core.excludesFile` makes an otherwise untracked file
    # ignored, which the snapshot records.
    (target / "scratch.txt").write_text("scratch\n")
    excludes = tmp_path / "excludes"
    excludes.write_text("scratch.txt\n")
    assert (
        "scratch.txt"
        in _git(target, env, "ls-files", "--others", "--exclude-standard").splitlines()
    ), "fixture is inert: scratch.txt is not untracked to begin with"

    # A careless or hostile caller sets the threshold above the file size. The
    # module's own `-c core.bigFileThreshold=1m` is on the command line, which
    # beats the environment transport, so PRD 00019's peak-RSS guard survives.
    # Measured on git 2.56.0 for this fixture: ~8 MiB when 1m wins, ~72 MiB
    # when the inherited 4g wins.
    hostile_env = _pair_env(
        env,
        ("core.bigFileThreshold", "4g"),
        ("core.excludesFile", excludes),
    )
    budget = 48 * 1024 * 1024
    peak_rss = _peak_rss(tmp_path, hostile_env, "compare", str(target), str(before))
    assert peak_rss < budget, (
        f"an inherited core.bigFileThreshold=4g beat the module's own 1m: "
        f"peak RSS {peak_rss} bytes exceeded {budget} byte budget"
    )
    hostile = json.loads(
        _snap(tmp_path, target, hostile_env, name="hostile.json").read_text()
    )
    _assert_scratch_ignored(
        hostile,
        "the inherited core.excludesFile was dropped instead of forwarded, so the "
        "threshold was beaten by deletion, not by precedence",
    )
    code, report = _compare(tmp_path, target, before, hostile_env)
    assert code == 1, report


def _ignored_cap_target(tmp_path, template_target, monkeypatch, cap):
    """Target ignoring `vault/`, `cache/` and `*.log`, run in-process at `cap`.

    The process environment becomes exactly the fixture's git environment, so
    the in-process git calls see the same HOME and identity as `_run` would.
    Returns (target, real repo path).
    """
    target, env = _copy_target(template_target, tmp_path)
    _commit_gitignore(target, env, "vault/", "cache/", "*.log")
    for key in list(os.environ):
        monkeypatch.delenv(key)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(target_snapshot, "IGNORED_FILE_CAP", cap)
    return target, os.path.realpath(target)


def _write_files(target, *names):
    for name in names:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (target / name).write_text(f"{name}\n")


def test_ignored_listing_over_cap_records_directories_only(
    tmp_path, template_target, monkeypatch
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 3)
    _write_files(
        target,
        "vault/a.txt",
        "vault/b.txt",
        "vault/deep/c.txt",
        "cache/a.bin",
        "cache/b.bin",
        "x.log",
    )
    before = target_snapshot.take_snapshot(repo)
    assert before["ignored"] == ["cache/", "vault/"]
    assert type(before["ignored_overflow"]) is int
    assert before["ignored_overflow"] == 6
    # A same-prefix sibling that is not ignored stays untracked, not ignored.
    _write_files(target, "vaulted/keep.txt")

    shutil.rmtree(target / "vault")
    (target / "cache/a.bin").unlink()
    report = target_snapshot.compare(repo, before, set())
    assert report["violations"] == [{"kind": "ignored-removed", "path": "vault/"}]
    assert report["touched"] == ["vaulted/keep.txt"]

    report = target_snapshot.compare(repo, before, {"vault"})
    assert report["violations"] == []


def test_ignored_listing_at_cap_records_every_file(
    tmp_path, template_target, monkeypatch
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 4)
    _write_files(target, "vault/a.txt", "vault/b.txt", "cache/a.bin", "x.log")
    snapshot = target_snapshot.take_snapshot(repo)
    assert snapshot["ignored"] == [
        "cache/",
        "cache/a.bin",
        "vault/",
        "vault/a.txt",
        "vault/b.txt",
        "x.log",
    ]
    assert "ignored_overflow" not in snapshot

    # At the cap an ignored file's removal is still named on its own.
    (target / "x.log").unlink()
    report = target_snapshot.compare(repo, snapshot, set())
    assert report["violations"] == [{"kind": "ignored-removed", "path": "x.log"}]


def test_ignored_file_deleted_while_crossing_cap_is_reported(
    tmp_path, template_target, monkeypatch
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 3)
    _write_files(target, "x.log", "vault/a.txt")
    before = target_snapshot.take_snapshot(repo)
    assert "ignored_overflow" not in before

    _write_files(target, "cache/a.bin", "cache/b.bin", "cache/c.bin")
    (target / "x.log").unlink()
    report = target_snapshot.compare(repo, before, set())
    assert report["violations"] == [{"kind": "ignored-removed", "path": "x.log"}]


def test_ignored_listing_crossing_cap_still_reports_file_removals(
    tmp_path, template_target, monkeypatch
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 3)
    _write_files(target, "vault/a.txt", "vault/b.txt", "x.log")
    before = target_snapshot.take_snapshot(repo)
    assert "ignored_overflow" not in before
    assert "vault/a.txt" in before["ignored"]

    _write_files(target, "vault/c.txt")
    assert target_snapshot.take_snapshot(repo)["ignored_overflow"] == 4
    report = target_snapshot.compare(repo, before, set())
    assert report == {"status": "unchanged", "violations": [], "touched": []}

    # Removed ignored files are still named once the after snapshot overflows.
    shutil.rmtree(target / "vault")
    _write_files(target, "cache/a.bin", "cache/b.bin", "cache/c.bin", "cache/d.bin")
    report = target_snapshot.compare(repo, before, set())
    assert report["violations"] == [
        {"kind": "ignored-removed", "path": "vault/"},
        {"kind": "ignored-removed", "path": "vault/a.txt"},
        {"kind": "ignored-removed", "path": "vault/b.txt"},
    ]


def test_ignored_dir_removal_not_masked_by_same_name_file_over_cap(
    tmp_path, template_target, monkeypatch
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 3)
    _write_files(target, "vault/a.txt", "vault/b.txt", "vault/c.txt", "vault/d.txt")
    before = target_snapshot.take_snapshot(repo)
    assert "ignored_overflow" in before

    shutil.rmtree(target / "vault")
    (target / "vault").write_text("not a directory\n")
    report = target_snapshot.compare(repo, before, set())
    assert report["violations"] == [{"kind": "ignored-removed", "path": "vault/"}]


def test_ignored_file_replaced_by_directory_is_reported_removed(
    tmp_path, template_target, monkeypatch
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 3)
    _write_files(target, "x.log")
    before = target_snapshot.take_snapshot(repo)
    assert "ignored_overflow" not in before

    (target / "x.log").unlink()
    (target / "x.log").mkdir()
    (target / "x.log" / "other").write_text("other\n")
    report = target_snapshot.compare(repo, before, set())
    assert report["violations"] == [{"kind": "ignored-removed", "path": "x.log"}]


def test_crossing_cap_keeps_nested_repo_dir_named_by_plain_listing(
    tmp_path, template_target, monkeypatch
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 3)
    _write_files(target, "vault/a.txt", "vault/b.txt")
    subprocess.run(["git", "init", "-q", str(target / "vault/inner")], check=True)
    before = target_snapshot.take_snapshot(repo)
    assert "vault/inner/" in before["ignored"]

    _write_files(target, "vault/c.txt")
    report = target_snapshot.compare(repo, before, set())
    assert report == {"status": "unchanged", "violations": [], "touched": []}


def test_overflow_reports_only_outermost_ignored_directory_removal(
    tmp_path, template_target, monkeypatch
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 3)
    env = dict(os.environ)
    _commit_gitignore(target, env, "vault/", "cache/", "*.log", "victim/", "build/")
    _write_files(
        target,
        "vault/a.txt",
        "vault/b.txt",
        "vault/c.txt",
        "vault/d.txt",
        "victim/v.txt",
        "build/keep.o",
        "build/cache/c",
    )
    before = target_snapshot.take_snapshot(repo)
    assert "ignored_overflow" in before

    shutil.rmtree(target / "victim")
    shutil.rmtree(target / "build" / "cache")
    report = target_snapshot.compare(repo, before, set())
    assert report["violations"] == [{"kind": "ignored-removed", "path": "victim/"}]

    doc = re.sub(r"\s+", " ", target_snapshot.__doc__)
    assert "outermost ignored directories git reports" in doc
    assert "not of single files or nested directories" in doc


def test_v4_snapshot_refused_after_ignored_cap(
    tmp_path, template_target, monkeypatch, capsys
):
    target, repo = _ignored_cap_target(tmp_path, template_target, monkeypatch, 3)
    _write_files(target, "vault/a.txt", "vault/b.txt", "cache/a.bin", "x.log")
    snapshot = target_snapshot.take_snapshot(repo)
    assert snapshot["version"] == 5
    snaps = tmp_path / "snaps"
    snaps.mkdir(exist_ok=True)
    current = snaps / "v5.json"
    current.write_text(json.dumps(snapshot))
    stale = snaps / "v4.json"
    stale.write_text(json.dumps({**snapshot, "version": 4}))

    assert (
        target_snapshot.main(
            ["target_snapshot.py", "compare", str(target), str(current)]
        )
        == 0
    )
    capsys.readouterr()
    code = target_snapshot.main(
        ["target_snapshot.py", "compare", str(target), str(stale)]
    )
    out, err = capsys.readouterr()
    assert code == 2
    assert out == ""
    lines = err.splitlines()
    assert len(lines) == 1
    assert "is not version 5" in lines[0]
    assert str(stale) in lines[0]


def test_split_index_shared_file_is_not_gitdir_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    _git(target, env, "config", "core.splitIndex", "true")
    before = _snap(tmp_path, target, env)
    _git(target, env, "update-index", "--split-index")

    shared = [
        p for p in (target / ".git").iterdir() if p.name.startswith("sharedindex.")
    ]
    assert shared, "git did not write a sharedindex.* file: fixture is inert"

    code, report = _compare(tmp_path, target, before, env)
    assert code == 0, report

    (target / ".git" / "info").mkdir(exist_ok=True)
    (target / ".git" / "info" / "sharedindex.x").write_text("not a real shared index\n")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    [violation] = [v for v in report["violations"] if v["kind"] == "gitdir"]
    assert violation["path"] == "info/sharedindex.x"


def test_retargeted_directory_symlink_in_git_dir_is_reported(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    first = tmp_path / "first-hooks"
    second = tmp_path / "second-hooks"
    first.mkdir()
    second.mkdir()
    (first / "pre-commit").write_text("#!/bin/sh\necho first\n")
    (second / "pre-commit").write_text("#!/bin/sh\necho second\n")
    (target / ".git" / "linked-hooks").symlink_to(first)
    before = _snap(tmp_path, target, env)
    (target / ".git" / "linked-hooks").unlink()
    (target / ".git" / "linked-hooks").symlink_to(second)
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    [violation] = [v for v in report["violations"] if v["kind"] == "gitdir"]
    assert violation["path"] == "linked-hooks"
    assert violation["before"].startswith("link:")
    assert violation["after"].startswith("link:")
    assert violation["before"] != violation["after"]
