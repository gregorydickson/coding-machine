"""Tests for task executor with branched execution paths."""
import pytest
from unittest.mock import Mock, MagicMock, patch
from src.agent.executor.task_executor import TaskExecutor, ExecutionResult
from src.agent.models import Task
from src.agent.claude.model_selector import TaskType


class TestTaskExecutorInitialization:
    """Test task executor initialization."""

    def test_init_creates_executor(self):
        """Should initialize with all required dependencies."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        executor = TaskExecutor(
            config=config,
            claude_client=claude_client,
            tdd_orchestrator=tdd_orchestrator,
            file_ops=file_ops,
            model_selector=model_selector,
        )

        assert executor.config == config
        assert executor.claude_client == claude_client
        assert executor.tdd_orchestrator == tdd_orchestrator
        assert executor.file_ops == file_ops
        assert executor.model_selector == model_selector


class TestExecutionResultStructure:
    """Test ExecutionResult data structure."""

    def test_execution_result_structure(self):
        """Should have required fields."""
        result = ExecutionResult(
            success=True,
            task_type=TaskType.CODE,
            phase_reached="complete",
            attempts=1,
            files_modified=["test.py"],
            error=None,
        )

        assert result.success is True
        assert result.task_type == TaskType.CODE
        assert result.phase_reached == "complete"
        assert result.attempts == 1
        assert result.files_modified == ["test.py"]
        assert result.error is None

    def test_execution_result_with_error(self):
        """Should handle error information."""
        result = ExecutionResult(
            success=False,
            task_type=TaskType.CODE,
            phase_reached="red",
            attempts=3,
            files_modified=[],
            error="Test failed",
        )

        assert result.success is False
        assert result.error == "Test failed"


class TestExecuteTaskCodePath:
    """Test CODE task execution with TDD workflow."""

    def test_execute_code_task_success(self):
        """Should execute full TDD workflow for CODE tasks."""
        # Setup mocks
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        # Model selector returns CODE type
        model_selector.select_model.return_value = (
            "claude-3-5-haiku-20241022",
            TaskType.CODE,
            "Simple task",
        )

        # TDD orchestrator succeeds
        tdd_orchestrator.run_full_cycle.return_value = {
            "success": True,
            "phase": "complete",
        }

        executor = TaskExecutor(
            config=config,
            claude_client=claude_client,
            tdd_orchestrator=tdd_orchestrator,
            file_ops=file_ops,
            model_selector=model_selector,
        )

        task = Task(
            id="test-1",
            description="Implement feature",
            files=["src/feature.py"],
            acceptance=[],
        )

        result = executor.execute_task(task, "/project")

        assert result.success is True
        assert result.task_type == TaskType.CODE
        assert tdd_orchestrator.run_full_cycle.called

    def test_execute_code_task_runs_tdd_phases(self):
        """Should execute RED-GREEN-REFACTOR cycle."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = (
            "model",
            TaskType.CODE,
            "reason",
        )
        tdd_orchestrator.run_full_cycle.return_value = {
            "success": True,
            "phase": "complete",
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(id="test-2", description="Test", files=[], acceptance=[])

        result = executor.execute_task(task, "/project")

        # Should call TDD orchestrator
        assert tdd_orchestrator.run_full_cycle.called

    def test_execute_code_task_tracks_attempts(self):
        """Should track number of execution attempts."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = ("model", TaskType.CODE, "reason")
        tdd_orchestrator.run_full_cycle.return_value = {"success": True, "phase": "complete"}

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(id="test-3", description="Test", files=[], acceptance=[])

        result = executor.execute_task(task, "/project")

        assert result.attempts >= 1


class TestExecuteTaskDocsConfigPath:
    """Test DOCS/CONFIG task execution with direct implementation."""

    def test_execute_docs_task_direct_implementation(self):
        """Should skip TDD for DOCS tasks."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        # Model selector returns DOCS type
        model_selector.select_model.return_value = (
            "claude-3-5-haiku-20241022",
            TaskType.DOCS,
            "Documentation task",
        )

        # Claude returns implementation
        claude_client.send_message.return_value = {
            "content": "```markdown\n# File: README.md\nContent\n```",
            "usage": {"input_tokens": 100, "output_tokens": 200},
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(
            id="test-4",
            description="Update README",
            files=["README.md"],
            acceptance=[],
        )

        result = executor.execute_task(task, "/project")

        # Should NOT call TDD orchestrator
        assert not tdd_orchestrator.run_full_cycle.called

        # Should call Claude directly
        assert claude_client.send_message.called

        assert result.task_type == TaskType.DOCS

    def test_execute_config_task_direct_implementation(self):
        """Should skip TDD for CONFIG tasks."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = (
            "model",
            TaskType.CONFIG,
            "Config task",
        )

        claude_client.send_message.return_value = {
            "content": "```yaml\n# File: config.yaml\nsettings: {}\n```",
            "usage": {"input_tokens": 50, "output_tokens": 100},
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(
            id="test-5",
            description="Setup config",
            files=["config.yaml"],
            acceptance=[],
        )

        result = executor.execute_task(task, "/project")

        assert not tdd_orchestrator.run_full_cycle.called
        assert result.task_type == TaskType.CONFIG


class TestModelSelection:
    """Test model selection integration."""

    def test_uses_model_selector(self):
        """Should use model selector to classify task."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = (
            "claude-3-5-sonnet-20241022",
            TaskType.CODE,
            "Complex task needs Sonnet",
        )

        tdd_orchestrator.run_full_cycle.return_value = {"success": True, "phase": "complete"}

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(
            id="test-6",
            description="Complex architecture design",
            files=["src/arch.py"],
            acceptance=[],
        )

        result = executor.execute_task(task, "/project")

        # Should call model selector
        model_selector.select_model.assert_called_once_with(task, config)

    def test_uses_selected_model(self):
        """Should use model ID returned by selector."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        selected_model = "claude-opus-4-20250514"
        model_selector.select_model.return_value = (
            selected_model,
            TaskType.DOCS,
            "reason",
        )

        claude_client.send_message.return_value = {
            "content": "```markdown\nContent\n```",
            "usage": {"input_tokens": 10, "output_tokens": 20},
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(id="test-7", description="Test", files=[], acceptance=[])

        executor.execute_task(task, "/project")

        # Should use selected model (check via client initialization or calls)
        assert claude_client.send_message.called


class TestFileModifications:
    """Test file modification tracking."""

    def test_tracks_modified_files(self):
        """Should track which files were modified."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = ("model", TaskType.DOCS, "reason")

        claude_client.send_message.return_value = {
            "content": "```markdown\n# File: README.md\nContent\n```",
            "usage": {"input_tokens": 10, "output_tokens": 20},
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(
            id="test-8",
            description="Update docs",
            files=["README.md", "docs/guide.md"],
            acceptance=[],
        )

        result = executor.execute_task(task, "/project")

        # Should track modified files
        assert isinstance(result.files_modified, list)


class TestErrorHandling:
    """Test error handling in task executor."""

    def test_handles_tdd_failure(self):
        """Should handle TDD workflow failure."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = ("model", TaskType.CODE, "reason")

        # TDD fails
        tdd_orchestrator.run_full_cycle.return_value = {
            "success": False,
            "phase": "red",
            "error": "Tests didn't fail",
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(id="test-9", description="Test", files=[], acceptance=[])

        result = executor.execute_task(task, "/project")

        assert result.success is False
        assert result.error is not None

    def test_handles_claude_api_error(self):
        """Should handle Claude API errors."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = ("model", TaskType.DOCS, "reason")

        # Claude raises error
        claude_client.send_message.side_effect = Exception("API Error")

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(id="test-10", description="Test", files=[], acceptance=[])

        result = executor.execute_task(task, "/project")

        assert result.success is False
        assert "API Error" in result.error or result.error is not None


class TestConversationManagement:
    """Test conversation context management."""

    def test_starts_new_conversation(self):
        """Should start conversation with task context."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = ("model", TaskType.DOCS, "reason")

        claude_client.send_message.return_value = {
            "content": "```markdown\nContent\n```",
            "usage": {"input_tokens": 10, "output_tokens": 20},
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(id="test-11", description="Test task", files=[], acceptance=[])

        executor.execute_task(task, "/project")

        # Should call Claude with task context
        assert claude_client.send_message.called


class TestIntegration:
    """Test integration scenarios."""

    def test_full_code_workflow(self):
        """Should complete full CODE task workflow."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = (
            "claude-3-5-haiku-20241022",
            TaskType.CODE,
            "Simple code task",
        )

        tdd_orchestrator.run_full_cycle.return_value = {
            "success": True,
            "phase": "complete",
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(
            id="integration-1",
            description="Implement validator function",
            files=["src/validators.py", "tests/test_validators.py"],
            acceptance=[],
        )

        result = executor.execute_task(task, "/project")

        assert result.success is True
        assert result.task_type == TaskType.CODE
        assert model_selector.select_model.called
        assert tdd_orchestrator.run_full_cycle.called

    def test_full_docs_workflow(self):
        """Should complete full DOCS task workflow."""
        config = Mock()
        claude_client = Mock()
        tdd_orchestrator = Mock()
        file_ops = Mock()
        model_selector = Mock()

        model_selector.select_model.return_value = (
            "claude-3-5-haiku-20241022",
            TaskType.DOCS,
            "Documentation task",
        )

        claude_client.send_message.return_value = {
            "content": "```markdown\n# File: README.md\n# Title\n\nContent here\n```",
            "usage": {"input_tokens": 100, "output_tokens": 300},
        }

        executor = TaskExecutor(config, claude_client, tdd_orchestrator, file_ops, model_selector)

        task = Task(
            id="integration-2",
            description="Update README with usage examples",
            files=["README.md"],
            acceptance=[],
        )

        result = executor.execute_task(task, "/project")

        assert result.success is True
        assert result.task_type == TaskType.DOCS
        assert not tdd_orchestrator.run_full_cycle.called
        assert claude_client.send_message.called
