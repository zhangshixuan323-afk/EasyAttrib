import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import chdir, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from easyattrib import Experiment, MockModel, __version__, create_method_template
from easyattrib.cli import UsageError, apply_overrides, main
from easyattrib.models import ModelError
from easyattrib.storage import read_jsonl, run_lock

ROOT = Path(__file__).resolve().parents[1]
METHODS = (
    "random",
    "all_at_once",
    "step_by_step",
    "binary_search",
    "a2p",
    "echo",
    "falat",
    "afa",
)
NETWORK_GUARD = (
    "import socket\n"
    "def _blocked(*args, **kwargs):\n"
    "    raise AssertionError('CLI subprocess tests cannot use network')\n"
    "socket.socket.connect = _blocked\n"
)


def invoke(*args, cwd):
    """Run the CLI in-process and capture its exit code, stdout and stderr."""
    out, err = io.StringIO(), io.StringIO()
    with chdir(cwd), redirect_stdout(out), redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


def subprocess_env():
    """Use the source tree and repository-local dependencies in a child process."""
    env = dict(os.environ)
    paths = [str(ROOT / "src"), str(ROOT / ".tools")]
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(paths)
    env.pop("PYTHONIOENCODING", None)
    return env


def write_datasets(root):
    """Write small local files in the native format of each dataset adapter."""
    whowhen = root / "data" / "whowhen"
    whowhen.mkdir(parents=True)
    for index, (actor, step) in enumerate((("A", 0), ("B", 1))):
        (whowhen / f"{index}.json").write_text(
            json.dumps(
                {
                    "question": f"Question {index}",
                    "history": [
                        {"name": "A", "role": "assistant", "content": "plan"},
                        {"name": "B", "role": "assistant", "content": "act"},
                    ],
                    "mistake_agent": actor,
                    "mistake_step": step,
                    "ground_truth": "answer",
                }
            ),
            encoding="utf-8",
        )
    tracer = root / "data" / "tracertraj.zip"
    with zipfile.ZipFile(tracer, "w") as archive:
        rows = [
            {
                "question": f"Question {index}",
                "history": [
                    {"name": "A", "role": "assistant", "step": 11, "content": "plan"},
                    {"name": "B", "role": "assistant", "step": 24, "content": "act"},
                ],
                "mistake_agent": "B",
                "mistake_step": "24",
                "ground_truth": "answer",
            }
            for index in range(2)
        ]
        archive.writestr(
            "release/math/test.jsonl", "".join(json.dumps(r) + "\n" for r in rows)
        )
    elephant = root / "data" / "traceelephant.zip"
    with zipfile.ZipFile(elephant, "w") as archive:
        for name in ("a", "b"):
            archive.writestr(
                f"data/{name}/trace_metadata.json",
                json.dumps(
                    {
                        "task_instruction": f"Task {name}",
                        "mistake_agent": "Planner",
                        "mistake_step": "7",
                        "agent_system_intro": "Planner and Worker",
                        "agent_configuration": {},
                        "ground_truth": "answer",
                    }
                ),
            )
            archive.writestr(
                f"data/{name}/step_records.json",
                json.dumps(
                    [
                        {
                            "step_id": 7,
                            "agent_name": "Planner",
                            "input": {"messages": [{"role": "user", "content": "in"}]},
                            "output": {"text": "plan"},
                        },
                        {
                            "step_id": 8,
                            "agent_name": "Worker",
                            "input": {"messages": [{"role": "user", "content": "in"}]},
                            "output": {"text": "work"},
                        },
                    ]
                ),
            )
    return {
        "whowhen": "data/whowhen",
        "tracertraj": "data/tracertraj.zip",
        "traceelephant": "data/traceelephant.zip",
    }


