"""Credential-only dotenv loading across configuration and restoration."""

import json
import os
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from easyattrib import Experiment, demo_dataset
from easyattrib.cli import main
from easyattrib.configuration import _configure_model
from easyattrib.lifecycle import restore
from easyattrib.methods import Random
from easyattrib.models import OpenAICompatibleModel
from easyattrib.onboarding import create_cli_project


class DotenvTests(unittest.TestCase):
    """Keep credentials private and file resolution independent of launch location."""

    def setUp(self):
        """Create an isolated environment and credential file."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.path = self.root / ".env"
        self.path.write_text(
            'CUSTOM_KEY="secret-${LITERAL}"\nUNRELATED=changed\n', encoding="utf-8-sig"
        )

    def model(self, **kwargs):
        """Build a transport without making requests."""
        return OpenAICompatibleModel(
            model="test",
            base_url="https://example.test/v1",
            api_key_env="CUSTOM_KEY",
            env_file=self.path,
            **kwargs,
        )

    def test_selected_key_no_interpolation_or_global_mutation(self):
        """Only the named credential is read without expanding secret characters."""
        model = self.model()
        assert model.credential() == "secret-${LITERAL}"
        assert "UNRELATED" not in os.environ
        assert "CUSTOM_KEY" not in os.environ
        assert "secret-" not in json.dumps(model.configuration())
        assert model.redact("secret-${LITERAL}") == "[REDACTED]"

    def test_priority_and_missing_file_fallback(self):
        """Environment and explicit keys retain priority and files remain optional."""
        model = self.model(api_key="explicit")
        assert model.credential() == "explicit"
        os.environ["CUSTOM_KEY"] = "environment"
        assert model.credential() == "environment"
        del os.environ["CUSTOM_KEY"]
        self.path.unlink()
        assert self.model().credential() == ""
        assert model.credential() == "explicit"

    def test_direct_default_and_missing_variable(self):
        """Direct Python construction fixes its default path at construction."""
        with chdir(self.root):
            model = OpenAICompatibleModel(
                model="test",
                base_url="https://example.test/v1",
                api_key_env="CUSTOM_KEY",
            )
        other = self.root / "other"
        other.mkdir()
        (other / ".env").write_text("CUSTOM_KEY=wrong-directory\n", encoding="utf-8")
        with chdir(other):
            assert Path(model.env_file) == self.path.resolve()
            assert model.credential() == "secret-${LITERAL}"
        self.path.write_text("UNRELATED=value\n")
        assert model.credential() == ""

    def test_cli_run_reads_dotenv_without_global_environment(self):
        """CLI run and resume use the shared credential resolution offline."""
        config = {
            "dataset": {"entry": "easyattrib:demo_dataset"},
            "method": "random",
            "model": {
                "backend": "openai-compatible",
                "model": "test",
                "base_url": "https://example.test/v1",
                "api_key_env": "CUSTOM_KEY",
            },
            "output": "cli-run",
        }
        path = self.root / "config.json"
        path.write_text(json.dumps(config))
        assert main(["run", "-c", str(path), "--quiet"]) == 0
        assert main(["resume", str(self.root / "cli-run"), "--quiet"]) == 0
        assert "CUSTOM_KEY" not in os.environ

    def test_backbone_and_inline_paths(self):
        """Relative env paths follow their model configuration file."""
        folder = self.root / "model"
        folder.mkdir()
        (folder / "local.env").write_text("CUSTOM_KEY=backbone-key\n")
        spec = {
            "backend": "openai-compatible",
            "model": "test",
            "base_url": "https://example.test/v1",
            "api_key_env": "CUSTOM_KEY",
            "env_file": "local.env",
        }
        (folder / "backbone.json").write_text(json.dumps(spec))
        model = _configure_model({"model": "model/backbone.json"}, Random(), self.root)
        assert model.credential() == "backbone-key"
        spec.pop("env_file")
        inline = _configure_model({"model": spec}, Random(), self.root)
        assert inline.credential() == "secret-${LITERAL}"

    def test_resume_keeps_path_and_does_not_save_secret(self):
        """Restoration reuses the resolved path and obtains credentials afresh."""
        output = self.root / "run"
        Experiment(demo_dataset(), Random(), self.model()).run(output)
        assert "secret-${LITERAL}" not in (output / "run.json").read_text()
        self.path.write_text("CUSTOM_KEY=rotated-key\n")
        with chdir(self.root.parent):
            assert restore(output).model.credential() == "rotated-key"
        restored = Experiment.open(output)
        restored.resume()
        assert "rotated-key" not in (output / "run.json").read_text()

    def test_cli_project_has_safe_template(self):
        """New CLI projects explain credentials without writing private values."""
        root = create_cli_project(self.root / "project")
        assert "EASYATTRIB_API_KEY=\n" in (root / ".env.example").read_text()
        assert ".env\n" in (root / ".gitignore").read_text()
        assert not (root / ".env").exists()
