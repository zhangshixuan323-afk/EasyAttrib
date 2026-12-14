"""Tests for usability, transport ergonomics, concurrency, doctor, and exports."""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import pytest

from easyattrib import (
    Case,
    Dataset,
    Event,
    Experiment,
    Label,
    MockModel,
    OpenAICompatibleModel,
    Results,
    compare,
    get_method,
    summarize,
)
from easyattrib.cli import main
from easyattrib.data_preparation import (
    _default_cache_dir,
    _download,
    _resolve_url,
    prepare_dataset,
)
from easyattrib.models import ModelError, ModelResponse
from easyattrib.presentation import RunProgress, use_console


def invoke(*args: str, cwd: Path) -> tuple[int, str, str]:
    """Run the CLI in a chosen working directory and capture stdout/stderr."""
    previous = Path.cwd()
    stdout, stderr = io.StringIO(), io.StringIO()
    os.chdir(cwd)
    try:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(args))
    finally:
        os.chdir(previous)
    return code, stdout.getvalue(), stderr.getvalue()


def _synthetic_dataset(count: int = 6) -> Dataset:
    cases = []
    labels = {}
    for index in range(count):
        cid = f"case-{index:02d}"
        cases.append(
            Case(
                id=cid,
                question=f"Question {index}",
                events=(
                    Event("0", "Planner", f"Plan step for {index}"),
                    Event("1", "Coder", f"Wrong code for {index}"),
                ),
            )
        )
        labels[cid] = Label("Coder", "1", "Simulated fault")
    return Dataset("synthetic", "1", tuple(cases), labels)


