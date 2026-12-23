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


_MD = r"(?:\*\*|__|`)"
_HEADING = rf"^[ \t]*(?:[-*•][ \t]*|\d+\.[ \t]*)?{_MD}?[ \t]*"
_FIELD_END = rf"[ \t]*{_MD}?[ \t]*:[ \t]*{_MD}?[ \t]*"
_AGENT_RE = re.compile(
    _HEADING + "Agent Name" + _FIELD_END + r"([^\r\n]*)", re.I | re.M
)
_STEP_RE = re.compile(
    _HEADING
    + "Step Number"
    + _FIELD_END
    + rf"(?:{_MD}[ \t]*)*(?:Step[ \t]+)?(\d+)[ \t]*{_MD}?\.?[ \t]*\r?$",
    re.I | re.M,
)
_REASON_RE = re.compile(_HEADING + "Reason for Mistake" + _FIELD_END, re.I | re.M)
_STEP_DECISION_RE = re.compile(
    r"^\s*(?:\*\*|__|`)?\s*1\.\s*(?:\*\*|__|`)?\s*(yes|no)\b"
    r"(?:\s*(?:\*\*|__|`)?\s*[.!:;,-]?)*",
    re.I,
)
_STEP_REASON_RE = re.compile(
    r"(?:\*\*|__|`)?\s*Reason\s*(?:\*\*|__|`)?\s*:\s*(?:\*\*|__|`)?\s*(.+)",
    re.I | re.S,
)


def _strip_markdown(value):
    return re.sub(r"^\s*(?:\*\*|__|`)+\s*|\s*(?:\*\*|__|`)+\s*$", "", value).strip()


def parse_attribution(text, case):
    """Parse an actor, trace step, and explanation from the model response.

    Accepts standard and Markdown-formatted headings, rejects whitespace-only
    reasons, and selects the final complete block when a response self-corrects.
    """
    agents = list(_AGENT_RE.finditer(text))
    end = len(text)
    for agent in reversed(agents):
        block = text[agent.end() : end].lstrip()
        end = agent.start()
        name = _strip_markdown(agent[1])
        step = _STEP_RE.match(block)
        if not (name and step):
            continue
        remainder = block[step.end() :].lstrip()
        reason = _REASON_RE.match(remainder)
        if not reason:
            continue
        explanation = _strip_markdown(remainder[reason.end() :])
        if explanation:
            index = int(step[1])
            if index >= len(case.events):
                raise ParseError("Predicted step is outside the input trace")
            return Prediction(name, case.events[index].id, explanation)
    raise ParseError(
        "Expected Agent Name, Step Number and Reason for Mistake in one complete block"
    )


_AAO_FIELD = re.compile(
    r"(?im)(?:^|[,\uff0c;]|[ \t]+(?=Step Number|Reason for Mistake))"
    r"[ \t]*(?:[-•]|\d+\.)?[ \t]*(Agent Name|Step Number|Reason for Mistake)[ \t]*:"
)


def _parse_aao(text, case):
    """Read independent axes from the final answer, never borrowing an earlier step."""
    text = re.sub(r"^.*</think>", "", text, flags=re.S | re.I)
    text = re.sub(r"[*\x60#]|__", "", text)
    fields = list(_AAO_FIELD.finditer(text))
    values: dict[str, str] = {}
    for i, field in enumerate(fields):
        key = field[1].lower()
        if key in values:
            values.clear()
        end = fields[i + 1].start() if i + 1 < len(fields) else len(text)
        value = text[field.end() : end].strip()
        if key != "reason for mistake":
            value = value.partition("\n")[0].strip().rstrip(".,\uff0c;")
            if value.startswith("(") and value.endswith(")"):
                value = value[1:-1].strip()
        values[key] = value
    actor = values.get("agent name") or None
    step = re.fullmatch(r"(?:Step\s+)?(\d+)", values.get("step number", ""), re.I)
    if not actor and not step:
        raise ParseError("Expected Agent Name or Step Number")
    event_id = None
    details: dict[str, JSONValue] = {}
    if step:
        index = int(step[1])
        if index < len(case.events):
            event_id = case.events[index].id
        else:
            details["out_of_range_step"] = index
    return Prediction(
        actor, event_id, values.get("reason for mistake", ""), details=details
    )


