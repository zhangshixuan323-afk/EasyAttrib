from contextlib import redirect_stdout
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import yaml

from easyattrib import (
    Experiment,
    AllAtOnce,
    SingleErrorTask,
    Case,
    Event,
    Label,
    Prediction,
    ScriptedModel,
    OpenAICompatibleModel,
    demo_dataset,
    status,
    resume,
    export_prompts,
    create_project,
)


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = demo_dataset()

    def tearDown(self):
        self.temp.cleanup()

    def test_full_default_and_explicit_limit(self):
        config = {"dataset": {"name": "whowhen"}, "method": "random", "output": "r"}
        with patch(
            "easyattrib.data_preparation.prepare_dataset", return_value=self.data
        ) as prepare:
            Experiment.from_config(config, base_dir=self.root)
            self.assertIsNone(prepare.call_args.kwargs["limit"])
        config["dataset"]["limit"] = "full"
        with patch("easyattrib.data_preparation.prepare_dataset", return_value=self.data):
            Experiment.from_config(config, base_dir=self.root)
        config["dataset"]["limit"] = 2
        with (
            patch("easyattrib.data_preparation.prepare_dataset", return_value=self.data),
            self.assertRaises(ValueError),
        ):
            Experiment.from_config(config, base_dir=self.root)

    def test_thinking_explicit_mapping_and_unknown_provider(self):
        for mode in ("enabled", "disabled"):
            m = OpenAICompatibleModel(
                model="deepseek-flash", base_url="https://api.deepseek.com", thinking=mode
            )
            self.assertEqual(m.parameters["thinking"], {"type": mode})
            self.assertEqual(m.parameters["max_tokens"], 20000)
        m = OpenAICompatibleModel(model="other", base_url="https://example.test", thinking="auto")
        self.assertNotIn("thinking", m.parameters)
        with self.assertRaises(ValueError):
            OpenAICompatibleModel(
                model="other", base_url="https://example.test", thinking="enabled"
            )

    def test_external_backbone_secret_never_recorded_and_resume(self):
        backbone = self.root / "private.yaml"
        backbone.write_text(
            yaml.safe_dump(
                {
                    "backend": "openai-compatible",
                    "model": "deepseek-flash",
                    "base_url": "https://api.deepseek.com",
                    "api_key": "fixture-secret-123",
                    "thinking": "disabled",
                }
            ),
            encoding="utf-8",
        )
        (self.root / "data.json").write_text(
            json.dumps(
                {
                    "question": "Q",
                    "history": [{"name": "A", "content": "act"}],
                    "mistake_agent": "A",
                    "mistake_step": 0,
                }
            ),
            encoding="utf-8",
        )
        config = {
            "dataset": {"name": "whowhen", "path": "data.json"},
            "method": "all_at_once",
            "model": "private.yaml",
            "output": "r",
        }
        raw = {
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": "Agent Name: A\nStep Number: 0\nReason for Mistake: fixture-secret-123"
                    },
                }
            ]
        }
        seen = []

        def transport(request, timeout):
            seen.append(request)
            return io.BytesIO(json.dumps(raw).encode())

        with (
            patch.dict(os.environ, {"EASYATTRIB_API_KEY": ""}),
            patch("easyattrib.models.urlopen", transport),
        ):
            e = Experiment.from_config(config, base_dir=self.root)
            e.run(progress=False)
            reopened = Experiment.open(e.output)
            reopened.resume(progress=False)
        self.assertEqual(len(seen), 1)
        for path in e.output.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"fixture-secret-123", path.read_bytes())
        self.assertEqual(seen[0].get_header("Authorization"), "Bearer fixture-secret-123")

    def test_metrics_fixed_denominator_and_mae_valid_coverage(self):
        cases = tuple(
            Case(s, tuple(Event(f"e{i * 10}", "A", "act") for i in range(10)))
            for s in ("a", "b", "c")
        )
        labels = {c.id: Label("A", "e0") for c in cases}
        rows = [
            {"sample_id": "a", "status": "ok", "prediction": {"actor": "A", "event_id": "e10"}},
            {"sample_id": "b", "status": "ok", "prediction": {"actor": "A", "event_id": "e50"}},
            {"sample_id": "c", "status": "parse_failed", "prediction": None},
        ]
        m = SingleErrorTask().score(cases, labels, rows)
        self.assertEqual(m["step_mae"], 3)
        self.assertEqual(m["step_mae_n"], 2)
        self.assertEqual(m["step_within_1_accuracy"], 1 / 3)
        self.assertEqual(m["step_within_3_accuracy"], 1 / 3)
        self.assertEqual(m["step_within_5_accuracy"], 2 / 3)
        self.assertIsNone(SingleErrorTask().score(cases, labels, [])["step_mae"])

    def test_unique_reports_metrics_first_and_full_prediction(self):
        long_reason = "UNIQUE_REASON_" * 50
        model = ScriptedModel(
            ["Agent Name: Solver\nStep Number: 1\nReason for Mistake: " + long_reason]
        )
        e = Experiment(self.data, AllAtOnce(), model)
        result = e.run(self.root / "r", progress=False)
        Experiment.open(e.output).resume(progress=False)
        paths = list((e.output / "reports").glob("*.md"))
        self.assertEqual(len(paths), 2)
        for path in paths:
            content = path.read_text(encoding="utf-8")
            self.assertLess(content.index("step_mae"), content.index(long_reason))
        text = io.StringIO()
        from rich.console import Console

        with patch("easyattrib.presentation.console", Console(file=text, width=120)):
            e.run(resume=True)
        self.assertNotIn(long_reason, text.getvalue())
        self.assertNotIn("protocol_id", text.getvalue())
        self.assertIn("Agent accuracy:", text.getvalue())

    def test_status_resume_root_and_complete_prompt_export(self):
        e = Experiment(self.data)
        e.run(self.root / "runs/one", progress=False)
        states = status(root=self.root / "runs", display=False)
        self.assertEqual(states[0]["state"], "completed")
        resume("one", root=self.root / "runs", progress=False)
        files = export_prompts("all_at_once", self.root / "prompts")
        self.assertEqual(set(files), {"system", "user"})
        user = Path(files["user"]).read_text(encoding="utf-8")
        self.assertIn("Agent Name:", user)
        self.assertIn("{{chat_content}}", user)
        self.assertGreater(len(user), 1000)
        with self.assertRaises(FileExistsError):
            export_prompts("all_at_once", self.root / "prompts")

    def test_generated_project_and_foreign_working_directory(self):
        project = create_project(self.root / "project")
        config = yaml.safe_load((project / "baseline.yaml").read_text())
        self.assertEqual(config["dataset"]["limit"], "full")
        backbone = yaml.safe_load((project / "backbone.yaml").read_text())
        self.assertEqual(backbone["parameters"]["max_tokens"], 20000)
        self.assertEqual(backbone["thinking"], "auto")
        (project / "backbone.yaml").write_text("backend: mock\n", encoding="utf-8")
        (project / "sample.json").write_text(
            json.dumps(
                {
                    "question": "Q",
                    "history": [{"name": "A", "content": "act"}],
                    "mistake_agent": "A",
                    "mistake_step": 0,
                }
            ),
            encoding="utf-8",
        )
        config["dataset"] = {"name": "whowhen", "path": "sample.json", "limit": "full"}
        (project / "baseline.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
        result = Experiment.from_config(project / "baseline.yaml").run(progress=False)
        self.assertEqual(result.table()[0]["n"], 1)
        self.assertIn("user.txt", (project / "modified.yaml").read_text())
        with self.assertRaises(FileExistsError):
            create_project(project)
