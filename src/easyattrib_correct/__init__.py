"""Who&When CORRECT with frozen, leave-one-out trajectory retrieval."""

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from easyattrib.method_support import EditableMethod
from easyattrib.models import ParseError
from easyattrib.schema import Prediction
from easyattrib.storage import digest


def trace_key(case):
    """Identify a release trace without labels, answers or file path conventions."""
    return digest([case.question, [[e.actor, e.text] for e in case.events]])


@dataclass(frozen=True)
class Correct(EditableMethod):
    """Retrieve schemas of similar failed trajectories and diagnose in one call."""

    name: str = "correct"
    version: str = "correct-whowhen-trajectory-2"
    retrieval: str = "embedding"

    def __post_init__(self):
        """Check retrieval selection before requesting any model calls."""
        super().__post_init__()
        if self.retrieval not in ("embedding", "tfidf"):
            raise ValueError("CORRECT retrieval must be embedding or tfidf")

    def source_files(self):
        """Include the frozen reference library in the experiment identity."""
        return [Path(__file__).with_name("neighbors.json")]

    @cached_property
    def _index(self):
        return json.loads(self.source_files()[0].read_text(encoding="utf-8"))

    def default_prompts(self):
        """Return editable instructions with separate trajectory and reference slots."""
        return {
            "system": (
                "CORRECT: You are a helpful assistant for error localization in "
                "multi-agent systems. Output only a JSON object with keys "
                '"step", "agent", and "reason".'
            ),
            "user": (
                "You are given a failed multi-agent trajectory.\n"
                "Your task is to identify the earliest decisive error step.\n\n"
                "Question:\n{{question}}\n\nConversation History (steps):\n"
                "{{history}}\n\nBelow are some reference ERROR SCHEMAS distilled "
                "from past failures.\nUse them ONLY as patterns to help you "
                "recognize similar errors.\nThey may or may not exactly match "
                "this trajectory.\n\n{{schemas}}\n\n"
                "Identify the EARLIEST decisive error step in THIS trajectory. "
                'Output ONLY JSON, for example: {"step": 7, '
                '"agent": "WebServing_Expert", "reason": "..."}'
            ),
        }

    def prompt_variables_for(self, slot):
        """List valid template substitutions."""
        return {"question", "history", "schemas"} if slot == "user" else set()

    def retrieve(self, case):
        """Resolve the subset-specific neighbors for an unmodified release trace."""
        index = self._index
        key = index["traces"].get(trace_key(case))
        if key is None:
            raise ValueError("CORRECT requires an original Who&When release trajectory")
        subset = key.split("/")[0]
        count = {"Algorithm-Generated": 1, "Hand-Crafted": 10}[subset]
        hits = index[self.retrieval][key]
        keys = {item[0] for item in hits}
        if (
            len(hits) != count
            or len(keys) != count
            or key in keys
            or any(k.split("/")[0] != subset for k in keys)
        ):
            raise ValueError(f"Invalid CORRECT neighbors for {key}")
        return key, hits

    def predict(self, case, ctx):
        """Keep only other trajectories' schemas in the prompt."""
        key, hits = self.retrieve(case)
        references = "\n\n".join(
            f"=== Error Schema #{i} (sim={score:.3f}) ===\n"
            + self._index["schemas"][neighbor]
            for i, (neighbor, score) in enumerate(hits, 1)
        )
        history = "\n".join(
            f"Step {i} | Agent: {e.actor} | Role: {e.role}\n{e.text}\n" + "-" * 40
            for i, e in enumerate(case.events)
        )
        question = case.question
        if case.reference_answer is not None:
            question += f"\nReference answer: {case.reference_answer}"
        user = self.prompt(
            "user", question=question, history=history, schemas=references
        )
        raw = ctx.chat(
            [
                {"role": "system", "content": self.prompt("system")},
                {"role": "user", "content": user},
            ]
        )
        try:
            obj = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
        except ValueError as exc:
            raise ParseError("CORRECT expected a JSON object") from exc
        actor = obj.get("agent")
        actor = actor.strip() or None if isinstance(actor, str) else None
        step = str(obj.get("step", "")).strip()
        pos = int(step) if step.isdecimal() and len(step) < 10 else None
        if not actor and pos is None:
            raise ParseError("CORRECT requires agent or step")
        event = (
            case.events[pos].id if pos is not None and pos < len(case.events) else None
        )
        return Prediction(
            actor,
            event,
            str(obj.get("reason", "")),
            details={
                "retrieval": self.retrieval,
                "trajectory": key,
                "retrieved_schema_keys": [k for k, _ in hits],
                "similarities": [v for _, v in hits],
                "predicted_step": pos,
            },
        )
