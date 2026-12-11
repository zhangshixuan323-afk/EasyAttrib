# CLI command reference

[CLI user guide](user-guide.cli.en.md) · [中文](user-guide.cli.zh.md) · [Python guide](user-guide.python.en.md) · [API and configuration reference](api-reference.md)

Version: 0.2.5 and later. Version 0.2.0 and earlier have no command-line entry point.

After installation, use the `easyattrib` command to configure, run and manage experiments without writing a script.
`python -m easyattrib` is identical to `easyattrib`. Use it when `easyattrib` is not on your PATH.
The command line and the Python API share configuration validation, the experiment kernel, scoring and record formats.

## Check the installation and environment

```sh
easyattrib --version
python -m easyattrib --help
easyattrib doctor
easyattrib doctor -c ww-all.yaml --ping
```

`doctor` checks Python/package versions, cache location (`EASYATTRIB_CACHE_DIR`), HuggingFace endpoint (`HF_ENDPOINT`), configuration validity, and credential availability. Add `--ping` to send one minimal completion probe to verify endpoint auth and model ID.

## Offline example: no key, no network

```sh
easyattrib init demo-project --template demo
cd demo-project
easyattrib run -c demo.yaml
easyattrib status
easyattrib run -c demo.yaml --set method=random --output runs/random
easyattrib compare runs --out runs/compare.md
easyattrib report runs/demo --out runs/demo.html
```

The example uses two synthetic traces in the Who&When file format and the offline Mock model.
The scores check the workflow only. They do not measure attribution quality.
Open `runs/demo.html` in a browser to inspect the report.

## Create and run an experiment

```sh
easyattrib init my-project
cd my-project
# Edit backbone.yaml with your model ID, API URL and credentials.
easyattrib experiment new ww-all --dataset whowhen --method all_at_once
easyattrib prepare -c ww-all.yaml
easyattrib run -c ww-all.yaml --resume auto
```

`init` creates shared model settings, `runs/` and `reports/`.
`experiment new NAME` creates `NAME.yaml`, never overwriting an existing file.
Defaults: 20 samples, one repeat, seed 42; Who&When uses Hand-Crafted.
Use `--limit`, `--subset`, `--dataset` and `--method` to fill the configuration.
Without dataset or method, the file contains `[Enter ...]` placeholders.
Replace their contents and remove the brackets, keeping the quotes.
Model settings are shared through `backbone.yaml`; keep it private.

See the [first-run walkthrough](user-guide.cli.zh.md) for five experiments across three datasets.

## Progress, resume and retry

```sh
easyattrib status                     # list every run below ./runs
easyattrib status runs/baseline       # show one run
easyattrib status -c baseline.yaml    # show the run at the configured output
easyattrib resume runs/baseline       # resume from the run records; no config file needed
easyattrib resume -c baseline.yaml    # resume from the original config and check it is unchanged
```

- Ctrl+C keeps saved progress, releases the run lock and exits with code 130.
- Resume reuses completed samples and model responses.
- Recorded failed samples are not repeated unless you add `--retry-failed`.
- Requests with an unknown outcome, such as a request in flight at interruption, are not resent by default.
  Add `--replay-uncertain` only if you accept possible duplicate charges. Samples already recorded as failed also need `--retry-failed`:

  ```sh
  easyattrib resume runs/baseline --retry-failed --replay-uncertain
  ```

- Use `--workers N` on `run` or `resume` for sample-level concurrency without changing protocol fingerprints or seeds.
- Use `--max-consecutive-errors N` on `run` or `resume` to pause scheduling after `N` consecutive model/uncertain failures so you can inspect and resume.
- Resume is rejected when the configuration, overrides, dataset selection, package version or method code changed. Use a new output directory instead.

## Compare and report

```sh
easyattrib compare runs/a runs/b --out compare.md
easyattrib compare runs --out compare.csv
easyattrib compare runs --out compare.tex
easyattrib report runs/a
easyattrib report runs/a --out a.html --errors-only --limit 50 --no-calls
easyattrib report runs/a --out a.md
easyattrib report runs/a --out a.tex
```

