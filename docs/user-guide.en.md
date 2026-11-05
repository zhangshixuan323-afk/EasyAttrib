# EasyAttrib user guide

Version: 0.1.5. For users who have their own Python file but no experiment configuration or data yet.
[中文](user-guide.zh.md) · [API and configuration reference](api-reference.md)

## 1. About EasyAttrib

EasyAttrib is a tool and experiment platform for failure-attribution researchers.
The Python package is available now. CLI and Web UI are planned for later work.
It includes ready-to-run baselines and evaluation benchmarks.
You can modify baselines or integrate your own method in your project, then evaluate and compare results.

## 2. Install from zero

Python 3.11+ is required. This release was checked on Windows with Python 3.12.

Download easyattrib-0.1.5-py3-none-any.whl from the [v0.1.5 download directory](https://github.com/zhangshixuan323-afk/EasyAttrib/tree/main/releases/v0.1.5).

Choose your own working directory. This guide uses D:\my-research as an example.
Create the directory, place the wheel there, then run:

```powershell
cd D:\my-research
python -m pip install .\easyattrib-0.1.5-py3-none-any.whl
python -c "import easyattrib, easyattrib_echo; print(easyattrib.__version__)"
```

The version should be 0.1.5.
Use the same Python to install and run. Otherwise ModuleNotFoundError can occur.
Initial public-data preparation and model API calls require network access.

## 3. Create the minimum files

Your directory may be empty or contain only run.py. Create these three files:

```text
my-research/
    run.py
    config.yaml
    backbone.yaml
```

### 3.1 Create backbone.yaml

This is your model configuration. Multiple experiments can reference the same file.
The example below uses the official DeepSeek API. A third-party service needs its own model ID and URL.

```yaml
backend: openai-compatible
provider: auto
model: deepseek-flash
base_url: https://api.deepseek.com
api_key: "YOUR_API_KEY"
thinking: auto
timeout: 120
parameters:
  max_tokens: 20000
```

Replace YOUR_API_KEY with your key. Do not upload this private file to a public repository.
The package does not copy the key into experiment snapshots or reports.
You can omit api_key and use the EASYATTRIB_API_KEY environment variable.

thinking accepts auto, enabled and disabled.
auto does not add a thinking switch; it uses the service default.
20000 is the default output limit, not a guaranteed output length. Service limits can differ.

If you do not have an API account yet, replace the entire file with:

```yaml
backend: mock
```

Mock needs no key. It checks execution only, not attribution quality.

### 3.2 Create config.yaml

```yaml
dataset:
  name: whowhen
  limit: 1

method: all_at_once
model: ./backbone.yaml

task:
  reveal_answer: false
  step_tolerance: 0

experiment:
  seed: 42
  repeats: 1

output: ./runs/baseline
```

This example evaluates one sample. Omitting limit defaults to full: all valid samples in the selected scope.
limit also accepts any positive integer. Requesting more samples than available raises an error.
The package prepares data automatically. Manual downloading is not required.
cache_dir selects a cache location; the default is .cache/easyattrib/datasets under the user directory.

### 3.3 Create or edit run.py

Use the Experiment class as needed. See the [Experiment API reference](api-reference.md#easyattribexperimentexperiment) for inputs, outputs and behavior.
The [API index](api-reference.md) covers all classes and functions. A minimal example:

```python
from pathlib import Path
from easyattrib import Experiment

if __name__ == "__main__":
    experiment = Experiment.from_config(
        Path(__file__).with_name("config.yaml")
    )
    experiment.run(resume="auto")
```

## 4. Run and inspect results

```powershell
python run.py
```

The package creates runs/baseline:

| File | Contents |
| --- | --- |
| reports/unique-file.md | Metrics first, then per-sample predictions, explanations and errors. |
| report.md / report.csv | Current metric tables. |
| run.json | Samples, protocol, method and model settings. |
| predictions.jsonl | Predictions and execution states. |
| calls.jsonl | Model requests, raw responses and usage. |
| cases.json / labels.json | Public input snapshots and separate evaluation labels. |
| metrics.json | Metrics, denominators and state counts. |

## 5. Obtain and edit the original prompt

Built-in methods do not need local prompt files. method: all_at_once uses the complete built-in official templates.
Export a copy only when you want to edit it.

Create export_prompts.py:

```python
from pathlib import Path
from easyattrib import export_prompts

if __name__ == "__main__":
    export_prompts(
        "all_at_once",
        Path(__file__).parent / "prompts" / "all_at_once",
    )
```

Run python export_prompts.py. This creates:

```text
prompts/all_at_once/system.txt
prompts/all_at_once/user.txt
```

Edit these prompts as needed.

## 6. Use the edited prompt and switch datasets

Update these sections in config.yaml:

```yaml
dataset:
  name: tracertraj
  limit: 1

method:
  name: all_at_once
  prompt_files:
    user: ./prompts/all_at_once/user.txt

output: ./runs/modified
```

Run python run.py again.

## 7. Discover configurable fields

Create options.py:

```python
from easyattrib import list_options

list_options()
# You can also inspect one section:
# list_options("dataset")
# list_options("model")
# list_options("method", method="echo")
```

Run python options.py.

Common choices:

| Field | Choices |
| --- | --- |
| dataset.name | whowhen, tracertraj, traceelephant |
| dataset.limit | full or a positive integer; default full |
| method.name | random, all_at_once, step_by_step, binary_search, a2p, echo |
| task.reveal_answer | true / false; default false |
| task.step_tolerance | Nonnegative integer; default 0 |
| thinking | auto, enabled, disabled |

See the [configuration tables](api-reference.md#configuration) for all fields and defaults.
The same reference provides inputs, outputs and behavior for every class and function.

## 8. Inspect progress and recover from interruption

Create status.py:

```python
from pathlib import Path
from easyattrib import status

status(root=Path(__file__).with_name("runs"))
```

Run python status.py to inspect saved progress without model calls.

After Ctrl+C, keep configuration, prompts and the installed version unchanged.
Run the original python run.py to resume automatically.

## 9. Use resume for a specific experiment

For normal use, run(resume="auto") is sufficient. resume() is optional, not an additional required step.
It directly selects an existing run directory, so you do not need to find its original launch script.

For a run created with output: ./runs/baseline, create resume.py:

```python
from pathlib import Path
from easyattrib import resume

if __name__ == "__main__":
    result = resume("baseline", root=Path(__file__).with_name("runs"))
```

Run python resume.py. The package reads the runs/baseline snapshots and continues unfinished samples.
Completed samples are skipped. A five-sample run with two recorded samples resumes at 40%.
If the experiment is already complete, it returns the saved results.
Credentials still come from the private backbone file or environment variable. Custom method code and dependencies must remain available.

A request that was issued without a saved result is not resent automatically.
After inspecting the ledger and accepting possible duplicate charges, use:

```python
resume("baseline", root=Path(__file__).with_name("runs"),
       retry_failed=True, replay_uncertain=True)
```

These flags do not repair every failure. Use a new output after changing configuration, prompts, method code or package version.
Closing a terminal does not guarantee background execution. Recovery cannot continue half of an unsaved server response.
See the [resume API](api-reference.md#easyattribuser_apiresume) for all parameters and the return value.
