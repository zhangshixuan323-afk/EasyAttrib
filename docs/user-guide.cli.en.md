# EasyAttrib CLI user guide

Version 0.2.5. [中文](user-guide.cli.zh.md) · [Python guide](user-guide.python.en.md) · [Command reference](cli-reference.md)

## 1. Install

Download the [wheel](../releases/v0.2.5/easyattrib-0.2.5-py3-none-any.whl).
Use Python 3.11 or later. In a new working directory, create an isolated environment:

```sh
python -m venv .venv
```

Activate it with `.venv\Scripts\Activate.ps1` in PowerShell, or
`source .venv/bin/activate` on macOS/Linux. If PowerShell blocks activation,
use `.venv\Scripts\python.exe` for installation and prepend the environment Scripts folder to PATH:

```powershell
$env:Path = "$PWD\.venv\Scripts;" + $env:Path
```
Install the wheel using that environment's Python, replacing the download path:

```sh
python -m pip install /path/to/easyattrib-0.2.5-py3-none-any.whl
easyattrib --version
```

Expect `easyattrib 0.2.5`. Dependency installation needs network access.
For a key-free first try, follow the [offline example](../README.md#try-it-offline).

## 2. Create a project and configure a model

```sh
easyattrib init project
cd project
```

Edit `backbone.yaml`. Replace model and API URL placeholders with values from your
provider; remove the brackets and keep matching quotes. Supply `api_key` locally
or set `EASYATTRIB_API_KEY`. Keep credentials private. The API URL is not a provider's
announcement page. Project initialization creates `runs/` and `reports/`.

## 3. Generate five experiments

```sh
easyattrib experiment new ww-all --dataset whowhen --method all_at_once
easyattrib experiment new ww-step --dataset whowhen --method step_by_step
easyattrib experiment new tt-binary --dataset tracertraj --method binary_search
easyattrib experiment new tt-a2p --dataset tracertraj --method a2p
easyattrib experiment new te-echo --dataset traceelephant --method echo
```

Each command creates a YAML file without overwriting existing files. Defaults are
20 samples, one repeat, seed 42 and no reference-answer visibility. Who&When uses
Hand-Crafted. Samples follow the adapter's default order, not random sampling.
Use the same model settings for all runs. `experiment new NAME` without method or
dataset creates editable `[Enter ...]` placeholders instead.

## 4. Explore and prepare

```sh
easyattrib options dataset
easyattrib options model
easyattrib options method --method a2p
easyattrib method validate -c ww-all.yaml
easyattrib prepare -c ww-all.yaml
easyattrib prepare -c tt-binary.yaml
easyattrib prepare -c te-echo.yaml
```

Default validation checks method loading, interfaces and serializable configuration.
Preparation downloads and verifies data without calling a model. Archive datasets
may download the full archive even when selecting 20 samples.

## 5. Run and recover

```sh
easyattrib run -c ww-all.yaml --resume auto
easyattrib run -c ww-step.yaml --resume auto
easyattrib run -c tt-binary.yaml --resume auto
easyattrib run -c tt-a2p.yaml --resume auto
easyattrib run -c te-echo.yaml --resume auto
```

Run each command separately; resolve authentication or model errors before continuing.
Real model calls are billed by your provider. These are 100 sample attributions,
not necessarily 100 requests. `--resume auto` starts a run or reuses saved progress.

```sh
easyattrib status
easyattrib status runs/ww-all
easyattrib resume runs/ww-all
```

Use `--retry-failed` to retry recorded failures. `--replay-uncertain` permits resending
requests whose completion is unknown and may cause duplicate billing. Keep settings
and the original environment when resuming. Exit codes are described in the command reference.

## 6. Compare and report

```sh
easyattrib usage runs
easyattrib metrics show runs/ww-all
easyattrib compare runs/ww-all runs/ww-step --out reports/whowhen.csv
easyattrib compare runs/tt-binary runs/tt-a2p --out reports/tracertraj.csv
easyattrib diff runs/ww-step runs/ww-all --out reports/whowhen-diff.html
easyattrib diff runs/tt-a2p runs/tt-binary --out reports/tracertraj-diff.html
easyattrib report runs/te-echo --out reports/echo.html
```

Open HTML files in a browser. Use a new filename or `--force` for existing outputs.
Assess agent, step and joint accuracy alongside validity, failures, abstentions,
requests, tokens and timing. Unknown cost does not mean zero.
Do not compare all three datasets as one group. ECHO has no same-dataset control
in this five-run plan. Twenty samples and one repeat are exploratory, not precise paper reproduction.

## 7. Inspect and customize

Find a sample ID in the report, then replace SAMPLE_ID below:

```sh
easyattrib inspect runs/ww-all SAMPLE_ID
easyattrib inspect runs/ww-step SAMPLE_ID
easyattrib inspect runs/ww-all SAMPLE_ID --json
easyattrib method prompts exported-prompts/a2p --method a2p
easyattrib method export exported-methods/a2p --method a2p
```

JSON includes prompts and raw responses. Inspect disagreements between methods.
Preserve `{{...}}` prompt variables: the toolkit fills them, unlike configuration placeholders.
For optional analysis:

```sh
easyattrib metrics recompute runs/ww-all
easyattrib summarize runs/ww-all runs/ww-step --vary method --out reports/summary.csv
```

Recomputation uses saved predictions and labels, not new model calls, and is normally
unnecessary after a successful run. Summaries describe declared differences and
repeat statistics; one repeat cannot establish stability. See [results reference](results-reference.md).

## Load credentials from .env (since 0.2.4)

Create `.env` next to `backbone.yaml` (new projects include `.env.example`):

```dotenv
EASYATTRIB_API_KEY=your-private-key
```

Both the CLI and `Experiment.from_config(...)` read it automatically; no `load_dotenv()` call is needed.
Leave `api_key` empty in the backbone. Keep model settings and experiment parameters in YAML.
Never commit or share `.env`; leave credentials blank in `.env.example`.

The default is `.env` beside the model configuration file, or beside the experiment file for an inline model.
Set `env_file: ./credentials/local.env` in model settings to select another file, relative to the model configuration file.
Direct `OpenAICompatibleModel(...)` construction defaults to `.env` in the current directory at construction time; `env_file` is also accepted.
Only the variable named by `api_key_env` (default `EASYATTRIB_API_KEY`) is read. The process environment is unchanged and `${...}` interpolation is disabled.
Nonempty environment credentials take precedence, followed by an explicit `api_key`, `.env`, and the private backbone credential used during restoration.
A missing file or variable preserves existing fallback behavior: prompt in an interactive terminal, otherwise report missing credentials.
Run records store the resolved absolute path, never the key; restoration from another directory still uses that path. After moving a project, keep that path available or set the environment variable.
