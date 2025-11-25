"""TDD workflow orchestrator for managing Red-Green-Refactor cycles."""
from enum import Enum
from pathlib import Path
from typing import Tuple, Dict, Callable

from src.agent.logger import get_logger
from src.agent.tools.test_runner import run_tests

logger = get_logger("tdd_workflow")


class TDDPhase(Enum):
    """TDD workflow phases."""
    RED = "red"
    GREEN = "green"
    REFACTOR = "refactor"
    COMPLETE = "complete"


class TDDOrchestrator:
    """
    Orchestrates the TDD workflow (Red-Green-Refactor cycle).

    Manages phase transitions and ensures proper test-driven development
    discipline by validating test failures before implementation and
    test successes after implementation.
    """

    def __init__(self, project_directory: str, test_runner):
        """
        Initialize TDD orchestrator.

        Args:
            project_directory: Path to project directory
            test_runner: Test runner instance (must have run_tests method)
        """
        self.project_directory = str(Path(project_directory).expanduser().resolve())
        self.test_runner = test_runner
        self.current_phase = TDDPhase.RED

        logger.info(f"TDDOrchestrator initialized for {self.project_directory}")

    def verify_red_phase(self, test_path: str) -> Tuple[bool, str]:
        """
        Verify RED phase - ensure tests are failing.

        This enforces TDD discipline by confirming tests fail before
        implementation begins.

        Args:
            test_path: Path to test file or directory

        Returns:
            Tuple of (is_failing, message):
                - is_failing: True if tests are failing (as expected in RED phase)
                - message: Descriptive message about test state
        """
        logger.info(f"Verifying RED phase for {test_path}")

        result = self.test_runner.run_tests(self.project_directory, test_path)

        if result["success"]:
            # Tests pass - this is NOT the expected state for RED phase
            message = (
                f"RED phase verification failed: Tests are already passing. "
                f"In TDD, tests should fail before implementation. "
                f"({result['passed']} passed)"
            )
            logger.warning(message)
            return False, message
        else:
            # Tests fail - this is the expected state for RED phase
            num_errors = len(result["errors"])
            message = (
                f"RED phase verified: Tests are failing as expected. "
                f"({result['failed']} failed, {num_errors} errors)"
            )
            logger.info(message)

            # Include first error for context
            if result["errors"]:
                message += f"\nFirst error: {result['errors'][0]}"

            return True, message

    def verify_green_phase(self, test_path: str) -> Tuple[bool, str]:
        """
        Verify GREEN phase - ensure tests are passing.

        This confirms that the implementation successfully makes
        the tests pass.

        Args:
            test_path: Path to test file or directory

        Returns:
            Tuple of (is_passing, message):
                - is_passing: True if all tests pass
                - message: Descriptive message about test state
        """
        logger.info(f"Verifying GREEN phase for {test_path}")

        result = self.test_runner.run_tests(self.project_directory, test_path)

        if result["success"]:
            # Tests pass - this is the expected state for GREEN phase
            message = (
                f"GREEN phase verified: All tests passing! "
                f"({result['passed']} passed)"
            )
            logger.info(message)

            # Update phase
            self.current_phase = TDDPhase.GREEN

            return True, message
        else:
            # Tests still failing - implementation incomplete
            num_errors = len(result["errors"])
            message = (
                f"GREEN phase verification failed: Tests still failing. "
                f"({result['failed']} failed, {num_errors} errors)"
            )
            logger.warning(message)

            # Include errors for debugging
            if result["errors"]:
                message += f"\nErrors:\n" + "\n".join(result["errors"][:3])

            return False, message

    def run_full_cycle(
        self,
        test_path: str,
        implementation_callback: Callable
    ) -> Dict:
        """
        Execute a complete Red-Green-Refactor TDD cycle.

        Steps:
        1. RED: Verify tests are failing
        2. Implementation: Execute callback to implement code
        3. GREEN: Verify tests now pass

        Args:
            test_path: Path to test file or directory
            implementation_callback: Function to call for implementation

        Returns:
            Dictionary with:
                - success: True if cycle completed successfully
                - phase: Phase where cycle ended
                - message: Summary message
        """
        logger.info(f"Running full TDD cycle for {test_path}")

        # Step 1: Verify RED phase
        logger.info("Step 1: Verifying RED phase (tests should fail)")
        is_failing, red_message = self.verify_red_phase(test_path)

        if not is_failing:
            return {
                "success": False,
                "phase": "RED",
                "message": red_message
            }

        # Step 2: Execute implementation
        logger.info("Step 2: Executing implementation")
        try:
            implementation_callback()
        except Exception as e:
            error_message = f"Implementation failed with error: {str(e)}"
            logger.error(error_message)
            return {
                "success": False,
                "phase": "IMPLEMENTATION",
                "message": error_message
            }

        # Step 3: Verify GREEN phase
        logger.info("Step 3: Verifying GREEN phase (tests should pass)")
        is_passing, green_message = self.verify_green_phase(test_path)

        if not is_passing:
            return {
                "success": False,
                "phase": "GREEN",
                "message": green_message
            }

        # Success! Complete the cycle
        self.current_phase = TDDPhase.COMPLETE

        success_message = (
            f"TDD cycle completed successfully!\n"
            f"RED: {red_message}\n"
            f"GREEN: {green_message}"
        )

        logger.info(success_message)

        return {
            "success": True,
            "phase": "COMPLETE",
            "message": success_message
        }
