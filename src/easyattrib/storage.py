"""Durable JSON records and one-writer run locks, on Windows and POSIX."""

import hashlib
import json
import os
import sys
from contextlib import contextmanager
from dataclasses import asdict, is_dataclass
from pathlib import Path


def plain(value):
    """Convert a dataclass value to a dictionary while leaving other values intact."""
    return (
        asdict(value) if is_dataclass(value) and not isinstance(value, type) else value
    )


def dumps(value):
    """Serialize a value as deterministic JSON and reject nonfinite numbers."""
    text = json.dumps(plain(value), ensure_ascii=False, sort_keys=True, allow_nan=False)
    text.encode(
        "utf-8"
    )  # Reject text that cannot be written by the UTF-8 storage layer.
    return text


def digest(value):
    """Hash the deterministic JSON representation of a value."""
    return hashlib.sha256(dumps(value).encode()).hexdigest()


def file_hash(path):
    """Return the SHA256 checksum of a file's original bytes."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_json(path, value):
    """Write JSON through a temporary file and atomically replace the destination."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as f:
        f.write(dumps(value) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)


def append_jsonl(path, value):
    """Append and flush a JSON record to the execution log."""
    with Path(path).open("a", encoding="utf-8", newline="\n") as f:
        f.write(dumps(value) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_jsonl(path, repair=False):
    """Read JSON records and optionally recover an incomplete final line."""
    path = Path(path)
    if not path.exists():
        return []
    rows, end = [], 0
    with path.open("rb") as f:
        lines = f.readlines()
    for i, line in enumerate(lines):
        try:
            value = json.loads(line)
            if not line.endswith(b"\n"):
                raise ValueError("Incomplete final record")
        except (ValueError, UnicodeError):
            if not repair or i != len(lines) - 1:
                raise ValueError(
                    f"Corrupt JSONL record in {path.name}, line {i + 1}"
                ) from None
            tail = path.with_suffix(path.suffix + ".interrupted")
            if tail.exists():
                raise ValueError(
                    "An interrupted tail already exists; inspect the run"
                ) from None
            tail.write_bytes(line)
            with path.open("r+b") as f:
                f.truncate(end)
            break
        rows.append(value)
        end += len(line)
    return rows


@contextmanager
def run_lock(directory):
    """Hold an exclusive writer lock for a run directory."""
    path = Path(directory) / ".lock"
    with path.open("a+b") as f:
        if f.seek(0, 2) == 0:
            f.write(b"0")
            f.flush()
        f.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError("Another process is writing this run") from None
        try:
            yield
        finally:
            f.seek(0)
            if sys.platform == "win32":
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def _load_run(directory):
    spec = json.loads((Path(directory) / "run.json").read_text(encoding="utf-8"))
    if spec["format_version"] != 1:
        raise ValueError("Unsupported run format")
    return spec


def _verify_snapshot(directory, spec):
    for filename, expected in spec["evaluation_hashes"].items():
        if file_hash(Path(directory) / filename) != expected:
            raise ValueError(f"Evaluation snapshot changed: {filename}")


def _load_dataset(directory, spec=None):
    from .schema import Case, Dataset, Event, Label

    directory = Path(directory)
    spec = _load_run(directory) if spec is None else spec
    _verify_snapshot(directory, spec)
    cases = tuple(
        Case(**{**row, "events": tuple(Event(**event) for event in row["events"])})
        for row in json.loads((directory / "cases.json").read_text(encoding="utf-8"))
    )
    labels = {
        key: Label(**value)
        for key, value in json.loads(
            (directory / "labels.json").read_text(encoding="utf-8")
        ).items()
    }
    protocol = spec["protocol"]
    return Dataset(
        protocol["dataset"],
        protocol["dataset_version"],
        cases,
        labels,
        spec["dataset_provenance"],
        protocol["actor_aliases"],
    )
