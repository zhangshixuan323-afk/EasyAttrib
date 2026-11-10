"""Regression coverage for public entry points and persisted run semantics."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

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
from easyattrib.storage import run_lock


class ExampleMethod:
    """Return controllable predictions for contract validation tests."""

    name = "contract-probe"
    version = "1"

    def __init__(self, details=None, actor="Solver", reason=""):
        """Store the controllable prediction fields used by contract tests."""
        self.reason = reason
        self.details = details or {}
        self.actor = actor

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {}

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        return Prediction(self.actor, "e20", reason=self.reason, details=self.details)


class ContractTests(unittest.TestCase):
    """Verify contract behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = demo_dataset()

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def test_custom_scorer_rejected_and_builtin_round_trip(self):
        """Verify custom scorer rejected and builtin round trip."""

        class CustomTask(SingleErrorTask):
            def score(self, *args, **kwargs):
                return {}

        with pytest.raises(ValueError, match="built-in SingleErrorTask"):
            Experiment(self.data, task=CustomTask())
        result = Experiment(self.data).run(self.root / "run", progress=False)
        metrics = result.rescore()
        assert metrics == Results(result.directory).rescore()
        assert (
            metrics
            == Experiment.open(result.directory).resume(progress=False).rescore()
        )

    def test_explicit_model_and_method_metadata(self):
        """Verify explicit model and method metadata."""
        with pytest.raises(ValueError, match="model is required"):
            Experiment(self.data, "a2p")

        class MissingMetadata:
            def predict(self, case, ctx):
                return Prediction("Solver", "e20")

        with pytest.raises(ValueError, match="name"):
            Experiment(self.data, MissingMetadata(), MockModel())
        assert not validate_method(MissingMetadata()).ok

    def test_invalid_options_fail_before_data_preparation(self):
        """Verify invalid options fail before data preparation."""
        config = {
            "dataset": {"name": "whowhen"},
            "method": "random",
            "experiment": {"repeats": 0},
            "output": "run",
        }
        with patch("easyattrib.data_preparation.prepare_dataset") as prepare:
            with pytest.raises(ValueError, match="repeats positive"):
                Experiment.from_config(config, base_dir=self.root)
            prepare.assert_not_called()
        assert not (self.root / "run").exists()

    def test_boolean_and_reachable_gold(self):
        """Verify boolean and reachable gold."""
        with pytest.raises(ValueError, match="reveal_answer must be a boolean"):
            SingleErrorTask(reveal_answer="false")
        with pytest.raises(ValueError, match="Invalid label mapping"):
            Dataset("x", "1", self.data.cases, {"demo-1": Label("Ghost", "e20")})
        # Agent and event are deliberately independent axes.
        Dataset("x", "1", self.data.cases, {"demo-1": Label("Planner", "e20")})
        from dataclasses import replace

        case = self.data.cases[0]
        events = tuple(
            replace(e, attributable=False) if e.id == "e20" else e for e in case.events
        )
        with pytest.raises(ValueError, match="Invalid label mapping"):
            Dataset("x", "1", (replace(case, events=events),), self.data.labels)

    def test_invalid_output_recorded_and_next_sample_continues(self):
        """Verify invalid output recorded and next sample continues."""
        from dataclasses import replace

        data = Dataset(
            "two",
            "1",
            (self.data.cases[0], replace(self.data.cases[0], id="second")),
            {
                "demo-1": self.data.labels["demo-1"],
                "second": self.data.labels["demo-1"],
            },
        )
        for index, details in enumerate(
            ({"x": {1, 2}}, {"x": float("nan")}, {"x": float("inf")})
        ):
            method = ExampleMethod(details)
            assert not validate_method(method, data).ok
            result = Experiment(data, method, MockModel()).run(
                self.root / str(index), progress=False
            )
            rows = result.predictions()
            assert len(rows) == 2
            assert all(row["status"] == "method_failed" for row in rows)
            assert all(row["prediction"] is None for row in rows)

    def test_aliases_share_validation_and_execution(self):
        """Verify aliases share validation and execution."""
        data = Dataset(
            "aliases",
            "1",
            self.data.cases,
            self.data.labels,
            actor_aliases={"Alias": "Solver"},
        )
        method = ExampleMethod(actor="Alias")
        assert validate_method(method, data).ok
        assert validate_method(method, data.cases, actor_aliases=data.actor_aliases).ok
        result = Experiment(data, method, MockModel()).run(
            self.root / "alias", progress=False
        )
        assert result.table()[0]["joint_accuracy"] == 1

    def test_rescore_rejects_active_writer(self):
        """Verify rescore rejects active writer."""
        result = Experiment(self.data).run(self.root / "locked", progress=False)
        before = (result.directory / "metrics.json").read_bytes()
        with run_lock(result.directory), pytest.raises(RuntimeError, match="writing"):
            result.rescore()
        assert before == (result.directory / "metrics.json").read_bytes()

    def test_storage_encoding_errors_are_sample_failures(self):
        """Verify storage encoding errors are sample failures."""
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
            assert not validate_method(method, data).ok

            def predict(case, ctx, method=method):
                return (
                    Prediction("Solver", "e20")
                    if case.id == "next"
                    else Prediction(
                        "Solver", "e20", reason=method.reason, details=method.details
                    )
                )

            with patch.object(method, "predict", side_effect=predict):
                result = Experiment(data, method, MockModel()).run(
                    self.root / name, progress=False
                )
            assert [r["status"] for r in result.predictions()] == [
                "method_failed",
                "ok",
            ]
            assert result.predictions()[0]["prediction"] is None
            assert result.rescore()["repeats"][0]["joint_accuracy"] == 0.5

    def test_storage_io_error_still_aborts_run(self):
        """Verify storage io error still aborts run."""
        with (
            patch(
                "easyattrib.experiment.append_jsonl", side_effect=OSError("disk full")
            ),
            pytest.raises(OSError, match="disk full"),
        ):
            Experiment(self.data).run(self.root / "disk", progress=False)

    def test_bad_exception_text_is_stored_safely(self):
        """Verify bad exception text is stored safely."""
        method = ExampleMethod()
        with patch.object(method, "predict", side_effect=ValueError(chr(0xD800))):
            result = Experiment(self.data, method, MockModel()).run(
                self.root / "error", progress=False
            )
        assert result.predictions()[0]["status"] == "method_failed"
        assert "\\ud800" in result.predictions()[0]["error"]

    def test_config_preflight_does_not_prepare_data(self):
        """Verify config preflight does not prepare data."""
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
                    with pytest.raises((ValueError, FileExistsError)):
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
