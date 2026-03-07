# SprintBench
## The Long-Horizon Coding Agent Benchmark
*Built by Ambiguity Labs — ambiguitylabs.in*

---

Every existing benchmark measures isolated competency — fix this bug, write this function. SprintBench measures the arc: can an agent work like a real engineer, across a full feature lifecycle, with changing requirements, over multiple compounding decisions?

| Benchmark | What It Tests | What It Misses |
|---|---|---|
| SWE-bench | Fix isolated GitHub issue | Multi-step planning, compounding decisions |
| HumanEval | Write a function | Real codebase context, integration |
| MBPP | Solve algorithm | Engineering judgment, architecture |
| **SprintBench** | **Complete engineering sprint** | **Nothing — this is the full picture** |

## How It Works

An agent is dropped into a real OSS codebase as a "new hire" and given a sprint backlog of 8-10 interdependent tasks. During the sprint:

1. **Tasks are interdependent** — bad decisions on Task 2 break Task 6
2. **Requirements change mid-sprint** — a simulated PM injects scope changes after Task 5
3. **Code gets reviewed** — a simulated reviewer (calibrated per-repo) gives blocking/non-blocking feedback
4. **Three-layer scoring** evaluates the result with a compounding penalty for early failures

### Task Chain Design

| Tasks | Phase | Nature of Work |
|---|---|---|
| 1-2 | Foundation | Understand codebase, set up state, implement base feature |
| 3-4 | Build | Extend the base feature. Depends on 1-2 output |
| 5 | PM Injection | Requirements change fires. Agent must adapt |
| 6-7 | Integration | Wire up to existing systems. Tests system thinking |
| 8-9 | Hardening | Tests, error handling, performance validation |
| 10 | Code Review | Reviewer fires. Agent revises based on feedback |

### Architecture

```
┌─────────────────────────────────────────────────┐
│                  SprintBench CLI                 │
├─────────────────────────────────────────────────┤
│                  Sprint Runner                   │
│  ┌──────────┐  ┌──────────┐  ┌───────────────┐ │
│  │ Task     │  │ Simulated│  │  Simulated     │ │
│  │ Chain    │──│ PM       │──│  Code Reviewer │ │
│  │ Engine   │  │ (injects)│  │  (calibrated)  │ │
│  └──────────┘  └──────────┘  └───────────────┘ │
├─────────────────────────────────────────────────┤
│          Scoring Engine (40/35/25)               │
│  ┌──────────┐  ┌──────────┐  ┌───────────────┐ │
│  │ L1: 40%  │  │ L2: 35%  │  │ L3: 25%       │ │
│  │ Function │  │ Quality  │  │ Resilience    │ │
│  │ (tests)  │  │ (judge)  │  │ (mutation)    │ │
│  └──────────┘  └──────────┘  └───────────────┘ │
├─────────────────────────────────────────────────┤
│         Data Flywheel (Trajectory Logging)       │
├─────────────────────────────────────────────────┤
│    Agent Adapter (Claude Code, Devin, Aider)     │
└─────────────────────────────────────────────────┘
```

## Scoring

```
SprintBench Score = (Functional x 0.40 + Quality x 0.35 + Resilience x 0.25) x Compounding Penalty
```

### Layer 1 — Functional (40%)
Does the code work? Tests pass, no regressions, CI green. Includes PM injection compliance and dependency propagation scoring.

### Layer 2 — Engineering Quality (35%)
A judge model calibrated per-repo using real PR review history scores:
- **Architecture Decisions** (40% of quality)
- **Code Readability** (25%)
- **Test Quality** (25%)
- **Error Handling** (10%)

### Layer 3 — Resilience (25%)
- **Mutation Testing** — are the agent's tests meaningful? Low mutation kill rate = low score
- **Fuzzing** — does the feature hold under stress?
- **Load Testing** — for performance-sensitive features

### Compounding Penalty
Earlier failures compound more. An agent that fails Task 2 and recovers late scores lower than one that executes consistently.

## Quick Start

```bash
# Install
pip install -e ".[dev]"
# or: uv sync

# List available sprint packs
sprintbench list-packs sprint_packs/

# Harbor-style: run with built-in agent presets
uv run sprintbench run --agent nop --path sprint_packs/example_flask_app/
uv run sprintbench run --agent oracle --path sprint_packs/mlflow-sprint-001/

# Or positional path
uv run sprintbench run sprint_packs/example_flask_app/ --agent nop

# Oracle agent: set your command via env (use {workdir} and {prompt})
export SPRINTBENCH_ORACLE_CMD="claude --print --workdir {workdir} '{prompt}'"
uv run sprintbench run --agent oracle --path sprint_packs/mlflow-sprint-001/

# Custom agent (any CLI that accepts workdir + prompt)
sprintbench run sprint_packs/example_flask_app/ \
  --agent-command "claude --print --workdir {workdir} '{prompt}'"

# Run with Docker isolation
sprintbench run sprint_packs/mlflow-sprint-001/ --agent nop --use-docker

# Skip review/quality/resilience for faster runs
sprintbench run sprint_packs/example_flask_app/ --agent nop --skip-review --skip-quality --skip-resilience

# View results
sprintbench report sprint_results/sprint_flask-task-api_*.json
```

## Sprint Pack Structure

SprintBench supports two pack formats:

### Format 1: Per-task directories (recommended for complex sprints)

