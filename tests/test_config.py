"""Tests for configuration management module."""
import pytest
from pathlib import Path
import tempfile
import os
from pydantic import ValidationError


def test_imports():
    """Test that config module can be imported."""
    from src.agent.config import (
        Config,
        ModelConfig,
        BudgetConfig,
        GitConfig,
        DependencyConfig
    )
    assert Config is not None
    assert ModelConfig is not None
    assert BudgetConfig is not None
    assert GitConfig is not None
    assert DependencyConfig is not None


def test_model_config_defaults():
    """Test ModelConfig has correct defaults."""
    from src.agent.config import ModelConfig

    config = ModelConfig()
    assert config.haiku_model == "claude-3-5-haiku-20241022"
    assert config.sonnet_model == "claude-3-7-sonnet-20250219"


def test_budget_config_defaults():
    """Test BudgetConfig has correct defaults."""
    from src.agent.config import BudgetConfig

    config = BudgetConfig()
    assert config.daily_token_limit == 1000000
    assert config.halt_on_budget_exceeded is True
    assert config.requests_per_minute == 50


def test_git_config_defaults():
    """Test GitConfig has correct defaults."""
    from src.agent.config import GitConfig

    config = GitConfig()
    assert config.isolated_repos is True
    assert config.auto_commit is True
    assert config.commit_per_task is True


def test_dependency_config_defaults():
    """Test DependencyConfig has correct defaults."""
    from src.agent.config import DependencyConfig

    config = DependencyConfig()
    assert config.auto_install_dependencies is True
    assert config.use_virtual_env is True
    assert config.validate_packages is True


def test_config_defaults():
    """Test Config has correct defaults."""
    from src.agent.config import Config

    config = Config(base_directory="/tmp/test")
    # Use resolve() to handle symlinks on macOS (/tmp -> /private/tmp)
    assert config.base_directory == Path("/tmp/test").resolve()
    assert config.logging_level == "INFO"
    assert config.retry_count == 3
    assert config.timeout == 300
    assert config.models is not None
    assert config.budget is not None
    assert config.git is not None
    assert config.dependencies is not None


def test_config_validates_logging_level():
    """Test Config validates logging level."""
    from src.agent.config import Config

    # Valid levels
    for level in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
        config = Config(base_directory="/tmp/test", logging_level=level)
        assert config.logging_level == level

    # Invalid level should raise validation error
    with pytest.raises(ValidationError):
        Config(base_directory="/tmp/test", logging_level="INVALID")


def test_config_expands_tilde_in_path():
    """Test Config expands ~ in base_directory path."""
    from src.agent.config import Config

    config = Config(base_directory="~/test-path")
    assert str(config.base_directory).startswith(str(Path.home()))
    assert "~" not in str(config.base_directory)


def test_config_from_yaml_loads_valid_file():
    """Test Config.from_yaml loads a valid YAML file."""
    from src.agent.config import Config

    yaml_content = """
base_directory: ~/test-projects/
logging_level: DEBUG
retry_count: 5
timeout: 600

model_config:
  haiku_model: claude-3-5-haiku-20241022
  sonnet_model: claude-3-7-sonnet-20250219

budget_config:
  daily_token_limit: 2000000
  halt_on_budget_exceeded: false
  requests_per_minute: 100

git_config:
  isolated_repos: true
  auto_commit: false
  commit_per_task: false

dependency_config:
  auto_install_dependencies: false
  use_virtual_env: true
  validate_packages: false
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(yaml_content)
        temp_path = f.name

    try:
        config = Config.from_yaml(temp_path)

        assert str(config.base_directory).startswith(str(Path.home()))
        assert config.logging_level == "DEBUG"
        assert config.retry_count == 5
        assert config.timeout == 600

        assert config.models.haiku_model == "claude-3-5-haiku-20241022"
        assert config.models.sonnet_model == "claude-3-7-sonnet-20250219"

        assert config.budget.daily_token_limit == 2000000
        assert config.budget.halt_on_budget_exceeded is False
        assert config.budget.requests_per_minute == 100

        assert config.git.isolated_repos is True
        assert config.git.auto_commit is False
        assert config.git.commit_per_task is False

        assert config.dependencies.auto_install_dependencies is False
        assert config.dependencies.use_virtual_env is True
        assert config.dependencies.validate_packages is False
    finally:
        os.unlink(temp_path)


def test_config_from_yaml_missing_file():
    """Test Config.from_yaml raises error for missing file."""
    from src.agent.config import Config

    with pytest.raises(FileNotFoundError):
        Config.from_yaml("/nonexistent/path/to/config.yaml")


def test_config_from_yaml_invalid_yaml():
    """Test Config.from_yaml raises error for invalid YAML."""
    from src.agent.config import Config

    yaml_content = """
    invalid: yaml: content:
    [unclosed bracket
    """

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(yaml_content)
        temp_path = f.name

    try:
        with pytest.raises(Exception):  # Should raise YAML parsing error
            Config.from_yaml(temp_path)
    finally:
        os.unlink(temp_path)


def test_config_to_yaml_creates_file():
    """Test Config.to_yaml creates a valid YAML file."""
    from src.agent.config import Config

    config = Config(
        base_directory="~/test-projects/",
        logging_level="INFO",
        retry_count=3
    )

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        temp_path = f.name

    try:
        config.to_yaml(temp_path)

        # Verify file exists and can be loaded back
        loaded_config = Config.from_yaml(temp_path)
        assert loaded_config.logging_level == config.logging_level
        assert loaded_config.retry_count == config.retry_count
        assert loaded_config.timeout == config.timeout
    finally:
        os.unlink(temp_path)


def test_config_validates_retry_count():
    """Test Config validates retry_count is positive."""
    from src.agent.config import Config

    # Valid retry counts
    config = Config(base_directory="/tmp/test", retry_count=1)
    assert config.retry_count == 1

    config = Config(base_directory="/tmp/test", retry_count=10)
    assert config.retry_count == 10

    # Invalid retry count (negative)
    with pytest.raises(ValidationError):
        Config(base_directory="/tmp/test", retry_count=-1)

    # Invalid retry count (zero)
    with pytest.raises(ValidationError):
        Config(base_directory="/tmp/test", retry_count=0)


def test_config_validates_timeout():
    """Test Config validates timeout is positive."""
    from src.agent.config import Config

    # Valid timeouts
    config = Config(base_directory="/tmp/test", timeout=100)
    assert config.timeout == 100

    # Invalid timeout (negative)
    with pytest.raises(ValidationError):
        Config(base_directory="/tmp/test", timeout=-1)

    # Invalid timeout (zero)
    with pytest.raises(ValidationError):
        Config(base_directory="/tmp/test", timeout=0)


def test_example_config_file_is_valid():
    """Test that config.yaml.example is valid and can be loaded."""
    from src.agent.config import Config

    example_path = Path(__file__).parent.parent / "config.yaml.example"

    if example_path.exists():
        config = Config.from_yaml(str(example_path))
        assert config is not None
        assert config.base_directory is not None
        assert config.models is not None
        assert config.budget is not None
        assert config.git is not None
        assert config.dependencies is not None
