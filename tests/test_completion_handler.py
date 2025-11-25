"""Tests for workplan completion handler.

This module tests the CompletionHandler class that handles workplan completion,
including moving files to completed directory and creating final commits.
"""

import os
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

import pytest

from src.agent.completion_handler import CompletionHandler
from src.agent.models import Workplan, Task, TaskStatus, CompletionSummary
from src.agent.executor.task_executor import ExecutionResult
from src.agent.models import TaskStatus as TS


@pytest.fixture
def sample_workplan():
    """Create a sample workplan for testing."""
    return Workplan(
        id="test-workplan",
        title="Test Workplan",
        version="1.0",
        base_directory="~/test-project",
        status="in_progress",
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
                acceptance=[{"type": "tests_pass"}]
            )
        ]
    )


@pytest.fixture
def sample_execution_results():
    """Create sample execution results."""
    from src.agent.models import TaskStatus as TS_Model
    from src.agent.executor.task_executor import TaskType

    return [
        ExecutionResult(
            success=True,
            task_type=TaskType.CODE,
            phase_reached="complete",
            attempts=1,
            files_modified=["file1.py", "tests/test_file1.py"],
            error=None
        ),
        ExecutionResult(
            success=True,
            task_type=TaskType.CODE,
            phase_reached="complete",
            attempts=1,
            files_modified=["file2.py"],
            error=None
        )
    ]


@pytest.fixture
def mock_git_manager():
    """Create a mock GitManager."""
    mock = Mock()
    mock.commit.return_value = (True, None)
    return mock


class TestCompletionHandlerInit:
    """Test CompletionHandler initialization."""

    def test_initialization(self, tmp_path, mock_git_manager):
        """Test CompletionHandler can be initialized."""
        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        assert str(handler.base_directory) == str(tmp_path)
        assert handler.git_manager is mock_git_manager


class TestHandleCompletion:
    """Test main completion handling."""

    def test_handle_completion_success(
        self,
        tmp_path,
        mock_git_manager,
        sample_workplan,
        sample_execution_results
    ):
        """Test successful workplan completion handling."""
        # Create workplan file
        workplan_path = tmp_path / "READY-test-workplan.md"
        workplan_path.write_text(
            "---\n"
            "id: test-workplan\n"
            "status: in_progress\n"
            "---\n"
            "# Test Workplan\n"
            "- [x] task-1: First task\n"
            "- [x] task-2: Second task\n"
        )

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        summary = handler.handle_completion(
            str(workplan_path),
            sample_workplan,
            sample_execution_results
        )

        # Verify summary
        assert isinstance(summary, CompletionSummary)
        assert summary.total_tasks == 2
        assert summary.completed_tasks == 2
        assert summary.failed_tasks == 0
        assert summary.success_rate == 1.0

    def test_handle_completion_with_failures(
        self,
        tmp_path,
        mock_git_manager,
        sample_workplan
    ):
        """Test completion handling with failed tasks."""
        from src.agent.executor.task_executor import TaskType

        workplan_path = tmp_path / "READY-test-workplan.md"
        workplan_path.write_text("# Test Workplan\n")

        execution_results = [
            ExecutionResult(
                success=True,
                task_type=TaskType.CODE,
                phase_reached="complete",
                attempts=1,
                files_modified=["file1.py"],
                error=None
            ),
            ExecutionResult(
                success=False,
                task_type=TaskType.CODE,
                phase_reached="red",
                attempts=3,
                files_modified=[],
                error="Tests failed"
            )
        ]

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        summary = handler.handle_completion(
            str(workplan_path),
            sample_workplan,
            execution_results
        )

        # Verify summary with failures
        assert summary.total_tasks == 2
        assert summary.completed_tasks == 1
        assert summary.failed_tasks == 1
        assert summary.success_rate == 0.5
        assert summary.error_summary is not None


