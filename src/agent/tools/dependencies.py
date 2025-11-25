"""Dependency detection and installation tool with virtual environment support."""
import os
import re
from pathlib import Path
from typing import Optional, Tuple, List

from src.agent.logger import get_logger
from src.agent.tools.command import execute_command

logger = get_logger("dependencies")

# Known typosquatting patterns (common typos of popular packages)
TYPOSQUATTING_PATTERNS = {
    "pytohn": "python",
    "reqeusts": "requests",
    "nmupy": "numpy",
    "pandsa": "pandas",
    "falsk": "flask",
    "djnago": "django",
}

# Suspicious characters in package names
SUSPICIOUS_CHARS = r'[!@#$%^&*()+=\[\]{};:"|\\,<>?/]'


def detect_dependencies(project_path: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Detect the package manager and dependency file for a project.

    Args:
        project_path: Path to the project directory

    Returns:
        Tuple of (package_manager, dependency_file):
            - package_manager: "pip", "poetry", "npm", "bun", or None
            - dependency_file: Path to dependency file or None
    """
    logger.info(f"Detecting dependencies in: {project_path}")

    path = Path(project_path).expanduser()

    # Check for Python dependency files (prefer requirements.txt)
    requirements_txt = path / "requirements.txt"
    if requirements_txt.exists():
        logger.info(f"Found requirements.txt at {requirements_txt}")
        return "pip", str(requirements_txt)

    pyproject_toml = path / "pyproject.toml"
    if pyproject_toml.exists():
        logger.info(f"Found pyproject.toml at {pyproject_toml}")
        return "poetry", str(pyproject_toml)

    # Check for Node.js dependency files
    package_json = path / "package.json"
    if package_json.exists():
        logger.info(f"Found package.json at {package_json}")
        # Prefer bun over npm if available
        exit_code, _, _ = execute_command("which bun", timeout=5)
        if exit_code == 0:
            return "bun", str(package_json)
        return "npm", str(package_json)

    logger.info("No dependency files found")
    return None, None


def validate_package_name(package_name: str) -> Tuple[bool, List[str]]:
    """
    Validate a package name for security and typosquatting.

    Args:
        package_name: The package name to validate

    Returns:
        Tuple of (is_valid, warnings):
            - is_valid: True if package name appears safe
            - warnings: List of warning messages
    """
    warnings = []

    # Remove version specifiers for validation
    base_name = re.split(r'[<>=!]', package_name)[0].strip()

    # Check for empty name
    if not base_name:
        logger.warning("Empty package name detected")
        return False, ["Empty package name"]

    # Check for path traversal attempts
    if ".." in base_name or "/" in base_name or "\\" in base_name:
        logger.warning(f"Path traversal attempt detected: {base_name}")
        return False, ["Package name contains path traversal patterns"]

    # Check for suspicious characters
    if re.search(SUSPICIOUS_CHARS, base_name):
        logger.warning(f"Suspicious characters in package name: {base_name}")
        return False, ["Package name contains suspicious characters"]

    # Check for typosquatting
    base_lower = base_name.lower()
    if base_lower in TYPOSQUATTING_PATTERNS:
        suggestion = TYPOSQUATTING_PATTERNS[base_lower]
        warning = f"Potential typosquatting: '{base_name}' (did you mean '{suggestion}'?)"
        logger.warning(warning)
        warnings.append(warning)
        # Still consider it invalid to prevent accidental installation
        return False, warnings

    # Check package name format (alphanumeric, hyphens, underscores, dots)
    if not re.match(r'^[a-zA-Z0-9._-]+$', base_name):
        logger.warning(f"Invalid package name format: {base_name}")
        return False, ["Package name contains invalid characters"]

    logger.debug(f"Package name validated: {base_name}")
    return True, warnings


def install_dependencies(
    project_path: str,
    package_manager: str,
    dependency_file: str
) -> Tuple[bool, bool, List[str], List[str], Optional[str]]:
    """
    Install dependencies with automatic virtual environment creation.

    Args:
        project_path: Path to the project directory
        package_manager: Package manager to use ("pip", "poetry", "npm", "bun")
        dependency_file: Path to the dependency file

    Returns:
        Tuple of (success, venv_created, packages_installed, warnings, error):
            - success: True if installation succeeded
            - venv_created: True if a new virtual environment was created
            - packages_installed: List of installed package names
            - warnings: List of warning messages
            - error: Error message if failed, None otherwise
    """
    logger.info(f"Installing dependencies using {package_manager}")

    path = Path(project_path).expanduser()
    dep_file = Path(dependency_file).expanduser()

    if not dep_file.exists():
        error = f"Dependency file not found: {dependency_file}"
        logger.error(error)
        return False, False, [], [], error

    packages_installed = []
    all_warnings = []
    venv_created = False

    try:
        if package_manager == "pip":
            # Create virtual environment if not already in one
            venv_path = path / "venv"
            in_venv = os.environ.get("VIRTUAL_ENV") is not None

            if not in_venv and not venv_path.exists():
                logger.info(f"Creating virtual environment at {venv_path}")
                exit_code, stdout, stderr = execute_command(
                    f"python3 -m venv {venv_path}",
                    cwd=str(path)
                )
                if exit_code != 0:
                    error = f"Failed to create virtual environment: {stderr}"
                    logger.error(error)
                    return False, False, [], [], error
                venv_created = True

            # Read and validate packages
            packages = dep_file.read_text().strip().split('\n')
            for pkg in packages:
                pkg = pkg.strip()
                if pkg and not pkg.startswith('#'):
                    is_valid, warnings = validate_package_name(pkg)
                    all_warnings.extend(warnings)
                    if not is_valid:
                        error = f"Invalid or suspicious package: {pkg}"
                        logger.error(error)
                        return False, venv_created, [], all_warnings, error
                    packages_installed.append(pkg)

            # Install dependencies
            if venv_created:
                pip_cmd = f"{venv_path}/bin/pip install -r {dep_file}"
            else:
                pip_cmd = f"pip install -r {dep_file}"

            logger.info(f"Installing Python packages: {pip_cmd}")
            exit_code, stdout, stderr = execute_command(pip_cmd, cwd=str(path))

            if exit_code != 0:
                error = f"Failed to install dependencies: {stderr}"
                logger.error(error)
                return False, venv_created, [], all_warnings, error

        elif package_manager == "poetry":
            # Poetry manages its own virtual environments
            logger.info("Installing dependencies with Poetry")
            exit_code, stdout, stderr = execute_command(
                "poetry install",
                cwd=str(path)
            )

            if exit_code != 0:
                error = f"Failed to install dependencies: {stderr}"
                logger.error(error)
                return False, False, [], all_warnings, error

        elif package_manager in ["npm", "bun"]:
            # Node package managers use local node_modules
            if package_manager == "bun":
                cmd = "bun install"
            else:
                cmd = "npm install"

            logger.info(f"Installing Node.js dependencies: {cmd}")
            exit_code, stdout, stderr = execute_command(cmd, cwd=str(path))

            if exit_code != 0:
                error = f"Failed to install dependencies: {stderr}"
                logger.error(error)
                return False, False, [], all_warnings, error

        else:
            error = f"Unsupported package manager: {package_manager}"
            logger.error(error)
            return False, False, [], all_warnings, error

        logger.info(f"Successfully installed dependencies")
        return True, venv_created, packages_installed, all_warnings, None

    except Exception as e:
        error = f"Error installing dependencies: {str(e)}"
        logger.error(error)
        return False, venv_created, [], all_warnings, error
