"""Exercise the packaged CORRECT reference data and runtime contract."""

import unittest

import pytest

from easyattrib import get_method
from easyattrib.schema import Case, Event
from easyattrib_correct import trace_key


class CorrectTests(unittest.TestCase):
    """Run under both the project CI runner and pytest."""

    def test_corrected_release_steps(self):
        """Keep the three historical schemas aligned with Who&When release ordinals."""
        schemas = get_method("correct")._index["schemas"]
        for number, step in ((34, 4), (53, 24), (54, 15)):
            lines = schemas[f"Hand-Crafted/{number}"].splitlines()
            assert lines[1] == f"Step Number: {step}"

    def test_tfidf_index(self):
        """Check text retrieval."""
        self.check_index("tfidf")

    def test_embedding_index(self):
        """Check embedding retrieval."""
        self.check_index("embedding")

    def check_index(self, mode):
        """Every original sample has the required distinct same-subset neighbors."""
        index = get_method("correct", retrieval=mode)._index
        assert len(index["traces"]) == 184
        assert (
            set(index["traces"].values())
            == index[mode].keys()
            == index["schemas"].keys()
        )
        for key, hits in index[mode].items():
            subset = key.split("/")[0]
            keys = {k for k, _ in hits}
            assert len(keys) == len(hits) == (10 if subset == "Hand-Crafted" else 1)
            assert key not in keys
            assert all(
                k.startswith(subset + "/") and k in index["schemas"] for k in keys
            )

    def test_prompt_and_identity(self):
        """Resolve by visible content and include only the retrieved schema."""
        method = get_method("correct")
        case = Case("test", (Event("a", "Worker", "action"),))
        index = method._index
        index["traces"][trace_key(case)] = "Algorithm-Generated/1"
        index["schemas"]["Algorithm-Generated/1"] = "NEVER INCLUDE THIS"

        class Capture:
            def chat(self, messages):
                assert "NEVER INCLUDE THIS" not in str(messages)
                assert messages[1]["content"].count("=== Error Schema #") == 1
                return '{"agent":"Worker","step":0,"reason":"test"}'

        prediction = method.predict(case, Capture())
        assert prediction.event_id == "a"
        assert prediction.details["retrieval"] == "embedding"
        with pytest.raises(ValueError, match="original Who&When"):
            method.retrieve(Case("test", case.events, "changed question"))
        with pytest.raises(ValueError, match="retrieval"):
            get_method("correct", retrieval="invalid")
