"""Who&When Pro text-only adapter with official per-axis accepted labels."""

import json
from collections import Counter
from pathlib import Path

from ._whowhen_pro.render import (
    alfagent,
    debate,
    dylan,
    macnet,
    magentic,
    mathchat,
    metagpt,
    smolagents,
)
from ._whowhen_pro.score import score
from .datasets import _finish, _iter_source_records
from .schema import Case, Event, Label
from .storage import file_hash

RENDERERS = {
    m.__name__.rsplit(".", 1)[-1]: m.render
    for m in (alfagent, debate, dylan, macnet, mathchat, metagpt, smolagents)
}
RENDERERS["magentic-one"] = magentic.render
UPSTREAM = "2c0d925a224a0a207cdd9669ffed5db911d19abd"


def _field(row, key, expected):
    value = row[key]
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, expected):
        raise ValueError(f"{key} must be a JSON {expected.__name__}")
    return value


def convert(row, source):
    """Render only allowlisted public inputs, then map official accepted labels."""
    framework = row["framework"]
    if framework not in RENDERERS or row.get("modality", "text") != "text":
        raise ValueError("Only the eight text frameworks are supported")
    task = _field(row, "task", dict)
    extras = _field(row, "extras", dict) if row.get("extras") is not None else {}
    trajectory = _field(row, "trajectory", list)
    if any(not isinstance(entry, dict) for entry in trajectory):
        raise ValueError("trajectory entries must be JSON objects")
    if task.get("images") or task.get("video") or task.get("videos"):
        raise ValueError("Multimodal task content is outside the text subset")
    agents = [
        {"id": a["id"], "role": a.get("role", "")} for a in extras.get("agents") or []
    ]
    rendered = RENDERERS[framework](
        {
            "task": {"query": task["query"]},
            "trajectory": trajectory,
            "agents": agents,
            "framework": framework,
            "benchmark": row["benchmark"],
            "modality": "text",
        }
    )
    events, framing = [], []
    for block in rendered.blocks:
        if block.images:
            raise ValueError("Image content cannot be silently converted to text")
        text = "\n".join(v for v in (block.text, block.body_text) if v)
        if block.coord is None:
            framing.append(text)
            continue
        header, _, body = text.partition("\n")
        prefix = f"Step {block.coord} | Agent: "
        if not header.startswith(prefix):
            raise ValueError("Unexpected official event header")
        actor = header[len(prefix) :].split()[0]
        events.append(
            Event(
                block.coord,
                actor,
                body,
                source_ref=f"{source}#{row['id']}/{block.coord}",
            )
        )
    if [e.id for e in events] != [coord for coord, _ in rendered.step_index]:
        raise ValueError("Official coordinate mapping differs from rendered events")
    context = "\n\n".join(framing)
    if agents:
        context += "\nAGENT ROLES:\n" + json.dumps(agents, ensure_ascii=False)
    if rendered.final_answer:
        events.append(
            Event(
                "__final_answer__",
                events[-1].actor,
                str(rendered.final_answer),
                source_ref=f"{source}#{row['id']}/final_answer",
                attributable=False,
            )
        )
    case = Case(
        "whowhen_pro_text:" + str(row["id"]),
        tuple(events),
        str(task["query"]),
        context=context,
    )
    gold = _field(row, "ground_truth", dict)
    accepted_steps = tuple(
        e.id
        for e in events
        if e.attributable and score({"step_coord": e.id}, gold, framework)["step"]
    )
    accepted_actors = tuple(
        a
        for a in dict.fromkeys(e.actor for e in events)
        if score({"agent_name": a}, gold, framework)["agent"]
    )
    if not accepted_steps or not accepted_actors:
        raise ValueError("Official scorer accepts no rendered step or actor")
    label = Label(
        accepted_actors[0],
        accepted_steps[0],
        accepted_actors=accepted_actors,
        accepted_event_ids=accepted_steps,
    )
    return case, label


def load_whowhen_pro(path, *, on_error="raise"):
    """Load official text.jsonl (or its data directory); no labels enter Case."""
    path = Path(path)
    if path.is_dir():
        path = (
            path / "data/text.jsonl"
            if (path / "data/text.jsonl").is_file()
            else path / "text.jsonl"
        )
    cases = []
    labels = {}
    anomalies = []
    frameworks: Counter[str] = Counter()
    for index, line_no, row, read_error in _iter_source_records(
        path, suffix=path.suffix.lower(), source=path.name
    ):
        if read_error is not None:
            entry = {
                "id": f"line-{line_no}" if line_no is not None else str(index),
                "source": path.name,
                "error": read_error,
            }
            if line_no is not None:
                entry["line"] = line_no
            anomalies.append(entry)
            continue
        if not isinstance(row, dict):
            where = (
                f"{path.name}:{line_no}"
                if line_no is not None
                else f"{path.name}#{index}"
            )
            entry = {
                "id": str(index),
                "source": path.name,
                "error": (
                    f"Record must be a JSON object, got {type(row).__name__} at {where}"
                ),
            }
            if line_no is not None:
                entry["line"] = line_no
            anomalies.append(entry)
            continue
        try:
            case, label = convert(row, path.name)
            if case.id in labels:
                raise ValueError("Duplicate sample ID")
            cases.append(case)
            labels[case.id] = label
            frameworks[row["framework"]] += 1
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
            entry = {
                "id": str(row.get("id", index)),
                "source": path.name,
                "error": str(exc),
            }
            if line_no is not None:
                entry["line"] = line_no
            anomalies.append(entry)
    return _finish(
        "whowhen_pro",
        cases,
        labels,
        {
            "source": "https://huggingface.co/datasets/Leoxx/whowhen_pro",
            "modality": "text",
            "files": {path.name: file_hash(path)},
            "renderer_scorer_revision": UPSTREAM,
            "frameworks": dict(frameworks),
            "metrics": (
                "EasyAttrib sample-micro Who/When; per-axis official accepted labels; "
                "no error-mode metric"
            ),
        },
        anomalies,
        on_error,
    )
