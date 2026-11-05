# EasyAttrib user guide

Version: 0.1.5. Start here if you have only your own Python file and no configuration or data.
[中文](user-guide.zh.md) · [Configuration reference (Chinese)](config-reference.zh.md)

## 1. What you need to know

EasyAttrib analyzes failed agent execution logs. It predicts the responsible agent and error event, then compares them with dataset labels.
It does not rerun the original task or repair agents.

| Concept | Purpose |
| --- | --- |
| Dataset | Supplies traces and evaluation labels. |
| Method | Organizes input, calls the model and parses attribution. |
| Backbone | The model service used by a method. |
| Configuration | Stores your experiment choices. |
| Run directory | Stores progress, responses, predictions and metrics. |

easyattrib is a Python package. Experiment is its experiment class.
You do not need to read the runner, scorer or cache implementation to run a baseline.
ECHO is included in the same wheel. Do not install the old easyattrib-echo distribution alongside it.

## 2. Install from zero

Python 3.11+ is required. This release was checked on Windows with Python 3.12.
On Windows, you can install Python from PowerShell:

```powershell
winget install --id Python.Python.3.12 --exact --source winget --scope user
```

Reopen the terminal and run `python --version`.
If python is unavailable but `py -3.12 --version` works, substitute `py -3.12` for python in the commands below.

