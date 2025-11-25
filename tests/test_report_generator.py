"""Tests for completion report generator.

This module tests the ReportGenerator class that creates detailed markdown
reports for completed workplans with statistics and analysis.
"""

from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.agent.report_generator import ReportGenerator
from src.agent.models import Workplan, Task, CompletionSummary
from src.agent.executor.task_executor import ExecutionResult


@pytest.fixture
def sample_workplan():
    """Create a sample workplan for testing."""
    return Workplan(
        id="test-workplan",
        title="Test Feature Implementation",
        version="1.0",
        base_directory="~/test-project",
        status="completed",
        language="python",
        testing_framework="pytest",
        tasks=[
            Task(
                id="task-1",
                description="Create data model",
                files=["models.py"],
                acceptance=[{"type": "file_exists", "paths": ["models.py"]}]
            ),
            Task(
                id="task-2",
                description="Write tests",
                files=["test_models.py"],
                acceptance=[{"type": "tests_pass"}]
            ),
            Task(
                id="task-3",
                description="Implement feature",
                files=["feature.py"],
                acceptance=[{"type": "command_succeeds", "command": "pytest"}]
            )
        ]
    )


@pytest.fixture
def sample_execution_results():
    """Create sample execution results."""
    from src.agent.executor.task_executor import TaskType

    return [
        ExecutionResult(
            success=True,
            task_type=TaskType.CODE,
            phase_reached="complete",
            attempts=1,
            files_modified=["models.py", "tests/test_models.py"],
            error=None
        ),
        ExecutionResult(
            success=True,
            task_type=TaskType.CODE,
            phase_reached="complete",
            attempts=2,
            files_modified=["test_models.py"],
            error=None
        ),
        ExecutionResult(
            success=True,
            task_type=TaskType.CODE,
            phase_reached="complete",
            attempts=1,
            files_modified=["feature.py", "tests/test_feature.py"],
            error=None
        )
    ]


@pytest.fixture
def sample_metrics():
    """Create sample metrics dictionary."""
    return {
        "total_tokens": 12500,
        "total_api_calls": 15,
        "model_usage": {
            "claude-sonnet-4": 10,
            "claude-opus-4": 5
        },
        "cost_estimate": 0.85,
        "git_commits": 4,
        "files_modified": 6,
        "test_runs": 8
    }


class TestReportGeneratorInit:
    """Test ReportGenerator initialization."""

    def test_initialization(self):
        """Test ReportGenerator can be initialized."""
        generator = ReportGenerator()
        assert generator is not None


class TestGenerateReport:
    """Test report generation."""

    def test_generate_report_success(
        self,
        sample_workplan,
        sample_execution_results,
        sample_metrics
    ):
        """Test generating a complete success report."""
        generator = ReportGenerator()

        report = generator.generate_report(
            sample_workplan,
            sample_execution_results,
            sample_metrics
        )

        # Verify report structure
        assert "# Workplan Completion Report" in report
        assert sample_workplan.title in report

        # Executive Summary
        assert "## Executive Summary" in report
        assert "Success Rate" in report or "success" in report.lower()

        # Task Breakdown
        assert "## Task Breakdown" in report
        assert "task-1" in report
        assert "task-2" in report
        assert "task-3" in report

        # API Usage
        assert "## API Usage" in report
        assert "12500" in report or "12,500" in report  # tokens

        # Git History
        assert "## Git History" in report
        assert "4" in report  # commits

    def test_generate_report_with_failures(self, sample_workplan, sample_metrics):
        """Test generating a report with task failures."""
        from src.agent.executor.task_executor import TaskType

        execution_results = [
            ExecutionResult(
                success=True,
                task_type=TaskType.CODE,
                phase_reached="complete",
                attempts=1,
                files_modified=["models.py"],
                error=None
            ),
            ExecutionResult(
                success=False,
                task_type=TaskType.CODE,
                phase_reached="red",
                attempts=3,
                files_modified=[],
                error="Tests failed after 3 attempts"
            ),
            ExecutionResult(
                success=False,
                task_type=TaskType.CODE,
                phase_reached="green",
                attempts=3,
                files_modified=["feature.py"],
                error="Refactoring caused test failures"
            )
        ]

        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            execution_results,
            sample_metrics
        )

        # Verify failure information
        assert "## Error Analysis" in report
        assert "Tests failed" in report
        assert "## Recommendations" in report

    def test_report_includes_markdown_tables(
        self,
        sample_workplan,
        sample_execution_results,
        sample_metrics
    ):
        """Test report includes markdown tables."""
        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            sample_execution_results,
            sample_metrics
        )

        # Should include markdown table syntax
        assert "|" in report  # Table pipes
        assert "---" in report  # Table separator

    def test_report_includes_all_metrics(
        self,
        sample_workplan,
        sample_execution_results,
        sample_metrics
    ):
        """Test report includes all provided metrics."""
        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            sample_execution_results,
            sample_metrics
        )

        # Verify all metrics appear
        assert "12500" in report or "12,500" in report  # tokens
        assert "15" in report  # API calls
        assert "claude-sonnet-4" in report
        assert "0.85" in report or "$0.85" in report  # cost
        assert "4" in report  # commits
        assert "6" in report  # files modified

    def test_report_with_minimal_metrics(
        self,
        sample_workplan,
        sample_execution_results
    ):
        """Test report generation with minimal metrics."""
        minimal_metrics = {}

        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            sample_execution_results,
            minimal_metrics
        )

        # Should still generate a valid report
        assert "# Workplan Completion Report" in report
        assert "## Executive Summary" in report

    def test_report_includes_timestamps(
        self,
        sample_workplan,
        sample_execution_results,
        sample_metrics
    ):
        """Test report includes relevant timestamps."""
        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            sample_execution_results,
            sample_metrics
        )

        # Should include some timestamp/date information
        current_year = str(datetime.now().year)
        assert current_year in report


