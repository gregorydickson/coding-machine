"""Project state introspection tool for analyzing directory structure."""
import os
from pathlib import Path
from typing import Dict, List

from src.agent.logger import get_logger

logger = get_logger("project_state")

# Patterns to exclude from project state
EXCLUDE_PATTERNS = {
    ".git",
    "node_modules",
    "__pycache__",
    "venv",
    ".venv",
    ".pytest_cache",
    "*.pyc",
    "*.egg-info",
}

MAX_DEPTH = 10


def get_project_state(path: str, max_depth: int = MAX_DEPTH) -> Dict:
    """
    Get the current state of a project directory.

    Args:
        path: Path to the project directory
        max_depth: Maximum depth to traverse (default: 10)

    Returns:
        Dictionary containing:
            - tree: String representation of directory tree
            - files: List of file paths
            - total_files: Total number of files
    """
    logger.info(f"Getting project state for: {path}")

    project_path = Path(path).expanduser()

    if not project_path.exists():
        logger.warning(f"Directory does not exist: {path}")
        return {
            "tree": f"Directory not found: {path}",
            "files": [],
            "total_files": 0
        }

    files = []
    tree_lines = [str(project_path) + "/"]

    try:
        for root, dirs, filenames in os.walk(project_path):
            # Calculate current depth
            depth = len(Path(root).relative_to(project_path).parts)

            # Stop if we've exceeded max depth
            if depth >= max_depth:
                dirs.clear()  # Don't descend further
                continue

            # Filter out excluded directories
            dirs[:] = [d for d in dirs if not _should_exclude(d)]

            # Calculate indentation based on depth
            indent = "  " * depth

            # Add directories to tree
            for dirname in sorted(dirs):
                tree_lines.append(f"{indent}{dirname}/")

            # Add files to tree and file list
            for filename in sorted(filenames):
                if not _should_exclude(filename):
                    filepath = Path(root) / filename
                    relative_path = str(filepath.relative_to(project_path))
                    files.append(relative_path)

                    # Get file size
                    try:
                        size = filepath.stat().st_size
                        size_str = _format_size(size)
                        tree_lines.append(f"{indent}{filename} ({size_str})")
                    except Exception:
                        tree_lines.append(f"{indent}{filename}")

        tree = "\n".join(tree_lines)

        logger.info(f"Project state retrieved: {len(files)} files found")

        return {
            "tree": tree,
            "files": files,
            "total_files": len(files)
        }

    except Exception as e:
        logger.error(f"Error getting project state: {str(e)}")
        return {
            "tree": f"Error reading directory: {str(e)}",
            "files": [],
            "total_files": 0
        }


def _should_exclude(name: str) -> bool:
    """Check if a file or directory should be excluded."""
    # Check exact matches
    if name in EXCLUDE_PATTERNS:
        return True

    # Check pattern matches (e.g., *.pyc)
    for pattern in EXCLUDE_PATTERNS:
        if pattern.startswith("*"):
            suffix = pattern[1:]
            if name.endswith(suffix):
                return True

    return False


def _format_size(size: int) -> str:
    """Format file size in human-readable format."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:.1f}{unit}"
        size /= 1024.0
    return f"{size:.1f}TB"