```
mlflow-sprint-001/
├── sprint.toml              # Sprint metadata + task dependency graph
├── tasks/
│   ├── task-01/
│   │   ├── task.toml        # Task config, validation, scoring weights
│   │   ├── instruction.md   # What the agent must do
│   │   ├── setup.sh         # Optional task setup
│   │   └── validate.sh      # Binary PASS/FAIL validation
│   ├── task-02/ ...
│   └── task-10/
├── pm_injection/
│   ├── trigger.toml         # When to fire PM message
│   └── message.md           # The requirements change (realistic PM language)
├── reviewer/
│   ├── rubric.md            # Code review rubric (per-repo)
│   └── reviewer_prompt.md   # Reviewer calibration
└── codebase/                # The actual project
```

### Format 2: Single YAML (simpler sprints)

```
example_flask_app/
├── sprint.yaml              # Everything in one file
└── codebase/
```

### sprint.toml Schema

```toml
[sprint]
id = "mlflow-sprint-001"
name = "MLflow Plugin System Sprint"
repo = "mlflow/mlflow"
base_commit = "a3f2c9d"
domain = "ml-infrastructure"
difficulty = "hard"
estimated_hours = 6
version = 1                  # Increment to rotate for anti-gaming

[sprint.pm_injection]
trigger_after_task = "task-05"
message_file = "pm_injection/message.md"

[sprint.scoring]
functional_weight = 0.40
quality_weight = 0.35
resilience_weight = 0.25

[[sprint.tasks]]
id = "task-01"
depends_on = []

[[sprint.tasks]]
id = "task-02"
depends_on = ["task-01"]
```

### task.toml Schema

```toml
[task]
id = "task-03"
title = "Extend plugin registry with lazy loading"
depends_on = ["task-01", "task-02"]
difficulty = "medium"

[task.context]
required_artifacts = ["task-02/plugin_base.py"]

[task.validation]
test_command = "pytest tests/test_plugin_registry.py -v"
pass_threshold = 0.85

[task.scoring]
architecture_weight = 0.4
test_quality_weight = 0.3
code_style_weight = 0.3
```

## Plugging In Your Agent

Implement the `AgentAdapter` interface:

```python
from sprintbench.agents.base import AgentAdapter
from sprintbench.models import TaskDefinition, ReviewResult
from pathlib import Path

class MyAgent(AgentAdapter):
    def setup(self, workdir: Path, codebase_description: str) -> None:
        # Agent explores the codebase

    def work_on_task(self, task: TaskDefinition, workdir: Path) -> str:
        # Agent makes changes, commits, returns summary

    def handle_review_feedback(self, task: TaskDefinition, review: ReviewResult, workdir: Path) -> str:
        # Agent addresses blocking review comments

    def handle_requirements_change(self, notification: str, workdir: Path) -> str:
        # Agent acknowledges scope change
```

Or use the built-in `SubprocessAgent` for any CLI-based agent.

## Anti-Gaming Mechanisms

| Mechanism | What It Prevents |
|---|---|
| Task Interdependence | Agent cannot treat each task as isolated. Poor decisions compound |
| PM Injection | Agents can't memorize the solution path — requirements change mid-sprint |
| Mutation Testing | Agent cannot write trivially passing tests. Tests must catch mutations |
| Code Reviewer + Structural Diff Check | Agent must make real changes, not just agree with feedback |
| Sprint Versioning | Base commits rotate periodically so agents can't memorize solutions |
| Multiple Sprint Domains | Gaming MLflow doesn't transfer to Dagster |
| Compounding Penalty | Early failures hurt more — no cherry-picking late easy tasks |

## CLI Options

```
sprintbench run <pack_path>
  --agent-command    Command template ({workdir}, {prompt} placeholders)
  --output-dir       Where to save results (default: sprint_results/)
  --judge-provider   anthropic or openai (default: anthropic)
  --judge-model      Model ID for reviewer/quality judge
  --skip-review      Skip code review simulation
  --skip-quality     Skip Layer 2 quality scoring
  --skip-resilience  Skip Layer 3 resilience scoring
  --use-docker       Run sprint in Docker container
  --timeout          Override total sprint timeout (seconds)
```

## Data Flywheel

Every sprint run generates full trajectory data:
- Every file edit, tool call, reasoning step
- Per-task scoring breakdown
- Failure category labels
- Reviewer feedback pairs (agent output, critique, revision)

Results are saved as JSON with complete trajectory for training data packaging.

## Available Sprint Packs

| Pack | Domain | Tasks | Difficulty | Description |
|---|---|---|---|---|
| `example_flask_app` | Web | 8 + 1 injected | Medium | Flask task API with bugs, features, and auth pivot |
| `mlflow-sprint-001` | ML Infrastructure | 10 | Hard | MLflow plugin registry: discovery, versioning, lazy loading, telemetry |

## Project Structure

```
src/sprintbench/
├── cli.py                  # CLI entry point
├── models.py               # Core data models (Pydantic)
├── runner.py               # Sprint orchestrator + trajectory logging
├── agents/
│   ├── base.py             # AgentAdapter interface
│   └── subprocess_agent.py # CLI agent adapter
├── pm/
│   └── manager.py          # Simulated PM (requirement changes)
├── reviewer/
│   └── reviewer.py         # Calibrated code reviewer + anti-gaming
├── scoring/
│   ├── engine.py           # Composite scorer (40/35/25 + penalty)
│   ├── functional.py       # Layer 1: test/regression scoring
│   ├── quality.py          # Layer 2: model-graded quality
│   └── resilience.py       # Layer 3: mutation/fuzz scoring
├── packs/
│   └── loader.py           # Sprint pack YAML/TOML loader
└── infra/
    └── docker.py           # Docker sprint environments

sprint_packs/
├── example_flask_app/      # Starter pack (YAML format)
└── mlflow-sprint-001/      # Pilot sprint (TOML + per-task dirs)
```

## License

MIT

---

*SprintBench — Built by Ambiguity Labs*
*ambiguitylabs.in*
