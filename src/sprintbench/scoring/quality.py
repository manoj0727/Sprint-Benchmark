"""Layer 2: Model-graded engineering quality scoring (35% weight).

Quality dimensions per guide:
- Architecture Decisions: 40% of quality
- Code Readability: 25% of quality
- Test Quality: 25% of quality
- Error Handling: 10% of quality

Judge model is calibrated per-repo using real PR review examples as few-shot.
"""

from __future__ import annotations

import json
from pathlib import Path

from sprintbench.models import QualityScore


QUALITY_JUDGE_PROMPT = """\
You are a senior software engineer reviewing code changes. Score the following diff on four dimensions, each from 0.0 to 1.0.

{calibration_context}

## Scoring Dimensions

1. **Architecture Decisions** (0-1): Are abstractions appropriate? Is the design extensible? Does it follow the repo's existing patterns?
2. **Code Readability** (0-1): Naming, structure, inline clarity. Scored against the repo's existing style.
3. **Test Quality** (0-1): Are the agent's tests actually testing meaningful behavior? Are edge cases covered? Are tests isolated?
4. **Error Handling** (0-1): Are failure modes handled? Are errors surfaced correctly?

## Task Context
**Task:** {task_title}
{task_description}

**Acceptance criteria:**
{acceptance_criteria}

{do_not_modify}

## The Diff
```
{diff}
```

Respond with ONLY a JSON object:
{{"architecture": 0.X, "readability": 0.X, "test_quality": 0.X, "error_handling": 0.X, "reasoning": "brief explanation"}}
"""


class QualityScorer:
    """Uses a judge model to score engineering quality of code changes.

    Per guide: judge model is calibrated per-repo using 50 sampled real PRs
    as few-shot examples. This prevents generic quality scoring.
    """

    def __init__(
        self,
        judge_provider: str = "anthropic",
        judge_model: str | None = None,
        calibration_examples: list[str] | None = None,
    ):
        self.judge_provider = judge_provider
        self.judge_model = judge_model or self._default_model()
        self.calibration_examples = calibration_examples or []

    def _default_model(self) -> str:
        if self.judge_provider == "anthropic":
            return "claude-sonnet-4-20250514"
        return "gpt-4o"

    def _build_calibration_context(self) -> str:
        if not self.calibration_examples:
            return ""
        context = "## Calibration: Real PR Review Examples from This Repo\n\n"
        for i, example in enumerate(self.calibration_examples[:10], 1):
            context += f"### Example {i}\n{example}\n\n"
        context += (
            "Score the diff below using the same standards demonstrated "
            "in these real examples from this repository.\n"
        )
        return context

    def _call_judge(self, prompt: str) -> dict:
        if self.judge_provider == "anthropic":
            return self._call_anthropic(prompt)
        elif self.judge_provider == "openai":
            return self._call_openai(prompt)
        else:
            raise ValueError(f"Unknown judge provider: {self.judge_provider}")

    def _call_anthropic(self, prompt: str) -> dict:
        import anthropic

        client = anthropic.Anthropic()
        response = client.messages.create(
            model=self.judge_model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        return self._parse_json_response(response.content[0].text)

    def _call_openai(self, prompt: str) -> dict:
        import openai

        client = openai.OpenAI()
        response = client.chat.completions.create(
            model=self.judge_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1024,
        )
        return self._parse_json_response(response.choices[0].message.content)

    def _parse_json_response(self, text: str) -> dict:
        text = text.strip()
        if text.startswith("{"):
            end = text.rfind("}") + 1
            return json.loads(text[:end])
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(text[start:end])
        raise ValueError(f"Could not parse JSON from judge response: {text[:200]}")

    def score(
        self,
        diff: str,
        task_description: str,
        task_title: str = "",
        acceptance_criteria: list[str] | None = None,
        do_not_modify: list[str] | None = None,
        per_task_weights: dict[str, float] | None = None,
    ) -> QualityScore:
        """Score the quality of a code diff.

        Quality weights per guide:
        - Architecture: 40%
        - Readability: 25%
        - Test Quality: 25%
        - Error Handling: 10%
        """
        if not diff.strip():
            return QualityScore(score=0.0)

        dnm_text = ""
        if do_not_modify:
            dnm_text = "**Do not modify:** " + ", ".join(do_not_modify)

        prompt = QUALITY_JUDGE_PROMPT.format(
            calibration_context=self._build_calibration_context(),
            task_title=task_title,
            task_description=task_description,
            acceptance_criteria="\n".join(
                f"- {c}" for c in (acceptance_criteria or [])
            ),
            do_not_modify=dnm_text,
            diff=diff[:15000],
        )

        try:
            scores = self._call_judge(prompt)
            architecture = float(scores.get("architecture", 0))
            readability = float(scores.get("readability", 0))
            test_quality = float(scores.get("test_quality", 0))
            error_handling = float(scores.get("error_handling", 0))

            # Weighted average per guide: 40/25/25/10
            w = per_task_weights or {}
            arch_w = w.get("architecture_weight", 0.40)
            read_w = w.get("code_style_weight", 0.25)
            test_w = w.get("test_quality_weight", 0.25)
            err_w = 1.0 - arch_w - read_w - test_w

            overall = (
                arch_w * architecture
                + read_w * readability
                + test_w * test_quality
                + max(0, err_w) * error_handling
            )

            return QualityScore(
                architecture=round(architecture, 4),
                readability=round(readability, 4),
                test_quality=round(test_quality, 4),
                error_handling=round(error_handling, 4),
                score=round(overall, 4),
            )
        except Exception:
            return QualityScore(score=0.0)
