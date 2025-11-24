"""Tests for workplan parser module.

Tests combining frontmatter and task parsing into complete Workplan objects.
"""
import pytest
from pathlib import Path
from pydantic import ValidationError
from src.agent.workplan_parser import parse_workplan
from src.agent.models import Workplan, TaskStatus


class TestParseWorkplanBasic:
    """Test basic workplan parsing."""

    def test_parse_minimal_workplan(self):
        """Test parsing a minimal valid workplan."""
        content = """---
id: test-workplan
title: Test Workplan
base_directory: /tmp/test
---

- [ ] task-1: First task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        workplan = parse_workplan_from_string(content)

        assert workplan.id == "test-workplan"
        assert workplan.title == "Test Workplan"
        assert workplan.base_directory == "/tmp/test"
        assert workplan.status == "ready"  # Default
        assert len(workplan.tasks) == 1
        assert workplan.tasks[0].id == "task-1"

    def test_parse_workplan_with_all_fields(self):
        """Test parsing workplan with all frontmatter fields."""
        content = """---
id: complete-workplan
title: Complete Workplan
version: 1.5
base_directory: ~/code/project
status: in_progress
language: python
testing_framework: pytest
dependencies:
  - READY-01-foundation.md
  - READY-02-data.md
---

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        workplan = parse_workplan_from_string(content)

        assert workplan.id == "complete-workplan"
        assert workplan.title == "Complete Workplan"
        assert workplan.version == "1.5"
        assert workplan.base_directory == "~/code/project"
        assert workplan.status == "in_progress"
        assert workplan.language == "python"
        assert workplan.testing_framework == "pytest"
        assert "dependencies" in workplan.metadata
        assert len(workplan.metadata["dependencies"]) == 2

    def test_parse_workplan_default_status(self):
        """Test that status defaults to 'ready' if not specified."""
        content = """---
id: test
title: Test
base_directory: /tmp
---

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        workplan = parse_workplan_from_string(content)
        assert workplan.status == "ready"


class TestParseWorkplanFromFile:
    """Test parsing workplan from file path."""

    def test_parse_sample_workplan_file(self):
        """Test parsing the sample workplan fixture file."""
        workplan = parse_workplan("tests/fixtures/sample_workplan.md")

        assert workplan.id == "sample-workplan-01"
        assert workplan.title == "Sample Workplan for Testing"
        assert workplan.version == "1.0"
        assert workplan.base_directory == "~/code/test-project"
        assert workplan.status == "ready"
        assert workplan.language == "python"
        assert workplan.testing_framework == "pytest"

        # Check tasks
        assert len(workplan.tasks) == 4
        assert workplan.tasks[0].id == "1.1-setup"
        assert workplan.tasks[1].id == "1.2-config"
        assert workplan.tasks[1].status == TaskStatus.COMPLETED
        assert workplan.tasks[2].id == "1.3-database"
        assert workplan.tasks[3].id == "1.4-api"

        # Check metadata
        assert "dependencies" in workplan.metadata
        assert workplan.metadata["dependencies"] == ["READY-00-prerequisites.md"]

    def test_parse_workplan_file_not_found(self):
        """Test parsing non-existent file raises error."""
        with pytest.raises(FileNotFoundError):
            parse_workplan("nonexistent/file.md")

    def test_parse_workplan_with_path_object(self):
        """Test parsing with Path object."""
        path = Path("tests/fixtures/sample_workplan.md")
        workplan = parse_workplan(path)
        assert workplan.id == "sample-workplan-01"


class TestParseWorkplanValidation:
    """Test workplan validation during parsing."""

    def test_parse_workplan_missing_required_frontmatter(self):
        """Test parsing fails when required frontmatter fields are missing."""
        # Missing id
        content = """---
title: Test
base_directory: /tmp
---

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        with pytest.raises(ValueError) as exc_info:
            parse_workplan_from_string(content)
        assert "required" in str(exc_info.value).lower() or "id" in str(exc_info.value).lower()

    def test_parse_workplan_missing_title(self):
        """Test parsing fails when title is missing."""
        content = """---
id: test
base_directory: /tmp
---

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        with pytest.raises(ValueError):
            parse_workplan_from_string(content)

    def test_parse_workplan_missing_base_directory(self):
        """Test parsing fails when base_directory is missing."""
        content = """---
