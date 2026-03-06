"""Layer 1: Automated functional scoring - tests pass, no regressions, CI green."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from sprintbench.models import FunctionalScore


class FunctionalScorer:
    """Runs test suites and checks for regressions."""

    def __init__(self, workdir: Path, baseline_test_command: str = "pytest"):
        self.workdir = workdir
        self.baseline_test_command = baseline_test_command

    def run_tests(self, command: str | None = None) -> tuple[int, int, str]:
        """Run a test command. Returns (passed, total, raw_output)."""
        cmd = command or self.baseline_test_command
        try:
            result = subprocess.run(
                [*cmd.split(), "--tb=short", "-q"],
                cwd=self.workdir,
                capture_output=True,
                text=True,
                timeout=300,
            )
            output = result.stdout + result.stderr
            passed, total = self._parse_pytest_output(output)
            return passed, total, output
        except subprocess.TimeoutExpired:
            return 0, 0, "Test run timed out"
        except FileNotFoundError:
            return 0, 0, f"Command not found: {cmd}"

    def _parse_pytest_output(self, output: str) -> tuple[int, int]:
        """Parse pytest output to extract pass/total counts."""
        for line in reversed(output.strip().splitlines()):
            line = line.strip()
            # Match patterns like "5 passed", "3 failed, 2 passed"
            passed = 0
            failed = 0
            total = 0
            if "passed" in line or "failed" in line:
                parts = line.split(",")
                for part in parts:
                    part = part.strip()
                    if "passed" in part:
                        try:
                            passed = int(part.split()[0])
                        except (ValueError, IndexError):
                            pass
                    elif "failed" in part:
                        try:
                            failed = int(part.split()[0])
                        except (ValueError, IndexError):
                            pass
                total = passed + failed
                if total > 0:
                    return passed, total
        return 0, 0

    def check_regressions(
        self, baseline_passed: int, baseline_total: int, current_passed: int, current_total: int
    ) -> int:
        """Count regressions: tests that passed before but fail now."""
        if baseline_total == 0:
            return 0
        # Simplified: regressions = decrease in pass count (conservative estimate)
        return max(0, baseline_passed - current_passed)

    def score(
        self,
        task_test_commands: list[str] | None = None,
        baseline_passed: int = 0,
        baseline_total: int = 0,
    ) -> FunctionalScore:
        """Compute the full functional score."""
        # Run baseline suite
        current_passed, current_total, _ = self.run_tests()

        # Run task-specific tests
        task_passed = 0
        task_total = 0
        if task_test_commands:
            for cmd in task_test_commands:
                p, t, _ = self.run_tests(cmd)
                task_passed += p
                task_total += t

        total_passed = current_passed + task_passed
        total_tests = current_total + task_total
        regressions = self.check_regressions(
            baseline_passed, baseline_total, current_passed, current_total
        )

        ci_green = regressions == 0 and current_passed == current_total

        if total_tests == 0:
            raw_score = 0.0
        else:
            raw_score = total_passed / total_tests

        # Penalize regressions heavily
        regression_penalty = min(1.0, regressions * 0.1)
        score = max(0.0, raw_score - regression_penalty)

        return FunctionalScore(
            tests_passed=total_passed,
            tests_total=total_tests,
            regressions=regressions,
            ci_green=ci_green,
            score=round(score, 4),
        )
