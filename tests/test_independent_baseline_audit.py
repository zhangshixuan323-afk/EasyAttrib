"""Adversarial checks derived from the agreed semantics, not mock happy paths."""

import json
import unittest
from types import SimpleNamespace

import pytest
from test_falat_afa import Capture, falat_responses
from test_whowhen_pro import record

from easyattrib import Case, Event, get_method
from easyattrib.whowhen_pro import convert
from easyattrib_afa import AFA
from easyattrib_falat.engine import FalatBaseline, _safe_int, parse_candidate_pruning


class IndependentAuditTests(unittest.TestCase):
    """Cover observed mismatches without invoking a real model."""

    def test_transport_errors_are_not_reclassified_as_parse_errors(self):
        """The algorithm does not wrap arbitrary caller errors as bad output."""
        case = Case("error", (Event("native", "A", "action"),))

        def broken(messages, **kwargs):
            raise ValueError("caller configuration error")

        ctx = SimpleNamespace(chat=broken)
        with pytest.raises(ValueError, match="caller configuration error") as error:
            get_method("falat").predict(case, ctx)
        assert type(error.value) is ValueError

    def test_empty_and_multiline_summary(self):
        """An empty summary is not the next field; multiline text is preserved."""
        with pytest.raises(ValueError, match="summary"):
            AFA._tracking(
                "Step summary:\nPositive information: []\nNegative information: []"
            )
        result = AFA._tracking(
            "Step summary: first\nsecond\n"
            "Positive information: []\nNegative information: []"
        )
        assert result["summary"] == "first\nsecond"

    def test_step_parsing_never_truncates_fractional_values(self):
        """Invalid ordinal types cannot silently select another event."""
        assert _safe_int(1.9) is None
        assert _safe_int(True) is None
        assert _safe_int("2") == 2

    def test_fallback_preserves_previous_stage(self):
        """Local fallback records must not rewrite verification history."""
        responses = falat_responses()
        responses[-1] = "not JSON"
        case = Case("audit", (Event("native", "A", "action"),))
        result = get_method("falat", parse_retries=0).predict(case, Capture(responses))
        stages = result.details["stages"]
        assert stages["candidate_verification"]["selected"]["reasoning"] == "verified"
        assert "parsing failed" in stages["local_research"]["selected"]["reasoning"]
        assert result.event_id == "native"

    def test_explicit_candidates_not_incidental_mentions(self):
        """A reference to another step does not expand a parsed candidate list."""
        engine = FalatBaseline(None)
        engine.eligible = {0, 1}
        result = engine._derive_candidates(
            SimpleNamespace(total_steps=2),
            [{"candidate_steps": [0], "mid_level": "Step 0 depends on Step 1"}],
        )
        assert result == [0]
        assert (
            parse_candidate_pruning(
                "## Candidate-Pruning Summary\nPruned Candidates:\n- Step 0: corrected",
                [0],
                2,
            )["c_prime"]
            == []
        )

    def test_final_answer_is_not_substring_deduplicated(self):
        """A separately emitted answer survives even if a step mentions it."""
        row = record()
        trace = json.loads(row["trajectory"])
        trace[-2]["turns"][0]["output"] = "I might later answer OBSERVED_OUTCOME"
        row["trajectory"] = json.dumps(trace)
        case, _ = convert(row, "text.jsonl")
        assert case.events[-1].id == "__final_answer__"
        assert case.events[-1].text == "OBSERVED_OUTCOME"
        assert not case.events[-1].attributable
