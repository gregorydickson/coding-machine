"""Acceptance criteria validator for structured YAML/JSON criteria.

This module validates task completion against structured acceptance criteria
including file existence, test passing, command success, and content checks.
"""
from dataclasses import dataclass
from typing import Any, Optional
import re
from pathlib import Path
from src.agent.tools.command import execute_command
from src.agent.tools.test_runner import run_tests
from src.agent.tools import file_ops
from src.agent.models import Task
from src.agent.logger import get_logger


logger = get_logger(__name__)


@dataclass
class Criterion:
    """Parsed acceptance criterion.

    Attributes:
        type: Criterion type (file_exists, tests_pass, command_succeeds, content_contains)
        data: Criterion-specific data (paths, command, pattern, etc.)
    """

    type: str
    data: dict[str, Any]


@dataclass
class ValidationResult:
    """Result of validating a single criterion.

    Attributes:
        criterion_type: Type of criterion validated
        passed: Whether validation passed
        message: Human-readable result message
    """

    criterion_type: str
    passed: bool
    message: str


@dataclass
class AcceptanceResult:
    """Overall acceptance validation result.

    Attributes:
        passed: Whether all criteria passed
        total: Total number of criteria
        results: Individual validation results
    """

    passed: bool
    total: int
    results: list[ValidationResult]


