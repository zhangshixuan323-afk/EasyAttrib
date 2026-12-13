"""Generate independent CLI projects and experiment configurations."""

import re
from pathlib import Path

import yaml


def create_cli_project(directory):
    """Create a project with shared model settings and output folders."""
    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=False)
    for name in ("runs", "reports"):
        (root / name).mkdir()
    backbone = {
        "backend": "openai-compatible",
        "model": "[Enter model ID]",
        "base_url": "[Enter API base URL]",
        "api_key": "",
        "api_key_env": "EASYATTRIB_API_KEY",
        "timeout": 120,
        "parameters": {"max_tokens": 20000},
    }
    (root / "backbone.yaml").write_text(
        "# Replace [Enter ...] values; remove brackets and keep quotes.\n"
        "# Copy .env.example to .env and fill EASYATTRIB_API_KEY.\n"
        + yaml.safe_dump(backbone, sort_keys=False),
        encoding="utf-8",
    )
    (root / ".env.example").write_text(
        "# Copy to .env and fill in your private API key.\nEASYATTRIB_API_KEY=\n",
        encoding="utf-8",
    )
    (root / ".gitignore").write_text(
        ".env\n.env.*\n!.env.example\nbackbone.yaml\n.cache/\nruns/\nreports/\n",
        encoding="utf-8",
    )
    (root / "README.md").write_text(
        "# EasyAttrib project\n\n"
        "1. Fill model, base_url and credentials in backbone.yaml.\n"
        "2. Create an experiment:\n\n"
        "   easyattrib experiment new ww-all --dataset whowhen --method all_at_once\n\n"
        "3. Prepare, run and inspect:\n\n"
        "   easyattrib prepare -c ww-all.yaml\n"
        "   easyattrib run -c ww-all.yaml --resume auto\n"
        "   easyattrib status\n"
        "   easyattrib report runs/ww-all --out reports/ww-all.html\n",
        encoding="utf-8",
    )
    return root


def create_experiment(root, name, *, dataset=None, method=None, subset=None, limit=20):
    """Write a new experiment without overwriting existing files."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError(
            "Experiment name must use letters, digits, hyphens or underscores"
        )
    if name.lower() in {
        "backbone",
        "con",
        "prn",
        "aux",
        "nul",
        *[f"com{i}" for i in range(10)],
        *[f"lpt{i}" for i in range(10)],
    }:
        raise ValueError("Choose a different experiment name")
    if subset and dataset != "whowhen":
        raise ValueError("--subset requires --dataset whowhen")
    source = {
        "name": dataset or "[Enter dataset name]",
        "limit": limit,
        "cache_dir": "./.cache/datasets",
    }
    if dataset == "whowhen":
        source["subset"] = subset or "Hand-Crafted"
    config: dict[str, object] = {
        "dataset": source,
        "method": method or "[Enter method name]",
    }
    if method != "random":
        config["model"] = "./backbone.yaml"
    config.update(
        {
            "task": {"reveal_answer": False, "step_tolerance": 0},
            "experiment": {"seed": 42, "repeats": 1, "retries": 2},
            "output": f"./runs/{name}",
        }
    )
    path = Path(root).resolve() / f"{name}.yaml"
    with path.open("x", encoding="utf-8") as stream:
        stream.write("# Replace [Enter ...] values; remove brackets and keep quotes.\n")
        yaml.safe_dump(config, stream, sort_keys=False)
    return path
