"""Tests for Git repository manager."""
import os
from pathlib import Path
import pytest
from unittest.mock import patch, MagicMock, call

from src.agent.git_manager import GitManager


class TestGitManagerInit:
    """Tests for GitManager initialization."""

    def test_init_creates_manager(self, tmp_path):
        """Test creating a GitManager instance."""
        gm = GitManager(str(tmp_path), "test-workplan")

        assert gm.base_directory == str(tmp_path)
        assert gm.workplan_id == "test-workplan"

    def test_init_expands_tilde(self):
        """Test that ~ in path is expanded."""
        gm = GitManager("~/test", "test-workplan")

        assert "~" not in gm.base_directory


class TestInitializeRepo:
    """Tests for initialize_repo method."""

    @patch('src.agent.git_manager.git_init')
    @patch('src.agent.git_manager.write_file')
    def test_initialize_repo_creates_isolated_repo(self, mock_write, mock_git_init, tmp_path):
        """Test that initialize_repo creates isolated git repo."""
        mock_git_init.return_value = (True, None)
        mock_write.return_value = (True, None)

        gm = GitManager(str(tmp_path), "test-workplan")
        result = gm.initialize_repo()

        assert result is True
        # Should initialize git in base_directory
        mock_git_init.assert_called_once_with(str(tmp_path))

    @patch('src.agent.git_manager.git_init')
    @patch('src.agent.git_manager.write_file')
    def test_initialize_repo_creates_gitignore(self, mock_write, mock_git_init, tmp_path):
        """Test that .gitignore is created."""
        mock_git_init.return_value = (True, None)
        mock_write.return_value = (True, None)

        gm = GitManager(str(tmp_path), "test-workplan")
        gm.initialize_repo()

        # Should create .gitignore
        assert mock_write.called
        call_args = mock_write.call_args[0]
        assert ".gitignore" in call_args[0]
        # Should include common patterns
        gitignore_content = call_args[1]
        assert "venv/" in gitignore_content
        assert "__pycache__/" in gitignore_content
        assert ("*.pyc" in gitignore_content or "*.py[cod]" in gitignore_content)

    @patch('src.agent.git_manager.git_init')
    @patch('src.agent.git_manager.write_file')
    def test_initialize_repo_handles_failure(self, mock_write, mock_git_init, tmp_path):
        """Test handling git init failure."""
        mock_git_init.return_value = (False, "Permission denied")
        mock_write.return_value = (True, None)

        gm = GitManager(str(tmp_path), "test-workplan")
        result = gm.initialize_repo()

        assert result is False

    @patch('src.agent.git_manager.git_init')
    @patch('src.agent.git_manager.write_file')
    def test_initialize_repo_idempotent(self, mock_write, mock_git_init, tmp_path):
        """Test that initialize_repo can be called multiple times."""
        mock_git_init.return_value = (True, None)
        mock_write.return_value = (True, None)

        gm = GitManager(str(tmp_path), "test-workplan")
        result1 = gm.initialize_repo()
        result2 = gm.initialize_repo()

        assert result1 is True
        assert result2 is True


class TestCommitTask:
    """Tests for commit_task method."""

    @patch('src.agent.git_manager.git_add')
    @patch('src.agent.git_manager.git_commit')
    def test_commit_task_creates_commit(self, mock_commit, mock_add, tmp_path):
        """Test committing a task."""
        mock_add.return_value = (True, None)
        mock_commit.return_value = (True, "abc123", None)

        gm = GitManager(str(tmp_path), "test-workplan")
        result = gm.commit_task("task-1", "Implement feature X", ["file1.py", "file2.py"])

        assert result is True
        mock_add.assert_called_once()
        mock_commit.assert_called_once()

    @patch('src.agent.git_manager.git_add')
    @patch('src.agent.git_manager.git_commit')
    def test_commit_task_message_format(self, mock_commit, mock_add, tmp_path):
        """Test commit message format."""
        mock_add.return_value = (True, None)
        mock_commit.return_value = (True, "abc123", None)

        gm = GitManager(str(tmp_path), "test-workplan")
        gm.commit_task("task-1", "Implement feature X", ["file1.py", "file2.py"])

        # Check commit message format
        call_args = mock_commit.call_args[0]
        message = call_args[1]
        assert "task-1" in message
        assert "Implement feature X" in message
        assert "file1.py" in message
        assert "file2.py" in message

    @patch('src.agent.git_manager.git_add')
    @patch('src.agent.git_manager.git_commit')
    def test_commit_task_handles_add_failure(self, mock_commit, mock_add, tmp_path):
        """Test handling git add failure."""
        mock_add.return_value = (False, "error adding files")

        gm = GitManager(str(tmp_path), "test-workplan")
        result = gm.commit_task("task-1", "Test", [])

        assert result is False
        # Should not attempt commit if add failed
        mock_commit.assert_not_called()

    @patch('src.agent.git_manager.git_add')
    @patch('src.agent.git_manager.git_commit')
    def test_commit_task_handles_commit_failure(self, mock_commit, mock_add, tmp_path):
        """Test handling git commit failure."""
        mock_add.return_value = (True, None)
        mock_commit.return_value = (False, None, "nothing to commit")

        gm = GitManager(str(tmp_path), "test-workplan")
        result = gm.commit_task("task-1", "Test", [])

        assert result is False


