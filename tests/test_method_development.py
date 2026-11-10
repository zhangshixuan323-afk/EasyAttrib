import ast
import io
import json
import os
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from easyattrib import (
    AllAtOnce,
    BinarySearch,
    Experiment,
    Prediction,
    ScriptedModel,
    SingleErrorTask,
    StepByStep,
    compare,
    configure_experiment,
    configure_method,
    create_method_template,
    demo_dataset,
    export_baseline,
    get_method,
    load_method,
    validate_method,
)
from easyattrib.experiment import implementation_identity
from easyattrib.storage import file_hash
from easyattrib_echo import Echo
from easyattrib_echo.prompts import _default_messages, messages_for

ROOT = Path(__file__).resolve().parents[1]


class Capture:
    """Record outgoing messages and return deterministic scripted responses."""

    def __init__(self, responses, seed=7):
        """Initialize scripted replies and a deterministic context seed."""
        self.answers = iter(responses)
        self.requests = []
        self.rng = random.Random(seed)

    def chat(self, messages, **parameters):
        """Submit chat messages and return the response text."""
        self.requests.append((messages, parameters))
        return next(self.answers)


def answer(step=1):
    """Build a scripted model response for the selected trace step."""
    return (
        "Agent Name: Solver\nStep Number: "
        f"{step}"
        "\nReason for Mistake: Wrong arithmetic."
    )


