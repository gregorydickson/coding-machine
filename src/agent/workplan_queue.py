"""
Workplan queue manager for autonomous coding agent.

Provides thread-safe FIFO queue with priority support for managing workplan execution order.
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Optional


@dataclass(order=True)
class QueueItem:
    """Represents a workplan in the queue with priority and timestamp."""

    priority: int = field(compare=True)
    timestamp: float = field(compare=True)
    workplan_path: str = field(compare=False)

    def __init__(self, workplan_path: str, priority: int = 0):
        """Initialize queue item with path and priority."""
        self.workplan_path = workplan_path
        self.priority = -priority  # Negative for max-heap behavior (higher priority first)
        self.timestamp = time.time()


class WorkplanQueue:
    """Thread-safe FIFO queue for managing workplan execution order.

    Supports priority-based ordering where higher priority workplans are processed first.
    For workplans with the same priority, uses FIFO ordering based on insertion time.
    """

    def __init__(self) -> None:
        """Initialize empty workplan queue."""
        self._queue: list[QueueItem] = []
        self._in_progress: set[str] = set()
        self._completed: set[str] = set()
        self._lock = threading.Lock()

    def enqueue(self, workplan_path: str, priority: int = 0) -> None:
        """Add workplan to queue.

        Args:
            workplan_path: Path to workplan file
            priority: Priority level (higher = processed first), default 0
        """
        with self._lock:
            item = QueueItem(workplan_path, priority)
            self._queue.append(item)
            # Sort by priority (descending) then timestamp (ascending)
            self._queue.sort()

    def dequeue(self) -> Optional[str]:
        """Get next workplan from queue.

        Returns:
            Path to next workplan, or None if queue is empty
        """
        with self._lock:
            if not self._queue:
                return None
            item = self._queue.pop(0)
            return item.workplan_path

    def mark_in_progress(self, workplan_path: str) -> None:
        """Mark workplan as currently being processed.

        Args:
            workplan_path: Path to workplan file
        """
        with self._lock:
            self._in_progress.add(workplan_path)

    def mark_completed(self, workplan_path: str) -> None:
        """Mark workplan as completed and remove from in-progress.

        Args:
            workplan_path: Path to workplan file
        """
        with self._lock:
            self._in_progress.discard(workplan_path)
            self._completed.add(workplan_path)

    def get_status(self) -> dict[str, int]:
        """Get current queue statistics.

        Returns:
            Dictionary with counts for pending, in_progress, and completed workplans
        """
        with self._lock:
            return {
                "pending": len(self._queue),
                "in_progress": len(self._in_progress),
                "completed": len(self._completed),
            }

    def is_empty(self) -> bool:
        """Check if queue has any pending workplans.

        Returns:
            True if no pending workplans, False otherwise
        """
        with self._lock:
            return len(self._queue) == 0
