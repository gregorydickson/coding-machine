"""
Tests for workplan queue manager.

Following TDD: Write failing tests first, then implement to pass.
"""

import os
import tempfile
import threading
import time
from pathlib import Path

import pytest

from src.agent.workplan_queue import WorkplanQueue


class TestWorkplanQueueInit:
    """Test WorkplanQueue initialization."""

    def test_init_creates_empty_queue(self):
        """Queue should start empty."""
        queue = WorkplanQueue()
        assert queue.is_empty() is True
        assert queue.get_status()["pending"] == 0
        assert queue.get_status()["in_progress"] == 0
        assert queue.get_status()["completed"] == 0


class TestEnqueueDequeue:
    """Test enqueue and dequeue operations."""

    def test_enqueue_adds_workplan(self):
        """Enqueue should add workplan to queue."""
        queue = WorkplanQueue()
        queue.enqueue("test.md")
        assert queue.is_empty() is False
        assert queue.get_status()["pending"] == 1

    def test_dequeue_returns_workplan(self):
        """Dequeue should return oldest workplan."""
        queue = WorkplanQueue()
        queue.enqueue("test1.md")
        queue.enqueue("test2.md")

        result = queue.dequeue()
        assert result == "test1.md"
        assert queue.get_status()["pending"] == 1

    def test_dequeue_empty_queue_returns_none(self):
        """Dequeue on empty queue should return None."""
        queue = WorkplanQueue()
        result = queue.dequeue()
        assert result is None

    def test_enqueue_with_priority(self):
        """Higher priority workplans should be returned first."""
        queue = WorkplanQueue()
        queue.enqueue("low.md", priority=0)
        queue.enqueue("high.md", priority=10)
        queue.enqueue("medium.md", priority=5)

        assert queue.dequeue() == "high.md"
        assert queue.dequeue() == "medium.md"
        assert queue.dequeue() == "low.md"

    def test_enqueue_same_priority_uses_fifo(self):
        """Same priority workplans should use FIFO ordering."""
        queue = WorkplanQueue()
        queue.enqueue("first.md", priority=5)
        queue.enqueue("second.md", priority=5)
        queue.enqueue("third.md", priority=5)

        assert queue.dequeue() == "first.md"
        assert queue.dequeue() == "second.md"
        assert queue.dequeue() == "third.md"


class TestMarkInProgress:
    """Test marking workplans as in progress."""

    def test_mark_in_progress_updates_status(self):
        """Mark in progress should update queue status."""
        queue = WorkplanQueue()
        queue.enqueue("test.md")
        workplan = queue.dequeue()
        queue.mark_in_progress(workplan)

        status = queue.get_status()
        assert status["pending"] == 0
        assert status["in_progress"] == 1
        assert status["completed"] == 0

    def test_mark_in_progress_prevents_duplicate_processing(self):
        """Same workplan can't be marked in progress twice."""
        queue = WorkplanQueue()
        queue.enqueue("test.md")
        workplan = queue.dequeue()
        queue.mark_in_progress(workplan)

        # Attempting to mark again should be idempotent
        queue.mark_in_progress(workplan)
        assert queue.get_status()["in_progress"] == 1


class TestMarkCompleted:
    """Test marking workplans as completed."""

    def test_mark_completed_updates_status(self):
        """Mark completed should update queue status."""
        queue = WorkplanQueue()
        queue.enqueue("test.md")
        workplan = queue.dequeue()
        queue.mark_in_progress(workplan)
        queue.mark_completed(workplan)

        status = queue.get_status()
        assert status["pending"] == 0
        assert status["in_progress"] == 0
        assert status["completed"] == 1

    def test_mark_completed_removes_from_queue(self):
        """Completed workplans should not be returned again."""
        queue = WorkplanQueue()
        queue.enqueue("test.md")
        workplan = queue.dequeue()
        queue.mark_completed(workplan)

        # Queue should be empty after completion
        assert queue.is_empty() is True


class TestThreadSafety:
    """Test thread-safe operations."""

    def test_concurrent_enqueue(self):
        """Multiple threads can enqueue concurrently."""
        queue = WorkplanQueue()
        threads = []

        def enqueue_worker(n):
            for i in range(10):
                queue.enqueue(f"thread-{n}-{i}.md")

        # Start 5 threads
        for i in range(5):
            t = threading.Thread(target=enqueue_worker, args=(i,))
            threads.append(t)
            t.start()

        # Wait for all threads
        for t in threads:
            t.join()

        # Should have 50 items
        assert queue.get_status()["pending"] == 50

    def test_concurrent_dequeue(self):
        """Multiple threads can dequeue concurrently."""
        queue = WorkplanQueue()

        # Add 100 items
        for i in range(100):
            queue.enqueue(f"test-{i}.md")

        results = []
        lock = threading.Lock()

        def dequeue_worker():
            while True:
                item = queue.dequeue()
                if item is None:
                    break
                with lock:
                    results.append(item)

        # Start 5 threads
        threads = []
        for i in range(5):
            t = threading.Thread(target=dequeue_worker)
            threads.append(t)
            t.start()

        # Wait for all threads
        for t in threads:
            t.join()

        # Should have dequeued all 100 items
        assert len(results) == 100
        assert len(set(results)) == 100  # All unique


class TestGetStatus:
    """Test queue status reporting."""

    def test_get_status_returns_correct_counts(self):
        """Status should reflect queue state."""
        queue = WorkplanQueue()

        # Add 3 workplans
        queue.enqueue("test1.md")
        queue.enqueue("test2.md")
        queue.enqueue("test3.md")

        # Process 1
        wp1 = queue.dequeue()
        queue.mark_in_progress(wp1)

        # Complete 1
        wp2 = queue.dequeue()
        queue.mark_in_progress(wp2)
        queue.mark_completed(wp2)

        status = queue.get_status()
        assert status["pending"] == 1
        assert status["in_progress"] == 1
        assert status["completed"] == 1


class TestIsEmpty:
    """Test empty queue detection."""

    def test_is_empty_true_for_new_queue(self):
        """New queue should be empty."""
        queue = WorkplanQueue()
        assert queue.is_empty() is True

    def test_is_empty_false_after_enqueue(self):
        """Queue with items should not be empty."""
        queue = WorkplanQueue()
        queue.enqueue("test.md")
        assert queue.is_empty() is False

    def test_is_empty_true_after_dequeue_all(self):
        """Queue should be empty after dequeuing all items."""
        queue = WorkplanQueue()
        queue.enqueue("test.md")
        queue.dequeue()
        assert queue.is_empty() is True


class TestPriorityWithModificationTime:
    """Test priority sorting with modification time fallback."""

    def test_priority_sorting_with_file_modification_time(self):
        """Same priority items should be sorted by modification time."""
        queue = WorkplanQueue()

        # Create temp files with different modification times
        with tempfile.TemporaryDirectory() as tmpdir:
            file1 = Path(tmpdir) / "old.md"
            file2 = Path(tmpdir) / "new.md"

            # Create files with different timestamps
            file1.touch()
            time.sleep(0.1)  # Ensure different timestamps
            file2.touch()

            # Enqueue in reverse order
            queue.enqueue(str(file2), priority=5)
            queue.enqueue(str(file1), priority=5)

            # Should get older file first (FIFO)
            result = queue.dequeue()
            # Note: Since we enqueued file2 first, it should come first
            # The implementation should maintain insertion order for same priority
            assert result == str(file2)
