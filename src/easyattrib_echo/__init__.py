"""ECHO reconstruction from Banerjee et al., arXiv:2510.04886v2 (CC BY 4.0).

Bundled algorithm module; imports only public EasyAttrib interfaces.
See docs/api-reference.md for reconstruction details and licenses/ECHO-NOTICE.txt
for source attribution.
"""

from dataclasses import dataclass
from types import SimpleNamespace

from easyattrib import JSONValue, Prediction
from easyattrib.method_support import EditableMethod
from easyattrib.models import ParseError

from .consensus import aggregate_phase, combine, parse_analysis
from .context import prepare_context
from .prompts import ROLES, analyst_panel, default_templates, messages_for


@dataclass(frozen=True)
class Echo(EditableMethod):
    """Combine role-based analyst votes across agent and step attribution phases."""

    context_mode: str = "expanded"
    threshold: float = 0.3
    roles: tuple = tuple(ROLES)
    temperatures: tuple = (0.3, 0.6, 0.9)
    top_p: float = 0.9
    name: str = "echo"
    version: str = "echo-paper-v2-i4-3"

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        super().__post_init__()
        object.__setattr__(self, "roles", tuple(self.roles))
        object.__setattr__(self, "temperatures", tuple(self.temperatures))
        if (
            self.context_mode not in {"expanded", "appendix"}
            or not 0 <= self.threshold <= 1
        ):
            raise ValueError("Invalid ECHO configuration")
        if (
            not self.roles
            or len(set(self.roles)) != len(self.roles)
            or set(self.roles) - set(ROLES)
            or not 1 <= len(self.temperatures) <= len(self.roles)
            or any(
                type(t) not in (float, int) or not 0 <= t <= 2
                for t in self.temperatures
            )
            or type(self.top_p) not in (float, int)
            or not 0 < self.top_p <= 1
        ):
            raise ValueError("Invalid ECHO roles, temperatures or top_p")

    def default_prompts(self):
        """Return the default templates for each supported prompt slot."""
        return default_templates()

    def prompt_variables(self):
        """Return the variable names accepted by this method's templates."""
        return {
            "question",
            "final_answer",
            "evidence",
            "eligible",
            "role_instruction",
            "reference_block",
        }

    def prompt_variables_for(self, slot):
        """Return the variable names accepted by the selected prompt slot."""
        return set() if slot.startswith("role_") else self.prompt_variables()

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {
            **super().configuration(),
            "phases": ["agent", "step"],
            "analysts": len(self.temperatures),
            "parse_retries": 0,
        }

    def prepare_context(self, case):
        """Build ECHO context and map original trace steps to eligible events."""
        history = [
            SimpleNamespace(
                content=e.text,
                role=e.role,
                name=e.actor,
                attributable=e.attributable,
                event_id=e.id,
                get_agent_name=lambda actor=e.actor: actor,
            )
            for e in case.events
        ]
        sample = SimpleNamespace(
            id=case.id,
            history=history,
            total_steps=len(history),
            question=case.question,
            ground_truth_answer=case.reference_answer,
        )
        context = prepare_context(
            sample, self.context_mode, case.reference_answer is not None
        )
        if case.context:
            context["text"] = f"SYSTEM CONTEXT:\n{case.context}\n\n" + context["text"]
        return context

    def build_messages(self, context, role, phase):
        """Build model messages from the visible case and effective templates."""
        return messages_for(context, role, phase, self.prompt_templates())

    def parse(self, raw, phase, eligible):
        """Validate one analyst response for the selected attribution phase."""
        return parse_analysis(raw, phase, eligible)

    def aggregate(self, outputs, eligible):
        """Combine analyst outputs into an ECHO consensus decision."""
        return combine(
            aggregate_phase(outputs["agent"], "agent", self.threshold),
            aggregate_phase(outputs["step"], "step", self.threshold),
            eligible,
        )

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        context = self.prepare_context(case)
        panel = analyst_panel(
            case.id,
            ctx.rng.getrandbits(64),
            roles=self.roles,
            temperatures=self.temperatures,
        )
        outputs: dict[str, JSONValue] = {"agent": [], "step": []}
        agent_outputs: list[JSONValue] = []
        step_outputs: list[JSONValue] = []
        phase_outputs = {"agent": agent_outputs, "step": step_outputs}
        for phase in ("agent", "step"):
            for analyst in panel:
                raw = ctx.chat(
                    self.build_messages(context, analyst["role"], phase),
                    temperature=analyst["temperature"],
                    top_p=self.top_p,
                )
                try:
                    result = self.parse(raw, phase, context["eligible"])
                except (ValueError, KeyError, TypeError) as exc:
                    raise ParseError(f"ECHO {phase} analysis invalid: {exc}") from None
                phase_outputs[phase].append(result)
        outputs["agent"] = agent_outputs
        outputs["step"] = step_outputs
        result = self.aggregate(phase_outputs, context["eligible"])
        if not result["ok"]:
            return Prediction.abstain("No ECHO consensus above confidence threshold")
        return Prediction(
            result["predicted_agent"],
            case.events[result["predicted_step"]].id,
            result["reasoning"],
            details={
                "native_result": result,
                "analyses": outputs,
                "panel": panel,
                "context": context["metadata"],
                "top1_policy": "highest weighted agent",
            },
        )
