"""Editable methods with pinned Who&When API prompts and explicit extensions."""

import re
from dataclasses import dataclass

from . import whowhen_prompts as ww
from .method_support import EditableMethod, fill_template
from .models import ParseError
from .schema import JSONValue, Prediction


def render(case, start=0, end=None, numbered=True):
    """Render a slice of the case trace, optionally with zero-based step numbers."""
    end = len(case.events) if end is None else end
    return "\n".join(
        (f"Step {i} - " if numbered else "") + f"{e.actor}: {e.text}"
        for i, e in enumerate(case.events)
        if start <= i < end
    )


def parse_attribution(text, case):
    """Parse an actor, trace step, and explanation from the model response."""
    agent = re.search(r"(?:^|\n)\s*Agent Name:\s*([^\r\n]+)", text, re.I)
    step = re.search(r"(?:^|\n)\s*Step Number:\s*(\d+)\s*(?:\r?\n|$)", text, re.I)
    reason = re.search(r"Reason for Mistake:\s*(.+)", text, re.I | re.S)
    if not agent or not step or not reason:
        raise ParseError("Expected Agent Name, Step Number and Reason for Mistake")
    index = int(step[1])
    if not 0 <= index < len(case.events):
        raise ParseError("Predicted step is outside the input trace")
    return Prediction(agent[1].strip(), case.events[index].id, reason[1].strip())


def messages(system, prompt):
    """Build the system and user messages for a model request."""
    return [{"role": "system", "content": system}, {"role": "user", "content": prompt}]


@dataclass(frozen=True)
class Random(EditableMethod):
    """Draw an actor and event independently using deterministic run randomness."""

    name: str = "random"
    version: str = "1"

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        events = [e for e in case.events if e.attributable]
        actors = sorted({e.actor for e in events})
        return Prediction(
            ctx.rng.choice(actors),
            ctx.rng.choice(events).id,
            "Independent uniform actor and event draws.",
        )


class WhoWhenMethod(EditableMethod):
    """Share trace rendering and pinned Who&When prompt conventions."""

    def prompt_variables_for(self, slot):
        """Return the variable names accepted by the selected prompt slot."""
        if slot == "system":
            return set()
        from .method_support import _FIELD

        return set(_FIELD.findall(self.default_prompts()["user"]))

    def prompt_variables(self):
        """Return the variable names accepted by this method's templates."""
        return {
            "problem",
            "ground_truth",
            "chat_content",
            "current_conversation_history",
            "idx",
            "agent_name",
            "answer",
            "chat_segment_content",
            "range_description",
            "upper_half_desc",
            "lower_half_desc",
        }

    def format_trace(self, case, start=0, end=None, numbered=False):
        """Render the visible trace in the format expected by this method."""
        return render(case, start, end, numbered)

    def build_messages(self, case, **values):
        """Build model messages from the visible case and effective templates."""
        answer = case.reference_answer
        template = self.prompt_templates()["user"]
        # Explicit closed-book adaptation; with-answer Who&When is byte-identical.
        if answer is None:
            template = template.replace(
                "The Answer for the problem is: {{ground_truth}}\n", ""
            )
            template = template.replace(
                "The Answer for the problem is: {{answer}}\n", ""
            )
        body = fill_template(
            template,
            {
                "problem": case.question,
                "ground_truth": answer or "",
                "answer": answer or "",
                **values,
            },
        )
        if case.context:
            body = "SYSTEM CONTEXT:\n" + case.context + "\n\n" + body
        return messages(self.prompt("system"), body)

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {
            **super().configuration(),
            "upstream_commit": ww.UPSTREAM_COMMIT,
            "adaptation": "protocol-controlled-answer/public-context/native-event-id",
        }


@dataclass(frozen=True)
class AllAtOnce(WhoWhenMethod):
    """Attribute a failure from one model request containing the full trace."""

    name: str = "all_at_once"
    version: str = "whowhen-api-1bcbbd96-2"

    def default_prompts(self):
        """Return the default templates for each supported prompt slot."""
        return {
            "system": "You are a helpful assistant skilled in analyzing conversations.",
            "user": ww.ALL_AT_ONCE,
        }

    def parse(self, text, case):
        """Parse a complete actor-and-step attribution from the model response."""
        return parse_attribution(text, case)

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        return self.parse(
            ctx.chat(self.build_messages(case, chat_content=self.format_trace(case))),
            case,
        )


@dataclass(frozen=True)
class StepByStep(WhoWhenMethod):
    """Inspect trace prefixes and stop at the first reported error."""

    unexpected_response: str = "continue"
    name: str = "step_by_step"
    version: str = "whowhen-api-1bcbbd96-2"

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        super().__post_init__()
        if self.unexpected_response not in {"continue", "error"}:
            raise ValueError("unexpected_response must be continue or error")

    def default_prompts(self):
        """Return the default templates for each supported prompt slot."""
        return {
            "system": "You are a precise step-by-step conversation evaluator.",
            "user": ww.STEP_BY_STEP,
        }

    def parse(self, text):
        """Decode a yes/no decision using the configured unexpected-response policy."""
        value = text.lower().strip()
        if value.startswith("1. yes"):
            return True
        if value.startswith("1. no"):
            return False
        if self.unexpected_response == "error":
            raise ParseError("Step-by-step expects 1. Yes or 1. No")
        return None

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        unexpected: list[JSONValue] = []
        for i, event in enumerate(case.events):
            request = self.build_messages(
                case,
                current_conversation_history=self.format_trace(
                    case, end=i + 1, numbered=True
                )
                + "\n",
                idx=i,
                agent_name=event.actor,
            )
            answer = ctx.chat(request)
            decision = self.parse(answer)
            if decision is True:
                return Prediction(
                    event.actor,
                    event.id,
                    answer.split("Reason:", 1)[-1].strip(),
                    details={"unexpected_steps": unexpected},
                )
            if decision is None:
                unexpected.append(i)
        return Prediction(
            status="abstained",
            reason="No decisive errors found.",
            details={"unexpected_steps": unexpected},
        )


