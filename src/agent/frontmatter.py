"""YAML frontmatter parsing module.

This module extracts YAML frontmatter from markdown files. Supports two formats:
1. Standard frontmatter: --- at start and end
2. Code block frontmatter: ---\n```yaml\n...\n```\n---
"""
import re
from typing import Any
import yaml
from src.agent.logger import get_logger


logger = get_logger("frontmatter")


def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter from markdown content.

    Supports two formats:
    1. Standard format:
       ---
       key: value
       ---
       content...

    2. Code block format:
       ---
       ```yaml
       key: value
       ```
       ---
       content...

    Args:
        content: Markdown content potentially containing frontmatter

    Returns:
        Tuple of (metadata dict, remaining markdown content)
        Returns ({}, original content) if no frontmatter found

    Raises:
        ValueError: If YAML frontmatter is invalid
    """
    if not content or not content.strip():
        return {}, content

    # Check if content starts with --- and contains ```yaml (code block format)
    if content.startswith("---") and "```yaml" in content[:200]:
        return _parse_code_block_frontmatter(content)

    # Check for code block format after header
    if "---\n```yaml" in content:
        return _parse_code_block_frontmatter(content)

    # Try standard frontmatter format (--- at start)
    if content.startswith("---"):
        return _parse_standard_frontmatter(content)

    # No frontmatter found
    return {}, content


def _parse_standard_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse standard frontmatter format (---\nkey: value\n---).

    Args:
        content: Markdown content starting with ---

    Returns:
        Tuple of (metadata dict, remaining content)
    """
    # Split on first closing ---
    parts = content.split("---", 2)

    # Need at least 3 parts: empty, frontmatter, content
    if len(parts) < 3:
        logger.debug("Malformed frontmatter: missing closing delimiter")
        return {}, content

    frontmatter_text = parts[1].strip()
    remaining_content = parts[2]

    # Empty frontmatter
    if not frontmatter_text:
        return {}, remaining_content

    # Parse YAML
    try:
        metadata = yaml.safe_load(frontmatter_text)
        if metadata is None:
            metadata = {}
        if not isinstance(metadata, dict):
            logger.warning(f"Frontmatter is not a dict: {type(metadata)}")
            return {}, content
        return metadata, remaining_content

    except yaml.YAMLError as e:
        logger.error(f"Invalid YAML in frontmatter: {e}")
        raise ValueError(f"Invalid YAML in frontmatter: {e}") from e


def _parse_code_block_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse code block frontmatter format (---\n```yaml\n...\n```\n---).

    Args:
        content: Markdown content with code block frontmatter

    Returns:
        Tuple of (metadata dict, remaining content)
    """
    # Pattern to match: ---\n```yaml\n...\n```\n---
    pattern = r"^(?:.*?)---\s*\n```yaml\s*\n(.*?)\n```\s*\n---\s*\n(.*)$"
    match = re.match(pattern, content, re.DOTALL)

    if not match:
        logger.debug("Could not parse code block frontmatter")
        return {}, content

    frontmatter_text = match.group(1)
    remaining_content = match.group(2)

    # Parse YAML
    try:
        metadata = yaml.safe_load(frontmatter_text)
        if metadata is None:
            metadata = {}
        if not isinstance(metadata, dict):
            logger.warning(f"Frontmatter is not a dict: {type(metadata)}")
            return {}, content
        return metadata, remaining_content

    except yaml.YAMLError as e:
        logger.error(f"Invalid YAML in code block frontmatter: {e}")
        raise ValueError(f"Invalid YAML in code block frontmatter: {e}") from e
