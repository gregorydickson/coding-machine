"""
Main ReACT loop for autonomous coding agent.

Processes workplans from queue, validates them, resolves dependencies,
and executes tasks with state persistence for crash recovery.
"""

import logging
import time
from pathlib import Path
from typing import Optional

from src.agent.config import Config
from src.agent.executor.error_handler import WorkplanHaltError
from src.agent.executor.task_executor import TaskExecutor
from src.agent.git_manager import GitManager
from src.agent.state_manager import StateManager
from src.agent.task_scheduler import TaskScheduler
from src.agent.workplan_parser import parse_workplan
from src.agent.workplan_queue import WorkplanQueue
from src.agent.workplan_validator import WorkplanValidator

logger = logging.getLogger(__name__)


class ReactLoop:
    """Main agent loop that processes workplans continuously.

    The ReACT (Reason-Act-Check-Track) loop:
    1. Reason: Load and validate workplan
    2. Act: Execute tasks in dependency order
    3. Check: Verify acceptance criteria
    4. Track: Persist state for recovery

    Supports crash recovery, keyboard controls, and graceful shutdown.
    """

    def __init__(
        self,
        config: Config,
        queue: WorkplanQueue,
        task_executor: TaskExecutor,
        git_manager: GitManager,
        workplan_validator: WorkplanValidator,
        state_manager: StateManager,
    ) -> None:
        """Initialize ReACT loop.

        Args:
            config: Agent configuration
            queue: Workplan queue
            task_executor: Task execution engine
            git_manager: Git repository manager
            workplan_validator: Workplan validation service
            state_manager: State persistence manager
        """
        self.config = config
        self.queue = queue
        self.task_executor = task_executor
        self.git_manager = git_manager
        self.workplan_validator = workplan_validator
        self.state_manager = state_manager

        self._running = False
        self._paused = False
        self._skip_current = False

    def run(self) -> None:
        """Start main ReACT loop.

        Continuously processes workplans from queue until stopped.
        """
        self._running = True
        logger.info("Starting ReACT loop")

        # Load persisted state for crash recovery
        state = self.state_manager.load_state()
        if state:
            logger.info(
                f"Recovered state: workplan={state['workplan_id']}, "
                f"completed={len(state['completed_task_ids'])} tasks"
            )

        try:
            while self._running:
                # Check for pause signal
                while self._paused and self._running:
                    logger.info("Loop paused, waiting for resume...")
                    time.sleep(1)

                if not self._running:
                    break

                # Get next workplan from queue
                workplan_path = self.queue.dequeue()

                if workplan_path is None:
                    # Queue empty, wait briefly
                    time.sleep(1)
                    continue

                # Mark workplan as in progress
                self.queue.mark_in_progress(workplan_path)

                # Process workplan
                logger.info(f"Processing workplan: {workplan_path}")
                success = self.process_workplan(workplan_path)

                # Mark workplan as completed
                if success:
                    self.queue.mark_completed(workplan_path)
                    logger.info(f"Workplan completed: {workplan_path}")
                else:
                    logger.error(f"Workplan failed: {workplan_path}")
                    # Mark as completed to prevent reprocessing
                    self.queue.mark_completed(workplan_path)

        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt, shutting down...")
        finally:
            self._running = False
            logger.info("ReACT loop stopped")

    def stop(self) -> None:
        """Signal loop to stop gracefully."""
        logger.info("Stop signal received")
        self._running = False

    def pause(self) -> None:
        """Pause loop execution."""
        logger.info("Pause signal received")
        self._paused = True

    def resume(self) -> None:
        """Resume loop execution."""
        logger.info("Resume signal received")
        self._paused = False

    def skip_current_task(self) -> None:
        """Skip current task and move to next."""
        logger.info("Skip signal received")
        self._skip_current = True

    def process_workplan(self, workplan_path: str) -> bool:
        """Process single workplan.

        Args:
            workplan_path: Path to workplan markdown file

        Returns:
            True if workplan completed successfully, False otherwise
        """
        try:
            # Parse workplan
            workplan = parse_workplan(workplan_path)

            logger.info(
                f"Loaded workplan: {workplan.id} ({len(workplan.tasks)} tasks)"
            )

            # Validate workplan
            is_valid, errors = self.workplan_validator.validate(workplan)
            if not is_valid:
                logger.error(f"Workplan validation failed:")
                for error in errors:
                    logger.error(f"  - {error}")
                return False

            logger.info("Workplan validation passed")

            # Setup project directory
            project_dir = Path(workplan.base_directory).expanduser()
            project_dir.mkdir(parents=True, exist_ok=True)

            # Initialize git repository if needed
            try:
                self.git_manager.initialize_repo(str(project_dir))
            except Exception as e:
                logger.warning(f"Git initialization failed: {e}")

            # Resolve task dependencies (topological sort)
            scheduler = TaskScheduler()
            ordered_tasks = scheduler.schedule_tasks(workplan.tasks)

            logger.info(
                f"Tasks scheduled in dependency order: "
                f"{[t.id for t in ordered_tasks]}"
            )

            # Load state to skip already completed tasks
            state = self.state_manager.load_state()
            completed_task_ids = set()
            if state and state["workplan_id"] == workplan.id:
                completed_task_ids = set(state["completed_task_ids"])
                logger.info(
                    f"Resuming from state: {len(completed_task_ids)} tasks already completed"
                )

            # Execute tasks in order
            for task in ordered_tasks:
                # Check if task already completed (crash recovery)
                if task.id in completed_task_ids:
                    logger.info(f"Skipping completed task: {task.id}")
                    continue

                # Check for skip signal
                if self._skip_current:
                    logger.info(f"Skipping task: {task.id}")
                    self._skip_current = False
                    continue

                # Check for stop signal
                if not self._running:
                    logger.info("Stop signal received, halting workplan")
                    return False

                # Execute task
                logger.info(f"Executing task: {task.id}")
                try:
                    success = self.task_executor.execute_task(
                        task, workplan, str(project_dir)
                    )

                    if success:
                        # Add to completed tasks
                        completed_task_ids.add(task.id)

                        # Save state after each task
                        self.state_manager.save_state(
                            workplan.id, list(completed_task_ids)
                        )

                        logger.info(f"Task completed: {task.id}")
                    else:
                        logger.error(f"Task failed: {task.id}")
                        return False

                except WorkplanHaltError as e:
                    logger.error(
                        f"Workplan halted due to task failure: {task.id}"
                    )
                    logger.error(f"Error: {e}")
                    return False
                except Exception as e:
                    logger.error(f"Unexpected error executing task {task.id}: {e}")
                    return False

            # All tasks completed successfully
            logger.info(f"All tasks completed for workplan: {workplan.id}")

            # Clear state on successful completion
            self.state_manager.clear_state()

            return True

        except Exception as e:
            logger.error(f"Error processing workplan: {e}", exc_info=True)
            return False
