"""Install the built wheel in a new virtual environment outside the repository.

The check calls the installed ``easyattrib`` command and ``python -m easyattrib``
from a folder whose name contains Chinese characters and spaces. Every command
runs with network connections blocked. No credentials or model services are used.
"""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[1]
GUARD = (
    "import socket\n\n\n"
    "def _blocked(*args, **kwargs):\n"
    "    raise OSError('EasyAttrib CLI install check blocks network access')\n\n\n"
    "socket.socket.connect = _blocked\n"
)
INTERRUPT = (
    "import signal, sys\n"
    "from easyattrib import MockModel\n"
    "from easyattrib.cli import main\n\n"
    "def _stop(*args, **kwargs):\n"
    "    signal.raise_signal(signal.SIGINT)\n\n"
    "MockModel.complete = _stop\n"
    "sys.exit(main(sys.argv[1:]))\n"
)


class Checker:
    """Run installed commands and keep a compact evidence log."""

    def __init__(self, python, command, env):
        """Store the environment interpreter, console script and process env."""
        self.python, self.command, self.env = python, command, env
        self.log = []

    def call(self, args, *, cwd, expect, module=False, label=None):
        """Run one command, check its exit code and parse JSON output if present."""
        prefix = [self.python, "-m", "easyattrib"] if module else [self.command]
        completed = subprocess.run(
            [*prefix, *map(str, args)],
            cwd=cwd,
            env=self.env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )
        document = None
        if "--json" in args:
            document = json.loads(completed.stdout)
        entry = {
            "command": label
            or " ".join(
                ["python -m easyattrib" if module else "easyattrib", *map(str, args)]
            ),
            "cwd": str(cwd),
            "exit_code": completed.returncode,
        }
        if document is not None:
            entry["ok"] = document["ok"]
            state = document.get("status", {})
            if state:
                entry["state"] = state.get("state")
        self.log.append(entry)
        if completed.returncode != expect:
            raise SystemExit(
                f"{entry['command']} returned {completed.returncode}, expected "
                f"{expect}\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
            )
        return completed, document

    def python_code(self, code, *args, cwd, expect, label):
        """Run Python code with the installed package and record the result."""
        completed = subprocess.run(
            [self.python, "-c", code, *map(str, args)],
            cwd=cwd,
            env=self.env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )
        self.log.append(
            {"command": label, "cwd": str(cwd), "exit_code": completed.returncode}
        )
        if completed.returncode != expect:
            raise SystemExit(
                f"{label} returned {completed.returncode}, expected {expect}\n"
                f"STDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
            )
        return completed


