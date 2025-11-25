"""Test runner tool for executing tests and parsing results."""
import re
from pathlib import Path
from typing import Dict, Optional, List

from src.agent.logger import get_logger
from src.agent.tools.command import execute_command

logger = get_logger("test_runner")


def detect_test_framework(directory: str) -> str:
    """
    Detect the test framework for a project.

    Args:
        directory: Path to project directory

    Returns:
        Test framework name ("pytest" or "jest")
    """
    dir_path = Path(directory).expanduser()

    # Check for pytest indicators
    if (dir_path / "pytest.ini").exists():
        logger.info("Detected pytest via pytest.ini")
        return "pytest"

    if (dir_path / "pyproject.toml").exists():
        pyproject_content = (dir_path / "pyproject.toml").read_text()
        if "pytest" in pyproject_content or "[tool.pytest" in pyproject_content:
            logger.info("Detected pytest via pyproject.toml")
            return "pytest"

    # Check for jest indicators
    if (dir_path / "package.json").exists():
        try:
            pkg_json = (dir_path / "package.json").read_text()
            if "jest" in pkg_json:
                logger.info("Detected jest via package.json")
                return "jest"
        except Exception:
            pass

    # Check for Python test directory
    if (dir_path / "tests").exists():
        # Check if it contains Python test files
        test_files = list((dir_path / "tests").glob("test_*.py"))
        if test_files:
            logger.info("Detected pytest via tests/ directory with Python tests")
            return "pytest"

    # Default to pytest
    logger.info("No specific framework detected, defaulting to pytest")
    return "pytest"


def run_tests(
    directory: str,
    test_path: Optional[str] = None
) -> Dict:
    """
    Run tests for a project and parse results.

    Args:
        directory: Path to project directory
        test_path: Optional specific test file/directory to run

    Returns:
        Dictionary containing:
            - success: True if all tests passed
            - total: Total number of tests
            - passed: Number of passed tests
            - failed: Number of failed tests
            - errors: List of error messages
            - output: Full test output
            - framework: Test framework used
    """
    logger.info(f"Running tests in {directory}")

    dir_path = Path(directory).expanduser()

    # Detect framework
    framework = detect_test_framework(directory)

    # Build command
    if framework == "pytest":
        if test_path:
            cmd = f"python3 -m pytest {test_path} -v"
        else:
            cmd = "python3 -m pytest -v"
    elif framework == "jest":
        if test_path:
            cmd = f"npm test -- {test_path}"
        else:
            cmd = "npm test"
    else:
        logger.error(f"Unsupported test framework: {framework}")
        return {
            "success": False,
            "total": 0,
            "passed": 0,
            "failed": 0,
            "errors": [f"Unsupported framework: {framework}"],
            "output": "",
            "framework": framework
        }

    # Execute tests
    logger.info(f"Executing: {cmd}")
    exit_code, stdout, stderr = execute_command(cmd, cwd=str(dir_path), timeout=600)

    # Parse results
    if framework == "pytest":
        return _parse_pytest_output(stdout, stderr, exit_code)
    elif framework == "jest":
        return _parse_jest_output(stdout, stderr, exit_code)


def _parse_pytest_output(stdout: str, stderr: str, exit_code: int) -> Dict:
    """Parse pytest output."""
    logger.debug("Parsing pytest output")

    result = {
        "success": exit_code == 0,
        "total": 0,
        "passed": 0,
        "failed": 0,
        "errors": [],
        "output": stdout + stderr,
        "framework": "pytest"
    }

    # Extract test counts from summary line
    # Format: "===== 5 passed, 2 failed in 0.10s ====="
    summary_match = re.search(r'=+\s*(.*?)\s*in\s+[\d.]+s\s*=+', stdout)
    if summary_match:
        summary = summary_match.group(1)

        # Parse passed
        passed_match = re.search(r'(\d+)\s+passed', summary)
        if passed_match:
            result["passed"] = int(passed_match.group(1))

        # Parse failed
        failed_match = re.search(r'(\d+)\s+failed', summary)
        if failed_match:
            result["failed"] = int(failed_match.group(1))

        # Calculate total
        result["total"] = result["passed"] + result["failed"]

    # Extract error messages
    # Format: "FAILED tests/test_foo.py::test_bar - AssertionError: ..."
    error_pattern = r'FAILED\s+([^\s]+)\s+-\s+(.+?)(?=\nFAILED|\n=|$)'
    errors = re.findall(error_pattern, stdout, re.DOTALL)
    for test_name, error_msg in errors:
        # Clean up error message
        error_msg = error_msg.strip().split('\n')[0]  # First line only
        result["errors"].append(f"{test_name}: {error_msg}")

    # Handle test discovery failures
    if "ERROR" in stderr or exit_code == 4:
        if not result["errors"]:
            result["errors"].append(stderr or "Test discovery failed")

    # Handle timeout
    if exit_code == -1:
        result["errors"].append("Test execution timed out")

    logger.info(
        f"Pytest results: {result['passed']} passed, {result['failed']} failed, "
        f"{len(result['errors'])} errors"
    )

    return result


def _parse_jest_output(stdout: str, stderr: str, exit_code: int) -> Dict:
    """Parse jest output."""
    logger.debug("Parsing jest output")

    result = {
        "success": exit_code == 0,
        "total": 0,
        "passed": 0,
        "failed": 0,
        "errors": [],
        "output": stdout + stderr,
        "framework": "jest"
    }

    # Parse jest summary
    # Format: "Tests: 5 passed, 2 failed, 7 total"
    summary_match = re.search(r'Tests:\s+(.+)', stdout)
    if summary_match:
        summary = summary_match.group(1)

        passed_match = re.search(r'(\d+)\s+passed', summary)
        if passed_match:
            result["passed"] = int(passed_match.group(1))

        failed_match = re.search(r'(\d+)\s+failed', summary)
        if failed_match:
            result["failed"] = int(failed_match.group(1))

        total_match = re.search(r'(\d+)\s+total', summary)
        if total_match:
            result["total"] = int(total_match.group(1))

    # Extract failed test names
    # Look for lines starting with "●" or "FAIL"
    fail_pattern = r'[●✕]\s+(.+)'
    failures = re.findall(fail_pattern, stdout)
    result["errors"] = failures

    logger.info(
        f"Jest results: {result['passed']} passed, {result['failed']} failed"
    )

    return result
