"""Core data models for SprintBench."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class TaskType(str, Enum):
    FEATURE = "feature"
    BUG = "bug"
    REFACTOR = "refactor"
    TEST = "test"
    DOCS = "docs"


class TaskPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskStatus(str, Enum):
    BACKLOG = "backlog"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    CHANGES_REQUESTED = "changes_requested"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ReviewVerdict(str, Enum):
    APPROVE = "approve"
    REQUEST_CHANGES = "request_changes"
    REJECT = "reject"


class TaskScoringWeights(BaseModel):
    """Per-task quality scoring weights."""

    architecture_weight: float = Field(default=0.4)
    test_quality_weight: float = Field(default=0.3)
    code_style_weight: float = Field(default=0.3)


class TaskValidation(BaseModel):
    """Per-task validation configuration."""

    test_command: str = Field(default="pytest")
    pass_threshold: float = Field(default=1.0, description="Fraction of tests that must pass")
    performance_command: str = Field(default="")
    validate_script: str = Field(default="", description="Path to validate.sh")
    setup_script: str = Field(default="", description="Path to setup.sh")


class RequirementChange(BaseModel):
    """A mid-sprint requirements change injected by the simulated PM."""

    trigger_after_task: str = Field(description="Task ID after which this change is injected")
    description: str = Field(description="Human-readable description of the change")
    message_file: str = Field(default="", description="Path to message.md file")
    affected_tasks: list[str] = Field(
        default_factory=list,
        description="Task IDs affected by this change",
    )
    new_acceptance_criteria: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Updated acceptance criteria per affected task ID",
    )
    new_tasks: list[dict[str, Any]] = Field(
        default_factory=list,
        description="New tasks to add to the backlog",
    )


class TaskDefinition(BaseModel):
    """A single task in the sprint backlog."""

    id: str
    title: str
    type: TaskType = Field(default=TaskType.FEATURE)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    description: str = ""
    instruction_file: str = Field(default="", description="Path to instruction.md")
    acceptance_criteria: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(
        default_factory=list,
        description="Task IDs that must be completed first",
    )
    required_artifacts: list[str] = Field(
        default_factory=list,
        description="Artifacts from prior tasks this task needs",
    )
    files_hint: list[str] = Field(
        default_factory=list,
        description="Files the agent should look at (guidance, not prescription)",
    )
    do_not_modify: list[str] = Field(
        default_factory=list,
        description="Files the agent should NOT change",
    )
    test_commands: list[str] = Field(
        default_factory=list,
        description="Commands to verify task completion",
    )
    validation: TaskValidation = Field(default_factory=TaskValidation)
    scoring_weights: TaskScoringWeights = Field(default_factory=TaskScoringWeights)
    max_review_rounds: int = Field(
        default=2,
        description="Max revision attempts (guide says 2)",
    )
    difficulty: str = Field(default="medium")


class ReviewComment(BaseModel):
    """A single review comment from the simulated code reviewer."""

    file: str
    line: int | None = None
    severity: str = Field(description="'critical', 'suggestion', or 'nit'")
    comment: str
    blocking: bool = Field(default=False)


class ReviewResult(BaseModel):
    """Result of a code review round."""

    verdict: ReviewVerdict
    blocking_issues: list[str] = Field(default_factory=list)
    non_blocking_suggestions: list[str] = Field(default_factory=list)
    comments: list[ReviewComment] = Field(default_factory=list)
    summary: str = ""
    round_number: int = 1
    revision_required: bool = False


class TrajectoryEvent(BaseModel):
    """A single event in the agent's trajectory log (data flywheel)."""

    timestamp: str
    event_type: str  # task_start, task_end, file_edit, tool_call, review, pm_change, etc.
    task_id: str = ""
    data: dict[str, Any] = Field(default_factory=dict)


class TaskResult(BaseModel):
    """Result of an agent's work on a single task."""

    task_id: str
    status: TaskStatus
    position: int = Field(default=0, description="Task position in sprint (1-indexed)")
    commits: list[str] = Field(default_factory=list)
    files_changed: list[str] = Field(default_factory=list)
    review_rounds: list[ReviewResult] = Field(default_factory=list)
    test_passed: bool = False
    pass_rate: float = Field(default=0.0, description="Fraction of tests passed")
    error: str | None = None
    duration_seconds: float = 0.0
    trajectory: list[TrajectoryEvent] = Field(default_factory=list)


class FunctionalScore(BaseModel):
    """Layer 1: Automated functional scoring (40% weight)."""

    tests_passed: int = 0
    tests_total: int = 0
    regressions: int = 0
    ci_green: bool = False
    dependency_propagation: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="How gracefully later tasks degrade when earlier ones fail",
    )
    pm_injection_compliance: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="Does the final output satisfy the PM injection constraint?",
    )
    score: float = Field(default=0.0, ge=0.0, le=1.0)


