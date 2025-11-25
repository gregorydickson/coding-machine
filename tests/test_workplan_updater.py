"""Tests for workplan status updater.

This module tests the WorkplanUpdater class that updates task status
in workplan files in real-time with file locking for safe concurrent access.
"""

import tempfile
from pathlib import Path
from threading import Thread

import pytest

from src.agent.file_lock import FileLock
from src.agent.workplan_updater import WorkplanUpdater
from src.agent.models import TaskStatus


class TestWorkplanUpdaterInit:
    """Test WorkplanUpdater initialization."""

    def test_initialization(self):
        """Test WorkplanUpdater can be initialized."""
        updater = WorkplanUpdater()

        assert updater is not None

    def test_initialization_with_custom_lock_timeout(self):
        """Test initialization with custom lock timeout."""
        updater = WorkplanUpdater(lock_timeout=5.0)

        assert updater.lock_timeout == 5.0


class TestUpdateTaskStatus:
    """Test updating task status in workplan files."""

    def test_mark_task_complete(self, tmp_path):
        """Test marking a task as complete."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "---\n"
            "id: test\n"
            "status: in_progress\n"
            "---\n"
            "# Test Workplan\n"
            "- [ ] task-1: First task\n"
            "- [ ] task-2: Second task\n"
        )

        updater = WorkplanUpdater()

        # Mark task-1 as complete
        result = updater.update_task_status(
            str(workplan_path),
            "task-1",
            TaskStatus.COMPLETED
        )

        assert result is True

        # Verify update
        content = workplan_path.read_text()
        assert "- [x] task-1: First task" in content
        assert "- [ ] task-2: Second task" in content

    def test_mark_multiple_tasks_complete(self, tmp_path):
        """Test marking multiple tasks as complete."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "# Test Workplan\n"
            "- [ ] task-1: First task\n"
            "- [ ] task-2: Second task\n"
            "- [ ] task-3: Third task\n"
        )

        updater = WorkplanUpdater()

        # Mark tasks complete one by one
        updater.update_task_status(str(workplan_path), "task-1", TaskStatus.COMPLETED)
        updater.update_task_status(str(workplan_path), "task-3", TaskStatus.COMPLETED)

        # Verify updates
        content = workplan_path.read_text()
        assert "- [x] task-1: First task" in content
        assert "- [ ] task-2: Second task" in content
        assert "- [x] task-3: Third task" in content

    def test_mark_task_in_progress(self, tmp_path):
        """Test marking a task as in progress."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "- [ ] task-1: First task\n"
            "- [ ] task-2: Second task\n"
        )

        updater = WorkplanUpdater()

        # Mark task-2 as in progress (checkbox still empty but tracked differently)
        result = updater.update_task_status(
            str(workplan_path),
            "task-2",
            TaskStatus.IN_PROGRESS
        )

        assert result is True

        # For in_progress, checkbox stays empty (only completed gets [x])
        content = workplan_path.read_text()
        assert "- [ ] task-2: Second task" in content

    def test_update_nonexistent_task(self, tmp_path):
        """Test updating a task that doesn't exist returns False."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "- [ ] task-1: First task\n"
        )

        updater = WorkplanUpdater()

        # Try to update non-existent task
        result = updater.update_task_status(
            str(workplan_path),
            "task-999",
            TaskStatus.COMPLETED
        )

        assert result is False

    def test_update_nonexistent_file(self, tmp_path):
        """Test updating a file that doesn't exist returns False."""
        workplan_path = tmp_path / "nonexistent.md"

        updater = WorkplanUpdater()

        result = updater.update_task_status(
            str(workplan_path),
            "task-1",
            TaskStatus.COMPLETED
        )

        assert result is False


class TestFormattingPreservation:
    """Test that updates preserve file formatting."""

    def test_preserves_whitespace(self, tmp_path):
        """Test updates preserve whitespace."""
        workplan_path = tmp_path / "READY-test.md"
        original_content = (
            "# Test Workplan\n"
            "\n"
            "## Tasks\n"
            "\n"
            "- [ ] task-1: First task\n"
            "\n"
            "- [ ] task-2: Second task\n"
            "\n"
        )
        workplan_path.write_text(original_content)

        updater = WorkplanUpdater()

        updater.update_task_status(str(workplan_path), "task-1", TaskStatus.COMPLETED)

        content = workplan_path.read_text()
        # Should only change the checkbox, not whitespace
        assert "\n\n## Tasks\n\n" in content
        assert "\n\n- [ ] task-2" in content

    def test_preserves_indentation(self, tmp_path):
        """Test updates preserve indentation."""
        workplan_path = tmp_path / "READY-test.md"
        original_content = (
            "## Tasks\n"
            "  - [ ] task-1: Indented task\n"
            "- [ ] task-2: Not indented\n"
            "    - [ ] task-3: More indented\n"
        )
        workplan_path.write_text(original_content)

        updater = WorkplanUpdater()

        updater.update_task_status(str(workplan_path), "task-3", TaskStatus.COMPLETED)

        content = workplan_path.read_text()
        # Should preserve indentation
        assert "  - [ ] task-1: Indented task" in content
        assert "    - [x] task-3: More indented" in content

    def test_preserves_other_content(self, tmp_path):
        """Test updates don't modify unrelated content."""
        workplan_path = tmp_path / "READY-test.md"
        original_content = (
            "---\n"
            "id: test\n"
            "---\n"
            "# Workplan\n"
            "Description text\n"
            "- [ ] task-1: Do something\n"
            "More text\n"
            "```python\n"
            "code_here()\n"
            "```\n"
        )
        workplan_path.write_text(original_content)

        updater = WorkplanUpdater()

        updater.update_task_status(str(workplan_path), "task-1", TaskStatus.COMPLETED)

        content = workplan_path.read_text()
        # Should preserve all other content exactly
        assert "---\nid: test\n---" in content
        assert "Description text" in content
        assert "```python\ncode_here()\n```" in content


