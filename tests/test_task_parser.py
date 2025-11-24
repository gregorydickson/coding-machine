"""Tests for task parser module.

Tests markdown task list parsing with structured acceptance criteria.
"""
import pytest
from pathlib import Path
from src.agent.task_parser import parse_tasks
from src.agent.models import TaskStatus


class TestParseTasksBasic:
    """Test basic task parsing functionality."""

    def test_parse_single_unchecked_task(self):
        """Test parsing a single unchecked task."""
        content = """
- [ ] task-1: First task
  **Files**: `file1.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file1.py]
  ```
  **Details**: Implementation details here.
  **Command**: `pytest tests/test_1.py`
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        task = tasks[0]
        assert task.id == "task-1"
        assert task.description == "First task"
        assert task.files == ["file1.py"]
        assert len(task.acceptance) == 1
        assert task.acceptance[0]["type"] == "file_exists"
        assert task.details == "Implementation details here."
        assert task.command == "pytest tests/test_1.py"
        assert task.status == TaskStatus.PENDING

    def test_parse_single_checked_task(self):
        """Test parsing a single checked task."""
        content = """
- [x] task-1: Completed task
  **Files**: `file1.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file1.py]
  ```
  **Details**: Done.
  **Command**: `pytest tests/`
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        task = tasks[0]
        assert task.id == "task-1"
        assert task.status == TaskStatus.COMPLETED

    def test_parse_multiple_tasks(self):
        """Test parsing multiple tasks."""
        content = """
- [ ] task-1: First task
  **Files**: `file1.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file1.py]
  ```
  **Details**: Details 1.
  **Command**: `pytest test1.py`

- [x] task-2: Second task
  **Files**: `file2.py`, `file3.py`
  **Acceptance**:
  ```yaml
  - type: tests_pass
    path: tests/test2.py
  ```
  **Details**: Details 2.
  **Command**: `pytest test2.py`
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 2
        assert tasks[0].id == "task-1"
        assert tasks[0].status == TaskStatus.PENDING
        assert tasks[1].id == "task-2"
        assert tasks[1].status == TaskStatus.COMPLETED
        assert tasks[1].files == ["file2.py", "file3.py"]

    def test_parse_tasks_preserves_order(self):
        """Test that tasks are returned in document order."""
        content = """
- [ ] task-3: Third
  **Files**: `f3.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [f3.py]
  ```

- [ ] task-1: First
  **Files**: `f1.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [f1.py]
  ```

- [ ] task-2: Second
  **Files**: `f2.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [f2.py]
  ```
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 3
        assert tasks[0].id == "task-3"
        assert tasks[1].id == "task-1"
        assert tasks[2].id == "task-2"


class TestParseTasksFields:
    """Test parsing of various task fields."""

    def test_parse_task_with_multiple_files(self):
        """Test parsing task with multiple files."""
        content = """
- [ ] task-1: Task with many files
  **Files**: `file1.py`, `file2.py`, `file3.py`, `tests/test_file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file1.py]
  ```
  **Details**: Details here.
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        assert len(tasks[0].files) == 4
        assert "file1.py" in tasks[0].files
        assert "file2.py" in tasks[0].files
        assert "file3.py" in tasks[0].files
        assert "tests/test_file.py" in tasks[0].files

    def test_parse_task_with_complex_acceptance(self):
        """Test parsing task with complex structured acceptance criteria."""
        content = """
- [ ] task-1: Complex task
  **Files**: `src/main.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths:
      - src/main.py
      - tests/test_main.py
  - type: tests_pass
    path: tests/test_main.py
  - type: command_succeeds
    command: "python -c 'import src.main'"
  - type: content_contains
    path: src/main.py
    content: "def main()"
  ```
  **Details**: Complex implementation.
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        task = tasks[0]
        assert len(task.acceptance) == 4
        assert task.acceptance[0]["type"] == "file_exists"
        assert len(task.acceptance[0]["paths"]) == 2
        assert task.acceptance[1]["type"] == "tests_pass"
        assert task.acceptance[2]["type"] == "command_succeeds"
        assert task.acceptance[3]["type"] == "content_contains"
        assert task.acceptance[3]["content"] == "def main()"

    def test_parse_task_with_multiline_details(self):
        """Test parsing task with multiline details."""
        content = """
- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
  **Details**: This is a long implementation note
    that spans multiple lines.
    It should all be captured in the details field.
  **Command**: `pytest`
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        task = tasks[0]
        assert "multiple lines" in task.details
        assert "captured" in task.details

    def test_parse_task_without_command(self):
        """Test parsing task with optional command field missing."""
        content = """