- `compare` accepts only runs with an identical evaluation protocol: dataset, samples, visible information, scoring and model settings. Compare each group separately.
- Without `--out`, `report` writes a new report to `RUN_DIR/reports/`, with metrics first and per-sample predictions after them.
- `.md`, `.csv` and `.tex` (LaTeX `booktabs`) contain the metric table. `.html` is a local report that opens offline; use `--errors-only`, `--limit N` and `--no-calls` to keep large benchmark reports compact.
- An existing `--out` file is not overwritten unless you add `--force`.

## Research extensions: your own dataset, method and model

Reusable components live in your own Python files or installed packages. The configuration loads them by `entry`.
The format is `module_or_file:factory`, as for `method.entry`. You do not modify EasyAttrib or its Runner.
Create an offline example project first:

```sh
easyattrib init ext-project --template extension
cd ext-project
easyattrib run -c extension.yaml
```

The key fields of `extension.yaml`:

```yaml
dataset:
  entry: ./my_dataset.py:load      # factory that returns a Dataset
  path: ./data/benchmark.json      # optional; passed to the factory as path=
  parameters: {}                   # optional; other keyword arguments
method:
  entry: ./my_method.py:KeywordMethod
model:
  entry: ./my_model.py:create      # factory that returns a model object
  parameters: {keywords: ["5", "Lyon"]}
```

- Use either `dataset.entry` or `dataset.name`. `limit` and `sample_ids` work as before. `subset` and `cache_dir` apply only to built-in automatic datasets.
- Use either `model.entry` or `model.backend`. `model.entry` accepts only `parameters`. The model must provide `configuration()`, `redact()` and `complete()`.
- `model.parameters` is saved in run records. Credential-like names (for example `api_key`, `token`) are rejected. Read credentials from environment variables inside the factory.
- A backbone file may also contain `entry`. Relative paths in it start from the backbone file's folder.

Recovery rules:

- `easyattrib resume RUN_DIR` rebuilds the method and model from their saved factories in a new process, then checks their code and parameter identity. Data comes from the run's snapshot; the dataset factory is not executed again.
- Changed model or method code or parameters stop the resume with exit code 2. Components are never replaced silently. A missing factory file is rejected too.
- `easyattrib resume -c CONFIG` executes the dataset factory again. A changed dataset factory or parameter is rejected as well.

In Python, `load_dataset(entry, path=..., parameters=..., base_dir=...)` and `load_model(entry, parameters=..., base_dir=...)` return the same objects.
They share one loader with the configuration, and their runs resume the same way.

## Method development tools

No `easyattrib method` command calls a model.

```sh
easyattrib method template my_new_method.py                 # runnable method file; never overwrites
easyattrib method export exported_a2p --method a2p           # editable source and prompts of a built-in method
easyattrib method export exported_variant -c variant.yaml    # built-in method with the prompt edits of a config
easyattrib method prompts prompts/a2p --method a2p           # every prompt slot as .txt
easyattrib method prompts prompts/mine --entry ./my_method.py:MyMethod
```

Select the method with exactly one of `--method NAME` (built-in), `--entry ENTRY [--param KEY=VALUE]...` (relative to the current folder) or `-c CONFIG [--set ...]` (the method section of a configuration).
Load an exported package with `entry: ./exported_a2p:Method`.

Offline validation has two separate modes:

```sh
easyattrib method validate --entry ./my_new_method.py:MyMethod            # static (default)
easyattrib method validate -c extension.yaml --mode samples --responses responses.yaml
```

| Mode | Checks | Data | Model |
| --- | --- | --- | --- |
| `static` | Method interface; `configuration()` is serializable. | Not read. | Not built. |
| `samples` | Runs `predict` on each sample of `-c` with its task and checks each prediction. | Prepared from the configuration; built-in automatic datasets may download. | Not called. `ctx.chat` returns the scripted `--responses` in order. |

