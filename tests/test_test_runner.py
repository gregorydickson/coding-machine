"""Tests for test runner tool."""
import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path

from src.agent.tools.test_runner import run_tests, detect_test_framework


class TestDetectTestFramework:
    """Tests for test framework detection."""

    def test_detect_pytest_with_pytest_ini(self, tmp_path):
        """Test detecting pytest via pytest.ini."""
        (tmp_path / "pytest.ini").write_text("[pytest]")

        framework = detect_test_framework(str(tmp_path))

        assert framework == "pytest"

    def test_detect_pytest_with_pyproject(self, tmp_path):
        """Test detecting pytest via pyproject.toml."""
        (tmp_path / "pyproject.toml").write_text("[tool.pytest]")

        framework = detect_test_framework(str(tmp_path))

        assert framework == "pytest"

    def test_detect_jest_with_package_json(self, tmp_path):
        """Test detecting jest via package.json."""
        pkg_json = '{"scripts": {"test": "jest"}, "devDependencies": {"jest": "^29.0.0"}}'
        (tmp_path / "package.json").write_text(pkg_json)

        framework = detect_test_framework(str(tmp_path))

        assert framework == "jest"

    def test_detect_default_to_pytest(self, tmp_path):
        """Test defaulting to pytest when ambiguous."""
        framework = detect_test_framework(str(tmp_path))

        assert framework == "pytest"

    def test_detect_pytest_with_tests_directory(self, tmp_path):
        """Test detecting pytest when tests/ directory exists."""
        (tmp_path / "tests").mkdir()
        (tmp_path / "tests" / "test_something.py").write_text("def test_x(): pass")

        framework = detect_test_framework(str(tmp_path))

        assert framework == "pytest"


class TestRunTests:
    """Tests for run_tests function."""

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_pytest_success(self, mock_detect, mock_execute, tmp_path):
        """Test running pytest tests successfully."""
        mock_detect.return_value = "pytest"
        mock_execute.return_value = (
            0,
            "===== 5 passed in 0.10s =====",
            ""
        )

        result = run_tests(str(tmp_path))

        assert result["success"] is True
        assert result["framework"] == "pytest"
        assert result["passed"] >= 0
        assert result["failed"] == 0

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_pytest_failure(self, mock_detect, mock_execute, tmp_path):
        """Test running pytest tests with failures."""
        mock_detect.return_value = "pytest"
        mock_execute.return_value = (
            1,
            "===== 3 passed, 2 failed in 0.10s =====\nFAILED tests/test_foo.py::test_bar - assert False",
            ""
        )

        result = run_tests(str(tmp_path))

        assert result["success"] is False
        assert result["failed"] > 0
        assert len(result["errors"]) > 0

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_specific_test_path(self, mock_detect, mock_execute, tmp_path):
        """Test running specific test file."""
        mock_detect.return_value = "pytest"
        mock_execute.return_value = (0, "===== 1 passed in 0.10s =====", "")

        result = run_tests(str(tmp_path), test_path="tests/test_specific.py")

        assert result["success"] is True
        cmd = mock_execute.call_args[0][0]
        assert "test_specific.py" in cmd

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_pytest_parse_counts(self, mock_detect, mock_execute, tmp_path):
        """Test parsing pytest test counts."""
        mock_detect.return_value = "pytest"
        mock_execute.return_value = (
            0,
            "collected 10 items\n===== 8 passed, 2 skipped in 0.10s =====",
            ""
        )

        result = run_tests(str(tmp_path))

        assert result["total"] >= 8
        assert result["passed"] == 8

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_pytest_extract_errors(self, mock_detect, mock_execute, tmp_path):
        """Test extracting error messages from pytest output."""
        mock_detect.return_value = "pytest"
        output = """
FAILED tests/test_foo.py::test_bar - AssertionError: assert 1 == 2
FAILED tests/test_baz.py::test_qux - KeyError: 'missing_key'
===== 0 passed, 2 failed in 0.10s =====
        """
        mock_execute.return_value = (1, output, "")

        result = run_tests(str(tmp_path))

        assert result["success"] is False
        assert len(result["errors"]) >= 2
        assert any("AssertionError" in error for error in result["errors"])
        assert any("KeyError" in error for error in result["errors"])

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_jest_success(self, mock_detect, mock_execute, tmp_path):
        """Test running jest tests successfully."""
        mock_detect.return_value = "jest"
        mock_execute.return_value = (
            0,
            "PASS  tests/example.test.js\nTests: 5 passed, 5 total",
            ""
        )

        result = run_tests(str(tmp_path))

        assert result["success"] is True
        assert result["framework"] == "jest"
        assert result["passed"] >= 0

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_test_discovery_failure(self, mock_detect, mock_execute, tmp_path):
        """Test handling test discovery failures."""
        mock_detect.return_value = "pytest"
        mock_execute.return_value = (
            4,
            "",
            "ERROR: file or directory not found: tests/"
        )

        result = run_tests(str(tmp_path))

        assert result["success"] is False
        assert "errors" in result
        assert len(result["errors"]) > 0

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_includes_full_output(self, mock_detect, mock_execute, tmp_path):
        """Test that full output is included in results."""
        mock_detect.return_value = "pytest"
        test_output = "detailed test output with multiple lines"
        mock_execute.return_value = (0, test_output, "")

        result = run_tests(str(tmp_path))

        assert "output" in result
        assert test_output in result["output"]

    @patch('src.agent.tools.test_runner.execute_command')
    @patch('src.agent.tools.test_runner.detect_test_framework')
    def test_run_tests_handles_timeout(self, mock_detect, mock_execute, tmp_path):
        """Test handling command timeout."""
        mock_detect.return_value = "pytest"
        mock_execute.return_value = (-1, "", "Command timed out")

        result = run_tests(str(tmp_path))

        assert result["success"] is False
        assert len(result["errors"]) > 0
