"""Tests for Git operations tool."""
import os
from pathlib import Path
import pytest
from unittest.mock import patch, MagicMock

from src.agent.tools.git_ops import (
    git_init,
    git_status,
    git_add,
    git_commit,
    git_log
)


class TestGitInit:
    """Tests for git_init function."""

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_init_new_repo(self, mock_execute, tmp_path):
        """Test initializing a new git repository."""
        mock_execute.return_value = (0, "Initialized empty Git repository", "")

        success, error = git_init(str(tmp_path))

        assert success is True
        assert error is None
        mock_execute.assert_called_once()
        assert "git init" in mock_execute.call_args[0][0]

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_init_already_initialized(self, mock_execute, tmp_path):
        """Test initializing an already initialized repository."""
        # Git init returns success even if already initialized
        mock_execute.return_value = (0, "Reinitialized existing Git repository", "")

        success, error = git_init(str(tmp_path))

        assert success is True
        assert error is None

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_init_permission_error(self, mock_execute, tmp_path):
        """Test git init with permission error."""
        mock_execute.return_value = (1, "", "Permission denied")

        success, error = git_init(str(tmp_path))

        assert success is False
        assert error is not None

    def test_git_init_nonexistent_directory(self):
        """Test git init on non-existent directory."""
        success, error = git_init("/nonexistent/directory")

        assert success is False
        assert error is not None


class TestGitStatus:
    """Tests for git_status function."""

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_status_clean(self, mock_execute, tmp_path):
        """Test git status on clean repository."""
        mock_execute.return_value = (0, "nothing to commit, working tree clean", "")

        success, status, error = git_status(str(tmp_path))

        assert success is True
        assert "clean" in status
        assert error is None

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_status_with_changes(self, mock_execute, tmp_path):
        """Test git status with uncommitted changes."""
        mock_execute.return_value = (0, "Changes not staged for commit:\nmodified: file.txt", "")

        success, status, error = git_status(str(tmp_path))

        assert success is True
        assert "modified" in status
        assert error is None

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_status_not_a_repo(self, mock_execute, tmp_path):
        """Test git status on directory that's not a git repo."""
        mock_execute.return_value = (128, "", "not a git repository")

        success, status, error = git_status(str(tmp_path))

        assert success is False
        assert error is not None

    def test_git_status_nonexistent_directory(self):
        """Test git status on non-existent directory."""
        success, status, error = git_status("/nonexistent/directory")

        assert success is False
        assert error is not None


class TestGitAdd:
    """Tests for git_add function."""

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_add_all(self, mock_execute, tmp_path):
        """Test adding all files."""
        mock_execute.return_value = (0, "", "")

        success, error = git_add(str(tmp_path))

        assert success is True
        assert error is None
        assert "git add ." in mock_execute.call_args[0][0]

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_add_specific_files(self, mock_execute, tmp_path):
        """Test adding specific files."""
        mock_execute.return_value = (0, "", "")

        files = ["file1.txt", "file2.py"]
        success, error = git_add(str(tmp_path), files=files)

        assert success is True
        assert error is None
        cmd = mock_execute.call_args[0][0]
        assert "file1.txt" in cmd
        assert "file2.py" in cmd

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_add_failure(self, mock_execute, tmp_path):
        """Test git add failure."""
        mock_execute.return_value = (1, "", "error adding files")

        success, error = git_add(str(tmp_path))

        assert success is False
        assert error is not None


class TestGitCommit:
    """Tests for git_commit function."""

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_commit_success(self, mock_execute, tmp_path):
        """Test successful commit."""
        mock_execute.return_value = (0, "[main abc123] test commit", "")

        success, commit_hash, error = git_commit(str(tmp_path), "test commit")

        assert success is True
        assert commit_hash is not None
        assert error is None

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_commit_multiline_message(self, mock_execute, tmp_path):
        """Test commit with multiline message."""
        mock_execute.return_value = (0, "[main abc123] commit", "")

        message = "First line\n\nDetailed description\nwith multiple lines"
        success, commit_hash, error = git_commit(str(tmp_path), message)

        assert success is True
        cmd = mock_execute.call_args[0][0]
        # Should handle multiline messages properly
        assert "git commit" in cmd

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_commit_empty_message(self, mock_execute, tmp_path):
        """Test commit with empty message."""
        success, commit_hash, error = git_commit(str(tmp_path), "")

        assert success is False
        assert error is not None

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_commit_nothing_to_commit(self, mock_execute, tmp_path):
        """Test commit when there's nothing to commit."""
        mock_execute.return_value = (1, "", "nothing to commit")

        success, commit_hash, error = git_commit(str(tmp_path), "test")

        assert success is False
        assert error is not None


class TestGitLog:
    """Tests for git_log function."""

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_log_success(self, mock_execute, tmp_path):
        """Test getting git log."""
        log_output = """abc123 2024-01-01 12:00:00 First commit
def456 2024-01-01 13:00:00 Second commit
ghi789 2024-01-01 14:00:00 Third commit"""
        mock_execute.return_value = (0, log_output, "")

        success, commits, error = git_log(str(tmp_path))

        assert success is True
        assert len(commits) > 0
        assert error is None

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_log_with_count(self, mock_execute, tmp_path):
        """Test getting limited number of commits."""
        log_output = "abc123 2024-01-01 12:00:00 Commit"
        mock_execute.return_value = (0, log_output, "")

        success, commits, error = git_log(str(tmp_path), count=1)

        assert success is True
        cmd = mock_execute.call_args[0][0]
        assert "-1" in cmd or "-n 1" in cmd or "max-count=1" in cmd

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_log_empty_repo(self, mock_execute, tmp_path):
        """Test git log on repository with no commits."""
        mock_execute.return_value = (128, "", "does not have any commits yet")

        success, commits, error = git_log(str(tmp_path))

        # Should handle gracefully
        assert success is False or commits == []

    @patch('src.agent.tools.git_ops.execute_command')
    def test_git_log_not_a_repo(self, mock_execute, tmp_path):
        """Test git log on non-repository."""
        mock_execute.return_value = (128, "", "not a git repository")

        success, commits, error = git_log(str(tmp_path))

        assert success is False
        assert error is not None
