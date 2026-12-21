"""Contract, recovery and paper-boundary checks for FALAT."""

import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from easyattrib import (
    Case,
    Dataset,
    Event,
    Experiment,
    Label,
    ScriptedModel,
    export_baseline,
    get_method,
    list_options,
    load_method,
)
from easyattrib.configuration import configure_method
from easyattrib.models import ModelError
from easyattrib_falat.engine import parse_candidate_pruning, parse_dependency_edges


class Capture:
    """Handle Capture."""

    def __init__(self, responses):
        """Initialize init."""
        self.responses = iter(responses)
        self.requests = []
        self.rng = random.Random(0)

    def chat(self, messages, **parameters):
        """Handle chat."""
        self.requests.append(messages)
        return next(self.responses)


def falat_responses():
    """Handle falat responses."""
    return [
        "task prior",
        "===HIGH_LEVEL===\nStage\n===MID_LEVEL===\n### Step 0 (A)\nSuspicious choice\n"
        "===LOW_LEVEL===\n### Step 0 (A)\nOriginal evidence",
        "## Candidate-Pruning Summary\nRetained Candidates:\n- Step 0: source\n"
        "Pruned Candidates:\n## Value Flow\nReaches outcome",
        json.dumps({"candidates": [{"step": 0, "agent": "A", "reasoning": "source"}]}),
        json.dumps(
            {"selected_candidate": {"step": 0, "agent": "A", "reasoning": "verified"}}
        ),
        json.dumps(
            {
                "final_verdict": {
                    "decisive_step": 0,
                    "decisive_agent": "A",
                    "reasoning": "root",
                    "decision": "CONFIRM",
                }
            }
        ),
    ]


class BaselineTests(unittest.TestCase):
    """Handle BaselineTests."""

    def setUp(self):
        """Handle setUp."""
        self.case = Case(
            "case",
            (
                Event("1.0", "A", "HEAD" + "x" * 4000 + "TAIL"),
                Event("uuid-event", "B", "FUTURE_ONLY"),
            ),
            question="Task",
        )

    def test_falat_full_pipeline_and_fallback(self):
        """Handle test falat full pipeline and fallback."""
        method = get_method("falat", parse_retries=0)
        ctx = Capture(falat_responses())
        result = method.predict(self.case, ctx)
        assert result.event_id == "1.0"
        assert len(ctx.requests) == 6
        assert self.case.events[0].text in ctx.requests[1][0]["content"]
        assert self.case.events[0].text not in ctx.requests[0][0]["content"]
        selected = result.details["stages"]["candidate_verification"]["selected"]
        assert selected["verification_protocol"]["error_independence"] is None
        responses = falat_responses()
        responses[3:] = ["broken"] * 3
        result = method.predict(self.case, Capture(responses))
        assert result.event_id == "1.0"
        assert len(result.details["fallbacks"]) == 3

    def test_missing_edges_and_pruning(self):
        """Handle test missing edges and pruning."""
        assert parse_dependency_edges("", 2) == []
        result = parse_candidate_pruning("unstructured", [0, 1], 2)
        assert result["c_prime"] == [0, 1]
        assert not result["pruned_candidates"]

    def test_falat_windows_and_non_attributable_context(self):
        """Keep every raw event while limiting attribution to eligible events."""
        case = Case(
            "windows",
            (
                Event("a", "A", "first"),
                Event("observation", "Tool", "FULL_TOOL_OUTPUT", attributable=False),
                Event("c", "A", "last"),
            ),
        )
        responses = falat_responses()
        hierarchy = responses[1]
        responses[1:2] = [
            hierarchy,
            hierarchy.replace("Step 0", "Step 1"),
            hierarchy.replace("Step 0", "Step 2"),
        ]
        responses[-1] = json.dumps(
            {"final_verdict": {"decisive_step": 1, "decisive_agent": "Tool"}}
        )
        ctx = Capture(responses)
        result = get_method("falat", window_size=1, parse_retries=0).predict(case, ctx)
        assert result.event_id == "a"
        assert "FULL_TOOL_OUTPUT" in ctx.requests[2][0]["content"]
        assert len(result.details["stages"]["hierarchical_representation"]) == 3
        assert result.details["fallbacks"][-1]["stage"] == "local_research"

    def test_export_and_configuration(self):
        """Handle test export and configuration."""
        responses = falat_responses()
        with tempfile.TemporaryDirectory() as directory:
            method = configure_method(
                {"name": "falat", "parameters": {"parse_retries": 0}},
                base_dir=directory,
            )
            info = list_options("method", method="falat", display=False)
            assert info["prompts"]["slots"]
            exported = load_method(
                str(export_baseline(method, Path(directory) / "method")) + ":Method"
            )
            left, right = Capture(responses), Capture(responses)
            assert method.predict(self.case, left) == exported.predict(self.case, right)
            assert left.requests == right.requests
            slot = next(iter(method.default_prompts()))
            changed = method.with_overrides(
                prompts={slot: "CUSTOM " + method.default_prompts()[slot]}
            )
            assert (
                method.configuration()["prompt_hash"]
                != changed.configuration()["prompt_hash"]
            )

    def test_saved_call_replay(self):
        """Handle test saved call replay."""
        dataset = Dataset("tiny", "1", (self.case,), {"case": Label("A", "1.0")})
        responses = falat_responses()
        with tempfile.TemporaryDirectory() as directory:
            model = ScriptedModel(responses)
            exp = Experiment(dataset, get_method("falat"), model)
            original = model.complete

            def interrupt(messages, **parameters):
                if model.index == 1:
                    raise ModelError("Interrupted offline call")
                return original(messages, **parameters)

            with patch.object(model, "complete", side_effect=interrupt):
                exp.run(Path(directory) / "run", progress=False)
            assert model.index == 1
            exp.resume(retry_failed=True, progress=False)
            assert model.index == len(responses)
            lines = (
                (Path(directory) / "run" / "predictions.jsonl").read_text().splitlines()
            )
            assert json.loads(lines[-1])["status"] == "ok"


if __name__ == "__main__":
    unittest.main()
