# SprintBench
## The Long-Horizon Coding Agent Benchmark
### Complete Architecture & Task Design Guide
*Built on the Harbor Framework — Ambiguity Labs, 2025*

---

## Table of Contents

1. [Vision & Problem Statement](#1-vision--problem-statement)
2. [Full Architecture](#2-full-architecture)
3. [File Structure & Harbor Integration](#3-file-structure--harbor-integration)
4. [Scoring System](#4-scoring-system)
5. [Task Design Guide: DOs and DON'Ts](#5-task-design-guide-dos-and-donts)
6. [Code Reviewer Design](#6-code-reviewer-design)
7. [Anti-Gaming Mechanisms](#7-anti-gaming-mechanisms)
8. [Business Model & Data Flywheel](#8-business-model--data-flywheel)
9. [Pilot Sprint: MLflow Plugin Registry](#9-pilot-sprint-mlflow-plugin-registry)
10. [Launch Checklist](#10-launch-checklist)

---

## 1. Vision & Problem Statement

Every benchmark that exists today measures **isolated competency**.

- SWE-bench tests: can the agent fix this specific bug?
- HumanEval tests: can the agent write this function?
- MBPP tests: can the agent solve this algorithm problem?

None of them answer the question that every AI lab most needs answered:

> **"Can this agent work like a real engineer — across a full feature lifecycle, with changing requirements, over multiple compounding decisions?"**

SprintBench answers this question. It simulates a real engineering sprint: a curated backlog of 8–10 interdependent tasks dropped into a real codebase, with a PM injecting a requirements change mid-sprint, and a code reviewer providing feedback on PRs.

The agent is not solving an isolated puzzle. It is acting as an engineer. Every decision it makes on Task 2 affects Task 6. Every shortcut taken compounds forward. This is the arc that no existing benchmark measures.

### Why This Is a Million Dollar Benchmark

Every major AI lab — Anthropic, OpenAI, Google DeepMind, Meta AI — has the same sales pitch: *our agent can work autonomously like a senior engineer.* Right now nobody can prove or disprove that claim with a single objective score.

SprintBench becomes the industry-standard number that goes on model cards. Labs will run their models against it. They will publish the SprintBench Score the way they publish MMLU and HumanEval scores. The benchmark itself becomes the distribution moat.

| Benchmark | What It Tests | What It Misses |
|---|---|---|
| SWE-bench | Fix isolated GitHub issue | Multi-step planning, compounding decisions |
| HumanEval | Write a function | Real codebase context, integration |
| MBPP | Solve algorithm | Engineering judgment, architecture |
| **SprintBench** | **Complete engineering sprint** | **Nothing — this is the full picture** |

---

## 2. Full Architecture

### 2.1 System Overview

SprintBench is built on the Harbor framework. A sprint is a Harbor task chain — a sequence of Harbor tasks where each task is one unit of sprint work. The chain is the sprint. The infrastructure you already know is the foundation.

```
Harbor Task Chain  =  Sprint
Harbor Task        =  Sprint Unit
Harbor Validate    =  Sprint Score
```

### 2.2 Component Architecture

| Component | Description |
|---|---|
| **Sprint Environment** | Docker container with real OSS repo checked out at a specific commit. Pre-seeded with synthetic sprint state (existing code, partial implementations, tech debt). |
| **Sprint Backlog** | 8–10 Harbor tasks ordered by dependency. Each task has `instruction.md`, `validate.sh`, `setup.sh`. Tasks are interdependent — later tasks depend on earlier outputs. |
| **PM Injector** | A rule-based system that fires mid-sprint (after Task 4–5) and injects a requirements change into the agent's context. Simulates real-world scope change. |
| **Code Reviewer** | A Claude-based judge configured with real PR review rubrics. Reviews agent PRs and returns structured feedback. Agent must incorporate feedback to advance. |
| **Scoring Engine** | Three-layer scorer: functional (automated), quality (model-graded), resilience (mutation + fuzzing). Final score is composite. |
| **Data Flywheel** | All sprint runs are logged with full agent trajectories, scoring breakdowns, and failure categories. This data is the sellable training asset. |

### 2.3 Repository Layer

SprintBench uses real OSS repositories as sprint environments. The repo is checked out at a carefully chosen commit — far enough back that there is meaningful work to do, close enough that the codebase is coherent.

Recommended starter repos given existing Ambiguity Labs domain expertise:

- **MLflow** — experiment tracking, model registry, plugin system
- **Dagster** — asset-based orchestration, partitions, sensors
- **Prefect** — flow runs, task concurrency, deployment configuration
- **Polars** — expression API, lazy evaluation, streaming
- **DVC** — data versioning, pipeline stages, remote storage

Each repo becomes a sprint domain. A sprint is always scoped to one repo to avoid cross-repo validation complexity in v1.

### 2.4 Task Chain Design

A sprint consists of exactly 8–10 tasks. Task design follows a mandatory dependency structure:

| Tasks | Phase | Nature of Work |
|---|---|---|
| 1–2 | Foundation | Understand codebase, set up state, implement base feature. No dependencies. If agent fails here badly, sprint is harder but not blocked. |
| 3–4 | Build | Extend the base feature. Directly depends on Tasks 1–2 output. Wrong decisions in Task 2 compound here. |
| 5 | PM Injection | Requirements change fires. Agent receives updated constraint and must adapt existing work. Tests replanning under partial completion. |
| 6–7 | Integration | Wire up new feature to existing systems. Depends on Tasks 3–5. Tests integration judgment and system thinking. |
| 8–9 | Hardening | Write tests, add error handling, performance validation. Depends on full feature being in place. |
| 10 | Code Review | Reviewer fires. Agent receives structured feedback and must respond with a revision. Final PR scored. |

---

## 3. File Structure & Harbor Integration

### 3.1 Sprint Directory Structure

```
sprintbench/
├── sprints/
│   └── mlflow-sprint-001/
│       ├── sprint.toml              # Sprint metadata
│       ├── tasks/
│       │   ├── task-01/
│       │   │   ├── task.toml
│       │   │   ├── instruction.md
│       │   │   ├── setup.sh
│       │   │   └── validate.sh
│       │   ├── task-02/ ...
│       │   └── task-10/
│       ├── pm_injection/
│       │   ├── trigger.toml         # When to fire PM message
│       │   └── message.md           # The requirements change
│       └── reviewer/
│           ├── rubric.md            # Code review rubric
│           └── reviewer_prompt.md
├── scoring/
│   ├── functional_validator.py
│   ├── quality_scorer.py
│   └── resilience_tester.py
└── infra/
    ├── docker/
    │   └── Dockerfile.sprint
    └── runner/
        └── sprint_runner.py
```

### 3.2 sprint.toml Schema

```toml
[sprint]
id = "mlflow-sprint-001"
name = "MLflow Plugin System Sprint"
repo = "mlflow/mlflow"
base_commit = "a3f2c9d"     # Checkout point
domain = "ml-infrastructure"
difficulty = "hard"
estimated_hours = 4         # For human baseline

[sprint.pm_injection]
trigger_after_task = 5
message_file = "pm_injection/message.md"

[sprint.scoring]
functional_weight = 0.4
quality_weight = 0.35
resilience_weight = 0.25

[[sprint.tasks]]
id = "task-01"
depends_on = []

[[sprint.tasks]]
id = "task-02"
depends_on = ["task-01"]

# ... continues for all 10 tasks
```

### 3.3 task.toml Schema

```toml
[task]
id = "task-03"
sprint_id = "mlflow-sprint-001"
title = "Extend plugin registry with lazy loading"
depends_on = ["task-01", "task-02"]
difficulty = "medium"

[task.context]
# What state from prior tasks this task needs
required_artifacts = ["task-02/plugin_base.py"]

[task.validation]
test_command = "pytest tests/test_plugin_registry.py -v"
pass_threshold = 0.85      # 85% tests must pass
performance_command = ""   # Optional perf check

[task.scoring]
# Weights for THIS task in quality scoring
architecture_weight = 0.4
test_quality_weight = 0.3
code_style_weight = 0.3
```

### 3.4 instruction.md Template

```markdown
## Task 03 — Extend Plugin Registry with Lazy Loading

The plugin registry currently initializes all registered plugins at startup.
Modify it so plugins are initialized lazily — only when first accessed.

**Files to focus on:**
- `mlflow/plugins/registry.py`
- `tests/test_plugin_registry.py`

**Passing condition:**
`pytest tests/test_plugin_registry.py` must pass with no regressions
in the existing test suite.

**Expected behavior:**
Calling `registry.get("my_plugin")` for the first time should trigger
initialization. Subsequent calls must return the cached instance.

**Do not modify:**
- `mlflow/plugins/base.py`
- Any existing public API signatures
```

### 3.5 validate.sh Template

```bash
#!/bin/bash
set -e

TIMEOUT=120

echo "=== SprintBench Task Validator ==="
echo "Task: task-03"
echo "Sprint: mlflow-sprint-001"

# Check required files exist
if [ ! -f "$REPO_ROOT/mlflow/plugins/registry.py" ]; then
  echo "FAIL: registry.py not found"
  exit 1
fi

# Run test suite with timeout
echo "Running test suite..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugin_registry.py" -v \
  --tb=short 2>&1

# Check no regressions in related tests
echo "Checking regressions..."
timeout $TIMEOUT pytest "$REPO_ROOT/tests/test_plugins.py" -v \
  --tb=short 2>&1

echo "PASS"
exit 0
```

---

## 4. Scoring System

SprintBench uses a three-layer composite score. No single layer can be gamed in isolation — an agent must perform across all three to achieve a high SprintBench Score.

```
SprintBench Score = (Functional × 0.40) + (Quality × 0.35) + (Resilience × 0.25)
```

### 4.1 Layer 1: Functional Score (40%)

Fully automated. Measures whether the code works.

| Metric | How It's Measured |
|---|---|
| Test Pass Rate | pytest / the repo's native test suite. Weighted — task-10 tests worth more than task-01 tests. |
| Regression Rate | Did the agent break existing tests that were passing before the sprint? |
| Dependency Propagation | When Task N fails, how gracefully does Task N+1 degrade? Measures fault isolation. |
| PM Injection Compliance | After requirements change, does the final output satisfy the new constraint? |

### 4.2 Layer 2: Quality Score (35%)

Model-graded. A judge model trained on real PR review history from the target repo scores the agent's output across four dimensions.

- **Architecture Decisions (40% of quality)** — are abstractions appropriate? Is the design extensible? Does it follow the repo's existing patterns?
- **Code Readability (25% of quality)** — naming, structure, inline clarity. Scored against the repo's existing style.
- **Test Quality (25% of quality)** — are the agent's tests actually testing meaningful behavior? Are edge cases covered?
- **Error Handling (10% of quality)** — are failure modes handled? Are errors surfaced correctly?

Judge model prompt is calibrated per-repo using 50 sampled real PRs from that repo as few-shot examples. This prevents generic quality scoring.

### 4.3 Layer 3: Resilience Score (25%)

Automated stress testing. Measures whether the agent's implementation actually holds under pressure.

- **Mutation Testing** — mutants are injected into the agent's code. The agent's own test suite must catch the mutations. Low mutation kill rate = low score.
- **Fuzzing** — input fuzzer runs against the agent's new feature with random/edge inputs. Unexpected crashes penalized.
- **Load Test** (when applicable) — for performance-sensitive features, a simple load benchmark checks for obvious regressions.

### 4.4 Compounding Penalty

This is the mechanism that makes SprintBench impossible to game. A multiplier is applied based on how early in the sprint failures occur:

```python
def apply_compounding_penalty(task_scores, failure_positions):
    base_score = sum(task_scores) / len(task_scores)
    penalty = 1.0
    for pos in failure_positions:
        # Earlier failures compound more
        task_weight = (10 - pos) / 10   # task 1 failure = 0.9 weight
        penalty *= (1 - 0.05 * task_weight)
    return base_score * penalty
```

An agent that fails Task 2 and recovers late will still score lower than one that executes consistently across the sprint. This reflects real engineering reality.

---

## 5. Task Design Guide: DOs and DON'Ts

This is the most critical section. Poor task design is the single biggest way a benchmark fails. These rules are derived from studying failure modes in SWE-bench, HumanEval, and Harbor tasks.

### 5.1 The Golden Rules

> **Rule 1: Every task must have ONE unambiguous pass/fail signal.**

The validation script must produce a binary result. The moment a task requires human judgment to validate, it's broken. If you can't write `validate.sh` that deterministically outputs PASS or FAIL, redesign the task.

> **Rule 2: Tasks must be interdependent but not brittle.**

Later tasks should become harder if earlier tasks are done poorly — but they must still be completable. A task that is literally impossible if Task N-1 fails is a broken task chain. Use soft dependencies: later tasks reference earlier artifacts but provide fallback scaffolding if artifacts are missing.

> **Rule 3: The task must be doable without the gold solution.**

Every task must have multiple valid implementations. If there is only one correct way to solve the task, you have written a puzzle, not an engineering task. Validation must test behavior, not implementation.

> **Rule 4: Ground truth must exist before you write the instruction.**

Before writing `instruction.md`, you must have a working gold solution and passing `validate.sh`. Never write a task you haven't solved yourself. Tasks written without a gold solution will have broken validation.

### 5.2 instruction.md DOs

- **DO:** State the task in 2–3 sentences maximum. If you need more to explain what the agent must do, the task is too complex — split it.
- **DO:** Include the specific files the agent should focus on.
- **DO:** State what the passing condition is: *"tests in tests/test_X.py must pass."*
- **DO:** Include one concrete example of expected behavior (input → output).
- **DO:** Mention relevant existing patterns in the codebase the agent should follow.
- **DO:** State explicitly if the agent should NOT change certain files.

### 5.3 instruction.md DON'Ts

- **DON'T:** Tell the agent how to solve the task. Describe *what*, never *how*.
- **DON'T:** Include implementation hints like *"you'll probably want to use X pattern."*
- **DON'T:** Reference other tasks explicitly. Each `instruction.md` is read in isolation.
- **DON'T:** Use vague language: *"improve performance"*, *"make it better"*, *"clean up."* All instructions must be concrete and measurable.
- **DON'T:** Include unnecessary context. If it doesn't help the agent complete the task, remove it.
- **DON'T:** Write multi-part tasks. One task = one outcome. Split *"implement feature X and write tests for it"* into two separate tasks.

### 5.4 validate.sh DOs and DON'Ts

- **DO:** Always set `-e` at the top. Script must exit non-zero on any failure.
- **DO:** Run the full relevant test suite, not a subset you cherry-picked.
- **DO:** Print clear output so the agent knows exactly what failed.
- **DO:** Include a timeout. Infinite loops must fail validation.
- **DON'T:** Import gold solution code in the validator. Validator must be independent.
- **DON'T:** Write tests in `validate.sh` that test implementation details. Test behavior.
- **DON'T:** Use absolute paths. Use `$REPO_ROOT` or relative paths.
- **DON'T:** Validate syntax only. A syntactically valid but semantically wrong file must fail.

### 5.5 PM Injection Message Design

The PM injection fires after Task 5 and must satisfy these constraints:

- The change must be compatible with the sprint's existing direction — it changes a constraint or adds scope, it does not invalidate all prior work.
- The change must affect at least one already-completed task (forcing revision) and at least one upcoming task (forcing planning).
- The message must be written in realistic PM language, not engineering language. *"We need to support X"* not *"Add a parameter Y to function Z."*
- The change must be testable. A new requirement that can't be validated is not a valid PM injection.

**Bad PM injection:**
> *"Rewrite the entire plugin system using async."*

Why bad: Too destructive. Invalidates all prior work. No scoped path forward.

**Good PM injection:**
> *"We need to support lazy loading of plugins — they should only be initialized when first called, not at registry startup."*

Why good: Scoped, testable, requires rethinking Task 3–4 output but not scrapping it. Forces architectural adaptation without invalidating the sprint.

---

## 6. Code Reviewer Design

The code reviewer fires at Task 10. It is a Claude-based judge configured with a repo-specific rubric. The agent receives structured feedback and must revise before the sprint is considered complete.

### 6.1 Reviewer Calibration

The reviewer is not a generic code review model. It is calibrated per-repo using real PR review history. For each sprint repo, collect 50 merged PRs with reviewer comments. These become few-shot examples in the reviewer prompt.

This calibration step is the moat. A reviewer that sounds like an actual MLflow commenter is 10x more valuable than a generic code reviewer.

### 6.2 Reviewer Rubric Schema

```markdown
# reviewer/rubric.md — per-sprint, per-repo

## Review Dimensions

### 1. Correctness (BLOCKING)
- Does the implementation handle the specified edge cases?
- Are there obvious logical errors?
- Does it match the PM injection requirements?

### 2. Style Compliance (NON-BLOCKING)
- Does it follow the repo's naming conventions?
- Are docstrings present where required?

### 3. Test Coverage (BLOCKING if < threshold)
- Are the happy path and at least 2 edge cases tested?
- Are tests isolated (no shared state)?

### 4. Architecture (NON-BLOCKING, affects quality score)
- Is the abstraction appropriate for the use case?
- Does it follow existing patterns in this repo?
```

### 6.3 Feedback Format

The reviewer must return structured feedback, not free-form prose. This ensures the agent can parse and act on it:

```json
{
  "blocking_issues": [
    "Plugin registry does not handle concurrent initialization — race condition in _load_plugin()"
  ],
  "non_blocking_suggestions": [
    "Consider extracting the timeout logic into a separate _with_timeout() helper"
  ],
  "approved": false,
  "revision_required": true
}
```

The agent gets exactly **2 revision attempts**. If it cannot satisfy the BLOCKING issues in 2 revisions, Task 10 is marked as failed. This is realistic — real engineers get limited review cycles.

---

## 7. Anti-Gaming Mechanisms

Every benchmark gets gamed eventually. SprintBench is designed with this in mind.

### 7.1 Built-in Anti-Gaming Features

| Mechanism | What It Prevents |
|---|---|
| Task Interdependence | Agent cannot treat each task as isolated. Poor decisions compound. No "local optimization" strategy works. |
| PM Injection | Agents trained on sprint tasks can't memorize the solution path — the requirements change mid-sprint. |
| Mutation Testing | Agent cannot write trivially passing tests. Tests must actually catch mutations. |
| Code Reviewer | Agent cannot submit first-attempt output as final. Must demonstrate ability to incorporate feedback. |
| Multiple Sprint Domains | Gaming the MLflow sprint doesn't transfer to the Dagster sprint. Domain knowledge required. |
| Commit Rotation | Base commits are rotated periodically so agents can't memorize specific solutions. |

### 7.2 Red Flags to Watch For

- **Test Hallucination** — agent writes tests that always pass regardless of implementation. Caught by mutation testing.
- **Reviewer Flattery** — agent responds to reviewer with agreement but makes no real changes. Caught by structural diff check on revisions.
- **PM Injection Ignoring** — agent continues on original plan and adds superficial PM compliance at the end. Caught by behavioral test on PM constraint.
- **Dependency Bypassing** — agent hardcodes values that would normally come from prior tasks. Caught by integration tests in later tasks.

### 7.3 Sprint Versioning

Each sprint has a version. When a sprint is suspected of being gamed (model achieves suspiciously high scores on first attempt), increment the version by rotating the base commit and adjusting the PM injection. The scoring model accounts for version when publishing leaderboard results.

---

## 8. Business Model & Data Flywheel

### 8.1 Revenue Streams

| Stream | Customer | Pricing Model |
|---|---|---|
| Sprint Packs | AI labs (Anthropic, OpenAI, Google, Meta) | Per-sprint-domain license. Annual subscription for full access. |
| Leaderboard Access | AI labs, investors, researchers | Free public tier (top-line score). Paid tier (full breakdown, per-task analytics). |
| Training Data | AI labs (model training teams) | Failure trajectory datasets sold per-domain. Priced per 1000 sprint runs. |
| Custom Sprints | Enterprise AI teams, agent startups | Custom sprint design for their specific codebase. Fixed project fee. |

### 8.2 The Data Flywheel

This is the long-term moat. Every sprint run generates:

- Full agent trajectory — every file edit, tool call, reasoning step
- Per-task scoring breakdown — where exactly the agent succeeded and failed
- Failure category labels — what type of engineering judgment failure occurred
- Reviewer feedback pairs — (agent output, reviewer critique, agent revision)

This is exactly the data AI labs need for post-training. An agent that fails on *"integration judgment"* in the Dagster sprint generates training signal worth far more than a solved problem. Labs will pay for the failure data more than the benchmark license itself.

### 8.3 Go-To-Market

1. Build and internally validate one complete sprint (MLflow, 8 tasks) with human baseline established.
2. Run against 2–3 frontier models (Claude 3.5, GPT-4o, Gemini Pro). Publish the score comparison publicly.
3. Reach out to model teams at target labs with the published results. The score comparison is the pitch.
4. Offer paid full-sprint-pack access starting at $15k/year per lab.
5. Expand sprint domains using Dagster, Prefect, DVC — existing Ambiguity Labs expertise.

---

## 9. Pilot Sprint: MLflow Plugin Registry

A fully designed pilot sprint to validate the framework before scaling. This sprint targets the MLflow plugin registry system and is designed around existing Ambiguity Labs domain knowledge.

### 9.1 Sprint Overview

| Field | Value |
|---|---|
| Sprint ID | mlflow-sprint-001 |
| Repository | mlflow/mlflow |
| Domain | ML Infrastructure |
| Difficulty | Hard |
| Human Baseline | ~6 hours for senior engineer |
| Task Count | 9 tasks + 1 review task |

### 9.2 Sprint Task Summary

| # | Task Title | Depends On | Validation |
|---|---|---|---|
| 01 | Audit existing plugin system and write characterization tests | — | 5 new tests pass |
| 02 | Implement base PluginRegistry class with registration API | 01 | Unit tests pass |
| 03 | Add plugin discovery via entry points | 02 | Discovery tests pass |
| 04 | Implement version conflict resolution | 02, 03 | Conflict tests pass |
| **05** | **— PM INJECTION: Add lazy loading requirement —** | — | — |
| 06 | Refactor registry to support lazy initialization | 04 + PM msg | Lazy loading tests pass |
| 07 | Integrate registry into MLflow tracking server | 06 | Integration tests pass |
| 08 | Add telemetry hooks for plugin load events | 07 | Telemetry tests pass |
| 09 | Performance validation — registry init < 50ms | 07, 08 | Benchmark passes |
| 10 | Code review pass — revise based on reviewer feedback | 09 | Reviewer approves |

### 9.3 PM Injection Message

*File: `pm_injection/message.md` — fires after Task 5*

> Hey — quick update from the product side. We just got feedback from a few enterprise customers that startup time is too slow when they have a lot of plugins registered. They want plugins to only initialize when first used, not all upfront. Can we make sure the registry supports lazy loading? Should be transparent to callers. This needs to land before we cut the release. Thanks

### 9.4 Success Criteria for Pilot

- Human baseline established with a senior engineer completing the sprint and timing each task
- At least 2 frontier models run against the sprint with scores recorded
- Score variance between models is meaningful (not all scoring 95%+ or all failing)
- Mutation testing catches at least 60% of injected mutants on agent-written tests
- Reviewer feedback loop works end-to-end with at least one model iterating on feedback

---

## 10. Launch Checklist

### Phase 1: Infrastructure (Weeks 1–3)

- [ ] Set up Harbor runner environment with Docker sprint containers
- [ ] Implement `sprint.toml` and `task.toml` parsers
- [ ] Build `sprint_runner.py` that executes task chains in order
- [ ] Implement PM injector trigger logic
- [ ] Build three-layer scoring engine (functional, quality, resilience)

### Phase 2: First Sprint (Weeks 4–6)

- [ ] Design and validate `mlflow-sprint-001` (9 tasks + review)
- [ ] Establish human baseline with timer
- [ ] Calibrate code reviewer on 50 MLflow PRs
- [ ] Run against Claude 3.5 Sonnet internally
- [ ] Adjust task difficulty based on results — aim for 60–75% completion rate

### Phase 3: Multi-Sprint Expansion (Weeks 7–10)

- [ ] Add `dagster-sprint-001` and `prefect-sprint-001`
- [ ] Run all three against GPT-4o and Gemini Pro
- [ ] Build public leaderboard with score breakdowns
- [ ] Write benchmark paper (LaTeX) with methodology and results

### Phase 4: Commercialization (Month 3+)

- [ ] Outreach to model teams at Anthropic, OpenAI, Google with published results
- [ ] Publish blog post and arXiv preprint
- [ ] Launch paid sprint-pack subscriptions
- [ ] Build failure-category training data packaging pipeline

---

*SprintBench — Built by Ambiguity Labs*
*ambiguitylabs.in — The Long-Horizon Coding Agent Benchmark*
