# 开发者参考 / Developer reference

这些是实现细节或兼容入口；新用户请先看 [公共 API](api-reference.md)。
Implementation details and compatibility APIs; prefer the public reference.

## easyattrib.calls.CallLedger

`CallLedger(path)`

- [`__init__(path)`](../src/easyattrib/calls.py#L14)
- [`uncertain(record)`](../src/easyattrib/calls.py#L22)
- [`remember(record)`](../src/easyattrib/calls.py#L26)
- [`append(record)`](../src/easyattrib/calls.py#L34)

## easyattrib.calls.CallContext

`CallContext(model, path, sample_id, seed, *, retries=2, retry_failed=False, replay_uncertain=False, ledger=None)`

- [`__init__(model, path, sample_id, seed, *, retries=2, retry_failed=False, replay_uncertain=False, ledger=None)`](../src/easyattrib/calls.py#L40)
- [`chat(messages, **parameters)`](../src/easyattrib/calls.py#L59)
- [`_write(record)`](../src/easyattrib/calls.py#L140)
- [`_text(response)`](../src/easyattrib/calls.py#L144)

## easyattrib.configuration.ConfiguredExperiment

`ConfiguredExperiment(experiment: easyattrib.experiment.Experiment, output: pathlib.Path, resume: bool = False, retry_failed: bool = False, replay_uncertain: bool = False) -> None`

- [`run()`](../src/easyattrib/configuration.py#L41)

## easyattrib.datasets.DatasetLoadError

`DatasetLoadError(anomalies)`

- [`__init__(anomalies)`](../src/easyattrib/datasets.py#L14)

## easyattrib.development.ValidationReport

`ValidationReport(ok: bool, errors: list = <factory>, samples: list = <factory>, calls: list = <factory>) -> None`

- [`as_dict()`](../src/easyattrib/development.py#L85)

## easyattrib.development._ValidationContext

`_ValidationContext(responses, seed, max_calls)`

- [`__init__(responses, seed, max_calls)`](../src/easyattrib/development.py#L90)
- [`chat(messages, **parameters)`](../src/easyattrib/development.py#L96)

## easyattrib.experiment.Experiment

`Experiment(dataset: 'Dataset', method: 'str | Method' = 'random', model: 'Model | None' = None, *, task: 'SingleErrorTask | None' = None, seed: 'int' = 0, repeats: 'int' = 1, retries: 'int' = 2) -> 'None'`

- [`__init__(dataset: 'Dataset', method: 'str | Method' = 'random', model: 'Model | None' = None, *, task: 'SingleErrorTask | None' = None, seed: 'int' = 0, repeats: 'int' = 1, retries: 'int' = 2) -> 'None'`](../src/easyattrib/experiment.py#L70)
- [`from_config(config: 'str | Path | dict[str, Any]', *, base_dir: 'str | Path | None' = None) -> 'Experiment'`](../src/easyattrib/experiment.py#L94)
- [`open(output: 'str | Path') -> 'Experiment'`](../src/easyattrib/experiment.py#L102)
- [`status(*, display: 'bool' = True) -> 'dict[str, Any]'`](../src/easyattrib/experiment.py#L115)
- [`resume(*, retry_failed: 'bool | None' = None, replay_uncertain: 'bool | None' = None, progress: 'bool | Callable[[dict[str, Any]], None]' = True, method: 'Method | None' = None, model: 'Model | None' = None) -> 'Results'`](../src/easyattrib/experiment.py#L128)
- [`_report_progress() -> 'None'`](../src/easyattrib/experiment.py#L157)
- [`run(output: 'str | Path | None' = None, *, resume: "bool | Literal['auto'] | None" = None, retry_failed: 'bool | None' = None, replay_uncertain: 'bool | None' = None, progress: 'bool | Callable[[dict[str, Any]], None]' = True) -> 'Results'`](../src/easyattrib/experiment.py#L188)
- [`_run(output: 'Path', resume: 'bool', retry_failed: 'bool', replay_uncertain: 'bool') -> 'Results'`](../src/easyattrib/experiment.py#L287)
- [`_metrics(output: 'Path', known: 'dict[tuple[int, str], dict[str, Any]]') -> 'dict[str, Any]'`](../src/easyattrib/experiment.py#L437)

## easyattrib.method_support.EditableMethod

`EditableMethod(*, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`default_prompts()`](../src/easyattrib/method_support.py#L24)
- [`prompt_variables()`](../src/easyattrib/method_support.py#L27)
- [`prompt_variables_for(slot)`](../src/easyattrib/method_support.py#L30)
- [`__post_init__()`](../src/easyattrib/method_support.py#L33)
- [`prompt_templates()`](../src/easyattrib/method_support.py#L48)
- [`prompt(slot, **values)`](../src/easyattrib/method_support.py#L51)
- [`configuration()`](../src/easyattrib/method_support.py#L54)
- [`with_overrides(*, name=None, prompts=None, **parameters)`](../src/easyattrib/method_support.py#L68)

## easyattrib.methods.Random

`Random(name: str = 'random', version: str = '1', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`predict(case, ctx)`](../src/easyattrib/methods.py#L41)

## easyattrib.methods.WhoWhenMethod

`WhoWhenMethod(*, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`prompt_variables_for(slot)`](../src/easyattrib/methods.py#L52)
- [`prompt_variables()`](../src/easyattrib/methods.py#L59)
- [`format_trace(case, start=0, end=None, numbered=False)`](../src/easyattrib/methods.py#L74)
- [`build_messages(case, **values)`](../src/easyattrib/methods.py#L77)
- [`configuration()`](../src/easyattrib/methods.py#L97)

## easyattrib.methods.AllAtOnce

`AllAtOnce(name: str = 'all_at_once', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`default_prompts()`](../src/easyattrib/methods.py#L110)
- [`parse(text, case)`](../src/easyattrib/methods.py#L116)
- [`predict(case, ctx)`](../src/easyattrib/methods.py#L119)

## easyattrib.methods.StepByStep

`StepByStep(unexpected_response: str = 'continue', name: str = 'step_by_step', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`__post_init__()`](../src/easyattrib/methods.py#L131)
- [`default_prompts()`](../src/easyattrib/methods.py#L136)
- [`parse(text)`](../src/easyattrib/methods.py#L142)
- [`predict(case, ctx)`](../src/easyattrib/methods.py#L152)

## easyattrib.methods.BinarySearch

`BinarySearch(ambiguous_response: str = 'random', name: str = 'binary_search', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`__post_init__()`](../src/easyattrib/methods.py#L186)
- [`default_prompts()`](../src/easyattrib/methods.py#L191)
- [`parse(answer, ctx)`](../src/easyattrib/methods.py#L197)
- [`predict(case, ctx)`](../src/easyattrib/methods.py#L207)

## easyattrib.methods.A2P

`A2P(name: str = 'a2p', version: str = 'a2p-paper-v2-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`default_prompts()`](../src/easyattrib/methods.py#L248)
- [`prompt_variables()`](../src/easyattrib/methods.py#L256)
- [`prompt_variables_for(slot)`](../src/easyattrib/methods.py#L259)
- [`format_trace(case)`](../src/easyattrib/methods.py#L262)
- [`build_messages(case)`](../src/easyattrib/methods.py#L265)
- [`parse(text, case)`](../src/easyattrib/methods.py#L275)
- [`predict(case, ctx)`](../src/easyattrib/methods.py#L278)

## easyattrib.models.ModelError

`ModelError(message, *, retryable=False, uncertain=False)`

- [`__init__(message, *, retryable=False, uncertain=False)`](../src/easyattrib/models.py#L16)

## easyattrib.models.ParseError

`ParseError(*args)`


## easyattrib.models.UncertainCall

`UncertainCall(message, *, retryable=False, uncertain=False)`


## easyattrib.models.ModelResponse

`ModelResponse(text: str, raw: dict = <factory>, usage: dict = <factory>, cost: float | None = None, model: str = '') -> None`


## easyattrib.models.OpenAICompatibleModel

`OpenAICompatibleModel(*, model, base_url, api_key_env='EASYATTRIB_API_KEY', parameters=None, timeout=120, thinking='auto', provider='auto', api_key=None, credential_file=None)`

- [`__init__(*, model, base_url, api_key_env='EASYATTRIB_API_KEY', parameters=None, timeout=120, thinking='auto', provider='auto', api_key=None, credential_file=None)`](../src/easyattrib/models.py#L45)
- [`_validate_parameters(parameters)`](../src/easyattrib/models.py#L92)
- [`configuration()`](../src/easyattrib/models.py#L102)
- [`credential()`](../src/easyattrib/models.py#L113)
- [`ensure_credentials()`](../src/easyattrib/models.py#L123)
- [`redact(value)`](../src/easyattrib/models.py#L131)
- [`complete(messages, **overrides)`](../src/easyattrib/models.py#L141)

## easyattrib.models.MockModel

`MockModel()`

- [`configuration()`](../src/easyattrib/models.py#L183)
- [`redact(value)`](../src/easyattrib/models.py#L186)
- [`complete(messages, **parameters)`](../src/easyattrib/models.py#L189)

## easyattrib.models.ScriptedModel

`ScriptedModel(responses)`

- [`__init__(responses)`](../src/easyattrib/models.py#L240)
- [`configuration()`](../src/easyattrib/models.py#L243)
- [`redact(value)`](../src/easyattrib/models.py#L246)
- [`complete(messages, **parameters)`](../src/easyattrib/models.py#L249)

## easyattrib.presentation.RunProgress

`RunProgress()`

- [`__init__()`](../src/easyattrib/presentation.py#L40)
- [`update(state)`](../src/easyattrib/presentation.py#L54)
- [`close()`](../src/easyattrib/presentation.py#L59)

## easyattrib.results.Results

`Results(directory: 'str | Path') -> 'None'`

- [`__init__(directory: 'str | Path') -> 'None'`](../src/easyattrib/results.py#L24)
- [`predictions() -> 'list[dict[str, Any]]'`](../src/easyattrib/results.py#L30)
- [`_cache_metrics(value: 'dict[str, Any]') -> 'dict[str, Any]'`](../src/easyattrib/results.py#L36)
- [`_current_metrics(*, force: 'bool' = False) -> 'dict[str, Any]'`](../src/easyattrib/results.py#L42)
- [`rescore() -> 'dict[str, Any]'`](../src/easyattrib/results.py#L61)
- [`usage() -> 'dict[str, Any]'`](../src/easyattrib/results.py#L69)
- [`table() -> 'list[dict[str, Any]]'`](../src/easyattrib/results.py#L100)
- [`inspect(sample_id: 'str', repeat: 'int' = 0) -> 'dict[str, Any]'`](../src/easyattrib/results.py#L133)
- [`save_html(path: 'str | Path', *, other: 'Results | str | Path | None' = None) -> 'Path'`](../src/easyattrib/results.py#L142)
- [`save_report(path: 'str | Path') -> 'None'`](../src/easyattrib/results.py#L148)
- [`_save_report(path: 'str | Path') -> 'None'`](../src/easyattrib/results.py#L152)
- [`save_attempt_report() -> 'Path'`](../src/easyattrib/results.py#L155)
- [`_save_attempt_report() -> 'Path'`](../src/easyattrib/results.py#L159)

## easyattrib.run_description.RunDescription

`RunDescription(dataset_request: dict | None = None, reconstruction: dict | None = None, defaults: dict = <factory>) -> None`

- [`from_record(record)`](../src/easyattrib/run_description.py#L13)
- [`bind(experiment, output)`](../src/easyattrib/run_description.py#L17)

## easyattrib.schema.Context

`Context(*args, **kwargs)`

- [`chat(messages: list[dict[str, str]], **parameters: Any) -> str`](../src/easyattrib/schema.py#L16)

## easyattrib.schema.Model

`Model(*args, **kwargs)`

- [`configuration() -> dict`](../src/easyattrib/schema.py#L20)
- [`redact(value: Any) -> Any`](../src/easyattrib/schema.py#L22)
- [`complete(messages: list[dict[str, str]], **parameters: Any) -> 'ModelResponse'`](../src/easyattrib/schema.py#L24)

## easyattrib.schema.Event

`Event(id: str, actor: str, text: str, role: str = 'assistant', source_ref: str = '', attributable: bool = True) -> None`


## easyattrib.schema.Case

`Case(id: str, events: tuple[easyattrib.schema.Event, ...], question: str = '', reference_answer: str | None = None, context: str = '') -> None`

- [`__post_init__()`](../src/easyattrib/schema.py#L45)
- [`visible(reveal_answer: bool)`](../src/easyattrib/schema.py#L55)

## easyattrib.schema.Label

`Label(actor: str, event_id: str, reason: str = '') -> None`


## easyattrib.schema.Prediction

`Prediction(actor: str | None = None, event_id: str | None = None, reason: str = '', status: str = 'ok', details: dict[str, str | int | float | bool | None | list['JSONValue'] | dict[str, 'JSONValue']] = <factory>) -> None`

- [`abstain(reason='No decisive error found')`](../src/easyattrib/schema.py#L74)

## easyattrib.schema.Method

`Method(*args, **kwargs)`

- [`configuration() -> dict`](../src/easyattrib/schema.py#L86)
- [`predict(case: easyattrib.schema.Case, ctx: easyattrib.schema.Context) -> easyattrib.schema.Prediction`](../src/easyattrib/schema.py#L88)

## easyattrib.schema.Dataset

`Dataset(name: str, version: str, cases: tuple[easyattrib.schema.Case, ...], labels: dict[str, easyattrib.schema.Label], provenance: dict = <factory>, actor_aliases: dict[str, str] = <factory>) -> None`

- [`__post_init__()`](../src/easyattrib/schema.py#L101)
- [`subset(ids)`](../src/easyattrib/schema.py#L111)

## easyattrib.task.SingleErrorTask

`SingleErrorTask(reveal_answer: bool = False, step_tolerance: int = 0, version: str = 'single-error-2') -> None`

- [`__post_init__()`](../src/easyattrib/task.py#L15)
- [`from_record(values)`](../src/easyattrib/task.py#L21)
- [`input(case)`](../src/easyattrib/task.py#L28)
- [`normalize(actor, aliases)`](../src/easyattrib/task.py#L33)
- [`validate(prediction, case, aliases)`](../src/easyattrib/task.py#L38)
- [`score(cases, labels, rows, aliases=None)`](../src/easyattrib/task.py#L61)

## easyattrib_echo.Echo

`Echo(context_mode: str = 'expanded', threshold: float = 0.3, roles: tuple = ('conservative', 'liberal', 'detail_focused', 'pattern_focused', 'skeptical', 'general'), temperatures: tuple = (0.3, 0.6, 0.9), top_p: float = 0.9, name: str = 'echo', version: str = 'echo-paper-v2-i4-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`__post_init__()`](../src/easyattrib_echo/__init__.py#L28)
- [`default_prompts()`](../src/easyattrib_echo/__init__.py#L45)
- [`prompt_variables()`](../src/easyattrib_echo/__init__.py#L48)
- [`prompt_variables_for(slot)`](../src/easyattrib_echo/__init__.py#L58)
- [`configuration()`](../src/easyattrib_echo/__init__.py#L61)
- [`prepare_context(case)`](../src/easyattrib_echo/__init__.py#L69)
- [`build_messages(context, role, phase)`](../src/easyattrib_echo/__init__.py#L91)
- [`parse(raw, phase, eligible)`](../src/easyattrib_echo/__init__.py#L94)
- [`aggregate(outputs, eligible)`](../src/easyattrib_echo/__init__.py#L97)
- [`predict(case, ctx)`](../src/easyattrib_echo/__init__.py#L104)

## easyattrib_echo.context.Turn

`Turn(step: 'int', name: 'str', role: 'str', content: 'str', source_steps: 'list[int]', attributable: 'bool') -> None`


## easyattrib.a2p_prompt.construct_a2p_prompt

`construct_a2p_prompt(problem: str, numbered_conversation: str) -> str`

Keep the official reasoning and output instructions, without an answer.

[源码 / Source](../src/easyattrib/a2p_prompt.py#L14)

## easyattrib.analysis.evaluation_identity

`evaluation_identity(run: 'dict[str, Any]') -> 'dict[str, Any]'`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/analysis.py#L18)

## easyattrib.analysis._variable

`_variable(record: 'dict[str, Any]', path: 'str', *, remove: 'bool' = False) -> 'Any'`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/analysis.py#L25)

## easyattrib.analysis.summarize

`summarize(results: 'Iterable[Results | str | Path]', *, varying: 'Iterable[str]', output: 'str | Path | None' = None) -> 'list[dict[str, Any]]'`

Group conditions and summarize repeats; seed/repeats are replicate axes.

Example: summarize(runs, varying=("model.model", "seed")). All undeclared
settings, evaluation snapshots, method identity and engine hashes must match.
Standard deviations use the sample estimator and are None for one repeat.

[源码 / Source](../src/easyattrib/analysis.py#L37)

## easyattrib.configuration.read_config

`read_config(path)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/configuration.py#L17)

## easyattrib.configuration.configure_method

`configure_method(spec, *, base_dir)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/configuration.py#L50)

## easyattrib.configuration._experiment_from_config

`_experiment_from_config(config, *, base_dir=None)`

JSON paths resolve relative to their file; mappings require base_dir.
Model-based methods require an explicit transport, including for mock runs.

[源码 / Source](../src/easyattrib/configuration.py#L86)

## easyattrib.configuration.configure_experiment

`configure_experiment(config, *, base_dir=None)`

Compatibility adapter for callers using the mutable job wrapper.

[源码 / Source](../src/easyattrib/configuration.py#L194)

## easyattrib.configuration.run_config

`run_config(config, *, base_dir=None)`

Compatibility shortcut for Experiment.from_config(...).run().

[源码 / Source](../src/easyattrib/configuration.py#L200)

## easyattrib.configuration._configure_model

`_configure_model(config, method, base)`

Construct a transport only after configuration validation.

[源码 / Source](../src/easyattrib/configuration.py#L205)

## easyattrib.configuration._prepare_configured_dataset

`_prepare_configured_dataset(source, output, base, limit, ids)`

The only data preparation stage; callers validate options first.

[源码 / Source](../src/easyattrib/configuration.py#L234)

## easyattrib.contracts.check_method

`check_method(method)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/contracts.py#L7)

## easyattrib.contracts.check_task

`check_task(task)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/contracts.py#L23)

## easyattrib.contracts.check_execution_options

`check_execution_options(seed=0, repeats=1, retries=2)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/contracts.py#L35)

## easyattrib.contracts.check_model

`check_model(method, model)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/contracts.py#L46)

## easyattrib.data_preparation._download

`_download(url, destination, expected)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/data_preparation.py#L32)

## easyattrib.data_preparation._catalog

`_catalog()`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/data_preparation.py#L77)

## easyattrib.data_preparation._prepare_dataset

`_prepare_dataset(name, *, limit='full', subset=None, cache_dir=None)`

Download/cache a pinned dataset and return exactly limit samples (or all if None).

Who&When fetches selected JSON files. Archive datasets fetch the archive once.
TraceElephant defaults to its explicitly recorded text-only subset.

[源码 / Source](../src/easyattrib/data_preparation.py#L81)

## easyattrib.data_preparation.prepare_dataset

`prepare_dataset(name, *, limit='full', subset=None, cache_dir=None, progress=True)`

Download, verify and prepare the selected samples, with optional terminal progress.

[源码 / Source](../src/easyattrib/data_preparation.py#L155)

## easyattrib.datasets._json

`_json(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L21)

## easyattrib.datasets._text

`_text(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L25)

## easyattrib.datasets._multimodal

`_multimodal(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L29)

## easyattrib.datasets._integer

`_integer(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L37)

## easyattrib.datasets._rows

`_rows(path)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L43)

## easyattrib.datasets._flat

`_flat(row, id, source, step_mode)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L60)

## easyattrib.datasets._finish

`_finish(name, cases, labels, provenance, anomalies, on_error, aliases=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L99)

## easyattrib.datasets.load_whowhen

`load_whowhen(path, *, on_error='raise')`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L118)

## easyattrib.datasets.load_tracertraj

`load_tracertraj(path, *, on_error='raise', step_mode='source')`

Read released test JSON/Parquet. For archive input, selects test files only.

An extracted test folder is also accepted. Numbering is explicit: use source
for history[*].step labels, ordinal only when the chosen release defines it.

[源码 / Source](../src/easyattrib/datasets.py#L128)

## easyattrib.datasets._load_flat

`_load_flat(path, name, *, step_mode, on_error, source)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L143)

## easyattrib.datasets.load_traceelephant

`load_traceelephant(path, *, on_error='raise')`

Load native data.zip or extracted data; preserve input/output/tool evidence.

Explicit non-text modalities are rejected. Full model inputs are serialized
without summarization. Native step_id values, not list positions, are labels.

[源码 / Source](../src/easyattrib/datasets.py#L213)

## easyattrib.datasets.demo_dataset

`demo_dataset()`

Synthetic fixture with a known decisive event; not a fourth benchmark.

[源码 / Source](../src/easyattrib/datasets.py#L317)

## easyattrib.development.load_method

`load_method(entry, *, parameters=None, base_dir=None)`

Load module:factory, file.py:factory, or package-directory:factory.

Executes trusted Python code. Relative paths require base_dir. Imported
methods use only public contracts; no global method registry is modified.

[源码 / Source](../src/easyattrib/development.py#L18)

## easyattrib.development.validate_method

`validate_method(method, cases=(), *, responses=None, task=None, seed=0, max_calls=1000, actor_aliases=None)`

Validate trusted code using caller-supplied responses; never creates an API model.

responses maps case IDs to response lists. This is not a sandbox or a quality
evaluation. With no cases, only the static contract/configuration is checked.

[源码 / Source](../src/easyattrib/development.py#L122)

## easyattrib.development.create_method_template

`create_method_template(destination, *, name='my_method')`

Create a standalone, runnable non-LLM starter; never overwrite a file.

[源码 / Source](../src/easyattrib/development.py#L161)

## easyattrib.development._license_path

`_license_path(filename)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/development.py#L193)

## easyattrib.development.export_baseline

`export_baseline(method, destination, *, name=None)`

Export editable algorithm sources and prompts as an importable package.

[源码 / Source](../src/easyattrib/development.py#L206)

## easyattrib.experiment.implementation_identity

`implementation_identity(obj: 'Any') -> 'dict[str, Any]'`

Hash a package boundary, or a standalone module plus declared resources.

[源码 / Source](../src/easyattrib/experiment.py#L28)

## easyattrib.html_report.sample_records

`sample_records(result)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/html_report.py#L15)

## easyattrib.html_report._json

`_json(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/html_report.py#L48)

## easyattrib.html_report.save_html

`save_html(result, path, *, other=None)`

Write an offline report; optional other run is the baseline for differences.

[源码 / Source](../src/easyattrib/html_report.py#L52)

## easyattrib.legacy.score_whowhen_legacy

`score_whowhen_legacy(prediction_text, labels)`

labels: {original_filename: (raw_agent, raw_step)}; fixed denominator.

[源码 / Source](../src/easyattrib/legacy.py#L11)

## easyattrib.lifecycle.ledger_snapshot

`ledger_snapshot(path)`

Ignore only an incomplete final line; never modify an active writer's ledger.

[源码 / Source](../src/easyattrib/lifecycle.py#L10)

## easyattrib.lifecycle.status

`status(output)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/lifecycle.py#L24)

## easyattrib.lifecycle.method_recipe

`method_recipe(method)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/lifecycle.py#L80)

## easyattrib.lifecycle.saved_dataset

`saved_dataset(output)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/lifecycle.py#L89)

## easyattrib.lifecycle.restore

`restore(output, *, method=None, model=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/lifecycle.py#L95)

## easyattrib.method_support.fill_template

`fill_template(template, values)`

One-pass replacement: trace text is never interpreted as template syntax.

[源码 / Source](../src/easyattrib/method_support.py#L11)

## easyattrib.methods.render

`render(case, start=0, end=None, numbered=True)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L11)

## easyattrib.methods.parse_attribution

`parse_attribution(text, case)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L20)

## easyattrib.methods.messages

`messages(system, prompt)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L32)

## easyattrib.methods._method_class

`_method_class(name)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L289)

## easyattrib.methods._builtin_name

`_builtin_name(method)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L298)

## easyattrib.methods.get_method

`get_method(name, **parameters)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L306)

## easyattrib.options.option

`option(description, *, default=None, choices=None, required=False)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/options.py#L10)

## easyattrib.options.list_options

`list_options(section=None, *, method=None, display=True)`

Return defaults/options and optionally print English reference tables.

section: experiment_config, dataset, method, model, task or experiment.
method: optional built-in method name, to inspect its parameters/prompt slots.
Provider model IDs and native generation parameters are not a closed registry.

[源码 / Source](../src/easyattrib/options.py#L14)

## easyattrib.presentation.line

`line(label, value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/presentation.py#L16)

## easyattrib.presentation.show_status

`show_status(state)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/presentation.py#L20)

## easyattrib.presentation.show_result

`show_result(result, state, report)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/presentation.py#L63)

## easyattrib.presentation.banner

`banner()`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/presentation.py#L92)

## easyattrib.reproduction.read_recipe

`read_recipe(path)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/reproduction.py#L15)

## easyattrib.reproduction.run_recipe

`run_recipe(recipe_path, output, *, cache_dir=None, resume=False)`

Run the selected real model. Invoking this function may incur provider charges.

[源码 / Source](../src/easyattrib/reproduction.py#L32)

## easyattrib.reproduction.verify_recipe_run

`verify_recipe_run(recipe, result)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/reproduction.py#L54)

## easyattrib.reproduction.reference_table

`reference_table(recipe_path, result=None, output=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/reproduction.py#L73)

## easyattrib.reproduction._reference_table

`_reference_table(recipe_path, result=None, output=None)`

No model calls. Missing measurements stay null, never become mock scores.

[源码 / Source](../src/easyattrib/reproduction.py#L81)

## easyattrib.results.compare

`compare(results: 'Iterable[Results | str | Path]', output: 'str | Path | None' = None) -> 'list[dict[str, Any]]'`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/results.py#L191)

## easyattrib.results.export

`export(rows: 'list[dict[str, Any]]', path: 'str | Path') -> 'None'`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/results.py#L205)

## easyattrib.schema.validate_label

`validate_label(case: easyattrib.schema.Case, label: easyattrib.schema.Label, aliases: dict[str, str]) -> None`

Check a gold label against the same output space used during execution.

[源码 / Source](../src/easyattrib/schema.py#L126)

## easyattrib.source_identity.local_sources

`local_sources(source: pathlib.Path, *, explicit: bool = False) -> list[pathlib.Path]`

Follow static local imports transitively; unrelated sibling files stay out.

Literal import_module/__import__ calls are supported. Computed imports require
source_files(), because their targets cannot be determined from source alone.
Explicit files supplement this graph; they cannot hide a static dependency.

[源码 / Source](../src/easyattrib/source_identity.py#L7)

## easyattrib.storage.plain

`plain(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L11)

## easyattrib.storage.dumps

`dumps(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L15)

## easyattrib.storage.digest

`digest(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L21)

## easyattrib.storage.file_hash

`file_hash(path)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L25)

## easyattrib.storage.atomic_json

`atomic_json(path, value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L33)

## easyattrib.storage.append_jsonl

`append_jsonl(path, value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L44)

## easyattrib.storage.read_jsonl

`read_jsonl(path, repair=False)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L51)

## easyattrib.storage.run_lock

`run_lock(directory)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L78)

## easyattrib.storage._load_run

`_load_run(directory)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L107)

## easyattrib.storage._verify_snapshot

`_verify_snapshot(directory, spec)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L114)

## easyattrib.storage._load_dataset

`_load_dataset(directory, spec=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L120)

## easyattrib.task._score_repeats

`_score_repeats(dataset, task, rows, repeats, protocol_id)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/task.py#L108)

## easyattrib.user_api.status

`status(root='runs', *, run=None, display=True)`

Show one run, or list saved runs below root. Returns machine-readable states.

[源码 / Source](../src/easyattrib/user_api.py#L8)

## easyattrib.user_api.resume

`resume(run=None, *, root='runs', retry_failed=False, replay_uncertain=False, progress=True)`

Resume a named run below root, or resume(root='/absolute/run/path').

[源码 / Source](../src/easyattrib/user_api.py#L27)

## easyattrib.user_api.export_prompts

`export_prompts(method, directory)`

Export all effective prompt slots, including the full user instruction template.

[源码 / Source](../src/easyattrib/user_api.py#L35)

## easyattrib.user_api.create_project

`create_project(directory)`

Create a self-contained user project. Never overwrite an existing directory.

[源码 / Source](../src/easyattrib/user_api.py#L50)

## easyattrib_echo.consensus.parse_analysis

`parse_analysis(raw, phase, eligible)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/consensus.py#L11)

## easyattrib_echo.consensus.aggregate_phase

`aggregate_phase(analyses, phase, threshold=0.3)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/consensus.py#L50)

## easyattrib_echo.consensus.combine

`combine(agent, step, eligible)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/consensus.py#L101)

## easyattrib_echo.context.extract

`extract(content, kind, context_type=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/context.py#L88)

## easyattrib_echo.context.preprocess

`preprocess(history)`

Merge explicit tool/terminal entries into the preceding attributable turn.

Distance uses merged turn positions. All reported steps retain their original
zero-based history positions; tool outputs never become candidate actions.

[源码 / Source](../src/easyattrib_echo/context.py#L117)

## easyattrib_echo.context.hierarchical_view

`hierarchical_view(turns, target)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/context.py#L143)

## easyattrib_echo.context.format_view

`format_view(turns, target)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/context.py#L166)

## easyattrib_echo.context.prepare_context

`prepare_context(sample, mode='appendix', with_reference=False)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/context.py#L173)

## easyattrib_echo.normalization.normalize_agent_name

`normalize_agent_name(name)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/normalization.py#L1)

## easyattrib_echo.prompts.analyst_panel

`analyst_panel(sample_id, seed=20261011, *, roles=None, temperatures=(0.3, 0.6, 0.9))`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/prompts.py#L22)

## easyattrib_echo.prompts._default_messages

`_default_messages(context, role, phase)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/prompts.py#L32)

## easyattrib_echo.prompts.default_templates

`default_templates()`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/prompts.py#L87)

## easyattrib_echo.prompts.messages_for

`messages_for(context, role, phase, templates=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib_echo/prompts.py#L110)