class TestSaveReport:
    """Test saving reports to files."""

    def test_save_report_to_file(self, tmp_path):
        """Test saving report to file."""
        report_content = "# Test Report\n\nThis is a test report."
        workplan_path = str(tmp_path / "COMPLETED-test-20251125-103045.md")

        generator = ReportGenerator()
        report_path = generator.save_report(report_content, workplan_path)

        # Verify file created
        assert Path(report_path).exists()

        # Verify content
        saved_content = Path(report_path).read_text()
        assert saved_content == report_content

    def test_save_report_filename_format(self, tmp_path):
        """Test report filename format."""
        report_content = "# Test Report"
        workplan_path = str(tmp_path / "COMPLETED-feature-20251125-103045.md")

        generator = ReportGenerator()
        report_path = generator.save_report(report_content, workplan_path)

        # Verify filename format
        filename = Path(report_path).name
        assert filename.startswith("COMPLETED-feature-")
        assert filename.endswith("-REPORT.md")
        assert "20251125-103045" in filename

    def test_save_report_in_same_directory(self, tmp_path):
        """Test report saved in same directory as workplan."""
        report_content = "# Test Report"
        workplan_dir = tmp_path / "completed"
        workplan_dir.mkdir()
        workplan_path = str(workplan_dir / "COMPLETED-test-20251125-103045.md")

        generator = ReportGenerator()
        report_path = generator.save_report(report_content, workplan_path)

        # Verify report in same directory
        assert Path(report_path).parent == workplan_dir


class TestReportFormatting:
    """Test report formatting and structure."""

    def test_report_is_valid_markdown(
        self,
        sample_workplan,
        sample_execution_results,
        sample_metrics
    ):
        """Test generated report is valid markdown."""
        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            sample_execution_results,
            sample_metrics
        )

        # Should have proper markdown headings
        assert report.startswith("#")
        lines = report.split("\n")
        has_h1 = any(line.startswith("# ") for line in lines)
        has_h2 = any(line.startswith("## ") for line in lines)

        assert has_h1
        assert has_h2

    def test_report_sections_in_order(
        self,
        sample_workplan,
        sample_execution_results,
        sample_metrics
    ):
        """Test report sections appear in correct order."""
        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            sample_execution_results,
            sample_metrics
        )

        # Find section positions
        exec_summary_pos = report.find("## Executive Summary")
        task_breakdown_pos = report.find("## Task Breakdown")
        api_usage_pos = report.find("## API Usage")
        git_history_pos = report.find("## Git History")

        # Verify order (all should be found)
        assert exec_summary_pos > 0
        assert task_breakdown_pos > exec_summary_pos
        assert api_usage_pos > task_breakdown_pos
        assert git_history_pos > api_usage_pos

    def test_report_includes_summary_stats(
        self,
        sample_workplan,
        sample_execution_results,
        sample_metrics
    ):
        """Test report includes key summary statistics."""
        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            sample_execution_results,
            sample_metrics
        )

        # Should include key stats
        assert "3" in report  # total tasks
        assert "100" in report or "100%" in report  # success rate


class TestEdgeCases:
    """Test edge cases."""

    def test_generate_report_empty_results(self, sample_workplan):
        """Test generating report with no execution results."""
        generator = ReportGenerator()
        report = generator.generate_report(
            sample_workplan,
            [],
            {}
        )

        # Should still generate a report
        assert "# Workplan Completion Report" in report

    def test_generate_report_empty_tasks(self, sample_metrics):
        """Test generating report for workplan with no tasks."""
        empty_workplan = Workplan(
            id="empty",
            title="Empty Workplan",
            version="1.0",
            base_directory="~/test",
            status="completed",
            language="python",
            testing_framework="pytest",
            tasks=[]
        )

        generator = ReportGenerator()
        report = generator.generate_report(
            empty_workplan,
            [],
            sample_metrics
        )

        # Should handle gracefully
        assert "# Workplan Completion Report" in report


class TestImport:
    """Test module can be imported."""

    def test_import_and_call(self):
        """Test ReportGenerator can be imported."""
        from src.agent.report_generator import ReportGenerator

        generator = ReportGenerator()
        assert generator is not None
