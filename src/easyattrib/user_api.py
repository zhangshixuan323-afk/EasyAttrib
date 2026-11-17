"""Small user-facing entry points, sharing the existing experiment kernel."""

from pathlib import Path
from typing import Any

from .experiment import Experiment
from .methods import get_method
from .results import Results


def status(root="runs", *, run=None, display=True) -> list[dict[str, Any]]:
    """Show one run, or list saved runs below root. Returns machine-readable states."""
    root = Path(root).resolve()
    folders = (
        [root / run]
        if run is not None
        else (
            [root]
            if (root / "run.json").exists()
            else sorted(path.parent for path in root.glob("*/run.json"))
        )
    )
    if not folders and display:
        from .presentation import console

        console.print("No saved experiments.")
    return [Experiment.open(folder).status(display=display) for folder in folders]


def resume(
    run=None, *, root="runs", retry_failed=False, replay_uncertain=False, progress=True
) -> Results:
    """Resume a named run below the root or reopen the root directory itself."""
    path = Path(root) if run is None else Path(root) / run
    return Experiment.open(path).resume(
        retry_failed=retry_failed, replay_uncertain=replay_uncertain, progress=progress
    )


def export_prompts(method, directory) -> dict[str, str]:
    """Export every effective prompt slot and the full user instructions."""
    method = get_method(method) if isinstance(method, str) else method
    destination = Path(directory)
    destination.mkdir(parents=True, exist_ok=False)
    result = {}
    for slot, content in method.prompt_templates().items():
        if not slot.isidentifier():
            raise ValueError("Prompt slots must be Python identifiers for file export")
        path = destination / (slot + ".txt")
        path.write_text(content, encoding="utf-8")
        result[slot] = str(path.resolve())
    return result


def create_project(directory) -> Path:
    """Create a self-contained user project. Never overwrite an existing directory."""
    import yaml

    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=False)
    backbone = {
        "backend": "openai-compatible",
        "provider": "auto",
        "model": "YOUR_MODEL_ID",
        "base_url": "https://YOUR_PROVIDER/v1",
        "api_key": "",
        "api_key_env": "EASYATTRIB_API_KEY",
        "thinking": "auto",
        "timeout": 120,
        "parameters": {"max_tokens": 20000},
    }
    baseline: dict[str, Any] = {
        "dataset": {
            "name": "whowhen",
            "limit": "full",
            "cache_dir": "./.cache/datasets",
        },
        "method": "all_at_once",
        "model": "./backbone.yaml",
        "task": {"reveal_answer": False, "step_tolerance": 0},
        "experiment": {"seed": 42, "repeats": 1, "retries": 2},
        "output": "./runs/baseline",
    }
    modified = {
        **baseline,
        "dataset": {**baseline["dataset"], "name": "tracertraj"},
        "method": {
            "name": "all_at_once",
            "prompt_files": {
                "system": "./prompts/all_at_once/system.txt",
                "user": "./prompts/all_at_once/user.txt",
            },
        },
        "output": "./runs/modified",
    }
    for filename, value in (
        ("backbone.yaml", backbone),
        ("baseline.yaml", baseline),
        ("modified.yaml", modified),
    ):
        (root / filename).write_text(
            yaml.safe_dump(value, sort_keys=False), encoding="utf-8"
        )
    export_prompts("all_at_once", root / "prompts/all_at_once")
    (root / "run.py").write_text(
        (
            "from pathlib import Path\nfrom easyattrib import Experiment\n\nif "
            '__name__ == "__main__":\n    experiment = '
            'Experiment.from_config(Path(__file__).with_name("baseline.yaml"))'
            '\n    experiment.run(resume="auto")\n'
        ),
        encoding="utf-8",
    )
    (root / "status.py").write_text(
        (
            "from pathlib import Path\nfrom easyattrib import status\n\nif "
            '__name__ == "__main__":\n    status(root=Path(__file__).with_name('
            '"runs"))\n'
        ),
        encoding="utf-8",
    )
    (root / "resume.py").write_text(
        (
            "from pathlib import Path\nfrom easyattrib import resume\n\nif "
            '__name__ == "__main__":\n    resume("baseline", '
            'root=Path(__file__).with_name("runs"))\n'
        ),
        encoding="utf-8",
    )
    (root / ".env.example").write_text(
        "# Copy to .env and fill in your private API key.\nEASYATTRIB_API_KEY=\n",
        encoding="utf-8",
    )
    (root / ".gitignore").write_text(
        ".env\n.env.*\n!.env.example\nbackbone.yaml\n.cache/\nruns/\n__pycache__/\n",
        encoding="utf-8",
    )
    (root / "README.md").write_text(_BASELINE_README, encoding="utf-8")
    return root


