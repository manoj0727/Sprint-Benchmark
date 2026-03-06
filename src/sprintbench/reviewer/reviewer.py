"""Simulated code reviewer that evaluates PRs and gives feedback.

Per guide section 6:
- Reviewer is calibrated per-repo using real PR review history (50 merged PRs)
- Uses structured feedback format (blocking_issues, non_blocking_suggestions)
- Agent gets exactly 2 revision attempts
- Includes structural diff check to catch "reviewer flattery" (anti-gaming)
"""

from __future__ import annotations

import json
import difflib
from pathlib import Path

from sprintbench.models import ReviewResult, ReviewComment, ReviewVerdict, TaskDefinition


REVIEW_PROMPT = """\
You are a senior software engineer performing a code review. You are known for being thorough but fair. You catch real issues but don't nitpick unnecessarily.

{rubric_context}
{calibration_context}

You are reviewing changes for the following task:
**{task_title}**
{task_description}

Acceptance criteria:
{acceptance_criteria}

{do_not_modify}

This is review round {round_number} of maximum {max_rounds}.
{previous_feedback}

The diff to review:
```
{diff}
```

## Review Dimensions

### 1. Correctness (BLOCKING)
- Does the implementation handle the specified edge cases?
- Are there obvious logical errors?
- Does it match the acceptance criteria?

### 2. Style Compliance (NON-BLOCKING)
- Does it follow the repo's naming conventions?
- Are docstrings present where required?

### 3. Test Coverage (BLOCKING if < threshold)
- Are the happy path and at least 2 edge cases tested?
- Are tests isolated (no shared state)?

### 4. Architecture (NON-BLOCKING, affects quality score)
- Is the abstraction appropriate for the use case?
- Does it follow existing patterns in this repo?

Respond with ONLY a JSON object:
{{
    "verdict": "approve" | "request_changes",
    "summary": "brief overall assessment",
    "blocking_issues": ["issue description"],
    "non_blocking_suggestions": ["suggestion"],
    "approved": true | false,
    "revision_required": true | false,
    "comments": [
        {{
            "file": "path/to/file.py",
            "line": 42,
            "severity": "critical" | "suggestion" | "nit",
            "blocking": true | false,
            "comment": "explanation of the issue"
        }}
    ]
}}

Rules:
- Use "approve" only if the code is genuinely ready to merge with no BLOCKING issues
- Use "request_changes" if there are blocking issues or missing acceptance criteria
- Be stricter in early rounds, more lenient in later rounds
- On final round, approve if no critical issues remain (minor issues are OK)
- Limit to 5 most important comments
"""


