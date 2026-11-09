import ast
from contextlib import redirect_stdout
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from easyattrib import (
    AllAtOnce,
    StepByStep,
    BinarySearch,
    A2P,
    Experiment,
    Prediction,
    SingleErrorTask,
    ScriptedModel,
    demo_dataset,
    get_method,
    compare,
    configure_method,
    configure_experiment,
    create_method_template,
    export_baseline,
    load_method,
    validate_method,
)
from easyattrib.experiment import implementation_identity
from easyattrib.storage import file_hash
from easyattrib_echo import Echo
from easyattrib_echo.prompts import messages_for, _default_messages

ROOT = Path(__file__).resolve().parents[1]


class Capture:
    def __init__(self, responses, seed=7):
        self.answers = iter(responses)
        self.requests = []
        self.rng = random.Random(seed)

    def chat(self, messages, **parameters):
        self.requests.append((messages, parameters))
        return next(self.answers)


def answer(step=1):
    return f"Agent Name: Solver\nStep Number: {step}\nReason for Mistake: Wrong arithmetic."


class MethodDevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = demo_dataset()
        self.case = self.data.cases[0]

    def tearDown(self):
        self.temp.cleanup()

    def upstream(self, name, responses, *, handcrafted=False):
        path = ROOT / "tests/fixtures/whowhen/utils.py"
        self.assertEqual(
            file_hash(path), "4bb3d5d206b7d044c47109fadac62c7f02b61f0f69696ea0f6b18d21e5cafcfe"
        )
        # Execute the pinned functions, replacing only IO/transport. No upstream dependencies.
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
        cases = [
            (AllAtOnce(), [answer()], 1),
            (StepByStep(), ["unexpected", "1. Yes.\n2. Reason: Wrong arithmetic."], 1),
            (BinarySearch(), ["upper half and lower half", "lower half"], 1),
            (BinarySearch(), ["ambiguous", "ambiguous"], None),
        ]
        for method, replies, expected in cases:
            for handcrafted in (False, True):
                with self.subTest(method=method.name, replies=replies, handcrafted=handcrafted):
                    requests, output = self.upstream(method.name, replies, handcrafted=handcrafted)
                    ctx = Capture(replies)
                    prediction = method.predict(self.case, ctx)
                    self.assertEqual([r[0] for r in ctx.requests], requests)
                    index = next(
                        i for i, e in enumerate(self.case.events) if e.id == prediction.event_id
                    )
                    self.assertIn(f"Step Number: {index}", output)
                    if expected is not None:
                        self.assertEqual(index, expected)

    def test_step_official_unexpected_continues_and_strict_variant_fails(self):
        requests, output = self.upstream("step_by_step", ["Yes", "1. No", "unknown"])
        ctx = Capture(["Yes", "1. No", "unknown"])
        p = StepByStep().predict(self.case, ctx)
        self.assertEqual(p.status, "abstained")
        self.assertEqual([r[0] for r in ctx.requests], requests)
        self.assertIn("No decisive errors", output)
        strict = StepByStep().with_overrides(unexpected_response="error")
        report = validate_method(strict, [self.case], responses={self.case.id: ["Yes"]})
        self.assertFalse(report.ok)

    def test_templates_single_pass_and_label_protocol(self):
        c = replace(
            self.case,
            question="Literal {{ground_truth}}",
            events=(replace(self.case.events[0], text="Literal {{problem}}"),),
        )
        ctx = Capture([answer(0)])
        AllAtOnce().predict(SingleErrorTask().input(c), ctx)
        prompt = ctx.requests[0][0][1]["content"]
        self.assertIn("Literal {{ground_truth}}", prompt)
        self.assertIn("Literal {{problem}}", prompt)
        self.assertNotIn("The Answer for the problem is:", prompt)
        with self.assertRaises(ValueError):
            AllAtOnce(prompts={"user": "{{gold_agent}}"})
        with self.assertRaises(ValueError):
            AllAtOnce(prompts={"unknown": "x"})

    def test_prompt_file_snapshot_and_resume_rejection(self):
        prompt = self.root / "system.txt"
        prompt.write_text("First instruction", encoding="utf-8")
        spec = {"name": "all_at_once", "prompt_files": {"system": "system.txt"}, "variant": "mine"}
        first = configure_method(spec, base_dir=self.root)
        result = Experiment(self.data, first, ScriptedModel([answer()])).run(self.root / "run")
        self.assertEqual(
            result.run["method"]["configuration"]["prompts"]["system"], "First instruction"
        )
        prompt.write_text("Second instruction", encoding="utf-8")
        second = configure_method(spec, base_dir=self.root)
        with self.assertRaises(ValueError):
            Experiment(self.data, second, ScriptedModel([answer()])).run(
                self.root / "run", resume=True
            )
        self.assertEqual(first.prompt_templates()["system"], "First instruction")

    def test_echo_messages_preserved_and_parameters_change_call_count(self):
        c = Echo().prepare_context(self.case)
        for role in Echo().roles:
            for phase in ("agent", "step"):
                self.assertEqual(messages_for(c, role, phase), _default_messages(c, role, phase))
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
        method = Echo().with_overrides(roles=("general",), temperatures=(0.2,), top_p=0.7)
        method.predict(self.case, ctx)
        self.assertEqual(len(ctx.requests), 2)
        self.assertEqual([p for _, p in ctx.requests], [{"temperature": 0.2, "top_p": 0.7}] * 2)

    def test_export_all_six_methods_has_same_requests_and_predictions(self):
        for name in ("random", "all_at_once", "step_by_step", "binary_search", "a2p", "echo"):
            with self.subTest(name=name):
                method = get_method(name)
                path = export_baseline(method, self.root / name)
                exported = load_method(str(path) + ":Method")
                from easyattrib import MockModel

                # A capture transport can drive both methods through identical responses.
                class MockCapture(Capture):
                    def chat(self, messages, **parameters):
                        self.requests.append((messages, parameters))
                        return MockModel().complete(messages, **parameters).text

                left, right = MockCapture([]), MockCapture([])
                self.assertEqual(
                    method.predict(self.case, left), exported.predict(self.case, right)
                )
                self.assertEqual(left.requests, right.requests)
                self.assertTrue((path / "WhoWhen-MIT.txt").is_file())
                self.assertTrue(exported.origin)
                with self.assertRaises(FileExistsError):
                    export_baseline(method, path)

    def test_template_load_config_and_compare(self):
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
        self.assertEqual(result.table()[0]["joint_accuracy"], 1)
        config["method"] = "random"
        config["output"] = "baseline"
        baseline = configure_experiment(config, base_dir=self.root).run()
        self.assertEqual(len(compare([result, baseline])), 2)
        with self.assertRaises(FileExistsError):
            create_method_template(self.root / "my_method.py")

    def test_validation_invalid_native_event_and_missing_responses(self):
        report = validate_method(AllAtOnce(), [self.case])
        self.assertFalse(report.ok)
        self.assertIn("scripted responses", report.errors[0])

        class Invalid:
            name, version = "invalid", "1"

            def configuration(self):
                return {}

            def predict(self, case, ctx):
                return Prediction("Solver", "not-an-event")

        self.assertFalse(validate_method(Invalid(), [self.case]).ok)

    def test_export_code_and_declared_resource_identity(self):
        path = export_baseline("a2p", self.root / "exported")
        method = load_method(str(path) + ":Method")
        before = implementation_identity(method)
        source = path / "a2p_prompt.py"
        source.write_text(
            source.read_text(encoding="utf-8") + "\n# changed helper\n", encoding="utf-8"
        )
        self.assertNotEqual(before, implementation_identity(method))

    def test_variants_with_same_name_have_distinct_report_ids(self):
        left = Experiment(self.data, AllAtOnce(), ScriptedModel([answer()])).run(self.root / "a")
        right = Experiment(
            self.data,
            AllAtOnce(prompts={"system": "Different instruction"}),
            ScriptedModel([answer()]),
        ).run(self.root / "b")
        rows = compare([left, right])
        self.assertNotEqual(rows[0]["method_id"], rows[1]["method_id"])

    def test_credentials_in_prompt_are_rejected_before_snapshot(self):
        from easyattrib import OpenAICompatibleModel

        model = OpenAICompatibleModel(
            model="unused", base_url="https://invalid.example/v1", api_key_env="TEST_KEY"
        )
        with patch.dict(os.environ, {"TEST_KEY": "unique-secret"}):
            with self.assertRaises(ValueError):
                Experiment(self.data, AllAtOnce(prompts={"system": "unique-secret"}), model).run(
                    self.root / "secret"
                )
        self.assertFalse((self.root / "secret/run.json").exists())
