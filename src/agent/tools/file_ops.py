"""File operations tool for reading and writing files safely."""
import difflib
from pathlib import Path
from typing import Optional, Tuple

from src.agent.logger import get_logger

logger = get_logger("file_ops")


def read_file(path: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Read a file and return its contents.

    Args:
        path: Path to the file (supports ~ expansion)

    Returns:
        Tuple of (success, content, error):
            - success: True if file was read successfully
            - content: File contents if successful, None otherwise
            - error: Error message if failed, None otherwise
    """
    try:
        file_path = Path(path).expanduser()
        logger.info(f"Reading file: {file_path}")

        content = file_path.read_text(encoding='utf-8')
        logger.info(f"Successfully read file: {file_path} ({len(content)} bytes)")

        return True, content, None

    except FileNotFoundError as e:
        error_msg = f"File not found: {path}"
        logger.error(error_msg)
        return False, None, error_msg

    except PermissionError as e:
        error_msg = f"Permission denied reading file: {path}"
        logger.error(error_msg)
        return False, None, error_msg

    except UnicodeDecodeError as e:
        error_msg = f"Unicode decode error reading file: {path}"
        logger.error(error_msg)
        return False, None, error_msg

    except Exception as e:
        error_msg = f"Error reading file {path}: {str(e)}"
        logger.error(error_msg)
        return False, None, error_msg


def write_file(path: str, content: str) -> Tuple[bool, Optional[str]]:
    """
    Write content to a file, creating parent directories if needed.

    Args:
        path: Path to the file (supports ~ expansion)
        content: Content to write

    Returns:
        Tuple of (success, error):
            - success: True if file was written successfully
            - error: Error message if failed, None otherwise
    """
    try:
        file_path = Path(path).expanduser()

        # Read existing content for diff if file exists
        old_content = None
        if file_path.exists():
            try:
                old_content = file_path.read_text(encoding='utf-8')
            except Exception:
                # If we can't read the old content, just proceed
                pass

        # Create parent directories if they don't exist
        file_path.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Writing file: {file_path}")

        # Write the file
        file_path.write_text(content, encoding='utf-8')

        # Log diff if we had old content
        if old_content is not None and old_content != content:
            old_lines = old_content.splitlines(keepends=True)
            new_lines = content.splitlines(keepends=True)
            diff = list(difflib.unified_diff(
                old_lines,
                new_lines,
                fromfile=str(file_path),
                tofile=str(file_path),
                lineterm=''
            ))
            if diff:
                logger.info(f"File diff:\n{''.join(diff[:50])}")  # Limit diff size

        logger.info(f"Successfully wrote file: {file_path} ({len(content)} bytes)")

        return True, None

    except PermissionError as e:
        error_msg = f"Permission denied writing file: {path}"
        logger.error(error_msg)
        return False, error_msg

    except Exception as e:
        error_msg = f"Error writing file {path}: {str(e)}"
        logger.error(error_msg)
        return False, error_msg
