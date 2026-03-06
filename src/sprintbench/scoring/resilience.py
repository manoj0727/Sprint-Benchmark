"""Layer 3: Resilience scoring via mutation testing and fuzzing."""

from __future__ import annotations

import subprocess
import re
from pathlib import Path

from sprintbench.models import ResilienceScore


class ResilienceScorer:
    """Evaluates test resilience through mutation testing and fuzzing."""

    def __init__(self, workdir: Path):
        self.workdir = workdir

    def run_mutation_testing(self, source_dirs: list[str], test_command: str = "pytest") -> float:
        """Run mutation testing using mutmut. Returns mutation kill rate (0-1)."""
        try:
            # Check if mutmut is available
            subprocess.run(
                ["mutmut", "--version"],
                capture_output=True,
                text=True,
                cwd=self.workdir,
            )
        except FileNotFoundError:
            return 0.0  # mutmut not installed, skip

        for source_dir in source_dirs:
            try:
                result = subprocess.run(
                    ["mutmut", "run", "--paths-to-mutate", source_dir, "--no-progress"],
                    capture_output=True,
                    text=True,
                    cwd=self.workdir,
                    timeout=600,
                )
                return self._parse_mutmut_output(result.stdout + result.stderr)
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
                continue

        return 0.0

    def _parse_mutmut_output(self, output: str) -> float:
        """Parse mutmut output to get kill rate."""
        killed = 0
        survived = 0
        for line in output.splitlines():
            if "killed" in line.lower():
                match = re.search(r"(\d+)", line)
                if match:
                    killed = int(match.group(1))
            if "survived" in line.lower():
                match = re.search(r"(\d+)", line)
                if match:
                    survived = int(match.group(1))
        total = killed + survived
        if total == 0:
            return 0.0
        return killed / total

    def run_fuzzing(self, fuzz_targets: list[str], duration_seconds: int = 30) -> int:
        """Run hypothesis-based property tests or basic fuzzing. Returns failure count."""
        failures = 0
        for target in fuzz_targets:
            try:
                result = subprocess.run(
                    ["python", "-m", "pytest", target, "-x", "--tb=short", "-q"],
                    capture_output=True,
                    text=True,
                    cwd=self.workdir,
                    timeout=duration_seconds + 30,
                )
                if result.returncode != 0:
                    failures += 1
            except (subprocess.TimeoutExpired, FileNotFoundError):
                continue
        return failures

    def score(
        self,
        source_dirs: list[str] | None = None,
        fuzz_targets: list[str] | None = None,
        test_command: str = "pytest",
    ) -> ResilienceScore:
        """Compute the resilience score."""
        mutation_score = 0.0
        if source_dirs:
            mutation_score = self.run_mutation_testing(source_dirs, test_command)

        fuzz_failures = 0
        if fuzz_targets:
            fuzz_failures = self.run_fuzzing(fuzz_targets)

        # Fuzz penalty: each failure reduces score
        fuzz_penalty = min(1.0, fuzz_failures * 0.15)
        overall = max(0.0, mutation_score - fuzz_penalty) if source_dirs else 0.0

        return ResilienceScore(
            mutation_score=round(mutation_score, 4),
            fuzz_failures=fuzz_failures,
            score=round(overall, 4),
        )
