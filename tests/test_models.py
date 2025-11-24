"""Tests for data models module.

Tests Pydantic models for Workplan, Task, and TaskStatus enum.
"""
import pytest
from pydantic import ValidationError
from src.agent.models import Workplan, Task, TaskStatus


class TestTaskStatus:
    """Test TaskStatus enum."""

    def test_task_status_values(self):
        """Test TaskStatus enum has correct values."""
        assert TaskStatus.PENDING == "pending"
        assert TaskStatus.IN_PROGRESS == "in_progress"
        assert TaskStatus.COMPLETED == "completed"
        assert TaskStatus.FAILED == "failed"

    def test_task_status_is_string(self):
        """Test TaskStatus enum values are strings."""
        assert isinstance(TaskStatus.PENDING.value, str)


class TestTask:
    """Test Task model."""

    def test_task_minimal_creation(self):
        """Test creating a task with minimal required fields."""
        task = Task(
            id="test-1",
            description="Test task",
            files=["test.py"],
            acceptance=[]
        )
        assert task.id == "test-1"
        assert task.description == "Test task"
        assert task.files == ["test.py"]
        assert task.acceptance == []
        assert task.status == TaskStatus.PENDING
        assert task.attempts == 0
        assert task.dependencies == []

    def test_task_with_all_fields(self):
        """Test creating a task with all fields."""
        task = Task(
            id="test-1",
            description="Test task",
            files=["test.py", "test2.py"],
            acceptance=[
                {"type": "file_exists", "paths": ["test.py"]},
                {"type": "tests_pass", "path": "tests/test_module.py"}
            ],
            details="Detailed implementation notes",
            command="pytest tests/test_module.py",
            status=TaskStatus.IN_PROGRESS,
            dependencies=["test-0"],
            attempts=1
        )
        assert task.id == "test-1"
        assert task.description == "Test task"
        assert len(task.files) == 2
        assert len(task.acceptance) == 2
        assert task.details == "Detailed implementation notes"
        assert task.command == "pytest tests/test_module.py"
        assert task.status == TaskStatus.IN_PROGRESS
        assert task.dependencies == ["test-0"]
        assert task.attempts == 1

    def test_task_defaults(self):
        """Test task field defaults."""
        task = Task(
            id="test-1",
            description="Test task",
            files=[],
            acceptance=[]
        )
        assert task.status == TaskStatus.PENDING
        assert task.attempts == 0
        assert task.dependencies == []
        assert task.details == ""
        assert task.command == ""

    def test_task_status_enum_validation(self):
        """Test task status must be a TaskStatus enum."""
        task = Task(
            id="test-1",
            description="Test task",
            files=[],
            acceptance=[],
            status=TaskStatus.COMPLETED
        )
        assert task.status == TaskStatus.COMPLETED

    def test_task_attempts_validation(self):
        """Test attempts must be between 0 and 3."""
        # Valid attempts
        task = Task(id="test-1", description="Test", files=[], acceptance=[], attempts=0)
        assert task.attempts == 0

        task = Task(id="test-1", description="Test", files=[], acceptance=[], attempts=3)
        assert task.attempts == 3

        # Invalid attempts
        with pytest.raises(ValidationError):
            Task(id="test-1", description="Test", files=[], acceptance=[], attempts=-1)

        with pytest.raises(ValidationError):
            Task(id="test-1", description="Test", files=[], acceptance=[], attempts=4)

    def test_task_structured_acceptance_criteria(self):
        """Test structured acceptance criteria format."""
        acceptance = [
            {"type": "file_exists", "paths": ["src/test.py", "tests/test_test.py"]},
            {"type": "tests_pass", "path": "tests/test_test.py"},
            {"type": "command_succeeds", "command": "python -c 'import test'"},
            {"type": "content_contains", "path": "src/test.py", "content": "def test_function"}
        ]
        task = Task(
            id="test-1",
            description="Test task",
            files=["src/test.py"],
            acceptance=acceptance
        )
        assert len(task.acceptance) == 4
        assert task.acceptance[0]["type"] == "file_exists"
        assert "paths" in task.acceptance[0]
        assert task.acceptance[1]["type"] == "tests_pass"
        assert task.acceptance[2]["type"] == "command_succeeds"
        assert task.acceptance[3]["type"] == "content_contains"

    def test_task_missing_required_fields(self):
        """Test task creation fails without required fields."""
        with pytest.raises(ValidationError):
            Task(description="Test task", files=[], acceptance=[])  # Missing id

        with pytest.raises(ValidationError):
            Task(id="test-1", files=[], acceptance=[])  # Missing description

        with pytest.raises(ValidationError):
            Task(id="test-1", description="Test", acceptance=[])  # Missing files

        with pytest.raises(ValidationError):
            Task(id="test-1", description="Test", files=[])  # Missing acceptance


