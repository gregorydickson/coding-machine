"""Tests for cross-platform file locking.

This module tests the FileLock class for safe concurrent file access
across different operating systems (Unix/Linux/macOS and Windows).
"""

import os
import sys
import tempfile
import time
from pathlib import Path
from threading import Thread

import pytest

from src.agent.file_lock import FileLock


class TestFileLockBasics:
    """Test basic file lock functionality."""

    def test_file_lock_initialization(self, tmp_path):
        """Test FileLock can be initialized with a file path."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file))
        assert lock.file_path == str(lock_file)
        assert lock.timeout == 10.0  # default timeout

    def test_file_lock_custom_timeout(self, tmp_path):
        """Test FileLock can be initialized with custom timeout."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file), timeout=5.0)
        assert lock.timeout == 5.0

    def test_acquire_and_release_lock(self, tmp_path):
        """Test lock can be acquired and released."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file))

        # Should acquire successfully
        assert lock.acquire() is True

        # Should release successfully
        lock.release()

    def test_double_acquire_same_lock(self, tmp_path):
        """Test acquiring the same lock twice returns True (reentrant)."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file))

        assert lock.acquire() is True
        assert lock.acquire() is True  # Should succeed (same process)

        lock.release()

    def test_release_without_acquire(self, tmp_path):
        """Test releasing without acquiring doesn't raise error."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file))
        lock.release()  # Should not raise


class TestContextManager:
    """Test context manager functionality."""

    def test_context_manager_acquire_and_release(self, tmp_path):
        """Test lock acquired and released via context manager."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file))

        with lock:
            # Lock should be acquired
            assert lock._locked is True

        # Lock should be released
        assert lock._locked is False

    def test_context_manager_exception_releases_lock(self, tmp_path):
        """Test lock released even when exception occurs."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file))

        with pytest.raises(ValueError):
            with lock:
                assert lock._locked is True
                raise ValueError("Test exception")

        # Lock should still be released
        assert lock._locked is False

    def test_nested_context_managers(self, tmp_path):
        """Test nested context managers work correctly."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file))

        with lock:
            # Can read and modify file
            content = lock_file.read_text()
            assert content == "test content"

            # Nested lock should work (same process)
            with lock:
                lock_file.write_text("modified content")

            # Verify modification
            assert lock_file.read_text() == "modified content"


