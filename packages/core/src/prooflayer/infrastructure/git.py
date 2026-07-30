from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path

from prooflayer.domain.models import GitSnapshot


class GitCommandError(RuntimeError):
    pass


class DirtyWorktreeError(GitCommandError):
    pass


class GitService:
    def snapshot(self, repository_path: Path, ref: str = "HEAD") -> GitSnapshot:
        dirty = self._run(
            repository_path,
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            ".",
        )
        if dirty:
            raise DirtyWorktreeError(
                "selected repository path has uncommitted content; commit or stash it "
                "before indexing so evidence matches the recorded commit"
            )
        raw = self._run(
            repository_path,
            "show",
            "-s",
            "--format=%H%x00%P%x00%an%x00%aI",
            ref,
        )
        commit_sha, parents, author, committed_at = raw.split("\0", maxsplit=3)
        branch = self._run(repository_path, "rev-parse", "--abbrev-ref", ref)
        remote = self._run_optional(repository_path, "remote", "get-url", "origin")
        return GitSnapshot(
            commit_sha=commit_sha,
            parent_sha=parents.split()[0] if parents else None,
            branch=branch,
            author=author,
            committed_at=datetime.fromisoformat(committed_at),
            remote_url=remote,
        )

    def _run(self, repository_path: Path, *arguments: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(repository_path), *arguments],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        if result.returncode != 0:
            message = result.stderr.strip() or "git command failed"
            raise GitCommandError(message)
        return result.stdout.strip()

    def _run_optional(self, repository_path: Path, *arguments: str) -> str | None:
        try:
            return self._run(repository_path, *arguments)
        except GitCommandError:
            return None
