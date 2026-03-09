"""
Utility functions: file I/O, backup, path resolution.
"""

import os
import shutil
from pathlib import Path
from typing import List, Optional


def resolve_file_path(file_name: str, input_dir: str, working_dir: str = None) -> str:
    """
    Resolve a file path relative to input_dir or absolute.

    Args:
        file_name: File name or relative path (e.g., 'top.sv', 'subsystem/cpu.sv')
        input_dir: Base input directory
        working_dir: Current working directory (used for relative paths)

    Returns:
        Absolute path to the file
    """
    if os.path.isabs(file_name):
        return file_name

    # Try relative to input_dir
    candidate = os.path.join(input_dir, file_name)
    if os.path.isfile(candidate):
        return os.path.abspath(candidate)

    # Try relative to working directory
    if working_dir:
        candidate = os.path.join(working_dir, file_name)
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)

    # Return best guess (input_dir first)
    return os.path.abspath(os.path.join(input_dir, file_name))


def read_file(file_path: str) -> str:
    """Read file content."""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            return f.read()
    except IOError as e:
        raise IOError(f"Cannot read {file_path}: {e}")


def write_file(file_path: str, content: str, backup_old: bool = False):
    """
    Write content to file.

    Args:
        file_path: Path to write to
        content: Content to write
        backup_old: If True and file exists, create .bak backup
    """
    # Create directory if needed
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    # Backup existing file
    if backup_old and os.path.exists(file_path):
        backup_path = file_path + '.bak'
        shutil.copy2(file_path, backup_path)

    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
    except IOError as e:
        raise IOError(f"Cannot write {file_path}: {e}")


def ensure_output_dir(output_dir: Optional[str], input_dir: str = None) -> str:
    """
    Ensure output directory exists and is valid.

    Args:
        output_dir: Output directory path (None for in-place)
        input_dir: Used if output_dir is None

    Returns:
        Absolute path to output directory (or input_dir if None)
    """
    if output_dir is None:
        return os.path.abspath(input_dir) if input_dir else os.getcwd()

    output_dir = os.path.abspath(output_dir)
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def get_relative_output_path(input_file_path: str, input_dir: str, output_dir: str) -> str:
    """
    Get output path preserving relative structure.

    If input is 'input_dir/subsys/top.sv', output is 'output_dir/subsys/top.sv'
    """
    input_file_path = os.path.abspath(input_file_path)
    input_dir = os.path.abspath(input_dir)

    relative_path = os.path.relpath(input_file_path, input_dir)
    output_path = os.path.join(output_dir, relative_path)
    return os.path.abspath(output_path)
