import tempfile
import unittest
from pathlib import Path

import pytest
import yaml

from easyattrib import (
    AllAtOnce,
    Experiment,
    SingleErrorTask,
    configure_experiment,
    configure_method,
    create_project,
    demo_dataset,
    list_options,
)


class OptionsTests(unittest.TestCase):
    """Verify options behavior with isolated offline inputs."""

    def test_defaults_choices_and_no_network(self):
        """Verify defaults choices and no network."""
        options = list_options(display=False)
        assert options["dataset"]["limit"]["default"] == "full"
        assert "profile" not in options["task"]
        assert "on_error" not in options["dataset"]
        assert options["task"]["step_tolerance"]["default"] == 0
        for group in options.values():
            for field in group.values():
                assert "advanced" not in field
        for name in options["method"]["name"]["choices"]:
            method = configure_method(name, base_dir=Path.cwd())
            assert callable(method.predict)
        assert options["model"]["thinking"]["choices"] == [
            "auto",
            "enabled",
            "disabled",
        ]
        options["dataset"]["name"]["choices"].clear()
        assert len(list_options("dataset", display=False)["name"]["choices"]) == 3

    def test_method_options_and_errors(self):
        """Verify method options and errors."""
        fields = list_options("method", method="echo", display=False)
        assert fields["parameters"]["fields"]["threshold"]["default"] == 0.3
        assert "agent_system" in fields["prompts"]["slots"]
        with pytest.raises(ValueError, match="Unknown section"):
            list_options("wrong", display=False)
        with pytest.raises(ValueError, match="method= requires section"):
            list_options("dataset", method="echo", display=False)

    def test_simple_template_and_unnamed_prompt_change(self):
        """Verify simple template and unnamed prompt change."""
        with tempfile.TemporaryDirectory() as folder:
            root = create_project(Path(folder) / "project")
            base = yaml.safe_load((root / "baseline.yaml").read_text())
            changed = yaml.safe_load((root / "modified.yaml").read_text())
            assert "profile" not in base["task"]
            assert base["task"]["step_tolerance"] == 0
            assert "variant" not in changed["method"]
            variant = configure_method(changed["method"], base_dir=root)
            assert variant.prompt_templates() == AllAtOnce().prompt_templates()
            assert variant.name == "all_at_once-variant"

    def test_removed_fields_rejected_and_historical_task_readable(self):
        """Verify removed fields rejected and historical task readable."""
        config = {
            "dataset": {"name": "whowhen", "limit": 1},
            "method": "random",
            "output": "r",
        }
        with pytest.raises(ValueError, match="on_error has been removed"):
            configure_experiment(
                {**config, "dataset": {**config["dataset"], "on_error": "raise"}},
                base_dir=".",
            )
        with pytest.raises(ValueError, match="profile has been removed"):
            configure_experiment(
                {**config, "task": {"profile": "unified"}}, base_dir="."
            )
        task = SingleErrorTask.from_record(
            {"profile": "paper-reproduction", "step_tolerance": 3}
        )
        assert task.step_tolerance == 3

    def test_custom_tolerance_is_in_report(self):
        """Verify custom tolerance is in report."""
        with tempfile.TemporaryDirectory() as folder:
            result = Experiment(
                demo_dataset(), task=SingleErrorTask(step_tolerance=2)
            ).run(Path(folder) / "run", progress=False)
            row = result.table()[0]
            assert row["step_tolerance"] == 2
            assert "step_within_k_accuracy" in row
            assert (
                "step_within_k_accuracy"
                in (result.directory / "report.csv").read_text()
            )
