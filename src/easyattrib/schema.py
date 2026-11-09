"""Public, immutable inference inputs. Attribution labels are separate objects."""

from dataclasses import dataclass, field, asdict, replace
from typing import Protocol, TypeAlias, TYPE_CHECKING, Any
import random

if TYPE_CHECKING:
    from .models import ModelResponse

JSONValue: TypeAlias = str | int | float | bool | None | list["JSONValue"] | dict[str, "JSONValue"]


class Context(Protocol):
    rng: random.Random

    def chat(self, messages: list[dict[str, str]], **parameters: Any) -> str: ...


class Model(Protocol):
    def configuration(self) -> dict: ...

    def redact(self, value: Any) -> Any: ...

    def complete(self, messages: list[dict[str, str]], **parameters: Any) -> "ModelResponse": ...


@dataclass(frozen=True)
class Event:
    id: str
    actor: str
    text: str
    role: str = "assistant"
    source_ref: str = ""
    attributable: bool = True


@dataclass(frozen=True)
class Case:
    id: str
    events: tuple[Event, ...]
    question: str = ""
    reference_answer: str | None = None
    context: str = ""

    def __post_init__(self):
        object.__setattr__(self, "events", tuple(self.events))
        if not self.id or not self.events:
            raise ValueError("A case needs an ID and nonempty events")
        ids = [e.id for e in self.events]
        if len(set(ids)) != len(ids) or any(not isinstance(i, str) or not i for i in ids):
            raise ValueError("Event IDs must be unique nonempty strings")
        if any(not isinstance(e.text, str) or not e.actor for e in self.events):
            raise ValueError("Events need text and an actor")

    def visible(self, reveal_answer: bool):
        return self if reveal_answer else replace(self, reference_answer=None)


@dataclass(frozen=True)
class Label:
    actor: str
    event_id: str
    reason: str = ""


@dataclass(frozen=True)
class Prediction:
    actor: str | None = None
    event_id: str | None = None
    reason: str = ""
    status: str = "ok"
    details: dict[str, JSONValue] = field(default_factory=dict)

    @classmethod
    def abstain(cls, reason="No decisive error found"):
        return cls(reason=reason, status="abstained")


class Method(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def version(self) -> str: ...

    def configuration(self) -> dict: ...

    def predict(self, case: Case, ctx: Context) -> Prediction: ...


@dataclass
class Dataset:
    name: str
    version: str
    cases: tuple[Case, ...]
    labels: dict[str, Label]
    provenance: dict = field(default_factory=dict)
    # Explicit dataset aliases, never derived from gold labels.
    actor_aliases: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        self.cases = tuple(self.cases)
        ids = [c.id for c in self.cases]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("Dataset must have unique cases and cannot be empty")
        if set(ids) != set(self.labels):
            raise ValueError("Every case must have exactly one label")
        for case in self.cases:
            validate_label(case, self.labels[case.id], self.actor_aliases)

    def subset(self, ids):
        ids = tuple(ids)
        if not ids or len(set(ids)) != len(ids) or not set(ids) <= set(self.labels):
            raise ValueError("Subset IDs must be nonempty, unique and present")
        cases = {c.id: c for c in self.cases}
        return Dataset(
            self.name,
            self.version,
            tuple(cases[i] for i in ids),
            {i: self.labels[i] for i in ids},
            self.provenance,
            self.actor_aliases,
        )


def validate_label(case: Case, label: Label, aliases: dict[str, str]) -> None:
    """Check a gold label against the same output space used during execution."""
    from .task import SingleErrorTask

    prediction = Prediction(label.actor, label.event_id, reason=label.reason)
    if SingleErrorTask().validate(prediction, case, aliases) != "ok":
        raise ValueError(f"Invalid label mapping for {case.id}")
