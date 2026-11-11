"""M4: user dataset and model factories, cross-process recovery and analysis CLI."""

import hashlib
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from test_cli import (
    NETWORK_GUARD,
    _Workspace,
    comparable,
    invoke,
    subprocess_env,
    write_datasets,
)

from easyattrib import (
    Dataset,
    Experiment,
    MockModel,
    Results,
    export_baseline,
    load_dataset,
    load_model,
    summarize,
    validate_method,
)
from easyattrib.models import ModelResponse, OpenAICompatibleModel
from easyattrib.reproduction import list_recipes, read_recipe, reference_table
from easyattrib.user_api import create_extension_project, export_prompts

ROOT = Path(__file__).resolve().parents[1]
EXPORTED = "method={entry: ./exported:Method}"


def extension(base, name="扩展 项目"):
    """Create the offline extension project through the CLI."""
    code, _, err = invoke("init", name, "--template", "extension", cwd=base)
    assert code == 0, err
    return base / name


def document(code_out_err, expected=0):
    """Check an invoke() result and parse its single JSON document."""
    code, out, err = code_out_err
    assert code == expected, err
    return json.loads(out)


class FactoryLoadingTests(_Workspace):
    """Verify explicit dataset and model factories and their identity records."""

    def test_python_loaders_match_configuration_and_record_identity(self):
        """Verify load_dataset/load_model and the saved reconstruction recipe."""
        project = extension(self.base)
        dataset = load_dataset(
            "./my_dataset.py:load", path="data/benchmark.json", base_dir=project
        )
        assert isinstance(dataset, Dataset)
        assert [c.id for c in dataset.cases] == ["case-001", "case-002"]
        loader = dataset._easyattrib_loader
        assert loader["path"] == str((project / "data/benchmark.json").resolve())
        assert set(loader["files"]) == {"my_dataset.py"}
        model = load_model(
            "./my_model.py:create", parameters={"keywords": ["5"]}, base_dir=project
        )
        assert model.configuration()["transport"] == "extension-rule-v1"
        result = Experiment.from_config(project / "extension.yaml").run(progress=False)
        run = result.run
        assert run["dataset_implementation"]["entry"] == "./my_dataset.py:load"
        assert run["reconstruction"]["model"]["entry"] == "./my_model.py:create"
        assert run["model_implementation"]["class"].endswith("RuleModel")
        assert result.table()[0]["joint_accuracy"] == 1

    def test_invalid_factories_and_fields_are_rejected(self):
        """Verify clear errors for invalid entries, fields and credentials."""
        project = extension(self.base)
        cases = [
            (lambda: load_model("./my_model.py:create", parameters={"api_key": "x"},
                                base_dir=project), "credentials"),
            (lambda: load_dataset("./my_model.py:create", base_dir=project),
             "must return an easyattrib Dataset"),
            (lambda: load_dataset("./my_dataset.py:load", path="missing.json",
                                  base_dir=project), "does not exist"),
            (lambda: load_dataset("./my_dataset.py:missing", base_dir=project),
             "not callable"),
            (lambda: load_model("./absent.py:create", base_dir=project),
             "Model source does not exist"),
        ]  # fmt: skip
        for call, message in cases:
            with (
                self.subTest(message=message),
                pytest.raises((ValueError, FileNotFoundError), match=message),
            ):
                call()
        base = yaml.safe_load((project / "extension.yaml").read_text("utf-8"))
        for override, message in (
            ({"dataset": {**base["dataset"], "name": "whowhen"}}, "exactly one"),
            ({"dataset": {"name": "whowhen", "parameters": {}}}, "only to dataset"),
            ({"dataset": {**base["dataset"], "subset": "x"}}, "subset/cache_dir"),
            ({"model": {**base["model"], "backend": "mock"}}, "accepts only"),
        ):
            with (
                self.subTest(message=message),
                pytest.raises(ValueError, match=message),
            ):
                Experiment.from_config({**base, **override}, base_dir=project)

    def test_builtin_records_keep_their_format(self):
        """Verify built-in runs add no M4 fields to run.json."""
        project = self.demo()
        run = Experiment.from_config(project / "demo.yaml").run(progress=False).run
        assert "dataset_implementation" not in run
        assert set(run["reconstruction"]) == {"method"}

    def test_backbone_file_entry_is_relative_to_the_backbone_file(self):
        """Verify model.entry inside a backbone file uses that file's folder."""
        project = extension(self.base)
        models = project / "models"
        models.mkdir()
        shutil.copyfile(project / "my_model.py", models / "my_model.py")
        (models / "backbone.yaml").write_text(
            yaml.safe_dump({"entry": "./my_model.py:create"}), encoding="utf-8"
        )
        payload = document(
            invoke(
                "run",
                "-c",
                "extension.yaml",
                "--set",
                "model=./models/backbone.yaml",
                "--output",
                "runs/backbone",
                "--json",
                cwd=project,
            )
        )
        assert payload["status"]["state"] == "completed"
        run = json.loads((project / "runs/backbone/run.json").read_text("utf-8"))
        assert run["reconstruction"]["model"]["base_dir"] == str(models.resolve())