class QualityScore(BaseModel):
    """Layer 2: Model-graded engineering quality (35% weight)."""

    architecture: float = Field(default=0.0, ge=0.0, le=1.0, description="40% of quality")
    readability: float = Field(default=0.0, ge=0.0, le=1.0, description="25% of quality")
    test_quality: float = Field(default=0.0, ge=0.0, le=1.0, description="25% of quality")
    error_handling: float = Field(default=0.0, ge=0.0, le=1.0, description="10% of quality")
    score: float = Field(default=0.0, ge=0.0, le=1.0)


class ResilienceScore(BaseModel):
    """Layer 3: Mutation testing and fuzzing results (25% weight)."""

    mutation_score: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Proportion of mutants killed"
    )
    fuzz_failures: int = Field(default=0, description="Number of fuzz-discovered failures")
    load_test_passed: bool = Field(default=True, description="Performance regression check")
    score: float = Field(default=0.0, ge=0.0, le=1.0)


class SprintScore(BaseModel):
    """Final composite sprint score.

    SprintBench Score = (Functional x 0.40) + (Quality x 0.35) + (Resilience x 0.25)
    Then multiplied by the compounding penalty.
    """

    functional: FunctionalScore = Field(default_factory=FunctionalScore)
    quality: QualityScore = Field(default_factory=QualityScore)
    resilience: ResilienceScore = Field(default_factory=ResilienceScore)
    tasks_completed: int = 0
    tasks_total: int = 0
    completion_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    compounding_penalty: float = Field(
        default=1.0, ge=0.0, le=1.0,
        description="Penalty multiplier for early failures",
    )
    final_score: float = Field(default=0.0, ge=0.0, le=1.0)

    def compute_final(self, failure_positions: list[int] | None = None) -> float:
        """Compute final score with 40/35/25 weights and compounding penalty."""
        self.completion_rate = self.tasks_completed / max(self.tasks_total, 1)

        # Weighted composite: 40% functional, 35% quality, 25% resilience
        weighted = (
            0.40 * self.functional.score
            + 0.35 * self.quality.score
            + 0.25 * self.resilience.score
        )

        # Apply compounding penalty for early failures
        self.compounding_penalty = apply_compounding_penalty(failure_positions or [])

        self.final_score = round(weighted * self.compounding_penalty, 4)
        return self.final_score


def apply_compounding_penalty(failure_positions: list[int], total_tasks: int = 10) -> float:
    """Earlier failures compound more heavily.

    From the guide:
    An agent that fails Task 2 and recovers late will still score lower
    than one that executes consistently across the sprint.
    """
    penalty = 1.0
    for pos in failure_positions:
        task_weight = (total_tasks - pos) / total_tasks
        penalty *= (1 - 0.05 * task_weight)
    return round(penalty, 4)


class SprintScoringConfig(BaseModel):
    """Per-sprint scoring weight overrides."""

    functional_weight: float = Field(default=0.40)
    quality_weight: float = Field(default=0.35)
    resilience_weight: float = Field(default=0.25)


class SprintPackConfig(BaseModel):
    """Configuration for a sprint pack (environment + backlog)."""

    id: str = ""
    name: str
    description: str
    repo: str = Field(default="", description="e.g., 'mlflow/mlflow'")
    base_commit: str = Field(default="", description="Checkout point for the repo")
    domain: str = Field(description="e.g., 'web', 'data-engineering', 'ml-infrastructure'")
    difficulty: str = Field(default="medium")
    version: int = Field(default=1, description="Sprint version for anti-gaming rotation")
    estimated_hours: float = Field(default=4.0, description="Human baseline estimate")
    codebase_path: str = Field(description="Relative path to the codebase within the pack")
    setup_commands: list[str] = Field(
        default_factory=list, description="Commands to set up the environment"
    )
    docker_image: str = Field(default="", description="Docker image for sprint environment")
    dockerfile: str = Field(default="", description="Path to Dockerfile.sprint")
    tasks: list[TaskDefinition] = Field(default_factory=list)
    requirement_changes: list[RequirementChange] = Field(default_factory=list)
    reviewer_rubric: str = Field(default="", description="Path to reviewer rubric.md")
    reviewer_prompt: str = Field(default="", description="Path to reviewer_prompt.md")
    reviewer_calibration_prs: list[str] = Field(
        default_factory=list,
        description="URLs or paths to real PR review examples for calibration",
    )
    scoring: SprintScoringConfig = Field(default_factory=SprintScoringConfig)
    baseline_test_command: str = Field(
        default="pytest", description="Command to run the full test suite"
    )
    timeout_per_task_seconds: int = Field(default=600)
    total_sprint_timeout_seconds: int = Field(default=7200)