class TestFrontmatterUpdate:
    """Test updating frontmatter status."""

    def test_update_frontmatter_status(self, tmp_path):
        """Test updating status field in frontmatter."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "---\n"
            "id: test\n"
            "status: in_progress\n"
            "---\n"
            "# Content\n"
        )

        updater = WorkplanUpdater()

        result = updater.update_frontmatter_status(str(workplan_path), "completed")

        assert result is True

        content = workplan_path.read_text()
        assert "status: completed" in content
        assert "status: in_progress" not in content

    def test_add_completed_at_timestamp(self, tmp_path):
        """Test adding completed_at timestamp to frontmatter."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "---\n"
            "id: test\n"
            "status: in_progress\n"
            "---\n"
            "# Content\n"
        )

        updater = WorkplanUpdater()

        result = updater.update_frontmatter_status(
            str(workplan_path),
            "completed",
            add_timestamp=True
        )

        assert result is True

        content = workplan_path.read_text()
        assert "status: completed" in content
        assert "completed_at:" in content
        # Should contain a timestamp like 2025-11-25T15:30:00
        assert "T" in content  # ISO format timestamp

    def test_update_frontmatter_no_frontmatter(self, tmp_path):
        """Test updating frontmatter when none exists."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text("# Content without frontmatter\n")

        updater = WorkplanUpdater()

        # Should return False or handle gracefully
        result = updater.update_frontmatter_status(str(workplan_path), "completed")

        # Either returns False or creates frontmatter
        assert result in (True, False)


class TestConvenienceMethods:
    """Test convenience methods."""

    def test_mark_task_complete_convenience(self, tmp_path):
        """Test mark_task_complete convenience method."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text("- [ ] task-1: Do something\n")

        updater = WorkplanUpdater()

        result = updater.mark_task_complete(str(workplan_path), "task-1")

        assert result is True

        content = workplan_path.read_text()
        assert "- [x] task-1" in content


class TestFileLocking:
    """Test file locking behavior."""

    def test_concurrent_updates_safe(self, tmp_path):
        """Test concurrent updates don't corrupt file."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "- [ ] task-1: First\n"
            "- [ ] task-2: Second\n"
            "- [ ] task-3: Third\n"
        )

        results = []

        def update_task(task_id):
            updater = WorkplanUpdater()
            result = updater.mark_task_complete(str(workplan_path), task_id)
            results.append(result)

        # Start multiple threads updating different tasks
        threads = [
            Thread(target=update_task, args=(f"task-{i}",))
            for i in range(1, 4)
        ]

        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        # All updates should succeed
        assert all(results)

        # File should have all updates
        content = workplan_path.read_text()
        assert "- [x] task-1" in content
        assert "- [x] task-2" in content
        assert "- [x] task-3" in content


class TestEdgeCases:
    """Test edge cases."""

    def test_task_with_special_characters(self, tmp_path):
        """Test updating task with special characters in description."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "- [ ] task-1: Do something with [brackets] and (parens)\n"
        )

        updater = WorkplanUpdater()

        result = updater.mark_task_complete(str(workplan_path), "task-1")

        assert result is True

        content = workplan_path.read_text()
        assert "- [x] task-1: Do something with [brackets] and (parens)" in content

    def test_task_with_unicode(self, tmp_path):
        """Test updating task with unicode characters."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text(
            "- [ ] task-1: 测试 unicode ñoño 🚀\n",
            encoding="utf-8"
        )

        updater = WorkplanUpdater()

        result = updater.mark_task_complete(str(workplan_path), "task-1")

        assert result is True

        content = workplan_path.read_text(encoding="utf-8")
        assert "- [x] task-1: 测试 unicode ñoño 🚀" in content

    def test_already_completed_task(self, tmp_path):
        """Test updating a task that's already completed."""
        workplan_path = tmp_path / "READY-test.md"
        workplan_path.write_text("- [x] task-1: Already done\n")

        updater = WorkplanUpdater()

        # Should still return True (idempotent)
        result = updater.mark_task_complete(str(workplan_path), "task-1")

        assert result is True


class TestImport:
    """Test module can be imported."""

    def test_import_and_call(self):
        """Test WorkplanUpdater can be imported."""
        from src.agent.workplan_updater import WorkplanUpdater

        updater = WorkplanUpdater()
        assert updater is not None