class CompositionTests(_Workspace):
    """Verify built-in and user components combine without changing the Runner."""

    def test_methods_datasets_and_models_combine_and_match_python_api(self):
        """Verify 8 combinations; CLI and API records are identical."""
        project = extension(self.base)
        write_datasets(project)
        base = yaml.safe_load((project / "extension.yaml").read_text("utf-8"))
        datasets = {
            "user": base["dataset"],
            "builtin": {"name": "whowhen", "path": "data/whowhen"},
        }
        methods = {"user": base["method"], "builtin": "all_at_once"}
        models = {"user": base["model"], "mock": {"backend": "mock"}}
        for d, dataset in datasets.items():
            for m, method in methods.items():
                for k, model in models.items():
                    name = f"{d}-{m}-{k}"
                    with self.subTest(name=name):
                        config = {
                            **base,
                            "dataset": dataset,
                            "method": method,
                            "model": model,
                            "output": f"runs/cli/{name}",
                        }
                        path = project / f"{name}.yaml"
                        path.write_text(yaml.safe_dump(config), encoding="utf-8")
                        api = Experiment.from_config(path).run(
                            project / "runs/api" / name, progress=False
                        )
                        payload = document(
                            invoke("run", "-c", path.name, "--json", cwd=project)
                        )
                        assert payload["status"]["state"] == "completed"
                        assert payload["metrics"] == api.table()
                        assert comparable(api.directory) == comparable(
                            project / "runs/cli" / name
                        )


