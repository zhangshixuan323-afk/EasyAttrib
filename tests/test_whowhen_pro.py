"""Who&When Pro coordinate, label visibility and recovery contracts."""

import hashlib
import io
import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from easyattrib import (
    Experiment,
    MockModel,
    Prediction,
    Results,
    load_whowhen_pro,
    prepare_dataset,
)
from easyattrib.data_preparation import ARCHIVES
from easyattrib.task import SingleErrorTask
from easyattrib.whowhen_pro import convert


def record():
    """Build a synthetic multi-agent, round-labelled public record."""
    return {
        "id": "synthetic",
        "framework": "debate",
        "benchmark": "toy",
        "task": json.dumps({"query": "Solve task", "answer": "HIDDEN_ANSWER"}),
        "extras": json.dumps({"injection": "SECRET_INJECTION"}),
        "trajectory": json.dumps(
            [
                {
                    "kind": "round",
                    "round": 0,
                    "turns": [
                        {"agent_id": "A", "output": "first"},
                        {"agent_id": "B", "output": "second"},
                    ],
                },
                {
                    "kind": "round",
                    "round": 1,
                    "turns": [{"agent_id": "A", "output": "third"}],
                },
                {"kind": "final_answer", "content": "OBSERVED_OUTCOME"},
            ]
        ),
        "ground_truth": json.dumps(
            {"round": 0, "agents": ["A", "B"], "mode": "SECRET_MODE"}
        ),
    }


class ProTests(unittest.TestCase):
    """Verify official labels survive the generic toolkit interfaces."""

    def test_multimodal_task_rejected(self):
        """Reject task images before allowlisting the public query."""
        import pytest

        row = record()
        row["task"] = {"query": "Q", "images": [{"data": "image-data"}]}
        with pytest.raises(ValueError, match="Multimodal"):
            convert(row, "image.jsonl")

    def test_round_alternatives_and_visibility(self):
        """Accept either turn in a gold round without exposing gold fields."""
        case, label = convert(record(), "text.jsonl")
        assert label.accepted_event_ids == ("0.0", "0.1")
        assert label.accepted_actors == ("A", "B")
        visible = json.dumps(asdict(case))
        assert "SECRET_" not in visible
        assert "HIDDEN_ANSWER" not in visible
        assert case.events[-1].text == "OBSERVED_OUTCOME"
        assert not case.events[-1].attributable
        row = {
            "sample_id": case.id,
            "status": "ok",
            "prediction": asdict(Prediction("A", "0.1")),
        }
        metrics = SingleErrorTask().score((case,), {case.id: label}, [row])
        assert metrics["joint_accuracy"] == 1
        assert metrics["step_mae"] == 0
        row["prediction"]["event_id"] = "1.0"
        assert (
            SingleErrorTask().score((case,), {case.id: label}, [row])["step_mae"] == 1
        )

    def test_download_cache_and_roundtrip(self):
        """Use pinned download machinery and persist all accepted labels."""
        body = (json.dumps(record()) + "\n").encode()
        asset = {**ARCHIVES["whowhen_pro"], "sha256": hashlib.sha256(body).hexdigest()}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with (
                patch.dict(ARCHIVES, whowhen_pro=asset),
                patch(
                    "easyattrib.data_preparation.urlopen", return_value=io.BytesIO(body)
                ) as request,
            ):
                data = prepare_dataset(
                    "whowhen_pro", cache_dir=root / "cache", progress=False
                )
                prepare_dataset("whowhen_pro", cache_dir=root / "cache", progress=False)
                assert request.call_count == 1
            result = Experiment(data, "random", MockModel()).run(
                root / "run", progress=False
            )
            assert Results(root / "run").rescore() == result.rescore()
            saved = json.loads((root / "run" / "labels.json").read_text())
            assert saved[data.cases[0].id]["accepted_event_ids"] == ["0.0", "0.1"]
            assert result.save_html(root / "report.html").is_file()
            assert Experiment.open(root / "run").resume(progress=False)

    def test_multi_framework_mapping(self):
        """Map native mathchat and metagpt labels through the official scorer."""
        from easyattrib._whowhen_pro.score import score

        assert score(
            {"step_coord": "3", "agent_name": "A"},
            {"round": 1, "position": 1, "agent": "A"},
            "mathchat",
        )["step"]
        assert score({"step_coord": "2"}, {"stage": 2}, "metagpt")["step"]

    def test_local_config(self):
        """Load the new built-in through ordinary YAML-equivalent config."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "text.jsonl"
            path.write_text(json.dumps(record()) + "\n", encoding="utf8")
            assert len(load_whowhen_pro(path).cases) == 1
            exp = Experiment.from_config(
                {
                    "dataset": {"name": "whowhen_pro", "path": "text.jsonl"},
                    "method": "random",
                    "model": {"backend": "mock"},
                    "output": "run",
                },
                base_dir=root,
            )
            assert exp.run(progress=False).predictions()[0]["status"] == "ok"
