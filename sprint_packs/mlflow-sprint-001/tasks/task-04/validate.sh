#!/bin/bash
set -e
TIMEOUT=120
echo "=== SprintBench Task Validator ==="
echo "Task: task-04"

if [ ! -f "$REPO_ROOT/mlflow/plugins/versioning.py" ]; then
  echo "FAIL: versioning.py not found"
  exit 1
fi

echo "Running versioning tests..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_versioning.py" -v --tb=short 2>&1

echo "Checking regressions..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/" -v --tb=short 2>&1

echo "PASS"
exit 0