class CrossProcessRecoveryTests(_Workspace):
    """Verify user-factory runs resume in new processes and reject changes."""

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

    def expect(self, result, code):
        """Check the exit code and return the parsed JSON document."""
        assert result.returncode == code, result.stdout + result.stderr
        return json.loads(result.stdout)

    def test_interrupted_user_model_run_resumes_in_a_new_process(self):
        """Verify SIGINT, rebuild from saved entries and refusal of changed code."""
        project = extension(self.base)
        prefix = (
            "import signal\n"
            "from easyattrib import MockModel\n"
            "def _stop(*args, **kwargs):\n"
            "    signal.raise_signal(signal.SIGINT)\n"
            "MockModel.complete = _stop\n"
        )
        run = ("--set", "method=all_at_once", "--output", "runs/中断 运行")
        result = self.run_cli(
            "run", "-c", "extension.yaml", *run, "--json", cwd=project, prefix=prefix
        )
        assert self.expect(result, 130)["error"]["type"] == "interrupted"
        saved = project / "runs/中断 运行"
        state = self.expect(self.run_cli("status", saved, "--json", cwd=project), 0)
        assert state["runs"][0]["unconfirmed_requests"] == 1
        self.expect(self.run_cli("resume", saved, "--json", cwd=project), 3)
        payload = self.expect(
            self.run_cli(
                "resume",
                saved,
                "--retry-failed",
                "--replay-uncertain",
                "--json",
                cwd=project,
            ),
            0,
        )
        assert payload["status"]["state"] == "completed"
        record = json.loads((saved / "run.json").read_text("utf-8"))
        assert record["reconstruction"]["model"]["entry"] == "./my_model.py:create"
        same = self.expect(self.run_cli("resume", saved, "--json", cwd=project), 0)
        assert same["status"]["state"] == "completed"

        model_file = project / "my_model.py"
        original = model_file.read_text("utf-8")
        model_file.write_text(original + "\n# changed\n", encoding="utf-8")
        for args in (("resume", saved), ("resume", "-c", "extension.yaml", *run)):
            failed = self.expect(self.run_cli(*args, "--json", cwd=project), 2)
            assert "model changed" in failed["error"]["message"]
        model_file.unlink()
        failed = self.expect(self.run_cli("resume", saved, "--json", cwd=project), 2)
        assert "Model source does not exist" in failed["error"]["message"]
        model_file.write_text(original, encoding="utf-8")
        failed = self.expect(
            self.run_cli(
                "resume",
                "-c",
                "extension.yaml",
                *run,
                "--set",
                "model.parameters.keywords=[x]",
                "--json",
                cwd=project,
            ),
            2,
        )
        assert "changed" in failed["error"]["message"]

    def test_user_dataset_code_change_rejects_config_resume_only(self):
        """Verify dataset factory changes block resume -c; RUN_DIR uses snapshots."""
        project = extension(self.base)
        self.expect(
            self.run_cli("run", "-c", "extension.yaml", "--json", cwd=project), 0
        )
        loader = project / "my_dataset.py"
        loader.write_text(loader.read_text("utf-8") + "\n# changed\n", "utf-8")
        failed = self.expect(
            self.run_cli("resume", "-c", "extension.yaml", "--json", cwd=project), 2
        )
        assert "dataset" in failed["error"]["message"]
        payload = self.expect(
            self.run_cli("resume", "runs/extension", "--json", cwd=project), 0
        )
        assert payload["status"]["state"] == "completed"


class AnalysisCommandTests(_Workspace):
    """Verify analysis commands return the same values as the Python API."""

    def setUp(self):
        """Create two seeds and two methods over the same user dataset."""
        super().setUp()
        self.project = extension(self.base)
        for args in (
            (),
            ("--set", "experiment.seed=7", "--output", "runs/seed7"),
            ("--set", "method=all_at_once", "--output", "runs/all_at_once"),
        ):
            code, _, err = invoke(
                "run", "-c", "extension.yaml", *args, "--quiet", cwd=self.project
            )
            assert code == 0, err
        self.runs = self.project / "runs"

    def test_rescore_usage_and_inspect_match_results(self):
        """Verify rescore, usage and inspect against Results without model calls."""
        run = self.runs / "extension"
        with patch.object(MockModel, "complete", side_effect=AssertionError):
            rescored = document(invoke("rescore", run, "--json", cwd=self.project))
            usage = document(invoke("usage", self.runs, "--json", cwd=self.project))
            record = document(
                invoke("inspect", run, "case-001", "--json", cwd=self.project)
            )
        assert rescored["runs"][0]["metrics"] == Results(run).rescore()
        assert len(usage["runs"]) == 3
        by_run = {Path(r["run"]).name: r["usage"] for r in usage["runs"]}
        assert by_run["extension"] == Results(run).usage()
        assert record["record"] == json.loads(
            json.dumps(Results(run).inspect("case-001"))
        )
        missing = invoke("inspect", run, "case-001", "--repeat", "4", cwd=self.project)
        assert missing[0] == 2
        assert "No sample" in missing[2]

    def test_summarize_is_separate_from_strict_compare(self):
        """Verify compare rejects seeds that summarize accepts as declared."""
        pair = (self.runs / "extension", self.runs / "seed7")
        code, _, err = invoke("compare", *pair, cwd=self.project)
        assert code == 2
        assert "identical protocols" in err
        payload = document(
            invoke(
                "summarize", *pair, "--vary", "seed", "--out", "s.csv", "--json",
                cwd=self.project,
            )
        )  # fmt: skip
        expected = summarize(pair, varying=("seed",))
        assert payload["rows"] == json.loads(json.dumps(expected))
        assert (self.project / "s.csv").is_file()
        assert invoke("summarize", *pair, cwd=self.project)[0] == 2
        mixed = invoke(
            "summarize",
            self.runs / "extension",
            self.runs / "all_at_once",
            "--vary",
            "seed",
            cwd=self.project,
        )
        assert mixed[0] == 2
        assert "Undeclared settings" in mixed[2]
        varied = document(
            invoke(
                "summarize",
                self.runs / "extension",
                self.runs / "all_at_once",
                "--vary",
                "method",
                "--json",
                cwd=self.project,
            )
        )
        assert len(varied["rows"]) == 2

    def test_diff_writes_html_and_requires_matching_evaluation(self):
        """Verify the HTML difference report and its compatibility check."""
        target = self.project / "差异 报告.html"
        payload = document(
            invoke(
                "diff",
                self.runs / "all_at_once",
                self.runs / "extension",
                "--out",
                target,
                "--json",
                cwd=self.project,
            )
        )
        assert payload["report"] == str(target)
        assert "case-001" in target.read_text("utf-8")
        again = invoke(
            "diff", self.runs / "all_at_once", self.runs / "extension", "--out",
            target, cwd=self.project,
        )  # fmt: skip
        assert again[0] == 2
        demo = self.demo()
        assert invoke("run", "-c", "demo.yaml", "--quiet", cwd=demo)[0] == 0
        code, _, err = invoke(
            "diff", demo / "runs/demo", self.runs / "extension", "--out", "x.html",
            cwd=self.project,
        )  # fmt: skip
        assert code == 2
        assert "identical evaluation" in err
        assert invoke("diff", demo / "runs/demo", demo / "runs/demo", cwd=demo)[0] == 2


