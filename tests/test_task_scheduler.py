"""
Tests for task dependency resolution and scheduling.

Following TDD: Write failing tests first, then implement to pass.
"""

import pytest

from src.agent.models import Task, TaskStatus
from src.agent.task_scheduler import CircularDependencyError, TaskScheduler


class TestTaskSchedulerInit:
    """Test TaskScheduler initialization."""

    def test_init_creates_scheduler(self):
        """Scheduler should initialize successfully."""
        scheduler = TaskScheduler()
        assert scheduler is not None


class TestScheduleTasksNoDependencies:
    """Test scheduling tasks with no dependencies."""

    def test_schedule_tasks_no_dependencies(self):
        """Tasks with no dependencies should maintain original order."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-1",
                description="First task",
                files=["file1.py"],
                acceptance=[],
            ),
            Task(
                id="task-2",
                description="Second task",
                files=["file2.py"],
                acceptance=[],
            ),
            Task(
                id="task-3",
                description="Third task",
                files=["file3.py"],
                acceptance=[],
            ),
        ]

        result = scheduler.schedule_tasks(tasks)

        # Should maintain original order
        assert len(result) == 3
        assert result[0].id == "task-1"
        assert result[1].id == "task-2"
        assert result[2].id == "task-3"

    def test_schedule_empty_list(self):
        """Empty task list should return empty list."""
        scheduler = TaskScheduler()
        result = scheduler.schedule_tasks([])
        assert result == []


class TestScheduleTasksLinearDependencies:
    """Test scheduling tasks with linear dependencies."""

    def test_schedule_tasks_linear_dependencies(self):
        """Tasks with linear dependencies should be ordered correctly."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-3",
                description="Third task",
                files=["file3.py"],
                acceptance=[],
                dependencies=["task-2"],
            ),
            Task(
                id="task-1",
                description="First task",
                files=["file1.py"],
                acceptance=[],
                dependencies=[],
            ),
            Task(
                id="task-2",
                description="Second task",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
        ]

        result = scheduler.schedule_tasks(tasks)

        # Should be ordered: task-1, task-2, task-3
        assert len(result) == 3
        assert result[0].id == "task-1"
        assert result[1].id == "task-2"
        assert result[2].id == "task-3"

    def test_schedule_tasks_reverse_order(self):
        """Tasks in reverse dependency order should be reordered."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-3",
                description="Third",
                files=["file3.py"],
                acceptance=[],
                dependencies=["task-1", "task-2"],
            ),
            Task(
                id="task-2",
                description="Second",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=[],
            ),
        ]

        result = scheduler.schedule_tasks(tasks)
        assert result[0].id == "task-1"
        assert result[1].id == "task-2"
        assert result[2].id == "task-3"


class TestScheduleTasksBranchingDependencies:
    """Test scheduling tasks with branching dependencies."""

    def test_schedule_tasks_branching_dependencies(self):
        """Tasks with branching dependencies should be ordered correctly."""
        scheduler = TaskScheduler()

        # Dependency graph:
        #     task-1
        #    /      \
        # task-2  task-3
        #    \      /
        #    task-4

        tasks = [
            Task(
                id="task-4",
                description="Fourth",
                files=["file4.py"],
                acceptance=[],
                dependencies=["task-2", "task-3"],
            ),
            Task(
                id="task-2",
                description="Second",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
            Task(
                id="task-3",
                description="Third",
                files=["file3.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=[],
            ),
        ]

        result = scheduler.schedule_tasks(tasks)

        # task-1 must come first
        assert result[0].id == "task-1"

        # task-2 and task-3 can be in any order
        middle_tasks = {result[1].id, result[2].id}
        assert middle_tasks == {"task-2", "task-3"}

        # task-4 must come last
        assert result[3].id == "task-4"


class TestCircularDependencies:
    """Test detection of circular dependencies."""

    def test_detect_simple_circular_dependency(self):
        """Simple circular dependency should be detected."""
        scheduler = TaskScheduler()

        # task-1 -> task-2 -> task-1 (circular)
        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=["task-2"],
            ),
            Task(
                id="task-2",
                description="Second",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
        ]

        with pytest.raises(CircularDependencyError) as exc_info:
            scheduler.schedule_tasks(tasks)

        assert "circular dependency" in str(exc_info.value).lower()

    def test_detect_complex_circular_dependency(self):
        """Complex circular dependency should be detected."""
        scheduler = TaskScheduler()

        # task-1 -> task-2 -> task-3 -> task-1 (circular)
        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=["task-3"],
            ),
            Task(
                id="task-2",
                description="Second",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
            Task(
                id="task-3",
                description="Third",
                files=["file3.py"],
                acceptance=[],
                dependencies=["task-2"],
            ),
        ]

        with pytest.raises(CircularDependencyError):
            scheduler.schedule_tasks(tasks)

    def test_detect_self_dependency(self):
        """Self-referencing dependency should be detected."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-1",
                description="Self-referencing",
                files=["file1.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
        ]

        with pytest.raises(CircularDependencyError):
            scheduler.schedule_tasks(tasks)


class TestValidateDependencies:
    """Test dependency validation."""

    def test_validate_dependencies_valid(self):
        """Valid dependencies should pass validation."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=[],
            ),
            Task(
                id="task-2",
                description="Second",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
        ]

        is_valid, error = scheduler.validate_dependencies(tasks)
        assert is_valid is True
        assert error is None

    def test_validate_dependencies_missing_task(self):
        """Missing dependency task should fail validation."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=["task-nonexistent"],
            ),
        ]

        is_valid, error = scheduler.validate_dependencies(tasks)
        assert is_valid is False
        assert "task-nonexistent" in error
        assert "not found" in error.lower()

    def test_validate_dependencies_circular(self):
        """Circular dependencies should fail validation."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=["task-2"],
            ),
            Task(
                id="task-2",
                description="Second",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
        ]

        is_valid, error = scheduler.validate_dependencies(tasks)
        assert is_valid is False
        assert "circular" in error.lower()


class TestBuildDependencyGraph:
    """Test dependency graph construction."""

    def test_build_dependency_graph_simple(self):
        """Simple dependency graph should be built correctly."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=[],
            ),
            Task(
                id="task-2",
                description="Second",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
        ]

        graph = scheduler.build_dependency_graph(tasks)

        assert "task-1" in graph
        assert "task-2" in graph
        assert graph["task-1"] == []  # No dependencies
        assert graph["task-2"] == ["task-1"]

    def test_build_dependency_graph_complex(self):
        """Complex dependency graph should be built correctly."""
        scheduler = TaskScheduler()

        tasks = [
            Task(
                id="task-1",
                description="First",
                files=["file1.py"],
                acceptance=[],
                dependencies=[],
            ),
            Task(
                id="task-2",
                description="Second",
                files=["file2.py"],
                acceptance=[],
                dependencies=["task-1"],
            ),
            Task(
                id="task-3",
                description="Third",
                files=["file3.py"],
                acceptance=[],
                dependencies=["task-1", "task-2"],
            ),
        ]

        graph = scheduler.build_dependency_graph(tasks)

        assert graph["task-1"] == []
        assert graph["task-2"] == ["task-1"]
        assert set(graph["task-3"]) == {"task-1", "task-2"}
