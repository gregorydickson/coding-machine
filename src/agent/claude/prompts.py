"""Prompt templates for TDD workflow and task execution.

This module provides prompt generation functions for different phases of the
TDD workflow (Red-Green-Refactor) and for direct implementation of non-code
tasks (DOCS/CONFIG).
"""
from src.agent.models import Task


def get_write_test_prompt(task: Task, project_state: dict) -> str:
    """Generate prompt for writing failing tests (TDD Red phase).

    Args:
        task: Task to generate test for
        project_state: Current project state context

    Returns:
        Prompt string for writing tests
    """
    files_section = ""
    if task.files:
        files_list = "\n".join(f"  - {f}" for f in task.files)
        files_section = f"\n\nFiles to work with:\n{files_list}"

    acceptance_section = ""
    if task.acceptance:
        acceptance_section = "\n\nAcceptance Criteria:\n"
        for criterion in task.acceptance:
            acceptance_section += f"  - {criterion}\n"

    project_context = ""
    if project_state:
        base_dir = project_state.get("base_directory", "")
        if base_dir:
            project_context = f"\n\nProject base directory: {base_dir}"

    return f"""You are an expert Python developer practicing Test-Driven Development (TDD).

TASK: {task.description}
{files_section}{acceptance_section}{project_context}

OBJECTIVE: Write comprehensive, failing tests (RED phase of TDD)

INSTRUCTIONS:
1. Write tests that clearly specify the expected behavior
2. Tests should fail initially (RED phase) because the implementation doesn't exist yet
3. Use pytest framework with clear test names and docstrings
4. Include edge cases and error conditions
5. Follow pytest best practices and naming conventions
6. Ensure tests are comprehensive but focused on the task requirements

OUTPUT FORMAT:
Provide the complete test file content in a markdown code block:
```python
# File: path/to/test_file.py
[test code here]
```

Remember: These tests should FAIL initially. The next step will be implementing code to make them pass.
"""


def get_implement_code_prompt(
    task: Task, test_output: str, project_state: dict
) -> str:
    """Generate prompt for implementing code to pass tests (TDD Green phase).

    Args:
        task: Task to implement
        test_output: Output from failing test run
        project_state: Current project state context

    Returns:
        Prompt string for implementation
    """
    files_section = ""
    if task.files:
        files_list = "\n".join(f"  - {f}" for f in task.files)
        files_section = f"\n\nFiles to implement:\n{files_list}"

    project_context = ""
    if project_state:
        base_dir = project_state.get("base_directory", "")
        if base_dir:
            project_context = f"\n\nProject base directory: {base_dir}"

    return f"""You are an expert Python developer practicing Test-Driven Development (TDD).

TASK: {task.description}
{files_section}{project_context}

TEST OUTPUT (failing tests):
```
{test_output}
```

OBJECTIVE: Implement the MINIMAL code to make tests pass (GREEN phase of TDD)

INSTRUCTIONS:
1. Write the simplest implementation that makes the tests pass
2. Focus on making tests pass, not on perfect code (refactoring comes next)
3. Follow the test specifications exactly
4. Use clear variable names and simple logic
5. Add type hints for function signatures
6. Include basic docstrings for public functions

OUTPUT FORMAT:
Provide the complete implementation file content in a markdown code block:
```python
# File: path/to/implementation_file.py
[implementation code here]
```

Remember: Make tests PASS with minimal code. Perfection comes in the refactor phase.
"""


