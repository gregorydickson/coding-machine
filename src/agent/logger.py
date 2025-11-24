"""Structured logging module for the autonomous coding agent.

This module provides a consistent logging interface similar to Claude Code's output format.
All log messages include timestamp, level, component name, and message.
"""
import logging
import sys
from pathlib import Path
from typing import Optional


# Global flag to track if logging has been configured
_logging_configured = False


class ComponentFormatter(logging.Formatter):
    """Custom formatter that outputs logs in a readable format.

    Format: [YYYY-MM-DD HH:MM:SS] [LEVEL] [component] message
    """

    def format(self, record: logging.LogRecord) -> str:
        """Format the log record with timestamp, level, component, and message.

        Args:
            record: The log record to format

        Returns:
            Formatted log string
        """
        # Extract component name from logger name
        # Logger names are like "agent.component" - we want just "component"
        component = record.name.split('.')[-1] if '.' in record.name else record.name

        # Format: [timestamp] [level] [component] message
        timestamp = self.formatTime(record, datefmt='%Y-%m-%d %H:%M:%S')
        level = record.levelname
        message = record.getMessage()

        formatted = f"[{timestamp}] [{level}] [{component}] {message}"

        # Add exception info if present
        if record.exc_info:
            formatted += "\n" + self.formatException(record.exc_info)

        return formatted


def setup_logging(
    log_file: Optional[str] = None,
    log_level: str = "INFO",
    console: bool = True
) -> None:
    """Configure the logging system.

    This should be called once at application startup. It configures the root logger
    with appropriate handlers and formatters.

    Args:
        log_file: Path to log file (optional). If provided, logs will be written to file.
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        console: Whether to output logs to console (default: True)
    """
    global _logging_configured

    # Get root logger
    root_logger = logging.getLogger()

    # Clear any existing handlers to avoid duplicates
    root_logger.handlers.clear()

    # Set log level
    level = getattr(logging, log_level.upper())
    root_logger.setLevel(level)

    # Create formatter
    formatter = ComponentFormatter()

    # Add console handler if requested
    if console:
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

    # Add file handler if log file specified
    if log_file:
        log_path = Path(log_file).expanduser()

        # Create directory if it doesn't exist
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_path)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    _logging_configured = True


def get_logger(component: str) -> logging.Logger:
    """Get a logger for a specific component.

    Args:
        component: Name of the component (e.g., "config", "executor", "claude")

    Returns:
        Logger instance configured for the component
    """
    # Ensure logging is configured
    if not _logging_configured:
        setup_logging()

    # Create logger with agent namespace
    logger_name = f"agent.{component}"
    return logging.getLogger(logger_name)