class TestConcurrentAccess:
    """Test concurrent access scenarios."""

    def test_concurrent_threads_blocking(self, tmp_path):
        """Test one thread blocks while another holds lock."""
        lock_file = tmp_path / "counter.txt"
        lock_file.write_text("0")

        results = []

        def increment_counter(thread_id):
            """Increment counter with file locking."""
            lock = FileLock(str(lock_file), timeout=5.0)
            with lock:
                # Read current value
                value = int(lock_file.read_text())
                # Simulate some work
                time.sleep(0.1)
                # Increment and write
                lock_file.write_text(str(value + 1))
                results.append(f"Thread {thread_id} completed")

        # Start multiple threads
        threads = [Thread(target=increment_counter, args=(i,)) for i in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        # Final value should be 3 (all increments succeeded)
        final_value = int(lock_file.read_text())
        assert final_value == 3
        assert len(results) == 3

    def test_timeout_on_blocking_lock(self, tmp_path):
        """Test timeout occurs when lock can't be acquired."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock1 = FileLock(str(lock_file), timeout=1.0)
        lock2 = FileLock(str(lock_file), timeout=1.0)

        # First lock acquires
        lock1.acquire()

        # Second lock should timeout (in a thread to avoid blocking test)
        timeout_occurred = []

        def try_acquire():
            try:
                lock2.acquire()
                timeout_occurred.append(False)
            except TimeoutError:
                timeout_occurred.append(True)

        thread = Thread(target=try_acquire)
        thread.start()
        thread.join(timeout=3.0)  # Give it time to timeout

        lock1.release()

        # Should have timed out
        assert len(timeout_occurred) == 1
        assert timeout_occurred[0] is True

    def test_non_blocking_acquire(self, tmp_path):
        """Test non-blocking acquire returns False when locked."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock1 = FileLock(str(lock_file))
        lock2 = FileLock(str(lock_file))

        # First lock acquires
        lock1.acquire()

        # Second lock with blocking=False should return False immediately
        acquired = []

        def try_acquire():
            result = lock2.acquire(blocking=False)
            acquired.append(result)

        thread = Thread(target=try_acquire)
        thread.start()
        thread.join()

        lock1.release()

        # Should have returned False without waiting
        assert len(acquired) == 1
        assert acquired[0] is False


class TestFileOperations:
    """Test typical file operations with locking."""

    def test_read_modify_write_with_lock(self, tmp_path):
        """Test read-modify-write pattern with file lock."""
        lock_file = tmp_path / "workplan.md"
        lock_file.write_text("- [ ] task-1: Do something\n- [ ] task-2: Do another thing")

        # Simulate updating a task
        with FileLock(str(lock_file)):
            content = lock_file.read_text()
            modified = content.replace("- [ ] task-1:", "- [x] task-1:")
            lock_file.write_text(modified)

        # Verify update
        final_content = lock_file.read_text()
        assert "- [x] task-1:" in final_content
        assert "- [ ] task-2:" in final_content

    def test_multiple_sequential_updates(self, tmp_path):
        """Test multiple sequential updates with locking."""
        lock_file = tmp_path / "workplan.md"
        initial_content = "\n".join([
            "- [ ] task-1: First task",
            "- [ ] task-2: Second task",
            "- [ ] task-3: Third task"
        ])
        lock_file.write_text(initial_content)

        # Update each task sequentially
        for i in range(1, 4):
            with FileLock(str(lock_file)):
                content = lock_file.read_text()
                modified = content.replace(f"- [ ] task-{i}:", f"- [x] task-{i}:")
                lock_file.write_text(modified)

        # All tasks should be completed
        final_content = lock_file.read_text()
        assert "- [ ]" not in final_content
        assert final_content.count("- [x]") == 3


class TestPlatformSpecific:
    """Test platform-specific behavior."""

    def test_uses_correct_platform_locking(self, tmp_path):
        """Test that correct locking mechanism is used per platform."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("test content")

        lock = FileLock(str(lock_file))

        # Check that the lock has the right attributes for the platform
        if sys.platform == "win32":
            assert hasattr(lock, "_lock_windows")
        else:
            assert hasattr(lock, "_lock_unix")

    def test_lock_persists_across_file_operations(self, tmp_path):
        """Test lock remains valid during file operations."""
        lock_file = tmp_path / "test.txt"
        lock_file.write_text("initial content")

        with FileLock(str(lock_file)):
            # Multiple operations while locked
            lock_file.write_text("modified content 1")
            content1 = lock_file.read_text()
            assert content1 == "modified content 1"

            lock_file.write_text("modified content 2")
            content2 = lock_file.read_text()
            assert content2 == "modified content 2"


class TestEdgeCases:
    """Test edge cases and error conditions."""

    def test_lock_nonexistent_file(self, tmp_path):
        """Test locking a file that doesn't exist yet."""
        lock_file = tmp_path / "nonexistent.txt"

        # File doesn't exist yet - should create it
        lock = FileLock(str(lock_file))

        with lock:
            # Should be able to create and write to file
            lock_file.write_text("new content")

        assert lock_file.exists()
        assert lock_file.read_text() == "new content"

    def test_lock_empty_file(self, tmp_path):
        """Test locking an empty file."""
        lock_file = tmp_path / "empty.txt"
        lock_file.touch()

        with FileLock(str(lock_file)):
            content = lock_file.read_text()
            assert content == ""
            lock_file.write_text("now has content")

        assert lock_file.read_text() == "now has content"

    def test_unicode_in_locked_file(self, tmp_path):
        """Test handling unicode content in locked files."""
        lock_file = tmp_path / "unicode.txt"
        unicode_content = "Hello 世界 🌍 Привет"
        lock_file.write_text(unicode_content, encoding="utf-8")

        with FileLock(str(lock_file)):
            content = lock_file.read_text(encoding="utf-8")
            assert content == unicode_content
            lock_file.write_text(unicode_content + " Modified", encoding="utf-8")

        final = lock_file.read_text(encoding="utf-8")
        assert final == unicode_content + " Modified"


class TestImport:
    """Test module can be imported."""

    def test_import_and_call(self):
        """Test FileLock can be imported and instantiated."""
        from src.agent.file_lock import FileLock

        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"test")
            path = f.name

        try:
            lock = FileLock(path)
            lock.acquire()
            lock.release()
        finally:
            os.unlink(path)
