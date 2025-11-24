# Autonomous Coding Agent

An autonomous coding agent that monitors directories for workplan files (READY-*.md) and executes them using a ReACT loop with TDD workflow. The agent integrates with Claude API to autonomously implement code, run tests, and manage git repositories.

## Features

- Monitors directories for READY-*.md workplan files
- Executes tasks autonomously using Claude API
- Follows TDD methodology (Red-Green-Refactor)
- Isolated git repositories per workplan
- Budget controls and token tracking
- Automatic dependency installation in virtual environments
- Structured logging with clear output

## Architecture

```
Directory Monitor → Workplan Parser → Task Scheduler → Task Executor → Claude API
                                                              ↓
                                                    File Operations ← Git Manager
                                                              ↓
                                                         Test Runner
```

## Prerequisites

- Python 3.9 or higher
- pip package manager
- Git installed
- Anthropic API key

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd autonomous-agent
```

2. Create and activate a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure the agent:
```bash
cp config.yaml.example config.yaml
# Edit config.yaml with your settings
```

5. Set your Anthropic API key:
```bash
export ANTHROPIC_API_KEY="your-api-key-here"
```

## Usage

### Running the Agent

```bash
python -m src.agent.main
```

The agent will monitor the configured base directory for READY-*.md workplan files and execute them automatically.

### Creating a Workplan

Create a workplan file following this format:

```markdown
# Workplan: Project Name

---
```yaml
id: unique-workplan-id
title: Workplan Title
base_directory: ~/path/to/project
status: ready
language: python
testing_framework: pytest
dependencies: [pytest, requests]
```
---

## Tasks

- [ ] task-id: Task description
  **Files**: `file1.py`, `file2.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths: [file1.py]
  - type: tests_pass
    path: tests/test_file.py
  ```
```

## Configuration

Edit `config.yaml` to customize:

- `base_directory`: Where workplans are monitored
- `model_config`: Claude model selection (Haiku vs Sonnet)
- `budget_config`: Token limits and rate limiting
- `git_config`: Git workflow settings
- `dependency_config`: Dependency installation behavior
- `retry_count`: Max attempts per task
- `logging_level`: Log verbosity

## Development

### Running Tests

```bash
python -m pytest tests/ -v
```

### Running Tests with Coverage

```bash
python -m pytest tests/ -v --cov=src --cov-report=html
```

### Code Style

This project follows PEP 8 style guidelines:

```bash
black src/ tests/
flake8 src/ tests/
mypy src/
```

## Project Structure

```
autonomous-agent/
├── src/
│   └── agent/
│       ├── config.py          # Configuration management
│       ├── logger.py          # Structured logging
│       ├── models.py          # Core data models
│       ├── tools/             # File operations, commands, git
│       ├── claude/            # Claude API integration
│       └── executor/          # Task execution engine
├── tests/
│   ├── test_config.py
│   ├── test_logger.py
│   └── integration/
├── config.yaml                # User configuration
├── requirements.txt           # Python dependencies
└── README.md
```

## License

MIT License - See LICENSE file for details

## Contributing

Contributions welcome! Please follow the existing code style and include tests for new features.