class TestCommitWorkplanCompletion:
    """Tests for commit_workplan_completion method."""

    @patch('src.agent.git_manager.git_add')
    @patch('src.agent.git_manager.git_commit')
    def test_commit_workplan_completion(self, mock_commit, mock_add, tmp_path):
        """Test committing workplan completion."""
        mock_add.return_value = (True, None)
        mock_commit.return_value = (True, "abc123", None)

        gm = GitManager(str(tmp_path), "test-workplan")
        result = gm.commit_workplan_completion("All tasks completed successfully")

        assert result is True
        mock_add.assert_called_once()
        mock_commit.assert_called_once()

    @patch('src.agent.git_manager.git_add')
    @patch('src.agent.git_manager.git_commit')
    def test_commit_workplan_completion_message(self, mock_commit, mock_add, tmp_path):
        """Test completion commit message format."""
        mock_add.return_value = (True, None)
        mock_commit.return_value = (True, "abc123", None)

        gm = GitManager(str(tmp_path), "test-workplan")
        gm.commit_workplan_completion("All tasks completed")

        call_args = mock_commit.call_args[0]
        message = call_args[1]
        assert "completion" in message.lower() or "completed" in message.lower()
        assert "test-workplan" in message


class TestGetCommitHistory:
    """Tests for get_commit_history method."""

    @patch('src.agent.git_manager.git_log')
    def test_get_commit_history_success(self, mock_log, tmp_path):
        """Test getting commit history."""
        mock_log.return_value = (
            True,
            [
                "abc123 2024-01-01 12:00:00 +0000 First commit",
                "def456 2024-01-01 13:00:00 +0000 Second commit"
            ],
            None
        )

        gm = GitManager(str(tmp_path), "test-workplan")
        commits = gm.get_commit_history()

        assert len(commits) == 2
        assert commits[0]["hash"] == "abc123"
        assert commits[1]["hash"] == "def456"

    @patch('src.agent.git_manager.git_log')
    def test_get_commit_history_empty_repo(self, mock_log, tmp_path):
        """Test getting history from empty repo."""
        mock_log.return_value = (True, [], None)

        gm = GitManager(str(tmp_path), "test-workplan")
        commits = gm.get_commit_history()

        assert commits == []

    @patch('src.agent.git_manager.git_log')
    def test_get_commit_history_failure(self, mock_log, tmp_path):
        """Test handling git log failure."""
        mock_log.return_value = (False, [], "not a git repository")

        gm = GitManager(str(tmp_path), "test-workplan")
        commits = gm.get_commit_history()

        assert commits == []


class TestVerifySafeDirectory:
    """Tests for _verify_safe_directory method."""

    def test_verify_safe_directory_inside_base(self, tmp_path):
        """Test that paths inside base_directory are allowed."""
        gm = GitManager(str(tmp_path), "test-workplan")

        # Path inside base directory
        safe_path = tmp_path / "subdir" / "file.txt"
        result = gm._verify_safe_directory(str(safe_path))

        assert result is True

    def test_verify_safe_directory_outside_base(self, tmp_path):
        """Test that paths outside base_directory are rejected."""
        gm = GitManager(str(tmp_path), "test-workplan")

        # Path outside base directory
        unsafe_path = "/etc/passwd"
        result = gm._verify_safe_directory(unsafe_path)

        assert result is False

    def test_verify_safe_directory_parent_traversal(self, tmp_path):
        """Test that parent directory traversal is blocked."""
        subdir = tmp_path / "subdir"
        subdir.mkdir()

        gm = GitManager(str(subdir), "test-workplan")

        # Try to traverse to parent
        unsafe_path = str(subdir / ".." / ".." / "etc" / "passwd")
        result = gm._verify_safe_directory(unsafe_path)

        assert result is False

    def test_verify_safe_directory_base_itself(self, tmp_path):
        """Test that base_directory itself is allowed."""
        gm = GitManager(str(tmp_path), "test-workplan")

        result = gm._verify_safe_directory(str(tmp_path))

        assert result is True