class TransportAndDataErgonomicsTests(unittest.TestCase):
    """Verify HF mirror, cache env, download retries, and safe HTTP diagnostics."""

    def setUp(self) -> None:
        """Create a temporary workspace."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        """Clean up temporary workspace."""
        self.temp.cleanup()

    def test_hf_endpoint_and_cache_dir_env(self) -> None:
        """Verify HF_ENDPOINT rewriting and EASYATTRIB_CACHE_DIR resolution."""
        with patch.dict(
            os.environ,
            {
                "HF_ENDPOINT": "https://hf-mirror.example/",
                "EASYATTRIB_CACHE_DIR": str(self.root / "custom-cache"),
            },
        ):
            assert (
                _resolve_url("https://huggingface.co/datasets/x/resolve/rev/a.json")
                == "https://hf-mirror.example/datasets/x/resolve/rev/a.json"
            )
            assert (
                _resolve_url("https://github.com/org/repo/releases/download/v1/a.zip")
                == "https://github.com/org/repo/releases/download/v1/a.zip"
            )
            assert _default_cache_dir() == (self.root / "custom-cache")

    def test_download_retries_and_uses_hf_token(self) -> None:
        """Verify transient download failures retry and send HF_TOKEN to HF hosts."""
        payload = b'{"ok": true}\n'
        checksum = hashlib.sha256(payload).hexdigest()
        seen_requests = []

        class _FakeResponse(io.BytesIO):
            def __init__(self, data: bytes) -> None:
                super().__init__(data)
                self.headers = {"Content-Length": str(len(data))}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(req, timeout=120):
            seen_requests.append(req)
            if len(seen_requests) == 1:
                raise URLError("transient network blip")
            return _FakeResponse(payload)

        dest = self.root / "cached.json"
        with (
            patch.dict(
                os.environ,
                {
                    "HF_ENDPOINT": "https://hf-mirror.example",
                    "HF_TOKEN": "hf_test_secret",
                },
            ),
            patch("easyattrib.data_preparation.urlopen", side_effect=fake_urlopen),
            patch("easyattrib.data_preparation.time.sleep"),
        ):
            _download(
                "https://huggingface.co/datasets/a/resolve/r/f.json",
                dest,
                checksum,
            )
        assert dest.read_bytes() == payload
        assert len(seen_requests) == 2
        assert seen_requests[0].full_url.startswith("https://hf-mirror.example/")
        assert seen_requests[0].get_header("Authorization") == "Bearer hf_test_secret"

    def test_base_url_rejects_chat_completions_suffix(self) -> None:
        """Verify pasting full /chat/completions endpoint gives actionable guidance."""
        with pytest.raises(ValueError, match="not /chat/completions"):
            OpenAICompatibleModel(
                model="gpt-4o",
                base_url="https://api.example.com/v1/chat/completions",
            )

    def test_http_error_summary_is_redacted_and_parses_retry_after(self) -> None:
        """Verify structured HTTP error details redact secrets and parse Retry-After."""
        secret = "sk-very-secret-key-12345"
        model = OpenAICompatibleModel(
            model="bad-model",
            base_url="https://api.example.com/v1",
            api_key=secret,
        )
        body = json.dumps(
            {
                "error": {
                    "type": "rate_limit_error",
                    "message": f"Rate limited for key {secret}; slow down",
                }
            }
        ).encode("utf-8")
        err = HTTPError(
            "https://api.example.com/v1/chat/completions",
            429,
            "Too Many Requests",
            {"Retry-After": "12.5"},
            io.BytesIO(body),
        )
        with (
            patch("easyattrib.models.urlopen", side_effect=err),
            pytest.raises(ModelError) as exc_info,
        ):
            model.complete([{"role": "user", "content": "hi"}])
        raised = exc_info.value
        assert raised.retryable is True
        assert raised.uncertain is False
        assert raised.retry_after == 12.5
        assert "Model HTTP 429" in str(raised)
        assert "rate_limit_error" in str(raised)
        assert secret not in str(raised)
        assert "[REDACTED]" in str(raised)


class ConcurrencyAndCircuitBreakerTests(unittest.TestCase):
    """Verify sample-level concurrency, circuit breaker, and ETA progress."""

    def setUp(self) -> None:
        """Create a temporary workspace."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        """Clean up temporary workspace."""
        self.temp.cleanup()

    def test_concurrent_workers_match_sequential_results_and_resume(self) -> None:
        """Verify max_workers>1 preserves determinism, metrics, and resume compat."""
        dataset = _synthetic_dataset(6)
        seq_dir = self.root / "seq"
        par_dir = self.root / "par"
        seq = Experiment(dataset, "all_at_once", MockModel(), seed=7).run(
            seq_dir, progress=False, max_workers=1
        )
        par = Experiment(dataset, "all_at_once", MockModel(), seed=7).run(
            par_dir, progress=False, max_workers=4
        )
        assert seq.table()[0]["joint_accuracy"] == par.table()[0]["joint_accuracy"]
        assert seq.table()[0]["protocol_id"] == par.table()[0]["protocol_id"]
        assert {p["sample_id"]: p["prediction"] for p in seq.predictions()} == {
            p["sample_id"]: p["prediction"] for p in par.predictions()
        }
        # Resuming a parallel run with workers=1 must pass fingerprint verification.
        Experiment.open(par_dir).resume(progress=False, max_workers=1)
        assert Experiment.open(par_dir).status(display=False)["state"] == "completed"

    def test_circuit_breaker_pauses_and_allows_resume(self) -> None:
        """Verify max_consecutive_errors stops early and resumes cleanly."""
        dataset = _synthetic_dataset(6)
        out_dir = self.root / "breaker"
        model = MockModel()
        with patch.object(model, "complete", side_effect=ModelError("Model HTTP 401")):
            Experiment(dataset, "all_at_once", model, seed=1).run(
                out_dir, progress=False, max_consecutive_errors=2
            )
        state = Experiment.open(out_dir).status(display=False)
        assert state["state"] == "needs_attention"
        assert state["failed_samples"] == 2
        assert state["pending_samples"] == 4
        # Resume with working mock model and retry_failed=True completes all 6.
        Experiment.open(out_dir).resume(
            retry_failed=True, progress=False, max_workers=2
        )
        final_state = Experiment.open(out_dir).status(display=False)
        assert final_state["state"] == "completed"
        assert final_state["successful_samples"] == 6

    def test_run_progress_renders_eta_and_summary(self) -> None:
        """Verify RunProgress updates cleanly with ETA and live counters."""
        with use_console(quiet=True):
            progress = RunProgress()
            try:
                progress.update(
                    {
                        "total_samples": 10,
                        "recorded_samples": 4,
                        "successful_samples": 3,
                        "failed_samples": 1,
                        "completed_responses": 9,
                    }
                )
            finally:
                progress.close()


class DoctorTyposAndExportsTests(unittest.TestCase):
    """Verify doctor command, typo suggestions, HTML filters, and LaTeX export."""

    def setUp(self) -> None:
        """Create a temporary workspace with a demo project."""
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        code, _, _ = invoke("init", "demo", "--template", "demo", cwd=self.root)
        assert code == 0
        self.project = self.root / "demo"

    def tearDown(self) -> None:
        """Clean up temporary workspace."""
        self.temp.cleanup()

    def test_typo_suggestions_for_method_dataset_config_and_cli(self) -> None:
        """Verify close-match suggestions appear for common typos."""
        with pytest.raises(ValueError, match="did you mean 'all_at_once'"):
            get_method("all-at-once")
        with pytest.raises(ValueError, match="did you mean 'whowhen_pro'"):
            prepare_dataset("whowhen-pro")
        with pytest.raises(ValueError, match=r"'datasets' -> 'dataset'"):
            Experiment.from_config(
                {"datasets": {}, "method": "random", "output": "runs/x"},
                base_dir=self.root,
            )
        code, _, err = invoke("stauts", cwd=self.root)
        assert code == 2
        assert "Did you mean 'status'" in err

    def test_doctor_standalone_config_and_ping(self) -> None:
        """Verify easyattrib doctor reports checks cleanly in human and JSON modes."""
        code, out, _ = invoke("doctor", "--json", cwd=self.project)
        assert code == 0
        payload = json.loads(out)
        assert payload["ok_all"] is True
        assert {c["check"] for c in payload["checks"]} >= {
            "version",
            "cache",
            "huggingface",
        }

        code, out, _ = invoke(
            "doctor", "-c", "demo.yaml", "--ping", "--json", cwd=self.project
        )
        assert code == 0
        payload = json.loads(out)
        assert payload["ok_all"] is True
        by_name = {c["check"]: c for c in payload["checks"]}
        assert by_name["dataset"]["ok"] is True
        assert by_name["method"]["ok"] is True
        assert by_name["ping"]["ok"] is True

        # Missing credentials in an OpenAI-compatible config returns attention (3).
        bad_cfg = self.project / "missing-key.yaml"
        bad_cfg.write_text(
            "dataset: {name: whowhen, limit: 1}\n"
            "method: all_at_once\n"
            "model:\n"
            "  backend: openai-compatible\n"
            "  model: test-model\n"
            "  base_url: https://api.example.test/v1\n"
            "  api_key_env: EASYATTRIB_MISSING_TEST_KEY\n"
            "output: runs/missing-key\n",
            encoding="utf-8",
        )
        code, out, _ = invoke(
            "doctor", "-c", "missing-key.yaml", "--json", cwd=self.project
        )
        assert code == 3
        payload = json.loads(out)
        assert payload["ok_all"] is False
        by_name = {c["check"]: c for c in payload["checks"]}
        assert by_name["credentials"]["ok"] is False

        # Mocked ping with a key succeeds without hitting network.
        with (
            patch.dict(os.environ, {"EASYATTRIB_MISSING_TEST_KEY": "sk-fake"}),
            patch.object(
                OpenAICompatibleModel,
                "complete",
                return_value=ModelResponse("OK", {}, {}, model="test-model"),
            ),
        ):
            code, out, _ = invoke(
                "doctor",
                "-c",
                "missing-key.yaml",
                "--ping",
                "--json",
                cwd=self.project,
            )
        assert code == 0
        assert json.loads(out)["ok_all"] is True

    def test_html_report_filters_and_latex_exports(self) -> None:
        """Verify --errors-only, --limit, --no-calls and .tex booktabs output."""
        dataset = _synthetic_dataset(4)
        r1 = Experiment(dataset, "all_at_once", MockModel(), seed=1).run(
            self.project / "runs/r1", progress=False
        )
        r2 = Experiment(dataset, "all_at_once", MockModel(), seed=2).run(
            self.project / "runs/r2", progress=False
        )
        r3 = Experiment(dataset, "step_by_step", MockModel(), seed=1).run(
            self.project / "runs/r3", progress=False
        )

        # HTML filtering options via CLI.
        code, _, _ = invoke(
            "report",
            "runs/r1",
            "--out",
            "filtered.html",
            "--errors-only",
            "--limit",
            "2",
            "--no-calls",
            cwd=self.project,
        )
        assert code == 0
        html = (self.project / "filtered.html").read_text(encoding="utf-8")
        assert "Showing 2 of 4 samples (errors only, limit=2, calls omitted)." in html
        assert html.count("<article ") == 2
        assert "Calls omitted (" in html
        assert "kpi-grid" in html
        assert "Step Distance Distribution" in html
        assert "Trajectory minimap" in html
        assert 'id="theme-toggle"' in html
        assert html.count('rel="icon" type="image/svg+xml"') == 2
        assert html.count("data:image/svg+xml;base64,") == 4
        assert '<img class="brand-logo light"' in html
        assert '<img class="brand-logo dark"' in html

        # Full report with calls and diff analytics.
        code, _, _ = invoke(
            "diff",
            "runs/r1",
            "runs/r3",
            "--out",
            "diff-ui.html",
            cwd=self.project,
        )
        assert code == 0
        diff_html = (self.project / "diff-ui.html").read_text(encoding="utf-8")
        assert "Diff Transitions" in diff_html
        assert '<img class="brand-logo light"' in diff_html
        assert '<img class="brand-logo dark"' in diff_html
        assert "Call #1" in diff_html
        assert "assistant response" in diff_html

        # HTML-only flags rejected on .md/.tex.
        code, _, _ = invoke(
            "report",
            "runs/r1",
            "--out",
            "bad.tex",
            "--errors-only",
            cwd=self.project,
        )
        assert code == 2

        # LaTeX export for report, compare, and summarize.
        code, _, _ = invoke(
            "report", "runs/r1", "--out", "single.tex", cwd=self.project
        )
        assert code == 0
        single_tex = (self.project / "single.tex").read_text(encoding="utf-8")
        assert r"\begin{tabular}" in single_tex
        assert r"\toprule" in single_tex
        assert r"all\_at\_once" in single_tex

        compare_tex = self.project / "compare.tex"
        compare([r1, r3], compare_tex)
        text = compare_tex.read_text(encoding="utf-8")
        assert r"step\_by\_step" in text
        assert r"\bottomrule" in text

        summary_tex = self.project / "summary.tex"
        summarize([r1, r2], varying=("seed",), output=summary_tex)
        stext = summary_tex.read_text(encoding="utf-8")
        assert r"\pm" in stext
        assert r"\begin{tabular}" in stext

        # CLI summarize .tex works too.
        code, _, _ = invoke(
            "summarize",
            "runs/r1",
            "runs/r2",
            "--vary",
            "seed",
            "--out",
            "cli-summary.tex",
            cwd=self.project,
        )
        assert code == 0
        assert (self.project / "cli-summary.tex").is_file()
        assert (
            Results(self.project / "runs/r1")
            .save_html(
                self.project / "py-filtered.html",
                errors_only=True,
                limit=1,
                include_calls=False,
            )
            .is_file()
        )