id: test
title: Test
---

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        with pytest.raises(ValueError):
            parse_workplan_from_string(content)

    def test_parse_workplan_no_frontmatter(self):
        """Test parsing fails when no frontmatter is present."""
        content = """# Just a markdown file

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        with pytest.raises(ValueError):
            parse_workplan_from_string(content)


class TestParseWorkplanMetadata:
    """Test metadata handling in workplan parsing."""

    def test_parse_workplan_preserves_extra_metadata(self):
        """Test that extra frontmatter fields are preserved in metadata."""
        content = """---
id: test
title: Test
base_directory: /tmp
author: John Doe
created: 2025-01-01
custom_field: custom_value
tags:
  - test
  - example
---

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        workplan = parse_workplan_from_string(content)

        assert workplan.metadata["author"] == "John Doe"
        # YAML parses dates as datetime.date objects
        import datetime
        assert workplan.metadata["created"] == datetime.date(2025, 1, 1)
        assert workplan.metadata["custom_field"] == "custom_value"
        assert workplan.metadata["tags"] == ["test", "example"]

    def test_parse_workplan_empty_metadata(self):
        """Test parsing workplan with no extra metadata."""
        content = """---
id: test
title: Test
base_directory: /tmp
---

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        workplan = parse_workplan_from_string(content)
        # Should only have standard fields, no extra metadata
        # (depends on implementation - might have empty dict or might have fields)
        assert isinstance(workplan.metadata, dict)


class TestParseWorkplanTasks:
    """Test task parsing within workplan."""

    def test_parse_workplan_with_multiple_tasks(self):
        """Test parsing workplan with multiple tasks."""
        content = """---
id: test
title: Test
base_directory: /tmp
---

- [ ] task-1: First
  **Files**: `file1.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file1.py]
  ```

- [x] task-2: Second
  **Files**: `file2.py`
  **Acceptance**:
  ```yaml
  - type: tests_pass
  ```

- [ ] task-3: Third
  **Files**: `file3.py`
  **Acceptance**:
  ```yaml
  - type: command_succeeds
    command: "python file3.py"
  ```
"""
        workplan = parse_workplan_from_string(content)

        assert len(workplan.tasks) == 3
        assert workplan.tasks[0].id == "task-1"
        assert workplan.tasks[0].status == TaskStatus.PENDING
        assert workplan.tasks[1].id == "task-2"
        assert workplan.tasks[1].status == TaskStatus.COMPLETED
        assert workplan.tasks[2].id == "task-3"
        assert workplan.tasks[2].status == TaskStatus.PENDING

    def test_parse_workplan_with_no_tasks(self):
        """Test parsing workplan with no tasks."""
        content = """---
id: test
title: Test
base_directory: /tmp
---

## Overview
Just a workplan with no tasks yet.
"""
        workplan = parse_workplan_from_string(content)
        assert workplan.tasks == []


class TestParseWorkplanCodeBlock:
    """Test parsing workplan with code block frontmatter."""

    def test_parse_workplan_with_code_block_frontmatter(self):
        """Test parsing workplan with ```yaml code block frontmatter."""
        content = """# Workplan Title
---
```yaml
id: test-workplan
title: Test Workplan
base_directory: /tmp/test
version: 1.0
```
---

- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        workplan = parse_workplan_from_string(content)

        assert workplan.id == "test-workplan"
        assert workplan.title == "Test Workplan"
        assert workplan.base_directory == "/tmp/test"
        assert workplan.version == "1.0"


class TestParseWorkplanImport:
    """Test import and usage as per acceptance criteria."""

    def test_import_and_call(self):
        """Test that parse_workplan can be imported and called."""
        from src.agent.workplan_parser import parse_workplan
        workplan = parse_workplan("tests/fixtures/sample_workplan.md")
        assert isinstance(workplan, Workplan)
        assert workplan.id == "sample-workplan-01"


# Helper function for tests
def parse_workplan_from_string(content: str) -> Workplan:
    """Helper to parse workplan from string content."""
    import tempfile
    import os

    # Create temp file and close it properly
    fd, temp_path = tempfile.mkstemp(suffix='.md', text=True)

    try:
        # Write content and close file
        with os.fdopen(fd, 'w') as f:
            f.write(content)
        # File is now closed and can be read

        from src.agent.workplan_parser import parse_workplan
        return parse_workplan(temp_path)
    finally:
        Path(temp_path).unlink()
