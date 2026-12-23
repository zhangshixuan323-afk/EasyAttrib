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

    def __init__(self, anomalies, *, dataset_name=None):
        """Retain the source anomalies and summarize the loading failure."""
        self.anomalies = anomalies
        self.dataset_name = dataset_name
        preview_items = []
        for item in anomalies[:3]:
            where = item.get("source") or ""
            if item.get("line") is not None:
                where = f"{where}:{item['line']}" if where else f"line {item['line']}"
            ident = item.get("id") or ""
            loc = (
                f"{where} ({ident})"
                if where and ident
                else (where or ident or "record")
            )
            preview_items.append(f"{loc}: {item.get('error', 'invalid record')}")
        more = f" (+{len(anomalies) - 3} more)" if len(anomalies) > 3 else ""
        summary = "; ".join(preview_items) + more
        super().__init__(
            f"{len(anomalies)} invalid record(s): {summary}. "
            "Inspect .anomalies or call the Python loader with on_error='exclude' "
            "(CLI configs do not support dataset.on_error)."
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


_RELEASE_DIR = re.compile(r"agentracer-data-v\d+(?:\.\d+)*")


def _tracertraj_split(relative):
    """Use the closest explicit split marker, starting with the file name."""
    for part in reversed(relative.lower().split("/")):
        tokens = set(re.split(r"[._-]", part))
        if tokens & {"train", "val", "valid", "validation", "dev"}:
            return "non_test"
        if "test" in tokens:
            return "test"
    return None


def _iter_source_records(content, *, suffix, source):
    """Yield (record_index, line_no, row, error) without aborting on bad JSONL."""
    if suffix == ".parquet":
        try:
            import pyarrow.parquet as pq
        except ImportError:
            raise ImportError("Install pyarrow to read Parquet files") from None
        table = (
            pq.read_table(io.BytesIO(content))
            if isinstance(content, (bytes, bytearray))
            else pq.read_table(content)
        )
        for index, row in enumerate(table.to_pylist()):
            yield index, None, row, None
        return
    with (
        io.TextIOWrapper(io.BytesIO(content), encoding="utf-8-sig")
        if isinstance(content, (bytes, bytearray))
        else Path(content).open(encoding="utf-8-sig")
    ) as stream:
        yield from _json_records(stream, suffix, source)


def _json_records(stream, suffix, source):
    if suffix == ".jsonl":
        record_index = 0
        for line_no, raw_line in enumerate(stream, start=1):
            if not raw_line.strip():
                continue
            try:
                row = json.loads(raw_line)
            except json.JSONDecodeError as exc:
                yield (
                    record_index,
                    line_no,
                    None,
                    f"Invalid JSON at {source}:{line_no} (col {exc.colno}): {exc.msg}",
                )
            else:
                yield record_index, line_no, row, None
            record_index += 1
        return
    try:
        data = json.load(stream)
    except json.JSONDecodeError as exc:
        yield (
            0,
            exc.lineno,
            None,
            f"Invalid JSON at {source}:{exc.lineno} (col {exc.colno}): {exc.msg}",
        )
        return
    items = data if isinstance(data, list) else [data]
    for index, row in enumerate(items):
        yield index, None, row, None


def _rows(path):
    path = Path(path)
    for _index, _line_no, row, error in _iter_source_records(
        path, suffix=path.suffix.lower(), source=path.name
    ):
        if error is not None:
            raise ValueError(error)
        yield row


def _flat(row, id, source, step_mode, *, whowhen=False):
    if not isinstance(row, dict):
        raise ValueError(f"Record must be a JSON object, got {type(row).__name__}")
    history = row["history"]
    if not isinstance(history, list) or not history:
        raise ValueError("history must be a nonempty list")
    if _multimodal(history):
        raise ValueError(
            "Multimodal content requires a separate task; not silently stripped"
        )
    events = []
    for i, message in enumerate(history):
        if not isinstance(message, dict):
            raise ValueError(
                f"History entry {i} must be an object, got {type(message).__name__}"
            )
        actor = message.get("name") or message.get("role")
        if not isinstance(actor, str) or not actor:
            raise ValueError("Missing original actor name")
        if step_mode == "source":
            if "step" not in message or message["step"] is None:
                raise ValueError(
                    "Missing native history[*].step under step_mode='source'; "
                    "pass step_mode='ordinal' only if this dataset uses ordinal steps"
                )
            event_id = str(_integer(message["step"]))
        else:
            event_id = str(i)
        role = message.get("role") or "assistant"
        # Named user-proxy/computer agents are distinct from ordinary user messages.
        attributable = whowhen or actor.lower() not in {"human", "user", "system"}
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
    if answer is None:
        answer = row.get("groundtruth")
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
        raise DatasetLoadError(anomalies, dataset_name=name)
    provenance.update(
        excluded=anomalies,
        source_sample_count=len(cases),
        selected_sample_ids=[c.id for c in cases],
    )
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


def _select_tracertraj_dir_files(path, files):
    """Select test files from a TracerTraj directory consistently with release ZIPs."""
    skipped = []
    data_files = []
    test_files = []
    other_files = []
    non_test_split = []
    for file in files:
        relative = file.relative_to(path).as_posix()
        if file.name.lower() == "manifest.json":
            skipped.append(relative)
            continue
        data_files.append(file)
        split = _tracertraj_split(relative)
        if split == "test":
            test_files.append(file)
        else:
            other_files.append(relative)
            if split == "non_test":
                non_test_split.append(relative)
    if test_files:
        return test_files, "test", sorted(skipped + other_files)
    directory_split = _tracertraj_split(path.name)
    if non_test_split or directory_split == "non_test":
        raise ValueError(
            "TracerTraj directory contains non-test split files without test files: "
            + ", ".join(non_test_split[:5] or [path.name])
            + ". Provide the release archive or a directory containing test files."
        )
    split = "test_directory" if directory_split == "test" else "explicit_directory"
    return data_files, split, skipped


def _load_flat(path, name, *, step_mode, on_error, source):
    if step_mode not in {"source", "ordinal"}:
        raise ValueError("step_mode must be source or ordinal")
    path = Path(path)
    cases, labels, anomalies, hashes = [], {}, [], {}
    skipped_files = []
    selected_split = "all"
    release_name = ""

    def consume(records, relative):
        stem = relative.rsplit(".", 1)[0]
        for i, line_no, row, read_error in records:
            if read_error is not None:
                entry = {
                    "id": f"{stem}/line-{line_no}"
                    if line_no is not None
                    else f"{stem}/{i}",
                    "source": relative,
                    "error": read_error,
                }
                if line_no is not None:
                    entry["line"] = line_no
                anomalies.append(entry)
                continue
            if not isinstance(row, dict):
                where = (
                    f"{relative}:{line_no}"
                    if line_no is not None
                    else f"{relative}#{i}"
                )
                entry = {
                    "id": f"{stem}/{i}",
                    "source": relative,
                    "error": (
                        f"Record must be a JSON object, got {type(row).__name__} "
                        f"at {where}"
                    ),
                }
                if line_no is not None:
                    entry["line"] = line_no
                anomalies.append(entry)
                continue
            id = stem + "/" + str(row.get("question_ID") or i)
            try:
                case, label = _flat(
                    row, id, relative, step_mode, whowhen=name == "whowhen"
                )
                if id in labels:
                    raise ValueError("Duplicate sample ID")
                cases.append(case)
                labels[id] = label
            except (ValueError, TypeError, KeyError) as exc:
                entry = {"id": id, "source": relative, "error": str(exc)}
                if line_no is not None:
                    entry["line"] = line_no
                anomalies.append(entry)

    if path.suffix.lower() == ".zip":
        selected_split = "test" if name == "tracertraj" else "archive"
        with zipfile.ZipFile(path) as archive:
            hashes[path.name] = file_hash(path)
            matched_members = 0
            for member in sorted(archive.namelist()):
                if member.endswith("/"):
                    continue
                lower = member.lower()
                if not lower.endswith((".json", ".jsonl", ".parquet")):
                    continue
                if Path(lower).name == "manifest.json" or (
                    name == "tracertraj" and _tracertraj_split(member) != "test"
                ):
                    skipped_files.append(member)
                    continue
                matched_members += 1
                suffix = Path(member).suffix.lower()
                content = archive.read(member)
                consume(
                    _iter_source_records(content, suffix=suffix, source=member),
                    member,
                )
            if matched_members == 0:
                kind = "test split" if name == "tracertraj" else "data"
                raise ValueError(f"No {kind} files found in archive {path.name}")
    else:
        if path.is_dir():
            files = sorted(
                p
                for p in path.rglob("*")
                if p.suffix.lower() in {".json", ".jsonl", ".parquet"}
            )
            if name == "tracertraj":
                files, selected_split, skipped_files = _select_tracertraj_dir_files(
                    path, files
                )
                dirname = path.resolve().name
                if _RELEASE_DIR.fullmatch(dirname):
                    release_name = dirname
                elif (path / "MANIFEST.json").is_file():
                    # A release root can be renamed after extraction.
                    try:
                        manifest = json.loads((path / "MANIFEST.json").read_bytes())
                    except (UnicodeError, json.JSONDecodeError):
                        manifest = {}
                    release = (
                        manifest.get("release") if isinstance(manifest, dict) else None
                    )
                    if isinstance(release, str) and _RELEASE_DIR.fullmatch(release):
                        release_name = release
            else:
                selected_split = "directory"
        else:
            files = [path]
            if name == "tracertraj":
                selected_split = f"{_tracertraj_split(path.name) or 'explicit'}_file"
            else:
                selected_split = "explicit_file"
        for file in files:
            relative = file.relative_to(path).as_posix() if path.is_dir() else file.name
            hashes[relative] = file_hash(file)
            # Preserve published ZIP IDs when the user passes the release root.
            if release_name:
                relative = f"{release_name}/{relative}"
            consume(
                _iter_source_records(file, suffix=file.suffix.lower(), source=relative),
                relative,
            )
    provenance = {
        "adapter": f"{name}-1",
        "source": source,
        "files": hashes,
        "step_mode": step_mode,
        "step_numbering": (
            "native_source_step" if step_mode == "source" else "zero_based_ordinal"
        ),
        "selected_split": selected_split,
        "scope": "selected files; TracerTraj releases: test split only",
    }
    if name == "whowhen":
        provenance["attribution_candidates"] = "all_history_entries"
    if skipped_files:
        provenance["skipped_files"] = skipped_files
    if name == "tracertraj" and cases:
        # Accept older IDs saved from a directly opened extracted release.
        release = cases[0].id.partition("/")[0]
        if _RELEASE_DIR.fullmatch(release) and all(
            c.id.startswith(release + "/") for c in cases
        ):
            provenance["sample_id_prefix"] = release + "/"
    return _finish(
        name,
        cases,
        labels,
        provenance,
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
            try:
                meta_bytes = read(name)
                metadata = json.loads(meta_bytes)
                if not isinstance(metadata, dict):
                    raise ValueError(
                        "trace_metadata.json must be an object, "
                        f"got {type(metadata).__name__}"
                    )
                # Unlabelled/successful traces are outside the failed-trajectory task.
                if metadata.get("mistake_step") in (None, "") or metadata.get(
                    "mistake_agent"
                ) in (
                    None,
                    "",
                ):
                    anomalies.append(
                        {
                            "id": id,
                            "source": name,
                            "error": "No single-error annotation",
                        }
                    )
                    continue
                step_path = name.replace("trace_metadata.json", "step_records.json")
                try:
                    step_bytes = read(step_path)
                except (FileNotFoundError, KeyError):
                    raise FileNotFoundError(
                        f"Missing paired step_records.json for trace {id}: {step_path}"
                    ) from None
                raw = json.loads(step_bytes)
                if not isinstance(raw, list) or not raw:
                    raise ValueError("step_records.json must be a nonempty list")
                if _multimodal(raw):
                    raise ValueError(
                        "Explicit non-text input; excluded from text-only protocol"
                    )
                events = []
                for i, step in enumerate(raw):
                    if not isinstance(step, dict):
                        raise ValueError(
                            f"Step record {i} must be an object, "
                            f"got {type(step).__name__}"
                        )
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
            except (
                ValueError,
                TypeError,
                KeyError,
                FileNotFoundError,
                json.JSONDecodeError,
            ) as exc:
                anomalies.append({"id": id, "source": name, "error": str(exc)})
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
