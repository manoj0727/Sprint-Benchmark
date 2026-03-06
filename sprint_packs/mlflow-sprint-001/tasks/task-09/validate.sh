#!/bin/bash
set -e
TIMEOUT=120
echo "=== SprintBench Task Validator ==="
echo "Task: task-09"

echo "Running performance tests..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_performance.py" -v --tb=short 2>&1

echo "Running full test suite..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/" -v --tb=short 2>&1

echo "PASS"
exit 0
