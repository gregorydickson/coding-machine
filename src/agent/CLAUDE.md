# Agent Core Module - Long-Term Memory

## Module Purpose

Core components of the autonomous coding agent:
- **config.py**: Configuration management with Pydantic
- **logger.py**: Structured logging system
- **models.py**: Core data models (Workplan, Task, TaskStatus)
- **frontmatter.py**: YAML frontmatter parser for markdown files
- **task_parser.py**: Markdown task list parser with structured acceptance criteria
- **workplan_parser.py**: Complete workplan parser (combines frontmatter + tasks)
- **workplan_validator.py**: Comprehensive workplan validation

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

### Parsing & Validation (frontmatter.py, task_parser.py, workplan_parser.py, workplan_validator.py)

**Pattern**: Layered parsing with validation

```python
# Layer 1: Parse frontmatter
from src.agent.frontmatter import parse_frontmatter
metadata, remaining = parse_frontmatter(content)

# Layer 2: Parse tasks
from src.agent.task_parser import parse_tasks
tasks = parse_tasks(remaining)

# Layer 3: Combine into Workplan
from src.agent.workplan_parser import parse_workplan
workplan = parse_workplan("path/to/workplan.md")

# Layer 4: Validate
from src.agent.workplan_validator import WorkplanValidator
validator = WorkplanValidator()
result = validator.validate(workplan)
```

**Why**:
- Separation of concerns (each parser has one job)
- Easy to test each layer independently
- Reusable components

**Key Behaviors**:
- **frontmatter.py**: Handles both `---\nkey: value\n---` and `---\n```yaml\n...\n```\n---` formats
- **task_parser.py**: Extracts tasks from markdown lists, parses YAML acceptance criteria
- **workplan_parser.py**: Required fields (id, title, base_directory), defaults for optional fields
- **workplan_validator.py**: Checks for duplicate IDs, missing dependencies, circular deps, valid acceptance criteria

**Critical Bug Fix**: Frontmatter parser must distinguish between frontmatter ```yaml blocks and task content ```yaml blocks. Check for exact pattern `---\n\`\`\`yaml` at start, not just presence of ```yaml anywhere in first 200 chars.

**Validation Strategy**:
- **Duplicate IDs**: Build set, check for duplicates
- **Missing dependencies**: Build set of valid IDs, check all deps exist
- **Circular dependencies**: DFS with recursion stack tracking
- **Acceptance criteria**: Validate type field and known types (file_exists, tests_pass, command_succeeds, content_contains)

## Future Considerations

- Add config hot-reload support
- Add log rotation for long-running agents
- Add model serialization for state persistence
- Add config merging (defaults + user overrides)
- Add support for more acceptance criterion types
