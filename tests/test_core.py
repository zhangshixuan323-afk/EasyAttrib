import io
import json
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from easyattrib import (
    A2P,
    AllAtOnce,
    BinarySearch,
    Case,
    Dataset,
    Event,
    Experiment,
    Label,
    MockModel,
    OpenAICompatibleModel,
    Prediction,
    Results,
    ScriptedModel,
    SingleErrorTask,
    StepByStep,
    compare,
    demo_dataset,
)
from easyattrib.calls import CallContext
from easyattrib.models import ModelError, ModelResponse, UncertainCall
from easyattrib.storage import append_jsonl, digest, read_jsonl, run_lock
from easyattrib_echo import Echo
from easyattrib_echo.consensus import aggregate_phase
from easyattrib_echo.context import hierarchical_view, preprocess


class Context:
    """Record requests and return scripted responses with deterministic randomness."""

    def __init__(self, answers=()):
        """Initialize scripted answers, request recording, and seeded randomness."""
        self.answers = iter(answers)
        self.requests = []
        self.rng = random.Random(7)

    def chat(self, messages, **params):
        """Submit chat messages and return the response text."""
        self.requests.append((messages, params))
        return next(self.answers)


def attribution(actor="Solver", step=1):
    """Build a deterministic attribution response for the scripted test model."""
    return (
        "Agent Name: "
        f"{actor}"
        "\nStep Number: "
        f"{step}"
        "\nReason for Mistake: The arithmetic is wrong."
    )


class RepeatedCalls:
    """Exercise call indexing with two otherwise identical requests."""

    name, version = "two_calls", "1"

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {}

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        for _ in range(2):
            ctx.chat([{"role": "user", "content": "same prompt"}])
        return Prediction("Solver", "e20")


class CrashThenRecover:
    """Simulate interruption after a completed model call."""

    name, version = "crash", "1"

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {}

    interrupt = True

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        ctx.chat([{"role": "user", "content": "same prompt"}])
        if self.interrupt:
            raise KeyboardInterrupt()
        return Prediction("Solver", "e20")


