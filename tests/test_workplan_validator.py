"""Tests for workplan validator module.

Tests comprehensive validation of workplan structure and task dependencies.
"""
import pytest
from src.agent.workplan_validator import WorkplanValidator, ValidationResult
from src.agent.models import Workplan, Task, TaskStatus


class TestValidationResult:
    """Test ValidationResult model."""

    def test_validation_result_success(self):
        """Test successful validation result."""
        result = ValidationResult(valid=True, errors=[], warnings=[])
        assert result.valid is True
        assert result.errors == []
        assert result.warnings == []

    def test_validation_result_with_errors(self):
        """Test validation result with errors."""
        result = ValidationResult(
            valid=False,
            errors=["Error 1", "Error 2"],
            warnings=["Warning 1"]
        )
        assert result.valid is False
        assert len(result.errors) == 2
        assert len(result.warnings) == 1


class TestWorkplanValidator:
    """Test WorkplanValidator class."""

    def test_validator_initialization(self):
        """Test creating validator instance."""
        validator = WorkplanValidator()
        assert validator is not None

    def test_validate_valid_workplan(self):
        """Test validating a completely valid workplan."""
        workplan = Workplan(
            id="test-workplan",
            title="Test Workplan",
            version="1.0",
            base_directory="/tmp/test",
            status="ready",
            language="python",
            testing_framework="pytest",
            tasks=[
                Task(
                    id="task-1",
                    description="First task",
                    files=["file1.py"],
                    acceptance=[{"type": "file_exists", "paths": ["file1.py"]}]
                ),
                Task(
                    id="task-2",
                    description="Second task",
                    files=["file2.py"],
                    acceptance=[{"type": "tests_pass"}],
                    dependencies=["task-1"]
                )
            ],
            metadata={}
        )

        validator = WorkplanValidator()
        result = validator.validate(workplan)

        assert result.valid is True
        assert result.errors == []


