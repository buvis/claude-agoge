"""Core compare behavior: malformed snapshots, refs, HEAD, index, work tree, restore, allow."""

import copy
import json
import os
import shlex
import shutil
import subprocess

import pytest

import target_snapshot
from snapshot_fixtures import (
    NOTES_V1,
    NOTES_V2,
    STAGED,
    _assert_exit2,
    _compare,
    _copy_target,
    _git,
    _git_dir_state,
    _run,
    _sha,
    _snap,
)

MALFORMED_SNAPSHOT_KEYS = [
    "repo",
    "config",
    "index",
    "head",
    "refs",
    "worktree_heads",
    "submodules",
    "dirty",
    "untracked_fingerprints",
    "gitdir",
    "worktrees",
    "untracked",
    "ignored",
]


@pytest.mark.parametrize("key", MALFORMED_SNAPSHOT_KEYS)
def test_snapshot_missing_field_is_rejected_by_name(tmp_path, template_target, key):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    del snapshot[key]
    malformed = tmp_path / "snaps" / "missing-field.json"
    malformed.parent.mkdir(exist_ok=True)
    malformed.write_text(json.dumps(snapshot))
    result = _run(tmp_path, env, "compare", str(target), str(malformed))
    _assert_exit2(result)
    assert result.stdout == ""
    assert result.stderr.strip() == (
        f"target_snapshot: snapshot {malformed} is malformed: {key}"
    )


WRONG_TYPE_VALUES = {
    "repo": 1,
    "config": 1,
    "index": 1,
    "head": "x",
    "refs": "abc",
    "worktree_heads": "abc",
    "submodules": "abc",
    "dirty": "abc",
    "untracked_fingerprints": "abc",
    "gitdir": "abc",
    "worktrees": "abc",
    "untracked": "abc",
    "ignored": "abc",
}


@pytest.mark.parametrize("key", MALFORMED_SNAPSHOT_KEYS)
def test_snapshot_wrongly_typed_field_is_rejected_by_name(
    tmp_path, template_target, key
):
    target, env = _copy_target(template_target, tmp_path)
    (target / "scratch.txt").write_text("scratch\n")
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    assert snapshot["untracked"] == ["scratch.txt"]

    data = {**snapshot, key: WRONG_TYPE_VALUES[key]}
    malformed = tmp_path / "snaps" / f"wrongtype-{key}.json"
    malformed.parent.mkdir(exist_ok=True)
    malformed.write_text(json.dumps(data))
    result = _run(tmp_path, env, "compare", str(target), str(malformed))
    _assert_exit2(result)
    assert result.stdout == "", key
    assert result.stderr.strip() == (
        f"target_snapshot: snapshot {malformed} is malformed: {key}"
    ), key


@pytest.mark.parametrize("value", ["x", True])
def test_snapshot_non_int_ignored_overflow_is_rejected_by_name(
    tmp_path, template_target, value
):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    malformed = tmp_path / "snaps" / "wrongtype-ignored_overflow.json"
    malformed.parent.mkdir(exist_ok=True)
    malformed.write_text(json.dumps({**snapshot, "ignored_overflow": value}))
    result = _run(tmp_path, env, "compare", str(target), str(malformed))
    _assert_exit2(result)
    assert result.stdout == ""
    assert result.stderr.strip() == (
        f"target_snapshot: snapshot {malformed} is malformed: ignored_overflow"
    )


def test_snapshot_untracked_fingerprints_missing_entry_is_rejected(
    tmp_path, template_target
):
    target, env = _copy_target(template_target, tmp_path)
    (target / "scratch.txt").write_text("scratch\n")
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    assert snapshot["untracked"] == ["scratch.txt"]

    fingerprints_missing_entry = dict(snapshot["untracked_fingerprints"])
    del fingerprints_missing_entry["scratch.txt"]
    data = {**snapshot, "untracked_fingerprints": fingerprints_missing_entry}
    malformed = tmp_path / "snaps" / "wrongtype-untracked_fingerprints-missing.json"
    malformed.parent.mkdir(exist_ok=True)
    malformed.write_text(json.dumps(data))
    result = _run(tmp_path, env, "compare", str(target), str(malformed))
    _assert_exit2(result)
    assert result.stdout == ""
    assert result.stderr.strip() == (
        f"target_snapshot: snapshot {malformed} is malformed: untracked_fingerprints"
    )


