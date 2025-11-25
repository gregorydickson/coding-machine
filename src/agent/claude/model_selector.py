"""Model selection logic with task type classification.

This module implements intelligent model selection based on task complexity
and type. It classifies tasks into CODE, DOCS, or CONFIG categories and
selects the appropriate Claude model (Haiku for simple tasks, Sonnet for
complex tasks).
"""
from enum import Enum
from typing import Optional
from src.agent.models import Task


class TaskType(Enum):
    """Task type classification."""

    CODE = "code"
    DOCS = "docs"
    CONFIG = "config"


# Model IDs
HAIKU_MODEL = "claude-3-5-haiku-20241022"
SONNET_MODEL = "claude-3-5-sonnet-20241022"

# Classification keywords
DOCS_KEYWORDS = ["documentation", "readme", "doc", "comment", "docstring"]
CONFIG_KEYWORDS = ["config", "setup", "environment"]

# Complexity keywords (for CODE tasks only)
COMPLEXITY_KEYWORDS = [
    "architecture",
    "design",
    "complex",
    "refactor",
    "debug",
    "optimize",
]

# File extensions
DOCS_EXTENSIONS = [".md", ".txt", ".rst"]
CONFIG_EXTENSIONS = [".yaml", ".yml", ".json", ".toml", ".env", ".ini"]
IGNORE_FILES = [".gitignore", ".dockerignore", ".eslintignore"]


def classify_task(task: Task) -> TaskType:
    """Classify task into CODE, DOCS, or CONFIG type.

    Args:
        task: Task to classify

    Returns:
        TaskType enum value

    Classification heuristics:
    - DOCS: Keywords in description or markdown/text files
    - CONFIG: Keywords in description or config file extensions
    - CODE: Default for all other tasks
    """
    description_lower = task.description.lower()
    files_lower = [f.lower() for f in task.files]

    # Check for DOCS classification
    # Check description keywords
    if any(keyword in description_lower for keyword in DOCS_KEYWORDS):
        return TaskType.DOCS

    # Check file extensions
    if any(
        any(f.endswith(ext) for ext in DOCS_EXTENSIONS) or "docs/" in f
        for f in files_lower
    ):
        return TaskType.DOCS

    # Check for CONFIG classification
    # Check description keywords
    if any(keyword in description_lower for keyword in CONFIG_KEYWORDS):
        return TaskType.CONFIG

    # Check file extensions
    if any(
        any(f.endswith(ext) for ext in CONFIG_EXTENSIONS) or f in [ig.lower() for ig in IGNORE_FILES]
        for f in files_lower
    ):
        return TaskType.CONFIG

    # Default to CODE
    return TaskType.CODE


def _check_complexity_heuristics(task: Task) -> bool:
    """Check if CODE task is complex enough for Sonnet.

    Args:
        task: Task to check

    Returns:
        True if task appears complex, False otherwise

    Heuristics:
    - Keywords: architecture, design, complex, refactor, debug, optimize
    - Description length > 200 characters
    - More than 3 files
    - Details mention "integration" or "system"
    """
    description_lower = task.description.lower()

    # Check complexity keywords in description
    if any(keyword in description_lower for keyword in COMPLEXITY_KEYWORDS):
        return True

    # Check description length
    if len(task.description) > 200:
        return True

    # Check number of files
    if len(task.files) > 3:
        return True

    # Check details for integration/system keywords
    if task.details:
        details_lower = task.details.lower()
        if "integration" in details_lower or "system" in details_lower:
            return True

    return False


def select_model(
    task: Task, config: Optional[dict] = None
) -> tuple[str, TaskType, str]:
    """Select appropriate Claude model for task.

    Args:
        task: Task to process
        config: Optional configuration dict with model override

    Returns:
        Tuple of (model_id, task_type, reasoning)

    Selection logic:
    1. If config specifies model, use that (with reasoning)
    2. Classify task type (CODE/DOCS/CONFIG)
    3. For DOCS/CONFIG: always use Haiku (fast, cheap)
    4. For CODE: use complexity heuristics to choose Haiku or Sonnet
    """
    # Check for config override
    if config and "model" in config:
        task_type = classify_task(task)
        return (
            config["model"],
            task_type,
            f"Using model from config override: {config['model']}",
        )

    # Classify task type
    task_type = classify_task(task)

    # DOCS and CONFIG always use Haiku
    if task_type == TaskType.DOCS:
        return (
            HAIKU_MODEL,
            task_type,
            "Using Haiku for documentation task (fast and cost-effective)",
        )

    if task_type == TaskType.CONFIG:
        return (
            HAIKU_MODEL,
            task_type,
            "Using Haiku for configuration task (fast and cost-effective)",
        )

    # CODE tasks: check complexity
    is_complex = _check_complexity_heuristics(task)

    if is_complex:
        return (
            SONNET_MODEL,
            task_type,
            "Using Sonnet for complex code task (advanced reasoning required)",
        )
    else:
        return (
            HAIKU_MODEL,
            task_type,
            "Using Haiku for simple code task (sufficient capability)",
        )
