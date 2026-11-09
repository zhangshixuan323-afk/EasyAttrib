from pathlib import Path
import tempfile
import unittest
import yaml
from easyattrib import (
    list_options,
    create_project,
    configure_method,
    configure_experiment,
    AllAtOnce,
    SingleErrorTask,
    Experiment,
    demo_dataset,
)


class OptionsTests(unittest.TestCase):
    def test_defaults_choices_and_no_network(self):
        options = list_options(display=False)
        self.assertEqual(options["dataset"]["limit"]["default"], "full")
        self.assertNotIn("profile", options["task"])
        self.assertNotIn("on_error", options["dataset"])
        self.assertEqual(options["task"]["step_tolerance"]["default"], 0)
        for group in options.values():
            for field in group.values():
                self.assertNotIn("advanced", field)
        for name in options["method"]["name"]["choices"]:
            method = configure_method(name, base_dir=Path.cwd())
            self.assertTrue(callable(method.predict))
        self.assertEqual(options["model"]["thinking"]["choices"], ["auto", "enabled", "disabled"])
        options["dataset"]["name"]["choices"].clear()
        self.assertEqual(len(list_options("dataset", display=False)["name"]["choices"]), 3)

    def test_method_options_and_errors(self):
        fields = list_options("method", method="echo", display=False)
        self.assertEqual(fields["parameters"]["fields"]["threshold"]["default"], 0.3)
        self.assertIn("agent_system", fields["prompts"]["slots"])
        with self.assertRaises(ValueError):
            list_options("wrong", display=False)
        with self.assertRaises(ValueError):
            list_options("dataset", method="echo", display=False)

    def test_simple_template_and_unnamed_prompt_change(self):
        with tempfile.TemporaryDirectory() as folder:
            root = create_project(Path(folder) / "project")
            base = yaml.safe_load((root / "baseline.yaml").read_text())
            changed = yaml.safe_load((root / "modified.yaml").read_text())
            self.assertNotIn("profile", base["task"])
            self.assertEqual(base["task"]["step_tolerance"], 0)
            self.assertNotIn("variant", changed["method"])
            variant = configure_method(changed["method"], base_dir=root)
            self.assertEqual(variant.prompt_templates(), AllAtOnce().prompt_templates())
            self.assertEqual(variant.name, "all_at_once-variant")

    def test_removed_fields_rejected_and_historical_task_readable(self):
        config = {"dataset": {"name": "whowhen", "limit": 1}, "method": "random", "output": "r"}
        with self.assertRaisesRegex(ValueError, "on_error has been removed"):
            configure_experiment(
                {**config, "dataset": {**config["dataset"], "on_error": "raise"}}, base_dir="."
            )
        with self.assertRaisesRegex(ValueError, "profile has been removed"):
            configure_experiment({**config, "task": {"profile": "unified"}}, base_dir=".")
        task = SingleErrorTask.from_record({"profile": "paper-reproduction", "step_tolerance": 3})
        self.assertEqual(task.step_tolerance, 3)

    def test_custom_tolerance_is_in_report(self):
        with tempfile.TemporaryDirectory() as folder:
            result = Experiment(demo_dataset(), task=SingleErrorTask(step_tolerance=2)).run(
                Path(folder) / "run", progress=False
            )
            row = result.table()[0]
            self.assertEqual(row["step_tolerance"], 2)
            self.assertIn("step_within_k_accuracy", row)
            self.assertIn("step_within_k_accuracy", (result.directory / "report.csv").read_text())
