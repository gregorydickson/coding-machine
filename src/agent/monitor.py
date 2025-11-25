"""
Directory monitoring service for autonomous coding agent.

Monitors directory for READY-*.md workplan files and adds them to the queue.
"""

import logging
import re
import time
from pathlib import Path
from typing import Dict, Optional

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from src.agent.workplan_queue import WorkplanQueue

logger = logging.getLogger(__name__)


class DirectoryMonitor:
    """Monitors directory for READY-*.md workplan files.

    Uses watchdog library to detect file creation and modification events.
    Implements debouncing to prevent duplicate processing of the same file.
    """

    # Pattern for matching READY-*.md files
    READY_PATTERN = re.compile(r"^READY-.*\.md$")

    def __init__(
        self,
        base_directory: str,
        queue: WorkplanQueue,
        debounce_seconds: float = 1.0,
    ) -> None:
        """Initialize directory monitor.

        Args:
            base_directory: Directory to monitor for workplan files
            queue: WorkplanQueue to add detected workplans to
            debounce_seconds: Minimum time between processing same file (default 1.0)
        """
        self.base_directory = base_directory
        self.queue = queue
        self.debounce_seconds = debounce_seconds
        self._observer: Optional[Observer] = None
        self._last_seen: Dict[str, float] = {}

    def _is_ready_workplan(self, file_path: str) -> bool:
        """Check if file matches READY-*.md pattern.

        Args:
            file_path: Full path to file

        Returns:
            True if file matches pattern, False otherwise
        """
        filename = Path(file_path).name
        return bool(self.READY_PATTERN.match(filename))

    def _should_process(self, file_path: str) -> bool:
        """Check if file should be processed (debounce check).

        Args:
            file_path: Full path to file

        Returns:
            True if file should be processed, False if within debounce period
        """
        now = time.time()
        last_seen = self._last_seen.get(file_path, 0)

        if now - last_seen < self.debounce_seconds:
            logger.debug(f"Debouncing file: {file_path}")
            return False

        self._last_seen[file_path] = now
        return True

    def on_file_created(self, file_path: str) -> None:
        """Handle file creation event.

        Args:
            file_path: Full path to created file
        """
        if not self._is_ready_workplan(file_path):
            return

        if not self._should_process(file_path):
            return

        logger.info(f"Detected new workplan: {file_path}")
        self.queue.enqueue(file_path)

    def on_file_modified(self, file_path: str) -> None:
        """Handle file modification event.

        Args:
            file_path: Full path to modified file
        """
        if not self._is_ready_workplan(file_path):
            return

        if not self._should_process(file_path):
            return

        logger.info(f"Detected modified workplan: {file_path}")
        self.queue.enqueue(file_path)

    def _initial_scan(self) -> None:
        """Scan directory for existing READY-*.md files.

        Called when monitor starts to detect pre-existing workplan files.
        """
        base_path = Path(self.base_directory)
        if not base_path.exists():
            logger.warning(f"Base directory does not exist: {self.base_directory}")
            return

        for file_path in base_path.glob("READY-*.md"):
            logger.info(f"Found existing workplan: {file_path}")
            self.queue.enqueue(str(file_path))

    def start(self) -> None:
        """Start monitoring directory in background thread.

        Performs initial scan and begins watching for file events.
        """
        logger.info(f"Starting directory monitor: {self.base_directory}")

        # Perform initial scan
        self._initial_scan()

        # Create event handler
        event_handler = _WorkplanEventHandler(self)

        # Create and start observer
        self._observer = Observer()
        self._observer.schedule(
            event_handler, self.base_directory, recursive=False
        )
        self._observer.start()

        logger.info("Directory monitor started")

    def stop(self) -> None:
        """Stop monitoring directory gracefully.

        Waits for observer thread to finish.
        """
        if self._observer is None:
            return

        logger.info("Stopping directory monitor")

        if self._observer.is_alive():
            self._observer.stop()
            self._observer.join()

        logger.info("Directory monitor stopped")


class _WorkplanEventHandler(FileSystemEventHandler):
    """Internal event handler for watchdog file system events."""

    def __init__(self, monitor: DirectoryMonitor):
        """Initialize event handler.

        Args:
            monitor: DirectoryMonitor instance to delegate events to
        """
        super().__init__()
        self.monitor = monitor

    def on_created(self, event: FileSystemEvent) -> None:
        """Handle file creation events.

        Args:
            event: File system event
        """
        if event.is_directory:
            return
        self.monitor.on_file_created(event.src_path)

    def on_modified(self, event: FileSystemEvent) -> None:
        """Handle file modification events.

        Args:
            event: File system event
        """
        if event.is_directory:
            return
        self.monitor.on_file_modified(event.src_path)