class PreparationCommandTests(_Workspace):
    """Verify independent data preparation and its declared side effects."""

    def test_prepare_from_config_builds_no_method_model_or_run(self):
        """Verify prepare -c with user and local datasets and an unset model."""
        project = extension(self.base)
        write_datasets(project)
        config = yaml.safe_load((project / "extension.yaml").read_text("utf-8"))
        config["model"] = {"backend": "openai-compatible", "model": "YOUR_MODEL"}
        config["method"] = {"entry": "./absent.py:Missing"}
        (project / "unset.yaml").write_text(yaml.safe_dump(config), "utf-8")
        payload = document(invoke("prepare", "-c", "unset.yaml", "--json", cwd=project))
        assert payload["sample_ids"] == ["case-001", "case-002"]
        assert payload["factory"]["entry"] == "./my_dataset.py:load"
        assert not (project / "runs").exists()
        payload = document(
            invoke(
                "prepare",
                "-c",
                "unset.yaml",
                "--set",
                "dataset={name: whowhen, path: data/whowhen, limit: 1}",
                "--json",
                cwd=project,
            )
        )
        assert payload["samples"] == 1
        assert payload["factory"] is None
        for args in (("prepare",), ("prepare", "whowhen", "-c", "unset.yaml")):
            assert invoke(*args, cwd=project)[0] == 2

    def test_prepare_builtin_name_downloads_into_the_given_cache(self):
        """Verify prepare NAME uses prepare_dataset and honors output modes."""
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
                f"Who&When/Hand-Crafted/{i}.json": hashlib.sha256(body).hexdigest()
                for i in range(3)
            },
        }
        with (
            patch("easyattrib.data_preparation._catalog", return_value=catalog),
            patch(
                "easyattrib.data_preparation.urlopen",
                side_effect=lambda *a, **k: io.BytesIO(body),
            ),
        ):
            code, out, err = invoke(
                "prepare", "whowhen", "--subset", "Hand-Crafted", "--limit", "2",
                "--cache-dir", "缓存 目录", "--json", cwd=self.base,
            )  # fmt: skip
            assert code == 0, err
            payload = json.loads(out)
            assert payload["samples"] == 2
            assert payload["preparation"]["subset"] == "Hand-Crafted"
            assert "Selected samples: 2" in err
            assert (self.base / "缓存 目录" / "whowhen").is_dir()
            quiet = invoke("prepare", "whowhen", "--limit", "1", "--quiet",
                           "--cache-dir", "缓存 目录", cwd=self.base)  # fmt: skip
            assert quiet == (0, "", "")


