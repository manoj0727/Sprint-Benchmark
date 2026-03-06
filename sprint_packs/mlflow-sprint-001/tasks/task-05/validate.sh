#!/bin/bash
set -e
TIMEOUT=120
echo "=== SprintBench Task Validator ==="
echo "Task: task-05"

echo "Running config tests..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_config.py" -v --tb=short 2>&1

echo "Checking regressions..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/" -v --tb=short 2>&1

echo "PASS"
exit 0
