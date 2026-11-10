"""Manual actions only: each command runs when the user requests it. No test suite."""

import argparse
import json
import zipfile
from pathlib import Path

from support import ManualModel, TwoCalls

from easyattrib import (
    AllAtOnce,
    Experiment,
    Results,
    compare,
    configure_experiment,
    create_method_template,
    demo_dataset,
    export_baseline,
    load_method,
    validate_method,
)

METHODS = ("random", "all_at_once", "step_by_step", "binary_search", "a2p", "echo")


def save(path, value):
    """Write one manual validation configuration as JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def prepare(root):
    """Create the data and configurations for the manual validation scenarios."""
    root.mkdir(parents=True, exist_ok=False)
    row = {
        "question": "What is 2 + 2?",
        "ground_truth": "4",
        "history": [
            {
                "name": "Planner",
                "role": "assistant",
                "step": 11,
                "content": "Ask Solver to compute 2 + 2.",
            },
            {
                "name": "Solver",
                "role": "assistant",
                "step": 24,
                "content": "2 + 2 = 5.",
            },
            {
                "name": "Reviewer",
                "role": "assistant",
                "step": 40,
                "content": "Return Solver's answer: 5.",
            },
        ],
        "mistake_agent": "Solver",
        "mistake_step": "1",
        "mistake_reason": "PRIVATE_GOLD_REASON: incorrect addition",
    }
    save(root / "data/whowhen/one.json", row)
    save(root / "data/whowhen/two.json", {**row, "question": "Compute two plus two."})
    with zipfile.ZipFile(root / "data/tracertraj.zip", "w") as z:
        native = {**row, "mistake_step": "24"}
        z.writestr("release/math/test.jsonl", json.dumps(native) + "\n")
        z.writestr("release/math/train.jsonl", json.dumps(native) + "\n")
    with zipfile.ZipFile(root / "data/traceelephant.zip", "w") as z:
        z.writestr(
            "data/example/trace_metadata.json",
            json.dumps(
                {
                    "task_instruction": row["question"],
                    "ground_truth": "4",
                    "mistake_agent": "Solver",
                    "mistake_step": "24",
                    "mistake_reason": row["mistake_reason"],
                    "agent_system_intro": "Public architecture: "
                    "Planner, Solver, Reviewer",
                }
            ),
        )
        z.writestr(
            "data/example/step_records.json",
            json.dumps(
                [
                    {
                        "step_id": e["step"],
                        "agent_name": e["name"],
                        "input": {"text": row["question"]},
                        "output": {"text": e["content"]},
                        "tool_logs": ["Public tool log"],
                    }
                    for e in row["history"]
                ]
            ),
        )
    (root / "prompts").mkdir()
    (root / "prompts/system.txt").write_text(
        AllAtOnce().prompt_templates()["system"], encoding="utf-8"
    )
    create_method_template(root / "my_method.py")
    base = {
        "dataset": {"name": "whowhen", "path": "../data/whowhen", "limit": 1},
        "method": "random",
        "model": {"backend": "mock"},
        "task": {"reveal_answer": False, "step_tolerance": 0},
        "experiment": {"seed": 42, "repeats": 1, "retries": 2},
        "output": "../runs/random",
        "resume": False,
        "retry_failed": False,
        "replay_uncertain": False,
    }
    for name in METHODS:
        save(
            root / f"configs/{name}.json",
            {**base, "method": name, "output": f"../runs/{name}"},
        )
    save(
        root / "configs/variant.json",
        {
            **base,
            "method": {
                "name": "all_at_once",
                "variant": "my-prompt",
                "prompt_files": {"system": "../prompts/system.txt"},
            },
            "output": "../runs/variant",
        },
    )
    save(
        root / "configs/custom.json",
        {
            **base,
            "method": {
                "entry": "../my_method.py:MyMethod",
                "parameters": {"offset": 1},
            },
            "output": "../runs/custom",
        },
    )
    for name in ("tracertraj", "traceelephant"):
        save(
            root / f"configs/{name}.json",
            {
                **base,
                "dataset": {"name": name, "path": f"../data/{name}.zip"},
                "output": f"../runs/{name}",
            },
        )
    save(
        root / "configs/real.json",
        {
            **base,
            "method": "all_at_once",
            "model": {
                "backend": "openai-compatible",
                "model": "YOUR_MODEL_ID",
                "base_url": "https://YOUR_PROVIDER/v1",
                "api_key_env": "EASYATTRIB_API_KEY",
                "parameters": {"temperature": 0, "max_tokens": 2000},
                "timeout": 120,
            },
            "output": "../runs/real-model-A-all_at_once",
        },
    )
    print(f"Prepared {root.resolve()}. Data is synthetic; no experiments were run.")


def inspect(directory):
    """Print the saved state and records for a manual validation run."""
    result = Results(directory)
    print("PROTOCOL", json.dumps(result.run["protocol"], ensure_ascii=False, indent=2))
    print("METHOD", json.dumps(result.run["method"], ensure_ascii=False, indent=2))
    print("PREDICTIONS", json.dumps(result.predictions(), ensure_ascii=False, indent=2))
    print(
        "METRICS (offline recompute)",
        json.dumps(result.rescore(), ensure_ascii=False, indent=2),
    )
    print("USAGE", json.dumps(result.usage(), indent=2))
    result.save_report(Path(directory) / "report.csv")
    result.save_report(Path(directory) / "report.md")


def main():
    """Dispatch the requested manual preparation, execution, or inspection command."""
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="command", required=True)
    q = commands.add_parser("prepare")
    q.add_argument("directory")
    q = commands.add_parser("run")
    q.add_argument("config")
    q.add_argument("--resume", action="store_true")
    q.add_argument("--retry-failed", action="store_true")
    q.add_argument("--replay-uncertain", action="store_true")
    q = commands.add_parser("preview")
    q.add_argument("config")
    q = commands.add_parser("inspect")
    q.add_argument("directory")
    q = commands.add_parser("compare")
    q.add_argument("directories", nargs="+")
    q.add_argument("--output", required=True)
    q = commands.add_parser("export")
    q.add_argument("method", choices=METHODS)
    q.add_argument("directory")
    q = commands.add_parser("validate")
    q.add_argument("entry")
    q.add_argument("--offset", type=int, default=1)
    q = commands.add_parser("interrupt")
    q.add_argument("directory")
    q.add_argument(
        "--mode",
        choices=(
            "normal",
            "malformed",
            "invalid",
            "rate-limit",
            "context-limit",
            "uncertain",
        ),
        default="normal",
    )
    q.add_argument("--resume", action="store_true")
    q.add_argument("--retry-failed", action="store_true")
    q.add_argument("--replay-uncertain", action="store_true")
    a = p.parse_args()
    if a.command == "prepare":
        prepare(Path(a.directory))
    elif a.command == "preview":
        job = configure_experiment(a.config)
        d = job.experiment.dataset
        print(
            json.dumps(
                {
                    "output": str(job.output),
                    "dataset": d.name,
                    "version": d.version,
                    "sample_ids": [c.id for c in d.cases],
                    "events": {
                        c.id: [{"id": e.id, "actor": e.actor} for e in c.events]
                        for c in d.cases
                    },
                    "provenance": d.provenance,
                    "method": job.experiment.method.configuration(),
                    "model": job.experiment.model.configuration(),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    elif a.command == "run":
        job = configure_experiment(a.config)
        job.resume |= a.resume
        job.retry_failed |= a.retry_failed
        job.replay_uncertain |= a.replay_uncertain
        result = job.run()
        inspect(result.directory)
        if any(r["status"] not in {"ok", "abstained"} for r in result.predictions()):
            raise SystemExit(2)
    elif a.command == "inspect":
        inspect(a.directory)
    elif a.command == "compare":
        print(json.dumps(compare(a.directories, a.output), indent=2))
    elif a.command == "export":
        print(export_baseline(a.method, a.directory))
    elif a.command == "validate":
        method = load_method(
            a.entry, base_dir=Path.cwd(), parameters={"offset": a.offset}
        )
        report = validate_method(method, demo_dataset().cases)
        print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
        if not report.ok:
            raise SystemExit(2)
    elif a.command == "interrupt":
        data = demo_dataset()
        data = data.subset([data.cases[0].id])
        result = Experiment(data, TwoCalls(), ManualModel(a.mode), seed=42).run(
            a.directory,
            resume=a.resume,
            retry_failed=a.retry_failed,
            replay_uncertain=a.replay_uncertain,
        )
        inspect(result.directory)
        if any(r["status"] not in {"ok", "abstained"} for r in result.predictions()):
            raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(
            "\nInterrupted. Keep code/settings/directory; follow the manual "
            "recovery steps."
        )
        raise SystemExit(130) from None