def _candidate_trace(case, start=0, end=None, numbered=True):
    end = len(case.events) if end is None else end
    events = case.events[start:end]
    if all(e.attributable for e in events):
        return render(case, start, end, numbered)
    lines = [
        "Select a numbered step. Context-only observations are provided as evidence."
    ]
    for i, event in enumerate(events, start):
        label = f"Step {i}" if event.attributable else "Context only (ineligible)"
        lines.append(f"{label} - {event.actor}: {event.text}")
    return "\n".join(lines)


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
    version: str = "whowhen-api-1bcbbd96-5"

    def format_trace(self, case, start=0, end=None, numbered=False):
        """Distinguish eligible targets when the trace includes observations."""
        return _candidate_trace(case, start, end, numbered)

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {**super().configuration(), "parser_version": "independent-fields-v1"}

    def default_prompts(self):
        """Return the default templates for each supported prompt slot."""
        return {
            "system": "You are a helpful assistant skilled in analyzing conversations.",
            "user": ww.ALL_AT_ONCE,
        }

    def parse(self, text, case):
        """Extract either or both predictions without requiring an explanation."""
        return _parse_aao(text, case)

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
    version: str = "whowhen-api-1bcbbd96-4"

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        super().__post_init__()
        if self.unexpected_response not in {"continue", "error"}:
            raise ValueError("unexpected_response must be continue or error")

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {**super().configuration(), "parser_version": "step-markdown-v3"}

    def default_prompts(self):
        """Return the default templates for each supported prompt slot."""
        return {
            "system": "You are a precise step-by-step conversation evaluator.",
            "user": ww.STEP_BY_STEP,
        }

    def parse(self, text):
        """Decode a yes/no decision using the configured unexpected-response policy."""
        match = _STEP_DECISION_RE.match(text)
        if match:
            return match.group(1).lower() == "yes"
        if self.unexpected_response == "error":
            raise ParseError("Step-by-step expects 1. Yes or 1. No")
        # A standalone negative supports continuing. Early attribution still
        # requires the numbered affirmative specified by the upstream protocol.
        if re.fullmatch(r"no[.!]?", _strip_markdown(text), re.I):
            return False
        return None

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        unexpected: list[JSONValue] = []
        valid_decisions = 0
        for i, event in enumerate(case.events):
            if not event.attributable:
                continue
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
                valid_decisions += 1
                reason_match = _STEP_REASON_RE.search(answer)
                reason = (
                    _strip_markdown(reason_match.group(1))
                    if reason_match
                    else answer.split("Reason:", 1)[-1].strip()
                )
                return Prediction(
                    event.actor,
                    event.id,
                    reason,
                    details={
                        "unexpected_steps": unexpected,
                        "valid_decisions": valid_decisions,
                        "unparsed_count": len(unexpected),
                    },
                )
            if decision is False:
                valid_decisions += 1
            else:
                unexpected.append(i)
        if unexpected and not valid_decisions:
            raise ParseError(
                f"All {len(unexpected)} step responses failed to parse"
                " (no valid yes/no decisions)."
            )
        return Prediction(
            status="abstained",
            reason="No decisive errors found.",
            details={
                "unexpected_steps": unexpected,
                "valid_decisions": valid_decisions,
                "unparsed_count": len(unexpected),
                "all_responses_unparsed": False,
            },
        )


@dataclass(frozen=True)
class BinarySearch(WhoWhenMethod):
    """Locate a failing event by repeatedly querying halves of the trace."""

    ambiguous_response: str = "random"
    name: str = "binary_search"
    version: str = "whowhen-api-1bcbbd96-3"

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        super().__post_init__()
        if self.ambiguous_response not in {"random", "error"}:
            raise ValueError("ambiguous_response must be random or error")

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {**super().configuration(), "parser_version": "binary-conflict-aware-v2"}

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
        """Decode the selected half and flag contradictory or ambiguous replies."""
        value = answer.lower()
        has_upper = "upper half" in value
        has_lower = "lower half" in value
        if has_upper and has_lower:
            if self.ambiguous_response == "error":
                raise ParseError(
                    "Binary search response mentions both upper half and lower half"
                )
            # Preserve pinned upstream upper-half precedence while flagging ambiguity.
            return True, True
        if has_upper:
            return True, False
        if has_lower:
            return False, False
        if self.ambiguous_response == "error":
            raise ParseError("Binary search expects upper half or lower half")
        return ctx.rng.randint(0, 1) == 0, True

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        eligible = [i for i, e in enumerate(case.events) if e.attributable]
        if not eligible:
            return Prediction.abstain("No attributable events in trace.")
        lo, hi = 0, len(eligible) - 1
        decisions: list[JSONValue] = []
        ambiguous_count = both_halves_count = 0
        while lo < hi:
            mid = (lo + hi) // 2
            start, middle, next_start, end = (
                eligible[lo],
                eligible[mid],
                eligible[mid + 1],
                eligible[hi],
            )
            segment = self.format_trace(case, start, end + 1)
            trailing = [
                e
                for e in case.events[end + 1 :]
                if not e.attributable and e.id == "__final_answer__"
            ]
            if trailing and hi == len(eligible) - 1:
                segment = (
                    segment
                    + "\n\nFINAL OBSERVED ANSWER (not an attributable step):\n"
                    + "\n".join(e.text for e in trailing)
                )
            answer = ctx.chat(
                self.build_messages(
                    case,
                    chat_segment_content=segment,
                    range_description=f"from step {start} to step {end}",
                    upper_half_desc=f"from step {start} to step {middle}",
                    lower_half_desc=f"from step {next_start} to step {end}",
                )
            )
            selected, ambiguous = self.parse(answer, ctx)
            lowered = answer.lower()
            both_halves = "upper half" in lowered and "lower half" in lowered
            ambiguous_count += ambiguous
            both_halves_count += both_halves
            decisions.append(
                {
                    "start": start,
                    "end": end,
                    "response": answer,
                    "ambiguous": ambiguous,
                    "both_halves_mentioned": both_halves,
                    "upper": selected,
                }
            )
            if selected:
                hi = mid
            else:
                lo = mid + 1
        event = case.events[eligible[lo]]
        return Prediction(
            event.actor,
            event.id,
            "Located by binary interval search.",
            details={
                "decisions": decisions,
                "ambiguous_decisions": ambiguous_count,
                "both_halves_decisions": both_halves_count,
            },
        )


@dataclass(frozen=True)
class A2P(EditableMethod):
    """Attribute failures with the abduct-act-predict reasoning scaffold."""

    name: str = "a2p"
    version: str = "a2p-paper-v2-4"

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {**super().configuration(), "parser_version": "structured-markdown-v3"}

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
        return _candidate_trace(case)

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
_BUILTINS["correct"] = ("easyattrib_correct", "Correct")
_BUILTINS["falat"] = ("easyattrib_falat", "Falat")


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
