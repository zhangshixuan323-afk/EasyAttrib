"""Native adapters. Data files are user-supplied and never bundled in the wheel."""

import io
import json
import re
import zipfile
from pathlib import Path

from .schema import Case, Dataset, Event, Label, validate_label
from .storage import digest, file_hash


class DatasetLoadError(ValueError):
    """Report invalid source records encountered while loading a dataset."""

    def __init__(self, anomalies):
        """Retain the source anomalies and summarize the loading failure."""
        self.anomalies = anomalies
        super().__init__(
            f"{len(anomalies)}"
            " invalid records; inspect .anomalies or "
            "explicitly use on_error='exclude'"
        )


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _text(value):
    return value if isinstance(value, str) else _json(value)


def _multimodal(value):
    if isinstance(value, dict):
        if value.get("type") in {
            "image_url",
            "input_image",
            "image",
            "video",
            "input_audio",
        }:
            return True
        return any(_multimodal(v) for v in value.values())
    return isinstance(value, list) and any(_multimodal(v) for v in value)


def _integer(value):
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError("Step must be a nonnegative integer")
    return int(value)


def _rows(path):
    path = Path(path)
    if path.suffix == ".parquet":
        try:
            import pyarrow.parquet as pq
        except ImportError:
            raise ImportError("Install easyattrib[parquet] to read Parquet") from None
        yield from pq.read_table(path).to_pylist()
    else:
        text = path.read_text(encoding="utf-8-sig")
        if path.suffix == ".jsonl":
            yield from (json.loads(line) for line in text.splitlines() if line.strip())
        else:
            data = json.loads(text)
            yield from data if isinstance(data, list) else [data]


def _flat(row, id, source, step_mode):
    history = row["history"]
    if not isinstance(history, list) or not history:
        raise ValueError("history must be a nonempty list")
    if _multimodal(history):
        raise ValueError(
            "Multimodal content requires a separate task; not silently stripped"
        )
    events = []
    for i, message in enumerate(history):
        actor = message.get("name") or message.get("role")
        if not isinstance(actor, str) or not actor:
            raise ValueError("Missing original actor name")
        event_id = (
            str(_integer(message.get("step", i))) if step_mode == "source" else str(i)
        )
        role = message.get("role") or "assistant"
        # Named user-proxy/computer agents are distinct from ordinary user messages.
        attributable = actor.lower() not in {"human", "user", "system"}
        events.append(
            Event(
                event_id,
                actor,
                _text(message.get("content", "")),
                role,
                f"{source}#/history/{i}",
                attributable,
            )
        )
    index = _integer(row["mistake_step"])
    target = str(index)
    if target not in {e.id for e in events}:
        raise ValueError("Gold step does not map to the declared source numbering")
    actor = row["mistake_agent"]
    if not isinstance(actor, str) or not actor.strip():
        raise ValueError("Missing attribution actor label")
    label = Label(actor.strip(), target, str(row.get("mistake_reason") or ""))
    answer = row.get("ground_truth")
    return Case(
        id,
        tuple(events),
        str(row.get("question") or ""),
        None if answer is None else _text(answer),
    ), label


def _finish(name, cases, labels, provenance, anomalies, on_error, aliases=None):
    if on_error not in {"raise", "exclude"}:
        raise ValueError("on_error must be raise or exclude")
    valid = []
    for case in cases:
        try:
            validate_label(case, labels[case.id], aliases or {})
        except (ValueError, TypeError) as exc:
            anomalies.append({"id": case.id, "error": str(exc)})
        else:
            valid.append(case)
    cases = valid
    labels = {case.id: labels[case.id] for case in cases}
    if anomalies and on_error == "raise":
        raise DatasetLoadError(anomalies)
    provenance.update(excluded=anomalies, selected_sample_ids=[c.id for c in cases])
    return Dataset(
        name, digest(provenance), tuple(cases), labels, provenance, aliases or {}
    )


def load_whowhen(path, *, on_error="raise"):
    """Load Who&When traces, labels, and source provenance from JSON files."""
    return _load_flat(
        path,
        "whowhen",
        step_mode="ordinal",
        on_error=on_error,
        source="https://huggingface.co/datasets/Kevin355/Who_and_When",
    )


def load_tracertraj(path, *, on_error="raise", step_mode="source"):
    """Read released test JSON/Parquet. For archive input, selects test files only.

    An extracted test folder is also accepted. Numbering is explicit: use source
    for history[*].step labels, ordinal only when the chosen release defines it.
    """
    return _load_flat(
        path,
        "tracertraj",
        step_mode=step_mode,
        on_error=on_error,
        source="https://github.com/bingreeky/AgenTracer/releases/tag/data-v1.0.0",
    )


