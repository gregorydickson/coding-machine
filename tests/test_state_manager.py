"""
Tests for state persistence manager.

Following TDD: Write failing tests first, then implement to pass.
"""

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from src.agent.state_manager import StateManager


class TestStateManagerInit:
    """Test StateManager initialization."""

    def test_init_with_default_file(self):
        """StateManager should initialize with default state file."""
        manager = StateManager()
        assert manager.state_file == ".agent_state.json"

    def test_init_with_custom_file(self):
        """StateManager should accept custom state file path."""
        manager = StateManager("/tmp/custom_state.json")
        assert manager.state_file == "/tmp/custom_state.json"


class TestSaveState:
    """Test state saving."""

    def test_save_state_creates_file(self):
        """Save state should create state file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)
            manager.save_state("test-workplan", ["task-1", "task-2"])

            assert os.path.exists(state_file)
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)

    def test_save_state_writes_correct_data(self):
        """Save state should write correct JSON data."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)
            manager.save_state(
                "test-workplan",
                ["task-1", "task-2"],
                timestamp="2025-11-24T10:30:45Z",
            )

            with open(state_file) as f:
                data = json.load(f)

            assert data["workplan_id"] == "test-workplan"
            assert data["completed_task_ids"] == ["task-1", "task-2"]
            assert data["timestamp"] == "2025-11-24T10:30:45Z"
            assert data["last_task_id"] == "task-2"
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)

    def test_save_state_auto_timestamp(self):
        """Save state should auto-generate timestamp if not provided."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)
            manager.save_state("test-workplan", ["task-1"])

            with open(state_file) as f:
                data = json.load(f)

            # Should have a timestamp
            assert "timestamp" in data
            assert data["timestamp"] is not None
            # Should be valid ISO format
            datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)

    def test_save_state_empty_tasks(self):
        """Save state should handle empty task list."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)
            manager.save_state("test-workplan", [])

            with open(state_file) as f:
                data = json.load(f)

            assert data["completed_task_ids"] == []
            assert data["last_task_id"] is None
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)

    def test_save_state_overwrites_existing(self):
        """Save state should overwrite existing state file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)

            # Save first state
            manager.save_state("workplan-1", ["task-1"])

            # Save second state (should overwrite)
            manager.save_state("workplan-2", ["task-2", "task-3"])

            with open(state_file) as f:
                data = json.load(f)

            assert data["workplan_id"] == "workplan-2"
            assert data["completed_task_ids"] == ["task-2", "task-3"]
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)


class TestLoadState:
    """Test state loading."""

    def test_load_state_returns_data(self):
        """Load state should return saved state data."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)
            manager.save_state("test-workplan", ["task-1", "task-2"])

            loaded = manager.load_state()

            assert loaded is not None
            assert loaded["workplan_id"] == "test-workplan"
            assert loaded["completed_task_ids"] == ["task-1", "task-2"]
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)

    def test_load_state_no_file_returns_none(self):
        """Load state should return None if state file doesn't exist."""
        manager = StateManager("/tmp/nonexistent_state.json")
        loaded = manager.load_state()
        assert loaded is None

    def test_load_state_invalid_json_returns_none(self):
        """Load state should return None if JSON is invalid."""
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".json", mode="w"
        ) as f:
            state_file = f.name
            f.write("invalid json {{{")

        try:
            manager = StateManager(state_file)
            loaded = manager.load_state()
            assert loaded is None
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)


class TestClearState:
    """Test state clearing."""

    def test_clear_state_removes_file(self):
        """Clear state should delete state file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)
            manager.save_state("test-workplan", ["task-1"])

            assert os.path.exists(state_file)

            manager.clear_state()

            assert not os.path.exists(state_file)
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)

    def test_clear_state_no_file_is_safe(self):
        """Clear state should not error if file doesn't exist."""
        manager = StateManager("/tmp/nonexistent_state.json")
        # Should not raise
        manager.clear_state()


class TestHasState:
    """Test state existence checking."""

    def test_has_state_true_when_exists(self):
        """Has state should return True when state file exists."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)
            manager.save_state("test-workplan", ["task-1"])

            assert manager.has_state() is True
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)

    def test_has_state_false_when_not_exists(self):
        """Has state should return False when state file doesn't exist."""
        manager = StateManager("/tmp/nonexistent_state.json")
        assert manager.has_state() is False


class TestAtomicWrites:
    """Test atomic write operations."""

    def test_atomic_write_creates_temp_file(self):
        """Atomic write should use temporary file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            manager = StateManager(state_file)
            manager.save_state("test-workplan", ["task-1"])

            # State file should exist (temp file renamed)
            assert os.path.exists(state_file)

            # Temp file should not exist
            temp_files = list(Path(tempfile.gettempdir()).glob(f"{Path(state_file).stem}*.tmp"))
            assert len(temp_files) == 0
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)


class TestCrashRecovery:
    """Test crash recovery scenarios."""

    def test_recovery_scenario(self):
        """Test full crash recovery workflow."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
            state_file = f.name

        try:
            # Simulate agent running and saving state
            manager1 = StateManager(state_file)
            manager1.save_state("workplan-abc", ["task-1", "task-2"])

            # Simulate crash and recovery (new manager instance)
            manager2 = StateManager(state_file)
            state = manager2.load_state()

            assert state is not None
            assert state["workplan_id"] == "workplan-abc"
            assert state["completed_task_ids"] == ["task-1", "task-2"]
            assert state["last_task_id"] == "task-2"

            # Continue from where we left off
            # Add task-3 to completed tasks
            manager2.save_state(
                "workplan-abc", ["task-1", "task-2", "task-3"]
            )

            # Verify updated state
            final_state = manager2.load_state()
            assert final_state["completed_task_ids"] == [
                "task-1",
                "task-2",
                "task-3",
            ]
            assert final_state["last_task_id"] == "task-3"

            # Clear state when workplan completes
            manager2.clear_state()
            assert not manager2.has_state()
        finally:
            if os.path.exists(state_file):
                os.unlink(state_file)
