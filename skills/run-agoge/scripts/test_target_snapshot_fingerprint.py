"""Symlink traversal, fingerprinting, and edge-case inputs: FIFOs, non-UTF-8, sampled large files."""

import json
import os
import shutil
import subprocess
import threading
import time

import pytest

import target_snapshot
from snapshot_fixtures import (
    NOTES_V1,
    NOTES_V2,
    STAGED,
    _assert_exit2,
    _build_target,
    _compare,
    _copy_target,
    _git,
    _run,
    _sha,
    _snap,
    _write_packed_refs,
)


def test_tracked_dir_replaced_by_external_symlink_does_not_follow_traversal(
    tmp_path, template_target
):
    target, env = _copy_target(template_target, tmp_path)
    sub = target / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("child v1\n")
    _git(target, env, "add", "-A")
    _git(target, env, "commit", "-q", "-m", "add sub/child.txt")
    before = _snap(tmp_path, target, env)

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "child.txt").write_text("not the real child\n")
    _git(target, env, "rm", "-q", "-r", "--cached", "sub")
    shutil.rmtree(sub)
    sub.symlink_to(outside)

    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    violations = {v["path"]: v for v in report["violations"] if v["kind"] == "tracked"}
    assert (
        violations["sub/child.txt"]["after"]
        != f" D {_sha((outside / 'child.txt').read_bytes())}"
    )
    assert "external-symlink" in violations["sub/child.txt"]["after"]


def test_compare_in_one_process_rechecks_swapped_directory(tmp_path, monkeypatch):
    target, env = _build_target(tmp_path)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    sub = target / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("child v1\n")
    _git(target, env, "add", "-A")
    _git(target, env, "commit", "-q", "-m", "add sub/child.txt")
    (sub / "child.txt").write_text("child v2\n")

    before = target_snapshot.take_snapshot(os.path.realpath(target))

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "child.txt").write_text("not the real child\n")
    _git(target, env, "rm", "-q", "-r", "--cached", "sub")
    shutil.rmtree(sub)
    sub.symlink_to(outside)

    report = target_snapshot.compare(os.path.realpath(target), before, set())
    violations = {v["path"]: v for v in report["violations"] if v["kind"] == "tracked"}
    after = violations["sub/child.txt"]["after"]
    assert "external-symlink" in after
    assert _sha(b"not the real child\n") not in after


def test_fingerprint_of_very_deep_path_is_absent(tmp_path):
    repo = tmp_path / "target"
    repo.mkdir()
    real = os.path.realpath(repo)
    deep = "d/" * 3000 + "f.txt"
    assert target_snapshot._fingerprint(real, deep) == "absent"


def test_file_below_nested_external_symlink_is_external(tmp_path):
    repo = tmp_path / "target"
    (repo / "inner").mkdir(parents=True)
    outside = tmp_path / "outside"
    (outside / "sub").mkdir(parents=True)
    (outside / "sub" / "deep.txt").write_text("deep\n")
    (repo / "out-link").symlink_to(outside)
    (repo / "inner" / "out-nested").symlink_to(outside)
    real = os.path.realpath(repo)
    assert (
        target_snapshot._fingerprint(real, "out-link/sub/deep.txt")
        == "external-symlink"
    )
    assert (
        target_snapshot._fingerprint(real, "inner/out-nested/sub/deep.txt")
        == "external-symlink"
    )


