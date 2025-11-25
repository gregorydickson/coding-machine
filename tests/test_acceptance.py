"""Tests for acceptance criteria validator."""
import pytest
from unittest.mock import Mock, MagicMock
from pathlib import Path
from src.agent.executor.acceptance import (
    AcceptanceValidator,
    Criterion,
    ValidationResult,
    AcceptanceResult,
)
from src.agent.models import Task


def test_parse_criteria():
    """Should parse criteria from dict list."""
    validator = AcceptanceValidator(Mock(), Mock(), Mock())

    acceptance = [
        {"type": "file_exists", "paths": ["test.py"]},
        {"type": "tests_pass"},
    ]

    criteria = validator.parse_criteria(acceptance)

    assert len(criteria) == 2
    assert criteria[0].type == "file_exists"
    assert criteria[1].type == "tests_pass"


def test_validate_file_exists_success(tmp_path):
    """Should pass when all files exist."""
    validator = AcceptanceValidator(Mock(), Mock(), Mock())

    # Create test file
    test_file = tmp_path / "test.py"
    test_file.write_text("content")

    criterion = Criterion(type="file_exists", data={"paths": ["test.py"]})

    result = validator.validate_criterion(criterion, str(tmp_path))

    assert result.passed is True
    assert result.criterion_type == "file_exists"


def test_validate_file_exists_failure(tmp_path):
    """Should fail when files don't exist."""
    validator = AcceptanceValidator(Mock(), Mock(), Mock())

    criterion = Criterion(
        type="file_exists", data={"paths": ["nonexistent.py"]}
    )

    result = validator.validate_criterion(criterion, str(tmp_path))

    assert result.passed is False
    assert "missing" in result.message.lower()


def test_validate_tests_pass_success():
    """Should pass when tests succeed."""
    test_runner = Mock()

    validator = AcceptanceValidator(Mock(), Mock(), test_runner)

    criterion = Criterion(type="tests_pass", data={})

    from unittest.mock import patch

    with patch(
        "src.agent.executor.acceptance.run_tests",
        return_value={"success": True, "tests_passed": 10},
    ):
        result = validator.validate_criterion(criterion, "/project")

    assert result.passed is True


def test_validate_tests_pass_failure():
    """Should fail when tests fail."""
    test_runner = Mock()
    test_runner.run_tests = Mock(
        return_value={"success": False, "error": "Tests failed"}
    )

    validator = AcceptanceValidator(Mock(), Mock(), test_runner)

    criterion = Criterion(type="tests_pass", data={})

    # Mock the run_tests function
    from unittest.mock import patch

    with patch(
        "src.agent.executor.acceptance.run_tests",
        return_value={"success": False, "error": "Tests failed"},
    ):
        result = validator.validate_criterion(criterion, "/project")

    assert result.passed is False


def test_validate_command_succeeds_success():
    """Should pass when command succeeds."""
    command_executor = Mock()

    validator = AcceptanceValidator(Mock(), command_executor, Mock())

    criterion = Criterion(
        type="command_succeeds", data={"command": "echo hello"}
    )

    from unittest.mock import patch

    with patch(
        "src.agent.executor.acceptance.execute_command",
        return_value={"exit_code": 0, "output": "hello"},
    ):
        result = validator.validate_criterion(criterion, "/project")

    assert result.passed is True


def test_validate_command_succeeds_failure():
    """Should fail when command fails."""
    command_executor = Mock()

    validator = AcceptanceValidator(Mock(), command_executor, Mock())

    criterion = Criterion(
        type="command_succeeds", data={"command": "false"}
    )

    from unittest.mock import patch

    with patch(
        "src.agent.executor.acceptance.execute_command",
        return_value={"exit_code": 1, "output": ""},
    ):
        result = validator.validate_criterion(criterion, "/project")

    assert result.passed is False


def test_validate_content_contains_success(tmp_path):
    """Should pass when pattern found in file."""
    file_ops = Mock()

    validator = AcceptanceValidator(file_ops, Mock(), Mock())

    # Create test file
    test_file = tmp_path / "test.py"
    test_file.write_text("class MyClass:\n    pass")

    criterion = Criterion(
        type="content_contains",
        data={"path": "test.py", "pattern": "class MyClass"},
    )

    from unittest.mock import patch

    with patch(
        "src.agent.executor.acceptance.file_ops.read_file",
        return_value="class MyClass:\n    pass",
    ):
        result = validator.validate_criterion(criterion, str(tmp_path))

    assert result.passed is True


def test_validate_content_contains_failure(tmp_path):
    """Should fail when pattern not found."""
    file_ops = Mock()

    validator = AcceptanceValidator(file_ops, Mock(), Mock())

    test_file = tmp_path / "test.py"
    test_file.write_text("def func():\n    pass")

    criterion = Criterion(
        type="content_contains",
        data={"path": "test.py", "pattern": "class MyClass"},
    )

    from unittest.mock import patch

    with patch(
        "src.agent.executor.acceptance.file_ops.read_file",
        return_value="def func():\n    pass",
    ):
        result = validator.validate_criterion(criterion, str(tmp_path))

    assert result.passed is False


def test_validate_all_success():
    """Should pass when all criteria pass."""
    validator = AcceptanceValidator(Mock(), Mock(), Mock())

    task = Task(
        id="test",
        description="test",
        files=[],
        acceptance=[{"type": "file_exists", "paths": ["test.py"]}],
    )

    from unittest.mock import patch

    with patch.object(
        validator,
        "validate_criterion",
        return_value=ValidationResult("file_exists", True, "Passed"),
    ):
        result = validator.validate_all(task, "/project")

    assert result.passed is True
    assert result.total == 1


def test_validate_all_failure():
    """Should fail when any criterion fails."""
    validator = AcceptanceValidator(Mock(), Mock(), Mock())

    task = Task(
        id="test",
        description="test",
        files=[],
        acceptance=[
            {"type": "file_exists", "paths": ["test.py"]},
            {"type": "tests_pass"},
        ],
    )

    from unittest.mock import patch

    def mock_validate(criterion, project_dir):
        if criterion.type == "file_exists":
            return ValidationResult("file_exists", True, "Passed")
        else:
            return ValidationResult("tests_pass", False, "Failed")

    with patch.object(validator, "validate_criterion", side_effect=mock_validate):
        result = validator.validate_all(task, "/project")

    assert result.passed is False
    assert result.total == 2


def test_validate_all_no_criteria():
    """Should pass when no criteria defined."""
    validator = AcceptanceValidator(Mock(), Mock(), Mock())

    task = Task(id="test", description="test", files=[], acceptance=[])

    result = validator.validate_all(task, "/project")

    assert result.passed is True
    assert result.total == 0
