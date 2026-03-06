"""Simulated Product Manager that injects requirements changes mid-sprint."""

from __future__ import annotations

from sprintbench.models import RequirementChange, TaskDefinition, TaskType, TaskPriority


class SprintPM:
    """Manages requirements changes and backlog mutations during a sprint.

    The PM watches task completions and injects pre-defined requirements changes
    at the right moment, simulating real-world scope changes.
    """

    def __init__(self, changes: list[RequirementChange]):
        self.pending_changes = list(changes)
        self.applied_changes: list[RequirementChange] = []

    def on_task_completed(
        self, task_id: str, backlog: list[TaskDefinition]
    ) -> list[RequirementChange]:
        """Check if any requirements changes should fire after this task completes.

        Returns list of changes that were applied. Mutates the backlog in-place.
        """
        triggered = []
        remaining = []

        for change in self.pending_changes:
            if change.trigger_after_task == task_id:
                self._apply_change(change, backlog)
                self.applied_changes.append(change)
                triggered.append(change)
            else:
                remaining.append(change)

        self.pending_changes = remaining
        return triggered

    def _apply_change(self, change: RequirementChange, backlog: list[TaskDefinition]) -> None:
        """Apply a requirements change to the backlog."""
        # Update acceptance criteria for affected tasks
        for task in backlog:
            if task.id in change.new_acceptance_criteria:
                task.acceptance_criteria = change.new_acceptance_criteria[task.id]

        # Add new tasks
        for task_data in change.new_tasks:
            new_task = TaskDefinition(
                id=task_data["id"],
                title=task_data["title"],
                type=TaskType(task_data.get("type", "feature")),
                priority=TaskPriority(task_data.get("priority", "high")),
                description=task_data["description"],
                acceptance_criteria=task_data.get("acceptance_criteria", []),
                depends_on=task_data.get("depends_on", []),
                files_hint=task_data.get("files_hint", []),
                test_commands=task_data.get("test_commands", []),
            )
            backlog.append(new_task)

    def format_change_notification(self, change: RequirementChange) -> str:
        """Format a requirements change as a notification the agent will receive."""
        lines = [
            "--- REQUIREMENTS CHANGE ---",
            f"Description: {change.description}",
        ]
        if change.affected_tasks:
            lines.append(f"Affected tasks: {', '.join(change.affected_tasks)}")
        if change.new_acceptance_criteria:
            lines.append("Updated acceptance criteria:")
            for task_id, criteria in change.new_acceptance_criteria.items():
                lines.append(f"  {task_id}:")
                for c in criteria:
                    lines.append(f"    - {c}")
        if change.new_tasks:
            lines.append("New tasks added to backlog:")
            for t in change.new_tasks:
                lines.append(f"  - [{t['id']}] {t['title']}")
        lines.append("--- END REQUIREMENTS CHANGE ---")
        return "\n".join(lines)
