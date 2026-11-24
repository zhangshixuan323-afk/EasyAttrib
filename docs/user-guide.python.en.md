# EasyAttrib Python user guide

Version: 0.2.5. For users who have their own Python file but no experiment configuration or data yet.
[中文](user-guide.python.zh.md) · [API and configuration reference](api-reference.md)

## 1. About EasyAttrib

EasyAttrib is a tool and experiment platform for failure-attribution researchers.
CLI is the primary interface. The Python API remains supported.
Local HTML reports remain available.
This guide describes the Python workflow. The configuration files in sections 3 and 5 to 8 also apply to the command line.
It includes ready-to-run baselines and evaluation benchmarks.
You can modify baselines or integrate your own method in your project, then evaluate and compare results.

## 2. Install from zero

Python 3.11+ is required. This release was checked on Windows with Python 3.12.

Download easyattrib-0.2.5-py3-none-any.whl from the [v0.2.5 download directory](https://github.com/zhangshixuan323-afk/EasyAttrib/tree/main/releases/v0.2.5).

Choose your own working directory. This guide uses D:\my-research as an example.
Create the directory, place the wheel there, then run:

```powershell
cd D:\my-research
python -m pip install .\easyattrib-0.2.5-py3-none-any.whl
python -c "import easyattrib, easyattrib_echo; print(easyattrib.__version__)"
```

The version should be 0.2.5.
If an older version is installed, upgrade with the same interpreter:

```powershell
python -m pip install --upgrade .\easyattrib-0.2.5-py3-none-any.whl
```

Initial public-data preparation and model API calls require network access.

Run the one-line commands below from your project directory, where config.yaml is located.
`python -c` executes the quoted Python code directly. No separate helper script is needed.

## 3. Create the minimum files

Your directory may be empty or contain only run.py. Create config.yaml and backbone.yaml first.
run.py is optional. Write it as shown in section 3.3 for a reusable script, or use the one-line command in section 4.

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

Replace YOUR_API_KEY with your key.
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

Keep run.py when you need a reusable experiment entry point. To execute only a configuration, use the one-line command in section 4.

Use the Experiment class as needed. See the [Experiment API reference](api-reference.md#easyattribexperimentexperiment) for inputs, outputs and behavior.
The [API index](api-reference.md) covers all classes and functions. A minimal example:

```python
from pathlib import Path
from easyattrib import Experiment

if __name__ == "__main__":
    experiment = Experiment.from_config(Path(__file__).with_name("config.yaml"))
    experiment.run(resume="auto")
```

Prefer `Experiment.from_config(...).run(...)`. The configuration fields `resume`, `retry_failed` and `replay_uncertain` supply run defaults. Explicit `run()` arguments take precedence, including `False`. Omitted arguments or `None` inherit the configuration; without configuration the defaults are `False`.


## 4. Run and inspect results

```powershell
python run.py
```

You can also execute the configuration directly without creating run.py:

```powershell
python -c "from easyattrib import Experiment; Experiment.from_config('config.yaml').run(resume='auto')"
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

Run directly:

```powershell
python -c "from easyattrib import export_prompts; export_prompts('all_at_once', 'prompts/all_at_once')"
```

This creates:

```text
prompts/all_at_once/system.txt
prompts/all_at_once/user.txt
```

Edit these prompts as needed.
An existing destination is not overwritten. Choose a new directory when exporting again.

## 6. Use the edited prompt

Change the prompt settings in config.yaml and use a new output path. First export and edit the prompt in section 5, and keep backbone.yaml from section 3:

```yaml


method:
  name: all_at_once
  prompt_files:
    user: ./prompts/all_at_once/user.txt

```

Run python run.py again, or use the one-line command in section 4.

To select another built-in baseline or benchmark, edit the YAML and run again. You can also create another YAML file; then change the configuration path in your run command or script.

## 7. Discover configurable fields

List all options:

```powershell
python -c "from easyattrib import list_options; list_options()"
```

Or run one of these commands as needed:

```powershell
python -c "from easyattrib import list_options; list_options('dataset')"
python -c "from easyattrib import list_options; list_options('model')"
python -c "from easyattrib import list_options; list_options('method', method='echo')"
```

Common choices:

Inspect the parameters and prompts for `all_at_once`:

```powershell
python -c "from easyattrib import list_options; list_options('method', method='all_at_once')"
```

`Method parameters: None` means there are no extra method parameters. It does not include model settings such as temperature. Set those in `model.parameters`.
`Editable prompts` lists the prompts you can change. The system prompt is plain text. The user prompt supports these placeholders:

| Placeholder | Content supplied by the toolkit |
| --- | --- |
| `{{problem}}` | The question or task description for the sample |
| `{{chat_content}}` | The conversation or execution trace to analyze |
| `{{ground_truth}}` | The original task reference answer, controlled by task.reveal_answer; not an attribution label |

Use double braces for placeholders. Single braces are not replaced. Export the built-in prompts first. Then edit the instructions and keep the exported placeholders and required response format.
Use `prompts` for inline text or `prompt_files` for file paths. Do not use both for the same prompt.
Relative prompt file paths start from the folder containing the experiment YAML. Query each method to see its supported settings.

Field choices:

| Field | Choices |
| --- | --- |
| dataset.name | whowhen, tracertraj, traceelephant, whowhen_pro |
| dataset.limit | full or a positive integer; default full |
| method.name | random, all_at_once, step_by_step, binary_search, a2p, echo, falat, afa |
| task.reveal_answer | true / false; default false |
| task.step_tolerance | Nonnegative integer; default 0 |
| thinking | auto, enabled, disabled |

See the [configuration tables](api-reference.md#configuration) for all fields and defaults.
The same reference provides inputs, outputs and behavior for every class and function.

## 8. Add your own method and select a dataset

Methods are loaded from local Python files or installed Python packages. They are not uploaded to a server.
You do not modify EasyAttrib source. Uploading a ZIP for automatic installation and execution is not supported.

### 8.1 Create my_method.py

A method provides name, version, configuration() and predict(case, ctx).
The following minimal example selects an event by offset. It makes no model call and is not a validated research algorithm.
Replace the selection logic in predict with your method.

```python
from easyattrib import Prediction


class MyMethod:
    name = "my_method"
    version = "1"

    def __init__(self, offset=0):
        if type(offset) is not int or offset < 0:
            raise ValueError("offset must be a nonnegative integer")
        self.offset = offset

    def configuration(self):
        return {"offset": self.offset}

    def predict(self, case, ctx):
        events = [event for event in case.events if event.attributable]
        if self.offset >= len(events):
            return Prediction.abstain("No candidate at this offset")
        event = events[self.offset]
        return Prediction(event.actor, event.id, "Demonstration selection")
```

case supplies the question, trace and protocol-permitted public information, not attribution labels.
The predicted event_id must be an original event ID.
For model calls, use ctx.chat(messages), then parse the response into Prediction.
Return every behavioral parameter from configuration(). Update version and use a new output after changing the algorithm.

### 8.2 Validate the method first

Run directly from the directory containing my_method.py:

```powershell
python -c "from easyattrib import demo_dataset, validate_method; from my_method import MyMethod; report = validate_method(MyMethod(offset=0), demo_dataset().cases); print(report.ok); print(report.errors)"
```

Expect True and an empty error list.
If the method calls a model, provide matching scripted replies through responses during validation.
Passing checks the contract and sample output, not real attribution quality.
See the [validate_method API](api-reference.md#easyattribdevelopmentvalidate_method) for parameters.

### 8.3 Select the method and dataset in config.yaml

```yaml
dataset:
  name: whowhen
  limit: 1

method:
  entry: ./my_method.py:MyMethod
  parameters:
    offset: 0

model:
  backend: mock

experiment:
  seed: 42
  repeats: 1

output: ./runs/my-method-whowhen
```

In entry, the part before the colon is the file; the part after it is the class name.
Relative paths start from the config.yaml directory. parameters are passed to the class constructor.
This example makes no model calls, so an explicit mock configuration is sufficient.
For a method that needs a real model, replace model with `model: ./backbone.yaml`.

Use the one-line command in section 4, or continue using your own run.py.
The package prepares data, runs the method, scores predictions and saves reports.
Change dataset.name to select another built-in dataset, and use a new output.
For an installed package, entry can be `my_package:MyMethod`; that package must be importable in the same Python environment.

## 9. Add your own benchmark and select a method

Benchmark files remain local. The current task is single-error attribution in static text traces.
Accuracy requires labels. Unlabeled traces cannot directly produce these metrics.

If your fields match an existing adapter, use dataset.path to select a local file.
For example, select the whowhen adapter with `path: ./data/my_cases.json`.
This reuses a format; it does not identify your files as the official Who&When benchmark.

An arbitrary custom format must first be converted to Dataset.
Writing a new dataset.name in YAML does not automatically register or recognize that format.
`dataset.entry` in the configuration names the conversion function. The command line and Python both load and resume it; see [CLI reference](cli-reference.md).
The following steps show a complete custom JSON integration.

### 9.1 Create benchmark.json

```json
[
  {
    "id": "case-001",
    "question": "What is 2 + 2?",
    "events": [
      {"id": "e10", "actor": "Planner", "text": "Ask Solver to calculate."},
      {"id": "e20", "actor": "Solver", "text": "2 + 2 = 5."}
    ],
    "label": {
      "actor": "Solver",
      "event_id": "e20",
      "reason": "Incorrect addition"
    }
  }
]
```

This is teaching data. Preserve original event identities and label semantics when using your own data.
Each sample needs a unique ID. Event IDs must also be unique within each sample.
This is a single-error benchmark. Do not arbitrarily choose one label from multiple errors to force that format.

### 9.2 Create my_benchmark.py

```python
import json
from pathlib import Path
from easyattrib import Case, Dataset, Event, Label


def load_my_benchmark(path):
    path = Path(path)
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    cases = []
    labels = {}
    for row in rows:
        cases.append(
            Case(
                id=row["id"],
                question=row["question"],
                events=tuple(Event(**event) for event in row["events"]),
            )
        )
        labels[row["id"]] = Label(**row["label"])
    return Dataset(
        name="my_benchmark",
        version="1",
        cases=tuple(cases),
        labels=labels,
        provenance={"source": str(path.resolve())},
    )
```

Case and Event hold the trace visible to the method. Label stores evaluation answers separately and is not passed to the method.
Dataset checks sample IDs, label coverage and event mapping. The data provider must still check semantic correctness.
If your JSON fields differ, change this conversion layer.
Update the data version and use a new experiment directory when data changes.

### 9.3 Create run_benchmark.py

```python
from pathlib import Path
from easyattrib import Experiment, MockModel
from my_benchmark import load_my_benchmark

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    dataset = load_my_benchmark(root / "benchmark.json")
    dataset = dataset.subset([dataset.cases[0].id])
    experiment = Experiment(
        dataset,
        method="all_at_once",
        model=MockModel(),
        seed=42,
    )
    experiment.run(root / "runs" / "my-benchmark", resume="auto")
```

Run python run_benchmark.py. This example evaluates one sample without a real API call.
Remove the subset line to evaluate all loaded samples.
Change method to select another built-in method. You can also import MyMethod from section 8 and pass `method=MyMethod()`.
When passing a custom method object directly, prefer recovery through the original script. Recovery from only a run directory may require supplying the method object again.

For a real model, replace MockModel() with an OpenAICompatibleModel object. For example:

```python
from easyattrib import OpenAICompatibleModel

model = OpenAICompatibleModel(
    model="YOUR_MODEL_ID",
    base_url="https://YOUR_PROVIDER/v1",
    api_key_env="EASYATTRIB_API_KEY",
    parameters={"max_tokens": 20000},
)
```

Fill in the service settings and pass this object as Experiment's model argument.
The key can come from the named environment variable. If missing in an interactive terminal, the package prompts for it.
Use a new output when switching from mock to a real model.
See [Dataset](api-reference.md#easyattribschemadataset), [Case](api-reference.md#easyattribschemacase) and [Prediction](api-reference.md#easyattribschemaprediction) for details.

## 10. Inspect progress and recover from interruption

Run directly:

```powershell
python -c "from easyattrib import status; status(root='runs')"
```

This inspects saved progress without model calls. Replace root if your output is not under runs.

Press Ctrl+C during an experiment to stop it. The package shows a short interruption message and exits with code 130. It does not display a Python traceback. You do not need exception handling in run.py. `run()` does not return a successful result, and code after it does not continue. `progress=False` suppresses the message.

Saved progress is retained. Keep configuration, prompts and the installed version unchanged. Repeat the original run command to resume. Unconfirmed requests are not resent automatically. Follow the next section to handle them.

## 11. Use resume for a specific experiment

For normal use, run(resume="auto") is sufficient. resume() is optional, not an additional required step.
It directly selects an existing run directory, so you do not need to find its original launch script.

For a run created with output: ./runs/baseline, execute:

```powershell
python -c "from easyattrib import resume; resume('baseline', root='runs')"
```

The package reads the runs/baseline snapshots and continues unfinished samples.
To resume another experiment, replace baseline with its run directory name; root points to the parent directory.
Completed samples are skipped. A five-sample run with two recorded samples resumes at 40%.
If the experiment is already complete, it returns the saved results.
Credentials still come from the private backbone file or environment variable. Custom method code and dependencies must remain available.

For a known failed request (for example, rate-limit retries were exhausted), explicitly retry after the service recovers:

```powershell
python -c "from easyattrib import resume; resume('baseline', root='runs', retry_failed=True)"
```

Saved successful responses are reused; only failed requests are resent. Normal resume skips recorded failed samples.
A request that was issued without a saved result is not resent automatically.
After inspecting the ledger and accepting possible duplicate charges, use:

```powershell
python -c "from easyattrib import resume; resume('baseline', root='runs', retry_failed=True, replay_uncertain=True)"
```

These flags do not repair every failure. Use a new output after changing configuration, prompts, method code or package version.
Closing a terminal does not guarantee background execution. Recovery cannot continue half of an unsaved server response.
See the [resume API](api-reference.md#easyattribuser_apiresume) for all parameters and the return value.

## 12. Inspect usage and cost

Query an existing run directly without calling a model:

```powershell
python -c "from easyattrib import Results; print(Results('runs/baseline').usage())"
```

The command returns request attempts, completed responses, uncertain requests, provider-reported token usage and model-call time.
Unknown `cost` is `None`; the built-in real API transport does not calculate monetary cost automatically. Token totals may also omit failed requests without reported usage. The provider's bill is authoritative.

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
