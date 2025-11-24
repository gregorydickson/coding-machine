"""Tests for logging module."""
import pytest
import logging
from pathlib import Path
import tempfile
import os


def test_imports():
    """Test that logger module can be imported."""
    from src.agent.logger import setup_logging, get_logger
    assert setup_logging is not None
    assert get_logger is not None


def test_get_logger_returns_logger():
    """Test get_logger returns a logger instance."""
    from src.agent.logger import get_logger

    logger = get_logger("test_component")
    assert logger is not None
    assert isinstance(logger, logging.Logger)


def test_get_logger_creates_named_logger():
    """Test get_logger creates logger with correct name."""
    from src.agent.logger import get_logger

    logger = get_logger("config")
    assert "config" in logger.name


def test_logger_info_level(capsys):
    """Test logger outputs INFO level messages."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="INFO")
    logger = get_logger("test")
    logger.info("Test message")

    captured = capsys.readouterr()
    assert "Test message" in captured.err or "Test message" in captured.out


def test_logger_debug_level_filtered_by_default(capsys):
    """Test DEBUG messages are filtered when level is INFO."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="INFO")
    logger = get_logger("test")
    logger.debug("Debug message")

    captured = capsys.readouterr()
    # Debug message should NOT appear when level is INFO
    assert "Debug message" not in captured.err and "Debug message" not in captured.out


def test_logger_debug_level_shown_when_enabled(capsys):
    """Test DEBUG messages appear when debug level is enabled."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="DEBUG")
    logger = get_logger("test")
    logger.debug("Debug message")

    captured = capsys.readouterr()
    assert "Debug message" in captured.err or "Debug message" in captured.out


def test_logger_writes_to_file():
    """Test logger writes messages to file."""
    from src.agent.logger import setup_logging, get_logger

    with tempfile.NamedTemporaryFile(mode='w', suffix='.log', delete=False) as f:
        temp_log = f.name

    try:
        setup_logging(log_file=temp_log, log_level="INFO", console=False)
        logger = get_logger("test")
        logger.info("File test message")

        # Force flush
        for handler in logger.handlers:
            handler.flush()
        for handler in logging.getLogger().handlers:
            handler.flush()

        # Read the log file
        with open(temp_log, 'r') as f:
            content = f.read()

        assert "File test message" in content
    finally:
        if os.path.exists(temp_log):
            os.unlink(temp_log)


def test_logger_format_includes_timestamp(capsys):
    """Test logger output includes timestamp."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="INFO")
    logger = get_logger("test")
    logger.info("Timestamp test")

    captured = capsys.readouterr()
    output = captured.err + captured.out

    # Should contain timestamp-like pattern (e.g., 2025-01-15 or similar)
    # We check for bracket format like [2025-01-15 HH:MM:SS] or similar
    assert "[" in output and "]" in output


def test_logger_format_includes_level(capsys):
    """Test logger output includes log level."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="INFO")
    logger = get_logger("test")
    logger.info("Level test")

    captured = capsys.readouterr()
    output = captured.err + captured.out

    assert "INFO" in output


def test_logger_format_includes_component(capsys):
    """Test logger output includes component name."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="INFO")
    logger = get_logger("my_component")
    logger.info("Component test")

    captured = capsys.readouterr()
    output = captured.err + captured.out

    assert "my_component" in output


def test_logger_error_level(capsys):
    """Test logger outputs ERROR level messages."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="ERROR")
    logger = get_logger("test")
    logger.error("Error message")

    captured = capsys.readouterr()
    output = captured.err + captured.out

    assert "Error message" in output
    assert "ERROR" in output


def test_logger_warning_level(capsys):
    """Test logger outputs WARNING level messages."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="WARNING")
    logger = get_logger("test")
    logger.warning("Warning message")

    captured = capsys.readouterr()
    output = captured.err + captured.out

    assert "Warning message" in output
    assert "WARNING" in output


def test_multiple_loggers_have_same_config():
    """Test multiple loggers share the same configuration."""
    from src.agent.logger import setup_logging, get_logger

    # Setup with console enabled so handlers are created
    setup_logging(console=True, log_level="INFO")

    logger1 = get_logger("component1")
    logger2 = get_logger("component2")

    # Both should have same log level (inherited from root)
    # Handlers are on root logger, not individual loggers
    root_logger = logging.getLogger()
    assert len(root_logger.handlers) > 0
    assert logger1.level == logging.NOTSET  # Child loggers inherit from root
    assert logger2.level == logging.NOTSET


def test_setup_logging_creates_log_directory():
    """Test setup_logging creates log directory if it doesn't exist."""
    from src.agent.logger import setup_logging

    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "logs" / "test.log"

        # Directory shouldn't exist yet
        assert not log_path.parent.exists()

        setup_logging(log_file=str(log_path), console=False)

        # Directory should now exist
        assert log_path.parent.exists()


def test_setup_logging_accepts_valid_levels():
    """Test setup_logging accepts all valid log levels."""
    from src.agent.logger import setup_logging

    for level in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
        setup_logging(console=False, log_level=level)
        # Should not raise an error


def test_logger_format_is_readable(capsys):
    """Test logger output format is readable and well-structured."""
    from src.agent.logger import setup_logging, get_logger

    setup_logging(console=True, log_level="INFO")
    logger = get_logger("config")
    logger.info("Configuration loaded successfully")

    captured = capsys.readouterr()
    output = captured.err + captured.out

    # Should have a timestamp, level, component, and message
    # Example format: [2025-01-15 10:30:45] [INFO] [config] Configuration loaded successfully
    assert "config" in output
    assert "INFO" in output
    assert "Configuration loaded successfully" in output
