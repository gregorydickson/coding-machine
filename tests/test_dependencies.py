"""Tests for dependency detection and installation tool."""
import os
from pathlib import Path
import pytest
from unittest.mock import patch, MagicMock

from src.agent.tools.dependencies import (
    detect_dependencies,
    validate_package_name,
    install_dependencies
)


class TestDetectDependencies:
    """Tests for detect_dependencies function."""

    def test_detect_python_requirements(self, tmp_path):
        """Test detecting requirements.txt."""
        req_file = tmp_path / "requirements.txt"
        req_file.write_text("pytest>=7.0.0\nrequests>=2.28.0\n")

        manager, dep_file = detect_dependencies(str(tmp_path))

        assert manager == "pip"
        assert "requirements.txt" in dep_file

    def test_detect_python_pyproject(self, tmp_path):
        """Test detecting pyproject.toml."""
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text("[tool.poetry]\nname = 'test'\n")

        manager, dep_file = detect_dependencies(str(tmp_path))

        assert manager == "poetry"
        assert "pyproject.toml" in dep_file

    def test_detect_node_package_json(self, tmp_path):
        """Test detecting package.json."""
        pkg_json = tmp_path / "package.json"
        pkg_json.write_text('{"name": "test", "dependencies": {}}')

        manager, dep_file = detect_dependencies(str(tmp_path))

        assert manager in ["npm", "bun"]
        assert "package.json" in dep_file

    def test_detect_no_dependencies(self, tmp_path):
        """Test when no dependency files are found."""
        manager, dep_file = detect_dependencies(str(tmp_path))

        assert manager is None
        assert dep_file is None

    def test_detect_prefers_requirements_over_pyproject(self, tmp_path):
        """Test that requirements.txt is preferred."""
        (tmp_path / "requirements.txt").write_text("pytest\n")
        (tmp_path / "pyproject.toml").write_text("[tool.poetry]\n")

        manager, dep_file = detect_dependencies(str(tmp_path))

        assert manager == "pip"
        assert "requirements.txt" in dep_file


class TestValidatePackageName:
    """Tests for validate_package_name function."""

    def test_validate_legitimate_package(self):
        """Test validating a legitimate package name."""
        is_valid, warnings = validate_package_name("pytest")

        assert is_valid is True
        assert len(warnings) == 0

    def test_validate_package_with_version(self):
        """Test validating package with version specifier."""
        is_valid, warnings = validate_package_name("pytest>=7.0.0")

        assert is_valid is True

    def test_validate_package_with_hyphen(self):
        """Test validating package with hyphens."""
        is_valid, warnings = validate_package_name("pytest-cov")

        assert is_valid is True

    def test_validate_package_with_underscore(self):
        """Test validating package with underscores."""
        is_valid, warnings = validate_package_name("flask_cors")

        assert is_valid is True

    def test_validate_suspicious_special_characters(self):
        """Test rejecting packages with suspicious characters."""
        is_valid, warnings = validate_package_name("pack@ge!")

        assert is_valid is False

    def test_validate_typosquatting_attempt(self):
        """Test warning on potential typosquatting."""
        is_valid, warnings = validate_package_name("pytohn")

        # Should warn but might still allow
        if not is_valid:
            assert True
        else:
            assert len(warnings) > 0

    def test_validate_empty_package_name(self):
        """Test rejecting empty package names."""
        is_valid, warnings = validate_package_name("")

        assert is_valid is False

    def test_validate_package_with_path(self):
        """Test rejecting packages with path traversal."""
        is_valid, warnings = validate_package_name("../../../etc/passwd")

        assert is_valid is False


class TestInstallDependencies:
    """Tests for install_dependencies function."""

    @patch('src.agent.tools.dependencies.execute_command')
    def test_install_python_creates_venv(self, mock_execute, tmp_path):
        """Test that Python installation creates venv."""
        req_file = tmp_path / "requirements.txt"
        req_file.write_text("pytest\n")

        # Mock successful command execution
        mock_execute.return_value = (0, "Successfully installed pytest", "")

        success, venv_created, packages, warnings, error = install_dependencies(
            str(tmp_path), "pip", str(req_file)
        )

        # Should have attempted to create venv
        calls = [str(call) for call in mock_execute.call_args_list]
        assert any("venv" in str(call) for call in calls)

    @patch('src.agent.tools.dependencies.execute_command')
    @patch('src.agent.tools.dependencies.validate_package_name')
    def test_install_validates_packages(self, mock_validate, mock_execute, tmp_path):
        """Test that packages are validated before installation."""
        req_file = tmp_path / "requirements.txt"
        req_file.write_text("pytest\nmalicious-package\n")

        # First package valid, second invalid
        mock_validate.side_effect = [(True, []), (False, [])]
        mock_execute.return_value = (0, "", "")

        success, venv_created, packages, warnings, error = install_dependencies(
            str(tmp_path), "pip", str(req_file)
        )

        # Should have validated packages
        assert mock_validate.call_count >= 1

    @patch('src.agent.tools.dependencies.execute_command')
    def test_install_node_uses_bun_if_available(self, mock_execute, tmp_path):
        """Test that bun is preferred for Node projects."""
        pkg_json = tmp_path / "package.json"
        pkg_json.write_text('{"dependencies": {"express": "^4.0.0"}}')

        # Mock bun being available
        def command_side_effect(cmd, **kwargs):
            if "which bun" in cmd:
                return (0, "/usr/local/bin/bun", "")
            return (0, "installed", "")

        mock_execute.side_effect = command_side_effect

        success, venv_created, packages, warnings, error = install_dependencies(
            str(tmp_path), "npm", str(pkg_json)
        )

        # Should have checked for bun
        calls = [str(call) for call in mock_execute.call_args_list]
        assert any("bun" in str(call).lower() for call in calls)

    @patch('src.agent.tools.dependencies.execute_command')
    def test_install_handles_failure(self, mock_execute, tmp_path):
        """Test handling of installation failures."""
        req_file = tmp_path / "requirements.txt"
        req_file.write_text("pytest\n")

        # Mock failed installation
        mock_execute.return_value = (1, "", "Error installing packages")

        success, venv_created, packages, warnings, error = install_dependencies(
            str(tmp_path), "pip", str(req_file)
        )

        assert success is False
        assert error is not None

    @patch('src.agent.tools.dependencies.execute_command')
    def test_install_poetry_project(self, mock_execute, tmp_path):
        """Test installing Poetry project."""
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text("[tool.poetry]\nname = 'test'\n")

        mock_execute.return_value = (0, "installed", "")

        success, venv_created, packages, warnings, error = install_dependencies(
            str(tmp_path), "poetry", str(pyproject)
        )

        # Should use poetry install
        calls = [str(call) for call in mock_execute.call_args_list]
        assert any("poetry install" in str(call) for call in calls)

    @patch('src.agent.tools.dependencies.execute_command')
    @patch.dict(os.environ, {"VIRTUAL_ENV": "/some/venv"})
    def test_install_detects_existing_venv(self, mock_execute, tmp_path):
        """Test that existing venv is detected."""
        req_file = tmp_path / "requirements.txt"
        req_file.write_text("pytest\n")

        mock_execute.return_value = (0, "installed", "")

        success, venv_created, packages, warnings, error = install_dependencies(
            str(tmp_path), "pip", str(req_file)
        )

        # Should detect we're already in a venv
        # venv_created should be False since we didn't create it
        assert success is True
