"""
Tests for ReACT loop.

Following TDD: Write failing tests first, then implement to pass.
"""

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.agent.config import Config
from src.agent.models import Task, TaskStatus, Workplan
from src.agent.react_loop import ReactLoop
from src.agent.state_manager import StateManager
from src.agent.task_scheduler import TaskScheduler
from src.agent.workplan_queue import WorkplanQueue


class TestReactLoopInit:
    """Test ReactLoop initialization."""

    def test_init_creates_loop(self):
        """ReactLoop should initialize with required components."""
        config = Config(base_directory="/tmp/test")
        queue = WorkplanQueue()
        task_executor = MagicMock()
        git_manager = MagicMock()
        workplan_validator = MagicMock()
        state_manager = StateManager()

        loop = ReactLoop(
            config=config,
            queue=queue,
            task_executor=task_executor,
            git_manager=git_manager,
            workplan_validator=workplan_validator,
            state_manager=state_manager,
        )

        assert loop.config == config
        assert loop.queue == queue
        assert loop._running is False


class TestProcessWorkplan:
    """Test workplan processing."""

    @patch("src.agent.react_loop.parse_workplan")
    def test_process_workplan_validates_first(self, mock_parse):
        """Should validate workplan before processing."""
        config = Config(base_directory="/tmp/test")
        queue = WorkplanQueue()
        task_executor = MagicMock()
        git_manager = MagicMock()
        workplan_validator = MagicMock()
        state_manager = StateManager()

        # Setup mocks
        workplan = Workplan(
            id="test-workplan",
            title="Test",
            version="1.0",
            status="ready",
            language="python",
            testing_framework="pytest",
            base_directory="/tmp/test",
            tasks=[],
        )
        mock_parse.return_value = workplan
        workplan_validator.validate.return_value = (True, [])

        loop = ReactLoop(
            config=config,
            queue=queue,
            task_executor=task_executor,
            git_manager=git_manager,
            workplan_validator=workplan_validator,
            state_manager=state_manager,
        )

        # Create temp workplan file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test Workplan")
            workplan_path = f.name

        try:
            result = loop.process_workplan(workplan_path)

            # Should call validator
            workplan_validator.validate.assert_called_once()
        finally:
            Path(workplan_path).unlink(missing_ok=True)

    @patch("src.agent.react_loop.parse_workplan")
    def test_process_workplan_validation_failure_returns_false(
        self, mock_parse
    ):
        """Should return False if validation fails."""
        config = Config(base_directory="/tmp/test")
        queue = WorkplanQueue()
        task_executor = MagicMock()
        git_manager = MagicMock()
        workplan_validator = MagicMock()
        state_manager = StateManager()

        # Setup mocks
        workplan = Workplan(
            id="test-workplan",
            title="Test",
            version="1.0",
            status="ready",
            language="python",
            testing_framework="pytest",
            base_directory="/tmp/test",
            tasks=[],
        )
        mock_parse.return_value = workplan
        workplan_validator.validate.return_value = (
            False,
            ["Error 1", "Error 2"],
        )

        loop = ReactLoop(
            config=config,
            queue=queue,
            task_executor=task_executor,
            git_manager=git_manager,
            workplan_validator=workplan_validator,
            state_manager=state_manager,
        )

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test Workplan")
            workplan_path = f.name

        try:
            result = loop.process_workplan(workplan_path)
            assert result is False
        finally:
            Path(workplan_path).unlink(missing_ok=True)

    @patch("src.agent.react_loop.parse_workplan")
    @patch("src.agent.react_loop.TaskScheduler")
    def test_process_workplan_schedules_tasks(
        self, mock_scheduler_class, mock_parse
    ):
        """Should schedule tasks in dependency order."""
        config = Config(base_directory="/tmp/test")
        queue = WorkplanQueue()
        task_executor = MagicMock()
        git_manager = MagicMock()
        workplan_validator = MagicMock()
        state_manager = StateManager()

        # Setup mocks
        mock_scheduler = MagicMock()
        mock_scheduler_class.return_value = mock_scheduler

        task1 = Task(
            id="task-1", description="First", files=[], acceptance=[]
        )
        task2 = Task(
            id="task-2",
            description="Second",
            files=[],
            acceptance=[],
            dependencies=["task-1"],
        )

        workplan = Workplan(
            id="test-workplan",
            title="Test",
            version="1.0",
            status="ready",
            language="python",
            testing_framework="pytest",
            base_directory="/tmp/test",
            tasks=[task2, task1],  # Out of order
        )
        mock_parse.return_value = workplan
        workplan_validator.validate.return_value = (True, [])
        mock_scheduler.schedule_tasks.return_value = [task1, task2]  # Ordered

        task_executor.execute_task.return_value = True

        loop = ReactLoop(
            config=config,
            queue=queue,
            task_executor=task_executor,
            git_manager=git_manager,
            workplan_validator=workplan_validator,
            state_manager=state_manager,
        )

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test Workplan")
            workplan_path = f.name

        try:
            result = loop.process_workplan(workplan_path)

            # Should call scheduler
            mock_scheduler.schedule_tasks.assert_called_once()
        finally:
            Path(workplan_path).unlink(missing_ok=True)


class TestStopAndControl:
    """Test stop and control methods."""

    def test_stop_sets_running_false(self):
        """Stop should set running flag to False."""
        config = Config(base_directory="/tmp/test")
        queue = WorkplanQueue()
        task_executor = MagicMock()
        git_manager = MagicMock()
        workplan_validator = MagicMock()
        state_manager = StateManager()

        loop = ReactLoop(
            config=config,
            queue=queue,
            task_executor=task_executor,
            git_manager=git_manager,
            workplan_validator=workplan_validator,
            state_manager=state_manager,
        )

        loop._running = True
        loop.stop()
        assert loop._running is False

    def test_pause_sets_paused_true(self):
        """Pause should set paused flag to True."""
        config = Config(base_directory="/tmp/test")
        queue = WorkplanQueue()
        task_executor = MagicMock()
        git_manager = MagicMock()
        workplan_validator = MagicMock()
        state_manager = StateManager()

        loop = ReactLoop(
            config=config,
            queue=queue,
            task_executor=task_executor,
            git_manager=git_manager,
            workplan_validator=workplan_validator,
            state_manager=state_manager,
        )

        loop.pause()
        assert loop._paused is True

    def test_resume_sets_paused_false(self):
        """Resume should set paused flag to False."""
        config = Config(base_directory="/tmp/test")
        queue = WorkplanQueue()
        task_executor = MagicMock()
        git_manager = MagicMock()
        workplan_validator = MagicMock()
        state_manager = StateManager()

        loop = ReactLoop(
            config=config,
            queue=queue,
            task_executor=task_executor,
            git_manager=git_manager,
            workplan_validator=workplan_validator,
            state_manager=state_manager,
        )

        loop._paused = True
        loop.resume()
        assert loop._paused is False
