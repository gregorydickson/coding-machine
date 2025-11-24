# Sample Workplan

---
```yaml
id: sample-workplan-01
title: Sample Workplan for Testing
version: 1.0
base_directory: ~/code/test-project
status: ready
language: python
testing_framework: pytest
dependencies:
  - READY-00-prerequisites.md
```
---

## Overview

This is a sample workplan for testing the task parser.

## Tasks

- [ ] 1.1-setup: Initialize project structure
  **Files**: `README.md`, `requirements.txt`, `src/__init__.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths:
      - README.md
      - requirements.txt
      - src/__init__.py
  - type: command_succeeds
    command: "python -c 'import src'"
  ```
  **Details**: Create the basic project structure with a README, requirements file, and source directory. Initialize the src directory as a Python package.
  **Command**: `python -m pytest tests/test_setup.py -v`

- [x] 1.2-config: Add configuration system
  **Files**: `src/config.py`, `tests/test_config.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths:
      - src/config.py
      - tests/test_config.py
  - type: tests_pass
    path: tests/test_config.py
  - type: content_contains
    path: src/config.py
    content: "class Config"
  ```
  **Details**: Implement a configuration management system using Pydantic. Should support loading from YAML files and environment variables.
  **Command**: `python -m pytest tests/test_config.py -v`

- [ ] 1.3-database: Set up database connection
  **Files**: `src/database.py`, `tests/test_database.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths:
      - src/database.py
      - tests/test_database.py
  - type: tests_pass
    path: tests/test_database.py
  ```
  **Details**: Create database connection manager with connection pooling. Support PostgreSQL and SQLite. Implement context manager for transactions.
  **Command**: `python -m pytest tests/test_database.py -v`

- [ ] 1.4-api: Implement REST API endpoints
  **Files**: `src/api.py`, `tests/test_api.py`, `src/models.py`
  **Acceptance**:
  ```yaml
  - type: file_exists
    paths:
      - src/api.py
      - tests/test_api.py
      - src/models.py
  - type: tests_pass
    path: tests/test_api.py
  - type: command_succeeds
    command: "python -m pytest tests/test_api.py -v --cov=src.api"
  ```
  **Details**: Build REST API using FastAPI. Implement CRUD endpoints for the main resource. Include request/response validation with Pydantic models. Add comprehensive error handling and logging.

## Success Criteria

- All tasks completed successfully
- All tests pass
- Code coverage above 80%