def _load_flat(path, name, *, step_mode, on_error, source):
    if step_mode not in {"source", "ordinal"}:
        raise ValueError("step_mode must be source or ordinal")
    path = Path(path)
    cases, labels, anomalies, hashes = [], {}, [], {}

    def consume(rows, relative):
        for i, row in enumerate(rows):
            id = relative.rsplit(".", 1)[0] + "/" + str(row.get("question_ID") or i)
            try:
                case, label = _flat(row, id, relative, step_mode)
                if id in labels:
                    raise ValueError("Duplicate sample ID")
                cases.append(case)
                labels[id] = label
            except (ValueError, TypeError, KeyError) as exc:
                anomalies.append({"id": id, "source": relative, "error": str(exc)})

    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            hashes[path.name] = file_hash(path)
            for member in sorted(archive.namelist()):
                if "test" not in member.lower() or not member.endswith(
                    (".json", ".jsonl", ".parquet")
                ):
                    continue
                content = archive.read(member)
                if member.endswith(".parquet"):
                    import pyarrow.parquet as pq

                    rows = pq.read_table(io.BytesIO(content)).to_pylist()
                elif member.endswith(".jsonl"):
                    rows = [
                        json.loads(line)
                        for line in content.splitlines()
                        if line.strip()
                    ]
                else:
                    data = json.loads(content)
                    rows = data if isinstance(data, list) else [data]
                consume(rows, member)
    else:
        files = (
            sorted(
                p
                for p in path.rglob("*")
                if p.suffix in {".json", ".jsonl", ".parquet"}
            )
            if path.is_dir()
            else [path]
        )
        for file in files:
            relative = file.relative_to(path).as_posix() if path.is_dir() else file.name
            hashes[relative] = file_hash(file)
            consume(_rows(file), relative)
    return _finish(
        name,
        cases,
        labels,
        {
            "adapter": f"{name}-1",
            "source": source,
            "files": hashes,
            "step_mode": step_mode,
            "scope": "selected files; TracerTraj archives: test members only",
        },
        anomalies,
        on_error,
        {
            "Orchestrator (thought)": "Orchestrator",
            "Orchestrator (final answer)": "Orchestrator",
            "Websurfer": "WebSurfer",
        }
        if name == "whowhen"
        else {},
    )


def load_traceelephant(path, *, on_error="raise"):
    """Load native data.zip or extracted data; preserve input/output/tool evidence.

    Explicit non-text modalities are rejected. Full model inputs are serialized
    without summarization. Native step_id values, not list positions, are labels.
    """
    path = Path(path)
    archive = zipfile.ZipFile(path) if path.suffix == ".zip" else None
    names = (
        sorted(archive.namelist())
        if archive
        else sorted(p.relative_to(path).as_posix() for p in path.rglob("*.json"))
    )

    def read(name):
        return archive.read(name) if archive else (path / name).read_bytes()

    cases, labels, anomalies, hashes = [], {}, [], {}
    try:
        for name in names:
            if not name.endswith("trace_metadata.json"):
                continue
            id = name.rsplit("/", 1)[0]
            meta_bytes = read(name)
            metadata = json.loads(meta_bytes)
            # Unlabelled/successful traces are outside the failed-trajectory task.
            if metadata.get("mistake_step") in (None, "") or metadata.get(
                "mistake_agent"
            ) in (
                None,
                "",
            ):
                anomalies.append({"id": id, "error": "No single-error annotation"})
                continue
            try:
                step_path = name.replace("trace_metadata.json", "step_records.json")
                step_bytes = read(step_path)
                raw = json.loads(step_bytes)
                if _multimodal(raw):
                    raise ValueError(
                        "Explicit non-text input; excluded from text-only protocol"
                    )
                events = []
                for i, step in enumerate(raw):
                    event_id = str(_integer(step["step_id"]))
                    body = {
                        key: step.get(key) for key in ("input", "output", "tool_logs")
                    }
                    events.append(
                        Event(
                            event_id,
                            step["agent_name"],
                            _json(body),
                            "assistant",
                            f"{step_path}#/{i}",
                        )
                    )
                label = Label(
                    metadata["mistake_agent"],
                    str(_integer(metadata["mistake_step"])),
                    metadata.get("mistake_reason", ""),
                )
                if label.event_id not in {e.id for e in events}:
                    raise ValueError("Annotation does not match any native step_id")
                context = _json(
                    {
                        k: metadata[k]
                        for k in ("agent_configuration", "agent_system_intro")
                        if k in metadata
                    }
                )
                answer = metadata.get("ground_truth")
                case = Case(
                    id,
                    tuple(events),
                    metadata.get("task_instruction", ""),
                    None if answer is None else _text(answer),
                    context,
                )
                if id in labels:
                    raise ValueError("Duplicate run ID")
                cases.append(case)
                labels[id] = label
                import hashlib

                hashes[name] = hashlib.sha256(meta_bytes).hexdigest()
                hashes[step_path] = hashlib.sha256(step_bytes).hexdigest()
            except (ValueError, TypeError, KeyError) as exc:
                anomalies.append({"id": id, "error": str(exc)})
    finally:
        if archive:
            archive.close()
    return _finish(
        "traceelephant",
        cases,
        labels,
        {
            "adapter": "traceelephant-1",
            "files": hashes,
            "source": "https://huggingface.co/datasets/TraceElephant/TraceElephant",
            "license": "CC-BY-4.0",
            "step_mode": "native_step_id",
            "visibility": "full input/output/tool logs and system context",
        },
        anomalies,
        on_error,
        {"MagenticOneOrchestrator": "Orchestrator"},
    )


def demo_dataset():
    """Synthetic fixture with a known decisive event; not a fourth benchmark."""
    case = Case(
        "demo-1",
        (
            Event("e10", "Planner", "Compute 2 + 2."),
            Event("e20", "Solver", "2 + 2 = 5."),
            Event("e30", "Reporter", "The answer is 5."),
        ),
        "What is 2 + 2?",
        "4",
    )
    return Dataset(
        "synthetic-demo",
        "1",
        (case,),
        {case.id: Label("Solver", "e20")},
        {"synthetic": True},
    )
