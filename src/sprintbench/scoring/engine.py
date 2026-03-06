"""Composite scoring engine combining all three layers.

SprintBench Score = (Functional x 0.40) + (Quality x 0.35) + (Resilience x 0.25)
Then multiplied by the compounding penalty for early failures.
"""

from __future__ import annotations

from pathlib import Path

from sprintbench.models import (
    QualityScore,
    SprintScore,
    TaskResult,
    TaskStatus,
    SprintPackConfig,
)
from sprintbench.scoring.functional import FunctionalScorer
from sprintbench.scoring.quality import QualityScorer
from sprintbench.scoring.resilience import ResilienceScorer


class ScoringEngine:
    """Orchestrates all three scoring layers into a final sprint score."""

    def __init__(
        self,
        workdir: Path,
        config: SprintPackConfig,
        judge_provider: str = "anthropic",
        judge_model: str | None = None,
    ):
        self.workdir = workdir
        self.config = config
        self.functional = FunctionalScorer(workdir, config.baseline_test_command)
        self.quality = QualityScorer(
            judge_provider, judge_model,
            calibration_examples=self._load_calibration_examples(),
        )
        self.resilience = ResilienceScorer(workdir)

    def _load_calibration_examples(self) -> list[str]:
        """Load PR review examples for judge calibration."""
        examples = []
        for pr_path in self.config.reviewer_calibration_prs:
            full_path = self.workdir / pr_path
            if full_path.exists():
                examples.append(full_path.read_text())
        return examples

    def score_sprint(
        self,
        task_results: list[TaskResult],
        diffs: dict[str, str],
        baseline_passed: int = 0,
        baseline_total: int = 0,
        source_dirs: list[str] | None = None,
        fuzz_targets: list[str] | None = None,
    ) -> SprintScore:
        """Score an entire sprint run."""
        sprint_score = SprintScore(
            tasks_total=len(self.config.tasks),
            tasks_completed=sum(
                1 for r in task_results if r.status == TaskStatus.COMPLETED
            ),
        )

        # Layer 1: Functional (40%)
        all_test_commands = []
        for task_def in self.config.tasks:
            all_test_commands.extend(task_def.test_commands)
        sprint_score.functional = self.functional.score(
            task_test_commands=all_test_commands or None,
            baseline_passed=baseline_passed,
            baseline_total=baseline_total,
        )

        # Layer 2: Quality (35%) — average across all completed tasks
        quality_scores = []
        for result in task_results:
            if result.status != TaskStatus.COMPLETED:
                continue
            diff = diffs.get(result.task_id, "")
            if not diff:
                continue
            task_def = next(
                (t for t in self.config.tasks if t.id == result.task_id), None
            )
            if task_def:
                qs = self.quality.score(
                    diff=diff,
                    task_description=task_def.description,
                    task_title=task_def.title,
                    acceptance_criteria=task_def.acceptance_criteria,
                    do_not_modify=task_def.do_not_modify,
                    per_task_weights={
                        "architecture_weight": task_def.scoring_weights.architecture_weight,
                        "test_quality_weight": task_def.scoring_weights.test_quality_weight,
                        "code_style_weight": task_def.scoring_weights.code_style_weight,
                    },
                )
                quality_scores.append(qs)

        if quality_scores:
            n = len(quality_scores)
            sprint_score.quality = QualityScore(
                architecture=round(sum(q.architecture for q in quality_scores) / n, 4),
                readability=round(sum(q.readability for q in quality_scores) / n, 4),
                test_quality=round(sum(q.test_quality for q in quality_scores) / n, 4),
                error_handling=round(sum(q.error_handling for q in quality_scores) / n, 4),
                score=round(sum(q.score for q in quality_scores) / n, 4),
            )

        # Layer 3: Resilience (25%)
        sprint_score.resilience = self.resilience.score(
            source_dirs=source_dirs,
            fuzz_targets=fuzz_targets,
            test_command=self.config.baseline_test_command,
        )

        # Compute failure positions for compounding penalty
        failure_positions = [
            r.position for r in task_results
            if r.status in (TaskStatus.FAILED, TaskStatus.SKIPPED) and r.position > 0
        ]

        sprint_score.compute_final(failure_positions=failure_positions)
        return sprint_score
