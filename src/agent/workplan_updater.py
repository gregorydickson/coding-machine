"""Workplan status updater with file locking for safe real-time updates.

This module provides the WorkplanUpdater class that updates task status
in workplan markdown files in real-time using file locking for safe
concurrent access.
"""

import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.agent.file_lock import FileLock
from src.agent.models import TaskStatus
from src.agent.logger import get_logger

logger = get_logger("workplan_updater")


class WorkplanUpdater:
    """Updates workplan files with task status changes using file locking.

    Provides real-time updates to workplan markdown files, updating checkboxes
    and frontmatter status fields while preserving formatting.

    Usage:
        updater = WorkplanUpdater()

        # Mark task as complete
        updater.mark_task_complete("path/to/READY-workplan.md", "task-1")

        # Update task status
        updater.update_task_status(
            "path/to/READY-workplan.md",
            "task-2",
            TaskStatus.COMPLETED
        )

        # Update frontmatter
        updater.update_frontmatter_status(
            "path/to/READY-workplan.md",
            "completed",
            add_timestamp=True
        )

    Args:
        lock_timeout: Timeout in seconds for acquiring file lock (default: 10.0)
    """

    def __init__(self, lock_timeout: float = 10.0):
        """Initialize workplan updater.

        Args:
            lock_timeout: Timeout in seconds for acquiring file lock
        """
        self.lock_timeout = lock_timeout

    def update_task_status(
        self,
        workplan_path: str,
        task_id: str,
        status: TaskStatus
    ) -> bool:
        """Update task status in workplan file with file locking.

        Updates the checkbox for the specified task. Only TaskStatus.COMPLETED
        changes the checkbox from [ ] to [x]. Other statuses are tracked
        separately but don't modify the checkbox.

        Args:
            workplan_path: Path to the workplan markdown file
            task_id: ID of the task to update (e.g., "task-1", "9.1-workplan-updater")
            status: New status for the task

        Returns:
            True if update succeeded, False otherwise
        """
        path = Path(workplan_path).expanduser()

        # Check file exists
        if not path.exists():
            logger.error(f"Workplan file not found: {workplan_path}")
            return False

        try:
            with FileLock(str(path), timeout=self.lock_timeout):
                # Read current content
                content = path.read_text(encoding="utf-8")

                # Find task checkbox pattern: - [ ] task-id: or - [x] task-id:
                # Support various formats: task-1, 9.1-workplan-updater, etc.
                task_pattern = rf"^(\s*-\s+\[)[ x](\]\s+{re.escape(task_id)}:)"

                # Check if task exists
                if not re.search(task_pattern, content, re.MULTILINE):
                    logger.warning(
                        f"Task {task_id} not found in workplan: {workplan_path}"
                    )
                    return False

                # Only update checkbox for COMPLETED status
                if status == TaskStatus.COMPLETED:
                    # Replace [ ] with [x] for this task
                    updated_content = re.sub(
                        task_pattern,
                        r"\1x\2",
                        content,
                        flags=re.MULTILINE
                    )
                else:
                    # For other statuses, content stays the same
                    # (status tracking happens elsewhere)
                    updated_content = content

                # Write updated content
                path.write_text(updated_content, encoding="utf-8")

                logger.info(
                    f"Updated task {task_id} to {status.value} in {workplan_path}"
                )
                return True

        except TimeoutError:
            logger.error(
                f"Timeout acquiring lock for {workplan_path} "
                f"after {self.lock_timeout} seconds"
            )
            return False
        except Exception as e:
            logger.error(f"Error updating task status: {e}")
            return False

    def mark_task_complete(self, workplan_path: str, task_id: str) -> bool:
        """Convenience method to mark a task as complete.

        Args:
            workplan_path: Path to the workplan markdown file
            task_id: ID of the task to mark complete

        Returns:
            True if update succeeded, False otherwise
        """
        return self.update_task_status(
            workplan_path,
            task_id,
            TaskStatus.COMPLETED
        )

    def update_frontmatter_status(
        self,
        workplan_path: str,
        status: str,
        add_timestamp: bool = False
    ) -> bool:
        """Update status field in frontmatter YAML block.

        Args:
            workplan_path: Path to the workplan markdown file
            status: New status value (e.g., "completed", "in_progress")
            add_timestamp: If True, add completed_at timestamp field

        Returns:
            True if update succeeded, False otherwise
        """
        path = Path(workplan_path).expanduser()

        # Check file exists
        if not path.exists():
            logger.error(f"Workplan file not found: {workplan_path}")
            return False

        try:
            with FileLock(str(path), timeout=self.lock_timeout):
                # Read current content
                content = path.read_text(encoding="utf-8")

                # Check for frontmatter block (starts with --- and ends with ---)
                frontmatter_pattern = r"^---\n(.*?)^---"
                match = re.search(frontmatter_pattern, content, re.MULTILINE | re.DOTALL)

                if not match:
                    logger.warning(
                        f"No frontmatter found in {workplan_path}, skipping update"
                    )
                    return False

                frontmatter_content = match.group(1)

                # Update status field
                status_pattern = r"^status:\s*.*$"
                if re.search(status_pattern, frontmatter_content, re.MULTILINE):
                    # Replace existing status
                    updated_frontmatter = re.sub(
                        status_pattern,
                        f"status: {status}",
                        frontmatter_content,
                        flags=re.MULTILINE
                    )
                else:
                    # Add status field if not present
                    updated_frontmatter = frontmatter_content.rstrip() + f"\nstatus: {status}\n"

                # Add timestamp if requested
                if add_timestamp:
                    timestamp = datetime.now().isoformat()
                    completed_pattern = r"^completed_at:\s*.*$"

                    if re.search(completed_pattern, updated_frontmatter, re.MULTILINE):
                        # Update existing timestamp
                        updated_frontmatter = re.sub(
                            completed_pattern,
                            f"completed_at: {timestamp}",
                            updated_frontmatter,
                            flags=re.MULTILINE
                        )
                    else:
                        # Add timestamp field
                        updated_frontmatter = updated_frontmatter.rstrip() + f"\ncompleted_at: {timestamp}\n"

                # Replace frontmatter in content
                updated_content = re.sub(
                    frontmatter_pattern,
                    f"---\n{updated_frontmatter}---",
                    content,
                    count=1,
                    flags=re.MULTILINE | re.DOTALL
                )

                # Write updated content
                path.write_text(updated_content, encoding="utf-8")

                logger.info(
                    f"Updated frontmatter status to {status} in {workplan_path}"
                )
                return True

        except TimeoutError:
            logger.error(
                f"Timeout acquiring lock for {workplan_path} "
                f"after {self.lock_timeout} seconds"
            )
            return False
        except Exception as e:
            logger.error(f"Error updating frontmatter: {e}")
            return False
