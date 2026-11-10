"""Research summaries, safe offline reports and pinned recipe verification."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from easyattrib import (
    Dataset,
    Experiment,
    MockModel,
    SingleErrorTask,
    demo_dataset,
    summarize,
)
from easyattrib.reproduction import read_recipe, reference_table


class NamedModel(MockModel):
    """Distinguish mock model conditions by their configured names."""

    def __init__(self, name):
        """Assign the model name used to distinguish experimental conditions."""
        self.name = name

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {"transport": "mock-v1", "model": self.name}


class ResearchTests(unittest.TestCase):
    """Verify research behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def test_two_backbones_three_repeats_and_explicit_differences(self):
        """Verify two backbones three repeats and explicit differences."""
        runs = [
            Experiment(demo_dataset(), model=NamedModel(model), seed=seed).run(
                self.root / f"{model}-{seed}", progress=False
            )
            for model in ("one", "two")
            for seed in range(3)
        ]
        rows = summarize(runs, varying=("model.model", "seed"))
        assert len(rows) == 2
        for row in rows:
            assert row["repeat_count"] == 3
            assert row["successful"] == 3
            assert row["seeds"] == [0, 1, 2]
            assert row["joint_accuracy_std"] is not None
        with pytest.raises(ValueError, match="Undeclared"):
            summarize(runs, varying=("seed",))
        with pytest.raises(ValueError, match="twice"):
            summarize([runs[0], runs[0]], varying=("seed",))

    def test_summary_rejects_changed_evaluation(self):
        """Verify summary rejects changed evaluation."""
        first = Experiment(demo_dataset()).run(self.root / "first", progress=False)
        second = Experiment(
            demo_dataset(), task=SingleErrorTask(reveal_answer=True)
        ).run(self.root / "second", progress=False)
        with pytest.raises(
            ValueError,
            match="Undeclared settings, samples, scoring or implementation differ",
        ):
            summarize([first, second], varying=("seed",))
        with pytest.raises(
            ValueError, match="Only model, method, seed and repeats may vary"
        ):
            summarize([first, second], varying=("task",))
        with pytest.raises(
            ValueError, match="Difference reports require identical evaluation"
        ):
            first.save_html(self.root / "different.html", other=second)

    def test_html_and_inspect_join_evidence_and_escape_untrusted_text(self):
        """Verify html and inspect join evidence and escape untrusted text."""
        data = demo_dataset()
        payload = '</script><script>alert("trace")</script>'
        case = replace(data.cases[0], question=payload)
        dataset = Dataset("html", "1", (case,), data.labels)
        first = Experiment(dataset, seed=0).run(self.root / "first", progress=False)
        second = Experiment(dataset, seed=1).run(self.root / "second", progress=False)
        with patch(
            "socket.socket.connect", side_effect=AssertionError("offline report")
        ):
            path = second.save_html(self.root / "report.html", other=first)
            record = second.inspect(case.id)
        html = path.read_text(encoding="utf-8")
        from easyattrib.storage import append_jsonl

        before = first.predictions()[0]
        after = second.predictions()[0]
        append_jsonl(
            first.directory / "predictions.jsonl",
            {
                **before,
                "status": "ok",
                "prediction": {"actor": "Planner", "event_id": "e10"},
            },
        )
        append_jsonl(
            second.directory / "predictions.jsonl",
            {
                **after,
                "status": "ok",
                "prediction": {"actor": "Solver", "event_id": "e20"},
            },
        )
        changed = second.save_html(self.root / "improved.html", other=first).read_text(
            encoding="utf-8"
        )
        assert 'data-change="improved"' in changed
        assert payload not in html
        assert "&lt;script&gt;" in html
        assert "Original trajectory" in html
        assert "Baseline prediction" in html
        assert record["case"]["question"] == payload
        assert record["gold"]["event_id"] == "e20"
        assert "calls" in record
        with pytest.raises(ValueError, match="HTML report path must end"):
            second.save_html(second.directory / "run.json")

    def test_recipe_reference_remains_unmeasured_and_catalog_is_locked(self):
        """Verify recipe reference remains unmeasured and catalog is locked."""
        recipe_path = (
            Path(__file__).resolve().parents[1]
            / "configs/recipes/whowhen-hand-crafted.json"
        )
        with patch(
            "easyattrib.reproduction.prepare_dataset",
            side_effect=AssertionError("download"),
        ):
            rows = reference_table(recipe_path)
        assert rows[0]["paper_reference"] == 0.5517
        assert all(row["project_measured"] is None for row in rows)
        recipe = read_recipe(recipe_path)
        import json

        recipe["dataset"]["revision"] = "changed"
        altered = self.root / "recipe.json"
        altered.write_text(json.dumps(recipe))
        with pytest.raises(ValueError, match="catalog"):
            read_recipe(altered)
        result = Experiment(demo_dataset()).run(self.root / "mock", progress=False)
        with pytest.raises(ValueError, match="does not match"):
            reference_table(recipe_path, result)

    def test_recipe_execution_with_fake_transport_exports_measured_table(self):
        """Verify recipe execution with fake transport exports measured table."""
        import json

        from easyattrib.models import ModelResponse, OpenAICompatibleModel
        from easyattrib.reproduction import run_recipe

        original_path = (
            Path(__file__).resolve().parents[1]
            / "configs/recipes/whowhen-hand-crafted.json"
        )
        recipe = read_recipe(original_path)
        # A synthetic one-file catalog is used only within this test.
        recipe["dataset"]["files"] = {"Who&When/Hand-Crafted/test.json": "test-hash"}
        recipe["experiment"]["repeats"] = 1
        recipe_path = self.root / "synthetic-recipe.json"
        recipe_path.write_text(json.dumps(recipe))
        data = demo_dataset()
        data.name = "whowhen"
        data.provenance = {
            "files": {"Hand-Crafted/test.json": "test-hash"},
            "preparation": {"revision": recipe["dataset"]["revision"]},
            "selected_sample_ids": ["demo-1"],
        }
        catalog = {
            "revision": recipe["dataset"]["revision"],
            "files": recipe["dataset"]["files"],
        }
        response = ModelResponse(
            "Agent Name: Solver\nStep Number: 1\nReason for Mistake: arithmetic"
        )
        with (
            patch("easyattrib.reproduction._catalog", return_value=catalog),
            patch("easyattrib.reproduction.prepare_dataset", return_value=data),
            patch.object(OpenAICompatibleModel, "ensure_credentials"),
            patch.object(OpenAICompatibleModel, "complete", return_value=response),
        ):
            result = run_recipe(recipe_path, self.root / "recipe-run")
            rows = reference_table(recipe_path, result)
        assert (result.directory / "analysis.html").is_file()
        assert rows[0]["project_measured"] == 1
        assert rows[0]["difference"] == pytest.approx(1 - 0.5517, abs=5e-8, rel=0)
