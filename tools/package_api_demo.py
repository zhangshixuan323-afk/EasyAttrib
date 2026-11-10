"""Build a colleague demo with real-data configs and the already published wheel."""

import hashlib
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".tools")]


if __name__ == "__main__":
    import yaml

    from easyattrib import export_prompts

    version = "0.1.5"
    folder = ROOT / "build" / "easyattrib-api-demo-0.1.5"
    folder.mkdir(parents=True, exist_ok=False)
    for source in (ROOT / "examples/api_demo").iterdir():
        if source.is_file():
            shutil.copyfile(source, folder / source.name)
    export_prompts("all_at_once", folder / "prompts/all_at_once")
    backbone = {
        "backend": "openai-compatible",
        "provider": "auto",
        "model": "deepseek-flash",
        "base_url": "https://api.deepseek.com",
        "api_key": "YOUR_API_KEY",
        "thinking": "disabled",
        "timeout": 120,
        "parameters": {"temperature": 0, "max_tokens": 20000},
    }
    (folder / "backbone.yaml").write_text(
        yaml.safe_dump(backbone, sort_keys=False), encoding="utf-8"
    )
    base = {
        "dataset": {"name": "whowhen", "limit": 1, "cache_dir": "../.cache/datasets"},
        "method": "all_at_once",
        "model": "../backbone.yaml",
        "task": {"reveal_answer": False, "step_tolerance": 0},
        "experiment": {"seed": 42, "repeats": 1, "retries": 0},
        "output": "../runs/01-baseline",
    }
    configs = {
        "01-baseline": base,
        "02-prompt": {
            **base,
            "method": {
                "name": "all_at_once",
                "prompt_files": {
                    "system": "../prompts/all_at_once/system.txt",
                    "user": "../prompts/all_at_once/user.txt",
                },
            },
            "output": "../runs/02-prompt",
        },
        "03-tracertraj": {
            **base,
            "dataset": {**base["dataset"], "name": "tracertraj"},
            "output": "../runs/03-tracertraj",
        },
        "04-custom-method": {
            **base,
            "method": {"entry": "../custom_method.py:MyMethod"},
            "output": "../runs/04-custom-method",
        },
        "05-exported": {
            **base,
            "method": {"entry": "../exported_method:Method"},
            "output": "../runs/05-exported",
        },
    }
    for method in ("random", "step_by_step", "binary_search", "a2p", "echo"):
        configs["optional-" + method] = {
            **base,
            "method": method,
            "output": "../runs/optional-" + method,
        }
    configs["optional-traceelephant"] = {
        **base,
        "dataset": {**base["dataset"], "name": "traceelephant"},
        "output": "../runs/optional-traceelephant",
    }
    (folder / "configs").mkdir()
    for name, value in configs.items():
        (folder / "configs" / f"{name}.yaml").write_text(
            yaml.safe_dump(value, sort_keys=False), encoding="utf-8"
        )
    wheel = ROOT / "releases" / f"v{version}" / f"easyattrib-{version}-py3-none-any.whl"
    shutil.copyfile(wheel, folder / wheel.name)
    (folder / "docs").mkdir()
    for name in ("user-guide.zh.md", "user-guide.en.md", "api-reference.md"):
        shutil.copyfile(ROOT / "docs" / name, folder / "docs" / name)
    (folder / ".gitignore").write_text(
        "backbone.yaml\n.cache/\nruns/\nbenchmark.json\n__pycache__/\n",
        encoding="utf-8",
    )
    archive = ROOT / "releases" / f"v{version}" / "easyattrib-0.1.5-api-demo.zip"
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                z.write(path, folder.name + "/" + path.relative_to(folder).as_posix())
    archive.with_suffix(".zip.sha256").write_text(
        hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n",
        encoding="ascii",
    )
    print(archive)
