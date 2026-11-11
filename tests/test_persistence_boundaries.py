"""Cross-module persistence boundary regressions."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from easyattrib import Case, Event, Experiment, MockModel, demo_dataset
from easyattrib.calls import PersistenceError
from easyattrib.methods import AllAtOnce
from easyattrib.models import OpenAICompatibleModel
from easyattrib.results import export


class PersistenceBoundaryTests(unittest.TestCase):
    """Exercise persistence invariants through public operations."""

    def setUp(self):
        """Create an isolated working directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_call_write_failure_stops_repeats(self):
        """A completed response that cannot be saved must stop further billing."""
        from easyattrib.calls import append_jsonl

        def fail_completed(path, record):
            if record["state"] == "completed":
                raise OSError("disk full")
            append_jsonl(path, record)

        model = MockModel()
        with (
            patch("easyattrib.calls.append_jsonl", side_effect=fail_completed),
            patch.object(model, "complete", wraps=model.complete) as complete,
            pytest.raises(PersistenceError),
        ):
            Experiment(demo_dataset(), AllAtOnce(), model, repeats=2).run(
                self.root / "run"
            )
        assert complete.call_count == 1

    def test_redaction_includes_keys_and_tuples(self):
        """Nested JSON-compatible containers cannot retain active credentials."""
        model = OpenAICompatibleModel(
            model="test", base_url="https://example.test/v1", api_key="fake-secret"
        )
        assert model.redact({"fake-secret": ({"nested": "fake-secret"},)}) == {
            "[REDACTED]": ({"nested": "[REDACTED]"},)
        }

    def test_failed_export_preserves_destination(self):
        """Validation and replacement failures leave existing user files intact."""
        path = self.root / ("report.csv")
        path.write_text("original")
        with (
            patch("easyattrib.results.os.replace", side_effect=OSError("blocked")),
            pytest.raises((ValueError, OSError)),
        ):
            export([{"score": 1}], path)
        assert path.read_text() == "original"
        assert list(self.root.iterdir()) == [path]

    def test_case_rejects_non_string_ids(self):
        """Reject IDs that cannot round-trip through JSON label mappings."""
        with pytest.raises(ValueError, match="ID"):
            Case(1, (Event("e", "actor", "text"),))

    def test_unsupported_report_preserves_file(self):
        """Reject unsupported formats before touching the destination."""
        path = self.root / "notes.txt"
        path.write_text("original")
        with pytest.raises(ValueError, match="extension"):
            export([{"score": 1}], path)
        assert path.read_text() == "original"
