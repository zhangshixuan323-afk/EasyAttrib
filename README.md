# EasyAttrib

A Python toolkit for failure attribution in multi-agent systems.

**Interface direction:** CLI is the primary interface.
The Python API remains supported for integration and method development.
Local HTML reports remain available.
The source version 0.2.2 installs the `easyattrib` command and supports `python -m easyattrib`.
Version 0.2.2 adds research-extension and analysis commands. It is not yet released. The 0.2.0 release wheel provides the Python API only and does not install a CLI command.

**User guides:** [Chinese](docs/user-guide.zh.md) · [English](docs/user-guide.en.md)

**Command-line tutorials (0.2.2 source):** [Chinese](docs/cli.zh.md) · [English](docs/cli.en.md)

**Current release (0.2.0):** [Download wheel](releases/v0.2.0/easyattrib-0.2.0-py3-none-any.whl)

**Previous release (0.1.5):** [Download wheel](releases/v0.1.5/easyattrib-0.1.5-py3-none-any.whl) · [Download ZIP with matching guides](releases/v0.1.5/easyattrib-0.1.5-delivery.zip)

The current guides and the example below apply to 0.2.0. For 0.1.5, use the guides in its delivery ZIP.

## Project overview

EasyAttrib analyzes recorded traces from multi-agent systems. A trace contains the actions and messages from a task. The tool helps researchers investigate which agent caused a failure and where the error occurred.

Use EasyAttrib to:

- Run built-in methods: Random, All-at-Once, Step-by-Step, Binary Search, A2P, and ECHO.
- Change prompts or add a custom method. Use shared data and scoring rules to compare methods.
- Save model calls, predictions, and scores. Resume an interrupted run when its settings and code remain compatible.
- Summarize experimental conditions and inspect errors in a local HTML report.

EasyAttrib supports data adapters for Who&When, TracerTraj, and TraceElephant. It prepares data according to your configuration. Datasets are not included in the installation package.

This repository contains source code, tests, and build tools. The wheel is the installation package. Install it to run experiments in your own working directory. ECHO is included.

## How to use EasyAttrib

**1. Download and install.**

Use Python 3.11 or later. Download the 0.2.0 wheel above and place it in your working directory. Open a terminal in that directory and run:

```sh
python -m pip install --upgrade easyattrib-0.2.0-py3-none-any.whl
```

Use the same Python environment for installation and execution. The delivery ZIP contains the same wheel, user guides, and examples.

**2. Run the offline example.**

Save this code as `quickstart.py`. Then run `python quickstart.py`.

```python
from easyattrib import Experiment, MockModel, demo_dataset

result = Experiment(
    demo_dataset(),
    method="all_at_once",
    model=MockModel(),
).run("runs/quickstart", progress=False)

print(result.table())
result.save_html("runs/quickstart.html")
```

The run records are saved in `runs/quickstart/`. Open `runs/quickstart.html` in a browser to inspect the report. Use a new output directory name when you run this example again.

This example uses synthetic data and a Mock model. It does not download data or call a real model. Its scores check the execution flow. They do not measure real attribution quality.

**3. Configure your experiment.**

Follow the Chinese or English user guide linked above. Create `config.yaml` and `backbone.yaml` in your working directory. Select the dataset, sample range, method, and model. Then run the experiment as described in the guide.

Initial dataset downloads and real model calls require network access. Start with a small sample to check your configuration. Then increase the sample count.

You can change prompts or add a custom method. Inspect predictions, model calls, and scores in the run directory.

Use a new run directory after upgrading the package. To resume an old experiment, keep its original package version, configuration, and required source files.

## Command line (0.2.2 source)

Install from this source tree, or build the wheel with `python tools/build_packages.py`
and install `dist/easyattrib-0.2.2-py3-none-any.whl`. Then run the offline example.
It needs no API key and no network:

```sh
python -m pip install .
easyattrib init demo-project --template demo
cd demo-project
easyattrib run -c demo.yaml
easyattrib status
easyattrib report runs/demo --out runs/demo.html
```

`python -m easyattrib` works the same way. Add `--json` to any command for one
machine-readable JSON document on stdout. See the command-line tutorial for
configuration overrides, path rules, resume, comparison and exit codes.

User datasets, methods and models load from the configuration by `entry`.
This offline project shows them with the method, analysis and recipe commands:

```sh
easyattrib init ext-project --template extension
cd ext-project
easyattrib method validate -c extension.yaml
easyattrib run -c extension.yaml
easyattrib resume runs/extension
easyattrib inspect runs/extension case-001
easyattrib recipe list
```

Further commands: `prepare`, `rescore`, `usage`, `summarize`, `diff`,
`method template|export|prompts|validate` and `recipe show|reference|run`.

## Development checks

Write all Python code according to the existing Ruff configuration in
`pyproject.toml`. This includes packages, tests, examples, and tools. Use the
Ruff version pinned in the development dependencies. Both Ruff checks below
are required by CI. Do not bypass rules with unjustified exclusions or `noqa`.
Format changed code with `python -m ruff format .` before checking it.

Install the development dependencies before running the offline tests:

```sh
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -B tools/run_tests.py
```

After building the wheel, `python tools/verify_install.py` checks the Python API
and `python tools/verify_cli_install.py` installs the wheel in a new virtual
environment outside the repository and checks both command entry points offline,
including the extension, cross-process resume and analysis workflow.

The tests retain the unittest runner and use pytest assertions and exception
checks. The checksum-pinned upstream fixture is stored as `.py.txt` test data;
its original bytes are verified by the tests.
