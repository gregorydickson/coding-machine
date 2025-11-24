"""Task list parser module.

This module parses markdown task lists with structured acceptance criteria.
Extracts task metadata including files, acceptance criteria, details, and commands.
"""
import re
from typing import Any
import yaml
from src.agent.models import Task, TaskStatus
from src.agent.logger import get_logger


logger = get_logger("task_parser")


def parse_tasks(content: str) -> list[Task]:
    """Parse tasks from markdown content.

    Expected format:
    - [ ] task-id: Description
      **Files**: `file1.py`, `file2.py`
      **Acceptance**:
      ```yaml
      - type: file_exists
        paths: [file1.py]
      ```
      **Details**: Implementation notes.
      **Command**: `pytest tests/`

    Args:
        content: Markdown content containing task list

    Returns:
        List of Task objects in document order

    Raises:
        ValueError: If acceptance criteria YAML is invalid
    """
    if not content or not content.strip():
        return []

    tasks = []

    # Pattern to match task blocks
    # Matches: - [ ] or - [x] followed by task-id: description
    task_pattern = r'^- \[([ x])\] ([\w.-]+): (.+?)$'

    lines = content.split('\n')
    i = 0

    while i < len(lines):
        line = lines[i]
        match = re.match(task_pattern, line)

        if match:
            # Found a task header
            checked = match.group(1) == 'x'
            task_id = match.group(2)
            description = match.group(3).strip()

            # Parse task fields
            i += 1
            task_data = _parse_task_fields(lines, i)

            # Create task object
            try:
                task = Task(
                    id=task_id,
                    description=description,
                    files=task_data['files'],
                    acceptance=task_data['acceptance'],
                    details=task_data['details'],
                    command=task_data['command'],
                    status=TaskStatus.COMPLETED if checked else TaskStatus.PENDING,
                    dependencies=task_data.get('dependencies', []),
                    attempts=0
                )
                tasks.append(task)
                logger.debug(f"Parsed task: {task_id}")

                # Advance past the task fields
                i = task_data['next_line']

            except Exception as e:
                logger.error(f"Failed to create task {task_id}: {e}")
                raise

        else:
            i += 1

    logger.info(f"Parsed {len(tasks)} tasks")
    return tasks


def _parse_task_fields(lines: list[str], start_idx: int) -> dict[str, Any]:
    """Parse task fields (Files, Acceptance, Details, Command).

    Args:
        lines: All lines of the markdown document
        start_idx: Index to start parsing from (after task header)

    Returns:
        Dict with keys: files, acceptance, details, command, next_line
    """
    files = []
    acceptance = []
    details = ""
    command = ""
    current_field = None
    field_content = []
    in_yaml_block = False
    yaml_content = []

    i = start_idx

    while i < len(lines):
        line = lines[i]

        # Check if we've reached the next task or end of current task
        if line.strip() and not line.startswith('  ') and not line.startswith('\t'):
            # Non-indented line that's not empty = end of task
            if re.match(r'^- \[[ x]\]', line):
                # Next task
                break
            elif not line.startswith('**'):
                # Some other content, continue
                i += 1
                continue

        # Check for field markers
        if '**Files**:' in line:
            # Save previous field
            if current_field == 'details':
                details = '\n'.join(field_content).strip()
            elif current_field == 'command':
                command = '\n'.join(field_content).strip()

            # Extract files
            files = _extract_files(line)
            current_field = 'files'
            field_content = []

        elif '**Acceptance**:' in line:
            # Save previous field
            if current_field == 'details':
                details = '\n'.join(field_content).strip()
            elif current_field == 'command':
                command = '\n'.join(field_content).strip()

            current_field = 'acceptance'
            in_yaml_block = False
            yaml_content = []

        elif '**Details**:' in line:
            # Save acceptance if we were parsing it
            if current_field == 'acceptance' and yaml_content:
                acceptance = _parse_yaml_acceptance(yaml_content)

            current_field = 'details'
            field_content = []
            # Extract details on same line if present
            details_match = re.search(r'\*\*Details\*\*:\s*(.+)', line)
            if details_match and details_match.group(1).strip():
                field_content.append(details_match.group(1).strip())

        elif '**Command**:' in line:
            # Save previous field
            if current_field == 'details':
                details = '\n'.join(field_content).strip()
            elif current_field == 'acceptance' and yaml_content:
                acceptance = _parse_yaml_acceptance(yaml_content)

            current_field = 'command'
            field_content = []
            # Extract command on same line
            command_match = re.search(r'\*\*Command\*\*:\s*`([^`]+)`', line)
            if command_match:
                command = command_match.group(1)

        elif current_field == 'acceptance':
            # Handle YAML code block
            if '```yaml' in line:
                in_yaml_block = True
            elif '```' in line and in_yaml_block:
                in_yaml_block = False
            elif in_yaml_block:
                yaml_content.append(line)

        elif current_field == 'details':
            # Accumulate detail lines
            stripped = line.strip()
            if stripped and not stripped.startswith('**'):
                field_content.append(stripped)

        i += 1

    # Save final field
    if current_field == 'details':
        details = '\n'.join(field_content).strip()
    elif current_field == 'command' and field_content:
        command = '\n'.join(field_content).strip()
    elif current_field == 'acceptance' and yaml_content:
        acceptance = _parse_yaml_acceptance(yaml_content)

    return {
        'files': files,
        'acceptance': acceptance,
        'details': details,
        'command': command,
        'next_line': i
    }


def _extract_files(line: str) -> list[str]:
    """Extract file list from Files field.

    Args:
        line: Line containing **Files**: ...

    Returns:
        List of file paths
    """
    # Pattern to match files with or without backticks
    files_match = re.search(r'\*\*Files\*\*:\s*(.+)', line)
    if not files_match:
        return []

    files_text = files_match.group(1)

    # Remove backticks and split on commas
    files_text = files_text.replace('`', '')
    files = [f.strip() for f in files_text.split(',')]

    return [f for f in files if f]


def _parse_yaml_acceptance(yaml_lines: list[str]) -> list[dict[str, Any]]:
    """Parse YAML acceptance criteria.

    Args:
        yaml_lines: Lines of YAML content

    Returns:
        List of acceptance criterion dicts

    Raises:
        ValueError: If YAML is invalid
    """
    if not yaml_lines:
        return []

    yaml_text = '\n'.join(yaml_lines)

    try:
        parsed = yaml.safe_load(yaml_text)
        if parsed is None:
            return []
        if isinstance(parsed, list):
            return parsed
        # If single dict, wrap in list
        if isinstance(parsed, dict):
            return [parsed]
        logger.warning(f"Unexpected YAML structure: {type(parsed)}")
        return []

    except yaml.YAMLError as e:
        logger.error(f"Invalid YAML in acceptance criteria: {e}")
        raise ValueError(f"Invalid YAML in acceptance criteria: {e}") from e
