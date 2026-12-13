import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

from easyattrib import Experiment, prepare_dataset
from easyattrib.data_preparation import _download


class DataPreparationTests(unittest.TestCase):
    """Verify data preparation behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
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
            "files": {
                f"Who&When/Algorithm-Generated/{i}.json": self.sha for i in range(5)
            },
        }
        self.config = {
            "dataset": {"name": "whowhen", "limit": 5, "cache_dir": "cache"},
            "method": "all_at_once",
            "model": {"backend": "mock"},
            "output": "runs/one",
        }

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def test_selected_count_cache_and_checksum(self):
        """Verify selected count cache and checksum."""
        with (
            patch("easyattrib.data_preparation._catalog", return_value=self.catalog),
            patch(
                "easyattrib.data_preparation.urlopen",
                side_effect=lambda *a, **k: io.BytesIO(self.body),
            ) as _request,
        ):
            first = prepare_dataset("whowhen", limit=2, cache_dir=self.root / "cache")
            second = prepare_dataset("whowhen", limit=2, cache_dir=self.root / "cache")
            assert _request.call_count == 2
            assert len(first.cases) == 2
            assert first.version == second.version
            with pytest.raises(
                ValueError, match="Requested 6 samples; only 5 available"
            ):
                prepare_dataset("whowhen", limit=6, cache_dir=self.root / "cache")

    def test_bad_download_is_not_cached(self):
        """Verify bad download is not cached."""
        destination = self.root / "bad.json"
        with (
            patch(
                "easyattrib.data_preparation.urlopen", return_value=io.BytesIO(b"bad")
            ),
            pytest.raises(ValueError, match="Downloaded data checksum mismatch"),
        ):
            _download("https://example.test/a", destination, self.sha)
        assert not destination.exists()
        assert list(self.root.glob("*.part")) == []

    def test_archive_download_and_test_only_selection(self):
        """Verify archive download and test only selection."""
        tracer_body = json.dumps(
            {
                "question": "Q",
                "history": [{"name": "A", "step": 0, "content": "action"}],
                "mistake_agent": "A",
                "mistake_step": 0,
            }
        ).encode()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("train/one.json", tracer_body)
            z.writestr("test/one.json", tracer_body)
        data = buf.getvalue()
        asset = {
            "revision": "test",
            "filename": "data.zip",
            "url": "https://example.test/a.zip",
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        with (
            patch.dict("easyattrib.data_preparation.ARCHIVES", {"tracertraj": asset}),
            patch(
                "easyattrib.data_preparation.urlopen", return_value=io.BytesIO(data)
            ) as _request,
        ):
            dataset = prepare_dataset(
                "tracertraj", limit=1, cache_dir=self.root / "cache"
            )
        assert len(dataset.cases) == 1
        assert dataset.cases[0].id.startswith("test/")

    def test_same_config_resumes_at_forty_percent_without_download(self):
        """Verify same config resumes at forty percent without download."""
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
            with pytest.raises(SystemExit) as interrupted_exit:
                first.run(resume="auto", progress=stop_after_two)
            assert interrupted_exit.value.code == 130
        state = first.status()
        assert state["progress_percent"] == 40
        assert state["state"] == "interrupted"
        states = []
        with patch(
            "easyattrib.data_preparation.prepare_dataset",
            side_effect=AssertionError("No re-prepare"),
        ):
            second = Experiment.from_config(self.config, base_dir=self.root)
            result = second.run(resume="auto", progress=states.append)
        assert states[0]["progress_percent"] == 40
        assert states[-1]["progress_percent"] == 100
        assert result.usage()["api_attempts"] == 5
        assert len(result.predictions()) == 5
        assert second.status()["state"] == "completed"
        Experiment.open(second.output).resume(progress=False)

    def test_changed_selection_refused(self):
        """Verify changed selection refused."""
        with (
            patch("easyattrib.data_preparation._catalog", return_value=self.catalog),
            patch(
                "easyattrib.data_preparation.urlopen",
                side_effect=lambda *a, **k: io.BytesIO(self.body),
            ),
        ):
            Experiment.from_config(self.config, base_dir=self.root).run(progress=False)
        self.config["dataset"]["limit"] = 1
        with pytest.raises(ValueError, match="selection changed"):
            Experiment.from_config(self.config, base_dir=self.root)

    def test_traceelephant_preparation_and_exact_count(self):
        """Verify traceelephant preparation and exact count."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(
                "data/x/trace_metadata.json",
                json.dumps(
                    {"task_instruction": "Q", "mistake_agent": "A", "mistake_step": 7}
                ),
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
            patch.dict(
                "easyattrib.data_preparation.ARCHIVES", {"traceelephant": asset}
            ),
            patch(
                "easyattrib.data_preparation.urlopen",
                side_effect=lambda *a, **k: io.BytesIO(body),
            ),
        ):
            data = prepare_dataset(
                "traceelephant", limit=1, cache_dir=self.root / "cache"
            )
            assert data.cases[0].events[0].id == "7"
            with pytest.raises(ValueError, match="only 1"):
                prepare_dataset("traceelephant", limit=2, cache_dir=self.root / "cache")
