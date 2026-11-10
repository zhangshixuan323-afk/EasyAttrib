import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from easyattrib import Experiment, MockModel, configure_experiment, run_config
from easyattrib.models import ModelError


class ConfigurationTests(unittest.TestCase):
    """Verify configuration behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        (self.root / "configs").mkdir()
        (self.root / "data/one.json").write_text(
            json.dumps(
                {
                    "question": "Q",
                    "history": [{"name": "A", "role": "assistant", "content": "x"}],
                    "mistake_agent": "A",
                    "mistake_step": 0,
                }
            ),
            encoding="utf-8",
        )
        self.config = {
            "dataset": {"name": "whowhen", "path": "../data", "limit": 1},
            "method": "random",
            "output": "../runs/one",
        }
        self.path = self.root / "configs/experiment.json"
        self.save()

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def save(self):
        """Write the current experiment configuration to the test file."""
        self.path.write_text(json.dumps(self.config), encoding="utf-8")

    def test_file_and_mapping_share_resolution_and_execution(self):
        """Verify file and mapping share resolution and execution."""
        first = configure_experiment(self.path)
        second = configure_experiment(self.config, base_dir=self.path.parent)
        assert first.output == second.output
        assert first.experiment.dataset.version == second.experiment.dataset.version
        r = first.run()
        assert r.table()[0]["joint_accuracy"] == 1
        self.config["resume"] = True
        self.save()
        again = run_config(self.path)
        assert len(again.predictions()) == 1

    def test_requires_explicit_model_and_mock(self):
        """Verify requires explicit model and mock."""
        self.config["method"] = "a2p"
        with pytest.raises(ValueError, match="model configuration is required"):
            configure_experiment(self.config, base_dir=self.path.parent)
        self.config["model"] = {"backend": "mock"}
        before = json.dumps(self.config)
        assert (
            run_config(self.config, base_dir=self.path.parent).predictions()[0][
                "status"
            ]
            == "ok"
        )
        assert before == json.dumps(self.config)

    def test_flags_and_unknown_keys_rejected(self):
        """Verify flags and unknown keys rejected."""
        for overrides in [{"resume": "false"}, {"resuem": True}]:
            with pytest.raises(
                ValueError, match=r"Resume options|Unknown configuration fields"
            ):
                configure_experiment(
                    {**self.config, **overrides}, base_dir=self.path.parent
                )
        with pytest.raises(ValueError, match="Mapping configuration requires base_dir"):
            configure_experiment(self.config)

    def test_subset_options_do_not_silently_override(self):
        """Verify subset options do not silently override."""
        for overrides, message in [
            ({"limit": 0}, "dataset.limit must be a positive integer"),
            ({"limit": True}, "dataset.limit must be a positive integer"),
            ({"sample_ids": ["one/0"]}, "Use sample_ids or limit, not both"),
        ]:
            config = {**self.config, "dataset": {**self.config["dataset"], **overrides}}
            with pytest.raises(ValueError, match=message):
                configure_experiment(config, base_dir=self.path.parent)

    def test_changed_config_rejected_on_resume(self):
        """Verify changed config rejected on resume."""
        run_config(self.path)
        self.config.update(resume=True, experiment={"seed": 99})
        self.save()
        with pytest.raises(
            ValueError, match="Configuration, code, dataset, or model changed"
        ):
            run_config(self.path)

    def test_all_entry_points_honor_configured_recovery_flags(self):
        """Verify all entry points honor configured recovery flags."""
        entries = [
            lambda c: Experiment.from_config(c, base_dir=self.path.parent).run(
                progress=False
            ),
            lambda c: configure_experiment(c, base_dir=self.path.parent).run(),
            lambda c: run_config(c, base_dir=self.path.parent),
        ]
        for index, run in enumerate(entries):
            with self.subTest(entry=index):
                config = {
                    **self.config,
                    "output": f"../runs/entry-{index}",
                    "method": "all_at_once",
                    "model": {"backend": "mock"},
                    "experiment": {"retries": 0},
                    "resume": "auto",
                    "retry_failed": True,
                    "replay_uncertain": True,
                }
                with patch.object(
                    MockModel,
                    "complete",
                    side_effect=ModelError("timeout", uncertain=True),
                ):
                    assert run(config).predictions()[0]["status"] == "uncertain"
                assert run(config).predictions()[0]["status"] == "ok"
                assert run(config).usage()["api_attempts"] == 2

    def test_explicit_false_overrides_config_defaults(self):
        """Verify explicit false overrides config defaults."""
        config = {
            **self.config,
            "method": "all_at_once",
            "model": {"backend": "mock"},
            "experiment": {"retries": 0},
            "resume": "auto",
            "retry_failed": True,
            "replay_uncertain": True,
        }
        experiment = Experiment.from_config(config, base_dir=self.path.parent)
        with patch.object(
            MockModel, "complete", side_effect=ModelError("timeout", uncertain=True)
        ):
            experiment.run(progress=False)
        with pytest.raises(FileExistsError):
            experiment.run(resume=False, progress=False)
        with patch.object(MockModel, "complete") as request:
            experiment.run(retry_failed=False, progress=False)
            experiment.run(replay_uncertain=False, progress=False)
            request.assert_not_called()
        assert experiment.resume(progress=False).predictions()[0]["status"] == "ok"

    def test_compatibility_job_still_allows_mutable_flags(self):
        """Verify compatibility job still allows mutable flags."""
        job = configure_experiment(self.path)
        job.run()
        job.resume = True
        assert len(job.run().predictions()) == 1