def test_unusable_inputs_exit_2_with_prefixed_stderr(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    inside = target / "snap.json"
    _assert_exit2(_run(tmp_path, env, "snapshot", str(target), str(inside)))
    assert not inside.exists()

    (target / "sub").mkdir()
    nested = target / "sub" / "snap.json"
    _assert_exit2(_run(tmp_path, env, "snapshot", str(target), str(nested)))
    assert not nested.exists()

    sibling = tmp_path / "target-out" / "snap.json"
    sibling.parent.mkdir()
    assert _run(tmp_path, env, "snapshot", str(target), str(sibling)).returncode == 0

    other, _ = _copy_target(template_target, tmp_path, name="other")
    other_snap = _snap(tmp_path, other, env, name="other.json")
    result = _run(tmp_path, env, "compare", str(target), str(other_snap))
    _assert_exit2(result)
    assert result.stdout == ""

    # Same basename, different real path: still another repo.
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    twin_a, _ = _copy_target(template_target, tmp_path, name="a/target")
    twin_b, _ = _copy_target(template_target, tmp_path, name="b/target")
    twin_snap = _snap(tmp_path, twin_a, env, name="twin-a.json")
    result = _run(tmp_path, env, "compare", str(twin_b), str(twin_snap))
    _assert_exit2(result)
    assert result.stdout == ""

    missing = tmp_path / "snaps" / "missing.json"
    not_json = tmp_path / "snaps" / "not-json.json"
    not_json.write_text("{not json\n")
    wrong_version = tmp_path / "snaps" / "wrong-version.json"
    snapshot = json.loads(sibling.read_text())
    wrong_version.write_text(
        json.dumps({**snapshot, "version": target_snapshot.VERSION + 1})
    )
    for bad in (missing, not_json, wrong_version):
        result = _run(tmp_path, env, "compare", str(target), str(bad))
        _assert_exit2(result)
        assert result.stdout == ""

    unborn = tmp_path / "unborn"
    unborn.mkdir()
    _git(unborn, env, "init", "-q", "-b", "master")
    unborn_out = tmp_path / "snaps" / "unborn.json"
    _assert_exit2(_run(tmp_path, env, "snapshot", str(unborn), str(unborn_out)))
    assert not unborn_out.exists()


def test_previous_version_snapshot_exits_2_with_one_line(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    assert snapshot["version"] == target_snapshot.VERSION
    assert target_snapshot.VERSION == 5

    # Control: the same keys re-serialized at the current version still compare.
    current = tmp_path / "snaps" / "current-version.json"
    current.write_text(json.dumps({**snapshot, "version": target_snapshot.VERSION}))
    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}
    code, report = _compare(tmp_path, target, current, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}

    versionless = {key: value for key, value in snapshot.items() if key != "version"}
    old_shape = {
        key: value
        for key, value in snapshot.items()
        if key not in ("untracked_fingerprints", "ignored")
    }
    for name, data in (
        ("previous", {**snapshot, "version": target_snapshot.VERSION - 1}),
        ("older", {**snapshot, "version": target_snapshot.VERSION - 2}),
        ("newer", {**snapshot, "version": target_snapshot.VERSION + 1}),
        ("versionless", versionless),
        ("old-shape-v3", {**old_shape, "version": 3}),
    ):
        stale = tmp_path / "snaps" / f"{name}-version.json"
        stale.write_text(json.dumps(data))
        result = _run(tmp_path, env, "compare", str(target), str(stale))
        _assert_exit2(result)
        assert result.stdout == "", name


def test_text_keeps_filesystem_bytes_and_trailing_space():
    result = subprocess.CompletedProcess([], 0, stdout=b"/a/\xff b \n")
    assert target_snapshot._text(result) == "/a/\udcff b "


def test_repo_dir_with_trailing_space_round_trips(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path, name="target ")
    before = _snap(tmp_path, target, env)
    assert json.loads(before.read_text())["repo"] == os.path.realpath(target)
    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}


def test_non_utf8_refs_round_trip_through_snapshot(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    sha = _git(target, env, "rev-parse", "HEAD")
    first, second = b"refs/heads/\xff", b"refs/heads/\xfe"
    _write_packed_refs(target, sha, first)
    (target / ".git" / "HEAD").write_bytes(b"ref: " + first + b"\n")
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    assert snapshot["head"] == {"ref": os.fsdecode(first), "commit": sha}
    assert snapshot["refs"][os.fsdecode(first)] == sha
    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}

    _write_packed_refs(target, sha, first, second)
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    [violation] = report["violations"]
    assert violation["kind"] == "ref"
    assert violation["ref"] == os.fsdecode(second)
    assert violation["before"] is None
    assert violation["after"] == sha


