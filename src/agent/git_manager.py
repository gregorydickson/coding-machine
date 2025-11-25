"""Git repository manager with isolated repository strategy."""
from pathlib import Path
from typing import List, Dict

from src.agent.logger import get_logger
from src.agent.tools.git_ops import git_init, git_add, git_commit, git_log
from src.agent.tools.file_ops import write_file

logger = get_logger("git_manager")

GITIGNORE_CONTENT = """# Virtual environments
venv/
.venv/
env/
ENV/

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
*.egg-info/
dist/
build/

# Testing
.pytest_cache/
.coverage
htmlcov/

# IDE
.vscode/
.idea/
*.swp
*.swo

# Environment
.env
.env.local

# OS
.DS_Store
Thumbs.db
"""


class GitManager:
    """
    Manages Git operations for a workplan with isolated repository strategy.

    Each workplan gets its own Git repository in its base_directory,
    ensuring complete isolation and preventing accidental commits to
    external repositories.
    """

    def __init__(self, base_directory: str, workplan_id: str):
        """
        Initialize GitManager.

        Args:
            base_directory: Base directory for the workplan (will contain git repo)
            workplan_id: Unique identifier for the workplan
        """
        self.base_directory = str(Path(base_directory).expanduser().resolve())
        self.workplan_id = workplan_id
        logger.info(f"GitManager initialized for workplan '{workplan_id}' in {self.base_directory}")

    def initialize_repo(self) -> bool:
        """
        Initialize an isolated git repository in the base_directory.

        Creates a new git repository and .gitignore file. Safe to call
        multiple times (idempotent).

        Returns:
            True if initialization succeeded, False otherwise
        """
        logger.info(f"Initializing isolated git repository in {self.base_directory}")

        # Initialize git repository in base_directory
        success, error = git_init(self.base_directory)
        if not success:
            logger.error(f"Failed to initialize git repository: {error}")
            return False

        # Create .gitignore
        gitignore_path = str(Path(self.base_directory) / ".gitignore")
        success, error = write_file(gitignore_path, GITIGNORE_CONTENT)
        if not success:
            logger.error(f"Failed to create .gitignore: {error}")
            return False

        logger.info("Isolated git repository initialized successfully")
        return True

    def commit_task(
        self,
        task_id: str,
        task_description: str,
        files_changed: List[str]
    ) -> bool:
        """
        Commit changes for a completed task.

        Args:
            task_id: Unique task identifier
            task_description: Description of the task
            files_changed: List of files that were changed

        Returns:
            True if commit succeeded, False otherwise
        """
        logger.info(f"Committing task {task_id}: {task_description}")

        # Verify we're operating in a safe directory
        if not self._verify_safe_directory(self.base_directory):
            logger.error(f"Refusing to commit outside base_directory: {self.base_directory}")
            return False

        # Add files
        success, error = git_add(self.base_directory)
        if not success:
            logger.error(f"Failed to add files: {error}")
            return False

        # Create commit message
        files_str = ", ".join(files_changed) if files_changed else "multiple files"
        message = f"[{task_id}] {task_description}\n\nFiles: {files_str}"

        # Commit
        success, commit_hash, error = git_commit(self.base_directory, message)
        if not success:
            logger.error(f"Failed to commit: {error}")
            return False

        logger.info(f"Task committed successfully: {commit_hash}")
        return True

    def commit_workplan_completion(self, summary: str) -> bool:
        """
        Create a final commit for workplan completion.

        Args:
            summary: Completion summary

        Returns:
            True if commit succeeded, False otherwise
        """
        logger.info(f"Committing workplan completion: {self.workplan_id}")

        # Verify we're operating in a safe directory
        if not self._verify_safe_directory(self.base_directory):
            logger.error(f"Refusing to commit outside base_directory: {self.base_directory}")
            return False

        # Add all remaining files
        success, error = git_add(self.base_directory)
        if not success:
            logger.error(f"Failed to add files: {error}")
            return False

        # Create completion commit message
        message = f"Workplan completed: {self.workplan_id}\n\n{summary}"

        # Commit
        success, commit_hash, error = git_commit(self.base_directory, message)
        if not success:
            logger.error(f"Failed to commit: {error}")
            return False

        logger.info(f"Workplan completion committed successfully: {commit_hash}")
        return True

    def get_commit_history(self) -> List[Dict]:
        """
        Get commit history for the repository.

        Returns:
            List of commit dictionaries with keys: hash, timestamp, message
        """
        logger.debug("Getting commit history")

        success, commits, error = git_log(self.base_directory)

        if not success:
            logger.error(f"Failed to get commit history: {error}")
            return []

        # Parse commit info into dictionaries
        parsed_commits = []
        for commit in commits:
            # Format: "hash timestamp message"
            parts = commit.split(None, 2)  # Split on first 2 whitespaces
            if len(parts) >= 3:
                parsed_commits.append({
                    "hash": parts[0],
                    "timestamp": parts[1],
                    "message": parts[2] if len(parts) > 2 else ""
                })

        logger.debug(f"Retrieved {len(parsed_commits)} commits")
        return parsed_commits

    def _verify_safe_directory(self, path: str) -> bool:
        """
        Verify that a path is within the base_directory.

        This is a critical safety check to prevent accidental commits
        to external repositories.

        Args:
            path: Path to verify

        Returns:
            True if path is within base_directory, False otherwise
        """
        try:
            # Resolve both paths to absolute paths
            path_resolved = Path(path).expanduser().resolve()
            base_resolved = Path(self.base_directory).expanduser().resolve()

            # Check if path is within base_directory
            is_safe = path_resolved == base_resolved or base_resolved in path_resolved.parents

            if not is_safe:
                logger.warning(
                    f"Path {path_resolved} is outside base_directory {base_resolved}"
                )

            return is_safe

        except Exception as e:
            logger.error(f"Error verifying safe directory: {e}")
            return False
