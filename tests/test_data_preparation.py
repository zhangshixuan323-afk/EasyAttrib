import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from easyattrib import Experiment, prepare_dataset
from easyattrib.data_preparation import _download


class DataPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        row = {
            "question": "Q",
            "history": [{"name": "A", "content": "action"}],
            "mistake_agent": "A",
            "mistake_step": 0,
        }
        self.body = json.dumps(row).encode()
        self.sha = hashlib.sha256(self.body).hexdigest()
        self.catalog = {
            "revision": "test-revision",
            "files": {f"Who&When/Algorithm-Generated/{i}.json": self.sha for i in range(5)},
        }
        self.config = {
            "dataset": {"name": "whowhen", "limit": 5, "cache_dir": "cache"},
            "method": "all_at_once",
            "model": {"backend": "mock"},
            "output": "runs/one",
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_selected_count_cache_and_checksum(self):
        with (
            patch("easyattrib.data_preparation._catalog", return_value=self.catalog),
            patch(
                "easyattrib.data_preparation.urlopen",
                side_effect=lambda *a, **k: io.BytesIO(self.body),
            ) as request,
        ):
            first = prepare_dataset("whowhen", limit=2, cache_dir=self.root / "cache")
            second = prepare_dataset("whowhen", limit=2, cache_dir=self.root / "cache")
            self.assertEqual(request.call_count, 2)
            self.assertEqual(len(first.cases), 2)
            self.assertEqual(first.version, second.version)
            with self.assertRaises(ValueError):
                prepare_dataset("whowhen", limit=6, cache_dir=self.root / "cache")

    def test_bad_download_is_not_cached(self):
        destination = self.root / "bad.json"
        with patch("easyattrib.data_preparation.urlopen", return_value=io.BytesIO(b"bad")):
            with self.assertRaises(ValueError):
                _download("https://example.test/a", destination, self.sha)
        self.assertFalse(destination.exists())
        self.assertEqual(list(self.root.glob("*.part")), [])

    def test_archive_download_and_test_only_selection(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("train/one.json", self.body)
            z.writestr("test/one.json", self.body)
        data = buf.getvalue()
        asset = {
            "revision": "test",
            "filename": "data.zip",
            "url": "https://example.test/a.zip",
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        with (
            patch.dict("easyattrib.data_preparation.ARCHIVES", {"tracertraj": asset}),
            patch("easyattrib.data_preparation.urlopen", return_value=io.BytesIO(data)) as request,
        ):
            dataset = prepare_dataset("tracertraj", limit=1, cache_dir=self.root / "cache")
        self.assertEqual(len(dataset.cases), 1)
        self.assertTrue(dataset.cases[0].id.startswith("test/"))

    def test_same_config_resumes_at_forty_percent_without_download(self):
        stopped = False

        def stop_after_two(state):
            nonlocal stopped
            if state["recorded_samples"] == 2 and not stopped:
                stopped = True
                raise KeyboardInterrupt()

        with (
            patch("easyattrib.data_preparation._catalog", return_value=self.catalog),
            patch(
                "easyattrib.data_preparation.urlopen",
                side_effect=lambda *a, **k: io.BytesIO(self.body),
            ),
        ):
            first = Experiment.from_config(self.config, base_dir=self.root)
            with self.assertRaises(SystemExit) as interrupted_exit:
                first.run(resume="auto", progress=stop_after_two)
            self.assertEqual(interrupted_exit.exception.code, 130)
        state = first.status()
        self.assertEqual(state["progress_percent"], 40)
        self.assertEqual(state["state"], "interrupted")
        states = []
        with patch(
            "easyattrib.data_preparation.prepare_dataset",
            side_effect=AssertionError("No re-prepare"),
        ):
            second = Experiment.from_config(self.config, base_dir=self.root)
            result = second.run(resume="auto", progress=states.append)
        self.assertEqual(states[0]["progress_percent"], 40)
        self.assertEqual(states[-1]["progress_percent"], 100)
        self.assertEqual(result.usage()["api_attempts"], 5)
        self.assertEqual(len(result.predictions()), 5)
        self.assertEqual(second.status()["state"], "completed")
        Experiment.open(second.output).resume(progress=False)

    def test_changed_selection_refused(self):
        with (
            patch("easyattrib.data_preparation._catalog", return_value=self.catalog),
            patch(
                "easyattrib.data_preparation.urlopen",
                side_effect=lambda *a, **k: io.BytesIO(self.body),
            ),
        ):
            Experiment.from_config(self.config, base_dir=self.root).run(progress=False)
        self.config["dataset"]["limit"] = 1
        with self.assertRaisesRegex(ValueError, "selection changed"):
            Experiment.from_config(self.config, base_dir=self.root)

    def test_traceelephant_preparation_and_exact_count(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(
                "data/x/trace_metadata.json",
                json.dumps({"task_instruction": "Q", "mistake_agent": "A", "mistake_step": 7}),
            )
            z.writestr(
                "data/x/step_records.json",
                json.dumps(
                    [
                        {
                            "step_id": 7,
                            "agent_name": "A",
                            "input": "input",
                            "output": "output",
                            "tool_logs": [],
                        }
                    ]
                ),
            )
        body = buf.getvalue()
        asset = {
            "revision": "test",
            "filename": "data.zip",
            "url": "https://example.test/data.zip",
            "sha256": hashlib.sha256(body).hexdigest(),
        }
        with (
            patch.dict("easyattrib.data_preparation.ARCHIVES", {"traceelephant": asset}),
            patch(
                "easyattrib.data_preparation.urlopen", side_effect=lambda *a, **k: io.BytesIO(body)
            ),
        ):
            data = prepare_dataset("traceelephant", limit=1, cache_dir=self.root / "cache")
            self.assertEqual(data.cases[0].events[0].id, "7")
            with self.assertRaisesRegex(ValueError, "only 1"):
                prepare_dataset("traceelephant", limit=2, cache_dir=self.root / "cache")
