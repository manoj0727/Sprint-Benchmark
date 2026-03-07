"""Harbor-style agent presets for sprintbench run --agent."""

from __future__ import annotations

import os

# Preset name -> command template or None (oracle reads from env at resolve time)
AGENT_PRESETS = {
    "nop": "true",
    "oracle": None,  # resolved from SPRINTBENCH_ORACLE_CMD in get_agent_command
}

DEFAULT_AGENT_PRESETS = list(AGENT_PRESETS.keys())


def get_agent_command(agent: str) -> str:
    """Resolve --agent preset to a command template. Raises ValueError if unknown."""
    a = agent.lower().strip()
    if a not in AGENT_PRESETS:
        raise ValueError(
            f"Unknown agent preset: {agent!r}. "
            f"Choose from: {', '.join(DEFAULT_AGENT_PRESETS)}. "
            "Or use --agent-command for a custom command template."
        )
    template = AGENT_PRESETS[a]
    if template is None:
        # oracle: require env so users get a clear error
        template = os.environ.get("SPRINTBENCH_ORACLE_CMD")
        if not template:
            raise ValueError(
                "Agent 'oracle' requires SPRINTBENCH_ORACLE_CMD to be set. "
                "Example: export SPRINTBENCH_ORACLE_CMD=\"claude --print --workdir {workdir} '{prompt}'\""
            )
    return template