class TestMoveToCompleted:
    """Test moving workplan files to completed directory."""

    def test_move_to_completed_directory(self, tmp_path, mock_git_manager):
        """Test moving workplan to completed directory."""
        workplan_path = tmp_path / "READY-test-workplan.md"
        workplan_path.write_text("# Test Workplan\n")

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        new_path = handler.move_to_completed(str(workplan_path))

        # Verify file moved
        assert not workplan_path.exists()
        assert Path(new_path).exists()

        # Verify new location and naming
        assert "/completed/" in new_path or "\\completed\\" in new_path
        assert "COMPLETED-test-workplan" in new_path

    def test_creates_completed_directory(self, tmp_path, mock_git_manager):
        """Test creates completed directory if it doesn't exist."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text("# Test\n")

        # Ensure completed directory doesn't exist
        completed_dir = tmp_path / "completed"
        assert not completed_dir.exists()

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        new_path = handler.move_to_completed(str(workplan_path))

        # Verify completed directory was created
        assert completed_dir.exists()
        assert completed_dir.is_dir()
        assert Path(new_path).exists()

    def test_filename_with_timestamp(self, tmp_path, mock_git_manager):
        """Test new filename includes timestamp."""
        workplan_path = tmp_path / "READY-feature.md"
        workplan_path.write_text("# Feature\n")

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        new_path = handler.move_to_completed(str(workplan_path))
        filename = Path(new_path).name

        # Should be: COMPLETED-feature-YYYYMMDD-HHMMSS.md
        assert filename.startswith("COMPLETED-feature-")
        assert filename.endswith(".md")

        # Extract timestamp part
        parts = filename.replace("COMPLETED-feature-", "").replace(".md", "")
        # Should match pattern: YYYYMMDD-HHMMSS
        assert len(parts) == 15  # 8 digits + dash + 6 digits
        assert parts[8] == "-"


class TestAddCompletionMetadata:
    """Test adding completion metadata to frontmatter."""

    def test_add_completion_metadata(self, tmp_path, mock_git_manager):
        """Test adding completion metadata to workplan frontmatter."""
        workplan_path = tmp_path / "COMPLETED-test.md"
        workplan_path.write_text(
            "---\n"
            "id: test\n"
            "status: in_progress\n"
            "---\n"
            "# Test\n"
        )

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        summary = CompletionSummary(
            completed_at=datetime.now(),
            total_tasks=5,
            completed_tasks=4,
            failed_tasks=1,
            total_duration=120.5,
            success_rate=0.8
        )

        handler.add_completion_metadata(str(workplan_path), summary)

        # Verify metadata added
        content = workplan_path.read_text()
        assert "status: completed" in content
        assert "total_tasks: 5" in content
        assert "completed_tasks: 4" in content
        assert "failed_tasks: 1" in content
        assert "success_rate: 0.8" in content


class TestFinalCommit:
    """Test final git commit with summary."""

    def test_final_commit_includes_summary(
        self,
        tmp_path,
        mock_git_manager,
        sample_workplan,
        sample_execution_results
    ):
        """Test final commit message includes summary stats."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text("# Test\n")

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        handler.handle_completion(
            str(workplan_path),
            sample_workplan,
            sample_execution_results
        )

        # Verify git commit was called
        assert mock_git_manager.commit.called

        # Get commit message
        call_args = mock_git_manager.commit.call_args
        commit_message = call_args[0][0]

        # Verify summary stats in commit message
        assert "2/2 completed" in commit_message or "2 tasks" in commit_message


class TestEdgeCases:
    """Test edge cases."""

    def test_handle_completion_empty_results(
        self,
        tmp_path,
        mock_git_manager,
        sample_workplan
    ):
        """Test handling completion with no execution results."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text("# Test\n")

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        summary = handler.handle_completion(
            str(workplan_path),
            sample_workplan,
            []
        )

        # Should handle gracefully
        assert summary.total_tasks == 2
        assert summary.completed_tasks == 0

    def test_move_nonexistent_file(self, tmp_path, mock_git_manager):
        """Test moving a file that doesn't exist."""
        workplan_path = tmp_path / "nonexistent.md"

        handler = CompletionHandler(
            base_directory=str(tmp_path),
            git_manager=mock_git_manager
        )

        with pytest.raises(FileNotFoundError):
            handler.move_to_completed(str(workplan_path))


class TestImport:
    """Test module can be imported."""

    def test_import_and_call(self):
        """Test CompletionHandler can be imported."""
        from src.agent.completion_handler import CompletionHandler

        # Should be able to import
        assert CompletionHandler is not None
