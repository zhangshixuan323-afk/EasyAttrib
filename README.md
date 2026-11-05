# EasyAttrib

A Python toolkit for failure attribution in static agent traces.

**[中文用户手册](docs/user-guide.zh.md) · [English user guide](docs/user-guide.en.md)**

## Download and install

Download the complete [0.1.5 wheel or delivery ZIP](releases/v0.1.5/).
No Git clone or prebuilt user project is required. ECHO is bundled in the same wheel.

```sh
python -m pip install easyattrib-0.1.5-py3-none-any.whl
```

Use Python 3.11+. Pip installs PyYAML, PyArrow and Rich. Use the same Python to run
experiments. A virtual environment is optional. Public PyPI publication is not
required for this wheel installation and is not claimed here.

## Your own experiment

Create backbone.yaml and baseline.yaml in your project. The manuals provide their
complete contents and explain every step from an empty directory. Then write run.py:

```python
from pathlib import Path
from easyattrib import Experiment

if __name__ == "__main__":
    experiment = Experiment.from_config(Path(__file__).with_name("baseline.yaml"))
    experiment.run(resume="auto")
```

The package prepares data, records progress, saves metrics-first prediction reports
and resumes compatible saved work. You do not implement logging or recovery yourself.

```python
from easyattrib import list_options, export_prompts, status, resume

list_options("dataset")
# Run once when you want editable copies of the built-in prompts:
export_prompts("all_at_once", "my_prompts")
status(root="runs")
# Optional: reopen a specific saved experiment.
resume("baseline", root="runs")
```

The six built-in methods are random, all_at_once, step_by_step, binary_search,
a2p and echo. The datasets are Who&When, TracerTraj and the text-only TraceElephant
scope. `limit` defaults to `full` and also accepts positive integers. Use `limit: 1`
for an initial experiment. Downloads are verified and cached.

Real model calls use a user-configured compatible API. A private backbone YAML can
hold credentials; run records and reports redact them. Never publish that private
file. `create_project("new_directory")` optionally generates starting files, but
users can create each file themselves as shown in the manuals.

## Documentation

- [Configuration fields and defaults](docs/config-reference.zh.md); `list_options()` prints English reference tables.
- [Method sources and adaptations](docs/methods.md)
- [Dataset scope and versions](docs/datasets.md)
- [Modify a method](docs/modify-method.md)
- [Add a method](docs/add-method.md)
- [Add a dataset](docs/add-dataset.md)
- [Reproduce and compare experiments](docs/reproduce.md)
- [Testing and release verification](docs/testing.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)

## Source development

```sh
python -m pip install -r requirements.txt
python -B tools/run_tests.py
```

The source tree keeps ECHO as a separate module using public method contracts;
the distribution includes it. Do not separately install the historical
`easyattrib-echo` package alongside the complete wheel.

## Scope and limits

This release supports single-decisive-error attribution in static text logs.
It has no concurrent scheduler, product CLI, Web UI, local-weight inference or
automatic budget controller. Thinking switches explicitly map DeepSeek; other
services use their documented native parameters with `thinking: auto`.

Offline checks and installation checks do not prove real-model accuracy or
original-paper numerical reproduction. Windows/Python 3.12 was checked locally;
the CI matrix targets additional environments. Upgrades change code fingerprints.
Old records remain readable, but old runs should resume in their original environment.
