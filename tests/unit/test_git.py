import subprocess
from pathlib import Path

from prooflayer.infrastructure.git import GitService


def test_git_snapshot_is_commit_aware(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "ProofLayer Test"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "prooflayer-test@example.invalid"],
        cwd=tmp_path,
        check=True,
    )
    (tmp_path / "source.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "source.py"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "test fixture"], cwd=tmp_path, check=True)

    snapshot = GitService().snapshot(tmp_path)

    assert len(snapshot.commit_sha) == 40
    assert snapshot.branch
    assert snapshot.author == "ProofLayer Test"
    assert snapshot.committed_at.tzinfo is not None


def test_git_snapshot_rejects_dirty_selected_path(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "ProofLayer Test"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "prooflayer-test@example.invalid"],
        cwd=tmp_path,
        check=True,
    )
    (tmp_path / "source.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "source.py"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "test fixture"], cwd=tmp_path, check=True)
    (tmp_path / "source.py").write_text("VALUE = 2\n", encoding="utf-8")

    from prooflayer.infrastructure.git import DirtyWorktreeError

    try:
        GitService().snapshot(tmp_path)
    except DirtyWorktreeError as error:
        assert "uncommitted content" in str(error)
    else:
        raise AssertionError("dirty worktree should not produce immutable evidence")