class Tests(unittest.TestCase):
    """Verify core attribution behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = demo_dataset()
        self.case = self.data.cases[0]

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def test_api_end_to_end_and_offline_recompute(self):
        """Verify api end to end and offline recompute."""
        r = Experiment(self.data, A2P(), ScriptedModel([attribution()])).run(
            self.root / "r"
        )
        assert r.table()[0]["joint_accuracy"] == 1
        before = r.rescore()
        assert before == Results(self.root / "r").rescore()
        for f in ["run.json", "predictions.jsonl", "calls.jsonl", "metrics.json"]:
            assert (self.root / "r" / f).exists()
        r.save_report(self.root / "r/report.csv")
        assert "joint_accuracy" in (self.root / "r/report.csv").read_text()

    def test_label_isolation_and_reference_switch(self):
        """Verify label isolation and reference switch."""
        private = Dataset(
            "x",
            "1",
            (self.case,),
            {self.case.id: Label("Solver", "e20", "PRIVATE_REASON")},
        )
        Experiment(private, A2P(), ScriptedModel([attribution()])).run(self.root / "r")
        prompt = read_jsonl(self.root / "r/calls.jsonl")[0]["request"]["messages"][1][
            "content"
        ]
        assert "PRIVATE_" not in prompt
        assert "CORRECT ANSWER:" not in prompt
        ctx = Context([attribution()])
        A2P().predict(SingleErrorTask(reveal_answer=True).input(self.case), ctx)
        assert "CORRECT ANSWER: 4" in ctx.requests[0][0][1]["content"]

    def test_reports_reuse_metrics_and_invalidate_on_prediction_changes(self):
        """Verify reports reuse metrics and invalidate on prediction changes."""
        output = self.root / "reports-cache"
        result = Experiment(self.data, A2P(), ScriptedModel([attribution()])).run(
            output, progress=False
        )
        metrics_before = (output / "metrics.json").read_bytes()
        with patch.object(
            SingleErrorTask, "score", side_effect=AssertionError("Unexpected rescore")
        ):
            result.table()
            result.save_report(output / "extra.csv")
            result.save_attempt_report()
        assert (output / "metrics.json").read_bytes() == metrics_before
        row = result.predictions()[0]
        append_jsonl(
            output / "predictions.jsonl",
            {**row, "status": "abstained", "prediction": None},
        )
        assert result.table()[0]["joint_accuracy"] == 0
        # Reading tables does not persist newly computed metrics; rescore is explicit.
        assert (output / "metrics.json").read_bytes() == metrics_before
        rescored = result.rescore()
        assert rescored["repeats"][0]["joint_accuracy"] == 0
        assert json.loads((output / "metrics.json").read_text()) == rescored
        (output / "labels.json").write_text("{}")
        with pytest.raises(ValueError, match="Evaluation snapshot changed"):
            result.table()

    def test_checkpoint_and_offline_metrics_share_scoring(self):
        """Verify checkpoint and offline metrics share scoring."""
        result = Experiment(self.data, repeats=2).run(
            self.root / "score", progress=False
        )
        checkpoint = json.loads((result.directory / "metrics.json").read_text())
        assert result.rescore() == checkpoint

    def test_missing_answer_rejected(self):
        """Verify missing answer rejected."""
        from dataclasses import replace

        with pytest.raises(ValueError, match="Reference task answer unavailable"):
            SingleErrorTask(reveal_answer=True).input(
                replace(self.case, reference_answer=None)
            )

    def test_a2p_full_middle_is_retained_and_one_call(self):
        """Verify a2p full middle is retained and one call."""
        from dataclasses import replace

        body = "left " * 20000 + "UNIQUE_MIDDLE" + " right" * 20000
        case = replace(self.case, events=(Event("x", "Solver", body),))
        ctx = Context([attribution(step=0)])
        p = A2P().predict(case, ctx)
        text = ctx.requests[0][0][1]["content"]
        assert body in text
        assert "STEP 3 - PREDICTION" in text
        assert len(ctx.requests) == 1
        assert p.event_id == "x"

    def test_step_by_step_prefix_only_and_early_stop(self):
        """Verify step by step prefix only and early stop."""
        ctx = Context(
            ["1. No.\n2. Reason: Fine.", "1. Yes.\n2. Reason: Arithmetic error."]
        )
        p = StepByStep().predict(self.case, ctx)
        assert p.event_id == "e20"
        assert len(ctx.requests) == 2
        assert "2 + 2 = 5" not in ctx.requests[0][0][1]["content"]
        assert "The answer is 5" not in ctx.requests[1][0][1]["content"]

    def test_step_no_error_abstains_without_fallback(self):
        """Verify step no error abstains without fallback."""
        ctx = Context(["No"] * 3)
        assert StepByStep().predict(self.case, ctx).status == "abstained"
        assert len(ctx.requests) == 3

    def test_binary_interval_and_native_id(self):
        """Verify binary interval and native id."""
        ctx = Context(["upper half", "lower half"])
        p = BinarySearch().predict(self.case, ctx)
        assert p.event_id == "e20"
        assert [(d["start"], d["end"]) for d in p.details["decisions"]] == [
            (0, 2),
            (0, 1),
        ]
        assert "The answer is 5" not in ctx.requests[1][0][1]["content"]

    def test_exact_step_not_substring_and_fixed_denominator(self):
        """Verify exact step not substring and fixed denominator."""
        c = Case("x", tuple(Event(str(i), "A", "text") for i in range(13)))
        rows = [
            {
                "sample_id": "x",
                "status": "ok",
                "prediction": {"actor": "A", "event_id": "12"},
            }
        ]
        d = Case("y", (Event("0", "A", "text"),))
        m = SingleErrorTask().score(
            (c, d), {"x": Label("A", "2"), "y": Label("A", "0")}, rows
        )
        assert m["step_accuracy"] == 0
        assert m["agent_accuracy"] == 0.5
        assert m["valid_prediction_rate"] == 0.5
        assert m["status_counts"]["unfinished"] == 1

    def test_agent_and_step_are_independent(self):
        """Verify agent and step are independent."""
        assert (
            SingleErrorTask().validate(Prediction("Planner", "e20"), self.case, {})
            == "ok"
        )
        rows = [
            {
                "sample_id": self.case.id,
                "status": "ok",
                "prediction": {"actor": "Planner", "event_id": "e20"},
            }
        ]
        m = SingleErrorTask().score((self.case,), self.data.labels, rows)
        assert (m["agent_accuracy"], m["step_accuracy"], m["joint_accuracy"]) == (
            0,
            1,
            0,
        )

    def test_same_prompt_new_call_and_repeats_not_deduplicated(self):
        """Verify same prompt new call and repeats not deduplicated."""
        model = ScriptedModel(["a", "b", "c", "d"])
        r = Experiment(self.data, RepeatedCalls(), model, repeats=2).run(
            self.root / "r"
        )
        assert model.index == 4
        assert r.usage()["api_attempts"] == 4
        Experiment(self.data, RepeatedCalls(), model, repeats=2).run(
            self.root / "r", resume=True
        )
        assert model.index == 4

    def test_resume_after_interrupt_reuses_paid_response(self):
        """Verify resume after interrupt reuses paid response."""
        method = CrashThenRecover()
        model = ScriptedModel(["ok"])
        with pytest.raises(SystemExit) as stopped:
            Experiment(self.data, method, model).run(self.root / "r")
        assert stopped.value.code == 130
        method.interrupt = False
        Experiment(self.data, method, model).run(self.root / "r", resume=True)
        assert model.index == 1

    def test_resume_detects_changed_settings_and_data(self):
        """Verify resume detects changed settings and data."""
        Experiment(self.data).run(self.root / "r")
        with pytest.raises(
            ValueError, match="Configuration, code, dataset, or model changed"
        ):
            Experiment(self.data, seed=4).run(self.root / "r", resume=True)
        with pytest.raises(FileExistsError):
            Experiment(self.data).run(self.root / "r")
        (self.root / "r/labels.json").write_text("{}")
        with pytest.raises(ValueError, match="Evaluation snapshot changed"):
            Results(self.root / "r").rescore()

    def test_uncertain_request_requires_explicit_choice(self):
        """Verify uncertain request requires explicit choice."""
        request = {"messages": [{"role": "user", "content": "x"}], "parameters": {}}
        append_jsonl(
            self.root / "calls.jsonl",
            {
                "call_id": "s:0",
                "sample_id": "s",
                "state": "started",
                "request_hash": digest(request),
            },
        )
        model = ScriptedModel(["ok"])
        ctx = CallContext(model, self.root / "calls.jsonl", "s", 0)
        with pytest.raises(UncertainCall):
            ctx.chat(request["messages"])
        assert model.index == 0
        assert (
            CallContext(
                model, self.root / "calls.jsonl", "s", 0, replay_uncertain=True
            ).chat(request["messages"])
            == "ok"
        )

    def test_resume_retries_known_failure_and_reuses_completed_calls(self):
        """Verify resume retries known failure and reuses completed calls."""
        model = MockModel()
        experiment = Experiment(self.data, RepeatedCalls(), model, retries=1)
        output = self.root / "retry-known"
        with (
            patch.object(
                model,
                "complete",
                side_effect=[
                    ModelResponse("first response"),
                    ModelError("Model HTTP 429", retryable=True),
                    ModelError("Model HTTP 429", retryable=True),
                ],
            ) as call,
            patch("easyattrib.calls.time.sleep"),
        ):
            result = experiment.run(output, progress=False)
            assert call.call_count == 3
            assert result.predictions()[0]["status"] == "model_failed"

        # A normal resume (even with uncertain replay enabled) leaves failed samples
        # alone.
        with patch.object(
            model, "complete", return_value=ModelResponse("recovered")
        ) as call:
            experiment.run(output, resume=True, replay_uncertain=True, progress=False)
            call.assert_not_called()
            result = experiment.run(
                output, resume=True, retry_failed=True, progress=False
            )
            assert call.call_count == 1
            assert result.predictions()[0]["status"] == "ok"
            assert result.usage()["api_attempts"] == 4
            assert result.usage()["completed_responses"] == 2
            experiment.run(output, resume=True, retry_failed=True, progress=False)
            assert call.call_count == 1
        ledger = read_jsonl(output / "calls.jsonl")
        assert [row["state"] for row in ledger] == [
            "started",
            "completed",
            "started",
            "failed",
            "started",
            "failed",
            "started",
            "completed",
        ]

    def test_known_failure_requires_explicit_retry_flag(self):
        """Verify known failure requires explicit retry flag."""
        model = MockModel()
        path = self.root / "calls.jsonl"
        messages = [{"role": "user", "content": "same request"}]
        with (
            patch.object(model, "complete", side_effect=ModelError("Model HTTP 429")),
            pytest.raises(ModelError),
        ):
            CallContext(model, path, "s", 0).chat(messages)
        with patch.object(
            model, "complete", return_value=ModelResponse("recovered")
        ) as call:
            with pytest.raises(ModelError):
                CallContext(model, path, "s", 0, replay_uncertain=True).chat(messages)
            call.assert_not_called()
            assert (
                CallContext(model, path, "s", 0, retry_failed=True).chat(messages)
                == "recovered"
            )
            assert call.call_count == 1

    def test_retry_failed_does_not_bypass_uncertain_request_protection(self):
        """Verify retry failed does not bypass uncertain request protection."""
        model = MockModel()
        experiment = Experiment(self.data, RepeatedCalls(), model, retries=0)
        output = self.root / "retry-uncertain"
        with patch.object(
            model, "complete", side_effect=ModelError("Timeout", uncertain=True)
        ):
            result = experiment.run(output, progress=False)
            assert result.predictions()[0]["status"] == "uncertain"
        with patch.object(
            model, "complete", return_value=ModelResponse("recovered")
        ) as call:
            result = experiment.run(
                output, resume=True, retry_failed=True, progress=False
            )
            call.assert_not_called()
            assert result.predictions()[0]["status"] == "uncertain"
            result = experiment.run(
                output,
                resume=True,
                retry_failed=True,
                replay_uncertain=True,
                progress=False,
            )
            assert result.predictions()[0]["status"] == "ok"
            assert call.call_count == 2

    def test_corrupt_tail_recovered_but_middle_not_ignored(self):
        """Verify corrupt tail recovered but middle not ignored."""
        p = self.root / "p.jsonl"
        p.write_bytes(b'{"x":1}\n{"x":')
        assert read_jsonl(p, repair=True) == [{"x": 1}]
        assert p.with_suffix(".jsonl.interrupted").exists()
        p.write_bytes(b'broken\n{"x":1}\n')
        with pytest.raises(ValueError, match="Corrupt JSONL record"):
            read_jsonl(p, repair=True)

    def test_compare_refuses_different_conditions(self):
        """Verify compare refuses different conditions."""
        a = Experiment(self.data).run(self.root / "a")
        b = Experiment(self.data, seed=2).run(self.root / "b")
        with pytest.raises(ValueError, match="Compare only identical protocols"):
            compare([a, b])

    def test_custom_model_configuration_and_credential_redaction(self):
        """Verify custom model configuration and credential redaction."""
        raw = {
            "model": "my-model",
            "choices": [
                {"finish_reason": "stop", "message": {"content": attribution()}}
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            "echo": "PRIVATE_KEY_123",
        }
        seen = []

        def transport(request, timeout):
            seen.append((request, timeout))
            return io.BytesIO(json.dumps(raw).encode())

        m = OpenAICompatibleModel(
            model="my-model",
            base_url="https://provider.example/v1",
            api_key_env="EASYATTRIB_TEST_KEY",
            parameters={
                "temperature": 0.2,
                "max_tokens": 512,
                "reasoning_effort": "low",
            },
        )
        with (
            patch.dict(os.environ, {"EASYATTRIB_TEST_KEY": "PRIVATE_KEY_123"}),
            patch("easyattrib.models.urlopen", transport),
        ):
            r = Experiment(self.data, A2P(), m).run(self.root / "r")
        body = json.loads(seen[0][0].data)
        assert body["model"] == "my-model"
        assert body["reasoning_effort"] == "low"
        assert seen[0][0].full_url == ("https://provider.example/v1/chat/completions")
        assert "PRIVATE_KEY_123" not in "".join(
            p.read_text() for p in (self.root / "r").glob("*.json*")
        )
        assert r.usage()["total_tokens"] == 15
        assert r.usage()["cost"] is None

    def test_invalid_completion_saved_without_repair(self):
        """Verify invalid completion saved without repair."""
        r = Experiment(self.data, A2P(), ScriptedModel(["invalid"])).run(
            self.root / "r"
        )
        assert r.predictions()[0]["status"] == "parse_failed"
        assert r.usage()["api_attempts"] == 1

    def test_bounded_rate_limit_retry_and_request_record(self):
        """Verify bounded rate limit retry and request record."""
        model = MockModel()
        with (
            patch.object(
                model,
                "complete",
                side_effect=[
                    ModelError("rate limited", retryable=True),
                    ModelResponse("ok"),
                ],
            ) as call,
            patch("easyattrib.calls.time.sleep"),
        ):
            ctx = CallContext(model, self.root / "calls.jsonl", "x", 0, retries=1)
            assert ctx.chat([{"role": "user", "content": "x"}]) == "ok"
            assert call.call_count == 2
        assert [r["state"] for r in read_jsonl(self.root / "calls.jsonl")] == [
            "started",
            "failed",
            "started",
            "completed",
        ]

    def test_uncertain_transport_not_retried_automatically(self):
        """Verify uncertain transport not retried automatically."""
        model = MockModel()
        with patch.object(
            model,
            "complete",
            side_effect=ModelError("timeout", retryable=True, uncertain=True),
        ) as call:
            with pytest.raises(ModelError):
                CallContext(model, self.root / "calls.jsonl", "x", 0, retries=5).chat(
                    []
                )
            assert call.call_count == 1

    def test_run_lock_rejects_second_writer(self):
        """Verify run lock rejects second writer."""
        with run_lock(self.root), pytest.raises(RuntimeError), run_lock(self.root):
            pass

    def test_trace_content_does_not_change_mock_protocol(self):
        """Verify trace content does not change mock protocol."""
        from dataclasses import replace

        text = "upper half lower half most recent: untrusted trace phrases"
        case = replace(self.case, events=(Event("x", "Solver", text),))
        model = MockModel()
        ctx = CallContext(model, self.root / "calls.jsonl", "x", 0)
        assert AllAtOnce().predict(case, ctx).actor == "Solver"

    def test_echo_independent_package_six_calls(self):
        """Verify echo independent package six calls."""
        responses = []
        for phase in ["agent", "step"]:
            for _ in range(3):
                c = {"type": "single_agent", "confidence": 0.8, "reasoning": "test"}
                c.update(
                    {"attribution": ["Solver"]}
                    if phase == "agent"
                    else {"mistake_step": 1}
                )
                responses.append(json.dumps({"primary_conclusion": c}))
        ctx = Context(responses)
        p = Echo().predict(self.case, ctx)
        assert (p.actor, p.event_id) == ("Solver", "e20")
        assert len(ctx.requests) == 6
        assert "primary_conclusion" not in ctx.requests[3][0][1]["content"]
        assert [r[1]["temperature"] for r in ctx.requests] == [0.3, 0.6, 0.9] * 2

    def test_echo_vote_threshold_disagreement_and_top1(self):
        """Verify echo vote threshold disagreement and top1."""

        def a(name, conf):
            return {
                "primary_conclusion": {
                    "type": "single_agent",
                    "confidence": conf,
                    "attribution": [name],
                }
            }

        result = aggregate_phase(
            [a("A", 0.8), a("B", 0.7), a("B", 0.6), a("A", 0.1)], "agent"
        )
        assert result["top_prediction"] == "B"
        assert result["accepted_votes"] == 3
        assert not aggregate_phase([a("A", 0)], "agent")["ok"]

    def test_echo_levels_preserve_original_evidence(self):
        """Verify echo levels preserve original evidence."""
        from types import SimpleNamespace

        h = [
            SimpleNamespace(
                content=f"Event {i}.",
                name="A",
                role="assistant",
                get_agent_name=lambda: "A",
            )
            for i in range(17)
        ]
        view = hierarchical_view(preprocess(h), 8)
        assert [v["level"] for v in view] == [
            "L4",
            "L4",
            "L3",
            "L3",
            "L3",
            "L2",
            "L2",
            "L1",
            "L1",
            "L1",
            "L2",
            "L2",
            "L3",
            "L3",
            "L3",
            "L4",
            "L4",
        ]

    def test_all_methods_on_mock_are_offline(self):
        """Verify all methods on mock are offline."""
        with patch("socket.socket.connect", side_effect=AssertionError("No network")):
            for name in [
                "random",
                "all_at_once",
                "step_by_step",
                "binary_search",
                "a2p",
                "echo",
            ]:
                r = Experiment(self.data, name, model=MockModel()).run(self.root / name)
                assert r.predictions()[0]["status"] == "ok", name


if __name__ == "__main__":
    unittest.main()