class TestWorkplan:
    """Test Workplan model."""

    def test_workplan_minimal_creation(self):
        """Test creating a workplan with minimal required fields."""
        workplan = Workplan(
            id="workplan-1",
            title="Test Workplan",
            version="1.0",
            base_directory="/tmp/test",
            status="ready",
            language="python",
            testing_framework="pytest",
            tasks=[],
            metadata={}
        )
        assert workplan.id == "workplan-1"
        assert workplan.title == "Test Workplan"
        assert workplan.version == "1.0"
        assert workplan.base_directory == "/tmp/test"
        assert workplan.status == "ready"
        assert workplan.language == "python"
        assert workplan.testing_framework == "pytest"
        assert workplan.tasks == []
        assert workplan.metadata == {}

    def test_workplan_with_tasks(self):
        """Test creating a workplan with tasks."""
        tasks = [
            Task(
                id="task-1",
                description="First task",
                files=["test1.py"],
                acceptance=[{"type": "file_exists", "paths": ["test1.py"]}]
            ),
            Task(
                id="task-2",
                description="Second task",
                files=["test2.py"],
                acceptance=[{"type": "tests_pass"}],
                dependencies=["task-1"]
            )
        ]
        workplan = Workplan(
            id="workplan-1",
            title="Test Workplan",
            version="1.0",
            base_directory="/tmp/test",
            status="ready",
            language="python",
            testing_framework="pytest",
            tasks=tasks,
            metadata={"author": "test"}
        )
        assert len(workplan.tasks) == 2
        assert workplan.tasks[0].id == "task-1"
        assert workplan.tasks[1].id == "task-2"
        assert workplan.tasks[1].dependencies == ["task-1"]
        assert workplan.metadata == {"author": "test"}

    def test_workplan_missing_required_fields(self):
        """Test workplan creation fails without required fields."""
        with pytest.raises(ValidationError):
            Workplan(
                title="Test",
                version="1.0",
                base_directory="/tmp",
                status="ready",
                language="python",
                testing_framework="pytest",
                tasks=[],
                metadata={}
            )  # Missing id

        with pytest.raises(ValidationError):
            Workplan(
                id="test",
                version="1.0",
                base_directory="/tmp",
                status="ready",
                language="python",
                testing_framework="pytest",
                tasks=[],
                metadata={}
            )  # Missing title

    def test_workplan_metadata_is_flexible(self):
        """Test workplan metadata can contain arbitrary data."""
        workplan = Workplan(
            id="workplan-1",
            title="Test Workplan",
            version="1.0",
            base_directory="/tmp/test",
            status="ready",
            language="python",
            testing_framework="pytest",
            tasks=[],
            metadata={
                "author": "test user",
                "created": "2025-01-01",
                "tags": ["test", "example"],
                "custom_field": {"nested": "value"}
            }
        )
        assert workplan.metadata["author"] == "test user"
        assert workplan.metadata["tags"] == ["test", "example"]
        assert workplan.metadata["custom_field"]["nested"] == "value"

    def test_workplan_default_metadata(self):
        """Test workplan metadata defaults to empty dict."""
        workplan = Workplan(
            id="workplan-1",
            title="Test Workplan",
            version="1.0",
            base_directory="/tmp/test",
            status="ready",
            language="python",
            testing_framework="pytest",
            tasks=[]
        )
        assert workplan.metadata == {}


class TestModelsImport:
    """Test module imports work correctly."""

    def test_imports_work(self):
        """Test that models can be imported and instantiated."""
        from src.agent.models import Workplan, Task, TaskStatus
        task = Task(id="test", description="test", files=[], acceptance=[])
        assert task.id == "test"
        assert TaskStatus.PENDING == "pending"
