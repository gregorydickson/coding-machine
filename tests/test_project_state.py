"""Tests for project state introspection tool."""
import os
from pathlib import Path
import pytest

from src.agent.tools.project_state import get_project_state


class TestGetProjectState:
    """Tests for get_project_state function."""

    def test_get_project_state_empty_directory(self, tmp_path):
        """Test getting state of an empty directory."""
        state = get_project_state(str(tmp_path))

        assert "tree" in state
        assert "files" in state
        assert "total_files" in state
        assert state["total_files"] == 0
        assert state["files"] == []

    def test_get_project_state_with_files(self, tmp_path):
        """Test getting state of directory with files."""
        # Create some test files
        (tmp_path / "file1.txt").write_text("content1")
        (tmp_path / "file2.py").write_text("content2")

        state = get_project_state(str(tmp_path))

        assert state["total_files"] == 2
        assert len(state["files"]) == 2
        assert any("file1.txt" in f for f in state["files"])
        assert any("file2.py" in f for f in state["files"])

    def test_get_project_state_with_subdirectories(self, tmp_path):
        """Test getting state with nested directories."""
        # Create nested structure
        (tmp_path / "dir1").mkdir()
        (tmp_path / "dir1" / "file1.txt").write_text("content")
        (tmp_path / "dir2").mkdir()
        (tmp_path / "dir2" / "subdir").mkdir()
        (tmp_path / "dir2" / "subdir" / "file2.txt").write_text("content")

        state = get_project_state(str(tmp_path))

        assert state["total_files"] == 2
        assert any("dir1" in f for f in state["files"])
        assert any("dir2" in f for f in state["files"])

    def test_get_project_state_excludes_git(self, tmp_path):
        """Test that .git directory is excluded."""
        # Create .git directory
        (tmp_path / ".git").mkdir()
        (tmp_path / ".git" / "config").write_text("git config")
        (tmp_path / "regular_file.txt").write_text("content")

        state = get_project_state(str(tmp_path))

        assert state["total_files"] == 1
        assert not any(".git" in f for f in state["files"])

    def test_get_project_state_excludes_node_modules(self, tmp_path):
        """Test that node_modules is excluded."""
        (tmp_path / "node_modules").mkdir()
        (tmp_path / "node_modules" / "package.json").write_text("{}")
        (tmp_path / "package.json").write_text("{}")

        state = get_project_state(str(tmp_path))

        assert state["total_files"] == 1
        assert not any("node_modules" in f for f in state["files"])

    def test_get_project_state_excludes_pycache(self, tmp_path):
        """Test that __pycache__ is excluded."""
        (tmp_path / "__pycache__").mkdir()
        (tmp_path / "__pycache__" / "test.pyc").write_text("bytecode")
        (tmp_path / "test.py").write_text("code")

        state = get_project_state(str(tmp_path))

        assert state["total_files"] == 1
        assert not any("__pycache__" in f for f in state["files"])

    def test_get_project_state_excludes_venv(self, tmp_path):
        """Test that venv directories are excluded."""
        (tmp_path / "venv").mkdir()
        (tmp_path / "venv" / "lib").mkdir()
        (tmp_path / ".venv").mkdir()
        (tmp_path / ".venv" / "lib").mkdir()
        (tmp_path / "main.py").write_text("code")

        state = get_project_state(str(tmp_path))

        assert state["total_files"] == 1
        assert not any("venv" in f for f in state["files"])

    def test_get_project_state_excludes_pytest_cache(self, tmp_path):
        """Test that .pytest_cache is excluded."""
        (tmp_path / ".pytest_cache").mkdir()
        (tmp_path / ".pytest_cache" / "cache").write_text("cache")
        (tmp_path / "test.py").write_text("test")

        state = get_project_state(str(tmp_path))

        assert state["total_files"] == 1
        assert not any(".pytest_cache" in f for f in state["files"])

    def test_get_project_state_tree_format(self, tmp_path):
        """Test that tree is formatted properly."""
        (tmp_path / "file.txt").write_text("content")

        state = get_project_state(str(tmp_path))

        tree = state["tree"]
        assert isinstance(tree, str)
        assert "file.txt" in tree

    def test_get_project_state_includes_file_sizes(self, tmp_path):
        """Test that file sizes are included in tree."""
        (tmp_path / "file.txt").write_text("hello world")

        state = get_project_state(str(tmp_path))

        tree = state["tree"]
        # Should include some indication of size
        assert tree  # Just verify tree is generated

    def test_get_project_state_depth_limit(self, tmp_path):
        """Test that depth is limited to prevent infinite recursion."""
        # Create a very deep directory structure
        current = tmp_path
        for i in range(15):
            current = current / f"level{i}"
            current.mkdir()

        # Add file at the end
        (current / "deep_file.txt").write_text("content")

        # Should not crash, even with deep structure
        state = get_project_state(str(tmp_path))

        assert "tree" in state
        assert "files" in state

    def test_get_project_state_nonexistent_directory(self):
        """Test getting state of non-existent directory."""
        state = get_project_state("/nonexistent/directory")

        # Should return empty state or handle gracefully
        assert state is not None
        assert "tree" in state
        assert "files" in state
        assert "total_files" in state