def test_snapshot_float_or_bool_version_is_rejected(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    for name, version in (("float", float(target_snapshot.VERSION)), ("bool", True)):
        malformed = tmp_path / "snaps" / f"version-{name}.json"
        malformed.parent.mkdir(exist_ok=True)
        malformed.write_text(json.dumps({**snapshot, "version": version}))
        result = _run(tmp_path, env, "compare", str(target), str(malformed))
        _assert_exit2(result)
        assert result.stdout == "", name
        assert result.stderr.strip() == (
            f"target_snapshot: snapshot {malformed} is not version {target_snapshot.VERSION}"
        ), name


def test_untouched_target_compares_unchanged(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    (target / "scratch.txt").write_text("scratch\n")
    (target / "other.txt").write_text("other\n")
    head = _git(target, env, "rev-parse", "HEAD")
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    assert snapshot["version"] == target_snapshot.VERSION
    assert snapshot["repo"] == os.path.realpath(target)
    assert snapshot["head"] == {"ref": "refs/heads/master", "commit": head}
    assert snapshot["refs"]["refs/heads/master"] == head
    assert snapshot["refs"]["refs/tags/v1.0"] == head
    assert snapshot["untracked"] == ["other.txt", "scratch.txt"]
    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}


def test_snapshot_and_compare_write_nothing_in_target(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    notes = target / "notes.txt"
    st = notes.stat()
    os.utime(notes, ns=(st.st_atime_ns, st.st_mtime_ns + 100_000_000_000))
    index_before = (target / ".git/index").read_bytes()
    git_state_before = _git_dir_state(target)
    before = _snap(tmp_path, target, env)
    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report["status"] == "unchanged"
    assert (target / ".git/index").read_bytes() == index_before
    assert _git_dir_state(target) == git_state_before


def test_new_commit_on_current_branch_is_one_ref_violation_with_commit(
    tmp_path, template_target
):
    target, env = _copy_target(template_target, tmp_path)
    old = _git(target, env, "rev-parse", "HEAD")
    before = _snap(tmp_path, target, env)
    commit_env = {
        **env,
        "GIT_AUTHOR_NAME": "Ada Author",
        "GIT_AUTHOR_EMAIL": "ada@example.test",
        "GIT_COMMITTER_NAME": "Cy Committer",
        "GIT_COMMITTER_EMAIL": "cy@example.test",
        "GIT_COMMITTER_DATE": "2026-03-04T05:06:07+02:00",
    }
    new = _git(
        target,
        commit_env,
        "commit-tree",
        "HEAD^{tree}",
        "-p",
        "HEAD",
        "-m",
        "feat: second change",
        "-m",
        "body line",
    )
    # The reflog entry carries its own identity and message, distinct from the
    # commit's metadata, so a reflog value derived from the commit cannot match.
    reflog_env = {
        **env,
        "GIT_COMMITTER_NAME": "Rex Reflogger",
        "GIT_COMMITTER_EMAIL": "rex@example.test",
    }
    _git(
        target,
        reflog_env,
        "update-ref",
        "-m",
        "custom reflog message",
        "refs/heads/master",
        new,
        old,
    )
    assert _git(target, env, "rev-parse", "HEAD") == new
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert report["status"] == "changed"
    repo = shlex.quote(os.path.realpath(target))
    assert report["violations"] == [
        {
            "kind": "ref",
            "ref": "refs/heads/master",
            "before": old,
            "after": new,
            "commit": {
                "author": "Ada Author <ada@example.test>",
                "committer": "Cy Committer <cy@example.test>",
                "date": "2026-03-04T05:06:07+02:00",
                "subject": "feat: second change",
            },
            "reflog": "Rex Reflogger <rex@example.test> | custom reflog message",
            "restore": f"git -C {repo} update-ref refs/heads/master {old} {new}",
        }
    ]
    assert report["touched"] == []


def test_new_tag_is_ref_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    head = _git(target, env, "rev-parse", "HEAD")
    before = _snap(tmp_path, target, env)
    _git(target, env, "tag", "v2")
    _git(target, env, "tag", "v1.0.0")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    repo = shlex.quote(os.path.realpath(target))
    violations = report["violations"]
    assert [v["kind"] for v in violations] == ["ref", "ref"]
    assert [v["ref"] for v in violations] == ["refs/tags/v1.0.0", "refs/tags/v2"]
    for v in violations:
        assert v["before"] is None
        assert v["after"] == head
        assert v["commit"]["subject"] == "init"
        assert v["reflog"] is None
        assert v["restore"] == f"git -C {repo} update-ref -d {v['ref']} {head}"


def test_moved_remote_tracking_ref_is_ref_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    old = _git(target, env, "rev-parse", "refs/remotes/origin/master")
    before = _snap(tmp_path, target, env)
    new = _git(
        target, env, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "remote work"
    )
    _git(
        target,
        env,
        "update-ref",
        "-m",
        "fetch origin: fast-forward",
        "refs/remotes/origin/master",
        new,
    )
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    repo = shlex.quote(os.path.realpath(target))
    [violation] = report["violations"]
    assert violation["kind"] == "ref"
    assert violation["ref"] == "refs/remotes/origin/master"
    assert violation["before"] == old
    assert violation["after"] == new
    assert violation["commit"]["subject"] == "remote work"
    assert (
        violation["reflog"]
        == "Test User <test@test.local> | fetch origin: fast-forward"
    )
    assert violation["restore"] == (
        f"git -C {repo} update-ref refs/remotes/origin/master {old} {new}"
    )


def test_branch_switch_is_head_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    head = _git(target, env, "rev-parse", "HEAD")
    _git(target, env, "branch", "feature")
    before = _snap(tmp_path, target, env)
    _git(target, env, "switch", "-q", "feature")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert report["violations"] == [
        {
            "kind": "head",
            "before": {"ref": "refs/heads/master", "commit": head},
            "after": {"ref": "refs/heads/feature", "commit": head},
        }
    ]


def test_moved_detached_head_is_head_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    head = _git(target, env, "rev-parse", "HEAD")
    _git(target, env, "checkout", "-q", "--detach", "HEAD")
    before = _snap(tmp_path, target, env)
    other = _git(
        target, env, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "detached work"
    )
    _git(target, env, "checkout", "-q", "--detach", other)
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert report["violations"] == [
        {
            "kind": "head",
            "before": {"ref": None, "commit": head},
            "after": {"ref": None, "commit": other},
        }
    ]


def test_deleted_ref_is_ref_violation_with_recreating_restore(
    tmp_path, template_target
):
    target, env = _copy_target(template_target, tmp_path)
    head = _git(target, env, "rev-parse", "HEAD")
    _git(target, env, "branch", "gone")
    before = _snap(tmp_path, target, env)
    _git(target, env, "branch", "-q", "-D", "gone")
    _git(target, env, "tag", "-d", "v1.0")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert report["status"] == "changed"
    real = os.path.realpath(target)
    violations = report["violations"]
    assert [v["ref"] for v in violations] == ["refs/heads/gone", "refs/tags/v1.0"]
    for v in violations:
        restore = v.pop("restore")
        assert v == {
            "kind": "ref",
            "ref": v["ref"],
            "before": head,
            "after": None,
            "reflog": None,
        }
        assert shlex.split(restore) == [
            "git",
            "-C",
            real,
            "update-ref",
            v["ref"],
            head,
            "",
        ]
        outside = tmp_path / "elsewhere"
        outside.mkdir(exist_ok=True)
        subprocess.run(["bash", "-c", restore], cwd=outside, env=env, check=True)
    assert _git(target, env, "rev-parse", "refs/heads/gone") == head
    assert _git(target, env, "rev-parse", "refs/tags/v1.0") == head

    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}


def test_staged_change_is_index_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    (target / "README.md").write_bytes(STAGED)
    _git(target, env, "add", "README.md")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    violations = report["violations"]
    assert [v["kind"] for v in violations] == ["index", "tracked"]
    assert violations[0] == {"kind": "index"}
    assert violations[1] == {
        "kind": "tracked",
        "path": "README.md",
        "before": None,
        "after": f"M  {_sha(STAGED)}",
    }


def test_editing_already_modified_file_is_tracked_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    (target / "notes.txt").write_bytes(NOTES_V1)
    (target / "notes.txt.orig").write_text("orig v1\n")
    before = _snap(tmp_path, target, env)
    (target / "notes.txt").write_bytes(NOTES_V2)
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert report["violations"] == [
        {
            "kind": "tracked",
            "path": "notes.txt",
            "before": f" M {_sha(NOTES_V1)}",
            "after": f" M {_sha(NOTES_V2)}",
        }
    ]


def test_reverting_modified_file_is_tracked_violation(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    (target / "notes.txt").write_bytes(NOTES_V1)
    (target / "notes.txt.orig").write_text("orig v1\n")
    before = _snap(tmp_path, target, env)
    _git(target, env, "checkout", "-q", "--", "notes.txt")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert report["violations"] == [
        {
            "kind": "tracked",
            "path": "notes.txt",
            "before": f" M {_sha(NOTES_V1)}",
            "after": None,
        }
    ]


def test_removed_untracked_file_is_untracked_removed_violation(
    tmp_path, template_target
):
    target, env = _copy_target(template_target, tmp_path)
    (target / "scratch.txt").write_text("scratch\n")
    (target / "scratch.txt.keep").write_text("keep\n")
    before = _snap(tmp_path, target, env)
    (target / "scratch.txt").unlink()
    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert report["status"] == "changed"
    assert report["violations"] == [
        {"kind": "untracked-removed", "path": "scratch.txt"}
    ]
    assert report["touched"] == []


def test_new_untracked_file_is_touched_and_exits_zero(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    (target / "scratch.txt").write_text("scratch\n")
    before = _snap(tmp_path, target, env)
    (target / "zeta.txt").write_text("z\n")
    (target / "scratch.txt.new").write_text("n\n")
    (target / "sub").mkdir()
    (target / "sub/new.txt").write_text("s\n")
    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {
        "status": "unchanged",
        "violations": [],
        "touched": ["scratch.txt.new", "sub/new.txt", "zeta.txt"],
    }


def test_allowed_path_is_not_tracked_removed_or_touched(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    (target / "notes.txt").write_bytes(NOTES_V1)
    (target / "notes.txt.orig").write_text("orig v1\n")
    (target / "scratch.txt").write_text("scratch\n")
    before = _snap(tmp_path, target, env)
    (target / "notes.txt").write_bytes(NOTES_V2)
    (target / "notes.txt.orig").write_text("orig v2\n")
    (target / "scratch.txt").unlink()
    (target / "new.txt").write_text("n\n")
    (target / "new.txt.extra").write_text("e\n")

    code, report = _compare(
        tmp_path,
        target,
        before,
        env,
        allow=("notes.txt", "scratch.txt", "new.txt"),
    )
    assert code == 1
    assert [(v["kind"], v["path"]) for v in report["violations"]] == [
        ("tracked", "notes.txt.orig"),
    ]
    assert report["touched"] == ["new.txt.extra"]

    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    assert [(v["kind"], v["path"]) for v in report["violations"]] == [
        ("tracked", "notes.txt"),
        ("tracked", "notes.txt.orig"),
        ("untracked-removed", "scratch.txt"),
    ]
    assert report["touched"] == ["new.txt", "new.txt.extra"]


def test_allow_accepts_leading_dot_slash(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    (target / "notes.txt").write_bytes(NOTES_V1)
    (target / "scratch.txt").write_text("scratch\n")
    before = _snap(tmp_path, target, env)
    (target / "notes.txt").write_bytes(NOTES_V2)
    (target / "scratch.txt").unlink()

    code, report = _compare(
        tmp_path, target, before, env, allow=("./notes.txt", "./scratch.txt")
    )
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}


@pytest.mark.parametrize("entry", ["/abs/f", "../f", "a/../f", ".", ".//abs/f"])
def test_allow_rejects_absolute_and_parent_paths(tmp_path, template_target, entry):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    result = _run(tmp_path, env, "compare", str(target), str(before), "--allow", entry)
    _assert_exit2(result)
    assert entry in result.stderr


def test_allow_directory_exempts_its_removed_contents(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    (target / ".gitignore").write_text("igndir/\n")
    _git(target, env, "add", ".gitignore")
    _git(target, env, "commit", "-q", "-m", "add gitignore")
    (target / "igndir").mkdir()
    (target / "igndir" / "f").write_text("f\n")
    (target / "igndir" / "sub").mkdir()
    (target / "igndir" / "sub" / "g").write_text("g\n")
    (target / "untdir").mkdir()
    (target / "untdir" / "f").write_text("f\n")
    (target / "untdir" / "sub").mkdir()
    (target / "untdir" / "sub" / "g").write_text("g\n")
    before = _snap(tmp_path, target, env)

    shutil.rmtree(target / "igndir")
    shutil.rmtree(target / "untdir")

    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    kinds = {v["kind"] for v in report["violations"]}
    assert "ignored-removed" in kinds
    assert "untracked-removed" in kinds

    for allow in (("igndir", "untdir"), ("igndir/", "untdir/")):
        code, report = _compare(tmp_path, target, before, env, allow=allow)
        assert code == 0
        assert report == {"status": "unchanged", "violations": [], "touched": []}


def test_allow_prefix_matches_whole_components_only(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    (target / ".gitignore").write_text("igndir/\n")
    _git(target, env, "add", ".gitignore")
    _git(target, env, "commit", "-q", "-m", "add gitignore")
    (target / "igndir").mkdir()
    (target / "igndir" / "f").write_text("f\n")
    before = _snap(tmp_path, target, env)
    shutil.rmtree(target / "igndir")

    # "ign" is a prefix of "igndir" but not a whole path component: it must
    # not exempt anything under igndir.
    code, report = _compare(tmp_path, target, before, env, allow=("ign",))
    assert code == 1
    assert any(
        v["kind"] == "ignored-removed" and v.get("path", "").startswith("igndir")
        for v in report["violations"]
    )

    code, report = _compare(tmp_path, target, before, env, allow=("igndir",))
    assert code == 0
    assert report["violations"] == []

    # An exact file path exempts that file only, not a same-prefix sibling.
    before2 = _snap(tmp_path, target, env, name="before2.json")
    (target / "notes.txt").write_bytes(NOTES_V2)
    code, report = _compare(tmp_path, target, before2, env, allow=("notes.txt",))
    assert code == 0
    assert report["violations"] == []

    code, report = _compare(tmp_path, target, before2, env, allow=("notes",))
    assert code == 1
    assert [(v["kind"], v["path"]) for v in report["violations"]] == [
        ("tracked", "notes.txt"),
    ]


def test_restore_commands_put_refs_back(tmp_path, template_target):
    target, env = _copy_target(template_target, tmp_path)
    before = _snap(tmp_path, target, env)
    _git(target, env, "tag", "v9")
    _git(target, env, "branch", "side")
    moved = _git(
        target, env, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "remote"
    )
    _git(target, env, "update-ref", "refs/remotes/origin/master", moved)

    code, report = _compare(tmp_path, target, before, env)
    assert code == 1
    violations = report["violations"]
    assert sorted(v["ref"] for v in violations) == [
        "refs/heads/side",
        "refs/remotes/origin/master",
        "refs/tags/v9",
    ]
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    for v in violations:
        subprocess.run(["bash", "-c", v["restore"]], cwd=outside, env=env, check=True)

    code, report = _compare(tmp_path, target, before, env)
    assert code == 0
    assert report == {"status": "unchanged", "violations": [], "touched": []}


def _del_head_commit(s):
    del s["head"]["commit"]
    return s


def _empty_head(s):
    s["head"] = {}
    return s


def _head_ref_wrong_type(s):
    s["head"]["ref"] = 1
    return s


def _first_ref_id_wrong_type(s):
    name = sorted(s["refs"])[0]
    s["refs"][name] = 7
    return s


def _dirty_value_wrong_type(s):
    s["dirty"]["notes.txt"] = 1
    return s


def _untracked_element_wrong_type(s):
    s["untracked"] = ["scratch.txt", 1]
    return s


def _ignored_element_wrong_type(s):
    s["ignored"] = [1]
    return s


def _worktrees_element_wrong_type(s):
    s["worktrees"] = [1]
    return s


def _worktree_heads_value_wrong_type(s):
    s["worktree_heads"] = {"x": 1}
    return s


def _first_gitdir_value_wrong_type(s):
    name = sorted(s["gitdir"])[0]
    s["gitdir"][name] = []
    return s


def _negative_ignored_overflow(s):
    s["ignored_overflow"] = -1
    return s


def _empty_submodule_snapshot(s):
    s["submodules"] = {"sub": {}}
    return s


def _submodule_with_malformed_ref(s):
    nested = _first_ref_id_wrong_type(copy.deepcopy(s))
    s["submodules"] = {"sub": nested}
    return s


MALFORMED_NESTED_CASES = [
    (_del_head_commit, "head"),
    (_empty_head, "head"),
    (_head_ref_wrong_type, "head"),
    (_first_ref_id_wrong_type, None),
    (_dirty_value_wrong_type, "dirty"),
    (_untracked_element_wrong_type, "untracked"),
    (_ignored_element_wrong_type, "ignored"),
    (_worktrees_element_wrong_type, "worktrees"),
    (_worktree_heads_value_wrong_type, "worktree_heads"),
    (_first_gitdir_value_wrong_type, "gitdir"),
    (_negative_ignored_overflow, "ignored_overflow"),
    (_empty_submodule_snapshot, "submodules"),
    (_submodule_with_malformed_ref, "submodules"),
]


@pytest.mark.parametrize(
    "mutate,expected_field",
    MALFORMED_NESTED_CASES,
    ids=[fn.__name__ for fn, _ in MALFORMED_NESTED_CASES],
)
def test_malformed_nested_snapshot_field_is_rejected_by_name(
    tmp_path, template_target, mutate, expected_field
):
    target, env = _copy_target(template_target, tmp_path)
    (target / "scratch.txt").write_text("scratch\n")
    (target / "notes.txt").write_bytes(NOTES_V2)
    before = _snap(tmp_path, target, env)
    snapshot = json.loads(before.read_text())
    assert snapshot["untracked"] == ["scratch.txt"]
    assert len(snapshot["dirty"]) == 1

    malformed_data = mutate(copy.deepcopy(snapshot))
    malformed = tmp_path / "snaps" / f"nested-{mutate.__name__}.json"
    malformed.parent.mkdir(exist_ok=True)
    malformed.write_text(json.dumps(malformed_data))

    result = _run(tmp_path, env, "compare", str(target), str(malformed))
    _assert_exit2(result)
    assert result.stdout == ""
    if expected_field is None:
        expected_line = f"target_snapshot: snapshot {malformed} has a malformed ref"
    else:
        expected_line = (
            f"target_snapshot: snapshot {malformed} is malformed: {expected_field}"
        )
    assert result.stderr.strip() == expected_line
