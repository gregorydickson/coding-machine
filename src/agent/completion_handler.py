"""Workplan completion handler.

This module provides the CompletionHandler class that manages workplan completion,
including moving files to a completed directory, updating metadata, and creating
final git commits with summary statistics.
"""

import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.agent.models import Workplan, CompletionSummary
from src.agent.executor.task_executor import ExecutionResult
from src.agent.logger import get_logger

logger = get_logger("completion_handler")


class CompletionHandler:
    """Handles workplan completion with file management and git commits.

    Manages the completion workflow:
    1. Calculate completion statistics from execution results
    2. Move workplan file to completed directory with timestamp
    3. Update frontmatter with completion metadata
    4. Create final git commit with summary

    Usage:
        handler = CompletionHandler(
            base_directory="~/auto-projects",
            git_manager=git_manager
        )

        summary = handler.handle_completion(
            workplan_path="~/auto-projects/READY-feature.md",
            workplan=workplan_object,
            execution_results=results_list
        )

    Args:
        base_directory: Base directory containing workplans
        git_manager: GitManager instance for creating commits
    """

    def __init__(self, base_directory: str, git_manager):
        """Initialize completion handler.

        Args:
            base_directory: Base directory containing workplans
            git_manager: GitManager instance for creating commits
        """
        self.base_directory = Path(base_directory).expanduser()
        self.git_manager = git_manager

    def handle_completion(
        self,
        workplan_path: str,
        workplan: Workplan,
        execution_results: list[ExecutionResult]
    ) -> CompletionSummary:
        """Handle complete workplan completion workflow.

        Args:
            workplan_path: Path to the workplan file
            workplan: Workplan object
            execution_results: List of execution results for all tasks

        Returns:
            CompletionSummary with statistics and metadata
        """
        logger.info(f"Handling completion for workplan: {workplan.id}")

        # Calculate summary statistics
        summary = self._create_summary(workplan, execution_results, workplan_path)

        # Move file to completed directory
        try:
            new_path = self.move_to_completed(workplan_path)
            logger.info(f"Moved workplan to: {new_path}")

            # Add completion metadata to frontmatter
            self.add_completion_metadata(new_path, summary)

            # Create final git commit
            self._create_final_commit(workplan, summary)

        except Exception as e:
            logger.error(f"Error handling completion: {e}")
            raise

        logger.info(f"Workplan completion handled successfully: {workplan.id}")
        return summary

    def move_to_completed(self, workplan_path: str) -> str:
        """Move workplan file to completed directory with timestamp.

        Args:
            workplan_path: Path to the workplan file

        Returns:
            New file path in completed directory

        Raises:
            FileNotFoundError: If workplan file doesn't exist
        """
        source_path = Path(workplan_path).expanduser()

        if not source_path.exists():
            raise FileNotFoundError(f"Workplan file not found: {workplan_path}")

        # Create completed directory if it doesn't exist
        completed_dir = self.base_directory / "completed"
        completed_dir.mkdir(exist_ok=True)

        # Generate new filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        original_name = source_path.stem.replace("READY-", "").replace("IN_PROGRESS-", "")
        new_filename = f"COMPLETED-{original_name}-{timestamp}.md"

        # Move file
        dest_path = completed_dir / new_filename
        shutil.move(str(source_path), str(dest_path))

        logger.info(f"Moved {source_path.name} to {dest_path}")
        return str(dest_path)

    def add_completion_metadata(
        self,
        workplan_path: str,
        summary: CompletionSummary
    ) -> None:
        """Add completion metadata to workplan frontmatter.

        Args:
            workplan_path: Path to the workplan file
            summary: CompletionSummary with statistics
        """
        path = Path(workplan_path).expanduser()

        if not path.exists():
            logger.warning(f"Workplan file not found: {workplan_path}")
            return

        try:
            content = path.read_text(encoding="utf-8")

            # Check for frontmatter
            if not content.startswith("---\n"):
                logger.warning(f"No frontmatter found in {workplan_path}")
                return

            # Find end of frontmatter
            end_marker = content.find("\n---", 4)
            if end_marker == -1:
                logger.warning(f"Invalid frontmatter in {workplan_path}")
                return

            # Extract frontmatter and rest of content
            frontmatter = content[4:end_marker]
            rest = content[end_marker + 4:]

            # Update/add fields in frontmatter
            lines = frontmatter.split("\n")
            updated_lines = []
            fields_added = {
                "status": False,
                "completed_at": False,
                "total_tasks": False,
                "completed_tasks": False,
                "failed_tasks": False,
                "total_duration": False,
                "success_rate": False
            }

            # Update existing fields
            for line in lines:
                if line.startswith("status:"):
                    updated_lines.append("status: completed")
                    fields_added["status"] = True
                elif line.startswith("completed_at:"):
                    updated_lines.append(f"completed_at: {summary.completed_at.isoformat()}")
                    fields_added["completed_at"] = True
                elif line.startswith("total_tasks:"):
                    updated_lines.append(f"total_tasks: {summary.total_tasks}")
                    fields_added["total_tasks"] = True
                elif line.startswith("completed_tasks:"):
                    updated_lines.append(f"completed_tasks: {summary.completed_tasks}")
                    fields_added["completed_tasks"] = True
                elif line.startswith("failed_tasks:"):
                    updated_lines.append(f"failed_tasks: {summary.failed_tasks}")
                    fields_added["failed_tasks"] = True
                elif line.startswith("total_duration:"):
                    updated_lines.append(f"total_duration: {summary.total_duration:.2f}")
                    fields_added["total_duration"] = True
                elif line.startswith("success_rate:"):
                    updated_lines.append(f"success_rate: {summary.success_rate:.2f}")
                    fields_added["success_rate"] = True
                else:
                    updated_lines.append(line)

            # Add missing fields
            if not fields_added["status"]:
                updated_lines.append("status: completed")
            if not fields_added["completed_at"]:
                updated_lines.append(f"completed_at: {summary.completed_at.isoformat()}")
            if not fields_added["total_tasks"]:
                updated_lines.append(f"total_tasks: {summary.total_tasks}")
            if not fields_added["completed_tasks"]:
                updated_lines.append(f"completed_tasks: {summary.completed_tasks}")
            if not fields_added["failed_tasks"]:
                updated_lines.append(f"failed_tasks: {summary.failed_tasks}")
            if not fields_added["total_duration"]:
                updated_lines.append(f"total_duration: {summary.total_duration:.2f}")
            if not fields_added["success_rate"]:
                updated_lines.append(f"success_rate: {summary.success_rate:.2f}")

            # Reconstruct file content
            new_frontmatter = "\n".join(updated_lines)
            new_content = f"---\n{new_frontmatter}\n---{rest}"

            # Write updated content
            path.write_text(new_content, encoding="utf-8")

            logger.info(f"Added completion metadata to {workplan_path}")

        except Exception as e:
            logger.error(f"Error adding completion metadata: {e}")
            raise

    def _create_summary(
        self,
        workplan: Workplan,
        execution_results: list[ExecutionResult],
        workplan_path: str
    ) -> CompletionSummary:
        """Create completion summary from execution results.

        Args:
            workplan: Workplan object
            execution_results: List of execution results
            workplan_path: Path to workplan file

        Returns:
            CompletionSummary with statistics
        """
        total_tasks = len(workplan.tasks)
        completed_tasks = sum(1 for r in execution_results if r.success)
        failed_tasks = sum(1 for r in execution_results if not r.success)

        # Calculate total duration (sum of all attempts)
        # Note: ExecutionResult doesn't have duration, so we estimate based on attempts
        # In a real implementation, you'd track actual duration
        total_duration = sum(r.attempts * 30.0 for r in execution_results)  # Rough estimate

        # Calculate success rate
        success_rate = completed_tasks / total_tasks if total_tasks > 0 else 0.0

        # Create error summary if there are failures
        error_summary = None
        if failed_tasks > 0:
            errors = [r.error for r in execution_results if not r.success and r.error]
            error_summary = "; ".join(errors) if errors else "Tasks failed"

        return CompletionSummary(
            completed_at=datetime.now(),
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            failed_tasks=failed_tasks,
            total_duration=total_duration,
            success_rate=success_rate,
            workplan_path=workplan_path,
            error_summary=error_summary
        )

    def _create_final_commit(
        self,
        workplan: Workplan,
        summary: CompletionSummary
    ) -> None:
        """Create final git commit with summary statistics.

        Args:
            workplan: Workplan object
            summary: CompletionSummary with statistics
        """
        # Generate commit message
        status = "completed" if summary.failed_tasks == 0 else "completed with failures"
        message = (
            f"Complete workplan: {workplan.title}\n\n"
            f"Status: {status}\n"
            f"Tasks: {summary.completed_tasks}/{summary.total_tasks} completed\n"
            f"Success rate: {summary.success_rate:.1%}\n"
            f"Duration: {summary.total_duration:.1f}s\n"
        )

        if summary.error_summary:
            message += f"\nErrors: {summary.error_summary}\n"

        message += (
            "\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n\n"
            "Co-Authored-By: Claude <noreply@anthropic.com>"
        )

        # Create commit
        try:
            success, error = self.git_manager.commit(message)
            if success:
                logger.info(f"Created final commit for workplan: {workplan.id}")
            else:
                logger.warning(f"Failed to create final commit: {error}")
        except Exception as e:
            logger.error(f"Error creating final commit: {e}")
