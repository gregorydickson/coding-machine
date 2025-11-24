# Agent Core Module - Long-Term Memory

## Module Purpose

Core components of the autonomous coding agent:
- **config.py**: Configuration management with Pydantic
- **logger.py**: Structured logging system
- **models.py**: Core data models (Workplan, Task, TaskStatus)

## Design Patterns

### Configuration Management (config.py)

**Pattern**: Nested Pydantic models for hierarchical config

```python
class Config(BaseModel):
    # Main config contains sub-configs
    model_config: ModelConfig
    budget_config: BudgetConfig
    git_config: GitConfig
    dependency_config: DependencyConfig
```

**Why**:
- Type safety and validation
- Clear organization by concern
- Easy to extend with new config sections

**Key Behaviors**:
- `from_yaml()`: Load from YAML file
- `to_yaml()`: Save to YAML file
- Validators expand `~` in paths automatically
- Validators enforce enum values (logging_level)

### Logging (logger.py)

**Pattern**: Component-based loggers with global configuration

```python
logger = get_logger("config")  # Creates "agent.config" logger
logger.info("Config loaded")   # Output: timestamp | INFO | agent.config | Config loaded
```

**Why**:
- Easy to filter logs by component
- Consistent formatting across modules
- Matches Claude Code's style

**Key Behaviors**:
- `setup_logging()`: Configure once at startup
- `get_logger(component)`: Get logger for module
- Supports file + console output
- Format: `timestamp | level | component | message`

### Data Models (models.py)

**Pattern**: Pydantic models with enums for status

```python
class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"

class Task(BaseModel):
    id: str
    status: TaskStatus = TaskStatus.PENDING
    attempts: int = Field(default=0, ge=0, le=3)
```

**Why**:
- Type-safe status transitions
- Automatic validation
- Clear state machine

**Key Behaviors**:
- Structured acceptance criteria as list[dict]
- Task dependencies tracked in `depends_on` field
- Workplan tracks completion state

## Common Pitfalls

### Configuration
❌ **Don't**: Hardcode paths
```python
config_path = "/Users/someone/config.yaml"
```

✅ **Do**: Use expanduser()
```python
config_path = Path("~/code/autonomous-agent/config.yaml").expanduser()
```

### Logging
❌ **Don't**: Use print() statements
```python
print(f"Loading config from {path}")
```

✅ **Do**: Use structured logging
```python
logger = get_logger("config")
logger.info(f"Loading config from {path}")
```

### Models
❌ **Don't**: Use plain dicts for structured data
```python
task = {"id": "task-1", "status": "pending"}
```

✅ **Do**: Use Pydantic models
```python
task = Task(id="task-1", status=TaskStatus.PENDING)
```

## Testing Strategies

### Config Testing
- Test YAML loading with valid/invalid files
- Test validation (empty paths, invalid log levels)
- Test defaults apply correctly
- Mock file system for tests

### Logger Testing
- Use `capsys` fixture to capture output
- Use `tmp_path` fixture for log files
- Test different log levels
- Test component name formatting

### Model Testing
- Test validation catches invalid data
- Test enum constraints work
- Test field defaults
- Test validators execute

## Integration Points

### With Other Modules
- **Tools module**: Uses logger for operation logging
- **Executor module**: Uses Config for retry_count and timeout
- **Claude module**: Uses Config for model selection
- **Parser module**: Uses Models for workplan representation

### With External Systems
- **File system**: Config YAML files, log files
- **Environment**: ANTHROPIC_API_KEY from env vars
- **Git**: Base directory paths

## Code Examples

### Loading Config
```python
from src.agent.config import Config
from pathlib import Path

config_path = Path("~/code/autonomous-agent/config.yaml").expanduser()
config = Config.from_yaml(str(config_path))

# Access nested config
model = config.model_config.sonnet_model
limit = config.budget_config.daily_token_limit
```

### Setting Up Logging
```python
from src.agent.logger import setup_logging, get_logger

# Configure at startup
setup_logging(
    log_file="~/auto-projects/.agent-logs/agent.log",
    log_level="INFO",
    console=True
)

# Use in modules
logger = get_logger("executor")
logger.info("Starting task execution")
logger.error("Task failed", exc_info=True)
```

### Working with Models
```python
from src.agent.models import Workplan, Task, TaskStatus

# Create task
task = Task(
    id="1.1-project-structure",
    description="Initialize project structure",
    files=["README.md", "requirements.txt"],
    acceptance=[
        {"type": "file_exists", "paths": ["README.md"]},
        {"type": "tests_pass"}
    ]
)

# Update status
task.status = TaskStatus.IN_PROGRESS
task.attempts += 1

# Check completion
if task.status == TaskStatus.COMPLETED:
    print(f"Task {task.id} done!")
```

## Performance Notes

- **Config**: Load once at startup, cache in memory
- **Logger**: Reuse logger instances (don't create new each time)
- **Models**: Pydantic validation has overhead, but acceptable for this use case

## Security Notes

- **Config**: Never log API keys, sanitize in logging output
- **Logger**: Be careful with `exc_info=True` (could leak sensitive data)
- **Models**: Validate all untrusted input (workplan files)

## Future Considerations

- Add config hot-reload support
- Add log rotation for long-running agents
- Add model serialization for state persistence
- Add config merging (defaults + user overrides)
