"""Agent adapters for SprintBench."""

from sprintbench.agents.base import AgentAdapter
from sprintbench.agents.subprocess_agent import SubprocessAgent

__all__ = ["AgentAdapter", "SubprocessAgent"]
