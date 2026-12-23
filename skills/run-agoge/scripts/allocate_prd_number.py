#!/usr/bin/env python3
"""Claim the next free PRD number in a repo, atomically.

    allocate_prd_number.py <repo> <slug>

Scans every `docs/dev/project-management/prds/` subdirectory plus `docs/dev/project-management/discovery/` for
`NNNNN-` prefixes, then creates an EMPTY file at the next free number and prints
its path. The caller writes the body into that file.

The create-prd convention is scan, write, then re-scan and renumber if someone
claimed your number in between. This claims with `O_CREAT | O_EXCL` instead, so
the file either did not exist and is now yours, or it existed and we move to the
next number. There is no window to lose, and no re-scan to forget.

Numbers are never reused: a parked or completed PRD keeps its number, which is
why the scan covers every lifecycle directory rather than just `backlog/`.
"""

from __future__ import annotations

import errno
import fcntl
import os
import re
import subprocess
import sys
from pathlib import Path

PREFIX_RE = re.compile(r"^(\d{5})-")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

# A runaway loop would otherwise spin through five digits of nothing.
MAX_ATTEMPTS = 200


def claimed_numbers(repo: Path) -> set[int]:
    """Every sequence number already spoken for anywhere in the repo."""
    roots = [
        repo / "docs" / "dev" / "project-management" / "prds",
        repo / "docs" / "dev" / "project-management" / "discovery",
    ]
    numbers: set[int] = set()
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*.md"):
            match = PREFIX_RE.match(path.name)
            if match:
                numbers.add(int(match.group(1)))
    return numbers


def _open_backlog_dir_fd(backlog: Path, repo: Path) -> int:
    """Open backlog's dir fd, verifying it resolves inside repo and isn't a symlink leak."""
    # Open first, then check: O_NOFOLLOW refuses a backlog that is a symlink,
    # the realpath check refuses one that leaves the repo, and the identity
    # check proves the fd is the directory that was checked, so an ancestor
    # swapped around the open cannot redirect the file.
    try:
        dir_fd = os.open(backlog, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            if os.path.islink(backlog):
                raise SystemExit(f"{backlog} is a symlink; refusing")
            raise SystemExit(f"{backlog} is not a directory")
        raise
    try:
        resolved_backlog = os.path.realpath(backlog)
        real_repo = os.path.realpath(repo)
        if os.path.commonpath([resolved_backlog, real_repo]) != real_repo:
            raise SystemExit(f"{backlog} resolves outside {repo}")
        opened, checked = os.fstat(dir_fd), os.stat(resolved_backlog)
        if (opened.st_dev, opened.st_ino) != (checked.st_dev, checked.st_ino):
            raise SystemExit(f"{backlog} resolves outside {repo}")
    except BaseException:
        os.close(dir_fd)
        raise
    return dir_fd


def _claim_number(dir_fd: int, repo: Path, backlog: Path, slug: str) -> Path:
    """Lock the backlog dir and exclusively create the next free numbered file."""
    # Writers with different slugs never collide on a file name, so the
    # exclusive create alone cannot keep them off one number. Serialize the
    # scan-and-create on a lock held on the backlog/ directory itself,
    # which leaves no lock file behind.
    fcntl.flock(dir_fd, fcntl.LOCK_EX)
    number = max(claimed_numbers(repo), default=0) + 1
    for _ in range(MAX_ATTEMPTS):
        name = f"{number:05d}-{slug}-v1.md"
        try:
            # Exclusive create still guards against a writer that does not
            # take the lock (a hand-made file, another tool).
            os.close(
                os.open(
                    name,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                    0o644,
                    dir_fd=dir_fd,
                )
            )
            return backlog / name
        except OSError as exc:
            if exc.errno != errno.EEXIST:
                raise OSError(
                    exc.errno, exc.strerror, str((backlog / name).resolve())
                ) from exc
            number += 1
    raise SystemExit(f"no free PRD number after {MAX_ATTEMPTS} attempts from {number}")


def claim(repo: Path, slug: str) -> Path:
    """Create an empty PRD file at the next free number and return its path."""
    if not SLUG_RE.fullmatch(slug):
        raise SystemExit(f"slug must be kebab-case, got {slug!r}")

    backlog = repo / "docs" / "dev" / "project-management" / "prds" / "backlog"
    if backlog.is_symlink():
        raise SystemExit(f"{backlog} is a symlink; refusing to use it")
    if backlog.exists() and not backlog.is_dir():
        raise SystemExit(f"{backlog} is not a directory")
    backlog.mkdir(parents=True, exist_ok=True)
    dir_fd = _open_backlog_dir_fd(backlog, repo)
    try:
        return _claim_number(dir_fd, repo, backlog, slug)
    finally:
        os.close(dir_fd)


def _repo_worktree_error(repo: Path) -> str | None:
    """Return an error message if repo isn't a git work tree top level, else None."""
    env = {
        key: value
        for key, value in os.environ.items()
        if key
        not in {
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_COMMON_DIR",
            "GIT_NAMESPACE",
        }
    }
    result = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        env=env,
    )
    if result.returncode != 0 or Path(result.stdout.strip()).resolve() != repo:
        return f"allocate_prd_number: {repo} is not the top level of a git work tree"

    backlog = repo / "docs" / "dev" / "project-management" / "prds" / "backlog"
    if backlog.exists():
        resolved_backlog = backlog.resolve()
    else:
        resolved_backlog = backlog.parent.resolve() / backlog.name
    if os.path.commonpath([str(resolved_backlog), str(repo)]) != str(repo):
        return f"allocate_prd_number: {backlog} resolves outside {repo}"
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: allocate_prd_number.py <repo> <slug>", file=sys.stderr)
        return 2

    repo = Path(argv[1]).resolve()
    if not repo.is_dir():
        print(
            f"allocate_prd_number: {repo} is not the top level of a git work tree",
            file=sys.stderr,
        )
        return 2

    try:
        error = _repo_worktree_error(repo)
    except OSError as exc:
        print(f"allocate_prd_number: {exc}", file=sys.stderr)
        return 2
    if error is not None:
        print(error, file=sys.stderr)
        return 2

    try:
        print(claim(repo, argv[2]))
    except SystemExit as exc:
        print(f"allocate_prd_number: {exc.code}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"allocate_prd_number: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
