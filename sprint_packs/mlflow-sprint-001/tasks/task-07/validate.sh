#!/bin/bash
set -e
TIMEOUT=120
echo "=== SprintBench Task Validator ==="
echo "Task: task-07"

if [ ! -f "$REPO_ROOT/mlflow/plugins/hooks.py" ]; then
  echo "FAIL: hooks.py not found"
  exit 1
fi

echo "Running integration tests..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_integration.py" -v --tb=short 2>&1

echo "Checking regressions..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/" -v --tb=short 2>&1

echo "PASS"
exit 0