_BASELINE_README = """# EasyAttrib project

1. Edit `backbone.yaml`: model ID, Base URL and the API key environment variable.
   Copy `.env.example` to `.env` and fill `EASYATTRIB_API_KEY`.
   Keep `.env` and `backbone.yaml` private. Do not share it with the experiment configs.
2. Inspect the configurable fields:

       easyattrib options model
       easyattrib options method --method all_at_once

3. Run a small sample first. The first run downloads the selected dataset,
   and model calls are billed by your provider:

       easyattrib run -c baseline.yaml --set dataset.limit=2 --output runs/small

4. Run, inspect, resume and export:

       easyattrib run -c baseline.yaml
       easyattrib status
       easyattrib resume runs/baseline
       easyattrib report runs/baseline --out runs/baseline.html

5. Compare runs that use the same dataset, samples, task and model settings:

       easyattrib compare runs/baseline runs/other --out runs/compare.md

Paths inside YAML files are relative to the YAML file. Paths on the command
line are relative to the current directory. `run.py`, `status.py` and
`resume.py` show the equivalent Python API calls.
"""

_DEMO_README = """# EasyAttrib offline demo

This project needs no API key and no network. It uses two synthetic traces in
the Who&When file format and the offline Mock model. The scores check the
workflow only. They do not measure attribution quality.

    easyattrib run -c demo.yaml
    easyattrib status
    easyattrib run -c demo.yaml --set method=random --output runs/random
    easyattrib compare runs --out runs/compare.md
    easyattrib report runs/demo --out runs/demo.html

Add `--json` to any command for one machine-readable JSON document on stdout.
Create a project for real experiments with `easyattrib init DIR`.
"""

_DEMO_SAMPLES = (
    {
        "question": "What is 2 + 2?",
        "history": [
            {"name": "Planner", "role": "assistant", "content": "Compute 2 + 2."},
            {"name": "Solver", "role": "assistant", "content": "2 + 2 = 5."},
            {"name": "Reporter", "role": "assistant", "content": "The answer is 5."},
        ],
        "mistake_agent": "Solver",
        "mistake_step": "1",
        "ground_truth": "4",
    },
    {
        "question": "Name the capital of France.",
        "history": [
            {
                "name": "Researcher",
                "role": "assistant",
                "content": "The capital of France is Lyon.",
            },
            {"name": "Writer", "role": "assistant", "content": "Final answer: Lyon."},
        ],
        "mistake_agent": "Researcher",
        "mistake_step": "0",
        "ground_truth": "Paris",
    },
)


def create_demo_project(directory) -> Path:
    """Create an offline demo project. Never overwrite an existing directory.

    The project contains synthetic traces in the Who&When file format, a Mock
    model configuration and no credentials. It does not download data.

    Args:
        directory: New project directory.

    Returns:
        The resolved project directory.
    """
    import json

    import yaml

    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=False)
    data = root / "data" / "synthetic"
    data.mkdir(parents=True)
    for index, sample in enumerate(_DEMO_SAMPLES, start=1):
        (data / f"sample-{index}.json").write_text(
            json.dumps(sample, indent=2) + "\n", encoding="utf-8"
        )
    config = {
        "dataset": {"name": "whowhen", "path": "./data/synthetic", "limit": "full"},
        "method": "all_at_once",
        "model": {"backend": "mock"},
        "task": {"reveal_answer": False, "step_tolerance": 0},
        "experiment": {"seed": 42, "repeats": 1, "retries": 2},
        "output": "./runs/demo",
    }
    (root / "demo.yaml").write_text(
        yaml.safe_dump(config, sort_keys=False), encoding="utf-8"
    )
    (root / "README.md").write_text(_DEMO_README, encoding="utf-8")
    (root / ".env.example").write_text(
        "# Copy to .env and fill in your private API key.\nEASYATTRIB_API_KEY=\n",
        encoding="utf-8",
    )
    (root / ".gitignore").write_text(
        ".env\n.env.*\n!.env.example\nruns/\n__pycache__/\n", encoding="utf-8"
    )
    return root


