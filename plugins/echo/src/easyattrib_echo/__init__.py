"""ECHO reconstruction from Banerjee et al., arXiv:2510.04886v2 (CC BY 4.0).

Independent package; imports only public EasyAttrib interfaces. No common/ or
historical experiment runners. See docs/methods.md for unresolved paper details.
"""
from dataclasses import dataclass
from types import SimpleNamespace
from easyattrib import Prediction
from easyattrib.models import ParseError
from .context import prepare_context
from .prompts import analyst_panel, messages_for
from .consensus import parse_analysis, aggregate_phase, combine


@dataclass(frozen=True)
class Echo:
    context_mode: str = "expanded"
    threshold: float = 0.3
    name: str = "echo"
    version: str = "echo-paper-v2-i4-1"

    def __post_init__(self):
        if self.context_mode not in {"expanded", "appendix"} or not 0 <= self.threshold <= 1:
            raise ValueError("Invalid ECHO configuration")

    def configuration(self):
        return {"context_mode": self.context_mode, "threshold": self.threshold,
                "phases": ["agent", "step"], "analysts": 3, "parse_retries": 0,
                "temperatures": [0.3, 0.6, 0.9], "top_p": 0.9}

    def predict(self, case, ctx):
        history = [SimpleNamespace(content=e.text, role=e.role, name=e.actor,
                                   get_agent_name=lambda actor=e.actor: actor)
                   for e in case.events]
        sample = SimpleNamespace(id=case.id, history=history, total_steps=len(history),
                                 question=case.question, ground_truth_answer=case.reference_answer)
        context = prepare_context(sample, self.context_mode, case.reference_answer is not None)
        if case.context:
            context["text"] = f"SYSTEM CONTEXT:\n{case.context}\n\n" + context["text"]
        panel = analyst_panel(case.id, ctx.rng.getrandbits(64))
        outputs = {"agent": [], "step": []}
        for phase in ("agent", "step"):
            for analyst in panel:
                raw = ctx.chat(messages_for(context, analyst["role"], phase),
                               temperature=analyst["temperature"], top_p=0.9)
                try:
                    result = parse_analysis(raw, phase, context["eligible"])
                except (ValueError, KeyError, TypeError) as exc:
                    raise ParseError(f"ECHO {phase} analysis invalid: {exc}") from None
                outputs[phase].append(result)
        result = combine(aggregate_phase(outputs["agent"], "agent", self.threshold),
                         aggregate_phase(outputs["step"], "step", self.threshold), context["eligible"])
        if not result["ok"]:
            return Prediction.abstain("No ECHO consensus above confidence threshold")
        return Prediction(result["predicted_agent"], case.events[result["predicted_step"]].id, result["reasoning"],
                          details={"native_result": result, "analyses": outputs, "panel": panel,
                                   "context": context["metadata"], "top1_policy": "highest weighted agent"})

