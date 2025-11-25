"""Tests for error handler."""
import pytest
from unittest.mock import Mock
from src.agent.executor.error_handler import (
    ErrorHandler,
    ErrorCategory,
    WorkplanHaltError,
)
from src.agent.models import Task


def test_categorize_syntax_error():
    """Should categorize syntax errors."""
    handler = ErrorHandler()
    result = handler.categorize_error("SyntaxError: invalid syntax")
    assert result == ErrorCategory.SYNTAX_ERROR


def test_categorize_test_failure():
    """Should categorize test failures."""
    handler = ErrorHandler()
    result = handler.categorize_error("AssertionError: test failed")
    assert result == ErrorCategory.TEST_FAILURE


def test_categorize_timeout():
    """Should categorize timeouts."""
    handler = ErrorHandler()
    result = handler.categorize_error("Command timed out after 30s")
    assert result == ErrorCategory.TIMEOUT


def test_categorize_api_error():
    """Should categorize API errors."""
    handler = ErrorHandler()
    result = handler.categorize_error("API rate limit exceeded")
    assert result == ErrorCategory.API_ERROR


def test_should_retry_within_limit():
    """Should allow retry within max attempts."""
    handler = ErrorHandler(max_attempts=3)
    task = Task(id="test", description="test", files=[], acceptance=[])

    should_retry, reason = handler.should_retry(task, "Error", attempt=1)

    assert should_retry is True
    assert "attempt 2/3" in reason.lower()


def test_should_not_retry_after_max_attempts():
    """Should not retry after max attempts."""
    handler = ErrorHandler(max_attempts=3)
    task = Task(id="test", description="test", files=[], acceptance=[])

    should_retry, reason = handler.should_retry(task, "Error", attempt=3)

    assert should_retry is False
    assert "max attempts" in reason.lower()


def test_should_not_retry_api_errors():
    """Should not retry API errors."""
    handler = ErrorHandler(max_attempts=3)
    task = Task(id="test", description="test", files=[], acceptance=[])

    should_retry, reason = handler.should_retry(
        task, "API rate limit exceeded", attempt=1
    )

    assert should_retry is False
    assert "api" in reason.lower()


def test_analyze_error_with_claude():
    """Should use Claude for error analysis."""
    claude_client = Mock()
    claude_client.send_message.return_value = {
        "content": "The error is caused by..."
    }

    handler = ErrorHandler(claude_client=claude_client)
    analysis = handler.analyze_error_with_claude("SyntaxError", "code", 1)

    assert "error is caused by" in analysis.lower()
    assert claude_client.send_message.called


def test_handle_permanent_failure_raises():
    """Should raise WorkplanHaltError on permanent failure."""
    handler = ErrorHandler()
    task = Task(id="test", description="test", files=[], acceptance=[])
    error_history = [
        {"attempt": 1, "error": "Error 1"},
        {"attempt": 2, "error": "Error 2"},
        {"attempt": 3, "error": "Error 3"},
    ]

    with pytest.raises(WorkplanHaltError) as exc_info:
        handler.handle_permanent_failure(task, error_history)

    assert "failed after 3 attempts" in str(exc_info.value).lower()


def test_get_retry_prompt_includes_history():
    """Should include error history in retry prompt."""
    handler = ErrorHandler()
    task = Task(id="test", description="Fix bug", files=[], acceptance=[])
    error_history = [
        {"attempt": 1, "error": "SyntaxError", "analysis": "Missing colon"},
    ]

    prompt = handler.get_retry_prompt(task, error_history)

    assert "Fix bug" in prompt
    assert "SyntaxError" in prompt
    assert "Missing colon" in prompt
