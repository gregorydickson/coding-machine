# Autonomous Coding Agent - Project Memory

## Project Purpose

An autonomous coding agent that monitors directories for workplan files (READY-*.md) and executes them using a ReACT loop with TDD workflow. The agent integrates with Claude API to autonomously implement code, run tests, and manage git repositories.

## Architecture Overview

```
Directory Monitor → Workplan Parser → Task Scheduler → Task Executor → Claude API
                                                              ↓
                                                    File Operations ← Git Manager
                                                              ↓
                                                         Test Runner
```

**Key Design Decisions**:
- **One conversation per task**: Isolates context, prevents token bloat
- **Model selection**: Haiku for simple tasks, Sonnet for complex reasoning
- **Isolated git repos**: Each workplan gets its own repository
- **Hard budget limits**: Halt on exceeded to prevent runaway costs
- **Halt on failure**: Stop workplan after 3 attempts (don't skip)

## Tech Stack

**Language**: Python 3.9+
**AI**: Anthropic Claude API (Haiku + Sonnet)
**Data Validation**: Pydantic v2
**Testing**: pytest
**File Watching**: watchdog
**Config**: YAML (PyYAML)

## Code Conventions

### Module Organization
```
src/agent/
├── config.py           # Configuration management (Pydantic models)
├── logger.py           # Structured logging (Claude Code style)
├── models.py           # Core data models (Workplan, Task, etc.)
├── tools/              # File operations, command execution, project state
├── claude/             # Claude API integration (client, prompts, parser)
├── executor/           # Task execution engine (TDD orchestration)
└── ...
```

### Naming Conventions
- **Files**: snake_case.py
- **Classes**: PascalCase
- **Functions**: snake_case()
- **Constants**: UPPER_SNAKE_CASE
- **Private**: _leading_underscore

### Type Hints
Always use type hints. Prefer specific types over Any:
```python
from typing import Optional, List, Dict
from pathlib import Path

def load_config(path: Path) -> Optional[Config]:
    pass
```

### Error Handling
Use specific exceptions with context:
```python
try:
    config = Config.from_yaml(path)
except FileNotFoundError as e:
    logger.error(f"Config not found: {path}")
    raise ConfigurationError(f"Missing config: {path}") from e
```

### Logging
Use structured logging with component names:
```python
from src.agent.logger import get_logger

logger = get_logger("component_name")
logger.info("Action completed", extra={"task_id": task.id})
```

## Testing Philosophy

### TDD Approach
1. Write failing test (Red)
2. Implement minimal code to pass (Green)
3. Refactor while keeping tests passing

### Test Organization
```
tests/
├── test_config.py          # Unit tests for config module
├── test_logger.py          # Unit tests for logger
├── integration/            # End-to-end tests
│   └── test_workplan_execution.py
└── fixtures/               # Test data
    └── sample_workplan.md
```

### Test Naming
```python
def test_feature_normal_case():
    """Test expected behavior"""

def test_feature_edge_case():
    """Test boundary conditions"""

def test_feature_error_handling():
    """Test error conditions"""
```

### Mocking
Mock external dependencies (Claude API, file system):
```python
from unittest.mock import Mock, patch

@patch('src.agent.claude.client.anthropic.Anthropic')
def test_with_mock_claude(mock_anthropic):
    # Test without real API calls
    pass
```

## Configuration Schema

Config stored in `config.yaml`:
```yaml
base_directory: ~/auto-projects/
logging_level: INFO
retry_count: 3
timeout: 300

model_config:
  haiku_model: claude-3-5-haiku-20241022
  sonnet_model: claude-3-5-sonnet-20241022

budget_config:
  daily_token_limit: 1000000
  halt_on_budget_exceeded: true

git_config:
  isolated_repos: true

dependency_config:
  auto_install_dependencies: true
  use_virtual_env: true
```

Loaded via: `Config.from_yaml("config.yaml")`

## Workplan Format

Workplans are NOT stored in CLAUDE.md. They are in separate READY-*.md files.

Workplans use structured YAML acceptance criteria:
```yaml
- type: file_exists
  paths: [src/agent/config.py, tests/test_config.py]
- type: tests_pass
  path: tests/test_config.py
- type: command_succeeds
  command: "python -m pytest tests/"
```

## Git Workflow

### Commit Messages
Format: `type(scope): description`

Types:
- `feat`: New feature
- `fix`: Bug fix
- `test`: Add tests
- `refactor`: Code refactoring
- `docs`: Documentation

Examples:
```
feat(config): implement configuration schema with Pydantic
fix(logger): correct timestamp format in file output
test(executor): add error handling tests
```

### Branching
- `main`: Stable code
- Feature branches for experimental work

## Module-Specific Patterns

### Configuration (src/agent/config.py)
- Use Pydantic BaseModel for all config classes
- Add validators for complex constraints
- Provide sensible defaults
- Expand ~ in paths automatically

### Logging (src/agent/logger.py)
- Use component-based loggers: `get_logger("component")`
- Format: `timestamp | level | component | message`
- Support both file and console output
- Match Claude Code's logging style

### Models (src/agent/models.py)
- Use Pydantic for data validation
- Enums for status fields (PENDING, IN_PROGRESS, COMPLETED, FAILED)
- Validate structured acceptance criteria format

### Tools (src/agent/tools/)
- Wrap external operations (file, command, git)
- Return success/failure with error messages
- Log all operations
- Use timeouts for commands

### Claude Integration (src/agent/claude/)
- One conversation per task (isolated context)
- Model selection based on task complexity
- Parse responses for file operations
- Track token usage

### Executor (src/agent/executor/)
- Orchestrate TDD workflow (Red-Green-Refactor)
- Retry logic: 3 attempts with reflection
- Halt workplan on persistent failure
- Validate acceptance criteria automatically

## Common Patterns

### Reading Files Safely
```python
from pathlib import Path

def read_file(path: str) -> str:
    file_path = Path(path).expanduser()
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    return file_path.read_text()
```

### Running Commands
```python
import subprocess

def run_command(cmd: str, timeout: int = 300) -> tuple[bool, str]:
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return result.returncode == 0, result.stdout
    except subprocess.TimeoutExpired:
        return False, f"Command timed out after {timeout}s"
```

### Pydantic Models
```python
from pydantic import BaseModel, Field, validator

class Task(BaseModel):
    id: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    attempts: int = Field(default=0, ge=0)

    @validator('id')
    def validate_id(cls, v):
        if not v or not v.strip():
            raise ValueError("Task ID cannot be empty")
        return v.strip()
```

## Dependencies

Core dependencies in `requirements.txt`:
```
anthropic>=0.18.0
pydantic>=2.0.0
pyyaml>=6.0
pytest>=7.0.0
watchdog>=3.0.0
pytest-cov>=4.0.0
```

Development:
```
black>=23.0.0
mypy>=1.0.0
flake8>=6.0.0
```

## Security Considerations

- Never commit API keys (use .env or environment variables)
- Validate all file paths (prevent directory traversal)
- Sanitize shell commands (prevent injection)
- Use virtual environments for dependency installation
- Respect budget limits to prevent cost overruns

## Performance Considerations

- Use Haiku for simple tasks (faster, cheaper)
- Cache Claude responses when appropriate
- Minimize token usage (concise prompts)
- Stream responses for long-running operations

## Debugging Tips

### Enable Debug Logging
```python
setup_logging(log_level="DEBUG")
```

### Run Tests with Verbose Output
```bash
python -m pytest tests/ -v -s
```

### Check Logs
```bash
tail -f ~/auto-projects/.agent-logs/agent.log
```

### Validate Config
```python
from src.agent.config import Config
config = Config.from_yaml("config.yaml")
print(config.dict())
```

## Integration Points

### Claude Code Skill File
Location: `~/.claude/skills/autonomous-agent/SKILL.md`
Enables creating workplans via Claude Code interface

### Workplan Directory
Location: `~/auto-projects/`
Monitored for READY-*.md files

### Completed Work
Location: `~/auto-projects/completed/`
Archived workplans after completion

## Future Enhancements

Consider adding:
- Web dashboard for monitoring
- Slack/Discord notifications
- Parallel task execution
- Resume from checkpoint
- Cost optimization strategies
- Custom tool plugins

## References

- [Anthropic Claude API Docs](https://docs.anthropic.com/)
- [Pydantic Documentation](https://docs.pydantic.dev/)
- [pytest Documentation](https://docs.pytest.org/)