def test_non_utf8_paths_round_trip(tmp_path, template_target):
    repo_name = os.fsdecode(b"target-\xff")
    tracked_name = os.fsdecode(b"tracked-\xfe.txt")
    untracked_name = os.fsdecode(b"untracked-\xfd.txt")
    later_name = os.fsdecode(b"later-\xfc.txt")
    try:
        target, env = _copy_target(template_target, tmp_path, name=repo_name)
        (target / tracked_name).write_bytes(NOTES_V1)
        _git(target, env, "add", "-A")
        _git(target, env, "commit", "-q", "-m", "add tracked")
        (target / tracked_name).write_bytes(NOTES_V2)
        (target / untracked_name).write_text("u\n")
    except OSError as exc:
        pytest.skip(f"filesystem rejects non-UTF-8 names: {exc}")
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    assert snapshot["repo"] == os.path.realpath(target)
    assert tracked_name in snapshot["dirty"]
    assert snapshot["untracked"] == [untracked_name]
    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}

    (target / tracked_name).write_bytes(STAGED)
    (target / later_name).write_text("l\n")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert [(v["kind"], v["path"]) for v in report["violations"]] == [
        ("tracked", tracked_name)
    ]
    assert report["touched"] == [later_name]


def test_unreadable_dirty_file_exits_2_with_one_line(tmp_path, template_target):
    if os.geteuid() == 0:
        pytest.skip("root reads files regardless of mode")
    target, env = _copy_target(template_target, tmp_path)
    notes = target / "notes.txt"
    notes.write_bytes(NOTES_V1)
    notes.chmod(0o000)
    try:
        out = tmp_path / "snaps" / "unreadable.json"
        out.parent.mkdir()
        result = _run(tmp_path, env, "snapshot", str(target), str(out))
        _assert_exit2(result)
        assert "notes.txt" in result.stderr
        assert result.stdout == ""
        assert not out.exists()
    finally:
        notes.chmod(0o644)


def test_unreadable_untracked_file_exits_2_with_one_line(tmp_path, template_target):
    if os.geteuid() == 0:
        pytest.skip("root reads files regardless of mode")
    target, env = _copy_target(template_target, tmp_path)
    notes = target / "notes.md"
    notes.write_bytes(NOTES_V1)
    notes.chmod(0o000)
    try:
        out = tmp_path / "snaps" / "unreadable-untracked.json"
        out.parent.mkdir()
        result = _run(tmp_path, env, "snapshot", str(target), str(out))
        _assert_exit2(result)
        assert "notes.md" in result.stderr
        assert result.stdout == ""
        assert not out.exists()
    finally:
        notes.chmod(0o644)


