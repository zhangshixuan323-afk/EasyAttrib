"""Research summaries, safe offline reports and pinned recipe verification."""

from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from easyattrib import (
    Dataset,
    Experiment,
    MockModel,
    Results,
    SingleErrorTask,
    demo_dataset,
    summarize,
)
from easyattrib.reproduction import read_recipe, reference_table


class NamedModel(MockModel):
    def __init__(self, name):
        self.name = name

    def configuration(self):
        return {"transport": "mock-v1", "model": self.name}


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_two_backbones_three_repeats_and_explicit_differences(self):
        runs = [
            Experiment(demo_dataset(), model=NamedModel(model), seed=seed).run(
                self.root / f"{model}-{seed}", progress=False
            )
            for model in ("one", "two")
            for seed in range(3)
        ]
        rows = summarize(runs, varying=("model.model", "seed"))
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row["repeat_count"], 3)
            self.assertEqual(row["successful"], 3)
            self.assertEqual(row["seeds"], [0, 1, 2])
            self.assertIsNotNone(row["joint_accuracy_std"])
        with self.assertRaisesRegex(ValueError, "Undeclared"):
            summarize(runs, varying=("seed",))
        with self.assertRaisesRegex(ValueError, "twice"):
            summarize([runs[0], runs[0]], varying=("seed",))

    def test_summary_rejects_changed_evaluation(self):
        first = Experiment(demo_dataset()).run(self.root / "first", progress=False)
        second = Experiment(demo_dataset(), task=SingleErrorTask(reveal_answer=True)).run(
            self.root / "second", progress=False
        )
        with self.assertRaises(ValueError):
            summarize([first, second], varying=("seed",))
        with self.assertRaises(ValueError):
            summarize([first, second], varying=("task",))
        with self.assertRaises(ValueError):
            first.save_html(self.root / "different.html", other=second)

    def test_html_and_inspect_join_evidence_and_escape_untrusted_text(self):
        data = demo_dataset()
        payload = '</script><script>alert("trace")</script>'
        case = replace(data.cases[0], question=payload)
        dataset = Dataset("html", "1", (case,), data.labels)
        first = Experiment(dataset, seed=0).run(self.root / "first", progress=False)
        second = Experiment(dataset, seed=1).run(self.root / "second", progress=False)
        with patch("socket.socket.connect", side_effect=AssertionError("offline report")):
            path = second.save_html(self.root / "report.html", other=first)
            record = second.inspect(case.id)
        html = path.read_text(encoding="utf-8")
        from easyattrib.storage import append_jsonl

        before = first.predictions()[0]
        after = second.predictions()[0]
        append_jsonl(
            first.directory / "predictions.jsonl",
            {**before, "status": "ok", "prediction": {"actor": "Planner", "event_id": "e10"}},
        )
        append_jsonl(
            second.directory / "predictions.jsonl",
            {**after, "status": "ok", "prediction": {"actor": "Solver", "event_id": "e20"}},
        )
        changed = second.save_html(self.root / "improved.html", other=first).read_text(
            encoding="utf-8"
        )
        self.assertIn('data-change="improved"', changed)
        self.assertNotIn(payload, html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Original trajectory", html)
        self.assertIn("Baseline prediction", html)
        self.assertEqual(record["case"]["question"], payload)
        self.assertEqual(record["gold"]["event_id"], "e20")
        self.assertIn("calls", record)
        with self.assertRaises(ValueError):
            second.save_html(second.directory / "run.json")

    def test_recipe_reference_remains_unmeasured_and_catalog_is_locked(self):
        recipe_path = (
            Path(__file__).resolve().parents[1] / "configs/recipes/whowhen-hand-crafted.json"
        )
        with patch(
            "easyattrib.reproduction.prepare_dataset", side_effect=AssertionError("download")
        ):
            rows = reference_table(recipe_path)
        self.assertEqual(rows[0]["paper_reference"], 0.5517)
        self.assertTrue(all(row["project_measured"] is None for row in rows))
        recipe = read_recipe(recipe_path)
        import json

        recipe["dataset"]["revision"] = "changed"
        altered = self.root / "recipe.json"
        altered.write_text(json.dumps(recipe))
        with self.assertRaisesRegex(ValueError, "catalog"):
            read_recipe(altered)
        result = Experiment(demo_dataset()).run(self.root / "mock", progress=False)
        with self.assertRaisesRegex(ValueError, "does not match"):
            reference_table(recipe_path, result)

    def test_recipe_execution_with_fake_transport_exports_measured_table(self):
        import json
        from easyattrib.models import OpenAICompatibleModel, ModelResponse
        from easyattrib.reproduction import run_recipe

        original_path = (
            Path(__file__).resolve().parents[1] / "configs/recipes/whowhen-hand-crafted.json"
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
        catalog = {"revision": recipe["dataset"]["revision"], "files": recipe["dataset"]["files"]}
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
        self.assertTrue((result.directory / "analysis.html").is_file())
        self.assertEqual(rows[0]["project_measured"], 1)
        self.assertAlmostEqual(rows[0]["difference"], 1 - 0.5517)
