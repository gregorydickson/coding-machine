"""Tests for file operations tool."""
import tempfile
import os
from pathlib import Path
import pytest

from src.agent.tools.file_ops import read_file, write_file


class TestReadFile:
    """Tests for read_file function."""

    def test_read_file_success(self, tmp_path):
        """Test reading an existing file."""
        test_file = tmp_path / "test.txt"
        content = "Hello, World!"
        test_file.write_text(content)

        success, result, error = read_file(str(test_file))

        assert success is True
        assert result == content
        assert error is None

    def test_read_file_not_found(self):
        """Test reading a non-existent file."""
        success, result, error = read_file("/nonexistent/file.txt")

        assert success is False
        assert result is None
        assert "not found" in error.lower() or "does not exist" in error.lower()

    def test_read_file_permission_error(self, tmp_path):
        """Test reading a file without permission."""
        test_file = tmp_path / "noperm.txt"
        test_file.write_text("content")
        os.chmod(test_file, 0o000)

        success, result, error = read_file(str(test_file))

        # Restore permissions for cleanup
        os.chmod(test_file, 0o644)

        assert success is False
        assert result is None
        assert error is not None

    def test_read_file_with_tilde(self, tmp_path, monkeypatch):
        """Test that ~ is expanded in file paths."""
        # Create a file in temp directory
        test_file = tmp_path / "test.txt"
        test_file.write_text("content")

        # Mock expanduser to return our temp path
        monkeypatch.setattr(Path, "expanduser", lambda self: tmp_path / "test.txt")

        success, result, error = read_file("~/test.txt")

        assert success is True
        assert result == "content"

    def test_read_file_unicode(self, tmp_path):
        """Test reading a file with unicode content."""
        test_file = tmp_path / "unicode.txt"
        content = "Hello 世界 🌍"
        test_file.write_text(content, encoding='utf-8')

        success, result, error = read_file(str(test_file))

        assert success is True
        assert result == content


class TestWriteFile:
    """Tests for write_file function."""

    def test_write_file_success(self, tmp_path):
        """Test writing to a new file."""
        test_file = tmp_path / "test.txt"
        content = "Hello, World!"

        success, error = write_file(str(test_file), content)

        assert success is True
        assert error is None
        assert test_file.read_text() == content

    def test_write_file_creates_parent_directories(self, tmp_path):
        """Test that parent directories are created."""
        test_file = tmp_path / "subdir" / "nested" / "test.txt"
        content = "content"

        success, error = write_file(str(test_file), content)

        assert success is True
        assert error is None
        assert test_file.read_text() == content

    def test_write_file_overwrites_existing(self, tmp_path):
        """Test overwriting an existing file."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("old content")

        new_content = "new content"
        success, error = write_file(str(test_file), new_content)

        assert success is True
        assert error is None
        assert test_file.read_text() == new_content

    def test_write_file_permission_error(self, tmp_path):
        """Test writing to a file without permission."""
        test_dir = tmp_path / "noperm"
        test_dir.mkdir()
        os.chmod(test_dir, 0o444)

        test_file = test_dir / "test.txt"
        success, error = write_file(str(test_file), "content")

        # Restore permissions for cleanup
        os.chmod(test_dir, 0o755)

        assert success is False
        assert error is not None

    def test_write_file_with_tilde(self, tmp_path, monkeypatch):
        """Test that ~ is expanded in file paths."""
        test_file = tmp_path / "test.txt"

        # Mock expanduser to return our temp path
        monkeypatch.setattr(Path, "expanduser", lambda self: test_file)

        success, error = write_file("~/test.txt", "content")

        assert success is True
        assert test_file.read_text() == "content"

    def test_write_file_unicode(self, tmp_path):
        """Test writing unicode content."""
        test_file = tmp_path / "unicode.txt"
        content = "Hello 世界 🌍"

        success, error = write_file(str(test_file), content)

        assert success is True
        assert test_file.read_text() == content

    def test_write_file_shows_diff(self, tmp_path, caplog):
        """Test that write_file logs a diff."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("line 1\nline 2\n")

        import logging
        caplog.set_level(logging.INFO)

        success, error = write_file(str(test_file), "line 1\nline 2 modified\nline 3\n")

        assert success is True
        # Should log the file write operation
        assert any("Writing file" in record.message or "write" in record.message.lower()
                   for record in caplog.records)
