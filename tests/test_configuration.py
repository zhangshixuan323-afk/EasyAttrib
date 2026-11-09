import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from easyattrib import Experiment, MockModel, configure_experiment, run_config
from easyattrib.models import ModelError


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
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
        self.temp.cleanup()

    def save(self):
        self.path.write_text(json.dumps(self.config), encoding="utf-8")

    def test_file_and_mapping_share_resolution_and_execution(self):
        first = configure_experiment(self.path)
        second = configure_experiment(self.config, base_dir=self.path.parent)
        self.assertEqual(first.output, second.output)
        self.assertEqual(first.experiment.dataset.version, second.experiment.dataset.version)
        r = first.run()
        self.assertEqual(r.table()[0]["joint_accuracy"], 1)
        self.config["resume"] = True
        self.save()
        again = run_config(self.path)
        self.assertEqual(len(again.predictions()), 1)

    def test_requires_explicit_model_and_mock(self):
        self.config["method"] = "a2p"
        with self.assertRaises(ValueError):
            configure_experiment(self.config, base_dir=self.path.parent)
        self.config["model"] = {"backend": "mock"}
        before = json.dumps(self.config)
        self.assertEqual(
            run_config(self.config, base_dir=self.path.parent).predictions()[0]["status"], "ok"
        )
        self.assertEqual(before, json.dumps(self.config))

    def test_flags_and_unknown_keys_rejected(self):
        for patch in [{"resume": "false"}, {"resuem": True}]:
            with self.assertRaises(ValueError):
                configure_experiment({**self.config, **patch}, base_dir=self.path.parent)
        with self.assertRaises(ValueError):
            configure_experiment(self.config)

    def test_subset_options_do_not_silently_override(self):
        for patch in [{"limit": 0}, {"limit": True}, {"sample_ids": ["one/0"]}]:
            config = {**self.config, "dataset": {**self.config["dataset"], **patch}}
            with self.assertRaises(ValueError):
                configure_experiment(config, base_dir=self.path.parent)

    def test_changed_config_rejected_on_resume(self):
        run_config(self.path)
        self.config.update(resume=True, experiment={"seed": 99})
        self.save()
        with self.assertRaises(ValueError):
            run_config(self.path)

    def test_all_entry_points_honor_configured_recovery_flags(self):
        entries = [
            lambda c: Experiment.from_config(c, base_dir=self.path.parent).run(progress=False),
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
                    MockModel, "complete", side_effect=ModelError("timeout", uncertain=True)
                ):
                    self.assertEqual(run(config).predictions()[0]["status"], "uncertain")
                self.assertEqual(run(config).predictions()[0]["status"], "ok")
                self.assertEqual(run(config).usage()["api_attempts"], 2)

    def test_explicit_false_overrides_config_defaults(self):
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
        with patch.object(MockModel, "complete", side_effect=ModelError("timeout", uncertain=True)):
            experiment.run(progress=False)
        with self.assertRaises(FileExistsError):
            experiment.run(resume=False, progress=False)
        with patch.object(MockModel, "complete") as request:
            experiment.run(retry_failed=False, progress=False)
            experiment.run(replay_uncertain=False, progress=False)
            request.assert_not_called()
        self.assertEqual(experiment.resume(progress=False).predictions()[0]["status"], "ok")

    def test_compatibility_job_still_allows_mutable_flags(self):
        job = configure_experiment(self.path)
        job.run()
        job.resume = True
        self.assertEqual(len(job.run().predictions()), 1)
