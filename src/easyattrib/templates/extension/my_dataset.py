"""Load a small JSON benchmark. Replace this file with your own adapter."""

import json
from pathlib import Path

from easyattrib import Case, Dataset, Event, Label


def load(path, version="1"):
    """Return a Dataset. Labels stay separate from the visible cases."""
    path = Path(path)
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    cases, labels = [], {}
    for row in rows:
        cases.append(
            Case(
                id=row["id"],
                question=row["question"],
                events=tuple(Event(**event) for event in row["events"]),
            )
        )
        labels[row["id"]] = Label(**row["label"])
    return Dataset(
        name="my_benchmark",
        version=version,
        cases=tuple(cases),
        labels=labels,
        provenance={"source": path.name},
    )
