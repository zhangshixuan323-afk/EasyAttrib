"""Fetch public data artifacts for local adapter validation (never calls a model)."""

import concurrent.futures
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data"


def get_json(url):
    """Fetch and decode a JSON document from the validation data source."""
    with urllib.request.urlopen(url, timeout=60) as f:
        return json.load(f)


def download(url, path):
    """Download a validation file and record its size and SHA256 checksum."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with (
            urllib.request.urlopen(url, timeout=120) as f,
            path.with_suffix(path.suffix + ".part").open("wb") as out,
        ):
            while chunk := f.read(1024 * 1024):
                out.write(chunk)
        path.with_suffix(path.suffix + ".part").replace(path)
    return {
        "file": str(path.relative_to(ROOT)),
        "url": url,
        "sha256": hashlib.file_digest(path.open("rb"), "sha256").hexdigest(),
    }


if __name__ == "__main__":
    revision = get_json("https://huggingface.co/api/datasets/Kevin355/Who_and_When")[
        "sha"
    ]
    tasks = [
        (
            f"https://huggingface.co/datasets/Kevin355/Who_and_When/resolve/{revision}/{name}.parquet",
            ROOT / "whowhen" / f"{name}.parquet",
        )
        for name in ["Algorithm-Generated", "Hand-Crafted"]
    ]
    release = get_json(
        "https://api.github.com/repos/bingreeky/AgenTracer/releases/tags/data-v1.0.0"
    )
    tasks += [
        (a["browser_download_url"], ROOT / "tracertraj" / a["name"])
        for a in release["assets"]
        if a["name"].endswith(".zip")
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        records = list(pool.map(lambda pair: download(*pair), tasks))
    manifest = {
        "whowhen_revision": revision,
        "tracertraj_release": "data-v1.0.0",
        "files": records,
    }
    (ROOT / "downloads.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))
