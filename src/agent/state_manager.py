"""
State persistence manager for autonomous coding agent.

Provides minimal state persistence for crash recovery, tracking workplan
progress and completed tasks.
"""

import json
import logging
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class StateManager:
    """Manages agent execution state for crash recovery.

    Persists minimal state to disk:
    - Current workplan ID
    - List of completed task IDs
    - Execution timestamp
    - Last completed task ID

    Uses atomic writes to prevent corruption.
    """

    def __init__(self, state_file: str = ".agent_state.json") -> None:
        """Initialize state manager.

        Args:
            state_file: Path to state file (default: .agent_state.json)
        """
        self.state_file = state_file

    def save_state(
        self,
        workplan_id: str,
        completed_task_ids: List[str],
        timestamp: Optional[str] = None,
    ) -> None:
        """Persist state to disk using atomic write.

        Args:
            workplan_id: Current workplan identifier
            completed_task_ids: List of completed task IDs
            timestamp: ISO timestamp (auto-generated if None)
        """
        # Generate timestamp if not provided
        if timestamp is None:
            timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

        # Determine last completed task
        last_task_id = completed_task_ids[-1] if completed_task_ids else None

        # Build state object
        state = {
            "workplan_id": workplan_id,
            "completed_task_ids": completed_task_ids,
            "timestamp": timestamp,
            "last_task_id": last_task_id,
        }

        # Atomic write: write to temp file, then rename
        try:
            # Create temp file in same directory as state file
            state_dir = os.path.dirname(self.state_file) or "."
            state_name = Path(self.state_file).stem

            with tempfile.NamedTemporaryFile(
                mode="w",
                dir=state_dir,
                prefix=state_name,
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                json.dump(state, tmp_file, indent=2)
                tmp_path = tmp_file.name

            # Atomic rename
            os.replace(tmp_path, self.state_file)

            logger.info(
                f"Saved state: workplan={workplan_id}, "
                f"completed_tasks={len(completed_task_ids)}"
            )

        except Exception as e:
            logger.error(f"Failed to save state: {e}")
            # Clean up temp file if it exists
            if "tmp_path" in locals() and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except:
                    pass
            raise

    def load_state(self) -> Optional[Dict]:
        """Load state from disk.

        Returns:
            Dictionary with state data, or None if no state exists or invalid
        """
        if not os.path.exists(self.state_file):
            logger.debug("No state file found")
            return None

        try:
            with open(self.state_file, "r") as f:
                state = json.load(f)

            logger.info(
                f"Loaded state: workplan={state.get('workplan_id')}, "
                f"completed_tasks={len(state.get('completed_task_ids', []))}"
            )
            return state

        except json.JSONDecodeError as e:
            logger.warning(f"Invalid JSON in state file: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to load state: {e}")
            return None

    def clear_state(self) -> None:
        """Delete state file.

        Safe to call even if file doesn't exist.
        """
        if not os.path.exists(self.state_file):
            return

        try:
            os.unlink(self.state_file)
            logger.info("Cleared state file")
        except Exception as e:
            logger.error(f"Failed to clear state: {e}")
            raise

    def has_state(self) -> bool:
        """Check if state file exists.

        Returns:
            True if state file exists, False otherwise
        """
        return os.path.exists(self.state_file)
