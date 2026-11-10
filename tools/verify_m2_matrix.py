"""Replay M1's saved samples through M2 without network access.

This validates adapters' saved text snapshots and integration, not a fresh full
dataset load. Keep the source M1 report/runs locally; no labels are sent to methods.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]


def main():
    """Verify the offline method matrix and emit its validation summary."""
    from easyattrib import (
        Case,
        Dataset,
        Event,
        Experiment,
        Label,
        MockModel,
        compare,
        create_method_template,
        export_baseline,
        get_method,
        load_method,
    )
    from easyattrib.storage import atomic_json, file_hash

    parser = argparse.ArgumentParser()
    parser.add_argument("--source-report", default="verification/public-data.json")
    parser.add_argument("--output", default="verification/m2-matrix.json")
    args = parser.parse_args()
    source = json.loads((ROOT / args.source_report).read_text(encoding="utf-8"))
    root = ROOT / "runs" / ("m2-matrix-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    root.mkdir(parents=True)
    template = create_method_template(root / "custom.py")
    custom = load_method(str(template) + ":MyMethod")
    evidence = {
        "validation": "offline saved public-data samples only",
        "network_calls": 0,
        "source_report": args.source_report,
        "matrix": [],
    }
    for item in source["matrix"]:
        if item["method"] != "random":
            continue
        previous = ROOT / Path(item["run"])
        spec = json.loads((previous / "run.json").read_text(encoding="utf-8"))
        for filename, expected in spec["evaluation_hashes"].items():
            if file_hash(previous / filename) != expected:
                raise ValueError("Saved M1 evaluation snapshot changed")
        cases = tuple(
            Case(**{**c, "events": tuple(Event(**e) for e in c["events"])})
            for c in json.loads((previous / "cases.json").read_text(encoding="utf-8"))
        )
        labels = {
            k: Label(**v)
            for k, v in json.loads(
                (previous / "labels.json").read_text(encoding="utf-8")
            ).items()
        }
        protocol = spec["protocol"]
        data = Dataset(
            protocol["dataset"],
            protocol["dataset_version"],
            cases,
            labels,
            {
                "saved_source": item["run"],
                "evaluation_hashes": spec["evaluation_hashes"],
            },
            protocol["actor_aliases"],
        )
        for name in (
            "random",
            "all_at_once",
            "step_by_step",
            "binary_search",
            "a2p",
            "echo",
        ):
            method = get_method(name)
            changes = {}
            if method.prompt_templates():
                slot = "agent_system" if name == "echo" else "system"
                changes = {
                    slot: method.prompt_templates()[slot]
                    + "\nDistinguish causes from symptoms."
                }
            variant = method.with_overrides(prompts=changes)
            folder = root / data.name / name
            exported_path = export_baseline(method, folder / "source_package")
            exported = load_method(str(exported_path) + ":Method")
            results = []
            for label, candidate in (
                ("original", method),
                ("variant", variant),
                ("exported", exported),
                ("custom", custom),
            ):
                result = Experiment(data, candidate, MockModel(), seed=42).run(
                    folder / label
                )
                assert all(
                    p["status"] in {"ok", "abstained", "invalid_prediction"}
                    for p in result.predictions()
                )
                assert result.rescore()["protocol_id"] == result.run["protocol_id"]
                results.append(result)
            assert [
                (p["status"], p["prediction"]) for p in results[0].predictions()
            ] == [(p["status"], p["prediction"]) for p in results[2].predictions()]
            compare(results, folder / "compare.csv")
            evidence["matrix"].append(
                {
                    "dataset": data.name,
                    "method": name,
                    "sample_ids": [c.id for c in cases],
                    "variants": ["original", "variant", "exported", "custom"],
                    "statuses": {
                        label: [p["status"] for p in r.predictions()]
                        for label, r in zip(
                            ("original", "variant", "exported", "custom"),
                            results,
                            strict=True,
                        )
                    },
                    "run": str(folder.relative_to(ROOT)),
                    "source_hashes": spec["evaluation_hashes"],
                }
            )
            print(data.name, name, "passed", flush=True)
    atomic_json(ROOT / args.output, evidence)


if __name__ == "__main__":
    with patch(
        "socket.socket.connect", side_effect=AssertionError("Network forbidden")
    ):
        main()
