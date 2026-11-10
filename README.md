# EasyAttrib

A Python toolkit for failure attribution in multi-agent systems.

**User guides:** [Chinese](docs/user-guide.zh.md) · [English](docs/user-guide.en.md)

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

## Development checks

Install the development dependencies before running the offline tests:

```sh
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -B tools/run_tests.py
```

The tests retain the unittest runner and use pytest assertions and exception
checks. The checksum-pinned upstream fixture is stored as `.py.txt` test data;
its original bytes are verified by the tests.
