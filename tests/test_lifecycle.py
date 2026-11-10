import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from easyattrib import (
    Experiment,
    create_method_template,
    demo_dataset,
)
from easyattrib.storage import run_lock


class LifecycleTests(unittest.TestCase):
    """Verify lifecycle behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def config(self):
        """Build the experiment configuration used by the lifecycle tests."""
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
        """Verify config auto open without original resources."""
        path = self.config()
        experiment = Experiment.from_config(path)
        assert experiment.status()["state"] == "not_started"
        states = []
        first = experiment.run(resume="auto", progress=states.append)
        assert "running" in [s["state"] for s in states]
        assert states[-1]["state"] == "completed"
        calls = (first.directory / "calls.jsonl").read_bytes()
        experiment.run(resume="auto", progress=False)
        for file in ("data.json", "prompt.txt", "config.json"):
            (self.root / file).unlink()
        opened = Experiment.open(first.directory)
        opened.resume(progress=False)
        assert calls == (first.directory / "calls.jsonl").read_bytes()
        assert opened.status()["successful_samples"] == 1

    def test_yaml_and_unknown_concurrency(self):
        """Verify yaml and unknown concurrency."""
        import yaml

        source = self.config()
        config = json.loads(source.read_text())
        path = self.root / "config.yaml"
        path.write_text(yaml.safe_dump(config), encoding="utf-8")
        Experiment.from_config(path).run(progress=False)
        config["experiment"] = {"concurrency": 4}
        with pytest.raises(ValueError, match="experiment accepts"):
            Experiment.from_config(config, base_dir=self.root)

    def test_custom_method_and_frozen_prompt(self):
        """Verify custom method and frozen prompt."""
        config = json.loads(self.config().read_text())
        create_method_template(self.root / "method.py")
        config["method"] = {
            "entry": "./method.py:MyMethod",
            "parameters": {"offset": 0},
        }
        first = Experiment.from_config(config, base_dir=self.root).run(progress=False)
        Experiment.open(first.directory).resume(progress=False)
        assert Experiment.open(first.directory).status()["state"] == "completed"
        with (self.root / "method.py").open("a") as f:
            f.write("\n# changed algorithm\n")
        with pytest.raises(
            ValueError, match="Configuration, code, dataset, or model changed"
        ):
            Experiment.open(first.directory).resume(progress=False)

    def test_interrupted_call_replayed_across_new_process(self):
        """Verify interrupted call replayed across new process."""
        path = self.config()
        experiment = Experiment.from_config(path)

        def stop(messages, **parameters):
            raise KeyboardInterrupt()

        with patch.object(experiment.model, "complete", side_effect=stop):
            with pytest.raises(SystemExit) as stopped:
                experiment.run(progress=False)
            assert stopped.value.code == 130
        directory = experiment.output
        assert Experiment.open(directory).status()["state"] == "needs_attention"
        Experiment.open(directory).resume(progress=False)
        assert Experiment.open(directory).status()["unconfirmed_requests"] == 1
        # Separate interpreter with no original data/config/prompt files.
        for filename in ("config.json", "data.json", "prompt.txt"):
            (self.root / filename).unlink()
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
        code = (
            "from easyattrib import Experiment; import sys; "
            "e=Experiment.open(sys.argv[1]); e.resume(retry_failed=True,"
            "replay_uncertain=True,progress=False); assert "
            'e.status()["state"]=="completed"'
        )
        subprocess.run(
            [sys.executable, "-B", "-c", code, str(directory)],
            env=env,
            cwd=self.root,
            check=True,
            capture_output=True,
            text=True,
        )

    def test_ctrl_c_exits_without_traceback_or_running_caller_afterward(self):
        """Verify ctrl c exits without traceback or running caller afterward."""
        path = self.config()
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
        code = (
            "\nimport signal\nimport sys\nfrom unittest.mock import patch\nfrom "
            "easyattrib import Experiment\nexperiment = "
            "Experiment.from_config(sys.argv[1])\ndef stop(*args, **kwargs):\n   "
            " signal.raise_signal(signal.SIGINT)\nwith "
            "patch.object(experiment.model, 'complete', side_effect=stop):\n    "
            "experiment.run(sys.argv[2], progress=sys.argv[3] == 'True')\n"
            "print('CALLER_CONTINUED')\n"
        )
        for progress in (True, False):
            with self.subTest(progress=progress):
                directory = self.root / f"interrupt-{progress}"
                process = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-c",
                        code,
                        str(path),
                        str(directory),
                        str(progress),
                    ],
                    env=env,
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                assert process.returncode == 130, process.stdout + process.stderr
                assert process.stderr == ""
                assert "Traceback" not in process.stdout
                assert "KeyboardInterrupt" not in process.stdout
                assert "CALLER_CONTINUED" not in process.stdout
                assert ("Experiment interrupted." in process.stdout) == progress
                if progress:
                    assert "Unconfirmed requests: 1" in process.stdout
                    assert "replay_uncertain=True" in process.stdout
                state = Experiment.open(directory).status(display=False)
                assert state["state"] == "needs_attention"
                assert state["recorded_samples"] == 0
                assert state["failed_samples"] == 0
                assert state["unconfirmed_requests"] == 1
                with run_lock(directory):
                    pass  # The interrupted process released the lock.

    def test_non_interrupt_error_still_propagates(self):
        """Verify non interrupt error still propagates."""
        experiment = Experiment.from_config(self.config())
        with (
            patch.object(
                experiment, "_run", side_effect=RuntimeError("storage failure")
            ),
            pytest.raises(RuntimeError, match="storage failure"),
        ):
            experiment.run(progress=False)

    def test_read_only_status_handles_partial_tail_and_lock(self):
        """Verify read only status handles partial tail and lock."""
        experiment = Experiment.from_config(self.config())
        result = experiment.run(progress=False)
        path = result.directory / "calls.jsonl"
        with path.open("ab") as f:
            f.write(b'{"partial":')
        before = path.read_bytes()
        with run_lock(result.directory):
            state = Experiment.open(result.directory).status()
            assert state["state"] == "running"
        assert state["partial_record"]
        assert Experiment.open(result.directory).status()["state"] == "needs_attention"
        assert before == path.read_bytes()

    def test_auto_does_not_overwrite_or_mix_changed_settings(self):
        """Verify auto does not overwrite or mix changed settings."""
        path = self.config()
        experiment = Experiment.from_config(path)
        experiment.run(progress=False)
        (self.root / "prompt.txt").write_text("Changed", encoding="utf-8")
        with pytest.raises(
            ValueError, match="Configuration, code, dataset, or model changed"
        ):
            Experiment.from_config(path).run(resume="auto", progress=False)
        other = self.root / "occupied"
        other.mkdir()
        with pytest.raises(FileExistsError):
            Experiment(demo_dataset()).run(other, resume="auto", progress=False)