class TestValidateTaskIds:
    """Test task ID validation."""

    def test_validate_unique_task_ids(self):
        """Test validation passes with unique task IDs."""
        tasks = [
            Task(id="task-1", description="First", files=[], acceptance=[]),
            Task(id="task-2", description="Second", files=[], acceptance=[]),
            Task(id="task-3", description="Third", files=[], acceptance=[])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_task_ids(tasks)

        assert errors == []

    def test_validate_duplicate_task_ids(self):
        """Test validation fails with duplicate task IDs."""
        tasks = [
            Task(id="task-1", description="First", files=[], acceptance=[]),
            Task(id="task-2", description="Second", files=[], acceptance=[]),
            Task(id="task-1", description="Duplicate", files=[], acceptance=[])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_task_ids(tasks)

        assert len(errors) > 0
        assert "duplicate" in errors[0].lower() or "task-1" in errors[0]

    def test_validate_multiple_duplicates(self):
        """Test validation detects multiple duplicate IDs."""
        tasks = [
            Task(id="task-1", description="A", files=[], acceptance=[]),
            Task(id="task-1", description="B", files=[], acceptance=[]),
            Task(id="task-2", description="C", files=[], acceptance=[]),
            Task(id="task-2", description="D", files=[], acceptance=[])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_task_ids(tasks)

        assert len(errors) >= 2  # Should report both duplicates


class TestValidateDependencies:
    """Test dependency validation."""

    def test_validate_valid_dependencies(self):
        """Test validation passes with valid dependencies."""
        tasks = [
            Task(id="task-1", description="First", files=[], acceptance=[]),
            Task(id="task-2", description="Second", files=[], acceptance=[], dependencies=["task-1"]),
            Task(id="task-3", description="Third", files=[], acceptance=[], dependencies=["task-1", "task-2"])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_dependencies(tasks)

        assert errors == []

    def test_validate_missing_dependency(self):
        """Test validation fails when dependency doesn't exist."""
        tasks = [
            Task(id="task-1", description="First", files=[], acceptance=[]),
            Task(id="task-2", description="Second", files=[], acceptance=[], dependencies=["task-999"])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_dependencies(tasks)

        assert len(errors) > 0
        assert "task-999" in errors[0] or "missing" in errors[0].lower()

    def test_validate_multiple_missing_dependencies(self):
        """Test validation detects multiple missing dependencies."""
        tasks = [
            Task(id="task-1", description="First", files=[], acceptance=[]),
            Task(id="task-2", description="Second", files=[], acceptance=[], dependencies=["task-99", "task-100"])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_dependencies(tasks)

        assert len(errors) >= 2


class TestValidateNoCycles:
    """Test circular dependency detection."""

    def test_validate_no_cycles_linear(self):
        """Test validation passes with linear dependencies."""
        tasks = [
            Task(id="task-1", description="First", files=[], acceptance=[]),
            Task(id="task-2", description="Second", files=[], acceptance=[], dependencies=["task-1"]),
            Task(id="task-3", description="Third", files=[], acceptance=[], dependencies=["task-2"])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_no_cycles(tasks)

        assert errors == []

    def test_validate_no_cycles_diamond(self):
        """Test validation passes with diamond dependency pattern."""
        tasks = [
            Task(id="task-1", description="Root", files=[], acceptance=[]),
            Task(id="task-2", description="Left", files=[], acceptance=[], dependencies=["task-1"]),
            Task(id="task-3", description="Right", files=[], acceptance=[], dependencies=["task-1"]),
            Task(id="task-4", description="Bottom", files=[], acceptance=[], dependencies=["task-2", "task-3"])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_no_cycles(tasks)

        assert errors == []

    def test_validate_simple_cycle(self):
        """Test validation detects simple circular dependency."""
        tasks = [
            Task(id="task-1", description="First", files=[], acceptance=[], dependencies=["task-2"]),
            Task(id="task-2", description="Second", files=[], acceptance=[], dependencies=["task-1"])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_no_cycles(tasks)

        assert len(errors) > 0
        assert "cycle" in errors[0].lower() or "circular" in errors[0].lower()

    def test_validate_self_dependency(self):
        """Test validation detects self-dependency."""
        tasks = [
            Task(id="task-1", description="First", files=[], acceptance=[], dependencies=["task-1"])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_no_cycles(tasks)

        assert len(errors) > 0

    def test_validate_complex_cycle(self):
        """Test validation detects complex circular dependency."""
        tasks = [
            Task(id="task-1", description="A", files=[], acceptance=[], dependencies=["task-3"]),
            Task(id="task-2", description="B", files=[], acceptance=[], dependencies=["task-1"]),
            Task(id="task-3", description="C", files=[], acceptance=[], dependencies=["task-2"])
        ]

        validator = WorkplanValidator()
        errors = validator.validate_no_cycles(tasks)

        assert len(errors) > 0


class TestValidateAcceptanceCriteria:
    """Test acceptance criteria validation."""

    def test_validate_valid_acceptance_criteria(self):
        """Test validation passes with valid acceptance criteria."""
        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file.py"],
                acceptance=[
                    {"type": "file_exists", "paths": ["file.py"]},
                    {"type": "tests_pass", "path": "tests/test.py"},
                    {"type": "command_succeeds", "command": "python file.py"},
                    {"type": "content_contains", "path": "file.py", "content": "def test()"}
                ]
            )
        ]

        validator = WorkplanValidator()
        errors = validator.validate_acceptance_criteria(tasks)

        assert errors == []

    def test_validate_invalid_criterion_type(self):
        """Test validation fails with invalid criterion type."""
        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file.py"],
                acceptance=[
                    {"type": "invalid_type", "some_field": "value"}
                ]
            )
        ]

        validator = WorkplanValidator()
        errors = validator.validate_acceptance_criteria(tasks)

        assert len(errors) > 0
        assert "invalid_type" in errors[0] or "type" in errors[0].lower()

    def test_validate_missing_type_field(self):
        """Test validation fails when type field is missing."""
        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file.py"],
                acceptance=[
                    {"paths": ["file.py"]}  # Missing 'type'
                ]
            )
        ]

        validator = WorkplanValidator()
        errors = validator.validate_acceptance_criteria(tasks)

        assert len(errors) > 0

    def test_validate_empty_acceptance_allowed(self):
        """Test validation allows empty acceptance criteria."""
        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file.py"],
                acceptance=[]
            )
        ]

        validator = WorkplanValidator()
        errors = validator.validate_acceptance_criteria(tasks)

        assert errors == []


class TestValidateIntegration:
    """Test integration of all validation methods."""

    def test_validate_workplan_with_multiple_errors(self):
        """Test validation detects multiple types of errors."""
        workplan = Workplan(
            id="test",
            title="Test",
            version="1.0",
            base_directory="/tmp",
            status="ready",
            language="python",
            testing_framework="pytest",
            tasks=[
                Task(id="task-1", description="A", files=[], acceptance=[], dependencies=["missing-task"]),
                Task(id="task-1", description="B", files=[], acceptance=[]),  # Duplicate ID
                Task(id="task-2", description="C", files=[], acceptance=[{"type": "invalid_type"}])
            ],
            metadata={}
        )

        validator = WorkplanValidator()
        result = validator.validate(workplan)

        assert result.valid is False
        assert len(result.errors) >= 3  # Should have multiple errors

    def test_validate_empty_workplan(self):
        """Test validation succeeds with empty task list."""
        workplan = Workplan(
            id="test",
            title="Test",
            version="1.0",
            base_directory="/tmp",
            status="ready",
            language="python",
            testing_framework="pytest",
            tasks=[],
            metadata={}
        )

        validator = WorkplanValidator()
        result = validator.validate(workplan)

        assert result.valid is True


class TestValidateImport:
    """Test import and usage as per acceptance criteria."""

    def test_import_and_call(self):
        """Test that WorkplanValidator can be imported and used."""
        from src.agent.workplan_validator import WorkplanValidator
        from src.agent.workplan_parser import parse_workplan

        workplan = parse_workplan("tests/fixtures/sample_workplan.md")
        validator = WorkplanValidator()
        result = validator.validate(workplan)

        assert isinstance(result, ValidationResult)
        # Sample workplan should be valid
        assert result.valid is True
