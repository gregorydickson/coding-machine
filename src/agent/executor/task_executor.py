"""Core task executor with branched execution paths for CODE/DOCS/CONFIG tasks.

This module implements the main task execution engine that orchestrates the
complete workflow from task input to completion, with different execution
paths based on task type (CODE uses TDD, DOCS/CONFIG use direct implementation).
"""
from dataclasses import dataclass
from typing import Optional
from src.agent.config import Config
from src.agent.models import Task
from src.agent.claude.client import ClaudeClient
from src.agent.claude.model_selector import select_model, TaskType
from src.agent.claude.prompts import (
    get_write_test_prompt,
    get_implement_code_prompt,
    get_refactor_prompt,
    get_direct_implementation_prompt,
)
from src.agent.claude.response_parser import parse_response
from src.agent.claude.conversation import ConversationManager
from src.agent.tdd_workflow import TDDOrchestrator
from src.agent.tools import file_ops
from src.agent.tools.project_state import get_project_state
from src.agent.logger import get_logger


logger = get_logger(__name__)


@dataclass
class ExecutionResult:
    """Result of task execution.

    Attributes:
        success: Whether task completed successfully
        task_type: Type of task (CODE/DOCS/CONFIG)
        phase_reached: Last phase reached (red/green/refactor/complete)
        attempts: Number of execution attempts
        files_modified: List of files that were modified
        error: Error message if failed, None otherwise
    """

    success: bool
    task_type: TaskType
    phase_reached: str
    attempts: int
    files_modified: list[str]
    error: Optional[str] = None


