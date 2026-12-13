"""Public, immutable inference inputs. Attribution labels are separate objects."""

import random
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Protocol, TypeAlias

if TYPE_CHECKING:
    from .models import ModelResponse

JSONValue: TypeAlias = (
    str | int | float | bool | list["JSONValue"] | dict[str, "JSONValue"] | None
)


class Context(Protocol):
    """Expose deterministic randomness and chat calls to attribution methods."""

    rng: random.Random

    def chat(self, messages: list[dict[str, str]], **parameters: Any) -> str:
        """Submit chat messages and return the response text."""
        ...


class Model(Protocol):
    """Define the configuration, redaction, and completion interface for models."""

    def configuration(self) -> dict:
        """Return the serializable settings that identify this implementation."""
        ...

    def redact(self, value: Any) -> Any:
        """Remove configured secrets from values before recording model activity."""
        ...

    def complete(
        self, messages: list[dict[str, str]], **parameters: Any
    ) -> "ModelResponse":
        """Execute a model request and return its response and usage metadata."""
        ...


@dataclass(frozen=True)
class Event:
    """Represent one visible action and its original trace identity."""

    id: str
    actor: str
    text: str
    role: str = "assistant"
    source_ref: str = ""
    attributable: bool = True


@dataclass(frozen=True)
class Case:
    """Hold immutable inference inputs independently of attribution labels."""

    id: str
    events: tuple[Event, ...]
    question: str = ""
    reference_answer: str | None = None
    context: str = ""

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        object.__setattr__(self, "events", tuple(self.events))
        if not isinstance(self.id, str) or not self.id or not self.events:
            raise ValueError("A case needs an ID and nonempty events")
        ids = [e.id for e in self.events]
        if len(set(ids)) != len(ids) or any(
            not isinstance(i, str) or not i for i in ids
        ):
            raise ValueError("Event IDs must be unique nonempty strings")
        if any(not isinstance(e.text, str) or not e.actor for e in self.events):
            raise ValueError("Events need text and an actor")

    def visible(self, reveal_answer: bool):
        """Return the case with its reference answer included only when requested."""
        return self if reveal_answer else replace(self, reference_answer=None)


@dataclass(frozen=True)
class Label:
    """Identify the gold actor and event used only during evaluation."""

    actor: str
    event_id: str
    reason: str = ""

    accepted_actors: tuple[str, ...] = ()
    accepted_event_ids: tuple[str, ...] = ()

    def __post_init__(self):
        """Normalize optional per-axis alternatives for snapshot round trips."""
        for key in ("accepted_actors", "accepted_event_ids"):
            values = getattr(self, key)
            if isinstance(values, str) or any(
                not isinstance(v, str) or not v for v in values
            ):
                raise ValueError(f"{key} must contain nonempty strings")
            object.__setattr__(self, key, tuple(dict.fromkeys(values)))


@dataclass(frozen=True)
class Prediction:
    """Record an attribution or abstention with its supporting explanation."""

    actor: str | None = None
    event_id: str | None = None
    reason: str = ""
    status: str = "ok"
    details: dict[str, JSONValue] = field(default_factory=dict)

    @classmethod
    def abstain(cls, reason="No decisive error found"):
        """Construct a prediction that explicitly declines to attribute a failure."""
        return cls(reason=reason, status="abstained")


class Method(Protocol):
    """Define the configuration and prediction interface for attribution methods."""

    @property
    def name(self) -> str:
        """Return the stable method name recorded with each experiment."""
        ...

    @property
    def version(self) -> str:
        """Return the implementation version recorded with each experiment."""
        ...

    def configuration(self) -> dict:
        """Return the serializable settings that identify this implementation."""
        ...

    def predict(self, case: Case, ctx: Context) -> Prediction:
        """Attribute a failure using the visible case and execution context."""
        ...


@dataclass
class Dataset:
    """Pair validated cases with labels, provenance, and explicit actor aliases."""

    name: str
    version: str
    cases: tuple[Case, ...]
    labels: dict[str, Label]
    provenance: dict = field(default_factory=dict)
    # Explicit dataset aliases, never derived from gold labels.
    actor_aliases: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        self.cases = tuple(self.cases)
        ids = [c.id for c in self.cases]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("Dataset must have unique cases and cannot be empty")
        if set(ids) != set(self.labels):
            raise ValueError("Every case must have exactly one label")
        for case in self.cases:
            validate_label(case, self.labels[case.id], self.actor_aliases)

    def subset(self, ids):
        """Select nonempty, unique sample IDs in the requested order."""
        ids = tuple(ids)
        prefix = self.provenance.get("sample_id_prefix")
        if prefix and self.name == "tracertraj":
            ids = tuple(
                prefix + i if isinstance(i, str) and i not in self.labels else i
                for i in ids
            )
        if not ids or len(set(ids)) != len(ids) or not set(ids) <= set(self.labels):
            raise ValueError("Subset IDs must be nonempty, unique and present")
        cases = {c.id: c for c in self.cases}
        provenance = dict(self.provenance)
        provenance.setdefault("source_sample_count", len(self.cases))
        provenance["selected_sample_ids"] = list(ids)
        return Dataset(
            self.name,
            self.version,
            tuple(cases[i] for i in ids),
            {i: self.labels[i] for i in ids},
            provenance,
            self.actor_aliases,
        )


def validate_label(case: Case, label: Label, aliases: dict[str, str]) -> None:
    """Check a gold label against the same output space used during execution."""
    from .task import SingleErrorTask

    prediction = Prediction(label.actor, label.event_id, reason=label.reason)
    if SingleErrorTask().validate(prediction, case, aliases) != "ok":
        raise ValueError(f"Invalid label mapping for {case.id}")
    for actor in label.accepted_actors:
        if (
            SingleErrorTask().validate(Prediction(actor, label.event_id), case, aliases)
            != "ok"
        ):
            raise ValueError(f"Invalid accepted actor for {case.id}")
    for event_id in label.accepted_event_ids:
        if (
            SingleErrorTask().validate(Prediction(label.actor, event_id), case, aliases)
            != "ok"
        ):
            raise ValueError(f"Invalid accepted event for {case.id}")
