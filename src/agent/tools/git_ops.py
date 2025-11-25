"""Git operations wrapper for repository management."""
from pathlib import Path
from typing import Optional, Tuple, List

from src.agent.logger import get_logger
from src.agent.tools.command import execute_command

logger = get_logger("git_ops")


def git_init(directory: str) -> Tuple[bool, Optional[str]]:
    """
    Initialize a git repository in the specified directory.

    Args:
        directory: Path to directory to initialize

    Returns:
        Tuple of (success, error):
            - success: True if initialization succeeded or repo already exists
            - error: Error message if failed, None otherwise
    """
    dir_path = Path(directory).expanduser()

    if not dir_path.exists():
        error = f"Directory does not exist: {directory}"
        logger.error(error)
        return False, error

    logger.info(f"Initializing git repository in {directory}")

    exit_code, stdout, stderr = execute_command("git init", cwd=str(dir_path))

    if exit_code == 0:
        logger.info(f"Git repository initialized: {directory}")
        return True, None
    else:
        error = f"Failed to initialize git repository: {stderr}"
        logger.error(error)
        return False, error


def git_status(directory: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Get the status of a git repository.

    Args:
        directory: Path to git repository

    Returns:
        Tuple of (success, status, error):
            - success: True if status retrieved successfully
            - status: Status output string
            - error: Error message if failed, None otherwise
    """
    dir_path = Path(directory).expanduser()

    if not dir_path.exists():
        error = f"Directory does not exist: {directory}"
        logger.error(error)
        return False, None, error

    logger.debug(f"Getting git status for {directory}")

    exit_code, stdout, stderr = execute_command("git status", cwd=str(dir_path))

    if exit_code == 0:
        logger.debug(f"Git status retrieved for {directory}")
        return True, stdout, None
    else:
        error = f"Failed to get git status: {stderr}"
        logger.error(error)
        return False, None, error


def git_add(directory: str, files: Optional[List[str]] = None) -> Tuple[bool, Optional[str]]:
    """
    Add files to git staging area.

    Args:
        directory: Path to git repository
        files: List of files to add (default: add all files)

    Returns:
        Tuple of (success, error):
            - success: True if files added successfully
            - error: Error message if failed, None otherwise
    """
    dir_path = Path(directory).expanduser()

    if not dir_path.exists():
        error = f"Directory does not exist: {directory}"
        logger.error(error)
        return False, error

    if files:
        file_args = " ".join(f'"{f}"' for f in files)
        cmd = f"git add {file_args}"
        logger.info(f"Adding files to git: {files}")
    else:
        cmd = "git add ."
        logger.info(f"Adding all files to git in {directory}")

    exit_code, stdout, stderr = execute_command(cmd, cwd=str(dir_path))

    if exit_code == 0:
        logger.info("Files added to git successfully")
        return True, None
    else:
        error = f"Failed to add files to git: {stderr}"
        logger.error(error)
        return False, error


def git_commit(directory: str, message: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Create a git commit with the specified message.

    Args:
        directory: Path to git repository
        message: Commit message

    Returns:
        Tuple of (success, commit_hash, error):
            - success: True if commit created successfully
            - commit_hash: Hash of created commit
            - error: Error message if failed, None otherwise
    """
    dir_path = Path(directory).expanduser()

    if not dir_path.exists():
        error = f"Directory does not exist: {directory}"
        logger.error(error)
        return False, None, error

    if not message or not message.strip():
        error = "Commit message cannot be empty"
        logger.error(error)
        return False, None, error

    logger.info(f"Creating git commit in {directory}")

    # Use -m flag for message, properly escaped
    # For multiline messages, git handles them well with a single -m
    escaped_message = message.replace('"', '\\"')
    cmd = f'git commit -m "{escaped_message}"'

    exit_code, stdout, stderr = execute_command(cmd, cwd=str(dir_path))

    if exit_code == 0:
        # Extract commit hash from output like "[main abc123] message"
        commit_hash = None
        if stdout:
            parts = stdout.split()
            for part in parts:
                if ']' in part:
                    commit_hash = part.replace(']', '')
                    break

        logger.info(f"Git commit created: {commit_hash}")
        return True, commit_hash, None
    else:
        error = f"Failed to create commit: {stderr}"
        logger.error(error)
        return False, None, error


def git_log(directory: str, count: int = 5) -> Tuple[bool, List[str], Optional[str]]:
    """
    Get recent commit history.

    Args:
        directory: Path to git repository
        count: Number of recent commits to retrieve (default: 5)

    Returns:
        Tuple of (success, commits, error):
            - success: True if log retrieved successfully
            - commits: List of commit info strings
            - error: Error message if failed, None otherwise
    """
    dir_path = Path(directory).expanduser()

    if not dir_path.exists():
        error = f"Directory does not exist: {directory}"
        logger.error(error)
        return False, [], error

    logger.debug(f"Getting git log for {directory}")

    # Use a format that's easy to parse
    cmd = f'git log --max-count={count} --pretty=format:"%H %ai %s"'

    exit_code, stdout, stderr = execute_command(cmd, cwd=str(dir_path))

    if exit_code == 0:
        commits = [line for line in stdout.split('\n') if line.strip()]
        logger.debug(f"Retrieved {len(commits)} commits")
        return True, commits, None
    else:
        # Handle empty repository gracefully
        if "does not have any commits" in stderr:
            logger.debug("Repository has no commits yet")
            return True, [], None

        error = f"Failed to get git log: {stderr}"
        logger.error(error)
        return False, [], error
