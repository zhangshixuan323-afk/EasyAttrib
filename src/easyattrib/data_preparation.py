"""Prepare pinned public datasets in a local cache; no data is bundled in the wheel."""

import difflib
import json
import os
import time
from contextvars import ContextVar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from uuid import uuid4

from .datasets import load_traceelephant, load_tracertraj, load_whowhen
from .storage import digest, file_hash, run_lock
from .whowhen_pro import load_whowhen_pro

_DISPLAY = ContextVar("data_preparation_display", default=True)


BUILTIN_DATASETS = ("whowhen", "tracertraj", "traceelephant", "whowhen_pro")

ARCHIVES = {
    "whowhen_pro": {
        "revision": "0bd196c8a040841c4ae167ab33cc8151de246f1f",
        "filename": "text.jsonl",
        "url": "https://huggingface.co/datasets/Leoxx/whowhen_pro/resolve/0bd196c8a040841c4ae167ab33cc8151de246f1f/data/text.jsonl",
        "sha256": "51403bfd1b6570d0a9f8e62d25a50aa62504cb1264c33a3627ead893b7e2dd51",
    },
    "tracertraj": {
        "revision": "data-v1.0.0",
        "filename": "agentracer-data-v1.0.0.zip",
        "url": (
            "https://github.com/bingreeky/AgenTracer/releases/download/data-v1.0."
            "0/agentracer-data-v1.0.0.zip"
        ),
        "sha256": "a4615b2defacc5ec181239da299055e240444b44b414bd7db3d1471c9aa5826d",
    },
    "traceelephant": {
        "revision": "a78a57cdcdf74a080b1bec0f56f85228d86acbac",
        "filename": "data.zip",
        "url": (
            "https://huggingface.co/datasets/TraceElephant/TraceElephant/resolve/"
            "a78a57cdcdf74a080b1bec0f56f85228d86acbac/data.zip"
        ),
        "sha256": "8e5df3e402abfa6666ae1b656a5d516395134163774b5da1a3abae99cb83a582",
    },
}


_HF_DEFAULT = "https://huggingface.co"


def _hf_endpoint() -> str:
    value = os.environ.get("HF_ENDPOINT", "").strip().rstrip("/")
    return value or _HF_DEFAULT


def _resolve_url(url: str) -> str:
    if url.startswith(_HF_DEFAULT + "/") or url == _HF_DEFAULT:
        return _hf_endpoint() + url[len(_HF_DEFAULT) :]
    return url