def get_refactor_prompt(task: Task, current_code: str) -> str:
    """Generate prompt for refactoring code (TDD Refactor phase).

    Args:
        task: Task being refactored
        current_code: Current working implementation

    Returns:
        Prompt string for refactoring
    """
    return f"""You are an expert Python developer practicing Test-Driven Development (TDD).

TASK: {task.description}

CURRENT IMPLEMENTATION:
```python
{current_code}
```

OBJECTIVE: Refactor the code to improve quality while keeping tests passing (REFACTOR phase of TDD)

INSTRUCTIONS:
1. Improve code quality, readability, and maintainability
2. Apply SOLID principles and design patterns where appropriate
3. Eliminate code duplication (DRY principle)
4. Improve naming and structure
5. Add comprehensive docstrings and type hints
6. Optimize performance if needed
7. IMPORTANT: Do not change behavior - all tests must still pass

REFACTORING CHECKLIST:
- [ ] Clear, descriptive names for functions and variables
- [ ] Proper type hints on all function signatures
- [ ] Comprehensive docstrings with Args, Returns, Raises
- [ ] No code duplication
- [ ] Simple, readable logic
- [ ] Proper error handling
- [ ] PEP 8 compliance

OUTPUT FORMAT:
Provide the refactored code in a markdown code block:
```python
# File: path/to/file.py
[refactored code here]
```

Remember: Keep all tests passing. Only improve structure and quality.
"""


def get_error_analysis_prompt(error: str, code: str, attempt: int) -> str:
    """Generate prompt for analyzing and fixing errors.

    Args:
        error: Error message or test failure output
        code: Code that produced the error
        attempt: Attempt number (1, 2, 3, etc.)

    Returns:
        Prompt string for error analysis
    """
    attempt_context = ""
    if attempt == 1:
        attempt_context = "This is the first attempt at fixing this error."
    elif attempt == 2:
        attempt_context = "This is the second attempt. The previous fix didn't work."
    else:
        attempt_context = f"This is attempt {attempt}. Previous fixes have failed. Carefully analyze the root cause."

    return f"""You are an expert Python developer debugging code.

ERROR/FAILURE:
```
{error}
```

PROBLEMATIC CODE:
```python
{code}
```

CONTEXT: {attempt_context}

OBJECTIVE: Analyze the error and provide a fix

INSTRUCTIONS:
1. Carefully read the error message and identify the root cause
2. Examine the code for syntax errors, logic errors, or incorrect assumptions
3. Consider edge cases and error conditions
4. Provide a corrected version of the code
5. Explain what was wrong and how the fix addresses it

ANALYSIS:
[Provide detailed analysis of what's wrong]

FIX:
```python
[Corrected code here]
```

EXPLANATION:
[Explain what was wrong and how the fix addresses it]
"""


def get_direct_implementation_prompt(task: Task, project_state: dict) -> str:
    """Generate prompt for direct implementation (DOCS/CONFIG tasks, skip TDD).

    Args:
        task: Task to implement directly
        project_state: Current project state context

    Returns:
        Prompt string for direct implementation
    """
    files_section = ""
    if task.files:
        files_list = "\n".join(f"  - {f}" for f in task.files)
        files_section = f"\n\nFiles to create/update:\n{files_list}"

    acceptance_section = ""
    if task.acceptance:
        acceptance_section = "\n\nAcceptance Criteria:\n"
        for criterion in task.acceptance:
            acceptance_section += f"  - {criterion}\n"

    project_context = ""
    if project_state:
        base_dir = project_state.get("base_directory", "")
        if base_dir:
            project_context = f"\n\nProject base directory: {base_dir}"

    details_section = ""
    if task.details:
        details_section = f"\n\nDetails:\n{task.details}"

    return f"""You are an expert technical writer and configuration specialist.

TASK: {task.description}
{files_section}{acceptance_section}{project_context}{details_section}

OBJECTIVE: Create or update the specified files to complete this task

INSTRUCTIONS:
1. Create clear, well-structured content
2. Follow best practices for the file type (Markdown, YAML, JSON, etc.)
3. Ensure accuracy and completeness
4. Use proper formatting and organization
5. Include examples where helpful

For documentation:
- Use clear headings and structure
- Include code examples with proper formatting
- Be concise but thorough
- Use proper Markdown syntax

For configuration files:
- Follow the standard format for the file type
- Include comments explaining options
- Use sensible default values
- Ensure valid syntax

OUTPUT FORMAT:
Provide the complete file content in appropriate markdown code blocks:
```markdown
# File: path/to/doc.md
[content here]
```

or

```yaml
# File: path/to/config.yaml
[content here]
```

Make the content production-ready and complete.
"""