def comparable(directory):
    """Read run records without timing, paths and other execution-only fields."""
    directory = Path(directory)
    run = json.loads((directory / "run.json").read_text(encoding="utf-8"))
    predictions = sorted(
        (
            {k: v for k, v in row.items() if k != "elapsed_seconds"}
            for row in read_jsonl(directory / "predictions.jsonl")
        ),
        key=lambda row: (row["repeat"], row["sample_id"]),
    )
    calls = [
        {k: v for k, v in row.items() if k not in {"time", "elapsed_seconds"}}
        for row in read_jsonl(directory / "calls.jsonl")
    ]
    return {
        "fingerprint": run["fingerprint"],
        "protocol_id": run["protocol_id"],
        "protocol": run["protocol"],
        "method": run["method"],
        "cases": (directory / "cases.json").read_bytes(),
        "labels": (directory / "labels.json").read_bytes(),
        "predictions": predictions,
        "calls": calls,
        "metrics": json.loads((directory / "metrics.json").read_text("utf-8")),
    }


class _Workspace(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name) / "中文 目录"
        self.base.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def demo(self, name="演示 项目"):
        code, _, err = invoke("init", name, "--template", "demo", cwd=self.base)
        assert code == 0, err
        return self.base / name


class CliBasicsTests(_Workspace):
    """Verify help, version, initialization, options and usage errors."""

    def test_version_help_and_no_command(self):
        """Verify version, help and the bare command print usable text."""
        code, out, _ = invoke("--version", cwd=self.base)
        assert code == 0
        assert out.strip() == f"easyattrib {__version__}"
        code, out, _ = invoke("version", "--json", cwd=self.base)
        assert code == 0
        assert json.loads(out)["version"] == __version__
        code, out, _ = invoke("--help", cwd=self.base)
        assert code == 0
        for word in ("run", "status", "resume", "compare", "report", "Exit codes"):
            assert word in out
        code, out, _ = invoke("run", "--help", cwd=self.base)
        assert code == 0
        assert "--no-retry-failed" in out
        assert "downloaded" in out
        code, out, _ = invoke(cwd=self.base)
        assert code == 0
        assert "usage: easyattrib" in out

    def test_usage_errors_are_exit_code_two_and_json_when_requested(self):
        """Verify argument errors return 2 and keep JSON output parseable."""
        code, out, err = invoke("nonsense", cwd=self.base)
        assert code == 2
        assert out == ""
        assert "invalid choice" in err
        code, out, _ = invoke("run", "--resume", "maybe", "--json", cwd=self.base)
        assert code == 2
        document = json.loads(out)
        assert document["ok"] is False
        assert document["error"]["category"] == "usage"
        code, _, err = invoke("run", cwd=self.base)
        assert code == 2
        assert "-c CONFIG" in err

    def test_init_templates_and_existing_directory(self):
        """Verify both templates and the refusal to reuse a directory."""
        project = self.demo()
        assert (project / "demo.yaml").is_file()
        assert len(list((project / "data/synthetic").glob("*.json"))) == 2
        code, out, _ = invoke("init", "baseline", "--json", cwd=self.base)
        assert code == 0
        document = json.loads(out)
        files = set(document["files"])
        assert {"backbone.yaml", "README.md"} <= files
        assert "baseline.yaml" not in files
        assert (self.base / "baseline/reports").is_dir()
        assert "easyattrib run" in (self.base / "baseline/README.md").read_text()
        code, out, err = invoke("init", "baseline", "--json", cwd=self.base)
        assert code == 2
        assert json.loads(out)["error"]["type"] == "FileExistsError"
        assert "already exists" in err

    def test_baseline_template_requires_model_before_data_preparation(self):
        """Verify the placeholder model fails before any dataset download."""
        invoke("init", "project", cwd=self.base)
        invoke(
            "experiment",
            "new",
            "baseline",
            "--dataset",
            "whowhen",
            "--method",
            "all_at_once",
            cwd=self.base / "project",
        )
        with patch("easyattrib.data_preparation._prepare_dataset") as prepare:
            code, _, err = invoke(
                "run", "-c", "baseline.yaml", cwd=self.base / "project"
            )
        assert code == 2
        assert "Fill in model" in err
        prepare.assert_not_called()

    def test_experiment_generation_and_placeholder_errors(self):
        """Verify safe generation, editable defaults and actionable errors."""
        project = self.demo()
        code, _, err = invoke("experiment", "new", "trial", cwd=project)
        assert code == 0, err
        code, _, err = invoke("run", "-c", "trial.yaml", cwd=project)
        assert code == 2
        assert "Fill in dataset.name" in err
        before = (project / "trial.yaml").read_bytes()
        assert invoke("experiment", "new", "trial", cwd=project)[0] == 2
        assert (project / "trial.yaml").read_bytes() == before
        for name in ("../escape", "backbone", "NUL"):
            assert invoke("experiment", "new", name, cwd=project)[0] == 2
        assert (
            invoke(
                "experiment",
                "new",
                "bad",
                "--dataset",
                "tracertraj",
                "--subset",
                "Hand-Crafted",
                cwd=project,
            )[0]
            == 2
        )
        assert not (project / "bad.yaml").exists()
        for dataset in ("whowhen", "tracertraj", "traceelephant", "whowhen_pro"):
            assert (
                invoke(
                    "experiment",
                    "new",
                    dataset,
                    "--dataset",
                    dataset,
                    "--method",
                    "a2p",
                    cwd=project,
                )[0]
                == 0
            )
            config = yaml.safe_load((project / f"{dataset}.yaml").read_text())
            assert config["dataset"]["limit"] == 20
            assert config["experiment"]["repeats"] == 1
            assert ("subset" in config["dataset"]) == (dataset == "whowhen")
        for method in METHODS:
            code, _, err = invoke(
                "experiment",
                "new",
                f"m-{method}",
                "--dataset",
                "whowhen_pro",
                "--method",
                method,
                cwd=project,
            )
            assert code == 0, (method, err)
            config = yaml.safe_load((project / f"m-{method}.yaml").read_text())
            assert config["method"] == method
            assert config["dataset"]["name"] == "whowhen_pro"
        assert invoke("recipe", "list", cwd=project)[0] == 2

    def test_saved_metrics_read_and_recompute(self):
        """Verify metrics show is read-only and recompute repairs stale metrics."""
        project = self.demo()
        assert invoke("run", "-c", "demo.yaml", "--quiet", cwd=project)[0] == 0
        path = project / "runs/demo/metrics.json"
        expected = json.loads(path.read_text())
        path.write_text('{"stale": true}')
        code, out, _ = invoke("metrics", "show", "runs/demo", "--json", cwd=project)
        assert code == 0
        assert json.loads(out)["runs"][0]["metrics"] == {"stale": True}
        assert json.loads(path.read_text()) == {"stale": True}
        assert invoke("metrics", "recompute", "runs/demo", cwd=project)[0] == 0
        assert json.loads(path.read_text()) == expected

    def test_options_share_list_options(self):
        """Verify option queries reuse list_options in both output modes."""
        code, out, _ = invoke("options", "--json", cwd=self.base)
        assert code == 0
        options = json.loads(out)["options"]
        assert set(options) >= {"dataset", "method", "model", "task", "experiment"}
        code, out, _ = invoke(
            "options", "method", "--method", "echo", "--json", cwd=self.base
        )
        fields = json.loads(out)["options"]["parameters"]["fields"]
        assert fields["threshold"]["default"] == 0.3
        code, out, _ = invoke("options", "task", cwd=self.base)
        assert code == 0
        assert "reveal_answer" in out
        code, _, err = invoke("options", "dataset", "--method", "echo", cwd=self.base)
        assert code == 2
        assert "method= requires" in err


