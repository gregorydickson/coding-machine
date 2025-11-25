"""Cross-platform file locking for safe concurrent access.

This module provides a FileLock class that works across different operating
systems (Unix/Linux/macOS and Windows) to ensure safe concurrent file access.
"""

import os
import sys
import time
from pathlib import Path
from typing import Optional

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl


class FileLock:
    """Cross-platform file lock for safe concurrent access.

    Provides advisory file locking on Unix/Linux/macOS (fcntl) and
    mandatory locking on Windows (msvcrt).

    Usage:
        # Context manager (recommended)
        with FileLock(file_path):
            # Read and modify file safely
            pass

        # Manual acquire/release
        lock = FileLock(file_path)
        lock.acquire()
        try:
            # Read and modify file safely
            pass
        finally:
            lock.release()

    Args:
        file_path: Path to the file to lock
        timeout: Maximum seconds to wait for lock acquisition (default: 10.0)
    """

    def __init__(self, file_path: str, timeout: float = 10.0):
        """Initialize file lock.

        Args:
            file_path: Path to the file to lock
            timeout: Maximum seconds to wait for lock acquisition
        """
        self.file_path = str(file_path)
        self.timeout = timeout
        self._file_handle: Optional[int] = None
        self._locked = False

    def acquire(self, blocking: bool = True) -> bool:
        """Acquire the file lock.

        Args:
            blocking: If True, wait for lock. If False, return immediately.

        Returns:
            True if lock acquired, False if non-blocking and lock unavailable.

        Raises:
            TimeoutError: If blocking and timeout expires before acquiring lock.
        """
        # Ensure file exists
        if not os.path.exists(self.file_path):
            Path(self.file_path).touch()

        # If already locked by this instance, just return True (reentrant)
        if self._locked:
            return True

        if sys.platform == "win32":
            return self._lock_windows(blocking)
        else:
            return self._lock_unix(blocking)

    def _lock_unix(self, blocking: bool) -> bool:
        """Acquire lock on Unix/Linux/macOS using fcntl.

        Args:
            blocking: If True, wait for lock. If False, return immediately.

        Returns:
            True if lock acquired, False if non-blocking and unavailable.

        Raises:
            TimeoutError: If blocking and timeout expires.
        """
        # Open file for reading/writing
        self._file_handle = os.open(self.file_path, os.O_RDWR | os.O_CREAT)

        if not blocking:
            # Try to acquire non-blocking
            try:
                fcntl.flock(self._file_handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self._locked = True
                return True
            except (IOError, OSError):
                os.close(self._file_handle)
                self._file_handle = None
                return False

        # Blocking acquisition with timeout
        start_time = time.time()
        while True:
            try:
                fcntl.flock(self._file_handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self._locked = True
                return True
            except (IOError, OSError):
                # Check timeout
                elapsed = time.time() - start_time
                if elapsed >= self.timeout:
                    os.close(self._file_handle)
                    self._file_handle = None
                    raise TimeoutError(
                        f"Failed to acquire lock on {self.file_path} "
                        f"after {self.timeout} seconds"
                    )
                # Wait a bit before retrying
                time.sleep(0.01)

    def _lock_windows(self, blocking: bool) -> bool:
        """Acquire lock on Windows using msvcrt.

        Args:
            blocking: If True, wait for lock. If False, return immediately.

        Returns:
            True if lock acquired, False if non-blocking and unavailable.

        Raises:
            TimeoutError: If blocking and timeout expires.
        """
        # Open file for reading/writing
        self._file_handle = os.open(
            self.file_path,
            os.O_RDWR | os.O_CREAT | os.O_BINARY
        )

        if not blocking:
            # Try to acquire non-blocking
            try:
                msvcrt.locking(self._file_handle, msvcrt.LK_NBLCK, 1)
                self._locked = True
                return True
            except (IOError, OSError):
                os.close(self._file_handle)
                self._file_handle = None
                return False

        # Blocking acquisition with timeout
        start_time = time.time()
        while True:
            try:
                msvcrt.locking(self._file_handle, msvcrt.LK_NBLCK, 1)
                self._locked = True
                return True
            except (IOError, OSError):
                # Check timeout
                elapsed = time.time() - start_time
                if elapsed >= self.timeout:
                    os.close(self._file_handle)
                    self._file_handle = None
                    raise TimeoutError(
                        f"Failed to acquire lock on {self.file_path} "
                        f"after {self.timeout} seconds"
                    )
                # Wait a bit before retrying
                time.sleep(0.01)

    def release(self) -> None:
        """Release the file lock.

        Safe to call even if lock was not acquired.
        """
        if not self._locked or self._file_handle is None:
            return

        try:
            if sys.platform == "win32":
                # Unlock the file on Windows
                msvcrt.locking(self._file_handle, msvcrt.LK_UNLCK, 1)
            else:
                # Unlock the file on Unix
                fcntl.flock(self._file_handle, fcntl.LOCK_UN)

            # Close the file handle
            os.close(self._file_handle)
        except (IOError, OSError):
            # If unlock fails, still close the handle
            try:
                os.close(self._file_handle)
            except:
                pass
        finally:
            self._file_handle = None
            self._locked = False

    def __enter__(self) -> "FileLock":
        """Enter context manager - acquire lock.

        Returns:
            Self for context manager protocol.
        """
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit context manager - release lock.

        Args:
            exc_type: Exception type (if any)
            exc_val: Exception value (if any)
            exc_tb: Exception traceback (if any)
        """
        self.release()

    def __del__(self):
        """Destructor - ensure lock is released."""
        self.release()