Download easyattrib-0.1.5-py3-none-any.whl from the [v0.1.5 download directory](https://github.com/zhangshixuan323-afk/EasyAttrib/tree/main/releases/v0.1.5).
No Git installation or repository clone is required. The optional delivery ZIP includes the same wheel, both guides and checksums.
Do not extract the wheel. It is an installation file.

Choose your own project directory. This guide uses D:\my-research as an example.
Create the directory, place the wheel there, and run:

```powershell
cd D:\my-research
python -m pip install .\easyattrib-0.1.5-py3-none-any.whl
python -c "import easyattrib, easyattrib_echo; print(easyattrib.__version__)"
```

The version must be 0.1.5. Pip installs dependencies including PyYAML, PyArrow and Rich, so it needs access to a package index.
A virtual environment is optional. Pip installs into that interpreter's site-packages, not into the current code directory.
Use the same Python to install and run. Different interpreters can cause ModuleNotFoundError.
Initial public-data preparation and real model API calls require network access.

## 3. Create the minimum files yourself

Your directory may be empty or contain only run.py. Create these three files:

```text
my-research/
    run.py
    baseline.yaml
    backbone.yaml
```

Use actual .py and .yaml extensions, not .yaml.txt.
You do not need prompts, data, .cache or runs directories yet.

### 3.1 Create backbone.yaml

This is your model configuration. Several experiments can reference it.
The following example uses the official DeepSeek API. For a third-party service, use its model ID and URL.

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

Replace YOUR_API_KEY with your key. Keep this private file out of public repositories.
The package does not copy the key into experiment snapshots or reports.
You can omit api_key and use the EASYATTRIB_API_KEY environment variable instead. The environment variable takes precedence.
If a key is missing, an interactive terminal prompts for it. A non-interactive process reports an error.

thinking accepts auto, enabled or disabled.
auto adds no thinking switch and uses the service default. It does not mean that every model enables thinking.
Explicit switches currently map to DeepSeek. Other services use auto and their documented native parameters.
For an initial DeepSeek smoke run, you can select disabled.
20000 is an output limit, not a guaranteed output length. Service limits can differ.

Without an API account, replace the entire file with:

```yaml
backend: mock
```

Mock needs no key. It checks execution only, not attribution quality.
Use different output directories for mock and real-model experiments.

### 3.2 Create baseline.yaml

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
Any positive integer is also accepted. Requesting more valid samples than available raises an error.
The package prepares data automatically. You do not download JSON or ZIP files manually.
Who&When downloads selected JSON files from a pinned catalog. TracerTraj and TraceElephant initially download their archives, then select samples.
TraceElephant uses an explicitly recorded text-only scope, not the complete multimodal benchmark.
Set cache_dir to choose a cache location. The default is .cache/easyattrib/datasets under your user directory.

### 3.3 Create or edit run.py

```python
from pathlib import Path
from easyattrib import Experiment

if __name__ == "__main__":
    experiment = Experiment.from_config(
        Path(__file__).with_name("baseline.yaml")
    )
    experiment.run(resume="auto")
```

The package handles key prompts, progress, status formatting and result summaries.
Python sets __file__ to the script location. You do not assign it.
with_name("baseline.yaml") keeps the script directory and replaces the path's filename. It does not rename a file.
The main guard prevents importing this script from unexpectedly starting an experiment.

## 4. Run and inspect results

```powershell
python run.py
```

The package shows data preparation, then execution progress and an English summary.
100% means processing has finished. Check failure counts and accuracy separately.
A one-sample run usually changes from 0% to 100%.

The package creates runs/baseline:

| File | Contents |
| --- | --- |
| reports/unique-file.md | Metrics first, then per-sample predictions, explanations and errors. |
| report.md / report.csv | Current metric tables. |
| run.json | Sample identities, protocol, method and model settings. |
| predictions.jsonl | Predictions and execution states. |
| calls.jsonl | Model requests, raw responses and usage. |
| cases.json / labels.json | Public input snapshots and separate evaluation labels. |
| metrics.json | Metrics, denominators and state counts. |

A prediction identifies the responsible agent and error event, with an explanation. It is not the original task's final answer.
Metrics include agent, step and joint accuracy, valid prediction rate, step MAE and step accuracy within +/-1, +/-3 and +/-5.
step_tolerance adds the configured +/-k metric.
Distances use event order, not subtraction of arbitrary event IDs.
MAE uses valid predictions only and reports step_mae_n. With no valid predictions, it is N/A.
Accuracy uses all samples. Failures, abstentions and unfinished samples remain in its denominator.

## 5. Obtain and edit the original prompt

Built-in methods need no local prompt files. `method: all_at_once` uses the complete built-in official templates.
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

Run `python export_prompts.py`. This creates:

```text
prompts/all_at_once/system.txt
prompts/all_at_once/user.txt
```

An existing destination is rejected to protect your edits. Export to a new directory if needed.
system.txt is the role instruction. Its single sentence follows the official implementation.
user.txt contains the full attribution task, trace variables, step explanation and output format.
Both parts form the prompt. Inspecting only system.txt does not show the whole method.

Edit user.txt. For example, add:

```text
Distinguish the root cause from later symptoms.
Support the attribution with explicit evidence from the conversation.
```

Keep required evidence variables such as {{problem}} and {{chat_content}}.
Keep the Agent Name, Step Number and Reason for Mistake output requirements unless you also change the parser.
Never insert gold agents, gold steps or human attribution explanations into the method prompt.

## 6. Use your prompt and switch datasets

Copy baseline.yaml to a new file named modified.yaml.
Replace these three sections and keep the other settings:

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

Overriding only user preserves the built-in system prompt. Add system under prompt_files to replace that slot too.
No variant or my_prompt_v1 field is required. The package records the actual templates and configuration identity.
model still references backbone.yaml, so you do not copy credentials.

Change baseline.yaml to modified.yaml in run.py and run `python run.py` again.
The package prepares TracerTraj and evaluates one sample with your prompt.
Changing both data and prompt cannot isolate a prompt improvement. Hold data and model settings fixed for that comparison.

## 7. Discover editable settings

Create options.py:

```python
from easyattrib import list_options

list_options()
# You can also inspect one section:
# list_options("dataset")
# list_options("model")
# list_options("method", method="echo")
```

Run `python options.py`. It lists fields, defaults, choices and meanings without model calls or data downloads.
All users use the same interface. There are no separate user tiers.

| Field | Choices |
| --- | --- |
| dataset.name | whowhen, tracertraj, traceelephant |
| dataset.limit | full or a positive integer; default full |
| method.name | random, all_at_once, step_by_step, binary_search, a2p, echo |
| task.reveal_answer | true / false; default false |
| task.step_tolerance | Nonnegative integer; default 0 |
| thinking | auto, enabled, disabled |

Do not use the removed task.profile or dataset.on_error fields.
The provider controls model IDs and native generation parameters. The package cannot enumerate every field for every service.
See the [configuration reference](config-reference.zh.md) for the complete field list, or use list_options() for English output.

## 8. Validate your changes

Check three levels:

1. Create the experiment to check YAML, fields, paths and template variables. This can prepare data but does not call the attribution model.
2. Use scripted responses to check method contracts and parsing. This does not measure model quality.
3. Run one real sample to check provider parameters, response format and results before increasing the sample count.

Create check_config.py if needed:

```python
from pathlib import Path
from easyattrib import Experiment, validate_method, demo_dataset

experiment = Experiment.from_config(Path(__file__).with_name("modified.yaml"))
case = demo_dataset().cases[0]
report = validate_method(
    experiment.method,
    [case],
    responses={case.id: [
        "Agent Name: Solver\nStep Number: 1\nReason for Mistake: Offline fixture."
    ]},
)
print(report.ok)
print(report.errors)
```

This response fixture fits all-at-once. Other methods need the correct response format and number of calls.
Passing does not prove that a real model follows the format or that the method is more accurate.
A real request is needed to confirm remote model IDs and parameter support.

| You can change | Required care |
| --- | --- |
| Model, parameters, dataset and sample count | Use supported parameters and a new output for changed conditions. |
| Prompt instructions | Keep template variables and parsing aligned. Do not expose attribution labels. |
| task.step_tolerance | Record the new evaluation condition; predictions themselves do not change. |
| Algorithm | Edit your own method or exported source, and record its version and settings. |

Do not edit historical run.json, prediction ledgers, labels or hashes to bypass recovery checks.
Do not edit the installed baseline source for ordinary prompt experiments.

## 9. Where files can live

Folder names are not fixed. Paths must be explicit.

- An absolute from_config path directly identifies a configuration.
- A relative from_config path starts from the terminal's current working directory.
- Relative data, prompt, backbone and output paths inside YAML start from the experiment YAML's directory.
- Dictionary configurations require base_dir.

For code at D:/code/run.py and configuration at D:/configs/experiment.yaml:

```python
Experiment.from_config("D:/configs/experiment.yaml").run(resume="auto")
```

That YAML's `model: ./backbone.yaml` identifies D:/configs/backbone.yaml, regardless of the script directory.
`Path(__file__).with_name("modified.yaml")` explicitly selects a configuration beside the script.
Even when the terminal is in C:/Users, launching the script by absolute path still selects the YAML beside it.
The package does not scan your computer and guess which matching filename you intended.

## 10. Inspect progress and resume

Create status.py:

```python
from pathlib import Path
from easyattrib import status

status(root=Path(__file__).with_name("runs"))
```

Run `python status.py` in another terminal to inspect saved progress without model calls.
running means an active writer holds the run lock. completed means processing has finished.
interrupted means work remains with no active writer. needs_attention indicates failures, uncertain requests or incomplete records.

After Ctrl+C, keep the configuration, prompt and installed version unchanged. Run the original `python run.py` to resume automatically.
A five-sample run stopped after two recorded samples resumes at 40% without repeating those samples.
A one-sample run usually has only 0% and 100%; no internal model-generation percentage is available.
Closing a terminal does not guarantee background execution. Recovery cannot continue half of an unsaved server response.

Explicit resume is optional, not an additional required step:

```python
from easyattrib import resume
resume("baseline", root="D:/my-research/runs")
```

It reconstructs the experiment from saved snapshots. Custom code and dependencies must still be available.
The private backbone file or environment variable must still supply credentials.
An issued request with an unknown result is not resent by default. After inspection and acceptance of possible duplicate charges:

```python
resume("baseline", root="D:/my-research/runs",
       retry_failed=True, replay_uncertain=True)
```

These flags are not a general repair and should not be enabled by default.
Known recorded call failures remain replayed as failures. Use a new run directory after correcting settings.

## 11. Compare results and develop methods

Compare original and modified methods under the same data, sample, model and scoring conditions:

```python
from easyattrib import compare
compare(["runs/original", "runs/modified"], output="comparison.csv")
```

Different datasets or protocols cannot be mixed directly.
Implement `predict(case, ctx) -> Prediction` for a new method. Record settings in configuration().
Use ctx.chat for model calls to retain recording and recovery.
Return original event IDs and do not read evaluation labels.
See [Add a method](add-method.md) and [Modify a method](modify-method.md).

## 12. Troubleshooting

| Problem | Action |
| --- | --- |
| Python was not found | Install Python, reopen the terminal, check python or py -3.12. |
| No module named easyattrib | Run -m pip install with the same interpreter used for your script. |
| YAML or prompt file missing | Check the extension and path base. The package does not guess paths. |
| Unknown configuration field | Use list_options(); remove obsolete profile/on_error fields. |
| Output exists / configuration changed | Resume with original settings; use a new output for a new experiment. |
| finish_reason=length | The response was truncated. Adjust the output limit or thinking setting and use a new output. |
| needs_attention | Inspect the report and calls.jsonl; 100% does not mean success. |
| Only one system sentence | Inspect the complete user prompt, which contains the attribution task. |

## 13. Version and capability limits

Upgrades change code fingerprints. Old results remain inspectable, but new code must not impersonate the old implementation during recovery.
Keep the old environment or finish the old experiment first. Use new output directories for new-version experiments.
This version has no concurrency, CLI, Web UI, local-weight inference or automatic budget controller.
Offline tests and installation checks do not establish real-model quality across all services.
The optional banner() is displayed only when explicitly called.