class MethodDevelopmentTests(unittest.TestCase):
    """Verify method development behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = demo_dataset()
        self.case = self.data.cases[0]

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def upstream(self, name, responses, *, handcrafted=False):
        """Run checksum-pinned reference functions with offline transport stubs."""
        path = ROOT / "tests/fixtures/whowhen/utils.py.txt"
        assert (
            file_hash(path)
            == "4bb3d5d206b7d044c47109fadac62c7f02b61f0f69696ea0f6b18d21e5cafcfe"
        )
        # Execute the pinned functions, replacing only IO/transport. No upstream
        # dependencies.
        tree = ast.parse(path.read_text(encoding="utf-8"))
        tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
        env = {
            "AzureOpenAI": object,
            "os": os,
            "json": json,
            "random": random.Random(7),
            "tqdm": lambda x: x,
        }
        exec(compile(tree, str(path), "exec"), env)
        requests, replies = [], iter(responses)

        def call(client, model, messages, max_tokens):
            requests.append(messages)
            return next(replies)

        env["_make_api_call"] = call
        env["_get_sorted_json_files"] = lambda directory: ["sample.json"]
        env["_load_json_data"] = lambda path: {
            "question": self.case.question,
            "ground_truth": self.case.reference_answer,
            "history": [
                {("role" if handcrafted else "name"): e.actor, "content": e.text}
                for e in self.case.events
            ],
        }
        output = io.StringIO()
        with redirect_stdout(output):
            env[name](None, ".", handcrafted, "fixture", 1024)
        return requests, output.getvalue()

    def test_all_official_messages_and_predictions(self):
        """Verify all official messages and predictions."""
        cases = [
            (AllAtOnce(), [answer()], 1),
            (StepByStep(), ["unexpected", "1. Yes.\n2. Reason: Wrong arithmetic."], 1),
            (BinarySearch(), ["upper half and lower half", "lower half"], 1),
            (BinarySearch(), ["ambiguous", "ambiguous"], None),
        ]
        for method, replies, expected in cases:
            for handcrafted in (False, True):
                with self.subTest(
                    method=method.name, replies=replies, handcrafted=handcrafted
                ):
                    requests, output = self.upstream(
                        method.name, replies, handcrafted=handcrafted
                    )
                    ctx = Capture(replies)
                    prediction = method.predict(self.case, ctx)
                    assert [r[0] for r in ctx.requests] == requests
                    index = next(
                        i
                        for i, e in enumerate(self.case.events)
                        if e.id == prediction.event_id
                    )
                    assert f"Step Number: {index}" in output
                    if expected is not None:
                        assert index == expected

    def test_step_official_unexpected_continues_and_strict_variant_fails(self):
        """Verify step official unexpected continues and strict variant fails."""
        requests, output = self.upstream("step_by_step", ["Yes", "1. No", "unknown"])
        ctx = Capture(["Yes", "1. No", "unknown"])
        p = StepByStep().predict(self.case, ctx)
        assert p.status == "abstained"
        assert [r[0] for r in ctx.requests] == requests
        assert "No decisive errors" in output
        strict = StepByStep().with_overrides(unexpected_response="error")
        report = validate_method(strict, [self.case], responses={self.case.id: ["Yes"]})
        assert not report.ok

    def test_templates_single_pass_and_label_protocol(self):
        """Verify templates single pass and label protocol."""
        c = replace(
            self.case,
            question="Literal {{ground_truth}}",
            events=(replace(self.case.events[0], text="Literal {{problem}}"),),
        )
        ctx = Capture([answer(0)])
        AllAtOnce().predict(SingleErrorTask().input(c), ctx)
        prompt = ctx.requests[0][0][1]["content"]
        assert "Literal {{ground_truth}}" in prompt
        assert "Literal {{problem}}" in prompt
        assert "The Answer for the problem is:" not in prompt
        with pytest.raises(ValueError, match="unknown variables"):
            AllAtOnce(prompts={"user": "{{gold_agent}}"})
        with pytest.raises(ValueError, match="Unknown prompt slots"):
            AllAtOnce(prompts={"unknown": "x"})

    def test_prompt_file_snapshot_and_resume_rejection(self):
        """Verify prompt file snapshot and resume rejection."""
        prompt = self.root / "system.txt"
        prompt.write_text("First instruction", encoding="utf-8")
        spec = {
            "name": "all_at_once",
            "prompt_files": {"system": "system.txt"},
            "variant": "mine",
        }
        first = configure_method(spec, base_dir=self.root)
        result = Experiment(self.data, first, ScriptedModel([answer()])).run(
            self.root / "run"
        )
        assert (
            result.run["method"]["configuration"]["prompts"]["system"]
            == "First instruction"
        )
        prompt.write_text("Second instruction", encoding="utf-8")
        second = configure_method(spec, base_dir=self.root)
        with pytest.raises(
            ValueError, match="Configuration, code, dataset, or model changed"
        ):
            Experiment(self.data, second, ScriptedModel([answer()])).run(
                self.root / "run", resume=True
            )
        assert first.prompt_templates()["system"] == "First instruction"

    def test_echo_messages_preserved_and_parameters_change_call_count(self):
        """Verify echo messages preserved and parameters change call count."""
        c = Echo().prepare_context(self.case)
        for role in Echo().roles:
            for phase in ("agent", "step"):
                assert messages_for(c, role, phase) == _default_messages(c, role, phase)
        responses = [
            json.dumps(
                {
                    "primary_conclusion": {
                        "type": "single_agent",
                        "confidence": 0.8,
                        "reasoning": "fixture",
                        **p,
                    }
                }
            )
            for p in ({"attribution": ["Solver"]}, {"mistake_step": 1})
        ]
        ctx = Capture(responses)
        method = Echo().with_overrides(
            roles=("general",), temperatures=(0.2,), top_p=0.7
        )
        method.predict(self.case, ctx)
        assert len(ctx.requests) == 2
        assert [p for _, p in ctx.requests] == [{"temperature": 0.2, "top_p": 0.7}] * 2

    def test_export_all_six_methods_has_same_requests_and_predictions(self):
        """Verify export all six methods has same requests and predictions."""
        for name in (
            "random",
            "all_at_once",
            "step_by_step",
            "binary_search",
            "a2p",
            "echo",
        ):
            with self.subTest(name=name):
                method = get_method(name)
                path = export_baseline(method, self.root / name)
                exported = load_method(str(path) + ":Method")
                from easyattrib import MockModel

                # A capture transport can drive both methods through identical
                # responses.
                class MockCapture(Capture):
                    def chat(self, messages, **parameters):
                        self.requests.append((messages, parameters))
                        return MockModel().complete(messages, **parameters).text

                left, right = MockCapture([]), MockCapture([])
                assert method.predict(self.case, left) == exported.predict(
                    self.case, right
                )
                assert left.requests == right.requests
                assert (path / "WhoWhen-MIT.txt").is_file()
                assert exported.origin
                with pytest.raises(FileExistsError):
                    export_baseline(method, path)

    def test_template_load_config_and_compare(self):
        """Verify template load config and compare."""
        create_method_template(self.root / "my_method.py")
        (self.root / "data.json").write_text(
            json.dumps(
                {
                    "question": "Q",
                    "history": [
                        {"name": "A", "content": "first"},
                        {"name": "B", "content": "second"},
                    ],
                    "mistake_agent": "B",
                    "mistake_step": 1,
                }
            ),
            encoding="utf-8",
        )
        config = {
            "dataset": {"name": "whowhen", "path": "data.json"},
            "method": {"entry": "./my_method.py:MyMethod", "parameters": {"offset": 1}},
            "model": {"backend": "mock"},
            "output": "custom",
        }
        result = configure_experiment(config, base_dir=self.root).run()
        assert result.table()[0]["joint_accuracy"] == 1
        config["method"] = "random"
        config["output"] = "baseline"
        baseline = configure_experiment(config, base_dir=self.root).run()
        assert len(compare([result, baseline])) == 2
        with pytest.raises(FileExistsError):
            create_method_template(self.root / "my_method.py")

    def test_validation_invalid_native_event_and_missing_responses(self):
        """Verify validation invalid native event and missing responses."""
        report = validate_method(AllAtOnce(), [self.case])
        assert not report.ok
        assert "scripted responses" in report.errors[0]

        class Invalid:
            name, version = "invalid", "1"

            def configuration(self):
                return {}

            def predict(self, case, ctx):
                return Prediction("Solver", "not-an-event")

        assert not validate_method(Invalid(), [self.case]).ok

    def test_export_code_and_declared_resource_identity(self):
        """Verify export code and declared resource identity."""
        path = export_baseline("a2p", self.root / "exported")
        method = load_method(str(path) + ":Method")
        before = implementation_identity(method)
        source = path / "a2p_prompt.py"
        source.write_text(
            source.read_text(encoding="utf-8") + "\n# changed helper\n",
            encoding="utf-8",
        )
        assert before != implementation_identity(method)

    def test_variants_with_same_name_have_distinct_report_ids(self):
        """Verify variants with same name have distinct report ids."""
        left = Experiment(self.data, AllAtOnce(), ScriptedModel([answer()])).run(
            self.root / "a"
        )
        right = Experiment(
            self.data,
            AllAtOnce(prompts={"system": "Different instruction"}),
            ScriptedModel([answer()]),
        ).run(self.root / "b")
        rows = compare([left, right])
        assert rows[0]["method_id"] != rows[1]["method_id"]

    def test_credentials_in_prompt_are_rejected_before_snapshot(self):
        """Verify credentials in prompt are rejected before snapshot."""
        from easyattrib import OpenAICompatibleModel

        model = OpenAICompatibleModel(
            model="unused",
            base_url="https://invalid.example/v1",
            api_key_env="TEST_KEY",
        )
        with (
            patch.dict(os.environ, {"TEST_KEY": "unique-secret"}),
            pytest.raises(ValueError, match="Active credential appears"),
        ):
            Experiment(
                self.data, AllAtOnce(prompts={"system": "unique-secret"}), model
            ).run(self.root / "secret")
        assert not (self.root / "secret/run.json").exists()
