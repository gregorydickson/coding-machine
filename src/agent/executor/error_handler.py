"""Error handling and retry logic for task execution.

This module implements error categorization, retry logic, and workplan halting
after maximum attempts.
"""
from enum import Enum
from typing import Optional
from src.agent.models import Task
from src.agent.logger import get_logger


logger = get_logger(__name__)


class ErrorCategory(Enum):
    """Categories of errors that can occur during task execution."""

    SYNTAX_ERROR = "syntax"
    RUNTIME_ERROR = "runtime"
    TEST_FAILURE = "test"
    TIMEOUT = "timeout"
    API_ERROR = "api"
    UNKNOWN = "unknown"


class WorkplanHaltError(Exception):
    """Raised when task fails after max attempts and workplan should halt."""

    pass


class ErrorHandler:
    """Handles errors during task execution with retry logic and analysis."""

    def __init__(self, max_attempts: int = 3, claude_client=None):
        """Initialize error handler.

        Args:
            max_attempts: Maximum number of retry attempts
            claude_client: Claude API client for error analysis
        """
        self.max_attempts = max_attempts
        self.claude_client = claude_client

    def categorize_error(self, error_output: str) -> ErrorCategory:
        """Categorize error based on output.

        Args:
            error_output: Error message or stack trace

        Returns:
            ErrorCategory enum value
        """
        error_lower = error_output.lower()

        if "syntaxerror" in error_lower or "indentationerror" in error_lower:
            return ErrorCategory.SYNTAX_ERROR
        elif "timeout" in error_lower or "timed out" in error_lower:
            return ErrorCategory.TIMEOUT
        elif "api" in error_lower or "rate limit" in error_lower:
            return ErrorCategory.API_ERROR
        elif "failed" in error_lower or "error" in error_lower:
            # Check if test failure
            if "test" in error_lower or "assert" in error_lower:
                return ErrorCategory.TEST_FAILURE
            else:
                return ErrorCategory.RUNTIME_ERROR
        else:
            return ErrorCategory.UNKNOWN

    def should_retry(self, task: Task, error: str, attempt: int = 1) -> tuple[bool, str]:
        """Determine if task should be retried.

        Args:
            task: Task that failed
            error: Error message
            attempt: Current attempt number

        Returns:
            Tuple of (should_retry, reason)
        """
        if attempt >= self.max_attempts:
            return False, f"Max attempts ({self.max_attempts}) reached"

        category = self.categorize_error(error)

        # Don't retry API errors - they need manual intervention
        if category == ErrorCategory.API_ERROR:
            return False, "API error requires manual intervention"

        # Retry other error types
        return True, f"Retrying {category.value} error (attempt {attempt + 1}/{self.max_attempts})"

    def analyze_error_with_claude(
        self, error: str, code: str, attempt: int
    ) -> str:
        """Use Claude to analyze error and suggest fix.

        Args:
            error: Error message
            code: Code that produced the error
            attempt: Current attempt number

        Returns:
            Analysis and suggested fix from Claude
        """
        if not self.claude_client:
            return "Claude client not available for error analysis"

        # Import here to avoid circular dependency
        from src.agent.claude.prompts import get_error_analysis_prompt

        prompt = get_error_analysis_prompt(error, code, attempt)

        try:
            response = self.claude_client.send_message(
                messages=[{"role": "user", "content": prompt}],
                system="You are an expert debugger helping fix code errors.",
                max_tokens=2048,
            )
            return response["content"]
        except Exception as e:
            logger.error(f"Claude error analysis failed: {e}")
            return f"Error analysis failed: {e}"

    def get_retry_prompt(
        self, task: Task, error_history: list[dict]
    ) -> str:
        """Generate retry prompt with error history context.

        Args:
            task: Task being retried
            error_history: List of previous error attempts

        Returns:
            Prompt for retry attempt
        """
        history_text = "\n\n".join(
            f"Attempt {h['attempt']}: {h['error']}\nAnalysis: {h.get('analysis', 'N/A')}"
            for h in error_history
        )

        return f"""Task: {task.description}

Previous attempts failed:
{history_text}

Please analyze what went wrong in previous attempts and provide a corrected implementation that addresses all the issues."""

    def handle_permanent_failure(
        self, task: Task, error_history: list[dict]
    ) -> None:
        """Handle permanent task failure and signal workplan halt.

        Args:
            task: Task that failed permanently
            error_history: History of all error attempts

        Raises:
            WorkplanHaltError: Always raised to halt workplan
        """
        logger.error(f"Task {task.id} failed permanently after {len(error_history)} attempts")
        logger.error(f"Task description: {task.description}")

        # Log detailed error history
        for i, error in enumerate(error_history, 1):
            logger.error(f"  Attempt {i}: {error['error']}")
            if "analysis" in error:
                logger.error(f"    Analysis: {error['analysis']}")

        # Raise error to halt workplan
        error_summary = f"Task {task.id} failed after {len(error_history)} attempts. " f"Last error: {error_history[-1]['error']}"

        raise WorkplanHaltError(error_summary)