class CliOverrideTests(unittest.TestCase):
    """Verify dotted configuration overrides."""

    def test_override_values_and_rejections(self):
        """Verify YAML typing, nesting, immutability and rejected keys."""
        config = {"dataset": {"name": "whowhen"}, "method": "random", "model": "b.yml"}
        result = apply_overrides(
            config,
            [
                "dataset.limit=2",
                "task.reveal_answer=false",
                "dataset.sample_ids=[a, b]",
                "method={name: a2p}",
                'experiment.seed="7"',
            ],
        )
        assert result["dataset"] == {
            "name": "whowhen",
            "limit": 2,
            "sample_ids": ["a", "b"],
        }
        assert result["task"]["reveal_answer"] is False
        assert result["method"] == {"name": "a2p"}
        assert result["experiment"]["seed"] == "7"
        assert config["dataset"] == {"name": "whowhen"}
        for bad in ("output=x", "resume=true", "dataset", "1x=2", "model.timeout=3"):
            with self.subTest(bad=bad), pytest.raises(UsageError):
                apply_overrides(config, [bad])


class CliRunTests(_Workspace):
    """Verify run, status, resume, compare and report on the offline demo."""

    def test_output_modes_keep_stdout_machine_readable(self):
        """Verify human, JSON and quiet modes route text to the right stream."""
        project = self.demo()
        code, out, err = invoke("run", "-c", "demo.yaml", cwd=project)
        assert code == 0, err
        assert "Agent accuracy" in out
        assert "Run directory" in out
        code, out, err = invoke(
            "run", "-c", "demo.yaml", "--output", "runs/j", "--json", cwd=project
        )
        assert code == 0, err
        document = json.loads(out)
        assert document["schema"] == "easyattrib.cli/1"
        assert document["ok"] is True
        assert document["status"]["state"] == "completed"
        assert Path(document["report"]).is_file()
        assert "Agent accuracy" in err
        code, out, err = invoke(
            "run", "-c", "demo.yaml", "--output", "runs/q", "--quiet", cwd=project
        )
        assert (code, out, err) == (0, "", "")
        code, out, err = invoke(
            "run",
            "-c",
            "demo.yaml",
            "--output",
            "runs/jq",
            "--json",
            "--quiet",
            cwd=project,
        )
        assert code == 0
        assert err == ""
        assert json.loads(out)["ok"] is True

    def test_existing_output_and_resume_flag_inheritance(self):
        """Verify existing directories and the three resume values."""
        project = self.demo()
        assert invoke("run", "-c", "demo.yaml", "--quiet", cwd=project)[0] == 0
        code, _, err = invoke("run", "-c", "demo.yaml", cwd=project)
        assert code == 2
        assert "easyattrib resume" in err
        code, out, _ = invoke(
            "run", "-c", "demo.yaml", "--resume", "auto", "--json", cwd=project
        )
        assert code == 0
        assert json.loads(out)["status"]["recorded_samples"] == 2
        config = yaml.safe_load((project / "demo.yaml").read_text(encoding="utf-8"))
        config["resume"] = "auto"
        (project / "demo.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
        assert invoke("run", "-c", "demo.yaml", "--quiet", cwd=project)[0] == 0
        code, _, err = invoke(
            "run", "-c", "demo.yaml", "--resume", "false", cwd=project
        )
        assert code == 2
        assert "Output exists" in err
        (project / "runs/plain").mkdir()
        code, _, err = invoke(
            "run", "-c", "demo.yaml", "--output", "runs/plain", cwd=project
        )
        assert code == 2
        assert "without run.json" in err
        assert list((project / "runs/plain").iterdir()) == []

    def test_path_bases(self):
        """Verify command paths use the current folder and config paths do not."""
        project = self.demo()
        elsewhere = self.base / "其他 工作目录"
        elsewhere.mkdir()
        config = project / "demo.yaml"
        code, out, _ = invoke("run", "-c", config, "--quiet", cwd=elsewhere)
        assert code == 0
        assert (project / "runs/demo/run.json").is_file()
        assert not (elsewhere / "runs").exists()
        code, out, _ = invoke(
            "run", "-c", config, "--output", "相对 输出", "--json", cwd=elsewhere
        )
        assert code == 0
        assert Path(json.loads(out)["output"]) == (elsewhere / "相对 输出").resolve()
        code, out, _ = invoke(
            "run", "-c", config, "--set", "output=x", "--json", cwd=elsewhere
        )
        assert code == 2
        assert "dedicated option" in json.loads(out)["error"]["message"]
        moved = self.base / "moved data"
        (project / "data/synthetic").rename(moved)
        code, out, _ = invoke(
            "run",
            "-c",
            config,
            "--set",
            f"dataset.path={moved.name}",
            "--output",
            "relative-miss",
            "--json",
            cwd=self.base,
        )
        assert code == 2, out
        code, out, _ = invoke(
            "run",
            "-c",
            config,
            "--set",
            "dataset.path=../moved data",
            "--output",
            "relative-hit",
            "--json",
            cwd=elsewhere,
        )
        assert code == 0, out

    def test_changed_configuration_is_rejected_on_resume(self):
        """Verify resume with the original overrides passes and changes fail."""
        project = self.demo()
        args = ("-c", "demo.yaml", "--set", "experiment.seed=5")
        assert invoke("run", *args, "--quiet", cwd=project)[0] == 0
        assert invoke("resume", *args, "--quiet", cwd=project)[0] == 0
        code, out, err = invoke(
            "resume",
            "-c",
            "demo.yaml",
            "--set",
            "experiment.seed=6",
            "--json",
            cwd=project,
        )
        assert code == 2
        assert "changed" in json.loads(out)["error"]["message"]
        code, _, err = invoke(
            "resume", "-c", "demo.yaml", "--set", "dataset.limit=1", cwd=project
        )
        assert code == 2
        code, _, err = invoke("resume", "runs/demo", "-c", "demo.yaml", cwd=project)
        assert code == 2
        assert "either RUN_DIR or -c CONFIG" in err
        code, _, err = invoke("resume", "runs/missing", cwd=project)
        assert code == 2

    def test_status_resume_by_directory_compare_and_report(self):
        """Verify the management commands on saved runs."""
        project = self.demo()
        code, out, _ = invoke("status", "--json", cwd=project)
        assert code == 0
        assert json.loads(out)["runs"] == []
        invoke("run", "-c", "demo.yaml", "--quiet", cwd=project)
        invoke(
            "run",
            "-c",
            "demo.yaml",
            "--set",
            "method=random",
            "--output",
            "runs/random",
            "--quiet",
            cwd=project,
        )
        code, out, _ = invoke("status", "--json", cwd=project)
        states = json.loads(out)["runs"]
        assert [s["state"] for s in states] == ["completed", "completed"]
        code, out, _ = invoke("status", "-c", "demo.yaml", "--json", cwd=project)
        assert len(json.loads(out)["runs"]) == 1
        code, out, _ = invoke("status", "runs/demo", cwd=project)
        assert "Status: completed" in out
        assert invoke("status", "runs/none", cwd=project)[0] == 2
        (project / "demo.yaml").unlink()
        moved = project / "data"
        moved.rename(project / "gone")
        code, out, _ = invoke("resume", "runs/demo", "--json", cwd=project)
        assert code == 0
        assert json.loads(out)["status"]["recorded_samples"] == 2
        code, out, _ = invoke(
            "compare", "runs", "--out", "对比 结果.md", "--json", cwd=project
        )
        assert code == 0
        rows = json.loads(out)["rows"]
        assert [r["method"] for r in rows] == ["all_at_once", "random"]
        assert (project / "对比 结果.md").read_text(encoding="utf-8").startswith("|")
        code, _, err = invoke("compare", "runs", "--out", "对比 结果.md", cwd=project)
        assert code == 2
        assert "--force" in err
        assert (
            invoke(
                "compare",
                "runs",
                "--out",
                "对比 结果.md",
                "--force",
                "--quiet",
                cwd=project,
            )[0]
            == 0
        )
        code, _, _ = invoke("compare", "runs", "runs/demo", cwd=project)
        assert code == 2
        for kind, suffix in (
            ("metrics", ".md"),
            ("metrics", ".csv"),
            ("html", ".html"),
        ):
            code, out, _ = invoke(
                "report", "runs/demo", "--out", "报告" + suffix, "--json", cwd=project
            )
            assert code == 0
            assert json.loads(out)["kind"] == kind
            assert (project / ("报告" + suffix)).is_file()
        code, out, _ = invoke("report", "runs/demo", "--json", cwd=project)
        report = Path(json.loads(out)["report"])
        assert report.parent == (project / "runs/demo/reports").resolve()
        assert "Sample / repeat" in report.read_text(encoding="utf-8")
        assert invoke("report", "runs/demo", "--out", "x.txt", cwd=project)[0] == 2

    def test_incompatible_protocols_are_not_compared(self):
        """Verify strict comparison rejects different evaluation protocols."""
        project = self.demo()
        invoke("run", "-c", "demo.yaml", "--quiet", cwd=project)
        invoke(
            "run",
            "-c",
            "demo.yaml",
            "--set",
            "dataset.limit=1",
            "--output",
            "runs/one",
            "--quiet",
            cwd=project,
        )
        code, out, err = invoke("compare", "runs", "--json", cwd=project)
        assert code == 2
        assert "identical protocols" in json.loads(out)["error"]["message"]
        assert "Hint:" in err


class CliRecoveryTests(_Workspace):
    """Verify boolean inheritance, failures, interruption and lock release."""

    def failing_project(self, name, **flags):
        """Create a demo whose first model request fails as a known error."""
        project = self.demo(name)
        config = yaml.safe_load((project / "demo.yaml").read_text(encoding="utf-8"))
        config["experiment"]["retries"] = 0
        config.update(flags)
        (project / "demo.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
        with patch.object(
            MockModel, "complete", side_effect=ModelError("Model HTTP 429")
        ):
            code, out, _ = invoke("run", "-c", "demo.yaml", "--json", cwd=project)
        assert code == 3
        document = json.loads(out)
        assert document["ok"] is False
        assert document["status"]["state"] == "needs_attention"
        return project

    def test_retry_failed_omitted_true_and_false(self):
        """Verify omitted flags inherit config while explicit false overrides it."""
        project = self.failing_project("默认")
        with patch.object(MockModel, "complete", wraps=MockModel().complete) as call:
            assert invoke("resume", "-c", "demo.yaml", "--quiet", cwd=project)[0] == 3
            assert call.call_count == 0
            code, _, _ = invoke(
                "resume", "runs/demo", "--retry-failed", "--quiet", cwd=project
            )
            assert code == 0
            assert call.call_count == 2
        project = self.failing_project("配置 重试", retry_failed=True)
        with patch.object(MockModel, "complete", wraps=MockModel().complete) as call:
            code, _, _ = invoke(
                "resume",
                "-c",
                "demo.yaml",
                "--no-retry-failed",
                "--quiet",
                cwd=project,
            )
            assert code == 3
            assert call.call_count == 0
            assert invoke("resume", "-c", "demo.yaml", "--quiet", cwd=project)[0] == 0
            assert call.call_count == 2

    def test_interrupt_releases_lock_and_never_resends_unconfirmed(self):
        """Verify Ctrl+C exits 130, keeps records and needs explicit replay."""
        project = self.demo()
        with patch.object(MockModel, "complete", side_effect=KeyboardInterrupt):
            code, out, err = invoke("run", "-c", "demo.yaml", "--json", cwd=project)
        assert code == 130
        document = json.loads(out)
        assert document["error"]["type"] == "interrupted"
        assert document["status"]["unconfirmed_requests"] == 1
        assert "--replay-uncertain" in err
        with run_lock(project / "runs/demo"):
            pass
        code, out, _ = invoke("status", "runs/demo", "--json", cwd=project)
        assert json.loads(out)["runs"][0]["state"] == "needs_attention"
        with patch.object(MockModel, "complete", wraps=MockModel().complete) as call:
            code, out, _ = invoke("resume", "runs/demo", "--json", cwd=project)
            assert code == 3
            assert call.call_count == 1  # Only the never-started second sample.
            assert json.loads(out)["status"]["state"] == "needs_attention"
            code, _, _ = invoke(
                "resume", "runs/demo", "--retry-failed", "--quiet", cwd=project
            )
            assert code == 3
            assert call.call_count == 1
            code, _, _ = invoke(
                "resume",
                "runs/demo",
                "--retry-failed",
                "--replay-uncertain",
                "--quiet",
                cwd=project,
            )
            assert code == 0
            assert call.call_count == 2

    def test_interrupt_before_run_and_runtime_errors(self):
        """Verify interruption in data preparation and a held lock."""
        project = self.demo()
        with patch(
            "easyattrib.configuration._prepare_configured_dataset",
            side_effect=KeyboardInterrupt,
        ):
            code, out, err = invoke("run", "-c", "demo.yaml", "--json", cwd=project)
        assert code == 130
        assert json.loads(out)["error"]["category"] == "interrupted"
        assert not (project / "runs/demo").exists()
        invoke("run", "-c", "demo.yaml", "--quiet", cwd=project)
        with run_lock(project / "runs/demo"):
            code, out, err = invoke("report", "runs/demo", "--json", cwd=project)
        assert code == 1
        assert "Another process" in json.loads(out)["error"]["message"]
        code, _, err = invoke(
            "report", "runs/demo", "--traceback", "--out", "a.txt", cwd=project
        )
        assert "Traceback" in err


class CliDataPreparationTests(_Workspace):
    """Verify data preparation output follows the selected output mode."""

    def test_automatic_preparation_output_modes(self):
        """Verify download messages never reach stdout in JSON mode."""
        body = json.dumps(
            {
                "question": "Q",
                "history": [{"name": "A", "content": "act"}],
                "mistake_agent": "A",
                "mistake_step": 0,
            }
        ).encode()
        catalog = {
            "revision": "test-revision",
            "files": {
                f"Who&When/Algorithm-Generated/{i}.json": hashlib.sha256(
                    body
                ).hexdigest()
                for i in range(3)
            },
        }
        (self.base / "auto.yaml").write_text(
            yaml.safe_dump(
                {
                    "dataset": {"name": "whowhen", "limit": 2, "cache_dir": "缓存"},
                    "method": "random",
                    "output": "runs/auto",
                }
            ),
            encoding="utf-8",
        )
        with (
            patch("easyattrib.data_preparation._catalog", return_value=catalog),
            patch(
                "easyattrib.data_preparation.urlopen",
                side_effect=lambda *a, **k: io.BytesIO(body),
            ),
        ):
            code, out, err = invoke("run", "-c", "auto.yaml", "--json", cwd=self.base)
            assert code == 0, err
            assert json.loads(out)["status"]["total_samples"] == 2
            assert "Selected samples: 2" in err
            code, out, _ = invoke(
                "run", "-c", "auto.yaml", "--output", "runs/human", cwd=self.base
            )
            assert code == 0
            assert "Selected samples: 2" in out
            code, out, err = invoke(
                "run",
                "-c",
                "auto.yaml",
                "--output",
                "runs/q",
                "--quiet",
                cwd=self.base,
            )
            assert (code, out, err) == (0, "", "")


class CliEquivalenceTests(_Workspace):
    """Verify CLI and Python API produce identical records for one config."""

    def test_three_adapters_and_eight_methods_match_python_api(self):
        """Verify inputs, requests, predictions and scores for 24 combinations."""
        paths = write_datasets(self.base)
        for dataset, path in paths.items():
            for method in METHODS:
                with self.subTest(dataset=dataset, method=method):
                    name = f"{dataset}-{method}"
                    config = self.base / f"{name}.yaml"
                    config.write_text(
                        yaml.safe_dump(
                            {
                                "dataset": {"name": dataset, "path": path},
                                "method": method,
                                "model": {"backend": "mock"},
                                "experiment": {"seed": 3},
                                "output": f"cli/{name}",
                            }
                        ),
                        encoding="utf-8",
                    )
                    api = Experiment.from_config(config).run(
                        self.base / "api" / name, progress=False
                    )
                    code, out, err = invoke(
                        "run", "-c", config.name, "--json", cwd=self.base
                    )
                    state = json.loads(out)["status"]["state"]
                    assert code == (0 if state == "completed" else 3), err
                    assert comparable(api.directory) == comparable(
                        self.base / "cli" / name
                    )
                    assert json.loads(out)["metrics"] == api.table()

    def test_overrides_match_an_equivalent_mapping(self):
        """Verify --set and --output equal the same values passed through Python."""
        project = self.demo()
        config = yaml.safe_load((project / "demo.yaml").read_text(encoding="utf-8"))
        config["experiment"]["seed"] = 9
        config["method"] = {"name": "echo", "parameters": {"threshold": 0.5}}
        api = Experiment.from_config(
            {**config, "output": "runs/api"}, base_dir=project
        ).run(progress=False)
        code, _, err = invoke(
            "run",
            "-c",
            "demo.yaml",
            "--set",
            "experiment.seed=9",
            "--set",
            "method={name: echo, parameters: {threshold: 0.5}}",
            "--output",
            "runs/cli",
            "--quiet",
            cwd=project,
        )
        assert code == 0, err
        assert comparable(api.directory) == comparable(project / "runs/cli")

    def test_custom_method_configuration_still_runs_and_resumes(self):
        """Verify method.entry configurations work through the CLI."""
        create_method_template(self.base / "my_method.py")
        write_datasets(self.base)
        config = {
            "dataset": {"name": "whowhen", "path": "data/whowhen"},
            "method": {"entry": "my_method.py:MyMethod", "parameters": {"offset": 1}},
            "model": {"backend": "mock"},
            "output": "runs/custom",
        }
        (self.base / "custom.yaml").write_text(yaml.safe_dump(config), "utf-8")
        api = Experiment.from_config(self.base / "custom.yaml").run(
            self.base / "runs/api", progress=False
        )
        code, out, err = invoke("run", "-c", "custom.yaml", "--json", cwd=self.base)
        assert code == 0, err
        assert json.loads(out)["metrics"][0]["method"] == "my_method"
        assert comparable(api.directory) == comparable(self.base / "runs/custom")
        (self.base / "custom.yaml").unlink()
        assert invoke("resume", "runs/custom", "--quiet", cwd=self.base)[0] == 0


class CliSubprocessTests(_Workspace):
    """Verify python -m easyattrib in fresh processes."""

    def run_cli(self, *args, cwd, prefix=""):
        """Run the module entry point in a new interpreter without network."""
        code = (
            NETWORK_GUARD
            + prefix
            + "import runpy, sys\n"
            + "sys.argv = ['easyattrib', *sys.argv[1:]]\n"
            + "runpy.run_module('easyattrib', run_name='__main__', alter_sys=True)\n"
        )
        return subprocess.run(
            [sys.executable, "-B", "-c", code, *map(str, args)],
            cwd=cwd,
            env=subprocess_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )

    def test_module_entry_point(self):
        """Verify python -m easyattrib itself, then a full JSON workflow."""
        plain = subprocess.run(
            [sys.executable, "-B", "-m", "easyattrib", "--version"],
            cwd=self.base,
            env=subprocess_env(),
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert plain.returncode == 0, plain.stderr
        assert plain.stdout.strip() == f"easyattrib {__version__}"
        assert (
            self.run_cli(
                "init", "演示 项目", "--template", "demo", cwd=self.base
            ).returncode
            == 0
        )
        project = self.base / "演示 项目"
        result = self.run_cli("run", "-c", "demo.yaml", "--json", cwd=project)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["status"]["state"] == "completed"
        result = self.run_cli("status", "--json", cwd=project)
        assert json.loads(result.stdout)["runs"][0]["state"] == "completed"
        result = self.run_cli("run", "-c", "missing.yaml", cwd=project)
        assert result.returncode == 2
        assert "Configuration not found" in result.stderr

    def test_real_sigint_in_subprocess(self):
        """Verify a real SIGINT stops the command with 130 and releases its lock."""
        project = self.demo()
        prefix = (
            "import signal\n"
            "from easyattrib import MockModel\n"
            "def _stop(*args, **kwargs):\n"
            "    signal.raise_signal(signal.SIGINT)\n"
            "MockModel.complete = _stop\n"
        )
        result = self.run_cli(
            "run", "-c", "demo.yaml", "--json", cwd=project, prefix=prefix
        )
        assert result.returncode == 130, result.stdout + result.stderr
        assert "Traceback" not in result.stderr
        assert json.loads(result.stdout)["error"]["type"] == "interrupted"
        with run_lock(project / "runs/demo"):
            pass
        result = self.run_cli("resume", "runs/demo", "--json", cwd=project)
        assert result.returncode == 3
        result = self.run_cli(
            "resume",
            "runs/demo",
            "--retry-failed",
            "--replay-uncertain",
            "--json",
            cwd=project,
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["status"]["state"] == "completed"