class AcceptanceValidator:
    """Validates task completion against structured acceptance criteria."""

    def __init__(self, file_ops_module, command_executor, test_runner):
        """Initialize acceptance validator.

        Args:
            file_ops_module: File operations module
            command_executor: Command execution module
            test_runner: Test runner module
        """
        self.file_ops = file_ops_module
        self.command_executor = command_executor
        self.test_runner = test_runner

    def parse_criteria(self, acceptance: list[dict]) -> list[Criterion]:
        """Parse structured acceptance criteria.

        Args:
            acceptance: List of criterion dictionaries from YAML/JSON

        Returns:
            List of parsed Criterion objects
        """
        criteria = []
        for criterion_dict in acceptance:
            if "type" not in criterion_dict:
                logger.warning(f"Criterion missing 'type' field: {criterion_dict}")
                continue

            criterion = Criterion(
                type=criterion_dict["type"], data=criterion_dict
            )
            criteria.append(criterion)

        return criteria

    def validate_criterion(
        self, criterion: Criterion, project_directory: str
    ) -> ValidationResult:
        """Validate a single criterion.

        Args:
            criterion: Criterion to validate
            project_directory: Project base directory

        Returns:
            ValidationResult with pass/fail and message
        """
        criterion_type = criterion.type

        try:
            if criterion_type == "file_exists":
                return self._validate_file_exists(criterion, project_directory)
            elif criterion_type == "tests_pass":
                return self._validate_tests_pass(criterion, project_directory)
            elif criterion_type == "command_succeeds":
                return self._validate_command_succeeds(
                    criterion, project_directory
                )
            elif criterion_type == "content_contains":
                return self._validate_content_contains(
                    criterion, project_directory
                )
            else:
                return ValidationResult(
                    criterion_type=criterion_type,
                    passed=False,
                    message=f"Unknown criterion type: {criterion_type}",
                )

        except Exception as e:
            logger.error(f"Criterion validation error: {e}")
            return ValidationResult(
                criterion_type=criterion_type,
                passed=False,
                message=f"Validation error: {e}",
            )

    def validate_all(
        self, task: Task, project_directory: str
    ) -> AcceptanceResult:
        """Validate all acceptance criteria for a task.

        Args:
            task: Task with acceptance criteria
            project_directory: Project base directory

        Returns:
            AcceptanceResult with overall pass/fail and individual results
        """
        if not task.acceptance:
            logger.info("No acceptance criteria defined, considering passed")
            return AcceptanceResult(passed=True, total=0, results=[])

        criteria = self.parse_criteria(task.acceptance)
        results = []

        for criterion in criteria:
            result = self.validate_criterion(criterion, project_directory)
            results.append(result)
            logger.info(
                f"Criterion {criterion.type}: {'PASS' if result.passed else 'FAIL'} - {result.message}"
            )

        all_passed = all(r.passed for r in results)

        return AcceptanceResult(
            passed=all_passed, total=len(results), results=results
        )

    def _validate_file_exists(
        self, criterion: Criterion, project_directory: str
    ) -> ValidationResult:
        """Validate file_exists criterion.

        Args:
            criterion: Criterion with paths list
            project_directory: Project base directory

        Returns:
            ValidationResult
        """
        paths = criterion.data.get("paths", [])
        if not paths:
            # Check single path field
            paths = [criterion.data.get("path", "")]

        base_path = Path(project_directory)
        missing_files = []

        for file_path in paths:
            full_path = base_path / file_path
            if not full_path.exists():
                missing_files.append(file_path)

        if missing_files:
            return ValidationResult(
                criterion_type="file_exists",
                passed=False,
                message=f"Missing files: {', '.join(missing_files)}",
            )
        else:
            return ValidationResult(
                criterion_type="file_exists",
                passed=True,
                message=f"All {len(paths)} file(s) exist",
            )

    def _validate_tests_pass(
        self, criterion: Criterion, project_directory: str
    ) -> ValidationResult:
        """Validate tests_pass criterion.

        Args:
            criterion: Criterion with optional test path
            project_directory: Project base directory

        Returns:
            ValidationResult
        """
        test_path = criterion.data.get("path", None)

        result = run_tests(directory=project_directory, test_path=test_path)

        if result["success"]:
            return ValidationResult(
                criterion_type="tests_pass",
                passed=True,
                message=f"All tests passed ({result.get('tests_passed', 0)} tests)",
            )
        else:
            return ValidationResult(
                criterion_type="tests_pass",
                passed=False,
                message=f"Tests failed: {result.get('error', 'Unknown error')}",
            )

    def _validate_command_succeeds(
        self, criterion: Criterion, project_directory: str
    ) -> ValidationResult:
        """Validate command_succeeds criterion.

        Args:
            criterion: Criterion with command string
            project_directory: Project base directory

        Returns:
            ValidationResult
        """
        command = criterion.data.get("command", "")
        if not command:
            return ValidationResult(
                criterion_type="command_succeeds",
                passed=False,
                message="No command specified",
            )

        result = execute_command(command, cwd=project_directory, timeout=60)

        if result["exit_code"] == 0:
            return ValidationResult(
                criterion_type="command_succeeds",
                passed=True,
                message=f"Command succeeded: {command}",
            )
        else:
            return ValidationResult(
                criterion_type="command_succeeds",
                passed=False,
                message=f"Command failed with exit code {result['exit_code']}: {command}",
            )

    def _validate_content_contains(
        self, criterion: Criterion, project_directory: str
    ) -> ValidationResult:
        """Validate content_contains criterion.

        Args:
            criterion: Criterion with path and pattern
            project_directory: Project base directory

        Returns:
            ValidationResult
        """
        file_path = criterion.data.get("path", "")
        pattern = criterion.data.get("pattern", "")

        if not file_path or not pattern:
            return ValidationResult(
                criterion_type="content_contains",
                passed=False,
                message="Missing path or pattern",
            )

        full_path = Path(project_directory) / file_path

        if not full_path.exists():
            return ValidationResult(
                criterion_type="content_contains",
                passed=False,
                message=f"File not found: {file_path}",
            )

        try:
            content = file_ops.read_file(str(full_path))

            if re.search(pattern, content):
                return ValidationResult(
                    criterion_type="content_contains",
                    passed=True,
                    message=f"Pattern found in {file_path}",
                )
            else:
                return ValidationResult(
                    criterion_type="content_contains",
                    passed=False,
                    message=f"Pattern not found in {file_path}",
                )

        except Exception as e:
            return ValidationResult(
                criterion_type="content_contains",
                passed=False,
                message=f"Error reading file: {e}",
            )
