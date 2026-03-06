#!/bin/bash
set -e
TIMEOUT=120
echo "=== SprintBench Task Validator ==="
echo "Task: task-10 (Code Review Pass)"

echo "Running full test suite..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/" -v --tb=short 2>&1

echo "PASS"
exit 0
