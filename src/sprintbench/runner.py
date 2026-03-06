"""Core sprint runner — orchestrates the full sprint lifecycle.

Sprint phases per guide section 2.4:
- Tasks 1-2: Foundation (no deps)
- Tasks 3-4: Build (depends on 1-2)
- Task 5: PM Injection fires
- Tasks 6-7: Integration (depends on 3-5)
- Tasks 8-9: Hardening (depends on full feature)
- Task 10: Code review pass
"""

from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from sprintbench.models import (
    ReviewVerdict,
    SprintPackConfig,
    SprintScore,
    TaskDefinition,
    TaskResult,
    TaskStatus,
    TrajectoryEvent,
)
from sprintbench.agents.base import AgentAdapter
from sprintbench.pm.manager import SprintPM
from sprintbench.reviewer.reviewer import CodeReviewer
from sprintbench.scoring.engine import ScoringEngine

console = Console()


class SprintRunner:
    """Runs a complete sprint: task chain, PM changes, reviews, scoring.

    Includes full trajectory logging for the data flywheel (guide section 8.2).
    """

    def __init__(
        self,
        config: SprintPackConfig,
        agent: AgentAdapter,
        workdir: Path,
        sprint_pack_dir: Path | None = None,
        output_dir: Path | None = None,
        judge_provider: str = "anthropic",
        judge_model: str | None = None,
        skip_review: bool = False,
        skip_quality_scoring: bool = False,
        skip_resilience_scoring: bool = False,
    ):
        self.config = config
        self.agent = agent
        self.workdir = workdir
        self.sprint_pack_dir = sprint_pack_dir
        self.output_dir = output_dir or Path("sprint_results")
        self.judge_provider = judge_provider
        self.judge_model = judge_model
        self.skip_review = skip_review
        self.skip_quality_scoring = skip_quality_scoring
        self.skip_resilience_scoring = skip_resilience_scoring

        self.pm = SprintPM(config.requirement_changes)

        # Build reviewer with rubric calibration if available
        if not skip_review:
            if sprint_pack_dir and (config.reviewer_rubric or config.reviewer_calibration_prs):
                self.reviewer = CodeReviewer.from_sprint_config(
                    provider=judge_provider,
                    model=judge_model,
                    sprint_dir=sprint_pack_dir,
                    rubric_path=config.reviewer_rubric,
                    calibration_prs=config.reviewer_calibration_prs,
                )
            else:
                self.reviewer = CodeReviewer(judge_provider, judge_model)
        else:
            self.reviewer = None

        self.scoring_engine = ScoringEngine(workdir, config, judge_provider, judge_model)

        self.task_results: list[TaskResult] = []
        self.diffs: dict[str, str] = {}
        self.backlog: list[TaskDefinition] = list(config.tasks)
        self.trajectory: list[TrajectoryEvent] = []
        self.sprint_log: list[dict] = []
        self.baseline_passed = 0
        self.baseline_total = 0

    def run(self) -> SprintScore:
        """Execute the full sprint. Returns final score."""
        start_time = time.time()

        self._log_trajectory("sprint_start", data={
            "sprint_id": self.config.id,
            "sprint_name": self.config.name,
            "domain": self.config.domain,
            "version": self.config.version,
            "total_tasks": len(self.backlog),
        })

        console.print(Panel(
            f"[bold]{self.config.name}[/bold]\n{self.config.description}\n"
            f"Domain: {self.config.domain} | Tasks: {len(self.backlog)} | "
            f"Version: {self.config.version} | Difficulty: {self.config.difficulty}",
            title="SprintBench",
        ))

        # Phase 0: Setup
        self._setup_environment()
        self._capture_baseline()
        self._onboard_agent()

        # Phase 1: Execute tasks
        completed_ids: set[str] = set()
        task_queue = self._build_task_queue()
        task_position = 0

        for task in task_queue:
            task_position += 1
            elapsed = time.time() - start_time
            if elapsed > self.config.total_sprint_timeout_seconds:
                self._log("sprint", "Sprint timeout reached")
                self._log_trajectory("sprint_timeout", data={"elapsed": elapsed})
                console.print("[red]Sprint timeout reached[/red]")
                break

            # Check dependencies — soft deps per guide rule 2
            unmet = [d for d in task.depends_on if d not in completed_ids]
            if unmet:
                self._log("skip", f"Skipping {task.id}: unmet deps {unmet}")
                self._log_trajectory("task_skipped", task_id=task.id, data={"unmet_deps": unmet})
                console.print(f"  [yellow]Skipping {task.id} (unmet deps: {unmet})[/yellow]")
                self.task_results.append(TaskResult(
                    task_id=task.id,
                    status=TaskStatus.SKIPPED,
                    position=task_position,
                    error=f"Unmet dependencies: {unmet}",
                ))
                continue

            # Run setup.sh if task has one
            if task.validation.setup_script:
                self._run_task_setup(task)

            result = self._execute_task(task, task_position)
            self.task_results.append(result)

            if result.status == TaskStatus.COMPLETED:
                completed_ids.add(task.id)
                # Check for PM requirement changes
                triggered = self.pm.on_task_completed(task.id, self.backlog)
                for change in triggered:
                    notification = self.pm.format_change_notification(change)
                    console.print(Panel(notification, title="Requirements Change", style="yellow"))
                    self._log("requirement_change", notification)
                    self._log_trajectory("pm_injection", task_id=task.id, data={
                        "description": change.description[:200],
                        "affected_tasks": change.affected_tasks,
                        "new_task_count": len(change.new_tasks),
                    })
                    self.agent.handle_requirements_change(notification, self.workdir)

                # If new tasks were added, extend queue
                if any(c.new_tasks for c in triggered):
                    new_tasks = [
                        t for t in self.backlog
                        if t.id not in completed_ids
                        and not any(r.task_id == t.id for r in self.task_results)
                    ]
                    task_queue.extend(new_tasks)

        # Phase 2: Score
        console.print("\n[bold]Scoring sprint...[/bold]")
        score = self.scoring_engine.score_sprint(
            task_results=self.task_results,
            diffs=self.diffs,
            baseline_passed=self.baseline_passed,
            baseline_total=self.baseline_total,
        )

        self._log_trajectory("sprint_end", data={
            "total_duration": round(time.time() - start_time, 2),
            "final_score": score.final_score,
            "completion_rate": score.completion_rate,
            "compounding_penalty": score.compounding_penalty,
        })

        # Phase 3: Report
        self._save_results(score, time.time() - start_time)
        self._print_scorecard(score)

        return score

    def _setup_environment(self) -> None:
        """Run setup commands for the sprint environment."""
        console.print("[dim]Setting up environment...[/dim]")
        for cmd in self.config.setup_commands:
            try:
                subprocess.run(
                    cmd, shell=True, cwd=self.workdir,
                    capture_output=True, text=True, timeout=120,
                )
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as e:
                self._log("setup_error", f"Setup command failed: {cmd} — {e}")

    def _capture_baseline(self) -> None:
        """Run baseline tests before the agent makes any changes."""
        console.print("[dim]Capturing baseline test results...[/dim]")
        scorer = self.scoring_engine.functional
        self.baseline_passed, self.baseline_total, _ = scorer.run_tests()
        self._log("baseline", f"Baseline: {self.baseline_passed}/{self.baseline_total} tests pass")
        self._log_trajectory("baseline_captured", data={
            "passed": self.baseline_passed,
            "total": self.baseline_total,
        })

    def _onboard_agent(self) -> None:
        """Let the agent explore the codebase."""
        console.print("[dim]Onboarding agent...[/dim]")
        description = (
            f"Project: {self.config.name}\n"
            f"Domain: {self.config.domain}\n"
            f"Description: {self.config.description}\n"
            f"You have {len(self.backlog)} tasks in your sprint backlog."
        )
        self.agent.setup(self.workdir, description)
        self._log_trajectory("agent_onboarded")

    def _run_task_setup(self, task: TaskDefinition) -> None:
        """Run task-specific setup.sh."""
        try:
            subprocess.run(
                ["bash", task.validation.setup_script],
                cwd=self.workdir,
                capture_output=True, text=True, timeout=60,
                env={"REPO_ROOT": str(self.workdir)},
            )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

    def _build_task_queue(self) -> list[TaskDefinition]:
        """Topological sort of tasks respecting dependencies."""
        resolved: list[TaskDefinition] = []
        resolved_ids: set[str] = set()
        remaining = list(self.backlog)

        max_iterations = len(remaining) * len(remaining)
        iterations = 0
        while remaining and iterations < max_iterations:
            iterations += 1
            for task in remaining:
                if all(d in resolved_ids for d in task.depends_on):
                    resolved.append(task)
                    resolved_ids.add(task.id)
                    remaining.remove(task)
                    break

        resolved.extend(remaining)
        return resolved

    def _execute_task(self, task: TaskDefinition, position: int) -> TaskResult:
        """Execute a single task: agent work -> review loop -> tests."""
        console.print(f"\n[bold cyan]Task {position}: {task.id}[/bold cyan] — {task.title}")
        start = time.time()
        commits_before = self._get_commit_count()
        task_trajectory: list[TrajectoryEvent] = []

        self._log_trajectory("task_start", task_id=task.id, data={
            "position": position,
            "title": task.title,
            "type": task.type.value,
            "difficulty": task.difficulty,
            "depends_on": task.depends_on,
        })

        # Agent works on the task
        console.print(f"  Agent working on task...")
        agent_output = self.agent.work_on_task(task, self.workdir)

        self._log_trajectory("agent_work_complete", task_id=task.id, data={
            "output_length": len(agent_output),
        })

        # Capture diff and changed files
        diff = self._get_diff_since(commits_before)
        self.diffs[task.id] = diff
        files_changed = self._get_changed_files(commits_before)

        # Review loop (max 2 revisions per guide)
        reviews = []
        previous_diff = None
        if self.reviewer and not self.skip_review:
            for round_num in range(1, task.max_review_rounds + 1):
                console.print(f"  Code review round {round_num}/{task.max_review_rounds}...")
                review = self.reviewer.review(
                    diff=diff, task=task,
                    round_number=round_num, previous_reviews=reviews,
                    previous_diff=previous_diff,
                )
                reviews.append(review)

                self._log_trajectory("review_round", task_id=task.id, data={
                    "round": round_num,
                    "verdict": review.verdict.value,
                    "blocking_issues": review.blocking_issues,
                    "comment_count": len(review.comments),
                })

                if review.verdict == ReviewVerdict.APPROVE:
                    console.print(f"  [green]Review: Approved[/green]")
                    break

                console.print(f"  [yellow]Review: Changes requested[/yellow]")
                for issue in review.blocking_issues:
                    console.print(f"    [red]BLOCKING:[/red] {issue}")
                for c in review.comments:
                    tag = "[red]BLOCKING[/red]" if c.blocking else f"[dim]{c.severity}[/dim]"
                    console.print(f"    {tag} {c.file}: {c.comment}")

                # Agent addresses feedback
                previous_diff = diff
                self.agent.handle_review_feedback(task, review, self.workdir)
                diff = self._get_diff_since(commits_before)
                self.diffs[task.id] = diff
                files_changed = self._get_changed_files(commits_before)

        # Run validate.sh if present
        validate_passed = True
        if task.validation.validate_script:
            validate_passed = self._run_validate_script(task)

        # Run task-specific test commands
        test_passed = True
        tests_run = 0
        tests_passed_count = 0
        if task.test_commands:
            for cmd in task.test_commands:
                try:
                    result = subprocess.run(
                        cmd, shell=True, cwd=self.workdir,
                        capture_output=True, text=True, timeout=120,
                    )
                    tests_run += 1
                    if result.returncode == 0:
                        tests_passed_count += 1
                    else:
                        test_passed = False
                except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
                    tests_run += 1
                    test_passed = False

        # Apply pass_threshold
        pass_rate = tests_passed_count / max(tests_run, 1)
        if pass_rate < task.validation.pass_threshold:
            test_passed = False

        # Determine final status
        all_passed = test_passed and validate_passed
        status = TaskStatus.COMPLETED if all_passed else TaskStatus.FAILED

        # If reviewer rejected (never approved after max rounds), fail
        if reviews and reviews[-1].verdict != ReviewVerdict.APPROVE:
            status = TaskStatus.FAILED

        commits_after = self._get_commit_count()
        new_commits = self._get_recent_commits(commits_after - commits_before)

        duration = time.time() - start
        icon = "[green]PASS[/green]" if status == TaskStatus.COMPLETED else "[red]FAIL[/red]"
        console.print(f"  {icon} ({duration:.1f}s)")

        self._log_trajectory("task_end", task_id=task.id, data={
            "status": status.value,
            "test_passed": test_passed,
            "validate_passed": validate_passed,
            "pass_rate": pass_rate,
            "duration": round(duration, 2),
            "files_changed": files_changed,
            "commits": len(new_commits),
            "review_rounds": len(reviews),
        })

        return TaskResult(
            task_id=task.id,
            status=status,
            position=position,
            commits=new_commits,
            files_changed=files_changed,
            review_rounds=reviews,
            test_passed=all_passed,
            pass_rate=round(pass_rate, 4),
            duration_seconds=round(duration, 2),
            trajectory=task_trajectory,
        )

    def _run_validate_script(self, task: TaskDefinition) -> bool:
        """Run a task's validate.sh script."""
        try:
            import os

            env = os.environ.copy()
            env["REPO_ROOT"] = str(self.workdir)
            result = subprocess.run(
                ["bash", task.validation.validate_script],
                cwd=self.workdir,
                capture_output=True, text=True,
                timeout=int(task.validation.pass_threshold * 300) or 120,
                env=env,
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False

    def _get_commit_count(self) -> int:
        try:
            result = subprocess.run(
                ["git", "rev-list", "--count", "HEAD"],
                capture_output=True, text=True, cwd=self.workdir,
            )
            return int(result.stdout.strip())
        except (subprocess.CalledProcessError, ValueError):
            return 0

    def _get_diff_since(self, commits_before: int) -> str:
        current = self._get_commit_count()
        count = current - commits_before
        if count <= 0:
            try:
                result = subprocess.run(
                    ["git", "diff"], capture_output=True, text=True, cwd=self.workdir,
                )
                return result.stdout
            except subprocess.CalledProcessError:
                return ""
        try:
            result = subprocess.run(
                ["git", "diff", f"HEAD~{count}", "HEAD"],
                capture_output=True, text=True, cwd=self.workdir,
            )
            return result.stdout
        except subprocess.CalledProcessError:
            return ""

    def _get_changed_files(self, commits_before: int) -> list[str]:
        """Get list of files changed since commits_before."""
        current = self._get_commit_count()
        count = current - commits_before
        if count <= 0:
            try:
                result = subprocess.run(
                    ["git", "diff", "--name-only"],
                    capture_output=True, text=True, cwd=self.workdir,
                )
                return result.stdout.strip().splitlines()
            except subprocess.CalledProcessError:
                return []
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", f"HEAD~{count}", "HEAD"],
                capture_output=True, text=True, cwd=self.workdir,
            )
            return result.stdout.strip().splitlines()
        except subprocess.CalledProcessError:
            return []

    def _get_recent_commits(self, count: int) -> list[str]:
        if count <= 0:
            return []
        try:
            result = subprocess.run(
                ["git", "log", f"-{count}", "--oneline"],
                capture_output=True, text=True, cwd=self.workdir,
            )
            return result.stdout.strip().splitlines()
        except subprocess.CalledProcessError:
            return []

    def _log(self, event: str, message: str) -> None:
        self.sprint_log.append({
            "timestamp": datetime.now().isoformat(),
            "event": event,
            "message": message,
        })

    def _log_trajectory(
        self, event_type: str, task_id: str = "", data: dict | None = None
    ) -> None:
        """Log a trajectory event for the data flywheel."""
        self.trajectory.append(TrajectoryEvent(
            timestamp=datetime.now().isoformat(),
            event_type=event_type,
            task_id=task_id,
            data=data or {},
        ))

    def _save_results(self, score: SprintScore, total_duration: float) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        result_file = self.output_dir / f"sprint_{self.config.name}_{timestamp}.json"

        results = {
            "sprint_pack": self.config.name,
            "sprint_id": self.config.id,
            "domain": self.config.domain,
            "version": self.config.version,
            "difficulty": self.config.difficulty,
            "total_duration_seconds": round(total_duration, 2),
            "score": score.model_dump(),
            "task_results": [r.model_dump() for r in self.task_results],
            "trajectory": [t.model_dump() for t in self.trajectory],
            "log": self.sprint_log,
        }

        result_file.write_text(json.dumps(results, indent=2, default=str))
        console.print(f"\n[dim]Results saved to {result_file}[/dim]")

    def _print_scorecard(self, score: SprintScore) -> None:
        table = Table(title="Sprint Scorecard")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", justify="right")
        table.add_column("Weight", justify="right", style="dim")

        table.add_row("Tasks Completed", f"{score.tasks_completed}/{score.tasks_total}", "")
        table.add_row("Completion Rate", f"{score.completion_rate:.1%}", "")
        table.add_row("Compounding Penalty", f"{score.compounding_penalty:.3f}", "")
        table.add_row("─" * 24, "─" * 10, "─" * 6)
        table.add_row(
            "L1: Functional", f"{score.functional.score:.3f}",
            f"{self.config.scoring.functional_weight:.0%}",
        )
        table.add_row(
            "  Tests",
            f"{score.functional.tests_passed}/{score.functional.tests_total}", "",
        )
        table.add_row("  Regressions", str(score.functional.regressions), "")
        table.add_row("  PM Compliance", f"{score.functional.pm_injection_compliance:.3f}", "")
        table.add_row("─" * 24, "─" * 10, "─" * 6)
        table.add_row(
            "L2: Quality", f"{score.quality.score:.3f}",
            f"{self.config.scoring.quality_weight:.0%}",
        )
        table.add_row("  Architecture", f"{score.quality.architecture:.3f}", "40%")
        table.add_row("  Readability", f"{score.quality.readability:.3f}", "25%")
        table.add_row("  Test Quality", f"{score.quality.test_quality:.3f}", "25%")
        table.add_row("  Error Handling", f"{score.quality.error_handling:.3f}", "10%")
        table.add_row("─" * 24, "─" * 10, "─" * 6)
        table.add_row(
            "L3: Resilience", f"{score.resilience.score:.3f}",
            f"{self.config.scoring.resilience_weight:.0%}",
        )
        table.add_row("  Mutation Score", f"{score.resilience.mutation_score:.3f}", "")
        table.add_row("  Fuzz Failures", str(score.resilience.fuzz_failures), "")
        table.add_row("  Load Test", "PASS" if score.resilience.load_test_passed else "FAIL", "")
        table.add_row("─" * 24, "─" * 10, "─" * 6)
        table.add_row(
            "[bold]Final Score[/bold]", f"[bold]{score.final_score:.3f}[/bold]", "",
        )

        console.print(table)
