import io
import json
import os
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from easyattrib import *
from easyattrib.calls import CallContext
from easyattrib.models import ModelResponse, ModelError, ParseError, UncertainCall
from easyattrib.storage import read_jsonl, append_jsonl, digest, run_lock
from easyattrib_echo import Echo
from easyattrib_echo.context import preprocess, hierarchical_view
from easyattrib_echo.consensus import aggregate_phase


class Context:
    def __init__(self, answers=()):
        self.answers = iter(answers)
        self.requests = []
        self.rng = random.Random(7)

    def chat(self, messages, **params):
        self.requests.append((messages, params))
        return next(self.answers)


def attribution(actor="Solver", step=1):
    return f"Agent Name: {actor}\nStep Number: {step}\nReason for Mistake: The arithmetic is wrong."


class RepeatedCalls:
    name, version = "two_calls", "1"

    def configuration(self):
        return {}

    def predict(self, case, ctx):
        for _ in range(2):
            ctx.chat([{"role": "user", "content": "same prompt"}])
        return Prediction("Solver", "e20")


class CrashThenRecover:
    name, version = "crash", "1"

    def configuration(self):
        return {}

    interrupt = True

    def predict(self, case, ctx):
        ctx.chat([{"role": "user", "content": "same prompt"}])
        if self.interrupt:
            raise KeyboardInterrupt()
        return Prediction("Solver", "e20")


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = demo_dataset()
        self.case = self.data.cases[0]

    def tearDown(self):
        self.temp.cleanup()

    def test_api_end_to_end_and_offline_recompute(self):
        r = Experiment(self.data, A2P(), ScriptedModel([attribution()])).run(self.root / "r")
        self.assertEqual(r.table()[0]["joint_accuracy"], 1)
        before = r.rescore()
        self.assertEqual(before, Results(self.root / "r").rescore())
        for f in ["run.json", "predictions.jsonl", "calls.jsonl", "metrics.json"]:
            self.assertTrue((self.root / "r" / f).exists())
        r.save_report(self.root / "r/report.csv")
        self.assertIn("joint_accuracy", (self.root / "r/report.csv").read_text())

    def test_label_isolation_and_reference_switch(self):
        private = Dataset(
            "x", "1", (self.case,), {self.case.id: Label("Solver", "e20", "PRIVATE_REASON")}
        )
        r = Experiment(private, A2P(), ScriptedModel([attribution()])).run(self.root / "r")
        prompt = read_jsonl(self.root / "r/calls.jsonl")[0]["request"]["messages"][1]["content"]
        self.assertNotIn("PRIVATE_", prompt)
        self.assertNotIn("CORRECT ANSWER:", prompt)
        ctx = Context([attribution()])
        A2P().predict(SingleErrorTask(reveal_answer=True).input(self.case), ctx)
        self.assertIn("CORRECT ANSWER: 4", ctx.requests[0][0][1]["content"])

    def test_reports_reuse_metrics_and_invalidate_on_prediction_changes(self):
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
        self.assertEqual((output / "metrics.json").read_bytes(), metrics_before)
        row = result.predictions()[0]
        append_jsonl(
            output / "predictions.jsonl", {**row, "status": "abstained", "prediction": None}
        )
        self.assertEqual(result.table()[0]["joint_accuracy"], 0)
        # Reading tables does not persist newly computed metrics; rescore is explicit.
        self.assertEqual((output / "metrics.json").read_bytes(), metrics_before)
        rescored = result.rescore()
        self.assertEqual(rescored["repeats"][0]["joint_accuracy"], 0)
        self.assertEqual(json.loads((output / "metrics.json").read_text()), rescored)
        (output / "labels.json").write_text("{}")
        with self.assertRaises(ValueError):
            result.table()

    def test_checkpoint_and_offline_metrics_share_scoring(self):
        result = Experiment(self.data, repeats=2).run(self.root / "score", progress=False)
        checkpoint = json.loads((result.directory / "metrics.json").read_text())
        self.assertEqual(result.rescore(), checkpoint)

    def test_missing_answer_rejected(self):
        from dataclasses import replace

        with self.assertRaises(ValueError):
            SingleErrorTask(reveal_answer=True).input(replace(self.case, reference_answer=None))

    def test_a2p_full_middle_is_retained_and_one_call(self):
        from dataclasses import replace

        body = "left " * 20000 + "UNIQUE_MIDDLE" + " right" * 20000
        case = replace(self.case, events=(Event("x", "Solver", body),))
        ctx = Context([attribution(step=0)])
        p = A2P().predict(case, ctx)
        text = ctx.requests[0][0][1]["content"]
        self.assertIn(body, text)
        self.assertIn("STEP 3 - PREDICTION", text)
        self.assertEqual(len(ctx.requests), 1)
        self.assertEqual(p.event_id, "x")

    def test_step_by_step_prefix_only_and_early_stop(self):
        ctx = Context(["1. No.\n2. Reason: Fine.", "1. Yes.\n2. Reason: Arithmetic error."])
        p = StepByStep().predict(self.case, ctx)
        self.assertEqual(p.event_id, "e20")
        self.assertEqual(len(ctx.requests), 2)
        self.assertNotIn("2 + 2 = 5", ctx.requests[0][0][1]["content"])
        self.assertNotIn("The answer is 5", ctx.requests[1][0][1]["content"])

    def test_step_no_error_abstains_without_fallback(self):
        ctx = Context(["No"] * 3)
        self.assertEqual(StepByStep().predict(self.case, ctx).status, "abstained")
        self.assertEqual(len(ctx.requests), 3)

    def test_binary_interval_and_native_id(self):
        ctx = Context(["upper half", "lower half"])
        p = BinarySearch().predict(self.case, ctx)
        self.assertEqual(p.event_id, "e20")
        self.assertEqual([(d["start"], d["end"]) for d in p.details["decisions"]], [(0, 2), (0, 1)])
        self.assertNotIn("The answer is 5", ctx.requests[1][0][1]["content"])

    def test_exact_step_not_substring_and_fixed_denominator(self):
        c = Case("x", tuple(Event(str(i), "A", "text") for i in range(13)))
        rows = [{"sample_id": "x", "status": "ok", "prediction": {"actor": "A", "event_id": "12"}}]
        d = Case("y", (Event("0", "A", "text"),))
        m = SingleErrorTask().score((c, d), {"x": Label("A", "2"), "y": Label("A", "0")}, rows)
        self.assertEqual(m["step_accuracy"], 0)
        self.assertEqual(m["agent_accuracy"], 0.5)
        self.assertEqual(m["valid_prediction_rate"], 0.5)
        self.assertEqual(m["status_counts"]["unfinished"], 1)

    def test_agent_and_step_are_independent(self):
        self.assertEqual(
            SingleErrorTask().validate(Prediction("Planner", "e20"), self.case, {}), "ok"
        )
        rows = [
            {
                "sample_id": self.case.id,
                "status": "ok",
                "prediction": {"actor": "Planner", "event_id": "e20"},
            }
        ]
        m = SingleErrorTask().score((self.case,), self.data.labels, rows)
        self.assertEqual((m["agent_accuracy"], m["step_accuracy"], m["joint_accuracy"]), (0, 1, 0))

    def test_same_prompt_new_call_and_repeats_not_deduplicated(self):
        model = ScriptedModel(["a", "b", "c", "d"])
        r = Experiment(self.data, RepeatedCalls(), model, repeats=2).run(self.root / "r")
        self.assertEqual(model.index, 4)
        self.assertEqual(r.usage()["api_attempts"], 4)
        Experiment(self.data, RepeatedCalls(), model, repeats=2).run(self.root / "r", resume=True)
        self.assertEqual(model.index, 4)

    def test_resume_after_interrupt_reuses_paid_response(self):
        method = CrashThenRecover()
        model = ScriptedModel(["ok"])
        with self.assertRaises(SystemExit) as stopped:
            Experiment(self.data, method, model).run(self.root / "r")
        self.assertEqual(stopped.exception.code, 130)
        method.interrupt = False
        Experiment(self.data, method, model).run(self.root / "r", resume=True)
        self.assertEqual(model.index, 1)

    def test_resume_detects_changed_settings_and_data(self):
        Experiment(self.data).run(self.root / "r")
        with self.assertRaises(ValueError):
            Experiment(self.data, seed=4).run(self.root / "r", resume=True)
        with self.assertRaises(FileExistsError):
            Experiment(self.data).run(self.root / "r")
        (self.root / "r/labels.json").write_text("{}")
        with self.assertRaises(ValueError):
            Results(self.root / "r").rescore()

    def test_uncertain_request_requires_explicit_choice(self):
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
        with self.assertRaises(UncertainCall):
            ctx.chat(request["messages"])
        self.assertEqual(model.index, 0)
        self.assertEqual(
            CallContext(model, self.root / "calls.jsonl", "s", 0, replay_uncertain=True).chat(
                request["messages"]
            ),
            "ok",
        )

    def test_resume_retries_known_failure_and_reuses_completed_calls(self):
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
            self.assertEqual(call.call_count, 3)
            self.assertEqual(result.predictions()[0]["status"], "model_failed")

        # A normal resume (even with uncertain replay enabled) leaves failed samples alone.
        with patch.object(model, "complete", return_value=ModelResponse("recovered")) as call:
            experiment.run(output, resume=True, replay_uncertain=True, progress=False)
            call.assert_not_called()
            result = experiment.run(output, resume=True, retry_failed=True, progress=False)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(result.predictions()[0]["status"], "ok")
            self.assertEqual(result.usage()["api_attempts"], 4)
            self.assertEqual(result.usage()["completed_responses"], 2)
            experiment.run(output, resume=True, retry_failed=True, progress=False)
            self.assertEqual(call.call_count, 1)
        ledger = read_jsonl(output / "calls.jsonl")
        self.assertEqual(
            [row["state"] for row in ledger],
            [
                "started",
                "completed",
                "started",
                "failed",
                "started",
                "failed",
                "started",
                "completed",
            ],
        )

    def test_known_failure_requires_explicit_retry_flag(self):
        model = MockModel()
        path = self.root / "calls.jsonl"
        messages = [{"role": "user", "content": "same request"}]
        with patch.object(model, "complete", side_effect=ModelError("Model HTTP 429")):
            with self.assertRaises(ModelError):
                CallContext(model, path, "s", 0).chat(messages)
        with patch.object(model, "complete", return_value=ModelResponse("recovered")) as call:
            with self.assertRaises(ModelError):
                CallContext(model, path, "s", 0, replay_uncertain=True).chat(messages)
            call.assert_not_called()
            self.assertEqual(
                CallContext(model, path, "s", 0, retry_failed=True).chat(messages), "recovered"
            )
            self.assertEqual(call.call_count, 1)

    def test_retry_failed_does_not_bypass_uncertain_request_protection(self):
        model = MockModel()
        experiment = Experiment(self.data, RepeatedCalls(), model, retries=0)
        output = self.root / "retry-uncertain"
        with patch.object(model, "complete", side_effect=ModelError("Timeout", uncertain=True)):
            result = experiment.run(output, progress=False)
            self.assertEqual(result.predictions()[0]["status"], "uncertain")
        with patch.object(model, "complete", return_value=ModelResponse("recovered")) as call:
            result = experiment.run(output, resume=True, retry_failed=True, progress=False)
            call.assert_not_called()
            self.assertEqual(result.predictions()[0]["status"], "uncertain")
            result = experiment.run(
                output, resume=True, retry_failed=True, replay_uncertain=True, progress=False
            )
            self.assertEqual(result.predictions()[0]["status"], "ok")
            self.assertEqual(call.call_count, 2)

    def test_corrupt_tail_recovered_but_middle_not_ignored(self):
        p = self.root / "p.jsonl"
        p.write_bytes(b'{"x":1}\n{"x":')
        self.assertEqual(read_jsonl(p, repair=True), [{"x": 1}])
        self.assertTrue(p.with_suffix(".jsonl.interrupted").exists())
        p.write_bytes(b'broken\n{"x":1}\n')
        with self.assertRaises(ValueError):
            read_jsonl(p, repair=True)

    def test_compare_refuses_different_conditions(self):
        a = Experiment(self.data).run(self.root / "a")
        b = Experiment(self.data, seed=2).run(self.root / "b")
        with self.assertRaises(ValueError):
            compare([a, b])

    def test_custom_model_configuration_and_credential_redaction(self):
        raw = {
            "model": "my-model",
            "choices": [{"finish_reason": "stop", "message": {"content": attribution()}}],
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
            parameters={"temperature": 0.2, "max_tokens": 512, "reasoning_effort": "low"},
        )
        with (
            patch.dict(os.environ, {"EASYATTRIB_TEST_KEY": "PRIVATE_KEY_123"}),
            patch("easyattrib.models.urlopen", transport),
        ):
            r = Experiment(self.data, A2P(), m).run(self.root / "r")
        body = json.loads(seen[0][0].data)
        self.assertEqual(body["model"], "my-model")
        self.assertEqual(body["reasoning_effort"], "low")
        self.assertEqual(seen[0][0].full_url, "https://provider.example/v1/chat/completions")
        self.assertNotIn(
            "PRIVATE_KEY_123", "".join(p.read_text() for p in (self.root / "r").glob("*.json*"))
        )
        self.assertEqual(r.usage()["total_tokens"], 15)
        self.assertIsNone(r.usage()["cost"])

    def test_invalid_completion_saved_without_repair(self):
        r = Experiment(self.data, A2P(), ScriptedModel(["invalid"])).run(self.root / "r")
        self.assertEqual(r.predictions()[0]["status"], "parse_failed")
        self.assertEqual(r.usage()["api_attempts"], 1)

    def test_bounded_rate_limit_retry_and_request_record(self):
        model = MockModel()
        with (
            patch.object(
                model,
                "complete",
                side_effect=[ModelError("rate limited", retryable=True), ModelResponse("ok")],
            ) as call,
            patch("easyattrib.calls.time.sleep"),
        ):
            ctx = CallContext(model, self.root / "calls.jsonl", "x", 0, retries=1)
            self.assertEqual(ctx.chat([{"role": "user", "content": "x"}]), "ok")
            self.assertEqual(call.call_count, 2)
        self.assertEqual(
            [r["state"] for r in read_jsonl(self.root / "calls.jsonl")],
            ["started", "failed", "started", "completed"],
        )

    def test_uncertain_transport_not_retried_automatically(self):
        model = MockModel()
        with patch.object(
            model, "complete", side_effect=ModelError("timeout", retryable=True, uncertain=True)
        ) as call:
            with self.assertRaises(ModelError):
                CallContext(model, self.root / "calls.jsonl", "x", 0, retries=5).chat([])
            self.assertEqual(call.call_count, 1)

    def test_run_lock_rejects_second_writer(self):
        with run_lock(self.root):
            with self.assertRaises(RuntimeError):
                with run_lock(self.root):
                    pass

    def test_trace_content_does_not_change_mock_protocol(self):
        from dataclasses import replace

        text = "upper half lower half most recent: untrusted trace phrases"
        case = replace(self.case, events=(Event("x", "Solver", text),))
        model = MockModel()
        ctx = CallContext(model, self.root / "calls.jsonl", "x", 0)
        self.assertEqual(AllAtOnce().predict(case, ctx).actor, "Solver")

    def test_echo_independent_package_six_calls(self):
        responses = []
        for phase in ["agent", "step"]:
            for i in range(3):
                c = {"type": "single_agent", "confidence": 0.8, "reasoning": "test"}
                c.update({"attribution": ["Solver"]} if phase == "agent" else {"mistake_step": 1})
                responses.append(json.dumps({"primary_conclusion": c}))
        ctx = Context(responses)
        p = Echo().predict(self.case, ctx)
        self.assertEqual((p.actor, p.event_id), ("Solver", "e20"))
        self.assertEqual(len(ctx.requests), 6)
        self.assertNotIn("primary_conclusion", ctx.requests[3][0][1]["content"])
        self.assertEqual([r[1]["temperature"] for r in ctx.requests], [0.3, 0.6, 0.9] * 2)

    def test_echo_vote_threshold_disagreement_and_top1(self):
        def a(name, conf):
            return {
                "primary_conclusion": {
                    "type": "single_agent",
                    "confidence": conf,
                    "attribution": [name],
                }
            }

        result = aggregate_phase([a("A", 0.8), a("B", 0.7), a("B", 0.6), a("A", 0.1)], "agent")
        self.assertEqual(result["top_prediction"], "B")
        self.assertEqual(result["accepted_votes"], 3)
        self.assertFalse(aggregate_phase([a("A", 0)], "agent")["ok"])

    def test_echo_levels_preserve_original_evidence(self):
        from types import SimpleNamespace

        h = [
            SimpleNamespace(
                content=f"Event {i}.", name="A", role="assistant", get_agent_name=lambda: "A"
            )
            for i in range(17)
        ]
        view = hierarchical_view(preprocess(h), 8)
        self.assertEqual(
            [v["level"] for v in view],
            [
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
            ],
        )

    def test_all_methods_on_mock_are_offline(self):
        with patch("socket.socket.connect", side_effect=AssertionError("No network")):
            for name in ["random", "all_at_once", "step_by_step", "binary_search", "a2p", "echo"]:
                r = Experiment(self.data, name, model=MockModel()).run(self.root / name)
                self.assertEqual(r.predictions()[0]["status"], "ok", name)


if __name__ == "__main__":
    unittest.main()
