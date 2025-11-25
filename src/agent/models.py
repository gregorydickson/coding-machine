"""Data models for the autonomous coding agent.

This module defines Pydantic models for workplans, tasks, and related entities.
Models include validation for structured acceptance criteria and task dependencies.
"""
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """Task execution status."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class Task(BaseModel):
    """Represents a single task within a workplan.

    A task is the smallest unit of work, containing:
    - Unique identifier and human-readable description
    - List of files to be modified
    - Structured acceptance criteria (YAML/JSON format)
    - Optional implementation details and verification command
    - Execution metadata (status, attempts, dependencies)
    """

    id: str = Field(..., description="Unique task identifier (e.g., '2.1-workplan-model')")
    description: str = Field(..., description="Human-readable task description")
    files: list[str] = Field(..., description="Files to be created or modified")
    acceptance: list[dict[str, Any]] = Field(
        ...,
        description="Structured acceptance criteria in YAML/JSON format"
    )
    details: str = Field(default="", description="Detailed implementation notes")
    command: str = Field(default="", description="Command to verify task completion")
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="Current task status")
    dependencies: list[str] = Field(
        default_factory=list,
        description="Task IDs this task depends on"
    )
    attempts: int = Field(
        default=0,
        ge=0,
        le=3,
        description="Number of execution attempts (max 3)"
    )

    class ConfigDict:
        """Pydantic configuration."""
        use_enum_values = False  # Keep enum instances, not string values


class Workplan(BaseModel):
    """Represents a complete workplan with tasks.

    A workplan is a collection of related tasks that together accomplish
    a larger goal. It includes:
    - Metadata (id, title, version)
    - Execution context (base_directory, language, testing_framework)
    - List of tasks to be executed in order
    - Flexible metadata dictionary for custom fields
    """

    id: str = Field(..., description="Unique workplan identifier")
    title: str = Field(..., description="Human-readable workplan title")
    version: str = Field(..., description="Workplan version")
    base_directory: str = Field(..., description="Base directory for task execution")
    status: str = Field(..., description="Workplan status (e.g., 'ready', 'in_progress')")
    language: str = Field(..., description="Primary programming language")
    testing_framework: str = Field(..., description="Test framework to use (e.g., 'pytest', 'jest')")
    tasks: list[Task] = Field(..., description="List of tasks in execution order")
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata (author, dependencies, etc.)"
    )

    class ConfigDict:
        """Pydantic configuration."""
        arbitrary_types_allowed = True


class CompletionSummary(BaseModel):
    """Summary of workplan completion.

    Contains statistics and metadata about a completed workplan execution,
    including timing, success rates, and task outcomes.
    """

    completed_at: datetime = Field(..., description="Timestamp when workplan completed")
    total_tasks: int = Field(..., ge=0, description="Total number of tasks in workplan")
    completed_tasks: int = Field(..., ge=0, description="Number of successfully completed tasks")
    failed_tasks: int = Field(..., ge=0, description="Number of failed tasks")
    total_duration: float = Field(..., ge=0.0, description="Total execution time in seconds")
    success_rate: float = Field(..., ge=0.0, le=1.0, description="Success rate (0.0 to 1.0)")
    workplan_path: Optional[str] = Field(default=None, description="Original workplan file path")
    error_summary: Optional[str] = Field(default=None, description="Summary of errors if any")

    class ConfigDict:
        """Pydantic configuration."""
        arbitrary_types_allowed = True