@dataclass(frozen=True)
class BinarySearch(WhoWhenMethod):
    """Locate a failing event by repeatedly querying halves of the trace."""

    ambiguous_response: str = "random"
    name: str = "binary_search"
    version: str = "whowhen-api-1bcbbd96-2"

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        super().__post_init__()
        if self.ambiguous_response not in {"random", "error"}:
            raise ValueError("ambiguous_response must be random or error")

    def default_prompts(self):
        """Return the default templates for each supported prompt slot."""
        return {
            "system": (
                "You are an AI assistant specializing in localizing errors in "
                "conversation segments."
            ),
            "user": ww.BINARY_SEARCH,
        }

    def parse(self, answer, ctx):
        """Decode the selected half and flag any random ambiguity resolution."""
        value = answer.lower()
        if "upper half" in value:
            return True, False
        if "lower half" in value:
            return False, False
        if self.ambiguous_response == "error":
            raise ParseError("Binary search expects upper half or lower half")
        return ctx.rng.randint(0, 1) == 0, True

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        start, end = 0, len(case.events) - 1
        decisions: list[JSONValue] = []
        while start < end:
            middle = (start + end) // 2
            answer = ctx.chat(
                self.build_messages(
                    case,
                    chat_segment_content=self.format_trace(case, start, end + 1),
                    range_description=f"from step {start} to step {end}",
                    upper_half_desc=f"from step {start} to step {middle}",
                    lower_half_desc=f"from step {middle + 1} to step {end}",
                )
            )
            selected, ambiguous = self.parse(answer, ctx)
            decisions.append(
                {
                    "start": start,
                    "end": end,
                    "response": answer,
                    "ambiguous": ambiguous,
                    "upper": selected,
                }
            )
            if selected:
                end = middle
            else:
                start = middle + 1
        event = case.events[start]
        return Prediction(
            event.actor,
            event.id,
            "Located by binary interval search.",
            details={"decisions": decisions},
        )


@dataclass(frozen=True)
class A2P(EditableMethod):
    """Attribute failures with the abduct-act-predict reasoning scaffold."""

    name: str = "a2p"
    version: str = "a2p-paper-v2-2"

    def default_prompts(self):
        """Return the default templates for each supported prompt slot."""
        from .a2p_prompt import SYSTEM_PROMPT, construct_a2p_prompt

        return {
            "system": SYSTEM_PROMPT,
            "user": construct_a2p_prompt("{{problem}}", "{{conversation}}"),
        }

    def prompt_variables(self):
        """Return the variable names accepted by this method's templates."""
        return {"problem", "conversation"}

    def prompt_variables_for(self, slot):
        """Return the variable names accepted by the selected prompt slot."""
        return set() if slot == "system" else self.prompt_variables()

    def format_trace(self, case):
        """Render the visible trace in the format expected by this method."""
        return render(case)

    def build_messages(self, case):
        """Build model messages from the visible case and effective templates."""
        body = self.prompt(
            "user", problem=case.question, conversation=self.format_trace(case)
        )
        additions = ""
        if case.context:
            additions += f"SYSTEM CONTEXT:\n{case.context}\n\n"
        if case.reference_answer is not None:
            additions += f"CORRECT ANSWER: {case.reference_answer}\n\n"
        body = body.replace(
            "CONVERSATION HISTORY:\n", additions + "CONVERSATION HISTORY:\n", 1
        )
        return messages(self.prompt("system"), body)

    def parse(self, text, case):
        """Parse the final attribution from an abduct-act-predict response."""
        return parse_attribution(text, case)

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        return self.parse(ctx.chat(self.build_messages(case)), case)


# Internal registry: load the bundled ECHO module only when the method is selected.
_BUILTINS = {
    cls.name: (__name__, cls.__name__)
    for cls in (Random, AllAtOnce, StepByStep, BinarySearch, A2P)
}
_BUILTINS["echo"] = ("easyattrib_echo", "Echo")
_BUILTINS["falat"] = ("easyattrib_falat", "Falat")
_BUILTINS["afa"] = ("easyattrib_afa", "AFA")


def _method_class(name):
    import difflib
    from importlib import import_module

    if name not in _BUILTINS:
        matches = difflib.get_close_matches(str(name), _BUILTINS, n=1, cutoff=0.5)
        hint = f" (did you mean {matches[0]!r}?)" if matches else ""
        raise ValueError(f"Unknown method {name!r}{hint}")
    module, attribute = _BUILTINS[name]
    return getattr(import_module(module), attribute)


def _builtin_name(method):
    identity = (type(method).__module__, type(method).__name__)
    for name, target in _BUILTINS.items():
        if identity == target and type(method) is _method_class(name):
            return name
    return None


def get_method(name, **parameters):
    """Instantiate the named built-in method with the supplied parameters."""
    return _method_class(name)(**parameters)
