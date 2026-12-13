"""FALAT paper reconstruction using EasyAttrib's public contracts."""

import re
from dataclasses import dataclass
from types import SimpleNamespace

from easyattrib.method_support import EditableMethod
from easyattrib.models import ParseError
from easyattrib.schema import JSONValue, Prediction

from .engine import FalatBaseline, NoCandidates
from .prompts import TEMPLATES


@dataclass(frozen=True)
class Falat(EditableMethod):
    """Run dependency-guided search with full evidence and explicit fallbacks."""

    window_size: int = 40
    top_k: int = 3
    parse_retries: int = 2
    name: str = "falat"
    version: str = "falat-paper-v1-reconstruction-4"

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {**super().configuration(), "parser_version": "falat-verified-v3"}

    def __post_init__(self):
        """Validate algorithm parameters."""
        super().__post_init__()
        for key in ("window_size", "top_k", "parse_retries"):
            value = getattr(self, key)
            if type(value) is not int or value < (0 if key == "parse_retries" else 1):
                raise ValueError(f"Invalid {key}")

    def default_prompts(self):
        """Return all editable stage templates."""
        return dict(TEMPLATES)

    def prompt_variables_for(self, slot):
        """Describe a stage's template placeholders."""
        return set(re.findall(r"\{\{([a-zA-Z0-9_]+)\}\}", TEMPLATES[slot]))

    def predict(self, case, ctx):
        """Map original events to the local pipeline and back to original IDs."""
        history = [
            SimpleNamespace(
                content=e.text,
                role=e.role,
                name=e.actor,
                get_agent_name=lambda actor=e.actor: actor,
            )
            for e in case.events
        ]
        sample = SimpleNamespace(
            id=case.id,
            question=case.question,
            framing=case.context,
            history=history,
            outcome="",
            system_prompts={},
            source="easyattrib",
            total_steps=len(history),
            get_agents=lambda: list(dict.fromkeys(e.actor for e in case.events)),
        )
        adapter = SimpleNamespace(
            predict_text=lambda prompt: ctx.chat([{"role": "user", "content": prompt}])
        )
        engine = FalatBaseline(
            adapter,
            window_size=self.window_size,
            top_k=self.top_k,
            parse_retries=self.parse_retries,
        )
        engine.render_prompt = self.prompt
        engine.eligible = {i for i, e in enumerate(case.events) if e.attributable}
        try:
            result = engine.predict(sample)
        except NoCandidates as exc:
            return Prediction.abstain(str(exc))
        index = result.predicted_step
        if index not in engine.eligible:
            raise ParseError("FALAT selected an ineligible event")
        artifact = result.artifact
        fallbacks: list[JSONValue] = []
        for stage in (
            "high_confidence_selection",
            "candidate_verification",
            "local_research",
        ):
            if artifact[stage].get("parse_error"):
                fallbacks.append(
                    {"stage": stage, "reason": artifact[stage]["parse_error"]}
                )
        if (
            artifact["typed_dependencies"]["pruning"]["method"]
            == "unparsed_keep_candidates"
        ):
            fallbacks.append(
                {"stage": "pruning", "reason": "Unparsed summary; retained candidates"}
            )
        verification_summary: dict[str, JSONValue] = {
            "schema_version": 2,
            "candidate_verification_completed": (
                artifact["candidate_verification"].get("parse_error") is None
            ),
            "candidate_verification_has_criteria": bool(
                artifact["candidate_verification"]
                .get("selected", {})
                .get("has_verification_criteria")
            ),
            "local_research_completed": (
                artifact["local_research"].get("parse_error") is None
            ),
            "local_research_has_counterfactuals": bool(
                artifact["local_research"]
                .get("selected", {})
                .get("has_counterfactual_tests")
            ),
            "fallback_stages": [
                fb["stage"] for fb in fallbacks if isinstance(fb, dict)
            ],
            "used_fallback": bool(fallbacks),
        }
        return Prediction(
            result.predicted_agent,
            case.events[index].id,
            result.reasoning,
            details={
                "stages": artifact,
                "fallbacks": fallbacks,
                "verification_summary": verification_summary,
            },
        )
