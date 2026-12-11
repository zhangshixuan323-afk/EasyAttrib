"""Exercise a wheel installed into an isolated target directory."""


def main():
    """Verify installed APIs without repository imports or network access."""
    import json
    import sys
    from unittest.mock import patch

    patch(
        "socket.socket.connect",
        side_effect=AssertionError("Wheel smoke test is offline"),
    ).start()
    from pathlib import Path

    sys.path.insert(0, sys.argv[1])
    import easyattrib
    import easyattrib_echo

    assert easyattrib.__version__ == sys.argv[3]
    exec(
        compile(sys.argv[4], "examples/quickstart.py", "exec"),
        {"__name__": "__main__"},
    )
    from importlib.metadata import distribution, distributions

    import pyarrow
    import yaml

    assert "easyattrib-echo" not in {
        d.metadata["Name"] for d in distributions(path=[sys.argv[1]])
    }
    bundled_files = [
        str(f).replace(chr(92), "/") for f in distribution("easyattrib").files
    ]
    assert "easyattrib_echo/__init__.py" in bundled_files
    assert "easyattrib_falat/__init__.py" in bundled_files
    assert "easyattrib_afa/__init__.py" in bundled_files
    assert "easyattrib/py.typed" in bundled_files
    assert "easyattrib_echo/py.typed" in bundled_files
    assert "easyattrib_falat/py.typed" in bundled_files
    assert "easyattrib_afa/py.typed" in bundled_files
    assert any(f.endswith("/licenses/ECHO-NOTICE.txt") for f in bundled_files)
    assert not any("/plugins/" in f for f in bundled_files)
    assert str(Path(pyarrow.__file__).resolve()).startswith(
        str(Path(sys.argv[1]).resolve())
    )
    from easyattrib.data_preparation import _catalog

    assert len(_catalog()["files"]) == 184
    from easyattrib import (
        Experiment,
        compare,
        create_method_template,
        create_project,
        demo_dataset,
        export_baseline,
        list_options,
        load_method,
        resume,
        status,
        validate_method,
    )

    assert str(Path(easyattrib.__file__).resolve()).startswith(
        str(Path(sys.argv[1]).resolve())
    )
    assert str(Path(easyattrib_echo.__file__).resolve()).startswith(
        str(Path(sys.argv[1]).resolve())
    )
    root = Path(sys.argv[2])
    from easyattrib import load_whowhen_pro

    pro_file = root.parent / "pro-text.jsonl"
    pro_file.write_text(
        json.dumps(
            {
                "id": "installed-pro",
                "framework": "debate",
                "benchmark": "synthetic",
                "task": {"query": "Q"},
                "extras": {},
                "trajectory": [
                    {
                        "kind": "round",
                        "round": 0,
                        "turns": [
                            {"agent_id": "A", "output": "first"},
                            {"agent_id": "B", "output": "second"},
                        ],
                    }
                ],
                "ground_truth": {"round": 0, "agents": ["A", "B"]},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    pro_data = load_whowhen_pro(pro_file)
    assert pro_data.labels[pro_data.cases[0].id].accepted_event_ids == ("0.0", "0.1")
    interrupt_code = "; ".join(
        [
            "import sys, signal",
            "sys.path.insert(0, sys.argv[1])",
            "from unittest.mock import patch",
            "from easyattrib import Experiment, MockModel, demo_dataset",
            "patch.object(MockModel, 'complete', "
            "side_effect=lambda *a, **k: signal.raise_signal(signal.SIGINT)).start()",
            "Experiment(demo_dataset(), 'all_at_once', MockModel()).run(sys.argv[2])",
            "print('CALLER_CONTINUED')",
        ]
    )
    import subprocess

    stopped = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            interrupt_code,
            sys.argv[1],
            str(root / "interrupted"),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert stopped.returncode == 130, stopped.stdout + stopped.stderr
    assert stopped.stderr == ""
    assert "Experiment interrupted." in stopped.stdout
    assert "CALLER_CONTINUED" not in stopped.stdout
    state = Experiment.open(root / "interrupted").status(display=False)
    assert state["unconfirmed_requests"] == 1
    assert state["recorded_samples"] == 0
    Experiment.open(root / "interrupted").resume(replay_uncertain=True, progress=False)
    assert (
        Experiment.open(root / "interrupted").status(display=False)["state"]
        == "completed"
    )
    from easyattrib import MockModel

    results = [
        Experiment(demo_dataset(), m, MockModel()).run(root / m, progress=False)
        for m in [
            "random",
            "all_at_once",
            "step_by_step",
            "binary_search",
            "a2p",
            "echo",
            "falat",
            "afa",
        ]
    ]
    assert all(r.predictions()[0]["status"] == "ok" for r in results)
    assert results[0].run["easyattrib_version"] == easyattrib.__version__
    from unittest.mock import patch

    from easyattrib import MockModel
    from easyattrib.models import ModelError

    retry_model = MockModel()
    retry_run = root / "known-failure-retry"
    with patch.object(
        retry_model,
        "complete",
        side_effect=ModelError("Model HTTP 429", retryable=True),
    ):
        failed = Experiment(demo_dataset(), "all_at_once", retry_model, retries=0).run(
            retry_run, progress=False
        )
        assert failed.predictions()[0]["status"] == "model_failed"
    with patch.object(retry_model, "complete", wraps=retry_model.complete) as request:
        opened = Experiment.open(retry_run)
        opened.resume(model=retry_model, progress=False)
        request.assert_not_called()
        recovered = opened.resume(model=retry_model, retry_failed=True, progress=False)
        assert recovered.predictions()[0]["status"] == "ok"
        assert request.call_count == 1
        assert recovered.usage()["api_attempts"] == 2
    compare(results, root / "compare.md")
    from easyattrib import summarize

    assert summarize([results[0]], varying=("seed",))[0]["repeat_count"] == 1
    assert results[0].save_html(root / "analysis.html").is_file()
    assert "case" in results[0].inspect("demo-1")
    exports = []
    for name in [
        "random",
        "all_at_once",
        "step_by_step",
        "binary_search",
        "a2p",
        "echo",
        "falat",
        "afa",
    ]:
        folder = export_baseline(name, root / "exports" / name)
        method = load_method(str(folder) + ":Method")
        result = Experiment(demo_dataset(), method, MockModel()).run(
            root / ("export-" + name), progress=False
        )
        assert result.predictions()[0]["status"] == "ok"
        if name == "echo":
            notice = (folder / "ECHO-NOTICE.txt").read_text(encoding="utf-8")
            assert "CC BY 4.0" in notice
            assert "2510.04886v2" in notice
        exports.append(name)
    template = create_method_template(root / "custom.py")
    assert validate_method(
        load_method(str(template) + ":MyMethod"), demo_dataset().cases
    ).ok
    for result in results:
        opened = Experiment.open(result.directory)
        opened.resume(progress=False)
        assert opened.status(display=False)["state"] == "completed"
    (root / "sample.json").write_text(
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
        "dataset": {"name": "whowhen", "path": "sample.json", "limit": 1},
        "method": "all_at_once",
        "model": {"backend": "mock"},
        "output": "configured",
        "resume": "auto",
    }
    (root / "experiment.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    experiment = Experiment.from_config(root / "experiment.yaml")
    experiment.run(progress=False)
    assert experiment.run(progress=False).usage()["api_attempts"] == 1
    (root / "sample.json").unlink()
    (root / "experiment.yaml").unlink()
    Experiment.open(root / "configured").resume(progress=False)
    project = create_project(root / "user-project")
    options = list_options(display=False)
    assert "profile" not in options["task"]
    assert "on_error" not in options["dataset"]
    assert options["task"]["step_tolerance"]["default"] == 0
    assert (
        "variant"
        not in yaml.safe_load((project / "modified.yaml").read_text())["method"]
    )
    assert (
        len((project / "prompts/all_at_once/user.txt").read_text(encoding="utf-8"))
        > 1000
    )
    assert (
        yaml.safe_load((project / "baseline.yaml").read_text())["dataset"]["limit"]
        == "full"
    )
    assert (
        yaml.safe_load((project / "backbone.yaml").read_text())["parameters"][
            "max_tokens"
        ]
        == 20000
    )
    assert status(root=root / "configured", display=False)[0]["state"] == "completed"
    resume(root=root / "configured", progress=False)
    assert len(list((root / "configured/reports").glob("*.md"))) >= 3
    print(
        json.dumps(
            {
                "installed_core": easyattrib.__version__,
                "methods": len(results),
                "whowhen_pro_text": True,
                "bundled_echo": True,
                "single_easyattrib_wheel": True,
                "parquet_dependency": True,
                "data_catalog": True,
                "exports": exports,
                "custom_template": True,
                "reopen_resume": True,
                "yaml_user_project": True,
                "user_project_generator": True,
                "public_status_resume": True,
                "list_options": True,
                "known_failure_retry": True,
                "clean_interrupt_and_resume": True,
                "example_quickstart": True,
                "typed_package_markers": True,
                "network_calls": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
