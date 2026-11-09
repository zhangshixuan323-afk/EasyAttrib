"""Regression coverage for public entry points and persisted run semantics."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from easyattrib import (
    Dataset,
    Experiment,
    Label,
    MockModel,
    Prediction,
    Results,
    SingleErrorTask,
    demo_dataset,
    validate_method,
)
from easyattrib.storage import read_jsonl, run_lock


class ExampleMethod:
    name = "contract-probe"
    version = "1"

    def __init__(self, details=None, actor="Solver", reason=""):
        self.reason = reason
        self.details = details or {}
        self.actor = actor

    def configuration(self):
        return {}

    def predict(self, case, ctx):
        return Prediction(self.actor, "e20", reason=self.reason, details=self.details)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = demo_dataset()

    def tearDown(self):
        self.temp.cleanup()

    def test_custom_scorer_rejected_and_builtin_round_trip(self):
        class CustomTask(SingleErrorTask):
            def score(self, *args, **kwargs):
                return {}

        with self.assertRaisesRegex(ValueError, "built-in SingleErrorTask"):
            Experiment(self.data, task=CustomTask())
        result = Experiment(self.data).run(self.root / "run", progress=False)
        metrics = result.rescore()
        self.assertEqual(metrics, Results(result.directory).rescore())
        self.assertEqual(
            metrics, Experiment.open(result.directory).resume(progress=False).rescore()
        )

    def test_explicit_model_and_method_metadata(self):
        with self.assertRaisesRegex(ValueError, "model is required"):
            Experiment(self.data, "a2p")

        class MissingMetadata:
            def predict(self, case, ctx):
                return Prediction("Solver", "e20")

        with self.assertRaisesRegex(ValueError, "name"):
            Experiment(self.data, MissingMetadata(), MockModel())
        self.assertFalse(validate_method(MissingMetadata()).ok)

    def test_invalid_options_fail_before_data_preparation(self):
        config = {
            "dataset": {"name": "whowhen"},
            "method": "random",
            "experiment": {"repeats": 0},
            "output": "run",
        }
        with patch("easyattrib.data_preparation.prepare_dataset") as prepare:
            with self.assertRaises(ValueError):
                Experiment.from_config(config, base_dir=self.root)
            prepare.assert_not_called()
        self.assertFalse((self.root / "run").exists())

    def test_boolean_and_reachable_gold(self):
        with self.assertRaises(ValueError):
            SingleErrorTask(reveal_answer="false")
        with self.assertRaises(ValueError):
            Dataset("x", "1", self.data.cases, {"demo-1": Label("Ghost", "e20")})
        # Agent and event are deliberately independent axes.
        Dataset("x", "1", self.data.cases, {"demo-1": Label("Planner", "e20")})
        from dataclasses import replace

        case = self.data.cases[0]
        events = tuple(replace(e, attributable=False) if e.id == "e20" else e for e in case.events)
        with self.assertRaises(ValueError):
            Dataset("x", "1", (replace(case, events=events),), self.data.labels)

    def test_invalid_output_recorded_and_next_sample_continues(self):
        from dataclasses import replace

        data = Dataset(
            "two",
            "1",
            (self.data.cases[0], replace(self.data.cases[0], id="second")),
            {"demo-1": self.data.labels["demo-1"], "second": self.data.labels["demo-1"]},
        )
        for index, details in enumerate(({"x": {1, 2}}, {"x": float("nan")}, {"x": float("inf")})):
            method = ExampleMethod(details)
            self.assertFalse(validate_method(method, data).ok)
            result = Experiment(data, method, MockModel()).run(
                self.root / str(index), progress=False
            )
            rows = result.predictions()
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(row["status"] == "method_failed" for row in rows))
            self.assertTrue(all(row["prediction"] is None for row in rows))

    def test_aliases_share_validation_and_execution(self):
        data = Dataset(
            "aliases", "1", self.data.cases, self.data.labels, actor_aliases={"Alias": "Solver"}
        )
        method = ExampleMethod(actor="Alias")
        self.assertTrue(validate_method(method, data).ok)
        self.assertTrue(validate_method(method, data.cases, actor_aliases=data.actor_aliases).ok)
        result = Experiment(data, method, MockModel()).run(self.root / "alias", progress=False)
        self.assertEqual(result.table()[0]["joint_accuracy"], 1)

    def test_rescore_rejects_active_writer(self):
        result = Experiment(self.data).run(self.root / "locked", progress=False)
        before = (result.directory / "metrics.json").read_bytes()
        with run_lock(result.directory):
            with self.assertRaisesRegex(RuntimeError, "writing"):
                result.rescore()
        self.assertEqual(before, (result.directory / "metrics.json").read_bytes())

    def test_storage_encoding_errors_are_sample_failures(self):
        from dataclasses import replace

        data = Dataset(
            "two",
            "1",
            (self.data.cases[0], replace(self.data.cases[0], id="next")),
            {"demo-1": self.data.labels["demo-1"], "next": self.data.labels["demo-1"]},
        )
        for name, method in (
            ("mixed", ExampleMethod({1: "a", "b": 2})),
            ("surrogate", ExampleMethod(reason=chr(0xD800))),
        ):
            self.assertFalse(validate_method(method, data).ok)

            def predict(case, ctx):
                return (
                    Prediction("Solver", "e20")
                    if case.id == "next"
                    else Prediction("Solver", "e20", reason=method.reason, details=method.details)
                )

            with patch.object(method, "predict", side_effect=predict):
                result = Experiment(data, method, MockModel()).run(self.root / name, progress=False)
            self.assertEqual([r["status"] for r in result.predictions()], ["method_failed", "ok"])
            self.assertIsNone(result.predictions()[0]["prediction"])
            self.assertEqual(result.rescore()["repeats"][0]["joint_accuracy"], 0.5)

    def test_storage_io_error_still_aborts_run(self):
        with patch("easyattrib.experiment.append_jsonl", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                Experiment(self.data).run(self.root / "disk", progress=False)

    def test_bad_exception_text_is_stored_safely(self):
        method = ExampleMethod()
        with patch.object(method, "predict", side_effect=ValueError(chr(0xD800))):
            result = Experiment(self.data, method, MockModel()).run(
                self.root / "error", progress=False
            )
        self.assertEqual(result.predictions()[0]["status"], "method_failed")
        self.assertIn("\\ud800", result.predictions()[0]["error"])

    def test_config_preflight_does_not_prepare_data(self):
        occupied = self.root / "occupied"
        occupied.mkdir()
        for source, output in (
            ({"name": "whowhen", "sample_ids": ["demo-1", "demo-1"]}, "new"),
            ({"name": "whowhen"}, "occupied"),
        ):
            for resume in (False, True, "auto"):
                with (
                    self.subTest(source=source, resume=resume),
                    patch("easyattrib.data_preparation.prepare_dataset") as prepare,
                ):
                    with self.assertRaises((ValueError, FileExistsError)):
                        Experiment.from_config(
                            {
                                "dataset": source,
                                "method": "random",
                                "output": output,
                                "resume": resume,
                            },
                            base_dir=self.root,
                        )
                    prepare.assert_not_called()
