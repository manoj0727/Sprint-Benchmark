#!/bin/bash
set -e
TIMEOUT=120
echo "=== SprintBench Task Validator ==="
echo "Task: task-08"

if [ ! -f "$REPO_ROOT/mlflow/plugins/telemetry.py" ]; then
  echo "FAIL: telemetry.py not found"
  exit 1
fi

echo "Running telemetry tests..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_telemetry.py" -v --tb=short 2>&1

echo "Checking regressions..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/" -v --tb=short 2>&1

echo "PASS"
exit 0
