"""Agent adapter that invokes an agent via subprocess (CLI-based agents)."""

from __future__ import annotations

import subprocess
import json
from pathlib import Path

from sprintbench.agents.base import AgentAdapter
from sprintbench.models import TaskDefinition, ReviewResult


class SubprocessAgent(AgentAdapter):
    """Runs an agent as a subprocess, communicating via stdin/stdout.

    Works with any CLI agent that accepts a prompt on stdin and returns
    output on stdout. Examples: claude-code, aider, etc.

    The command template should accept {workdir} and {prompt} placeholders.
    Example: "claude --print --workdir {workdir} '{prompt}'"
    """

    def __init__(
        self,
        command_template: str,
        timeout: int = 600,
        shell: bool = True,
    ):
        self.command_template = command_template
        self.timeout = timeout
        self.shell = shell

    def _run(self, prompt: str, workdir: Path) -> str:
        """Execute the agent with a prompt and return its output."""
        cmd = self.command_template.format(
            workdir=str(workdir),
            prompt=prompt.replace("'", "'\\''"),  # Escape single quotes for shell
        )
        try:
            result = subprocess.run(
                cmd,
                shell=self.shell,
                capture_output=True,
                text=True,
                cwd=workdir,
                timeout=self.timeout,
            )
            return result.stdout or result.stderr or "(no output)"
        except subprocess.TimeoutExpired:
            return "(agent timed out)"

    def setup(self, workdir: Path, codebase_description: str) -> None:
        prompt = (
            f"You are a new engineer joining this project. "
            f"Familiarize yourself with the codebase.\n\n{codebase_description}\n\n"
            f"Read the project structure and key files to understand the codebase."
        )
        self._run(prompt, workdir)

    def work_on_task(self, task: TaskDefinition, workdir: Path) -> str:
        prompt = (
            f"Complete this task:\n\n"
            f"**{task.title}** (ID: {task.id}, Type: {task.type.value}, "
            f"Priority: {task.priority.value})\n\n"
            f"{task.description}\n\n"
            f"Acceptance Criteria:\n"
            + "\n".join(f"- {c}" for c in task.acceptance_criteria)
            + "\n\nFiles to look at:\n"
            + "\n".join(f"- {f}" for f in task.files_hint)
            + "\n\nMake all necessary code changes, write tests, and commit your work."
        )
        return self._run(prompt, workdir)

    def handle_review_feedback(
        self, task: TaskDefinition, review: ReviewResult, workdir: Path
    ) -> str:
        comments = "\n".join(
            f"- [{c.severity}] {c.file}"
            + (f":{c.line}" if c.line else "")
            + f": {c.comment}"
            for c in review.comments
        )
        prompt = (
            f"Code review feedback for task '{task.title}':\n\n"
            f"Verdict: {review.verdict.value}\n"
            f"Summary: {review.summary}\n\n"
            f"Comments:\n{comments}\n\n"
            f"Address all critical and suggestion-level feedback. Commit your changes."
        )
        return self._run(prompt, workdir)

    def handle_requirements_change(self, notification: str, workdir: Path) -> str:
        prompt = (
            f"The product manager has communicated a requirements change:\n\n"
            f"{notification}\n\n"
            f"Acknowledge this change and note how it affects your remaining work."
        )
        return self._run(prompt, workdir)
