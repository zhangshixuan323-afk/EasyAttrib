"""AFA paper reconstruction using EasyAttrib's public contracts."""

import json
import re
from dataclasses import dataclass

from easyattrib.method_support import EditableMethod
from easyattrib.models import ParseError
from easyattrib.schema import JSONValue, Prediction

from .prompts import TEMPLATES


@dataclass(frozen=True)
class AFA(EditableMethod):
    """Track progress and plans over complete prefixes, stopping at first error."""

    parse_retries: int = 2
    name: str = "afa"
    version: str = "afa-paper-reconstruction-3"

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {**super().configuration(), "parser_version": "afa-markdown-v2"}

    def __post_init__(self):
        """Validate method settings."""
        super().__post_init__()
        if type(self.parse_retries) is not int or self.parse_retries < 0:
            raise ValueError("parse_retries must be a nonnegative integer")

    def default_prompts(self):
        """Return the four editable stage templates."""
        return dict(TEMPLATES)

    def prompt_variables_for(self, slot):
        """Describe a stage's template placeholders."""
        return set(re.findall(r"\{\{([a-z_]+)\}\}", TEMPLATES[slot]))

    def _ask(self, ctx, slot, parse, **values):
        prompt = self.prompt(slot, **values)
        error = None
        for attempt in range(self.parse_retries + 1):
            suffix = (
                ""
                if not attempt
                else f"\nOutput format error: {error}. Return the required format."
            )
            raw = ctx.chat([{"role": "user", "content": prompt + suffix}])
            try:
                return parse(raw)
            except (ValueError, TypeError) as exc:
                error = str(exc)
        raise ParseError(f"AFA {slot}: {error}")

    @staticmethod
    def _tracking(raw):
        summary = re.search(
            r"(?:\*\*|__)?\s*Step summary\s*(?:\*\*|__)?\s*:[ \t]*"
            r"(?:\*\*|__)?[ \t]*(.*?)"
            r"(?=\n[ \t]*(?:\*\*|__)?\s*Positive information\s*(?:\*\*|__)?\s*:)",
            raw,
            re.S | re.I,
        )
        if not summary or not summary[1].strip():
            raise ValueError("Missing step summary")
        result = {"summary": summary[1].strip()}
        for key in ("Positive", "Negative"):
            match = re.search(
                r"(?:\*\*|__)?\s*"
                + key
                + r" information\s*(?:\*\*|__)?\s*:\s*(?:\*\*|__)?\s*",
                raw,
                re.I,
            )
            if not match:
                raise ValueError(f"Missing {key} information")
            value, _ = json.JSONDecoder().raw_decode(raw[match.end() :])
            if not isinstance(value, list) or any(
                not isinstance(v, str) for v in value
            ):
                raise ValueError(f"{key} information must be a string list")
            result[key.lower()] = value
        return result

    @staticmethod
    def _plan(raw):
        match = re.search(
            r"(?:\*\*|__)?\s*Plan\s*(?:\*\*|__)?\s*:\s*(?:\*\*|__)?\s*(.*)",
            raw,
            re.S | re.I,
        )
        if not match:
            raise ValueError("Missing Plan field")
        return match[1].strip()

    @staticmethod
    def _evaluation(raw):
        matches = list(
            re.finditer(
                r"(?:^|\n)\s*(?:\*\*|__|`)?\s*1\.\s*(?:\*\*|__|`)?\s*(Yes|No)\b"
                r"(?:\s*(?:\*\*|__|`)?\s*[.!:;,-]?)*\s*"
                r"(?:\*\*|__|`)?\s*2\.\s*(?:\*\*|__|`)?\s*Explanation\s*"
                r"(?:\*\*|__|`)?\s*:\s*(?:(?:\*\*|__|`)\s*)*"
                r"(.*?)(?=(?:\r?\n\s*(?:\*\*|__|`)?\s*1\.\s*(?:\*\*|__|`)?\s*"
                r"(?:Yes|No)\b)|\Z)",
                raw,
                re.I | re.S,
            )
        )
        if not matches:
            raise ValueError("Expected Yes/No and explanation")
        match = matches[-1]
        explanation = re.sub(
            r"^\s*(?:\*\*|__|`)+\s*|\s*(?:\*\*|__|`)+\s*$", "", match[2]
        ).strip()
        if not explanation:
            raise ValueError("Expected nonempty explanation")
        return match[1].lower() == "yes", explanation

    def predict(self, case, ctx):
        """Evaluate original steps without truncation or future-step access."""
        memory: list[str] = []
        summaries: list[str] = []
        pairs: list[tuple[str, str]] = []
        decisions: list[JSONValue] = []
        question = case.question
        if case.context:
            question += "\nSYSTEM CONTEXT:\n" + case.context
        # Reference answers are unused under the paper's no-answer protocol.
        for index, event in enumerate(case.events):
            values = {
                "question": question,
                "id": index,
                "agent": event.actor,
                "current_step": event.text,
            }
            record = self._ask(
                ctx,
                "progress_tracking",
                self._tracking,
                **values,
                experience="\n".join(memory),
            )
            memory.append(
                f"[Step {index} - {event.actor}] Summary: {record['summary']}\n"
                f"[Positive] {json.dumps(record['positive'], ensure_ascii=False)}\n"
                f"[Negative] {json.dumps(record['negative'], ensure_ascii=False)}"
            )
            summaries.append(record["summary"])
            cumulative = "\n".join(f"[U{i}] {s}" for i, s in enumerate(summaries))
            plan = (
                self._ask(
                    ctx, "planning_extraction", self._plan, current_step=event.text
                )
                if index == 0
                else ""
            )
            if not plan:
                history = "\n\n".join(
                    f"[Pair {i}]\nCUMULATIVE SUMMARY:\n{s}\nPAST PLAN:\n{p}"
                    for i, (s, p) in enumerate(pairs)
                )
                plan = self._ask(
                    ctx,
                    "planning_generation",
                    self._plan,
                    question=question,
                    cumulative_summary=cumulative,
                    context_pairs=history,
                )
            pairs.append((cumulative, plan))
            error, reason = self._ask(
                ctx,
                "evaluation",
                self._evaluation,
                **values,
                step_summary=record["summary"],
                sub_sequent_plan=plan,
                experience="\n".join(memory),
            )
            decisions.append(
                dict(
                    event_id=event.id,
                    is_error=error,
                    reason=reason,
                    plan=plan,
                    **record,
                )
            )
            if error and event.attributable:
                return Prediction(
                    event.actor, event.id, reason, details={"decisions": decisions}
                )
        return Prediction(
            status="abstained",
            reason="No decisive error detected",
            details={"decisions": decisions},
        )
