"""Workplan parser module.

This module combines frontmatter and task parsing to create complete Workplan objects.
"""
from pathlib import Path
from typing import Union, Any
from src.agent.models import Workplan
from src.agent.frontmatter import parse_frontmatter
from src.agent.task_parser import parse_tasks
from src.agent.logger import get_logger


logger = get_logger("workplan_parser")


def parse_workplan(file_path: Union[str, Path]) -> Workplan:
    """Parse a complete workplan from a markdown file.

    Combines frontmatter metadata with parsed tasks to create a Workplan object.

    Args:
        file_path: Path to the workplan markdown file

    Returns:
        Complete Workplan object with metadata and tasks

    Raises:
        FileNotFoundError: If the file doesn't exist
        ValueError: If required frontmatter fields are missing or invalid
    """
    # Convert to Path object
    path = Path(file_path)

    # Check file exists
    if not path.exists():
        logger.error(f"Workplan file not found: {file_path}")
        raise FileNotFoundError(f"Workplan file not found: {file_path}")

    # Read file content
    logger.info(f"Parsing workplan from: {file_path}")
    content = path.read_text()

    # Parse frontmatter
    metadata, remaining_content = parse_frontmatter(content)

    if not metadata:
        logger.error(f"No frontmatter found in workplan: {file_path}")
        raise ValueError(f"No frontmatter found in workplan: {file_path}")

    # Validate required fields
    required_fields = ['id', 'title', 'base_directory']
    missing_fields = [field for field in required_fields if field not in metadata]

    if missing_fields:
        logger.error(f"Missing required frontmatter fields: {missing_fields}")
        raise ValueError(
            f"Missing required frontmatter fields in {file_path}: {', '.join(missing_fields)}"
        )

    # Extract standard fields
    workplan_id = metadata.pop('id')
    title = metadata.pop('title')
    base_directory = metadata.pop('base_directory')
    version = metadata.pop('version', '1.0')  # Default version
    status = metadata.pop('status', 'ready')  # Default status
    language = metadata.pop('language', 'python')  # Default language
    testing_framework = metadata.pop('testing_framework', 'pytest')  # Default framework

    # Remaining metadata goes into metadata dict
    extra_metadata = metadata

    # Parse tasks from remaining content
    tasks = parse_tasks(remaining_content)

    # Create Workplan object
    try:
        workplan = Workplan(
            id=workplan_id,
            title=title,
            version=str(version),  # Ensure version is string
            base_directory=base_directory,
            status=status,
            language=language,
            testing_framework=testing_framework,
            tasks=tasks,
            metadata=extra_metadata
        )

        logger.info(
            f"Successfully parsed workplan '{workplan_id}' with {len(tasks)} tasks"
        )
        return workplan

    except Exception as e:
        logger.error(f"Failed to create Workplan object: {e}")
        raise ValueError(f"Failed to create Workplan from {file_path}: {e}") from e
