"""Tests for command execution tool."""
import time
import pytest
from unittest.mock import patch, MagicMock
import subprocess

from src.agent.tools.command import execute_command


class TestExecuteCommand:
    """Tests for execute_command function."""

    def test_execute_command_success(self):
        """Test executing a successful command."""
        exit_code, stdout, stderr = execute_command("echo 'Hello, World!'")

        assert exit_code == 0
        assert "Hello, World!" in stdout
        assert stderr == ""

    def test_execute_command_with_stderr(self):
        """Test executing a command that writes to stderr."""
        exit_code, stdout, stderr = execute_command("python3 -c 'import sys; sys.stderr.write(\"error\\n\")'")

        assert exit_code == 0
        assert "error" in stderr

    def test_execute_command_failure(self):
        """Test executing a failing command."""
        exit_code, stdout, stderr = execute_command("python3 -c 'import sys; sys.exit(1)'")

        assert exit_code == 1

    def test_execute_command_not_found(self):
        """Test executing a non-existent command."""
        exit_code, stdout, stderr = execute_command("nonexistentcommand12345")

        assert exit_code != 0

    def test_execute_command_with_working_directory(self, tmp_path):
        """Test executing a command in a specific directory."""
        # Create a test file in the temp directory
        test_file = tmp_path / "test.txt"
        test_file.write_text("content")

        exit_code, stdout, stderr = execute_command("ls test.txt", cwd=str(tmp_path))

        assert exit_code == 0
        assert "test.txt" in stdout

    def test_execute_command_timeout(self):
        """Test command timeout."""
        # Command that sleeps for 5 seconds but timeout is 1 second
        exit_code, stdout, stderr = execute_command("sleep 5", timeout=1)

        assert exit_code != 0
        assert "timeout" in stderr.lower() or "timed out" in stderr.lower()

    def test_execute_command_logs_before_execution(self, caplog):
        """Test that command is logged before execution."""
        import logging
        caplog.set_level(logging.INFO)

        execute_command("echo test")

        # Should log the command before execution
        assert any("Executing command" in record.message or "echo test" in record.message
                   for record in caplog.records)

    def test_execute_command_logs_output(self, caplog):
        """Test that stdout/stderr are logged after execution."""
        import logging
        caplog.set_level(logging.INFO)

        execute_command("echo test")

        # Should log completion
        assert any("completed" in record.message.lower() or "exit code" in record.message.lower()
                   for record in caplog.records)

    def test_execute_command_multiline_output(self):
        """Test command with multiline output."""
        exit_code, stdout, stderr = execute_command("python3 -c 'print(\"line1\\nline2\\nline3\")'")

        assert exit_code == 0
        assert "line1" in stdout
        assert "line2" in stdout
        assert "line3" in stdout

    def test_execute_command_with_quotes(self):
        """Test command with quoted strings."""
        exit_code, stdout, stderr = execute_command('python3 -c "print(\\"quoted\\")"')

        assert exit_code == 0
        assert "quoted" in stdout