def _default_cache_dir() -> Path:
    configured = os.environ.get("EASYATTRIB_CACHE_DIR", "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".cache" / "easyattrib" / "datasets"


def _download(url, destination, expected, *, retries=2):
    if destination.exists():
        if file_hash(destination) != expected:
            raise ValueError(
                "Cached data checksum mismatch: "
                f"{destination}"
                "; remove that file and retry"
            )
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    resolved_url = _resolve_url(url)
    headers = {"User-Agent": "EasyAttrib-data-preparation"}
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    if hf_token and resolved_url.startswith(_hf_endpoint()):
        headers["Authorization"] = f"Bearer {hf_token}"
    for attempt in range(retries + 1):
        temporary = destination.with_name(
            destination.name + "." + uuid4().hex + ".part"
        )
        try:
            request = Request(resolved_url, headers=headers)
            with (
                urlopen(request, timeout=120) as response,
                temporary.open("xb") as stream,
            ):
                from rich.progress import (
                    BarColumn,
                    DownloadColumn,
                    Progress,
                    SpinnerColumn,
                    TextColumn,
                    TransferSpeedColumn,
                )

                from .presentation import console

                length = getattr(response, "headers", {}).get("Content-Length")
                total = int(length) if length and str(length).isdigit() else None
                with Progress(
                    SpinnerColumn(),
                    TextColumn("{task.description}"),
                    BarColumn(),
                    DownloadColumn(),
                    TransferSpeedColumn(),
                    console=console,
                    transient=True,
                    disable=not _DISPLAY.get(),
                ) as progress:
                    task = progress.add_task(
                        "Downloading " + destination.name, total=total
                    )
                    while block := response.read(1024 * 1024):
                        stream.write(block)
                        progress.update(task, advance=len(block))
            if file_hash(temporary) != expected:
                raise ValueError(
                    "Downloaded data checksum mismatch; publisher data was not accepted"
                )
            os.replace(temporary, destination)
            return
        except HTTPError as exc:
            if exc.code in {408, 429, 500, 502, 503, 504} and attempt < retries:
                time.sleep(min(2**attempt, 4))
                continue
            raise
        except (URLError, TimeoutError):
            if attempt < retries:
                time.sleep(min(2**attempt, 4))
                continue
            raise
        finally:
            temporary.unlink(missing_ok=True)


def _catalog():
    return json.loads(
        Path(__file__).with_name("whowhen_catalog.json").read_text(encoding="utf-8")
    )


def _prepare_dataset(name, *, limit="full", subset=None, cache_dir=None):
    """Prepare a pinned dataset with the requested sample limit.

    Who&When fetches selected JSON files. Archive datasets fetch the archive once.
    TraceElephant defaults to its explicitly recorded text-only subset.
    """
    if limit == "full":
        limit = None
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError('limit must be a positive integer or "full"')
    if name not in BUILTIN_DATASETS:
        matches = difflib.get_close_matches(
            str(name), BUILTIN_DATASETS, n=1, cutoff=0.5
        )
        hint = f" (did you mean {matches[0]!r}?)" if matches else ""
        raise ValueError(f"Unknown dataset: {name}{hint}")
    on_error = "exclude" if name == "traceelephant" else "raise"
    cache = Path(cache_dir) if cache_dir is not None else _default_cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    if name == "whowhen":
        catalog = _catalog()
        allowed = {None, "Algorithm-Generated", "Hand-Crafted"}
        if subset not in allowed:
            raise ValueError(
                "Who&When subset must be Algorithm-Generated or Hand-Crafted"
            )
        files = sorted(
            (key, value)
            for key, value in catalog["files"].items()
            if subset is None or key.startswith("Who&When/" + subset + "/")
        )
        if limit is not None and limit > len(files):
            raise ValueError(f"Requested {limit} samples; only {len(files)} available")
        selection = files if limit is None else files[:limit]
        root = cache / name / catalog["revision"] / digest([subset, limit])[:16]
        root.mkdir(parents=True, exist_ok=True)
        with run_lock(root):
            for relative, checksum in selection:
                url = (
                    ("https://huggingface.co/datasets/Kevin355/Who_and_When/resolve/")
                    + catalog["revision"]
                    + "/"
                    + quote(relative, safe="/")
                )
                _download(url, root / relative, checksum)
        data = load_whowhen(root / "Who&When", on_error=on_error)
        revision = catalog["revision"]
    else:
        if subset is not None:
            raise ValueError(
                "Named subset selection is currently supported for Who&When only"
            )
        asset = ARCHIVES[name]
        root = cache / name / asset["revision"]
        root.mkdir(parents=True, exist_ok=True)
        path = root / asset["filename"]
        with run_lock(root):
            _download(asset["url"], path, asset["sha256"])
        loader = {
            "tracertraj": load_tracertraj,
            "traceelephant": load_traceelephant,
            "whowhen_pro": load_whowhen_pro,
        }[name]
        data = loader(path, on_error=on_error)
        revision = asset["revision"]
    if limit is not None:
        if len(data.cases) < limit:
            raise ValueError(
                f"Requested {limit} valid samples; only {len(data.cases)} available"
            )
        data = data.subset([case.id for case in data.cases[:limit]])
    data.provenance = {
        **data.provenance,
        "preparation": {
            "revision": revision,
            "limit": limit,
            "subset": subset,
            "selection": "sorted native sample order",
        },
        "selected_sample_ids": [case.id for case in data.cases],
    }
    return data


def prepare_dataset(name, *, limit="full", subset=None, cache_dir=None, progress=True):
    """Download and verify selected samples, optionally showing progress."""
    from contextlib import nullcontext

    from .presentation import console, line

    token = _DISPLAY.set(progress)
    try:
        with (
            console.status(
                f"Preparing {name}: downloading, verifying and loading data..."
            )
            if progress
            else nullcontext()
        ):
            data = _prepare_dataset(
                name, limit=limit, subset=subset, cache_dir=cache_dir
            )
        if progress:
            line("Dataset", name)
            line("Selected samples", len(data.cases))
        return data
    finally:
        _DISPLAY.reset(token)
