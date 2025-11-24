"""Configuration management module for the autonomous coding agent.

This module provides Pydantic models for configuration validation and
YAML-based configuration loading/saving.
"""
from typing import Literal
from pathlib import Path
from pydantic import BaseModel, Field, field_validator
import yaml


class ModelConfig(BaseModel):
    """Configuration for Claude model selection."""

    haiku_model: str = "claude-3-5-haiku-20241022"
    sonnet_model: str = "claude-3-7-sonnet-20250219"


class BudgetConfig(BaseModel):
    """Configuration for budget controls and rate limiting."""

    daily_token_limit: int = 1000000
    halt_on_budget_exceeded: bool = True
    requests_per_minute: int = 50


class GitConfig(BaseModel):
    """Configuration for git workflow."""

    isolated_repos: bool = True
    auto_commit: bool = True
    commit_per_task: bool = True


class DependencyConfig(BaseModel):
    """Configuration for dependency installation."""

    auto_install_dependencies: bool = True
    use_virtual_env: bool = True
    validate_packages: bool = True


class Config(BaseModel):
    """Main configuration for the autonomous coding agent."""

    base_directory: Path
    logging_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    retry_count: int = Field(default=3, gt=0)
    timeout: int = Field(default=300, gt=0)

    models: ModelConfig = Field(default_factory=ModelConfig, alias='model_config')
    budget: BudgetConfig = Field(default_factory=BudgetConfig, alias='budget_config')
    git: GitConfig = Field(default_factory=GitConfig, alias='git_config')
    dependencies: DependencyConfig = Field(default_factory=DependencyConfig, alias='dependency_config')

    class ConfigDict:
        """Pydantic configuration."""
        populate_by_name = True  # Allow both field name and alias

    @field_validator('base_directory', mode='before')
    @classmethod
    def expand_path(cls, v):
        """Expand ~ and environment variables in paths."""
        if isinstance(v, str):
            return Path(v).expanduser().resolve()
        return v

    @classmethod
    def from_yaml(cls, path: str) -> "Config":
        """Load configuration from a YAML file.

        Args:
            path: Path to the YAML configuration file

        Returns:
            Config instance loaded from the file

        Raises:
            FileNotFoundError: If the config file doesn't exist
            yaml.YAMLError: If the YAML is invalid
            ValidationError: If the config doesn't match the schema
        """
        config_path = Path(path).expanduser()

        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {path}")

        with open(config_path, 'r') as f:
            data = yaml.safe_load(f)

        return cls(**data)

    def to_yaml(self, path: str) -> None:
        """Save configuration to a YAML file.

        Args:
            path: Path where the YAML file should be saved
        """
        output_path = Path(path).expanduser()

        # Convert model to dict for YAML serialization
        # Convert Path objects to strings for YAML
        data = self.model_dump(mode='json')
        data['base_directory'] = str(self.base_directory)

        with open(output_path, 'w') as f:
            yaml.safe_dump(data, f, default_flow_style=False, sort_keys=False)
