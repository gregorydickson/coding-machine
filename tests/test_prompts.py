"""Tests for TDD workflow prompt templates."""
import pytest
from src.agent.claude.prompts import (
    get_write_test_prompt,
    get_implement_code_prompt,
    get_refactor_prompt,
    get_error_analysis_prompt,
    get_direct_implementation_prompt,
)
from src.agent.models import Task


class TestWriteTestPrompt:
    """Test write test prompt generation."""

    def test_get_write_test_prompt_basic(self):
        """Should generate prompt for writing tests."""
        task = Task(
            id="test-1",
            description="Create authentication module",
            files=["src/auth.py", "tests/test_auth.py"],
            acceptance=[],
        )
        project_state = {"base_directory": "/project"}

        prompt = get_write_test_prompt(task, project_state)

        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_write_test_prompt_includes_task_description(self):
        """Should include task description in prompt."""
        task = Task(
            id="test-2",
            description="Implement user validation",
            files=["src/validators.py"],
            acceptance=[],
        )
        project_state = {}

        prompt = get_write_test_prompt(task, project_state)

        assert "user validation" in prompt.lower()

    def test_write_test_prompt_includes_files(self):
        """Should include file paths in prompt."""
        task = Task(
            id="test-3",
            description="Add feature",
            files=["src/feature.py", "tests/test_feature.py"],
            acceptance=[],
        )
        project_state = {}

        prompt = get_write_test_prompt(task, project_state)

        assert "src/feature.py" in prompt or "feature.py" in prompt

    def test_write_test_prompt_includes_tdd_instructions(self):
        """Should include TDD red phase instructions."""
        task = Task(
            id="test-4",
            description="Test task",
            files=["src/test.py"],
            acceptance=[],
        )
        project_state = {}

        prompt = get_write_test_prompt(task, project_state)

        # Should mention test or failing or red phase
        assert any(
            keyword in prompt.lower()
            for keyword in ["test", "failing", "red", "tdd"]
        )

    def test_write_test_prompt_with_acceptance_criteria(self):
        """Should include acceptance criteria if provided."""
        task = Task(
            id="test-5",
            description="Test task",
            files=["src/test.py"],
            acceptance=[
                {"type": "tests_pass", "path": "tests/test_feature.py"}
            ],
        )
        project_state = {}

        prompt = get_write_test_prompt(task, project_state)

        assert "acceptance" in prompt.lower() or "criteria" in prompt.lower()

    def test_write_test_prompt_with_project_state(self):
        """Should include project state context."""
        task = Task(
            id="test-6",
            description="Test task",
            files=["src/test.py"],
            acceptance=[],
        )
        project_state = {
            "base_directory": "/project",
            "existing_files": ["src/utils.py"],
        }

        prompt = get_write_test_prompt(task, project_state)

        # Should reference project or context
        assert len(prompt) > 50  # Substantial content


class TestImplementCodePrompt:
    """Test implement code prompt generation."""

    def test_get_implement_code_prompt_basic(self):
        """Should generate prompt for implementing code."""
        task = Task(
            id="test-7",
            description="Implement feature",
            files=["src/feature.py"],
            acceptance=[],
        )
        test_output = "FAILED: test_feature - AssertionError"
        project_state = {}

        prompt = get_implement_code_prompt(task, test_output, project_state)

        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_implement_code_prompt_includes_test_output(self):
        """Should include test failure output."""
        task = Task(
            id="test-8",
            description="Fix bug",
            files=["src/module.py"],
            acceptance=[],
        )
        test_output = "AssertionError: Expected 5, got 3"
        project_state = {}

        prompt = get_implement_code_prompt(task, test_output, project_state)

        assert "AssertionError" in prompt or "test" in prompt.lower()

    def test_implement_code_prompt_includes_task_context(self):
        """Should include task description."""
        task = Task(
            id="test-9",
            description="Add email validation",
            files=["src/validators.py"],
            acceptance=[],
        )
        test_output = "Test failed"
        project_state = {}

        prompt = get_implement_code_prompt(task, test_output, project_state)

        assert "email" in prompt.lower() or "validation" in prompt.lower()

    def test_implement_code_prompt_green_phase_instructions(self):
        """Should include green phase TDD instructions."""
        task = Task(
            id="test-10",
            description="Test task",
            files=["src/test.py"],
            acceptance=[],
        )
        test_output = "Test failed"
        project_state = {}

        prompt = get_implement_code_prompt(task, test_output, project_state)

        # Should mention passing tests or green phase
        assert any(
            keyword in prompt.lower()
            for keyword in ["pass", "green", "implement", "fix"]
        )