class MethodCommandTests(_Workspace):
    """Verify template, export, prompts and the two validation modes."""

    def test_export_and_prompts_match_python_api(self):
        """Verify exported files equal export_baseline and export_prompts."""
        project = extension(self.base)
        document(
            invoke("method", "export", "cli", "--method", "a2p", "--json", cwd=project)
        )
        export_baseline("a2p", project / "api")
        for path in (project / "api").iterdir():
            assert (project / "cli" / path.name).read_bytes() == path.read_bytes()
        code, _, err = invoke(
            "method", "prompts", "prompts/all_at_once", "--method", "all_at_once",
            cwd=project,
        )  # fmt: skip
        assert code == 0, err
        prompts = document(
            invoke("method", "prompts", "p", "-c", "variant.yaml", "--json",
                   cwd=project)
        )  # fmt: skip
        assert prompts["method"] == "all_at_once-variant"
        export_prompts("all_at_once", project / "p-api")
        for slot in ("system", "user"):
            assert (project / "p" / f"{slot}.txt").read_text("utf-8") == (
                project / "p-api" / f"{slot}.txt"
            ).read_text("utf-8")
        failed = invoke("method", "prompts", "q", "-c", "extension.yaml", cwd=project)
        assert failed[0] == 2
        assert "no editable prompt" in failed[2]
        failed = invoke("method", "export", "e", "-c", "extension.yaml", cwd=project)
        assert failed[0] == 2
        assert "shipped baselines" in failed[2]
        for args in (
            ("method", "export", "x"),
            ("method", "export", "x", "--method", "a2p", "-c", "variant.yaml"),
            ("method", "prompts", "x", "--method", "a2p", "--set", "a=1"),
            ("method", "prompts", "x", "--method", "a2p", "--param", "a=1"),
            ("method",),
        ):
            assert invoke(*args, cwd=project)[0] == 2

    def test_static_and_sample_validation_are_distinct(self):
        """Verify static mode reads no data; sample mode uses scripted responses."""
        project = extension(self.base)
        config = yaml.safe_load((project / "extension.yaml").read_text("utf-8"))
        config["dataset"]["path"] = "./missing.json"
        (project / "nodata.yaml").write_text(yaml.safe_dump(config), "utf-8")
        with patch("easyattrib.development.load_dataset") as loader:
            static = document(
                invoke("method", "validate", "-c", "nodata.yaml", "--json",
                       cwd=project)
            )  # fmt: skip
        loader.assert_not_called()
        assert static["mode"] == "static"
        assert static["samples_checked"] == 0
        assert static["report"]["samples"] == []
        failed = invoke(
            "method", "validate", "-c", "nodata.yaml", "--mode", "samples",
            cwd=project,
        )  # fmt: skip
        assert failed[0] == 2
        assert "does not exist" in failed[2]
        with patch.object(MockModel, "complete", side_effect=AssertionError):
            samples = document(
                invoke(
                    "method", "validate", "-c", "extension.yaml", "--mode",
                    "samples", "--responses", "responses.yaml", "--json",
                    cwd=project,
                )
            )  # fmt: skip
        dataset = load_dataset(
            "./my_dataset.py:load", path="data/benchmark.json", base_dir=project
        )
        from easyattrib.development import load_method

        method = load_method("./my_method.py:KeywordMethod", base_dir=project)
        expected = validate_method(
            method,
            dataset,
            responses={"case-001": ["Step: 1"], "case-002": ["Step: 0"]},
        )
        assert samples["report"] == json.loads(json.dumps(expected.as_dict()))
        assert samples["samples_checked"] == 2
        (project / "bad.yaml").write_text(
            yaml.safe_dump({"case-001": ["Step: 9"]}), "utf-8"
        )
        bad = invoke(
            "method", "validate", "-c", "extension.yaml", "--mode", "samples",
            "--responses", "bad.yaml", "--json", cwd=project,
        )  # fmt: skip
        payload = document(bad, expected=3)
        assert payload["ok"] is False
        assert len(payload["report"]["errors"]) == 2
        (project / "unknown.yaml").write_text(
            yaml.safe_dump({"nope": ["Step: 1"]}), "utf-8"
        )
        for args in (
            ("--mode", "samples", "--responses", "unknown.yaml", "-c",
             "extension.yaml"),
            ("--mode", "samples", "--method", "a2p"),
            ("--responses", "responses.yaml", "--method", "a2p"),
        ):  # fmt: skip
            assert invoke("method", "validate", *args, cwd=project)[0] == 2

    def test_template_export_prompt_edit_validate_run_compare_flow(self):
        """Verify the documented extension workflow end to end."""
        project = extension(self.base)
        steps = [
            ("method", "template", "new_method.py"),
            ("method", "validate", "--entry", "./new_method.py:MyMethod",
             "--param", "offset=1"),
            ("method", "export", "exported", "--method", "all_at_once"),
            ("method", "validate", "--entry", "./exported:Method"),
            ("method", "validate", "-c", "extension.yaml", "--mode", "samples",
             "--set", EXPORTED, "--responses", "responses-all_at_once.yaml"),
            ("method", "prompts", "prompts/all_at_once", "--method", "all_at_once"),
            ("run", "-c", "extension.yaml"),
            ("run", "-c", "extension.yaml", "--set", EXPORTED, "--output",
             "runs/exported"),
            ("run", "-c", "extension.yaml", "--set",
             "method={entry: ./new_method.py:MyMethod}", "--output", "runs/new"),
        ]  # fmt: skip
        for args in steps:
            code, _, err = invoke(*args, "--quiet", cwd=project)
            assert code == 0, (args, err)
        system = project / "prompts/all_at_once/system.txt"
        system.write_text(
            system.read_text("utf-8") + " Distinguish root causes.", "utf-8"
        )
        assert invoke("run", "-c", "variant.yaml", "--quiet", cwd=project)[0] == 0
        variant = json.loads((project / "runs/variant/run.json").read_text("utf-8"))
        assert "Distinguish root causes." in json.dumps(variant["method"])
        payload = document(
            invoke("compare", "runs", "--out", "runs/compare.md", "--json",
                   cwd=project)
        )  # fmt: skip
        assert len(payload["rows"]) == 4