- [ ] task-1: Task without command
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
  **Details**: No command needed.
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        assert tasks[0].command == ""

    def test_parse_task_without_details(self):
        """Test parsing task with optional details field missing."""
        content = """
- [ ] task-1: Task without details
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
  **Command**: `pytest`
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        assert tasks[0].details == ""


class TestParseTasksEdgeCases:
    """Test edge cases in task parsing."""

    def test_parse_empty_content(self):
        """Test parsing empty content."""
        tasks = parse_tasks("")
        assert tasks == []

    def test_parse_content_without_tasks(self):
        """Test parsing content with no tasks."""
        content = """
# Some header
This is just regular markdown content.
No tasks here.
"""
        tasks = parse_tasks(content)
        assert tasks == []

    def test_parse_tasks_with_backticks_in_files(self):
        """Test parsing files with backticks."""
        content = """
- [ ] task-1: Task
  **Files**: `src/main.py`, `tests/test.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [src/main.py]
  ```
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        assert "src/main.py" in tasks[0].files
        assert "tests/test.py" in tasks[0].files

    def test_parse_task_with_special_characters(self):
        """Test parsing task with special characters in description."""
        content = """
- [ ] task-1: Task with "quotes" and 'apostrophes' & symbols
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file.py]
  ```
"""
        tasks = parse_tasks(content)

        assert len(tasks) == 1
        assert '"quotes"' in tasks[0].description
        assert "'apostrophes'" in tasks[0].description
        assert "&" in tasks[0].description


class TestParseSampleWorkplan:
    """Test parsing the sample workplan fixture."""

    def test_parse_sample_workplan(self):
        """Test parsing the complete sample workplan."""
        fixture_path = Path("tests/fixtures/sample_workplan.md")
        content = fixture_path.read_text()

        tasks = parse_tasks(content)

        # Should have 4 tasks
        assert len(tasks) == 4

        # Check first task
        assert tasks[0].id == "1.1-setup"
        assert tasks[0].description == "Initialize project structure"
        assert tasks[0].status == TaskStatus.PENDING
        assert len(tasks[0].files) == 3
        assert "README.md" in tasks[0].files

        # Check second task (completed)
        assert tasks[1].id == "1.2-config"
        assert tasks[1].status == TaskStatus.COMPLETED

        # Check third task
        assert tasks[2].id == "1.3-database"
        assert tasks[2].status == TaskStatus.PENDING

        # Check fourth task (has dependencies in real workplan, but not in simple parser)
        assert tasks[3].id == "1.4-api"
        assert len(tasks[3].files) == 3

    def test_import_and_call(self):
        """Test that parse_tasks can be imported and called as per acceptance criteria."""
        from src.agent.task_parser import parse_tasks
        import pathlib
        content = pathlib.Path("tests/fixtures/sample_workplan.md").read_text()
        result = parse_tasks(content)
        assert isinstance(result, list)
        assert len(result) > 0


class TestParseTasksAcceptanceCriteria:
    """Test acceptance criteria format validation."""

    def test_parse_tasks_validates_yaml_in_acceptance(self):
        """Test that acceptance criteria must be valid YAML."""
        content = """
- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [unclosed bracket
  ```
"""
        # Should raise ValueError for invalid YAML
        with pytest.raises(ValueError):
            parse_tasks(content)

    def test_parse_tasks_handles_empty_acceptance(self):
        """Test parsing task with empty acceptance block."""
        content = """
- [ ] task-1: Task
  **Files**: `file.py`
  **Acceptance**:
  ```yaml
  ```
"""
        tasks = parse_tasks(content)
        assert len(tasks) == 1
        assert tasks[0].acceptance == []
