"""Tests for model selector with task classification."""
import pytest
from src.agent.claude.model_selector import (
    select_model,
    TaskType,
    classify_task,
    _check_complexity_heuristics,
)
from src.agent.models import Task


class TestTaskTypeClassification:
    """Test task type classification logic."""

    def test_classify_docs_task_by_keywords(self):
        """Should classify as DOCS when description contains doc keywords."""
        task = Task(
            id="test-1",
            description="Update README documentation for the project",
            files=[],
            acceptance=[],
        )
        task_type = classify_task(task)
        assert task_type == TaskType.DOCS

    def test_classify_docs_task_by_file_extension(self):
        """Should classify as DOCS when files include markdown."""
        task = Task(
            id="test-2",
            description="Update project files",
            files=["README.md", "docs/guide.md"],
            acceptance=[],
        )
        task_type = classify_task(task)
        assert task_type == TaskType.DOCS

    def test_classify_docs_task_by_comment_keyword(self):
        """Should classify as DOCS for comment-related tasks."""
        task = Task(
            id="test-3",
            description="Add docstring comments to functions",
            files=["src/module.py"],
            acceptance=[],
        )
        task_type = classify_task(task)
        assert task_type == TaskType.DOCS

    def test_classify_config_task_by_keywords(self):
        """Should classify as CONFIG when description contains config keywords."""
        task = Task(
            id="test-4",
            description="Setup environment configuration files",
            files=[],
            acceptance=[],
        )
        task_type = classify_task(task)
        assert task_type == TaskType.CONFIG

    def test_classify_config_task_by_file_extensions(self):
        """Should classify as CONFIG when files are config formats."""
        task = Task(
            id="test-5",
            description="Update project settings",
            files=["config.yaml", "settings.json", ".env"],
            acceptance=[],
        )
        task_type = classify_task(task)
        assert task_type == TaskType.CONFIG

    def test_classify_config_task_gitignore(self):
        """Should classify as CONFIG for gitignore files."""
        task = Task(
            id="test-6",
            description="Update ignore patterns",
            files=[".gitignore", ".dockerignore"],
            acceptance=[],
        )
        task_type = classify_task(task)
        assert task_type == TaskType.CONFIG

    def test_classify_code_task_default(self):
        """Should classify as CODE by default."""
        task = Task(
            id="test-7",
            description="Implement user authentication",
            files=["src/auth.py"],
            acceptance=[],
        )
        task_type = classify_task(task)
        assert task_type == TaskType.CODE

    def test_classify_code_task_with_py_files(self):
        """Should classify as CODE for Python implementation tasks."""
        task = Task(
            id="test-8",
            description="Create new feature",
            files=["src/feature.py", "tests/test_feature.py"],
            acceptance=[],
        )
        task_type = classify_task(task)
        assert task_type == TaskType.CODE


