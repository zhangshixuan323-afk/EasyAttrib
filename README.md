# EasyAttrib

A Python toolkit for **single-decisive-error attribution in static agent traces**.
It separates public trace inputs from evaluation labels, implements paper-based
baselines, and saves predictions and model calls for offline inspection.

M1 is complete as a project milestone, following the owner's decision on 2026-11-04.
The delivered scope covers the toolkit, source installation and offline verification.
Real-model accuracy, original-paper result reproduction and external user trials
are **not** yet validated. Mock scores are not research results.

M2 adds editable prompts and parameters, baseline source exports, method templates,
offline contract checks and custom-method configuration loading. See
[Modify and evaluate a method](docs/modify-method.md), or run
`python examples/method_development.py` for an offline walkthrough.
Real API validation and external researcher trials remain pending.

## Install

The primary distribution is this GitHub repository. [中文安装与使用](docs/install.zh.md).
Install the core and independent ECHO package together through requirements.

Python 3.11 or newer is required. Local verification currently uses Windows and
Python 3.12; the other CI matrix entries are targets, not completed local checks.

```sh
git clone https://github.com/zhangshixuan323-afk/EasyAttrib.git
cd EasyAttrib
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import easyattrib, easyattrib_echo; print(easyattrib.__version__)"
```

macOS/Linux: use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.
Check `python --version` first. If Python is unavailable, install Python 3.11+
before creating the environment. On Windows, `py -3` can be used to create it
when that command reports a supported version. No developer-specific path is required.

For optional Parquet support, install `requirements-parquet.txt` instead.
Requirements installs the local packages; package dependency metadata remains
in `pyproject.toml`. Wheel/ZIP builds remain optional distribution artifacts.

## Run a real experiment

Obtain the native dataset from its publisher (see [data instructions](docs/datasets.md)).
Copy `configs/user-model.example.json` to `configs/experiment.json`, then fill in
your data path, method, model ID, service URL and generation settings. Relative
paths resolve against the configuration file. The example selects five samples.

```powershell
$env:EASYATTRIB_API_KEY = 'your-key'
.\.venv\Scripts\python.exe examples/configured_run.py configs/experiment.json
```

Use `random` on real data without model credentials. For other methods, a model
configuration is required; there is no silent fallback to mock. To resume, keep
the same settings and output directory, set `resume` to true and run again.
See [reproduction and recovery](docs/reproduce.md) for uncertain requests.

For an explicitly simulated quickstart, run `examples/quickstart.py` with the
environment's Python.

The quickstart is fully offline and does not need a key, model, or dataset download.
ECHO is a separate distribution (`easyattrib-echo`) to exercise the public method
extension interface. The core package has no required third-party dependencies.

## Python API

The shared configuration API is also available directly:

```python
from easyattrib import run_config
result = run_config("configs/experiment.json")
```

`configure_experiment(path)` prepares a job without model calls. Its `.run()`
executes it. Python dictionaries use the same validation and require `base_dir`.
Future CLI and Web interfaces should reuse this API and the existing kernel.
Neither front end is implemented yet.

```python
from easyattrib import Experiment, demo_dataset

result = Experiment(demo_dataset(), method="random", seed=42).run("runs/demo")
print(result.table())
result.save_report("runs/demo/report.md")
result.rescore()                       # no model call
```

Use a new directory for a new experiment. To continue the same experiment:

```python
result = Experiment(demo_dataset(), "random", seed=42).run("runs/demo", resume=True)
```

The six methods are `random`, `all_at_once`, `step_by_step`, `binary_search`,
`a2p`, and `echo`. They retain their own control flow. There is no common trace
compressor, candidate filter, automatic truncation, or LLM format-repair step.
ECHO retains the hierarchical extraction that is part of its paper design.

## User-supplied models

```python
from easyattrib import Experiment, OpenAICompatibleModel, load_whowhen

model = OpenAICompatibleModel(
    model="YOUR_MODEL_ID",
    base_url="https://YOUR_PROVIDER/v1",
    api_key_env="EASYATTRIB_API_KEY",
    parameters={"temperature": 0, "max_tokens": 20000},
)
dataset = load_whowhen("/path/to/Who&When")
# Set EASYATTRIB_API_KEY in your environment before calling run().
result = Experiment(dataset, "a2p", model).run("runs/my-experiment")
```

The client supports the chat-completions wire format. Native provider APIs with
different request formats need a custom model transport. Provider-specific
generation parameters are passed explicitly; unsupported parameters are not
silently dropped. ECHO applies its own analyst temperatures and `top_p`.

No key value belongs in a config file. The example configuration files contain
only an environment-variable name. No provider, model or credential from a
developer's historical experiment is embedded in the package.

## Guides and evidence

- [从零开始的手动验收（含 Ctrl+C 中断与恢复）](docs/manual-acceptance.zh.md)
- [Quick start](docs/quickstart.md)
- [Reproduce and compare baselines](docs/reproduce.md)
- [Add a method](docs/add-method.md)
- [Add a dataset](docs/add-dataset.md)
- [Paper-to-implementation map](docs/methods.md)
- [Data support and version caveats](docs/datasets.md)
- [Offline validation](verification/README.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)

Run the offline checks with `python -B tools/run_tests.py`. Tests disable socket
connections. CI runs these checks without model keys or downloaded benchmarks.

The public API and result format are versioned at `0.1.1` and `1` respectively.
Future breaking changes must include migration notes. A public-release maintainer
and external user trial are follow-up work after M1 closure.

