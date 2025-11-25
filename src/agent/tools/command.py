"""Command execution tool for running shell commands safely."""
import subprocess
from typing import Optional, Tuple

from src.agent.logger import get_logger

logger = get_logger("command")


def execute_command(
    command: str,
    cwd: Optional[str] = None,
    timeout: int = 300
) -> Tuple[int, str, str]:
    """
    Execute a shell command and return the results.

    Args:
        command: The shell command to execute
        cwd: Working directory for command execution (optional)
        timeout: Timeout in seconds (default: 300)

    Returns:
        Tuple of (exit_code, stdout, stderr):
            - exit_code: Command exit code (0 for success)
            - stdout: Standard output from command
            - stderr: Standard error from command
    """
    logger.info(f"Executing command: {command}", extra={"cwd": cwd, "timeout": timeout})

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd
        )

        logger.info(
            f"Command completed with exit code {result.returncode}",
            extra={
                "exit_code": result.returncode,
                "stdout_length": len(result.stdout),
                "stderr_length": len(result.stderr)
            }
        )

        # Log stdout/stderr if present
        if result.stdout:
            logger.debug(f"Command stdout:\n{result.stdout[:1000]}")  # Limit log size
        if result.stderr:
            logger.debug(f"Command stderr:\n{result.stderr[:1000]}")  # Limit log size

        return result.returncode, result.stdout, result.stderr

    except subprocess.TimeoutExpired as e:
        error_msg = f"Command timed out after {timeout} seconds"
        logger.error(error_msg)
        return -1, "", error_msg

    except FileNotFoundError as e:
        error_msg = f"Command not found: {command}"
        logger.error(error_msg)
        return -1, "", error_msg

    except Exception as e:
        error_msg = f"Error executing command: {str(e)}"
        logger.error(error_msg)
        return -1, "", error_msg