def sha256(path):
    """Return the SHA256 checksum of a file."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extension_workflow(check, users):
    """Run the M4 extension, recovery and analysis commands from the template."""
    exported = "method={entry: ./exported_all_at_once:Method}"
    check.call(
        ["init", "扩展 项目", "--template", "extension", "--json"], cwd=users, expect=0
    )
    project = users / "扩展 项目"
    steps = [
        (["method", "validate", "-c", "extension.yaml", "--json"], 0),
        (
            [
                "method", "validate", "-c", "extension.yaml", "--mode", "samples",
                "--responses", "responses.yaml", "--json",
            ],
            0,
        ),
        (["prepare", "-c", "extension.yaml", "--json"], 0),
        (["run", "-c", "extension.yaml", "--json"], 0),
        (
            [
                "run", "-c", "extension.yaml", "--set", "method=all_at_once",
                "--output", "runs/all_at_once", "--json",
            ],
            0,
        ),
        (["resume", "runs/extension", "--json"], 0),
        (["compare", "runs/extension", "runs/all_at_once", "--json"], 0),
        (["method", "prompts", "prompts/all_at_once", "--method", "all_at_once",
          "--json"], 0),
        (["method", "export", "exported_all_at_once", "--method", "all_at_once",
          "--json"], 0),
        (["method", "validate", "--entry", "./exported_all_at_once:Method",
          "--json"], 0),
        (
            [
                "method", "validate", "-c", "extension.yaml", "--mode", "samples",
                "--set", exported, "--responses", "responses-all_at_once.yaml",
                "--json",
            ],
            0,
        ),
        (["run", "-c", "extension.yaml", "--set", exported, "--output",
          "runs/exported", "--json"], 0),
        (["run", "-c", "extension.yaml", "--set", "experiment.seed=7", "--output",
          "runs/extension-seed7", "--json"], 0),
        (["summarize", "runs/extension", "runs/extension-seed7", "--vary", "seed",
          "--out", "runs/汇总.csv", "--json"], 0),
        (["compare", "runs/extension", "runs/extension-seed7", "--json"], 2),
        (["summarize", "runs/extension", "runs/extension-seed7", "--json"], 2),
        (["inspect", "runs/extension", "case-001", "--json"], 0),
        (["usage", "runs", "--json"], 0),
        (["metrics", "recompute", "runs/extension", "--json"], 0),
        (["diff", "runs/all_at_once", "runs/extension", "--out", "runs/差异.html",
          "--json"], 0),
        (["method", "template", "my_new_method.py", "--json"], 0),
        (["method", "validate", "--entry", "./my_new_method.py:MyMethod",
          "--json"], 0),
        (["options", "dataset", "--json"], 0),
    ]  # fmt: skip
    documents = {}
    for args, expect in steps:
        _, document = check.call(args, cwd=project, expect=expect)
        documents.setdefault(" ".join(args[:2]), document)
    system = project / "prompts/all_at_once/system.txt"
    system.write_text(
        system.read_text("utf-8") + " Distinguish root causes.", encoding="utf-8"
    )
    check.call(["run", "-c", "variant.yaml", "--json"], cwd=project, expect=0)
    if "entry" not in documents["options dataset"]["options"]:
        raise SystemExit("options dataset does not list entry")

    api = check.python_code(
        "from easyattrib import Experiment\n"
        "r = Experiment.from_config('extension.yaml').run('runs-api/extension', "
        "progress=False)\n"
        "print(r.run['fingerprint'])\n",
        cwd=project,
        expect=0,
        label="Python API run of extension.yaml",
    ).stdout.strip()
    cli = json.loads((project / "runs/extension/run.json").read_text("utf-8"))
    if api != cli["fingerprint"]:
        raise SystemExit("Python API and CLI fingerprints differ for extension.yaml")

    interrupted = "runs/中断 扩展"
    completed = check.python_code(
        INTERRUPT,
        "run",
        "-c",
        "extension.yaml",
        "--set",
        "method=all_at_once",
        "--output",
        interrupted,
        "--json",
        cwd=project,
        expect=130,
        label="easyattrib run (user model) with real SIGINT",
    )
    assert json.loads(completed.stdout)["error"]["type"] == "interrupted"
    check.call(["resume", interrupted, "--json"], cwd=project, expect=3)
    _, document = check.call(
        ["resume", interrupted, "--retry-failed", "--replay-uncertain", "--json"],
        cwd=project,
        expect=0,
    )
    assert document["status"]["state"] == "completed"
    model = project / "my_model.py"
    original = model.read_text("utf-8")
    model.write_text(original + "\n# changed\n", encoding="utf-8")
    _, document = check.call(["resume", interrupted, "--json"], cwd=project, expect=2)
    if "model changed" not in document["error"]["message"]:
        raise SystemExit("Changed model code was not rejected on resume")
    model.write_text(original, encoding="utf-8")
    check.call(["resume", interrupted, "--json"], cwd=project, expect=0)
    return {
        "project": str(project),
        "api_cli_fingerprint_equal": True,
        "cross_process_resume": "completed after SIGINT; changed model code rejected",
        "summary_rows": len(documents["summarize runs/extension"]["rows"]),
    }


def main():
    """Create the environment, install the wheel and exercise the CLI workflow."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", help="Wheel to install (default: dist/ build).")
    parser.add_argument(
        "--workdir", help="New folder outside the repository (default: temp)."
    )
    parser.add_argument(
        "--allow-index", action="store_true", help="Allow dependency downloads."
    )
    parser.add_argument("--output", default="verification/m3-cli-install.json")
    args = parser.parse_args()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]["version"]
    wheel = Path(
        args.wheel or ROOT / "dist" / f"easyattrib-{version}-py3-none-any.whl"
    ).resolve()
    work = Path(
        args.workdir or tempfile.mkdtemp(prefix="easyattrib-cli-install-")
    ).resolve()
    if work.is_relative_to(ROOT):
        raise SystemExit("Use a work folder outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        raise SystemExit(f"Work folder is not empty: {work}")
    venv = work / "venv"
    subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True
    )
    scripts = venv / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    command = scripts / ("easyattrib.exe" if os.name == "nt" else "easyattrib")
    index = (
        []
        if args.allow_index
        else ["--no-index", "--find-links", str(ROOT / ".tools/wheels")]
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "--python",
            str(python),
            "install",
            "--disable-pip-version-check",
            *index,
            str(wheel),
        ],
        cwd=work,
        env={
            k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTHONHOME"}
        },
        check=True,
    )
    guard = work / "network-guard"
    guard.mkdir()
    (guard / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"PYTHONPATH", "PYTHONHOME", "PYTHONIOENCODING"}
    }
    env.update(PYTHONPATH=str(guard), PYTHONNOUSERSITE="1")
    check = Checker(str(python), str(command), env)
    users = work / "用户 工作区"
    users.mkdir()

    located = check.python_code(
        "import easyattrib, socket, sys\n"
        "sys.stdout.buffer.write(easyattrib.__file__.encode('utf-8'))\n"
        "try:\n"
        "    socket.create_connection(('example.com', 80), timeout=1)\n"
        "except OSError as exc:\n"
        "    assert 'blocks network' in str(exc), exc\n"
        "else:\n"
        "    raise SystemExit('network was not blocked')\n",
        cwd=users,
        expect=0,
        label="import location and network guard",
    ).stdout.strip()
    if not Path(located).resolve().is_relative_to(venv):
        raise SystemExit(f"easyattrib was imported from {located}")
    completed, _ = check.call(["--version"], cwd=users, expect=0)
    if completed.stdout.strip() != f"easyattrib {version}":
        raise SystemExit(f"Unexpected version output: {completed.stdout!r}")
    completed, _ = check.call(["--help"], cwd=users, expect=0, module=True)
    if "compare" not in completed.stdout or "Exit codes" not in completed.stdout:
        raise SystemExit("python -m easyattrib --help is incomplete")
    check.call(["version", "--json"], cwd=users, expect=0, module=True)

    check.call(
        ["init", "离线 示例", "--template", "demo", "--json"], cwd=users, expect=0
    )
    demo = users / "离线 示例"
    _, document = check.call(["run", "-c", "demo.yaml", "--json"], cwd=demo, expect=0)
    assert document["status"]["state"] == "completed"
    check.call(["run", "-c", "demo.yaml", "--json"], cwd=demo, expect=2)
    check.call(
        ["run", "-c", "demo.yaml", "--resume", "auto", "--json"], cwd=demo, expect=0
    )
    for method in ("random", "step_by_step", "binary_search", "a2p", "echo"):
        check.call(
            [
                "run",
                "-c",
                "demo.yaml",
                "--set",
                f"method={method}",
                "--output",
                f"runs/{method}",
                "--json",
            ],
            cwd=demo,
            expect=0,
        )
    _, document = check.call(["status", "--json"], cwd=demo, expect=0, module=True)
    assert [r["state"] for r in document["runs"]] == ["completed"] * 6
    _, document = check.call(
        ["compare", "runs", "--out", "runs/对比 结果.md", "--json"], cwd=demo, expect=0
    )
    assert len(document["rows"]) == 6
    check.call(
        ["report", "runs/demo", "--out", "runs/报告.html", "--json"],
        cwd=demo,
        expect=0,
    )
    check.call(["report", "runs/demo", "--json"], cwd=demo, expect=0)
    check.call(["options", "method", "--method", "a2p", "--json"], cwd=demo, expect=0)
    api = check.python_code(
        "import json, sys\nfrom easyattrib import Experiment\n"
        "r = Experiment.from_config('demo.yaml').run('runs-api/demo', progress=False)\n"
        "print(r.run['fingerprint'])\n",
        cwd=demo,
        expect=0,
        label="Python API run of demo.yaml",
    ).stdout.strip()
    cli = json.loads((demo / "runs/demo/run.json").read_text(encoding="utf-8"))
    if api != cli["fingerprint"]:
        raise SystemExit("Python API and CLI fingerprints differ")

    completed = check.python_code(
        INTERRUPT,
        "run",
        "-c",
        "demo.yaml",
        "--output",
        "runs-interrupt/中断 运行",
        "--json",
        cwd=demo,
        expect=130,
        label="easyattrib run with real SIGINT during the first model call",
    )
    assert json.loads(completed.stdout)["error"]["type"] == "interrupted"
    interrupted = "runs-interrupt/中断 运行"
    _, document = check.call(["status", interrupted, "--json"], cwd=demo, expect=0)
    assert document["runs"][0]["unconfirmed_requests"] == 1
    check.call(["resume", interrupted, "--json"], cwd=demo, expect=3)
    _, document = check.call(
        ["resume", interrupted, "--retry-failed", "--replay-uncertain", "--json"],
        cwd=demo,
        expect=0,
    )
    assert document["status"]["state"] == "completed"

    check.call(["init", "model project", "--json"], cwd=users, expect=0)
    check.call(
        [
            "experiment",
            "new",
            "baseline",
            "--dataset",
            "whowhen",
            "--method",
            "all_at_once",
            "--json",
        ],
        cwd=users / "model project",
        expect=0,
    )
    _, document = check.call(
        ["run", "-c", "baseline.yaml", "--json"], cwd=users / "model project", expect=2
    )
    assert "Fill in model" in document["error"]["message"]

    m4 = extension_workflow(check, users)

    evidence = {
        "version": version,
        "wheel": str(wheel),
        "wheel_sha256": sha256(wheel),
        "work_folder": str(work),
        "virtual_environment": str(venv),
        "console_script": str(command),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "dependency_source": "index" if args.allow_index else ".tools/wheels",
        "network": "blocked by sitecustomize for every checked command",
        "api_cli_fingerprint_equal": True,
        "m4": m4,
        "commands": check.log,
    }
    target = ROOT / args.output
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", "utf-8"
    )
    print(json.dumps(evidence, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
