import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from easyattrib import (
    AllAtOnce,
    Case,
    Event,
    Experiment,
    Label,
    OpenAICompatibleModel,
    ScriptedModel,
    SingleErrorTask,
    create_project,
    demo_dataset,
    export_prompts,
    resume,
    status,
)


class FeedbackTests(unittest.TestCase):
    """Verify feedback behavior with isolated offline inputs."""

    def setUp(self):
        """Create isolated test inputs and a temporary output directory."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = demo_dataset()

    def tearDown(self):
        """Remove the temporary files created by the test."""
        self.temp.cleanup()

    def test_full_default_and_explicit_limit(self):
        """Verify full default and explicit limit."""
        config = {"dataset": {"name": "whowhen"}, "method": "random", "output": "r"}
        with patch(
            "easyattrib.data_preparation.prepare_dataset", return_value=self.data
        ) as prepare:
            Experiment.from_config(config, base_dir=self.root)
            assert prepare.call_args.kwargs["limit"] is None
        config["dataset"]["limit"] = "full"
        with patch(
            "easyattrib.data_preparation.prepare_dataset", return_value=self.data
        ):
            Experiment.from_config(config, base_dir=self.root)
        config["dataset"]["limit"] = 2
        with (
            patch(
                "easyattrib.data_preparation.prepare_dataset", return_value=self.data
            ),
            pytest.raises(ValueError, match="Requested 2 samples; only 1 available"),
        ):
            Experiment.from_config(config, base_dir=self.root)

    def test_thinking_explicit_mapping_and_unknown_provider(self):
        """Verify thinking explicit mapping and unknown provider."""
        for mode in ("enabled", "disabled"):
            m = OpenAICompatibleModel(
                model="deepseek-flash",
                base_url="https://api.deepseek.com",
                thinking=mode,
            )
            assert m.parameters["thinking"] == {"type": mode}
            assert m.parameters["max_tokens"] == 20000
        m = OpenAICompatibleModel(
            model="other", base_url="https://example.test", thinking="auto"
        )
        assert "thinking" not in m.parameters
        with pytest.raises(
            ValueError, match="Explicit thinking mapping is not registered"
        ):
            OpenAICompatibleModel(
                model="other", base_url="https://example.test", thinking="enabled"
            )

    def test_external_backbone_secret_never_recorded_and_resume(self):
        """Verify external backbone secret never recorded and resume."""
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
                        "content": (
                            "Agent Name: A\nStep Number: 0\nReason for Mistake: "
                            "fixture-secret-123"
                        )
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
        assert len(seen) == 1
        for path in e.output.rglob("*"):
            if path.is_file():
                assert b"fixture-secret-123" not in path.read_bytes()
        assert seen[0].get_header("Authorization") == "Bearer fixture-secret-123"

    def test_metrics_fixed_denominator_and_mae_valid_coverage(self):
        """Verify metrics fixed denominator and mae valid coverage."""
        cases = tuple(
            Case(s, tuple(Event(f"e{i * 10}", "A", "act") for i in range(10)))
            for s in ("a", "b", "c")
        )
        labels = {c.id: Label("A", "e0") for c in cases}
        rows = [
            {
                "sample_id": "a",
                "status": "ok",
                "prediction": {"actor": "A", "event_id": "e10"},
            },
            {
                "sample_id": "b",
                "status": "ok",
                "prediction": {"actor": "A", "event_id": "e50"},
            },
            {"sample_id": "c", "status": "parse_failed", "prediction": None},
        ]
        m = SingleErrorTask().score(cases, labels, rows)
        assert m["step_mae"] == 3
        assert m["step_mae_n"] == 2
        assert m["step_within_1_accuracy"] == 1 / 3
        assert m["step_within_3_accuracy"] == 1 / 3
        assert m["step_within_5_accuracy"] == 2 / 3
        assert SingleErrorTask().score(cases, labels, [])["step_mae"] is None

    def test_unique_reports_metrics_first_and_full_prediction(self):
        """Verify unique reports metrics first and full prediction."""
        long_reason = "UNIQUE_REASON_" * 50
        model = ScriptedModel(
            ["Agent Name: Solver\nStep Number: 1\nReason for Mistake: " + long_reason]
        )
        e = Experiment(self.data, AllAtOnce(), model)
        e.run(self.root / "r", progress=False)
        Experiment.open(e.output).resume(progress=False)
        paths = list((e.output / "reports").glob("*.md"))
        assert len(paths) == 2
        for path in paths:
            content = path.read_text(encoding="utf-8")
            assert content.index("step_mae") < content.index(long_reason)
        text = io.StringIO()
        from rich.console import Console

        with patch("easyattrib.presentation.console", Console(file=text, width=120)):
            e.run(resume=True)
        assert long_reason not in text.getvalue()
        assert "protocol_id" not in text.getvalue()
        assert "Agent accuracy:" in text.getvalue()

    def test_status_resume_root_and_complete_prompt_export(self):
        """Verify status resume root and complete prompt export."""
        e = Experiment(self.data)
        e.run(self.root / "runs/one", progress=False)
        states = status(root=self.root / "runs", display=False)
        assert states[0]["state"] == "completed"
        resume("one", root=self.root / "runs", progress=False)
        files = export_prompts("all_at_once", self.root / "prompts")
        assert set(files) == {"system", "user"}
        user = Path(files["user"]).read_text(encoding="utf-8")
        assert "Agent Name:" in user
        assert "{{chat_content}}" in user
        assert len(user) > 1000
        with pytest.raises(FileExistsError):
            export_prompts("all_at_once", self.root / "prompts")

    def test_generated_project_and_foreign_working_directory(self):
        """Verify generated project and foreign working directory."""
        project = create_project(self.root / "project")
        config = yaml.safe_load((project / "baseline.yaml").read_text())
        assert config["dataset"]["limit"] == "full"
        backbone = yaml.safe_load((project / "backbone.yaml").read_text())
        assert backbone["parameters"]["max_tokens"] == 20000
        assert backbone["thinking"] == "auto"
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
        assert result.table()[0]["n"] == 1
        assert "user.txt" in (project / "modified.yaml").read_text()
        with pytest.raises(FileExistsError):
            create_project(project)