class TestComplexityHeuristics:
    """Test complexity detection for CODE tasks."""

    def test_complex_by_architecture_keyword(self):
        """Should detect complexity from 'architecture' keyword."""
        task = Task(
            id="test-9",
            description="Design the system architecture for microservices",
            files=["src/service.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_complex_by_design_keyword(self):
        """Should detect complexity from 'design' keyword."""
        task = Task(
            id="test-10",
            description="Design the database schema",
            files=["models.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_complex_by_refactor_keyword(self):
        """Should detect complexity from 'refactor' keyword."""
        task = Task(
            id="test-11",
            description="Refactor the entire module structure",
            files=["src/module.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_complex_by_debug_keyword(self):
        """Should detect complexity from 'debug' keyword."""
        task = Task(
            id="test-12",
            description="Debug the performance issues",
            files=["src/app.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_complex_by_optimize_keyword(self):
        """Should detect complexity from 'optimize' keyword."""
        task = Task(
            id="test-13",
            description="Optimize the query performance",
            files=["src/queries.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_complex_by_long_description(self):
        """Should detect complexity from long description (>200 chars)."""
        task = Task(
            id="test-14",
            description="A" * 250,  # 250 character description
            files=["src/test.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_complex_by_many_files(self):
        """Should detect complexity from >3 files."""
        task = Task(
            id="test-15",
            description="Update multiple modules",
            files=["file1.py", "file2.py", "file3.py", "file4.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_complex_by_integration_keyword(self):
        """Should detect complexity from 'integration' in details."""
        task = Task(
            id="test-16",
            description="Implement payment processing",
            details="This requires integration with external payment APIs",
            files=["src/payment.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_complex_by_system_keyword(self):
        """Should detect complexity from 'system' in details."""
        task = Task(
            id="test-17",
            description="Build notification service",
            details="System-wide notification infrastructure",
            files=["src/notify.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is True

    def test_not_complex_simple_task(self):
        """Should not detect complexity for simple tasks."""
        task = Task(
            id="test-18",
            description="Add a helper function",
            files=["src/utils.py"],
            acceptance=[],
        )
        is_complex = _check_complexity_heuristics(task)
        assert is_complex is False


class TestModelSelection:
    """Test model selection logic."""

    def test_select_haiku_for_simple_code_task(self):
        """Should select Haiku for simple code tasks."""
        task = Task(
            id="test-19",
            description="Add a validation function",
            files=["src/validators.py"],
            acceptance=[],
        )
        model_id, task_type, reasoning = select_model(task, None)
        assert "haiku" in model_id.lower()
        assert task_type == TaskType.CODE
        assert "simple" in reasoning.lower() or "haiku" in reasoning.lower()

    def test_select_sonnet_for_complex_code_task(self):
        """Should select Sonnet for complex code tasks."""
        task = Task(
            id="test-20",
            description="Design and implement the entire authentication architecture",
            files=["auth.py", "middleware.py", "tokens.py", "handlers.py"],
            acceptance=[],
        )
        model_id, task_type, reasoning = select_model(task, None)
        assert "sonnet" in model_id.lower()
        assert task_type == TaskType.CODE
        assert "complex" in reasoning.lower() or "sonnet" in reasoning.lower()

    def test_select_haiku_for_docs_task(self):
        """Should select Haiku for documentation tasks."""
        task = Task(
            id="test-21",
            description="Update README with installation instructions",
            files=["README.md"],
            acceptance=[],
        )
        model_id, task_type, reasoning = select_model(task, None)
        assert "haiku" in model_id.lower()
        assert task_type == TaskType.DOCS
        assert "docs" in reasoning.lower() or "documentation" in reasoning.lower()

    def test_select_haiku_for_config_task(self):
        """Should select Haiku for config tasks."""
        task = Task(
            id="test-22",
            description="Setup environment variables",
            files=[".env", "config.yaml"],
            acceptance=[],
        )
        model_id, task_type, reasoning = select_model(task, None)
        assert "haiku" in model_id.lower()
        assert task_type == TaskType.CONFIG
        assert "config" in reasoning.lower()

    def test_select_model_with_config_override(self):
        """Should respect config model override."""
        task = Task(
            id="test-23",
            description="Simple task",
            files=["test.py"],
            acceptance=[],
        )
        config = {"model": "claude-opus-4-20250514"}
        model_id, task_type, reasoning = select_model(task, config)
        assert model_id == "claude-opus-4-20250514"
        assert "config" in reasoning.lower() or "override" in reasoning.lower()

    def test_select_model_returns_tuple(self):
        """Should return tuple of (model_id, task_type, reasoning)."""
        task = Task(
            id="test-24",
            description="Test task",
            files=["test.py"],
            acceptance=[],
        )
        result = select_model(task, None)
        assert isinstance(result, tuple)
        assert len(result) == 3
        model_id, task_type, reasoning = result
        assert isinstance(model_id, str)
        assert isinstance(task_type, TaskType)
        assert isinstance(reasoning, str)

    def test_select_model_with_empty_config(self):
        """Should work with empty config dict."""
        task = Task(
            id="test-25",
            description="Test task",
            files=["test.py"],
            acceptance=[],
        )
        model_id, task_type, reasoning = select_model(task, {})
        assert isinstance(model_id, str)
        assert isinstance(task_type, TaskType)
        assert isinstance(reasoning, str)


class TestTaskTypeEnum:
    """Test TaskType enum."""

    def test_task_type_has_code(self):
        """Should have CODE type."""
        assert hasattr(TaskType, "CODE")

    def test_task_type_has_docs(self):
        """Should have DOCS type."""
        assert hasattr(TaskType, "DOCS")

    def test_task_type_has_config(self):
        """Should have CONFIG type."""
        assert hasattr(TaskType, "CONFIG")

    def test_task_type_values_are_unique(self):
        """Should have unique values."""
        assert TaskType.CODE != TaskType.DOCS
        assert TaskType.CODE != TaskType.CONFIG
        assert TaskType.DOCS != TaskType.CONFIG