def test_fifo_in_place_of_tracked_file_does_not_hang(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    notes = target / "notes.txt"
    notes.unlink()
    os.mkfifo(notes)
    try:
        result = _run(tmp_path, env, "compare", str(target), str(before), timeout=10)
    except subprocess.TimeoutExpired:
        pytest.fail("compare hung on a tracked path replaced by a FIFO")
    assert result.returncode in (0, 1), result.stderr


def test_fifo_replaced_by_file_is_tracked_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    notes = target / "notes.txt"
    notes.unlink()
    os.mkfifo(notes)
    try:
        result = _run(tmp_path, env, "compare", str(target), str(before), timeout=10)
    except subprocess.TimeoutExpired:
        pytest.fail("compare hung on a tracked path replaced by a FIFO")
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    [violation] = [v for v in report["violations"] if v.get("path") == "notes.txt"]
    assert violation["kind"] == "tracked"
    assert violation["kind"] not in ("absent", "dir")


def test_fingerprinting_many_files_stats_each_file_once(tmp_path, monkeypatch):
    repo = tmp_path / "target"
    leaves = [f"top{i}/leaf{i}" for i in range(4)]
    paths = []
    for leaf in leaves:
        (repo / leaf).mkdir(parents=True)
        for n in range(50):
            rel = f"{leaf}/file{n}.txt"
            (repo / rel).write_bytes(rel.encode())
            paths.append(rel)
    real = os.path.realpath(repo)
    calls = []
    real_lstat = os.lstat

    def counting_lstat(path, *args, **kwargs):
        calls.append(path)
        return real_lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", counting_lstat)
    prints = {path: target_snapshot._fingerprint(real, path) for path in paths}
    monkeypatch.undo()
    assert len(calls) <= 200 + 2 * 4 + 10, len(calls)
    assert prints == {path: _sha(path.encode()) for path in paths}


def test_fingerprints_unchanged_by_symlink_cache(tmp_path):
    repo = tmp_path / "target"
    (repo / "inner").mkdir(parents=True)
    outside = tmp_path / "target-outside"
    outside.mkdir()
    (outside / "leak.txt").write_bytes(b"outside bytes\n")
    (repo / "a.txt").write_bytes(b"alpha\n")
    (repo / "b.txt").write_bytes(b"beta\n")
    (repo / "inner" / "c.txt").write_bytes(b"gamma\n")
    os.symlink("a.txt", repo / "link-a")
    os.symlink("b.txt", repo / "link-b")
    os.symlink(str(outside / "leak.txt"), repo / "link-out")
    os.symlink("inner", repo / "inner-link")
    os.symlink(str(outside), repo / "out-link")
    os.mkfifo(repo / "pipe")
    real = os.path.realpath(repo)
    fp = target_snapshot._fingerprint
    for _ in range(2):
        assert fp(real, "a.txt") == _sha(b"alpha\n")
        assert fp(real, "b.txt") == _sha(b"beta\n")
        assert fp(real, "link-a") == "link:" + _sha(b"a.txt")
        assert fp(real, "link-b") == "link:" + _sha(b"b.txt")
        assert fp(real, "link-out") == "link:" + _sha(
            os.fsencode(str(outside / "leak.txt"))
        )
        assert fp(real, "out-link") == "link:" + _sha(os.fsencode(str(outside)))
        assert fp(real, "pipe") == "special:10000"
        assert fp(real, "inner") == "dir"
        assert fp(real, "missing.txt") == "absent"
        assert fp(real, "inner/missing.txt") == "absent"
        assert fp(real, "inner/c.txt") == _sha(b"gamma\n")
        assert fp(real, "inner-link/c.txt") == _sha(b"gamma\n")
        assert fp(real, "out-link/leak.txt") == "external-symlink"
        assert fp(real, "out-link/nothing.txt") == "external-symlink"


def test_fingerprint_of_unreadable_file_raises(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root reads files regardless of mode")
    repo = tmp_path / "target"
    repo.mkdir()
    locked = repo / "locked.txt"
    locked.write_bytes(b"secret\n")
    locked.chmod(0o000)
    try:
        with pytest.raises(
            target_snapshot.Fail, match="cannot read locked.txt: permission denied"
        ):
            target_snapshot._fingerprint(os.path.realpath(repo), "locked.txt")
    finally:
        locked.chmod(0o644)


def _mib_pattern(seed):
    """1 MiB of non-uniform, deterministic bytes, distinct for different seeds."""
    return bytes((i + seed) % 256 for i in range(256)) * 4096


def test_file_at_cap_is_hashed_whole(tmp_path):
    repo = tmp_path / "target"
    repo.mkdir()
    big = repo / "big.bin"
    size = target_snapshot.SAMPLE_ABOVE
    big.touch()
    os.truncate(big, size)
    assert big.stat().st_size == size
    real = os.path.realpath(repo)
    assert target_snapshot._fingerprint(real, "big.bin") == _sha(b"\0" * size)


def test_file_above_cap_is_sampled(tmp_path):
    repo = tmp_path / "target"
    repo.mkdir()
    big = repo / "big.bin"
    size = target_snapshot.SAMPLE_ABOVE + 1
    mib = 1024 * 1024
    head = _mib_pattern(0)
    tail = _mib_pattern(128)
    with open(big, "wb") as handle:
        handle.write(head)
        handle.truncate(size)
        handle.seek(size - mib)
        handle.write(tail)
    assert big.stat().st_size == size
    real = os.path.realpath(repo)
    expected = f"sample:{size}:{_sha(head + tail)}"
    assert target_snapshot._fingerprint(real, "big.bin") == expected


def test_sampled_file_head_tail_and_size_edits_are_reported(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    big = target / "big.bin"
    size = target_snapshot.SAMPLE_ABOVE + 1
    with open(big, "wb") as handle:
        handle.write(b"h")
        handle.truncate(size)
    before = _snap(tmp_path, target, env)

    # A change to the first byte must be detected.
    with open(big, "r+b") as handle:
        handle.seek(0)
        handle.write(b"H")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert [(v["kind"], v["path"]) for v in report["violations"]] == [
        ("untracked-modified", "big.bin"),
    ]

    # Revert, then change the last byte: also detected.
    with open(big, "r+b") as handle:
        handle.seek(0)
        handle.write(b"h")
    with open(big, "r+b") as handle:
        handle.seek(size - 1)
        handle.write(b"T")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert [(v["kind"], v["path"]) for v in report["violations"]] == [
        ("untracked-modified", "big.bin"),
    ]

    # Revert, then append one byte: the size change alone is detected.
    with open(big, "r+b") as handle:
        handle.seek(size - 1)
        handle.write(b"\0")
    with open(big, "ab") as handle:
        handle.write(b"\0")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert [(v["kind"], v["path"]) for v in report["violations"]] == [
        ("untracked-modified", "big.bin"),
    ]


def test_untracked_mode_change_is_not_reported(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    scratch = target / "scratch.txt"
    scratch.write_text("scratch\n")
    scratch.chmod(0o644)
    before = _snap(tmp_path, target, env)
    scratch.chmod(0o755)
    try:
        code, report = _compare(tmp_path, target, before, env)
        assert code == 0
        assert report == {"status": "unchanged", "violations": [], "touched": []}
    finally:
        scratch.chmod(0o644)

    doc = " ".join(target_snapshot.__doc__.split())
    assert (
        "Permission bits of untracked files are not checked; only content, file type and symlink target are."
        in doc
    )


def test_untracked_file_replaced_by_fifo_reads_as_removed(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    scratch = target / "u.txt"
    scratch.write_text("scratch\n")
    before = _snap(tmp_path, target, env)
    scratch.unlink()
    os.mkfifo(scratch)
    try:
        result = _run(tmp_path, env, "compare", str(target), str(before), timeout=10)
    except subprocess.TimeoutExpired:
        pytest.fail("compare hung on an untracked path replaced by a FIFO")
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    assert report["violations"] == [{"kind": "untracked-removed", "path": "u.txt"}]

    code, report = _compare(tmp_path, target, before, env, allow=("u.txt",))
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}

    doc = " ".join(target_snapshot.__doc__.split())
    assert (
        "An untracked path replaced by a fifo, socket or device reads as "
        "untracked-removed, because git does not list such files."
    ) in doc


def _freeze_lstat(monkeypatch, path):
    """Make `os.lstat(path)` keep answering with what `path` is right now."""
    real_lstat = os.lstat
    frozen = real_lstat(path)

    def lstat(candidate, *args, **kwargs):
        if candidate == str(path):
            return frozen
        return real_lstat(candidate, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", lstat)


def test_fingerprint_does_not_hang_when_file_becomes_fifo_after_lstat(
    tmp_path, monkeypatch
):
    path = tmp_path / "f"
    path.write_bytes(b"regular\n")
    _freeze_lstat(monkeypatch, path)
    os.unlink(path)
    os.mkfifo(path)

    results = []
    worker = threading.Thread(
        target=lambda: results.append(target_snapshot._fingerprint(str(tmp_path), "f")),
        daemon=True,
    )
    worker.start()
    worker.join(timeout=5)
    if worker.is_alive():
        # Opening and closing the write end gives the blocked reader end of file.
        writer = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
        time.sleep(1)
        os.close(writer)
        worker.join(timeout=5)
        pytest.fail("hung")
    assert results == ["special:10000"]


@pytest.mark.parametrize(
    ("swap", "expected"),
    [
        ("removed", "absent"),
        ("symlink", "absent"),
        ("other-file", "special:100000"),
    ],
)
def test_fingerprint_does_not_read_a_path_swapped_after_lstat(
    tmp_path, monkeypatch, swap, expected
):
    path = tmp_path / "f"
    path.write_bytes(b"same bytes\n")
    # Written while `f` still exists, so it cannot reuse the inode of `f`.
    other = tmp_path / "other"
    other.write_bytes(b"same bytes\n")
    _freeze_lstat(monkeypatch, path)
    if swap == "other-file":
        os.replace(other, path)
    else:
        path.unlink()
        if swap == "symlink":
            path.symlink_to(other)

    open_fds = len(os.listdir("/dev/fd"))
    assert target_snapshot._fingerprint(str(tmp_path), "f") == expected
    assert len(os.listdir("/dev/fd")) == open_fds
