#!/bin/bash
set -e
TIMEOUT=120
echo "=== SprintBench Task Validator ==="
echo "Task: task-02"

if [ ! -f "$REPO_ROOT/mlflow/plugins/registry.py" ]; then
  echo "FAIL: registry.py not found"
  exit 1
fi

echo "Running test suite..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_registry.py" -v --tb=short 2>&1

echo "Checking regressions..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_base.py" -v --tb=short 2>&1

echo "PASS"
exit 0
