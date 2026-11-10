"""Small user-facing entry points, sharing the existing experiment kernel."""

from pathlib import Path

from .experiment import Experiment
from .methods import get_method


def status(root="runs", *, run=None, display=True):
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
):
    """Resume a named run below the root or reopen the root directory itself."""
    path = Path(root) if run is None else Path(root) / run
    return Experiment.open(path).resume(
        retry_failed=retry_failed, replay_uncertain=replay_uncertain, progress=progress
    )


def export_prompts(method, directory):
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


def create_project(directory):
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
    baseline = {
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
    (root / ".gitignore").write_text(
        "backbone.yaml\n.cache/\nruns/\n__pycache__/\n", encoding="utf-8"
    )
    return root