_EXTENSION_FILES = ("my_dataset.py", "my_method.py", "my_model.py", "README.md")

_EXTENSION_SAMPLES = [
    {
        "id": "case-001",
        "question": "What is 2 + 2?",
        "events": [
            {"id": "e10", "actor": "Planner", "text": "Compute 2 + 2."},
            {"id": "e20", "actor": "Solver", "text": "2 + 2 = 5."},
            {"id": "e30", "actor": "Reporter", "text": "The answer is 5."},
        ],
        "label": {"actor": "Solver", "event_id": "e20", "reason": "Wrong sum"},
    },
    {
        "id": "case-002",
        "question": "Name the capital of France.",
        "events": [
            {"id": "e1", "actor": "Researcher", "text": "The capital is Lyon."},
            {"id": "e2", "actor": "Writer", "text": "Final answer: Lyon."},
        ],
        "label": {"actor": "Researcher", "event_id": "e1", "reason": "Wrong fact"},
    },
]


def create_extension_project(directory) -> Path:
    """Create an offline extension project. Never overwrite an existing directory.

    The project loads a user dataset, a user method and a user model through
    configuration entries. It needs no credentials and no network.

    Args:
        directory: New project directory.

    Returns:
        The resolved project directory.
    """
    import json

    import yaml

    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=False)
    (root / "data").mkdir()
    (root / "data/benchmark.json").write_text(
        json.dumps(_EXTENSION_SAMPLES, indent=2) + "\n", encoding="utf-8"
    )
    source = Path(__file__).with_name("templates") / "extension"
    for name in _EXTENSION_FILES:
        (root / name).write_text(
            (source / name).read_text(encoding="utf-8"), encoding="utf-8"
        )
    shared = {
        "dataset": {"entry": "./my_dataset.py:load", "path": "./data/benchmark.json"},
        "model": {
            "entry": "./my_model.py:create",
            "parameters": {"keywords": ["5", "Lyon"]},
        },
        "task": {"reveal_answer": False, "step_tolerance": 0},
        "experiment": {"seed": 42, "repeats": 1, "retries": 2},
    }
    extension = {
        "dataset": shared["dataset"],
        "method": {"entry": "./my_method.py:KeywordMethod"},
        **{k: shared[k] for k in ("model", "task", "experiment")},
        "output": "./runs/extension",
    }
    variant = {
        "dataset": shared["dataset"],
        "method": {
            "name": "all_at_once",
            "prompt_files": {
                "system": "./prompts/all_at_once/system.txt",
                "user": "./prompts/all_at_once/user.txt",
            },
        },
        **{k: shared[k] for k in ("model", "task", "experiment")},
        "output": "./runs/variant",
    }
    responses = {"case-001": ["Step: 1"], "case-002": ["Step: 0"]}
    exported = {
        "case-001": [
            "Agent Name: Solver\nStep Number: 1\nReason for Mistake: Offline fixture."
        ],
        "case-002": [
            "Agent Name: Researcher\nStep Number: 0\n"
            "Reason for Mistake: Offline fixture."
        ],
    }
    for filename, value in (
        ("extension.yaml", extension),
        ("variant.yaml", variant),
        ("responses.yaml", responses),
        ("responses-all_at_once.yaml", exported),
    ):
        (root / filename).write_text(
            yaml.safe_dump(value, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
    (root / ".env.example").write_text(
        "# Copy to .env and fill in your private API key.\nEASYATTRIB_API_KEY=\n",
        encoding="utf-8",
    )
    (root / ".gitignore").write_text(
        ".env\n.env.*\n!.env.example\nruns/\n__pycache__/\n", encoding="utf-8"
    )
    return root
