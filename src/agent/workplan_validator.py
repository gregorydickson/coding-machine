"""Workplan validator module.

This module provides comprehensive validation of workplan structure,
including task IDs, dependencies, circular dependency detection, and
acceptance criteria validation.
"""
from typing import Any
from collections import defaultdict
from pydantic import BaseModel
from src.agent.models import Workplan, Task
from src.agent.logger import get_logger


logger = get_logger("workplan_validator")


class ValidationResult(BaseModel):
    """Result of workplan validation.

    Attributes:
        valid: True if workplan passes all validations
        errors: List of error messages (validation failures)
        warnings: List of warning messages (potential issues)
    """

    valid: bool
    errors: list[str]
    warnings: list[str] = []


class WorkplanValidator:
    """Validates workplan structure and task dependencies.

    Performs comprehensive validation:
    - Unique task IDs
    - Valid task dependencies (all referenced tasks exist)
    - No circular dependencies
    - Valid acceptance criteria format
    """

    # Valid acceptance criterion types
    VALID_CRITERION_TYPES = {
        "file_exists",
        "tests_pass",
        "command_succeeds",
        "content_contains"
    }

    def validate(self, workplan: Workplan) -> ValidationResult:
        """Run all validations on a workplan.

        Args:
            workplan: Workplan to validate

        Returns:
            ValidationResult with valid flag and any errors/warnings
        """
        all_errors = []
        all_warnings = []

        logger.info(f"Validating workplan: {workplan.id}")

        # Run all validation methods
        all_errors.extend(self.validate_task_ids(workplan.tasks))
        all_errors.extend(self.validate_dependencies(workplan.tasks))
        all_errors.extend(self.validate_no_cycles(workplan.tasks))
        all_errors.extend(self.validate_acceptance_criteria(workplan.tasks))

        # Determine if validation passed
        valid = len(all_errors) == 0

        if valid:
            logger.info(f"Workplan {workplan.id} validation passed")
        else:
            logger.warning(
                f"Workplan {workplan.id} validation failed with {len(all_errors)} errors"
            )

        return ValidationResult(
            valid=valid,
            errors=all_errors,
            warnings=all_warnings
        )

    def validate_task_ids(self, tasks: list[Task]) -> list[str]:
        """Check for duplicate task IDs.

        Args:
            tasks: List of tasks to validate

        Returns:
            List of error messages (empty if validation passes)
        """
        errors = []
        seen_ids = set()
        duplicate_ids = set()

        for task in tasks:
            if task.id in seen_ids:
                duplicate_ids.add(task.id)
            seen_ids.add(task.id)

        for task_id in duplicate_ids:
            errors.append(f"Duplicate task ID: {task_id}")
            logger.error(f"Duplicate task ID found: {task_id}")

        return errors

    def validate_dependencies(self, tasks: list[Task]) -> list[str]:
        """Check that all task dependencies reference valid task IDs.

        Args:
            tasks: List of tasks to validate

        Returns:
            List of error messages (empty if validation passes)
        """
        errors = []

        # Build set of valid task IDs
        valid_ids = {task.id for task in tasks}

        # Check each task's dependencies
        for task in tasks:
            for dep_id in task.dependencies:
                if dep_id not in valid_ids:
                    error_msg = f"Task '{task.id}' has missing dependency: '{dep_id}'"
                    errors.append(error_msg)
                    logger.error(error_msg)

        return errors

    def validate_no_cycles(self, tasks: list[Task]) -> list[str]:
        """Detect circular dependencies in task graph.

        Uses depth-first search to detect cycles.

        Args:
            tasks: List of tasks to validate

        Returns:
            List of error messages (empty if validation passes)
        """
        errors = []

        # Build dependency graph
        graph = {task.id: task.dependencies for task in tasks}

        # Track visited nodes and current path
        visited = set()
        rec_stack = set()

        def has_cycle(node: str, path: list[str]) -> bool:
            """DFS to detect cycles."""
            visited.add(node)
            rec_stack.add(node)
            path.append(node)

            # Check all dependencies
            for neighbor in graph.get(node, []):
                if neighbor not in visited:
                    if has_cycle(neighbor, path):
                        return True
                elif neighbor in rec_stack:
                    # Found cycle
                    cycle_start = path.index(neighbor)
                    cycle = path[cycle_start:] + [neighbor]
                    error_msg = f"Circular dependency detected: {' -> '.join(cycle)}"
                    errors.append(error_msg)
                    logger.error(error_msg)
                    return True

            path.pop()
            rec_stack.remove(node)
            return False

        # Check each task for cycles
        for task_id in graph:
            if task_id not in visited:
                has_cycle(task_id, [])

        return errors

    def validate_acceptance_criteria(self, tasks: list[Task]) -> list[str]:
        """Validate acceptance criteria format.

        Checks that each criterion has:
        - A 'type' field
        - The type is one of the valid types

        Args:
            tasks: List of tasks to validate

        Returns:
            List of error messages (empty if validation passes)
        """
        errors = []

        for task in tasks:
            for i, criterion in enumerate(task.acceptance):
                # Check if criterion is a dict
                if not isinstance(criterion, dict):
                    error_msg = (
                        f"Task '{task.id}' acceptance criterion {i} is not a dict: "
                        f"{type(criterion)}"
                    )
                    errors.append(error_msg)
                    logger.error(error_msg)
                    continue

                # Check for 'type' field
                if 'type' not in criterion:
                    error_msg = (
                        f"Task '{task.id}' acceptance criterion {i} missing 'type' field"
                    )
                    errors.append(error_msg)
                    logger.error(error_msg)
                    continue

                # Check if type is valid
                criterion_type = criterion['type']
                if criterion_type not in self.VALID_CRITERION_TYPES:
                    error_msg = (
                        f"Task '{task.id}' has invalid acceptance criterion type: "
                        f"'{criterion_type}'. "
                        f"Valid types: {', '.join(sorted(self.VALID_CRITERION_TYPES))}"
                    )
                    errors.append(error_msg)
                    logger.error(error_msg)

        return errors
