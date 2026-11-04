# Modify and evaluate a method

EasyAttrib 0.1.1 supports prompt edits, method parameters, editable source exports,
and custom Python methods. All of these use the same Experiment and scoring code.
Only API model inference is delivered. No local weights are loaded.

## Edit prompts and parameters

```python
from easyattrib import AllAtOnce, StepByStep, BinarySearch
from easyattrib_echo import Echo

original = AllAtOnce()
print(original.prompt_templates())
variant = original.with_overrides(
    name="my-attribution",
    prompts={"system": "Analyze the execution and distinguish causes from symptoms."},
)
strict_steps = StepByStep().with_overrides(unexpected_response="error")
strict_search = BinarySearch().with_overrides(ambiguous_response="error")
echo_variant = Echo().with_overrides(threshold=0.4, temperatures=(0.2, 0.5, 0.8))
```

`with_overrides` creates a new object, records its parent configuration and uses
a variant name. `prompt_templates()` returns a new mapping of all effective slots.
Modify its strings, then pass changes through `with_overrides`; do not mutate
method internals after starting a run. `configuration()` stores complete effective
templates and their hash, parameters and origin in `run.json`.

Templates use `{{variable}}`. Replacement happens once; braces in trace content
are not reinterpreted. Inspect `prompt_variables_for(slot)` for allowed variables.
Unknown slots/variables and empty templates fail at construction. A template may
omit variables intentionally; that changes the method's evidence and must be
reported. Preserve the output contract, or change the parser together with it.
System prompts for the three Who&When methods and A2P are literal strings.

| Method | Editable slots | Method parameters |
| --- | --- | --- |
| random | None | No additional algorithm parameters; Experiment controls seed. |
| all_at_once | system, user | None beyond templates. |
| step_by_step | system, user | unexpected_response: continue (official default) or error. |
| binary_search | system, user | ambiguous_response: random (official default) or error. |
| a2p | system, user | None beyond templates. |
| echo | agent_system, step_system, user, role_* | context_mode: expanded/appendix; threshold: 0–1; roles: distinct known role names; temperatures: 1 to len(roles) values, each 0–2; top_p: (0,1]. |

ECHO's analyst count is the length of temperatures. The default remains three
analysts, six calls, threshold 0.3, temperatures 0.3/0.6/0.9 and top_p 0.9.
Its per-call temperature/top_p override the model's global values. Other methods
use global model generation parameters. Requests record `submitted_parameters`;
server defaults that are not returned are unknown, not assumed equal.

## Load a saved configuration

The `method` field accepts the original string or the following object:

```json
{
  "name": "step_by_step",
  "variant": "strict-steps",
  "parameters": {"unexpected_response": "error"},
  "prompt_files": {"system": "prompts/system.txt"}
}
```

Use `prompts` for inline text. Do not provide the same slot through both prompts
and prompt_files. Paths resolve relative to the experiment config (or base_dir
for dictionary configs). File contents are read into the method snapshot; editing
a file requires loading the configuration again. Changed content prevents resume
of an old run. Always use a new directory for a new method variant.

For your own method, replace `name` with `entry`:

```json
{"entry": "./my_method.py:MyMethod", "parameters": {"offset": 1}}
```

Entries can be `installed_package:Factory`, `./file.py:Factory`, or
`./package_directory:Factory`. Relative file/directory entries require base_dir.
Factories accept keyword parameters and return a method object. Loading executes
trusted Python code; it is not a sandbox. Custom methods implement name, version,
configuration() and predict(case, ctx). Custom prompt overrides additionally need
the editable-method API.

## Change algorithm code

Subclass and override `format_trace`, `build_messages`, `parse` or `predict` for
the core model methods. ECHO exposes `prepare_context`, `build_messages`, `parse`,
`aggregate` and `predict`. Override `predict` to change search/control flow.
Declare extra settings in configuration(); dataclass fields in EditableMethod
subclasses are included automatically. Keep labels out of method inputs and
preserve original event IDs in Prediction.

To edit a complete baseline in your project:

```python
from easyattrib import export_baseline, load_method

export_baseline("binary_search", "my_search")
method = load_method("./my_search:Method", base_dir=".")
```

Exports contain algorithm.py, supporting algorithm modules, prompts.json,
settings.json, requirements.txt and source license notices. Edit algorithm.py for
search/parsing and prompts.json for effective prompts. The JSON prompts override
defaults in copied source. The factory reads both JSON files on load. Keep origin
metadata and licenses. Existing destinations are never overwritten.
Exports use public EasyAttrib helpers but contain their own algorithm source;
they do not import the Runner or delegate prediction to the original baseline.

Resume identity includes inherited implementations and Python helper files.
For non-Python resources or dependencies outside the source tree, implement
`source_files()` returning their paths, and return semantic settings in
configuration(). Do not put model objects, functions or secrets in that mapping.
Untracked dependencies cannot be detected automatically.

## Validate before running

```python
from easyattrib import create_method_template, load_method, validate_method, demo_dataset

create_method_template("new_method.py")
method = load_method("./new_method.py:MyMethod", base_dir=".", parameters={"offset": 1})
report = validate_method(method, demo_dataset().cases)
print(report.as_dict())
```

The starter deliberately selects a configured event without an LLM. Replace this
demonstration algorithm with your own. Validation checks configuration, signature,
request shape, Prediction type and native event mapping. For LLM methods, supply
`responses={case_id: [response1, response2, ...]}`. The validator has no API client
and does not assume arbitrary new prompts work with MockModel. Its context limits
call count, but it does not sandbox code or interrupt arbitrary infinite loops.
No cases means static contract validation only. Passing does not establish accuracy.

## Evaluate on a specified dataset

```python
from easyattrib import configure_experiment, Experiment, compare

job = configure_experiment("configs/experiment.json")
base = job.experiment
variant = base.method.with_overrides(name="my-variant", prompts={"system": "Your instruction"})
original_result = job.run()
variant_result = Experiment(
    base.dataset, variant, base.model, task=base.task,
    seed=base.seed, repeats=base.repeats, retries=base.retries,
).run("runs/my-variant")
compare([original_result, variant_result], output="reports/comparison.csv")
```

Choose the dataset, limit or sample_ids in the config. For ECHO use its named
phase slots rather than system. Substitute a custom method object for variant
to evaluate a new algorithm. Compare enforces identical protocol IDs, including
the model configuration. Rows include method_id and method_version to distinguish
variants even when names coincide. Different model experiments remain separate
comparison groups. See examples/method_development.py for an offline end-to-end
walkthrough. Mock scores are not research results.

Version 0.1.1 retains result format 1 and adds report/ledger fields. Old results
remain readable. Old runs cannot be resumed under changed code fingerprints;
use the original environment for old runs, or start a new experiment.
