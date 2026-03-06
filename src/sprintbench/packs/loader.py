"""Load sprint packs from YAML or TOML configuration files.

Supports two pack structures per guide:
1. Flat: sprint.yaml/sprint.toml with inline task definitions
2. Per-task dirs: tasks/task-01/task.toml + instruction.md + setup.sh + validate.sh
   Plus pm_injection/ and reviewer/ directories
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from sprintbench.models import (
    RequirementChange,
    SprintPackConfig,
    SprintScoringConfig,
    TaskDefinition,
    TaskPriority,
    TaskScoringWeights,
    TaskType,
    TaskValidation,
)


def _load_toml(path: Path) -> dict:
    """Load a TOML file (stdlib tomllib for 3.11+)."""
    import tomllib

    with open(path, "rb") as f:
        return tomllib.load(f)


def _find_config_file(pack_path: Path) -> tuple[Path, str]:
    """Find the sprint config file and return (path, format)."""
    for name, fmt in [
        ("sprint.toml", "toml"),
        ("sprint.yaml", "yaml"),
        ("sprint.yml", "yaml"),
    ]:
        candidate = pack_path / name
        if candidate.exists():
            return candidate, fmt
    raise FileNotFoundError(
        f"No sprint.toml or sprint.yaml found in {pack_path}"
    )


def _load_raw_config(config_file: Path, fmt: str) -> dict:
    if fmt == "toml":
        raw = _load_toml(config_file)
        # TOML nests under [sprint] per guide
        return raw.get("sprint", raw)
    else:
        with open(config_file) as f:
            return yaml.safe_load(f)


def _load_pm_injection(pack_path: Path, raw: dict) -> list[RequirementChange]:
    """Load PM injection from either inline config or pm_injection/ directory."""
    changes = []

    # Check for pm_injection directory (guide structure)
    pm_dir = pack_path / "pm_injection"
    if pm_dir.exists():
        trigger_file = pm_dir / "trigger.toml"
        message_file = pm_dir / "message.md"

        trigger_config = {}
        if trigger_file.exists():
            trigger_config = _load_toml(trigger_file)
        elif (pm_dir / "trigger.yaml").exists():
            with open(pm_dir / "trigger.yaml") as f:
                trigger_config = yaml.safe_load(f)

        message = ""
        if message_file.exists():
            message = message_file.read_text()

        if trigger_config:
            changes.append(RequirementChange(
                trigger_after_task=str(trigger_config.get(
                    "trigger_after_task",
                    trigger_config.get("after_task", "task-05"),
                )),
                description=message or trigger_config.get("description", ""),
                message_file=str(message_file) if message_file.exists() else "",
                affected_tasks=trigger_config.get("affected_tasks", []),
                new_acceptance_criteria=trigger_config.get("new_acceptance_criteria", {}),
                new_tasks=trigger_config.get("new_tasks", []),
            ))

    # Also load inline requirement_changes
    for c in raw.get("requirement_changes", []):
        msg = c.get("description", "")
        msg_file = c.get("message_file", "")
        if msg_file:
            full = pack_path / msg_file
            if full.exists():
                msg = full.read_text()
        changes.append(RequirementChange(
            trigger_after_task=str(c["trigger_after_task"]),
            description=msg,
            message_file=msg_file,
            affected_tasks=c.get("affected_tasks", []),
            new_acceptance_criteria=c.get("new_acceptance_criteria", {}),
            new_tasks=c.get("new_tasks", []),
        ))

    return changes


def _load_task_from_dir(task_dir: Path) -> TaskDefinition:
    """Load a task from its own directory (guide structure)."""
    # Load task.toml or task.yaml
    task_config: dict[str, Any] = {}
    if (task_dir / "task.toml").exists():
        raw = _load_toml(task_dir / "task.toml")
        task_config = raw.get("task", raw)
    elif (task_dir / "task.yaml").exists():
        with open(task_dir / "task.yaml") as f:
            task_config = yaml.safe_load(f) or {}

    # Load instruction.md
    instruction = ""
    instruction_file = task_dir / "instruction.md"
    if instruction_file.exists():
        instruction = instruction_file.read_text()

    # Parse validation config
    validation_raw = task_config.get("validation", {})
    validation = TaskValidation(
        test_command=validation_raw.get("test_command", "pytest"),
        pass_threshold=float(validation_raw.get("pass_threshold", 1.0)),
        performance_command=validation_raw.get("performance_command", ""),
        validate_script=str(task_dir / "validate.sh") if (task_dir / "validate.sh").exists() else "",
        setup_script=str(task_dir / "setup.sh") if (task_dir / "setup.sh").exists() else "",
    )

    # Parse scoring weights
    scoring_raw = task_config.get("scoring", {})
    scoring_weights = TaskScoringWeights(
        architecture_weight=float(scoring_raw.get("architecture_weight", 0.4)),
        test_quality_weight=float(scoring_raw.get("test_quality_weight", 0.3)),
        code_style_weight=float(scoring_raw.get("code_style_weight", 0.3)),
    )

    # Build test commands list
    test_commands = []
    if validation.test_command and validation.test_command != "pytest":
        test_commands.append(validation.test_command)
    if validation.validate_script:
        test_commands.append(f"bash {validation.validate_script}")

    return TaskDefinition(
        id=task_config.get("id", task_dir.name),
        title=task_config.get("title", task_dir.name),
        type=TaskType(task_config.get("type", "feature")),
        priority=TaskPriority(task_config.get("priority", "medium")),
        description=instruction or task_config.get("description", ""),
        instruction_file=str(instruction_file) if instruction_file.exists() else "",
        acceptance_criteria=task_config.get("acceptance_criteria", []),
        depends_on=task_config.get("depends_on", []),
        required_artifacts=task_config.get("context", {}).get("required_artifacts", []),
        files_hint=task_config.get("files_hint", []),
        do_not_modify=task_config.get("do_not_modify", []),
        test_commands=task_config.get("test_commands", test_commands),
        validation=validation,
        scoring_weights=scoring_weights,
        max_review_rounds=int(task_config.get("max_review_rounds", 2)),
        difficulty=task_config.get("difficulty", "medium"),
    )


def _load_tasks_inline(raw: dict) -> list[TaskDefinition]:
    """Load tasks defined inline in sprint config."""
    tasks = []
    for t in raw.get("tasks", []):
        # Handle TOML [[sprint.tasks]] format (just id + depends_on)
        if "title" not in t and "id" in t:
            tasks.append(TaskDefinition(
                id=t["id"],
                title=t.get("title", t["id"]),
                depends_on=t.get("depends_on", []),
            ))
            continue

        validation_raw = t.get("validation", {})
        scoring_raw = t.get("scoring_weights", t.get("scoring", {}))

        tasks.append(TaskDefinition(
            id=t["id"],
            title=t["title"],
            type=TaskType(t.get("type", "feature")),
            priority=TaskPriority(t.get("priority", "medium")),
            description=t.get("description", ""),
            acceptance_criteria=t.get("acceptance_criteria", []),
            depends_on=t.get("depends_on", []),
            required_artifacts=t.get("required_artifacts", []),
            files_hint=t.get("files_hint", []),
            do_not_modify=t.get("do_not_modify", []),
            test_commands=t.get("test_commands", []),
            validation=TaskValidation(**validation_raw) if validation_raw else TaskValidation(),
            scoring_weights=TaskScoringWeights(**scoring_raw) if scoring_raw else TaskScoringWeights(),
            max_review_rounds=int(t.get("max_review_rounds", 2)),
            difficulty=t.get("difficulty", "medium"),
        ))
    return tasks


def load_sprint_pack(pack_path: Path) -> SprintPackConfig:
    """Load a sprint pack from a directory.

    Supports:
    - sprint.toml (guide format) or sprint.yaml
    - Per-task directories under tasks/
    - PM injection directory pm_injection/
    - Reviewer directory reviewer/
    """
    config_file, fmt = _find_config_file(pack_path)
    raw = _load_raw_config(config_file, fmt)

    # Load tasks: prefer per-task directories, fall back to inline
    tasks_dir = pack_path / "tasks"
    if tasks_dir.exists() and any(tasks_dir.iterdir()):
        task_dirs = sorted(
            [d for d in tasks_dir.iterdir() if d.is_dir()],
            key=lambda d: d.name,
        )
        tasks = [_load_task_from_dir(d) for d in task_dirs]

        # Merge dependency info from sprint config if tasks are just stubs
        inline_tasks = {t.get("id", ""): t for t in raw.get("tasks", []) if isinstance(t, dict)}
        for task in tasks:
            if task.id in inline_tasks:
                it = inline_tasks[task.id]
                if not task.depends_on and "depends_on" in it:
                    task.depends_on = it["depends_on"]
    else:
        tasks = _load_tasks_inline(raw)

    # Load PM injection
    changes = _load_pm_injection(pack_path, raw)

    # Load reviewer config
    reviewer_dir = pack_path / "reviewer"
    reviewer_rubric = ""
    reviewer_prompt = ""
    if reviewer_dir.exists():
        rubric_file = reviewer_dir / "rubric.md"
        prompt_file = reviewer_dir / "reviewer_prompt.md"
        if rubric_file.exists():
            reviewer_rubric = str(rubric_file.relative_to(pack_path))
        if prompt_file.exists():
            reviewer_prompt = str(prompt_file.relative_to(pack_path))

    # Scoring config
    scoring_raw = raw.get("scoring", {})
    scoring = SprintScoringConfig(
        functional_weight=float(scoring_raw.get("functional_weight", 0.40)),
        quality_weight=float(scoring_raw.get("quality_weight", 0.35)),
        resilience_weight=float(scoring_raw.get("resilience_weight", 0.25)),
    )

    # PM injection from sprint config (trigger_after_task field)
    pm_config = raw.get("pm_injection", {})
    if pm_config and not any(
        c.trigger_after_task == str(pm_config.get("trigger_after_task", ""))
        for c in changes
    ):
        msg = ""
        msg_file = pm_config.get("message_file", "")
        if msg_file:
            full = pack_path / msg_file
            if full.exists():
                msg = full.read_text()
        changes.append(RequirementChange(
            trigger_after_task=str(pm_config["trigger_after_task"]),
            description=msg or pm_config.get("description", ""),
            message_file=msg_file,
        ))

    return SprintPackConfig(
        id=raw.get("id", raw.get("name", "")),
        name=raw.get("name", raw.get("id", "")),
        description=raw.get("description", ""),
        repo=raw.get("repo", ""),
        base_commit=raw.get("base_commit", ""),
        domain=raw.get("domain", "general"),
        difficulty=raw.get("difficulty", "medium"),
        version=int(raw.get("version", 1)),
        estimated_hours=float(raw.get("estimated_hours", 4.0)),
        codebase_path=raw.get("codebase_path", "codebase"),
        setup_commands=raw.get("setup_commands", []),
        docker_image=raw.get("docker_image", ""),
        dockerfile=raw.get("dockerfile", ""),
        tasks=tasks,
        requirement_changes=changes,
        reviewer_rubric=reviewer_rubric or raw.get("reviewer_rubric", ""),
        reviewer_prompt=reviewer_prompt or raw.get("reviewer_prompt", ""),
        reviewer_calibration_prs=raw.get("reviewer_calibration_prs", []),
        scoring=scoring,
        baseline_test_command=raw.get("baseline_test_command", "pytest"),
        timeout_per_task_seconds=int(raw.get("timeout_per_task_seconds", 600)),
        total_sprint_timeout_seconds=int(raw.get("total_sprint_timeout_seconds", 7200)),
    )


def discover_packs(packs_dir: Path) -> list[Path]:
    """Find all sprint pack directories under a given path."""
    packs = []
    if not packs_dir.exists():
        return packs
    for entry in sorted(packs_dir.iterdir()):
        if entry.is_dir():
            for name in ("sprint.toml", "sprint.yaml", "sprint.yml"):
                if (entry / name).exists():
                    packs.append(entry)
                    break
    return packs