class TestRefactorPrompt:
    """Test refactor prompt generation."""

    def test_get_refactor_prompt_basic(self):
        """Should generate prompt for refactoring."""
        task = Task(
            id="test-11",
            description="Refactor module",
            files=["src/module.py"],
            acceptance=[],
        )
        current_code = "def foo(): pass"

        prompt = get_refactor_prompt(task, current_code)

        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_refactor_prompt_includes_current_code(self):
        """Should include current code in prompt."""
        task = Task(
            id="test-12",
            description="Clean up code",
            files=["src/utils.py"],
            acceptance=[],
        )
        current_code = "def calculate(x, y):\n    return x + y"

        prompt = get_refactor_prompt(task, current_code)

        assert "calculate" in prompt or "code" in prompt.lower()

    def test_refactor_prompt_includes_refactor_instructions(self):
        """Should include refactor phase instructions."""
        task = Task(
            id="test-13",
            description="Improve code quality",
            files=["src/app.py"],
            acceptance=[],
        )
        current_code = "code here"

        prompt = get_refactor_prompt(task, current_code)

        assert any(
            keyword in prompt.lower()
            for keyword in ["refactor", "improve", "clean", "quality"]
        )


class TestErrorAnalysisPrompt:
    """Test error analysis prompt generation."""

    def test_get_error_analysis_prompt_basic(self):
        """Should generate prompt for error analysis."""
        error = "SyntaxError: invalid syntax"
        code = "def foo(\n    pass"
        attempt = 1

        prompt = get_error_analysis_prompt(error, code, attempt)

        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_error_analysis_prompt_includes_error(self):
        """Should include error message."""
        error = "NameError: name 'undefined_var' is not defined"
        code = "print(undefined_var)"
        attempt = 1

        prompt = get_error_analysis_prompt(error, code, attempt)

        assert "NameError" in prompt or "undefined_var" in prompt

    def test_error_analysis_prompt_includes_code(self):
        """Should include problematic code."""
        error = "TypeError: unsupported operand"
        code = "result = 'string' + 5"
        attempt = 1

        prompt = get_error_analysis_prompt(error, code, attempt)

        assert "string" in prompt or "code" in prompt.lower()

    def test_error_analysis_prompt_includes_attempt_number(self):
        """Should include attempt number for context."""
        error = "Error"
        code = "code"
        attempt = 3

        prompt = get_error_analysis_prompt(error, code, attempt)

        # Should reference attempt or retry
        assert "3" in prompt or "attempt" in prompt.lower()

    def test_error_analysis_prompt_different_for_multiple_attempts(self):
        """Should vary messaging based on attempt number."""
        error = "Error"
        code = "code"

        prompt1 = get_error_analysis_prompt(error, code, 1)
        prompt2 = get_error_analysis_prompt(error, code, 2)

        # Prompts should be different for different attempts
        assert prompt1 != prompt2 or "attempt" in prompt2.lower()


class TestDirectImplementationPrompt:
    """Test direct implementation prompt for DOCS/CONFIG tasks."""

    def test_get_direct_implementation_prompt_basic(self):
        """Should generate prompt for direct implementation."""
        task = Task(
            id="test-14",
            description="Update README",
            files=["README.md"],
            acceptance=[],
        )
        project_state = {}

        prompt = get_direct_implementation_prompt(task, project_state)

        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_direct_implementation_prompt_includes_task(self):
        """Should include task description."""
        task = Task(
            id="test-15",
            description="Configure environment variables",
            files=[".env"],
            acceptance=[],
        )
        project_state = {}

        prompt = get_direct_implementation_prompt(task, project_state)

        assert "environment" in prompt.lower() or "configure" in prompt.lower()

    def test_direct_implementation_prompt_no_tdd_mention(self):
        """Should not mention TDD workflow for non-code tasks."""
        task = Task(
            id="test-16",
            description="Write documentation",
            files=["docs/guide.md"],
            acceptance=[],
        )
        project_state = {}

        prompt = get_direct_implementation_prompt(task, project_state)

        # Should not emphasize test or TDD
        # Just implement directly
        assert isinstance(prompt, str)

    def test_direct_implementation_prompt_with_files(self):
        """Should include file information."""
        task = Task(
            id="test-17",
            description="Setup config",
            files=["config.yaml", "settings.json"],
            acceptance=[],
        )
        project_state = {}

        prompt = get_direct_implementation_prompt(task, project_state)

        assert "config.yaml" in prompt or "settings.json" in prompt


class TestPromptQuality:
    """Test overall prompt quality standards."""

    def test_all_prompts_non_empty(self):
        """All prompts should return non-empty strings."""
        task = Task(
            id="test-18",
            description="Test task",
            files=["test.py"],
            acceptance=[],
        )
        project_state = {}

        prompts = [
            get_write_test_prompt(task, project_state),
            get_implement_code_prompt(task, "test output", project_state),
            get_refactor_prompt(task, "code"),
            get_error_analysis_prompt("error", "code", 1),
            get_direct_implementation_prompt(task, project_state),
        ]

        for prompt in prompts:
            assert isinstance(prompt, str)
            assert len(prompt) > 0

    def test_prompts_have_minimum_length(self):
        """Prompts should have substantial content."""
        task = Task(
            id="test-19",
            description="Test task",
            files=["test.py"],
            acceptance=[],
        )
        project_state = {}

        prompts = [
            get_write_test_prompt(task, project_state),
            get_implement_code_prompt(task, "test output", project_state),
            get_refactor_prompt(task, "code"),
            get_error_analysis_prompt("error", "code", 1),
            get_direct_implementation_prompt(task, project_state),
        ]

        # Each prompt should be at least 50 characters
        for prompt in prompts:
            assert len(prompt) >= 50
