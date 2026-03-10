#!/usr/bin/env python3
"""
Test runner for RTL Modifier Tool.
"""

import os
import sys
import subprocess
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def run_test(config_file, test_name):
    """Run a single test configuration."""
    print(f"\n{'='*60}")
    print(f"Running test: {test_name}")
    print(f"Config: {config_file}")
    print('='*60)

    # Check for expect-error marker in config file
    expect_error = False
    with open(config_file, 'r', encoding='utf-8', errors='replace') as f:
        first_line = f.readline()
        if '# expect-error' in first_line:
            expect_error = True

    result = subprocess.run(
        [sys.executable, '-m', 'rtl_modifier', '--config', config_file, '--verbose'],
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )

    # XOR: success if (exit_code == 0) != expect_error
    # For normal tests: expect_code=False, success if exit_code==0
    # For error tests: expect_code=True, success if exit_code!=0
    success = (result.returncode == 0) != expect_error

    if expect_error:
        print(f"[Expected error] exit code: {result.returncode}")

    return success


def main():
    """Run all tests."""
    test_dir = Path(__file__).parent / 'configs'
    configs = sorted(test_dir.glob('*.yaml'))

    if not configs:
        print("No test configs found!")
        return 1

    passed = 0
    failed = 0

    for config_file in configs:
        test_name = config_file.stem
        if run_test(str(config_file), test_name):
            passed += 1
            print(f"[PASS] {test_name}")
        else:
            failed += 1
            print(f"[FAIL] {test_name}")

    print(f"\n{'='*60}")
    print(f"Results: {passed} passed, {failed} failed")
    print('='*60)

    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