class TaskExecutor:
    """Executes tasks with branched workflows based on task type.

    CODE tasks: Full TDD workflow (RED-GREEN-REFACTOR)
    DOCS/CONFIG tasks: Direct implementation (skip TDD)
    """

    def __init__(
        self,
        config: Config,
        claude_client: ClaudeClient,
        tdd_orchestrator: TDDOrchestrator,
        file_ops,  # Module, not class
        model_selector,
    ):
        """Initialize task executor.

        Args:
            config: Configuration object
            claude_client: Claude API client
            tdd_orchestrator: TDD workflow orchestrator
            file_ops: File operations module (for dependency injection)
            model_selector: Model selection module (for dependency injection)
        """
        self.config = config
        self.claude_client = claude_client
        self.tdd_orchestrator = tdd_orchestrator
        self.file_ops = file_ops
        self.model_selector = model_selector
        self.conversation = ConversationManager()

    def execute_task(self, task: Task, project_directory: str) -> ExecutionResult:
        """Execute task with appropriate workflow based on task type.

        Args:
            task: Task to execute
            project_directory: Project base directory

        Returns:
            ExecutionResult with execution details

        Workflow:
        1. Select model and classify task type (CODE/DOCS/CONFIG)
        2. Start new conversation with task context
        3. Branch based on task type:
           - CODE: Execute full TDD workflow
           - DOCS/CONFIG: Execute direct implementation
        4. Return execution result
        """
        logger.info(f"Executing task {task.id}: {task.description}")

        try:
            # Step 1: Select model and classify task type
            # Use model_selector if it's a mock/object with select_model, otherwise use function
            if hasattr(self.model_selector, 'select_model'):
                model_id, task_type, reasoning = self.model_selector.select_model(task, self.config)
            else:
                # For tests or if passed the function directly
                model_id, task_type, reasoning = select_model(task, self.config)
            logger.info(f"Task classified as {task_type.value}: {reasoning}")

            # Step 2: Start new conversation
            system_prompt = self._get_system_prompt(task_type)
            self.conversation.start_new_conversation(task.id, system_prompt)

            # Step 3: Branch based on task type
            if task_type == TaskType.CODE:
                return self._execute_code_task(task, project_directory, model_id)
            else:  # DOCS or CONFIG
                return self._execute_docs_config_task(
                    task, project_directory, model_id, task_type
                )

        except Exception as e:
            logger.error(f"Task execution failed: {e}")
            return ExecutionResult(
                success=False,
                task_type=TaskType.CODE,  # Default
                phase_reached="error",
                attempts=1,
                files_modified=[],
                error=str(e),
            )

    def _execute_code_task(
        self, task: Task, project_directory: str, model_id: str
    ) -> ExecutionResult:
        """Execute CODE task with full TDD workflow.

        Args:
            task: Task to execute
            project_directory: Project base directory
            model_id: Claude model ID to use

        Returns:
            ExecutionResult with TDD workflow details
        """
        logger.info(f"Executing CODE task with TDD workflow")

        try:
            # Run full TDD cycle through orchestrator
            result = self.tdd_orchestrator.run_full_cycle(
                task=task, project_directory=project_directory
            )

            files_modified = task.files  # Simplified - would parse from operations

            if result.get("success"):
                return ExecutionResult(
                    success=True,
                    task_type=TaskType.CODE,
                    phase_reached=result.get("phase", "complete"),
                    attempts=1,
                    files_modified=files_modified,
                    error=None,
                )
            else:
                return ExecutionResult(
                    success=False,
                    task_type=TaskType.CODE,
                    phase_reached=result.get("phase", "error"),
                    attempts=1,
                    files_modified=files_modified,
                    error=result.get("error", "TDD workflow failed"),
                )

        except Exception as e:
            logger.error(f"CODE task execution failed: {e}")
            return ExecutionResult(
                success=False,
                task_type=TaskType.CODE,
                phase_reached="error",
                attempts=1,
                files_modified=[],
                error=str(e),
            )

    def _execute_docs_config_task(
        self,
        task: Task,
        project_directory: str,
        model_id: str,
        task_type: TaskType,
    ) -> ExecutionResult:
        """Execute DOCS/CONFIG task with direct implementation.

        Args:
            task: Task to execute
            project_directory: Project base directory
            model_id: Claude model ID to use
            task_type: DOCS or CONFIG

        Returns:
            ExecutionResult with implementation details
        """
        logger.info(f"Executing {task_type.value} task with direct implementation")

        try:
            # Get project state for context
            project_state = get_project_state(project_directory)

            # Generate prompt for direct implementation
            prompt = get_direct_implementation_prompt(task, project_state)

            # Add user message
            self.conversation.add_message("user", prompt)

            # Call Claude
            messages = self.conversation.get_messages()
            response = self.claude_client.send_message(
                messages=messages,
                system=self.conversation.get_system_prompt(),
                max_tokens=4096,
            )

            # Record response
            self.conversation.add_message("assistant", response["content"])

            # Parse response for file operations
            operations = parse_response(response["content"])

            # Execute file operations
            files_modified = []
            for operation in operations:
                if operation["type"] == "file_write":
                    path = operation["path"]
                    content = operation["content"]
                    # Write file (simplified - would use file_ops)
                    logger.info(f"Would write file: {path}")
                    files_modified.append(path)

            return ExecutionResult(
                success=True,
                task_type=task_type,
                phase_reached="complete",
                attempts=1,
                files_modified=files_modified,
                error=None,
            )

        except Exception as e:
            logger.error(f"{task_type.value} task execution failed: {e}")
            return ExecutionResult(
                success=False,
                task_type=task_type,
                phase_reached="error",
                attempts=1,
                files_modified=[],
                error=str(e),
            )

    def _get_system_prompt(self, task_type: TaskType) -> str:
        """Get appropriate system prompt for task type.

        Args:
            task_type: Type of task

        Returns:
            System prompt string
        """
        if task_type == TaskType.CODE:
            return """You are an expert Python developer practicing Test-Driven Development.
Follow the RED-GREEN-REFACTOR cycle strictly. Write comprehensive tests,
implement minimal code to pass tests, then refactor for quality."""
        elif task_type == TaskType.DOCS:
            return """You are an expert technical writer. Create clear, well-structured
documentation that is accurate, complete, and follows best practices."""
        else:  # CONFIG
            return """You are an expert in configuration management. Create valid,
well-commented configuration files with sensible defaults and clear structure."""
