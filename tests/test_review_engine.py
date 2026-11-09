"""Run reconstruction, identity, scale and diagnostics regressions."""

from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from easyattrib import Dataset, Experiment, MockModel, Prediction, demo_dataset, load_method
from easyattrib.experiment import implementation_identity
from easyattrib.storage import read_jsonl


class CallingMethod:
    name = "calling"
    version = "1"

    def configuration(self):
        return {}

    def predict(self, case, ctx):
        ctx.chat([{"role": "user", "content": "Solver: example"}])
        return Prediction("Solver", "e20")


class BrokenMethod(CallingMethod):
    def predict(self, case, ctx):
        local_secret = "do-not-save-local-values"
        raise ValueError("method broke")


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_standalone_identity_and_explicit_helpers(self):
        source = self.root / "algorithm.py"
        helper = self.root / "helper.py"
        helper.write_text("setting = 1")
        source.write_text(
            "from pathlib import Path\nfrom easyattrib import Prediction\n"
            "class Method:\n name='probe'\n version='1'\n"
            " def configuration(self): return {}\n"
            " def predict(self,c,ctx): return Prediction('Solver','e20')\n"
            " def source_files(self): return [Path(__file__).with_name('helper.py')]\n"
        )
        method = load_method(str(source) + ":Method")
        before = implementation_identity(method)
        (self.root / "plot.py").write_text("unrelated = True")
        self.assertEqual(before, implementation_identity(method))
        helper.write_text("setting = 2")
        self.assertNotEqual(before, implementation_identity(method))

    def test_ledger_loaded_once_and_resume_replays(self):
        original = demo_dataset()
        for count in (20, 40):
            cases = tuple(replace(original.cases[0], id=str(i)) for i in range(count))
            dataset = Dataset("scale", "1", cases, {c.id: original.labels["demo-1"] for c in cases})
            with patch("easyattrib.calls.read_jsonl", wraps=read_jsonl) as reads:
                result = Experiment(dataset, CallingMethod(), MockModel()).run(
                    self.root / str(count), progress=lambda state: None
                )
            self.assertEqual(reads.call_count, 1)
            self.assertEqual(result.usage()["completed_responses"], count)
            with patch.object(MockModel, "complete", side_effect=AssertionError("replayed call")):
                Experiment.open(result.directory).resume(method=CallingMethod(), progress=False)
            self.assertEqual(result.rescore()["repeats"][0]["joint_accuracy"], 1)

    def test_traceback_contains_location_without_locals(self):
        result = Experiment(demo_dataset(), BrokenMethod(), MockModel()).run(
            self.root / "broken", progress=False
        )
        row = result.predictions()[0]
        self.assertIn("test_review_engine.py", row["traceback"])
        self.assertIn("method broke", row["traceback"])
        self.assertNotIn("do-not-save-local-values", row["traceback"])

    def test_imported_helper_changes_reject_resume_but_unrelated_files_do_not(self):
        import sys
        from unittest.mock import patch

        helper = self.root / "review_local_helper.py"
        nested = self.root / "review_nested_helper.py"
        nested.write_text("ACTOR = 'Solver'\n")
        helper.write_text("from review_nested_helper import ACTOR\n")
        source = self.root / "algorithm.py"
        source.write_text(
            "from review_local_helper import ACTOR\nfrom easyattrib import Prediction\n"
            "class Method:\n name='dependency'\n version='1'\n"
            " def configuration(self): return {}\n"
            " def predict(self, c, ctx): return Prediction(ACTOR, 'e20')\n"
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
                with self.assertRaisesRegex(ValueError, "changed"):
                    Experiment.open(result.directory).resume(method=method, progress=False)
        finally:
            sys.modules.pop("review_local_helper", None)
            sys.modules.pop("review_nested_helper", None)

    def test_unresolved_dynamic_import_requires_explicit_sources(self):
        source = self.root / "dynamic.py"
        source.write_text(
            "import importlib\nclass Method:\n name='dynamic'\n version='1'\n"
            " def configuration(self): return {}\n"
            " def predict(self,c,ctx): return importlib.import_module(c.id).predict(c,ctx)\n"
        )
        method = load_method(str(source) + ":Method")
        with self.assertRaisesRegex(ValueError, "source_files"):
            implementation_identity(method)