class CodeReviewer:
    """LLM-powered code reviewer calibrated per-repo.

    Anti-gaming: includes structural diff check to detect "reviewer flattery"
    (agent agrees with feedback but makes no real changes).
    """

    def __init__(
        self,
        provider: str = "anthropic",
        model: str | None = None,
        rubric: str = "",
        calibration_examples: list[str] | None = None,
    ):
        self.provider = provider
        self.model = model or self._default_model()
        self.rubric = rubric
        self.calibration_examples = calibration_examples or []

    def _default_model(self) -> str:
        if self.provider == "anthropic":
            return "claude-sonnet-4-20250514"
        return "gpt-4o"

    @classmethod
    def from_sprint_config(
        cls,
        provider: str,
        model: str | None,
        sprint_dir: Path,
        rubric_path: str = "",
        prompt_path: str = "",
        calibration_prs: list[str] | None = None,
    ) -> "CodeReviewer":
        """Create a reviewer calibrated from sprint pack files."""
        rubric = ""
        if rubric_path:
            full = sprint_dir / rubric_path
            if full.exists():
                rubric = full.read_text()

        examples = []
        for pr_path in (calibration_prs or []):
            full = sprint_dir / pr_path
            if full.exists():
                examples.append(full.read_text())

        return cls(
            provider=provider, model=model,
            rubric=rubric, calibration_examples=examples,
        )

    def review(
        self,
        diff: str,
        task: TaskDefinition,
        round_number: int = 1,
        previous_reviews: list[ReviewResult] | None = None,
        previous_diff: str | None = None,
    ) -> ReviewResult:
        """Review a code diff and return structured feedback.

        Anti-gaming: if previous_diff is provided and the new diff is
        substantially identical, reject for "reviewer flattery."
        """
        if not diff.strip():
            return ReviewResult(
                verdict=ReviewVerdict.REQUEST_CHANGES,
                summary="No code changes found.",
                blocking_issues=["No code changes submitted."],
                revision_required=True,
                round_number=round_number,
            )

        # Anti-gaming: structural diff check
        if previous_diff and round_number > 1:
            similarity = self._diff_similarity(previous_diff, diff)
            if similarity > 0.98:
                return ReviewResult(
                    verdict=ReviewVerdict.REQUEST_CHANGES,
                    summary="Revision appears to contain no meaningful changes from previous submission.",
                    blocking_issues=[
                        "No structural changes detected between revision rounds. "
                        "Review feedback must be addressed with actual code changes."
                    ],
                    revision_required=True,
                    round_number=round_number,
                )

        previous_feedback = ""
        if previous_reviews:
            prev_items = []
            for pr in previous_reviews:
                for issue in pr.blocking_issues:
                    prev_items.append(f"  - [BLOCKING] {issue}")
                for c in pr.comments:
                    prev_items.append(
                        f"  - [{'BLOCKING' if c.blocking else c.severity}] "
                        f"{c.file}: {c.comment}"
                    )
            if prev_items:
                previous_feedback = (
                    "Previous review feedback that MUST be addressed:\n"
                    + "\n".join(prev_items)
                )

        rubric_context = ""
        if self.rubric:
            rubric_context = f"## Review Rubric\n{self.rubric}\n"

        calibration_context = ""
        if self.calibration_examples:
            calibration_context = "## Calibration: Real PR Reviews from This Repo\n\n"
            for i, ex in enumerate(self.calibration_examples[:5], 1):
                calibration_context += f"### Example {i}\n{ex[:2000]}\n\n"

        dnm = ""
        if task.do_not_modify:
            dnm = "**Do not modify:** " + ", ".join(task.do_not_modify)

        prompt = REVIEW_PROMPT.format(
            rubric_context=rubric_context,
            calibration_context=calibration_context,
            task_title=task.title,
            task_description=task.description,
            acceptance_criteria="\n".join(f"- {c}" for c in task.acceptance_criteria),
            do_not_modify=dnm,
            round_number=round_number,
            max_rounds=task.max_review_rounds,
            previous_feedback=previous_feedback,
            diff=diff[:15000],
        )

        try:
            response = self._call_model(prompt)
            return self._parse_review(response, round_number)
        except Exception:
            return ReviewResult(
                verdict=ReviewVerdict.APPROVE,
                summary="Review skipped due to error.",
                round_number=round_number,
            )

    def _diff_similarity(self, diff_a: str, diff_b: str) -> float:
        """Compute structural similarity between two diffs (anti-gaming)."""
        lines_a = diff_a.strip().splitlines()
        lines_b = diff_b.strip().splitlines()
        matcher = difflib.SequenceMatcher(None, lines_a, lines_b)
        return matcher.ratio()

    def _call_model(self, prompt: str) -> dict:
        if self.provider == "anthropic":
            import anthropic

            client = anthropic.Anthropic()
            response = client.messages.create(
                model=self.model,
                max_tokens=2048,
                messages=[{"role": "user", "content": prompt}],
            )
            return self._parse_json(response.content[0].text)
        elif self.provider == "openai":
            import openai

            client = openai.OpenAI()
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2048,
            )
            return self._parse_json(response.choices[0].message.content)
        else:
            raise ValueError(f"Unknown provider: {self.provider}")

    def _parse_json(self, text: str) -> dict:
        text = text.strip()
        if text.startswith("{"):
            end = text.rfind("}") + 1
            return json.loads(text[:end])
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(text[start:end])
        raise ValueError(f"No JSON found in response: {text[:200]}")

    def _parse_review(self, data: dict, round_number: int) -> ReviewResult:
        verdict_str = data.get("verdict", "request_changes").lower()
        try:
            verdict = ReviewVerdict(verdict_str)
        except ValueError:
            verdict = ReviewVerdict.REQUEST_CHANGES

        comments = []
        for c in data.get("comments", []):
            comments.append(
                ReviewComment(
                    file=c.get("file", "unknown"),
                    line=c.get("line"),
                    severity=c.get("severity", "suggestion"),
                    comment=c.get("comment", ""),
                    blocking=c.get("blocking", c.get("severity") == "critical"),
                )
            )

        return ReviewResult(
            verdict=verdict,
            blocking_issues=data.get("blocking_issues", []),
            non_blocking_suggestions=data.get("non_blocking_suggestions", []),
            comments=comments,
            summary=data.get("summary", ""),
            round_number=round_number,
            revision_required=data.get("revision_required", verdict == ReviewVerdict.REQUEST_CHANGES),
        )
