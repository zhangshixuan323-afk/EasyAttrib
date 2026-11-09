import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from easyattrib import Experiment, AllAtOnce, ScriptedModel, demo_dataset, create_method_template
from easyattrib.storage import append_jsonl, digest, run_lock


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def config(self):
        (self.root / "data.json").write_text(
            json.dumps(
                {
                    "question": "Q",
                    "history": [{"name": "A", "content": "act"}],
                    "mistake_agent": "A",
                    "mistake_step": 0,
                }
            ),
            encoding="utf-8",
        )
        (self.root / "prompt.txt").write_text("Instruction", encoding="utf-8")
        config = {
            "dataset": {"name": "whowhen", "path": "data.json", "limit": 1},
            "method": {"name": "all_at_once", "prompt_files": {"system": "prompt.txt"}},
            "model": {"backend": "mock"},
            "output": "runs/one",
        }
        (self.root / "config.json").write_text(json.dumps(config), encoding="utf-8")
        return self.root / "config.json"

    def test_config_auto_open_without_original_resources(self):
        path = self.config()
        experiment = Experiment.from_config(path)
        self.assertEqual(experiment.status()["state"], "not_started")
        states = []
        first = experiment.run(resume="auto", progress=states.append)
        self.assertIn("running", [s["state"] for s in states])
        self.assertEqual(states[-1]["state"], "completed")
        calls = (first.directory / "calls.jsonl").read_bytes()
        experiment.run(resume="auto", progress=False)
        for file in ("data.json", "prompt.txt", "config.json"):
            (self.root / file).unlink()
        opened = Experiment.open(first.directory)
        opened.resume(progress=False)
        self.assertEqual(calls, (first.directory / "calls.jsonl").read_bytes())
        self.assertEqual(opened.status()["successful_samples"], 1)

    def test_yaml_and_unknown_concurrency(self):
        import yaml

        source = self.config()
        config = json.loads(source.read_text())
        path = self.root / "config.yaml"
        path.write_text(yaml.safe_dump(config), encoding="utf-8")
        Experiment.from_config(path).run(progress=False)
        config["experiment"] = {"concurrency": 4}
        with self.assertRaisesRegex(ValueError, "experiment accepts"):
            Experiment.from_config(config, base_dir=self.root)

    def test_custom_method_and_frozen_prompt(self):
        config = json.loads(self.config().read_text())
        create_method_template(self.root / "method.py")
        config["method"] = {"entry": "./method.py:MyMethod", "parameters": {"offset": 0}}
        first = Experiment.from_config(config, base_dir=self.root).run(progress=False)
        Experiment.open(first.directory).resume(progress=False)
        self.assertEqual(Experiment.open(first.directory).status()["state"], "completed")
        with (self.root / "method.py").open("a") as f:
            f.write("\n# changed algorithm\n")
        with self.assertRaises(ValueError):
            Experiment.open(first.directory).resume(progress=False)

    def test_interrupted_call_replayed_across_new_process(self):
        path = self.config()
        experiment = Experiment.from_config(path)

        def stop(messages, **parameters):
            raise KeyboardInterrupt()

        with patch.object(experiment.model, "complete", side_effect=stop):
            with self.assertRaises(SystemExit) as stopped:
                experiment.run(progress=False)
            self.assertEqual(stopped.exception.code, 130)
        directory = experiment.output
        self.assertEqual(Experiment.open(directory).status()["state"], "needs_attention")
        Experiment.open(directory).resume(progress=False)
        self.assertEqual(Experiment.open(directory).status()["unconfirmed_requests"], 1)
        # Separate interpreter with no original data/config/prompt files.
        for filename in ("config.json", "data.json", "prompt.txt"):
            (self.root / filename).unlink()
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
        code = 'from easyattrib import Experiment; import sys; e=Experiment.open(sys.argv[1]); e.resume(retry_failed=True,replay_uncertain=True,progress=False); assert e.status()["state"]=="completed"'
        subprocess.run(
            [sys.executable, "-B", "-c", code, str(directory)],
            env=env,
            cwd=self.root,
            check=True,
            capture_output=True,
            text=True,
        )

    def test_ctrl_c_exits_without_traceback_or_running_caller_afterward(self):
        path = self.config()
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
        code = """
import signal
import sys
from unittest.mock import patch
from easyattrib import Experiment
experiment = Experiment.from_config(sys.argv[1])
def stop(*args, **kwargs):
    signal.raise_signal(signal.SIGINT)
with patch.object(experiment.model, 'complete', side_effect=stop):
    experiment.run(sys.argv[2], progress=sys.argv[3] == 'True')
print('CALLER_CONTINUED')
"""
        for progress in (True, False):
            with self.subTest(progress=progress):
                directory = self.root / f"interrupt-{progress}"
                process = subprocess.run(
                    [sys.executable, "-B", "-c", code, str(path), str(directory), str(progress)],
                    env=env,
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(process.returncode, 130, process.stdout + process.stderr)
                self.assertEqual(process.stderr, "")
                self.assertNotIn("Traceback", process.stdout)
                self.assertNotIn("KeyboardInterrupt", process.stdout)
                self.assertNotIn("CALLER_CONTINUED", process.stdout)
                self.assertEqual("Experiment interrupted." in process.stdout, progress)
                if progress:
                    self.assertIn("Unconfirmed requests: 1", process.stdout)
                    self.assertIn("replay_uncertain=True", process.stdout)
                state = Experiment.open(directory).status(display=False)
                self.assertEqual(state["state"], "needs_attention")
                self.assertEqual(state["recorded_samples"], 0)
                self.assertEqual(state["failed_samples"], 0)
                self.assertEqual(state["unconfirmed_requests"], 1)
                with run_lock(directory):
                    pass  # The interrupted process released the lock.

    def test_non_interrupt_error_still_propagates(self):
        experiment = Experiment.from_config(self.config())
        with patch.object(experiment, "_run", side_effect=RuntimeError("storage failure")):
            with self.assertRaisesRegex(RuntimeError, "storage failure"):
                experiment.run(progress=False)

    def test_read_only_status_handles_partial_tail_and_lock(self):
        experiment = Experiment.from_config(self.config())
        result = experiment.run(progress=False)
        path = result.directory / "calls.jsonl"
        with path.open("ab") as f:
            f.write(b'{"partial":')
        before = path.read_bytes()
        with run_lock(result.directory):
            state = Experiment.open(result.directory).status()
            self.assertEqual(state["state"], "running")
        self.assertTrue(state["partial_record"])
        self.assertEqual(Experiment.open(result.directory).status()["state"], "needs_attention")
        self.assertEqual(before, path.read_bytes())

    def test_auto_does_not_overwrite_or_mix_changed_settings(self):
        path = self.config()
        experiment = Experiment.from_config(path)
        experiment.run(progress=False)
        (self.root / "prompt.txt").write_text("Changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            Experiment.from_config(path).run(resume="auto", progress=False)
        other = self.root / "occupied"
        other.mkdir()
        with self.assertRaises(FileExistsError):
            Experiment(demo_dataset()).run(other, resume="auto", progress=False)
