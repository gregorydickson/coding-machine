"""Parser for Claude API responses to extract file operations and commands.

This module parses markdown-formatted responses from Claude, extracting
code blocks and converting them into structured operations (file writes,
commands, etc.).
"""
import re
from typing import Any


def parse_response(response: str) -> list[dict[str, Any]]:
    """Parse Claude response to extract file operations and commands.

    Args:
        response: Raw response text from Claude

    Returns:
        List of operation dictionaries with structure:
        - file_write: {"type": "file_write", "path": str, "content": str}
        - command: {"type": "command", "command": str}

    Parsing logic:
    1. Extract all markdown code blocks (```language...```)
    2. Identify language (python, bash, yaml, etc.)
    3. Extract file path from comments or context
    4. Categorize as file_write or command
    """
    if not response:
        return []

    operations = []

    # Find all code blocks with language hints
    # Pattern: ```language\n...content...\n```
    code_block_pattern = r"```(\w+)?\n(.*?)```"
    matches = re.finditer(code_block_pattern, response, re.DOTALL)

    for match in matches:
        language = match.group(1) or ""
        content = match.group(2)

        # Determine if this is a command or file write
        if language.lower() in ["bash", "sh", "shell"]:
            # This is a command
            command = content.strip()
            operations.append({"type": "command", "command": command})
        else:
            # This is a file write
            # Try to extract file path
            file_path = _extract_file_path(content, response, match.start())

            operations.append({
                "type": "file_write",
                "path": file_path,
                "content": content,
            })

    return operations


def extract_operations(response: str) -> list[dict[str, Any]]:
    """Alias for parse_response for backward compatibility.

    Args:
        response: Raw response text from Claude

    Returns:
        List of operation dictionaries
    """
    return parse_response(response)


def _extract_file_path(content: str, full_response: str, block_start: int) -> str:
    """Extract file path from code block content or surrounding context.

    Args:
        content: Code block content
        full_response: Full response text
        block_start: Starting position of code block in full response

    Returns:
        Extracted file path or generic name

    Extraction strategies:
    1. Look for "# File: path" or "// File: path" in content
    2. Look for "# filename: path" in content
    3. Look for filename in context before code block
    4. Look for `filename` in backticks before code block
    5. Use generic name based on content type
    """
    # Strategy 1: Check for "# File: path" or "// File: path" comment
    file_comment_pattern = r"^[#/]+\s*[Ff]ile:\s*(.+?)$"
    match = re.search(file_comment_pattern, content, re.MULTILINE)
    if match:
        return match.group(1).strip()

    # Strategy 2: Check for "# filename: path" comment
    filename_pattern = r"^[#/]+\s*[Ff]ilename:\s*(.+?)$"
    match = re.search(filename_pattern, content, re.MULTILINE)
    if match:
        return match.group(1).strip()

    # Strategy 3: Look in context before code block (last 200 chars)
    context_start = max(0, block_start - 200)
    context = full_response[context_start:block_start]

    # Look for patterns like "Here's the updated file_ops.py:"
    context_pattern = r"(?:updated|new|create|modify|edit|here's|file)\s+(?:the\s+)?(?:file\s+)?([a-zA-Z0-9_/.-]+\.(?:py|js|ts|yaml|yml|json|md|txt|toml|ini|sh|env))"
    match = re.search(context_pattern, context, re.IGNORECASE)
    if match:
        return match.group(1)

    # Strategy 4: Look for `filename` in backticks
    backtick_pattern = r"`([a-zA-Z0-9_/.-]+\.(?:py|js|ts|yaml|yml|json|md|txt|toml|ini|sh|env))`"
    match = re.search(backtick_pattern, context)
    if match:
        return match.group(1)

    # Strategy 5: Generate generic name based on content
    # Check for common indicators
    if "def " in content or "class " in content or "import " in content:
        return "output.py"
    elif "function " in content or "const " in content or "let " in content:
        return "output.js"
    elif "interface " in content or "type " in content:
        return "output.ts"
    elif content.strip().startswith("#") and "\n#" in content:
        # Looks like markdown
        return "output.md"
    elif content.strip().startswith("{") or content.strip().startswith("["):
        return "output.json"
    else:
        return "output.txt"