`--responses` is a YAML or JSON mapping from sample ID to a list of response strings. Unknown sample IDs are an error (exit code 2).
Validation that passes returns 0. Method errors or invalid predictions return 3 and are listed in `report.errors`.
Validation checks the interface and output format. It does not prove attribution quality.

Recommended flow: `method export` or `method prompts` → edit → `method validate` (static, then samples) → `run` → `compare`.

## Data preparation and offline analysis

```sh
easyattrib prepare whowhen --subset Hand-Crafted --limit 5 --cache-dir .cache/datasets
easyattrib prepare -c baseline.yaml
easyattrib metrics recompute runs/a
easyattrib usage runs
easyattrib inspect runs/a SAMPLE_ID --repeat 0
easyattrib summarize runs/a runs/b --vary seed --out summary.csv
easyattrib diff runs/variant runs/baseline --out diff.html
```

| Command | Purpose | Side effects |
| --- | --- | --- |
| `prepare NAME` | Download, verify and cache selected samples of a built-in dataset. | Network download. No model call. No run directory. |
| `prepare -c CONFIG` | Prepare only the dataset section of a configuration. | Built-in automatic datasets download; `dataset.entry` runs local code. No method or model is built. |
| `metrics recompute RUN...` | Recompute metrics from saved predictions and write `metrics.json`. | No model call. Active runs are rejected. |
| `usage RUN...` | Recorded requests, tokens, cost and model time. Unconfirmed values are null (`unknown`). | Read-only. |
| `inspect RUN ID` | One sample: visible trace, label, prediction, correctness and model calls. | Read-only. `--json` includes full prompts and raw responses. |
| `summarize PATH... --vary VAR` | Group by the declared variables; mean and sample standard deviation over repeats. | Read-only. |
| `diff CURRENT BASELINE --out F.html` | Local HTML report that marks changes of CURRENT relative to BASELINE. | Read-only; writes the HTML file. |

Strict comparison and explicit-variable summaries stay separate:

- `compare` accepts only runs with an identical protocol_id. For example, runs with different seeds are rejected.
- `summarize` requires `--vary` for each variable that may differ: `seed`, `repeats`, `model`, `model.*`, `method` or `method.*`. Undeclared settings, samples, scoring and implementation must match.
- `summarize` reports means and sample standard deviations. These are not confidence intervals.
- `diff` requires the same evaluation conditions, repeat count and engine in both runs.

## Commands

| Command | Purpose |
| --- | --- |
| `easyattrib --version` / `easyattrib version` | Show the version. |
| `easyattrib experiment new NAME` | Generate a new experiment YAML file. |
| `easyattrib metrics show RUN` | Read saved evaluation metrics. |
| `easyattrib init DIR [--template baseline\|demo\|extension]` | Create a project. Never overwrites a folder. |
| `easyattrib options [SECTION] [--method NAME]` | List fields, defaults and choices. |
| `easyattrib run -c CONFIG [--output DIR] [--set KEY=VALUE]...` | Prepare data and run an experiment. |
| `easyattrib status [PATH] [-c CONFIG]` | Show saved progress. Calls no model. |
| `easyattrib resume RUN_DIR` / `resume -c CONFIG` | Resume a run. |
| `easyattrib compare PATH... [--out FILE]` | Strict protocol comparison. |
| `easyattrib report RUN_DIR [--out FILE]` | Export the report of one run. |
| `easyattrib prepare NAME` / `prepare -c CONFIG` | Prepare data only. Builds no method or model. |
| `easyattrib metrics recompute RUN...` | Recompute metrics offline. |
| `easyattrib usage RUN...` | Show recorded usage. |
| `easyattrib inspect RUN SAMPLE_ID [--repeat N]` | Show one sample. |
| `easyattrib summarize PATH... --vary VAR` | Explicit-variable summary (ablation). |
| `easyattrib diff CURRENT BASELINE --out F.html` | HTML difference report. |
| `easyattrib method template\|export\|prompts\|validate` | Method template, baseline export, prompt export, offline validation. |

