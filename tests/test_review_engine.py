"""Run reconstruction, identity, scale and diagnostics regressions."""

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
    Prediction,
    demo_dataset,
    load_method,
)
from easyattrib.experiment import implementation_identity
from easyattrib.storage import read_jsonl


class CallingMethod:
    """Exercise the call ledger with a deterministic model request."""

    name = "calling"
    version = "1"

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {}

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        ctx.chat([{"role": "user", "content": "Solver: example"}])
        return Prediction("Solver", "e20")


class BrokenMethod(CallingMethod):
    """Raise an error to exercise sanitized failure tracebacks."""

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        _local_secret = "do-not-save-local-values"
        raise ValueError("method broke")


class EngineTests(unittest.TestCase):
    """Verify engine behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def test_standalone_identity_and_explicit_helpers(self):
        """Verify standalone identity and explicit helpers."""
        source = self.root / "algorithm.py"
        helper = self.root / "helper.py"
        helper.write_text("setting = 1")
        source.write_text(
            "from pathlib import Path\nfrom easyattrib import Prediction\n"
            "class Method:\n name='probe'\n version='1'\n def "
            "configuration(self): return {}\n def predict(self,c,ctx): "
            "return Prediction('Solver','e20')\n def source_files(self): "
            "return [Path(__file__).with_name('helper.py')]\n"
        )
        method = load_method(str(source) + ":Method")
        before = implementation_identity(method)
        (self.root / "plot.py").write_text("unrelated = True")
        assert before == implementation_identity(method)
        helper.write_text("setting = 2")
        assert before != implementation_identity(method)

    def test_ledger_loaded_once_and_resume_replays(self):
        """Verify ledger loaded once and resume replays."""
        original = demo_dataset()
        for count in (20, 40):
            cases = tuple(replace(original.cases[0], id=str(i)) for i in range(count))
            dataset = Dataset(
                "scale", "1", cases, {c.id: original.labels["demo-1"] for c in cases}
            )
            with patch("easyattrib.calls.read_jsonl", wraps=read_jsonl) as reads:
                result = Experiment(dataset, CallingMethod(), MockModel()).run(
                    self.root / str(count), progress=lambda state: None
                )
            assert reads.call_count == 1
            assert result.usage()["completed_responses"] == count
            with patch.object(
                MockModel, "complete", side_effect=AssertionError("replayed call")
            ):
                Experiment.open(result.directory).resume(
                    method=CallingMethod(), progress=False
                )
            assert result.rescore()["repeats"][0]["joint_accuracy"] == 1

    def test_traceback_contains_location_without_locals(self):
        """Verify traceback contains location without locals."""
        result = Experiment(demo_dataset(), BrokenMethod(), MockModel()).run(
            self.root / "broken", progress=False
        )
        row = result.predictions()[0]
        assert "test_review_engine.py" in row["traceback"]
        assert "method broke" in row["traceback"]
        assert "do-not-save-local-values" not in row["traceback"]

    def test_imported_helper_changes_reject_resume_but_unrelated_files_do_not(self):
        """Verify imported helper changes reject resume but unrelated files do not."""
        import sys
        from unittest.mock import patch

        helper = self.root / "review_local_helper.py"
        nested = self.root / "review_nested_helper.py"
        nested.write_text("ACTOR = 'Solver'\n")
        helper.write_text("from review_nested_helper import ACTOR\n")
        source = self.root / "algorithm.py"
        source.write_text(
            "from review_local_helper import ACTOR\nfrom easyattrib import "
            "Prediction\nclass Method:\n name='dependency'\n version='1'\n "
            "def configuration(self): return {}\n def predict(self, c, ctx): "
            "return Prediction(ACTOR, 'e20')\n"
        )
        try:
            with patch.object(sys, "path", [str(self.root), *sys.path]):
                method = load_method(str(source) + ":Method")
                result = Experiment(demo_dataset(), method, MockModel()).run(
                    self.root / "run", progress=False
                )
                (self.root / "unrelated_plot.py").write_text("plot = True")
                Experiment.open(result.directory).resume(method=method, progress=False)
                nested.write_text("ACTOR = 'Planner'\n")
                with pytest.raises(ValueError, match="changed"):
                    Experiment.open(result.directory).resume(
                        method=method, progress=False
                    )
        finally:
            sys.modules.pop("review_local_helper", None)
            sys.modules.pop("review_nested_helper", None)

    def test_unresolved_dynamic_import_requires_explicit_sources(self):
        """Verify unresolved dynamic import requires explicit sources."""
        source = self.root / "dynamic.py"
        source.write_text(
            "import importlib\nclass Method:\n name='dynamic'\n version='1'\n"
            " def configuration(self): return {}\n def predict(self,c,ctx): "
            "return importlib.import_module(c.id).predict(c,ctx)\n"
        )
        method = load_method(str(source) + ":Method")
        with pytest.raises(ValueError, match="source_files"):
            implementation_identity(method)
