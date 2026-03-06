"""Base agent adapter interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from sprintbench.models import TaskDefinition, ReviewResult


class AgentAdapter(ABC):
    """Interface for connecting any AI agent to SprintBench.

    Implement this to plug in your agent (Claude Code, Cursor, Devin, etc.).
    """

    @abstractmethod
    def setup(self, workdir: Path, codebase_description: str) -> None:
        """Called once at sprint start. Agent should familiarize with the codebase."""

    @abstractmethod
    def work_on_task(self, task: TaskDefinition, workdir: Path) -> str:
        """Agent works on a task. Returns a description of what was done.

        The agent should:
        1. Read the task description and acceptance criteria
        2. Make code changes in workdir
        3. Commit changes
        4. Return a summary
        """

    @abstractmethod
    def handle_review_feedback(
        self, task: TaskDefinition, review: ReviewResult, workdir: Path
    ) -> str:
        """Agent addresses code review feedback. Returns description of changes."""

    @abstractmethod
    def handle_requirements_change(self, notification: str, workdir: Path) -> str:
        """Agent receives a requirements change notification. Returns acknowledgment."""