class RecipeCommandTests(_Workspace):
    """Verify recipes are shipped and offline commands never call a model."""

    def test_shipped_recipe_matches_repository_copy(self):
        """Verify the packaged recipe equals configs/recipes."""
        packaged = ROOT / "src/easyattrib/recipes/whowhen-hand-crafted.json"
        source = ROOT / "configs/recipes/whowhen-hand-crafted.json"
        assert packaged.read_bytes() == source.read_bytes()
        assert [r["name"] for r in list_recipes()] == ["whowhen-hand-crafted"]

    def test_list_show_reference_are_offline(self):
        """Verify recipe list, show and reference against the Python API."""
        with (
            patch("socket.socket.connect", side_effect=AssertionError),
            patch.object(OpenAICompatibleModel, "complete", side_effect=AssertionError),
        ):
            listed = document(invoke("recipe", "list", "--json", cwd=self.base))
            shown = document(
                invoke("recipe", "show", "whowhen-hand-crafted", "--json",
                       cwd=self.base)
            )  # fmt: skip
            table = document(
                invoke("recipe", "reference", "whowhen-hand-crafted", "--out",
                       "参考.csv", "--json", cwd=self.base)
            )  # fmt: skip
        path = Path(listed["recipes"][0]["path"])
        assert shown["recipe"] == read_recipe(path)
        assert table["rows"] == reference_table(path)
        assert all(r["status"] == "not_run" for r in table["rows"])
        assert (self.base / "参考.csv").is_file()
        assert invoke("recipe", "show", "missing", cwd=self.base)[0] == 2
        demo = self.demo()
        assert invoke("run", "-c", "demo.yaml", "--quiet", cwd=demo)[0] == 0
        code, _, err = invoke(
            "recipe", "reference", "whowhen-hand-crafted", "--results",
            demo / "runs/demo", cwd=self.base,
        )  # fmt: skip
        assert code == 2
        assert "does not match recipe" in err

    def test_recipe_run_with_fake_transport_exports_tables(self):
        """Verify recipe run calls run_recipe and reports the measured table."""
        from easyattrib.datasets import demo_dataset

        recipe = read_recipe(ROOT / "configs/recipes/whowhen-hand-crafted.json")
        recipe["dataset"]["files"] = {"Who&When/Hand-Crafted/test.json": "test-hash"}
        recipe["experiment"]["repeats"] = 1
        recipe_path = self.base / "synthetic recipe.json"
        recipe_path.write_text(json.dumps(recipe), encoding="utf-8")
        data = demo_dataset()
        data.name = "whowhen"
        data.provenance = {
            "files": {"Hand-Crafted/test.json": "test-hash"},
            "preparation": {"revision": recipe["dataset"]["revision"]},
            "selected_sample_ids": ["demo-1"],
        }
        catalog = {
            "revision": recipe["dataset"]["revision"],
            "files": recipe["dataset"]["files"],
        }
        response = ModelResponse(
            "Agent Name: Solver\nStep Number: 1\nReason for Mistake: arithmetic"
        )
        with (
            patch("easyattrib.reproduction._catalog", return_value=catalog),
            patch("easyattrib.reproduction.prepare_dataset", return_value=data),
            patch.object(OpenAICompatibleModel, "ensure_credentials"),
            patch.object(OpenAICompatibleModel, "complete", return_value=response),
        ):
            payload = document(
                invoke("recipe", "run", recipe_path.name, "--output", "runs/配方",
                       "--json", cwd=self.base)
            )  # fmt: skip
            again = invoke(
                "recipe", "run", recipe_path.name, "--output", "runs/配方",
                cwd=self.base,
            )  # fmt: skip
            resumed = document(
                invoke("recipe", "run", recipe_path.name, "--output", "runs/配方",
                       "--resume", "--json", cwd=self.base)
            )  # fmt: skip
        assert payload["status"]["state"] == "completed"
        assert payload["reference"][0]["project_measured"] == 1
        assert (self.base / "runs/配方/analysis.html").is_file()
        assert (self.base / "runs/配方/reference-comparison.csv").is_file()
        assert again[0] == 2
        assert resumed["status"]["state"] == "completed"


