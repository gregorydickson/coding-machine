"""
Tests for directory monitoring service.

Following TDD: Write failing tests first, then implement to pass.
"""

import os
import tempfile
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.agent.monitor import DirectoryMonitor
from src.agent.workplan_queue import WorkplanQueue


class TestDirectoryMonitorInit:
    """Test DirectoryMonitor initialization."""

    def test_init_creates_monitor(self):
        """Monitor should initialize with directory and queue."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)
            assert monitor.base_directory == tmpdir
            assert monitor.queue is queue

    def test_init_with_custom_debounce(self):
        """Monitor should accept custom debounce setting."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue, debounce_seconds=2.0)
            assert monitor.debounce_seconds == 2.0


class TestInitialScan:
    """Test initial directory scan for existing workplans."""

    def test_initial_scan_finds_existing_workplans(self):
        """Monitor should scan for existing READY-*.md files on start."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create some workplan files
            (Path(tmpdir) / "READY-01-test.md").touch()
            (Path(tmpdir) / "READY-02-test.md").touch()
            (Path(tmpdir) / "other.md").touch()  # Should be ignored

            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)
            monitor._initial_scan()

            # Should have found 2 workplans
            status = queue.get_status()
            assert status["pending"] == 2

    def test_initial_scan_ignores_non_ready_files(self):
        """Monitor should only scan READY-*.md files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create files that should be ignored
            (Path(tmpdir) / "DONE-01-test.md").touch()
            (Path(tmpdir) / "README.md").touch()
            (Path(tmpdir) / "test.txt").touch()

            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)
            monitor._initial_scan()

            # Should have found 0 workplans
            assert queue.is_empty() is True


class TestFileEventHandling:
    """Test file creation and modification event handling."""

    def test_on_file_created_adds_ready_workplan(self):
        """Created READY-*.md file should be added to queue."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            # Simulate file creation
            file_path = str(Path(tmpdir) / "READY-03-new.md")
            monitor.on_file_created(file_path)

            status = queue.get_status()
            assert status["pending"] == 1

    def test_on_file_created_ignores_non_ready_files(self):
        """Non-READY files should be ignored."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            # Simulate creation of non-READY file
            file_path = str(Path(tmpdir) / "other.md")
            monitor.on_file_created(file_path)

            assert queue.is_empty() is True

    def test_on_file_modified_adds_ready_workplan(self):
        """Modified READY-*.md file should be added to queue."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            # Simulate file modification
            file_path = str(Path(tmpdir) / "READY-04-modified.md")
            monitor.on_file_modified(file_path)

            status = queue.get_status()
            assert status["pending"] == 1


class TestDebouncing:
    """Test event debouncing to prevent duplicate processing."""

    def test_debounce_prevents_duplicate_events(self):
        """Multiple events for same file within debounce period should be ignored."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue, debounce_seconds=0.5)

            file_path = str(Path(tmpdir) / "READY-05-test.md")

            # First event
            monitor.on_file_created(file_path)
            assert queue.get_status()["pending"] == 1

            # Second event immediately after (should be debounced)
            monitor.on_file_created(file_path)
            assert queue.get_status()["pending"] == 1  # Still only 1

    def test_debounce_allows_events_after_timeout(self):
        """Events after debounce period should be processed."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue, debounce_seconds=0.1)

            file_path = str(Path(tmpdir) / "READY-06-test.md")

            # First event
            monitor.on_file_created(file_path)
            assert queue.get_status()["pending"] == 1

            # Wait for debounce to expire
            time.sleep(0.2)

            # Second event after debounce (should be processed)
            monitor.on_file_created(file_path)
            assert queue.get_status()["pending"] == 2


class TestStartStop:
    """Test starting and stopping the monitor."""

    @patch("src.agent.monitor.Observer")
    def test_start_begins_monitoring(self, mock_observer_class):
        """Start should begin watching directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            mock_observer = MagicMock()
            mock_observer_class.return_value = mock_observer

            monitor.start()

            # Should have called observer start
            mock_observer.start.assert_called_once()

    @patch("src.agent.monitor.Observer")
    def test_stop_ends_monitoring(self, mock_observer_class):
        """Stop should gracefully stop watching."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            mock_observer = MagicMock()
            mock_observer_class.return_value = mock_observer
            mock_observer.is_alive.return_value = True

            monitor.start()
            monitor.stop()

            # Should have called stop and join
            mock_observer.stop.assert_called_once()
            mock_observer.join.assert_called_once()

    @patch("src.agent.monitor.Observer")
    def test_stop_without_start_is_safe(self, mock_observer_class):
        """Calling stop without start should not error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            # Should not raise
            monitor.stop()


class TestPatternMatching:
    """Test READY-*.md pattern matching."""

    def test_matches_ready_pattern(self):
        """Files matching READY-*.md should be accepted."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            valid_files = [
                "READY-01-foundation.md",
                "READY-99-last.md",
                "READY-task.md",
            ]

            for filename in valid_files:
                file_path = str(Path(tmpdir) / filename)
                monitor.on_file_created(file_path)

            assert queue.get_status()["pending"] == 3

    def test_rejects_non_ready_pattern(self):
        """Files not matching READY-*.md should be rejected."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            invalid_files = [
                "DONE-01-foundation.md",
                "WIP-02-test.md",
                "README.md",
                "ready-03-lowercase.md",
                "READY-04.txt",
            ]

            for filename in invalid_files:
                file_path = str(Path(tmpdir) / filename)
                monitor.on_file_created(file_path)

            assert queue.is_empty() is True


class TestIntegrationWithQueue:
    """Test integration with WorkplanQueue."""

    def test_monitor_populates_queue(self):
        """Monitor should properly populate queue with workplans."""
        with tempfile.TemporaryDirectory() as tmpdir:
            queue = WorkplanQueue()
            monitor = DirectoryMonitor(tmpdir, queue)

            # Create workplans
            file1 = Path(tmpdir) / "READY-01-first.md"
            file2 = Path(tmpdir) / "READY-02-second.md"

            file1.touch()
            file2.touch()

            # Initial scan
            monitor._initial_scan()

            # Dequeue should work
            workplan = queue.dequeue()
            assert workplan is not None
            assert "READY-" in workplan
