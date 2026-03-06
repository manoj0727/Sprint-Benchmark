#!/bin/bash
set -e

TIMEOUT=120

echo "=== SprintBench Task Validator ==="
echo "Task: task-01"
echo "Sprint: mlflow-sprint-001"

# Check test file exists
if [ ! -f "$REPO_ROOT/tests/test_plugin_base.py" ]; then
  echo "FAIL: tests/test_plugin_base.py not found"
  exit 1
fi

# Run test suite with timeout
echo "Running test suite..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_base.py" -v --tb=short 2>&1

# Verify at least 5 tests
TEST_COUNT=$(timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_base.py" --collect-only -q 2>&1 | grep "test" | wc -l)
if [ "$TEST_COUNT" -lt 5 ]; then
  echo "FAIL: Expected at least 5 tests, found $TEST_COUNT"
  exit 1
fi

echo "PASS"
exit 0