Every subcommand accepts `-h`, `--json`, `--quiet` and `--traceback`.

## Configuration overrides

Precedence, lowest first: configuration file, `--set` (in order), `--output`, recovery options.

- `--set KEY=VALUE` uses dotted names, for example `--set dataset.limit=5` or `--set method.parameters.threshold=0.5`.
- VALUE is parsed as YAML: `5` is an integer, `false` a boolean, `[a, b]` a list and `{name: a2p}` an object. Quote strings that look like numbers, for example `--set 'dataset.sample_ids=["001", "002"]'`.
- `--set` does not accept `output`, `resume`, `retry_failed` or `replay_uncertain`. Use the dedicated options.
- When `model` is a backbone file path, `--set model.xxx` is rejected. Edit that file instead.
- Boolean options: omitted inherits the configuration value (false when absent); `--retry-failed` sets true; `--no-retry-failed` sets an explicit false that overrides a configured true. `--replay-uncertain` works the same way.
- `run --resume auto|true|false`: `auto` resumes existing records or starts a new run. Omitted inherits the configuration.
- `resume -c` needs the same `--set` and `--output` values as the original run.

## Path rules

- Paths on the command line (`-c`, `--output`, `--out`, run directories, the `init` folder) are relative to the current folder.
- Paths inside a configuration (`output`, `dataset.path`, `dataset.cache_dir`, `dataset.entry`, the backbone file, `prompt_files`, `method.entry`, `model.entry`) are relative to the configuration file. An `entry` inside a backbone file is relative to that file.
- `method --entry` and `--responses` are command-line paths, relative to the current folder.
- Paths given with `--set` behave like paths in the file: they are relative to the configuration file.
- Paths may contain non-ASCII characters and spaces. Quote paths that contain spaces.
- A new run directory must not exist. For a folder with run records, resume it or choose another folder.

## Output modes

| Mode | stdout | stderr |
| --- | --- | --- |
| default | progress, data preparation, summary, next steps | errors and hints |
| `--json` | exactly one JSON object | progress, data preparation, summary, errors |
| `--quiet` | nothing | errors only |

Every JSON object has `schema` (currently `easyattrib.cli/1`), `command`, `ok` and `exit_code`.
Errors add `error.type`, `error.category`, `error.message` and `error.hint`.
`run` and `resume` add `output`, `status`, `metrics`, `usage` and `report`.
Non-ASCII characters in JSON are escaped as `\uXXXX`, so the output parses on any console encoding.

On a Windows console that does not use UTF-8, non-ASCII paths in human-readable output appear escaped.
Set the environment variable `PYTHONUTF8=1` to display them unchanged.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success. For `run` and `resume`, every sample finished and nothing needs attention. |
| 1 | Runtime error, for example another process is writing the same run. |
| 2 | Usage or input error: arguments, configuration, missing files, existing output, changed configuration on resume, or different protocols in a comparison. |
| 3 | The run finished with failed samples or unconfirmed requests. Results are saved; inspect the report and retry. `method validate` also returns 3 when it finds errors. |
| 130 | Interrupted by Ctrl+C. Progress is saved and the lock is released. |

Add `--traceback` to show the full Python traceback.

## Relation to the Python API

With the same configuration, `easyattrib run -c config.yaml` and `Experiment.from_config("config.yaml").run()` produce the same inputs, requests, predictions and scores.
Reusable custom datasets, methods and models load from the command line by `entry` (section 6). Only temporary Python objects, runtime component replacement and progress callbacks need the Python API.
The command line can show, compare and report any run. When a run uses a method or model object that cannot be rebuilt from its records, `easyattrib resume` says so; use `Experiment.open(...).resume(method=..., model=...)` instead.
