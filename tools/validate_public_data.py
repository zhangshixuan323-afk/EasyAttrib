"""Offline checks against downloaded/native data; model network use is forbidden."""

import argparse
import contextlib
import importlib.util
import io
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".tools")]

if __name__ == "__main__":
    from easyattrib import (
        Experiment,
        MockModel,
        Prediction,
        SingleErrorTask,
        load_traceelephant,
        load_tracertraj,
        load_whowhen,
    )
    from easyattrib.legacy import score_whowhen_legacy
    from easyattrib.storage import atomic_json, file_hash

    p = argparse.ArgumentParser()
    p.add_argument("--traceelephant", required=True)
    p.add_argument("--upstream-scorer")
    p.add_argument("--output", default="verification/public-data.json")
    args = p.parse_args()
    run_root = (
        ROOT
        / "runs"
        / ("offline-matrix-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    )
    result = {
        "model_calls": 0,
        "validation": "offline only",
        "datasets": {},
        "matrix": [],
    }
    paths = {
        "whowhen": ROOT / "data/whowhen-json/Who&When",
        "tracertraj": ROOT / "data/tracertraj/agentracer-data-v1.0.0.zip",
        "traceelephant": Path(args.traceelephant),
    }
    loaders = {
        "whowhen": load_whowhen,
        "tracertraj": load_tracertraj,
        "traceelephant": load_traceelephant,
    }
    with patch(
        "socket.socket.connect",
        side_effect=AssertionError("Offline validation forbids network"),
    ):
        for name, loader in loaders.items():
            data = loader(
                paths[name], on_error="exclude" if name == "traceelephant" else "raise"
            )
            unreachable = []
            for case in data.cases:
                label = data.labels[case.id]
                if (
                    SingleErrorTask().validate(
                        Prediction(label.actor, label.event_id),
                        case,
                        data.actor_aliases,
                    )
                    != "ok"
                ):
                    unreachable.append(case.id)
            # One short representative per native subset/domain, bounded to three.
            groups = {}
            for c in data.cases:
                group = c.id.split("/")[0] if name == "whowhen" else c.id.split("/")[1]
                if group not in groups or sum(len(e.text) for e in c.events) < sum(
                    len(e.text) for e in groups[group].events
                ):
                    groups[group] = c
            ids = [c.id for _, c in sorted(groups.items())][:3]
            small = data.subset(ids)
            result["datasets"][name] = {
                "loaded": len(data.cases),
                "excluded": data.provenance["excluded"],
                "unreachable_gold": unreachable,
                "version": data.version,
                "provenance": data.provenance,
                "smoke_sample_ids": ids,
            }
            if unreachable:
                raise RuntimeError(
                    f"{name}: unreachable gold labels: {unreachable[:3]}"
                )
            for method in [
                "random",
                "all_at_once",
                "step_by_step",
                "binary_search",
                "a2p",
                "echo",
            ]:
                folder = run_root / name / method
                r = Experiment(small, method, MockModel(), seed=42).run(folder)
                statuses = dict(Counter(x["status"] for x in r.predictions()))
                bad = set(statuses) - {"ok", "invalid_prediction", "abstained"}
                if bad:
                    raise RuntimeError(f"{name}/{method}: {r.predictions()}")
                result["matrix"].append(
                    {
                        "dataset": name,
                        "method": method,
                        "samples": len(ids),
                        "statuses": statuses,
                        "mock_requests": r.usage()["api_attempts"],
                        "run": str(folder.relative_to(ROOT)),
                        "offline_rescore": r.rescore()["protocol_id"]
                        == r.run["protocol_id"],
                    }
                )
                print(name, method, statuses, flush=True)
        # Independently run the original scorer on deliberately adversarial predictions.
        if args.upstream_scorer:
            path = Path(args.upstream_scorer)
            spec = importlib.util.spec_from_file_location("upstream_evaluate", path)
            upstream = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(upstream)
            fixture = ROOT / "runs/legacy-scorer-check"
            fixture.mkdir(parents=True, exist_ok=True)
            labels = {"1.json": ("Blu-Ray_Expert", "2"), "2.json": ("Agent", "1")}
            for id, (actor, step) in labels.items():
                atomic_json(
                    fixture / id, {"mistake_agent": actor, "mistake_step": step}
                )
            text = (
                "Prediction for 1.json:\nAgent Name: Blu-Ray_Expert\nStep "
                "Number: 12\nReason for Mistake: test\nPrediction for "
                "2.json:\nAgent Name: Agent\nStep Number: 1\nReason for "
                "Mistake: test\n"
            )
            (fixture / "predictions.txt").write_text(text, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                parsed = upstream.read_predictions(str(fixture / "predictions.txt"))
                a, s = upstream.evaluate_accuracy(parsed, str(fixture), len(labels))
            ours = score_whowhen_legacy(text, labels)
            assert (a, s) == (
                ours["agent_accuracy_percent"],
                ours["step_accuracy_percent"],
            )
            result["legacy_scorer"] = {
                "upstream_file_sha256": file_hash(path),
                "matches": True,
                "upstream_percent": [a, s],
                "local": ours,
            }
    atomic_json(ROOT / args.output, result)
    print("Wrote", args.output)