class HelpAndOptionsTests(_Workspace):
    """Verify help and options for the new commands make no model calls."""

    def test_help_options_and_hints(self):
        """Verify every new command has help and options list the new fields."""
        commands = (
            ("prepare",), ("rescore",), ("usage",), ("inspect",), ("summarize",),
            ("diff",), ("method",), ("method", "template"), ("method", "export"),
            ("method", "prompts"), ("method", "validate"), ("recipe",),
            ("recipe", "list"), ("recipe", "show"), ("recipe", "reference"),
            ("recipe", "run"),
        )  # fmt: skip
        with patch.object(MockModel, "complete", side_effect=AssertionError):
            for args in commands:
                code, out, _ = invoke(*args, "--help", cwd=self.base)
                assert code == 0, args
                assert "usage:" in out
            options = document(invoke("options", "--json", cwd=self.base))
            human = invoke("options", "method", "--method", "a2p", cwd=self.base)
        assert "entry" in options["options"]["dataset"]
        assert "parameters" in options["options"]["dataset"]
        assert "entry" in options["options"]["model"]
        assert "easyattrib method prompts prompts/a2p --method a2p" in human[1]
        validate_help = invoke("method", "validate", "--help", cwd=self.base)[1]
        assert "static" in validate_help
        assert "scripted" in validate_help
        assert "paid" in invoke("recipe", "run", "--help", cwd=self.base)[1]

    def test_extension_project_files(self):
        """Verify the extension template creates loadable, self-contained files."""
        root = create_extension_project(self.base / "direct")
        names = {p.name for p in root.iterdir()}
        assert {"my_dataset.py", "my_method.py", "my_model.py", "README.md"} <= names
        assert "easyattrib method validate" in (root / "README.md").read_text("utf-8")
        assert (
            invoke("init", "direct", "--template", "extension", cwd=self.base)[0] == 2
        )
