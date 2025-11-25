"""Tests for TDD workflow orchestrator."""
import pytest
from unittest.mock import Mock, MagicMock, call
from pathlib import Path

from src.agent.tdd_workflow import TDDOrchestrator, TDDPhase


class TestTDDOrchestratorInit:
    """Tests for TDDOrchestrator initialization."""

    def test_init_creates_orchestrator(self, tmp_path):
        """Test creating a TDDOrchestrator instance."""
        mock_runner = Mock()

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)

        assert orchestrator.project_directory == str(tmp_path)
        assert orchestrator.test_runner == mock_runner
        assert orchestrator.current_phase == TDDPhase.RED

    def test_init_expands_tilde(self):
        """Test that ~ in path is expanded."""
        mock_runner = Mock()

        orchestrator = TDDOrchestrator("~/test", mock_runner)

        assert "~" not in orchestrator.project_directory


class TestVerifyRedPhase:
    """Tests for verify_red_phase method."""

    def test_verify_red_phase_with_failing_tests(self, tmp_path):
        """Test verifying red phase with failing tests."""
        mock_runner = Mock()
        mock_runner.run_tests.return_value = {
            "success": False,
            "failed": 2,
            "errors": ["test_foo failed", "test_bar failed"],
            "output": "FAILED tests/test.py"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        is_failing, message = orchestrator.verify_red_phase("tests/test.py")

        assert is_failing is True
        assert "fail" in message.lower() or "error" in message.lower()
        mock_runner.run_tests.assert_called_once()

    def test_verify_red_phase_with_passing_tests(self, tmp_path):
        """Test verifying red phase when tests unexpectedly pass."""
        mock_runner = Mock()
        mock_runner.run_tests.return_value = {
            "success": True,
            "passed": 5,
            "failed": 0,
            "errors": [],
            "output": "All tests passed"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        is_failing, message = orchestrator.verify_red_phase("tests/test.py")

        # Tests should fail in red phase
        assert is_failing is False
        assert "pass" in message.lower() or "should fail" in message.lower()

    def test_verify_red_phase_logs_transition(self, tmp_path, caplog):
        """Test that red phase verification is logged."""
        import logging
        caplog.set_level(logging.INFO)

        mock_runner = Mock()
        mock_runner.run_tests.return_value = {
            "success": False,
            "failed": 1,
            "errors": ["error"],
            "output": "FAILED"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        orchestrator.verify_red_phase("tests/test.py")

        # Should log phase information
        assert any("red" in record.message.lower() for record in caplog.records)


class TestVerifyGreenPhase:
    """Tests for verify_green_phase method."""

    def test_verify_green_phase_with_passing_tests(self, tmp_path):
        """Test verifying green phase with passing tests."""
        mock_runner = Mock()
        mock_runner.run_tests.return_value = {
            "success": True,
            "passed": 5,
            "failed": 0,
            "errors": [],
            "output": "All tests passed"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        is_passing, message = orchestrator.verify_green_phase("tests/test.py")

        assert is_passing is True
        assert "pass" in message.lower() or "success" in message.lower()

    def test_verify_green_phase_with_failing_tests(self, tmp_path):
        """Test verifying green phase when tests still fail."""
        mock_runner = Mock()
        mock_runner.run_tests.return_value = {
            "success": False,
            "failed": 2,
            "errors": ["error1", "error2"],
            "output": "FAILED"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        is_passing, message = orchestrator.verify_green_phase("tests/test.py")

        assert is_passing is False
        assert "fail" in message.lower() or "error" in message.lower()

    def test_verify_green_phase_updates_phase(self, tmp_path):
        """Test that successful green verification updates phase."""
        mock_runner = Mock()
        mock_runner.run_tests.return_value = {
            "success": True,
            "passed": 5,
            "failed": 0,
            "errors": [],
            "output": "passed"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        orchestrator.verify_green_phase("tests/test.py")

        assert orchestrator.current_phase == TDDPhase.GREEN


class TestRunFullCycle:
    """Tests for run_full_cycle method."""

    def test_run_full_cycle_success(self, tmp_path):
        """Test running a complete TDD cycle successfully."""
        mock_runner = Mock()

        # First call (red phase): tests fail
        # Second call (green phase): tests pass
        mock_runner.run_tests.side_effect = [
            {"success": False, "failed": 1, "errors": ["error"], "output": "FAILED"},
            {"success": True, "passed": 1, "failed": 0, "errors": [], "output": "PASSED"}
        ]

        implementation_called = False

        def mock_implementation():
            nonlocal implementation_called
            implementation_called = True

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        result = orchestrator.run_full_cycle("tests/test.py", mock_implementation)

        assert result["success"] is True
        assert implementation_called is True
        assert orchestrator.current_phase == TDDPhase.COMPLETE

    def test_run_full_cycle_red_phase_fails(self, tmp_path):
        """Test cycle when red phase verification fails (tests already pass)."""
        mock_runner = Mock()
        mock_runner.run_tests.return_value = {
            "success": True,
            "passed": 1,
            "failed": 0,
            "errors": [],
            "output": "PASSED"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        result = orchestrator.run_full_cycle("tests/test.py", lambda: None)

        assert result["success"] is False
        assert "red" in result["phase"].lower()
        # Implementation should not be called if red phase fails
        assert orchestrator.current_phase == TDDPhase.RED

    def test_run_full_cycle_green_phase_fails(self, tmp_path):
        """Test cycle when green phase verification fails (tests still fail)."""
        mock_runner = Mock()

        # Both calls return failures
        mock_runner.run_tests.return_value = {
            "success": False,
            "failed": 1,
            "errors": ["error"],
            "output": "FAILED"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        result = orchestrator.run_full_cycle("tests/test.py", lambda: None)

        assert result["success"] is False
        assert "green" in result["phase"].lower()

    def test_run_full_cycle_logs_phases(self, tmp_path, caplog):
        """Test that phase transitions are logged."""
        import logging
        caplog.set_level(logging.INFO)

        mock_runner = Mock()
        mock_runner.run_tests.side_effect = [
            {"success": False, "failed": 1, "errors": ["error"], "output": "FAILED"},
            {"success": True, "passed": 1, "failed": 0, "errors": [], "output": "PASSED"}
        ]

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        orchestrator.run_full_cycle("tests/test.py", lambda: None)

        # Should log red and green phases
        messages = [record.message.lower() for record in caplog.records]
        assert any("red" in msg for msg in messages)
        assert any("green" in msg for msg in messages)

    def test_run_full_cycle_returns_summary(self, tmp_path):
        """Test that run_full_cycle returns detailed summary."""
        mock_runner = Mock()
        mock_runner.run_tests.side_effect = [
            {"success": False, "failed": 1, "errors": ["error"], "output": "FAILED"},
            {"success": True, "passed": 1, "failed": 0, "errors": [], "output": "PASSED"}
        ]

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        result = orchestrator.run_full_cycle("tests/test.py", lambda: None)

        assert "success" in result
        assert "phase" in result
        assert "message" in result

    def test_run_full_cycle_calls_implementation_once(self, tmp_path):
        """Test that implementation callback is called exactly once."""
        mock_runner = Mock()
        mock_runner.run_tests.side_effect = [
            {"success": False, "failed": 1, "errors": ["error"], "output": "FAILED"},
            {"success": True, "passed": 1, "failed": 0, "errors": [], "output": "PASSED"}
        ]

        call_count = 0

        def mock_implementation():
            nonlocal call_count
            call_count += 1

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        orchestrator.run_full_cycle("tests/test.py", mock_implementation)

        assert call_count == 1


class TestPhaseTracking:
    """Tests for phase tracking."""

    def test_phase_starts_at_red(self, tmp_path):
        """Test that initial phase is RED."""
        mock_runner = Mock()

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)

        assert orchestrator.current_phase == TDDPhase.RED

    def test_phase_transitions_to_green(self, tmp_path):
        """Test phase transition from RED to GREEN."""
        mock_runner = Mock()
        mock_runner.run_tests.return_value = {
            "success": True,
            "passed": 1,
            "failed": 0,
            "errors": [],
            "output": "PASSED"
        }

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        orchestrator.verify_green_phase("tests/test.py")

        assert orchestrator.current_phase == TDDPhase.GREEN

    def test_phase_transitions_to_complete(self, tmp_path):
        """Test phase transition to COMPLETE after full cycle."""
        mock_runner = Mock()
        mock_runner.run_tests.side_effect = [
            {"success": False, "failed": 1, "errors": ["error"], "output": "FAILED"},
            {"success": True, "passed": 1, "failed": 0, "errors": [], "output": "PASSED"}
        ]

        orchestrator = TDDOrchestrator(str(tmp_path), mock_runner)
        orchestrator.run_full_cycle("tests/test.py", lambda: None)

        assert orchestrator.current_phase == TDDPhase.COMPLETE
