# 开发者参考 / Developer reference

这些是实现细节或兼容入口；新用户请先看 [公共 API](api-reference.md)。
Implementation details and compatibility APIs; prefer the public reference.

## easyattrib.calls.CallContext

`CallContext(model, path, sample_id, seed, *, retries=2, retry_failed=False, replay_uncertain=False)`

- [`__init__(model, path, sample_id, seed, *, retries=2, retry_failed=False, replay_uncertain=False)`](../src/easyattrib/calls.py#L10)
- [`chat(messages, **parameters)`](../src/easyattrib/calls.py#L18)
- [`_write(record)`](../src/easyattrib/calls.py#L64)
- [`_text(response)`](../src/easyattrib/calls.py#L69)

## easyattrib.configuration.ConfiguredExperiment

`ConfiguredExperiment(experiment: easyattrib.experiment.Experiment, output: pathlib.Path, resume: bool = False, retry_failed: bool = False, replay_uncertain: bool = False) -> None`

- [`run()`](../src/easyattrib/configuration.py#L36)

## easyattrib.datasets.DatasetLoadError

`DatasetLoadError(anomalies)`

- [`__init__(anomalies)`](../src/easyattrib/datasets.py#L13)

## easyattrib.development.ValidationReport

`ValidationReport(ok: bool, errors: list = <factory>, samples: list = <factory>, calls: list = <factory>) -> None`

- [`as_dict()`](../src/easyattrib/development.py#L89)

## easyattrib.development._ValidationContext

`_ValidationContext(responses, seed, max_calls)`

- [`__init__(responses, seed, max_calls)`](../src/easyattrib/development.py#L94)
- [`chat(messages, **parameters)`](../src/easyattrib/development.py#L100)

## easyattrib.experiment.Experiment

`Experiment(dataset, method='random', model=None, *, task=None, seed=0, repeats=1, retries=2)`

- [`__init__(dataset, method='random', model=None, *, task=None, seed=0, repeats=1, retries=2)`](../src/easyattrib/experiment.py#L45)
- [`from_config(config, *, base_dir=None)`](../src/easyattrib/experiment.py#L57)
- [`open(output)`](../src/easyattrib/experiment.py#L62)
- [`status(*, display=True)`](../src/easyattrib/experiment.py#L73)
- [`resume(*, retry_failed=None, replay_uncertain=None, progress=True, method=None, model=None)`](../src/easyattrib/experiment.py#L84)
- [`_report_progress()`](../src/easyattrib/experiment.py#L97)
- [`run(output=None, *, resume=None, retry_failed=None, replay_uncertain=None, progress=True)`](../src/easyattrib/experiment.py#L109)
- [`_run(output, resume, retry_failed, replay_uncertain)`](../src/easyattrib/experiment.py#L168)
- [`_metrics(output, known)`](../src/easyattrib/experiment.py#L250)

## easyattrib.method_support.EditableMethod

`EditableMethod(*, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`default_prompts()`](../src/easyattrib/method_support.py#L23)
- [`prompt_variables()`](../src/easyattrib/method_support.py#L26)
- [`prompt_variables_for(slot)`](../src/easyattrib/method_support.py#L29)
- [`__post_init__()`](../src/easyattrib/method_support.py#L32)
- [`prompt_templates()`](../src/easyattrib/method_support.py#L47)
- [`prompt(slot, **values)`](../src/easyattrib/method_support.py#L50)
- [`configuration()`](../src/easyattrib/method_support.py#L53)
- [`with_overrides(*, name=None, prompts=None, **parameters)`](../src/easyattrib/method_support.py#L60)

## easyattrib.methods.Random

`Random(name: str = 'random', version: str = '1', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`predict(case, ctx)`](../src/easyattrib/methods.py#L37)

## easyattrib.methods.WhoWhenMethod

`WhoWhenMethod(*, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`prompt_variables_for(slot)`](../src/easyattrib/methods.py#L45)
- [`prompt_variables()`](../src/easyattrib/methods.py#L51)
- [`format_trace(case, start=0, end=None, numbered=False)`](../src/easyattrib/methods.py#L56)
- [`build_messages(case, **values)`](../src/easyattrib/methods.py#L59)
- [`configuration()`](../src/easyattrib/methods.py#L72)

## easyattrib.methods.AllAtOnce

`AllAtOnce(name: str = 'all_at_once', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`default_prompts()`](../src/easyattrib/methods.py#L82)
- [`parse(text, case)`](../src/easyattrib/methods.py#L86)
- [`predict(case, ctx)`](../src/easyattrib/methods.py#L89)

## easyattrib.methods.StepByStep

`StepByStep(unexpected_response: str = 'continue', name: str = 'step_by_step', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`__post_init__()`](../src/easyattrib/methods.py#L99)
- [`default_prompts()`](../src/easyattrib/methods.py#L104)
- [`parse(text)`](../src/easyattrib/methods.py#L107)
- [`predict(case, ctx)`](../src/easyattrib/methods.py#L117)

## easyattrib.methods.BinarySearch

`BinarySearch(ambiguous_response: str = 'random', name: str = 'binary_search', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`__post_init__()`](../src/easyattrib/methods.py#L139)
- [`default_prompts()`](../src/easyattrib/methods.py#L144)
- [`parse(answer, ctx)`](../src/easyattrib/methods.py#L148)
- [`predict(case, ctx)`](../src/easyattrib/methods.py#L158)

## easyattrib.methods.A2P

`A2P(name: str = 'a2p', version: str = 'a2p-paper-v2-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`default_prompts()`](../src/easyattrib/methods.py#L183)
- [`prompt_variables()`](../src/easyattrib/methods.py#L187)
- [`prompt_variables_for(slot)`](../src/easyattrib/methods.py#L190)
- [`format_trace(case)`](../src/easyattrib/methods.py#L193)
- [`build_messages(case)`](../src/easyattrib/methods.py#L196)
- [`parse(text, case)`](../src/easyattrib/methods.py#L206)
- [`predict(case, ctx)`](../src/easyattrib/methods.py#L209)

## easyattrib.models.ModelError

`ModelError(message, *, retryable=False, uncertain=False)`

- [`__init__(message, *, retryable=False, uncertain=False)`](../src/easyattrib/models.py#L15)

## easyattrib.models.ParseError

`ParseError(*args)`


## easyattrib.models.UncertainCall

`UncertainCall(message, *, retryable=False, uncertain=False)`


## easyattrib.models.ModelResponse

`ModelResponse(text: str, raw: dict = <factory>, usage: dict = <factory>, cost: float | None = None, model: str = '') -> None`


## easyattrib.models.OpenAICompatibleModel

`OpenAICompatibleModel(*, model, base_url, api_key_env='EASYATTRIB_API_KEY', parameters=None, timeout=120, thinking='auto', provider='auto', api_key=None, credential_file=None)`

- [`__init__(*, model, base_url, api_key_env='EASYATTRIB_API_KEY', parameters=None, timeout=120, thinking='auto', provider='auto', api_key=None, credential_file=None)`](../src/easyattrib/models.py#L43)
- [`_validate_parameters(parameters)`](../src/easyattrib/models.py#L73)
- [`configuration()`](../src/easyattrib/models.py#L80)
- [`credential()`](../src/easyattrib/models.py#L86)
- [`ensure_credentials()`](../src/easyattrib/models.py#L95)
- [`redact(value)`](../src/easyattrib/models.py#L103)
- [`complete(messages, **overrides)`](../src/easyattrib/models.py#L113)

## easyattrib.models.MockModel

`MockModel()`

- [`configuration()`](../src/easyattrib/models.py#L141)
- [`redact(value)`](../src/easyattrib/models.py#L144)
- [`complete(messages, **parameters)`](../src/easyattrib/models.py#L147)

## easyattrib.models.ScriptedModel

`ScriptedModel(responses)`

- [`__init__(responses)`](../src/easyattrib/models.py#L180)
- [`configuration()`](../src/easyattrib/models.py#L183)
- [`redact(value)`](../src/easyattrib/models.py#L186)
- [`complete(messages, **parameters)`](../src/easyattrib/models.py#L189)

## easyattrib.presentation.RunProgress

`RunProgress()`

- [`__init__()`](../src/easyattrib/presentation.py#L23)
- [`update(state)`](../src/easyattrib/presentation.py#L30)
- [`close()`](../src/easyattrib/presentation.py#L33)

## easyattrib.results.Results

`Results(directory)`

- [`__init__(directory)`](../src/easyattrib/results.py#L12)
- [`predictions()`](../src/easyattrib/results.py#L18)
- [`_cache_metrics(value)`](../src/easyattrib/results.py#L24)
- [`_current_metrics(*, force=False)`](../src/easyattrib/results.py#L30)
- [`rescore()`](../src/easyattrib/results.py#L44)
- [`usage()`](../src/easyattrib/results.py#L50)
- [`table()`](../src/easyattrib/results.py#L69)
- [`inspect(sample_id, repeat=0)`](../src/easyattrib/results.py#L83)
- [`save_report(path)`](../src/easyattrib/results.py#L90)
- [`save_attempt_report()`](../src/easyattrib/results.py#L93)

## easyattrib.schema.Event

`Event(id: str, actor: str, text: str, role: str = 'assistant', source_ref: str = '', attributable: bool = True) -> None`


## easyattrib.schema.Case

`Case(id: str, events: tuple[easyattrib.schema.Event, ...], question: str = '', reference_answer: str | None = None, context: str = '') -> None`

- [`__post_init__()`](../src/easyattrib/schema.py#L24)
- [`visible(reveal_answer: bool)`](../src/easyattrib/schema.py#L34)

## easyattrib.schema.Label

`Label(actor: str, event_id: str, reason: str = '') -> None`


## easyattrib.schema.Prediction

`Prediction(actor: str | None = None, event_id: str | None = None, reason: str = '', status: str = 'ok', details: dict = <factory>) -> None`

- [`abstain(reason='No decisive error found')`](../src/easyattrib/schema.py#L53)

## easyattrib.schema.Method

`Method(*args, **kwargs)`

- [`configuration() -> dict`](../src/easyattrib/schema.py#L62)
- [`predict(case: easyattrib.schema.Case, ctx) -> easyattrib.schema.Prediction`](../src/easyattrib/schema.py#L64)

## easyattrib.schema.Dataset

`Dataset(name: str, version: str, cases: tuple[easyattrib.schema.Case, ...], labels: dict[str, easyattrib.schema.Label], provenance: dict = <factory>, actor_aliases: dict[str, str] = <factory>) -> None`

- [`__post_init__()`](../src/easyattrib/schema.py#L77)
- [`subset(ids)`](../src/easyattrib/schema.py#L89)

## easyattrib.task.SingleErrorTask

`SingleErrorTask(reveal_answer: bool = False, step_tolerance: int = 0, version: str = 'single-error-2') -> None`

- [`__post_init__()`](../src/easyattrib/task.py#L13)
- [`from_record(values)`](../src/easyattrib/task.py#L17)
- [`input(case)`](../src/easyattrib/task.py#L24)
- [`normalize(actor, aliases)`](../src/easyattrib/task.py#L29)
- [`validate(prediction, case, aliases)`](../src/easyattrib/task.py#L34)
- [`score(cases, labels, rows, aliases=None)`](../src/easyattrib/task.py#L47)

## easyattrib_echo.Echo

`Echo(context_mode: str = 'expanded', threshold: float = 0.3, roles: tuple = ('conservative', 'liberal', 'detail_focused', 'pattern_focused', 'skeptical', 'general'), temperatures: tuple = (0.3, 0.6, 0.9), top_p: float = 0.9, name: str = 'echo', version: str = 'echo-paper-v2-i4-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None`

- [`__post_init__()`](../plugins/echo/src/easyattrib_echo/__init__.py#L26)
- [`default_prompts()`](../plugins/echo/src/easyattrib_echo/__init__.py#L38)
- [`prompt_variables()`](../plugins/echo/src/easyattrib_echo/__init__.py#L41)
- [`prompt_variables_for(slot)`](../plugins/echo/src/easyattrib_echo/__init__.py#L44)
- [`configuration()`](../plugins/echo/src/easyattrib_echo/__init__.py#L47)
- [`prepare_context(case)`](../plugins/echo/src/easyattrib_echo/__init__.py#L51)
- [`build_messages(context, role, phase)`](../plugins/echo/src/easyattrib_echo/__init__.py#L62)
- [`parse(raw, phase, eligible)`](../plugins/echo/src/easyattrib_echo/__init__.py#L65)
- [`aggregate(outputs, eligible)`](../plugins/echo/src/easyattrib_echo/__init__.py#L68)
- [`predict(case, ctx)`](../plugins/echo/src/easyattrib_echo/__init__.py#L72)

## easyattrib_echo.context.Turn

`Turn(step: 'int', name: 'str', role: 'str', content: 'str', source_steps: 'list[int]', attributable: 'bool') -> None`


## easyattrib.a2p_prompt.construct_a2p_prompt

`construct_a2p_prompt(problem: str, numbered_conversation: str) -> str`

Keep the official reasoning and output instructions, without an answer.

[源码 / Source](../src/easyattrib/a2p_prompt.py#L14)

## easyattrib.configuration.read_config

`read_config(path)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/configuration.py#L14)

## easyattrib.configuration.configure_method

`configure_method(spec, *, base_dir)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/configuration.py#L41)

## easyattrib.configuration._experiment_from_config

`_experiment_from_config(config, *, base_dir=None)`

JSON paths resolve relative to their file; mappings require base_dir.
Model-based methods require an explicit transport, including for mock runs.

[源码 / Source](../src/easyattrib/configuration.py#L75)

## easyattrib.configuration.configure_experiment

`configure_experiment(config, *, base_dir=None)`

Compatibility adapter for callers using the mutable job wrapper.

[源码 / Source](../src/easyattrib/configuration.py#L196)

## easyattrib.configuration.run_config

`run_config(config, *, base_dir=None)`

Compatibility shortcut for Experiment.from_config(...).run().

[源码 / Source](../src/easyattrib/configuration.py#L202)

## easyattrib.data_preparation._download

`_download(url, destination, expected)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/data_preparation.py#L29)

## easyattrib.data_preparation._catalog

`_catalog()`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/data_preparation.py#L56)

## easyattrib.data_preparation._prepare_dataset

`_prepare_dataset(name, *, limit='full', subset=None, cache_dir=None)`

Download/cache a pinned dataset and return exactly limit samples (or all if None).

Who&When fetches selected JSON files. Archive datasets fetch the archive once.
TraceElephant defaults to its explicitly recorded text-only subset.

[源码 / Source](../src/easyattrib/data_preparation.py#L60)

## easyattrib.data_preparation.prepare_dataset

`prepare_dataset(name, *, limit='full', subset=None, cache_dir=None, progress=True)`

Download, verify and prepare the selected samples, with optional terminal progress.

[源码 / Source](../src/easyattrib/data_preparation.py#L116)

## easyattrib.datasets._json

`_json(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L18)

## easyattrib.datasets._text

`_text(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L22)

## easyattrib.datasets._multimodal

`_multimodal(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L26)

## easyattrib.datasets._integer

`_integer(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L34)

## easyattrib.datasets._rows

`_rows(path)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L40)

## easyattrib.datasets._flat

`_flat(row, id, source, step_mode)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L57)

## easyattrib.datasets._finish

`_finish(name, cases, labels, provenance, anomalies, on_error, aliases=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L87)

## easyattrib.datasets.load_whowhen

`load_whowhen(path, *, on_error='raise')`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L96)

## easyattrib.datasets.load_tracertraj

`load_tracertraj(path, *, on_error='raise', step_mode='source')`

Read released test JSON/Parquet. For archive input, selects test files only.

An extracted test folder is also accepted. Numbering is explicit: use source
for history[*].step labels, ordinal only when the chosen release defines it.

[源码 / Source](../src/easyattrib/datasets.py#L101)

## easyattrib.datasets._load_flat

`_load_flat(path, name, *, step_mode, on_error, source)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/datasets.py#L111)

## easyattrib.datasets.load_traceelephant

`load_traceelephant(path, *, on_error='raise')`

Load native data.zip or extracted data; preserve input/output/tool evidence.

Explicit non-text modalities are rejected. Full model inputs are serialized
without summarization. Native step_id values, not list positions, are labels.

[源码 / Source](../src/easyattrib/datasets.py#L155)

## easyattrib.datasets.demo_dataset

`demo_dataset()`

Synthetic fixture with a known decisive event; not a fourth benchmark.

[源码 / Source](../src/easyattrib/datasets.py#L213)

## easyattrib.development.load_method

`load_method(entry, *, parameters=None, base_dir=None)`

Load module:factory, file.py:factory, or package-directory:factory.

Executes trusted Python code. Relative paths require base_dir. Imported
methods use only public contracts; no global method registry is modified.

[源码 / Source](../src/easyattrib/development.py#L16)

## easyattrib.development.check_method

`check_method(method)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/development.py#L66)

## easyattrib.development.validate_method

`validate_method(method, cases=(), *, responses=None, task=None, seed=0, max_calls=1000)`

Validate trusted code using caller-supplied responses; never creates an API model.

responses maps case IDs to response lists. This is not a sandbox or a quality
evaluation. With no cases, only the static contract/configuration is checked.

[源码 / Source](../src/easyattrib/development.py#L117)

## easyattrib.development.create_method_template

`create_method_template(destination, *, name='my_method')`

Create a standalone, runnable non-LLM starter; never overwrite a file.

[源码 / Source](../src/easyattrib/development.py#L149)

## easyattrib.development._license_path

`_license_path(filename)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/development.py#L181)

## easyattrib.development.export_baseline

`export_baseline(method, destination, *, name=None)`

Export editable algorithm sources and prompts as an importable package.

[源码 / Source](../src/easyattrib/development.py#L193)

## easyattrib.experiment.implementation_identity

`implementation_identity(obj)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/experiment.py#L17)

## easyattrib.legacy.score_whowhen_legacy

`score_whowhen_legacy(prediction_text, labels)`

labels: {original_filename: (raw_agent, raw_step)}; fixed denominator.

[源码 / Source](../src/easyattrib/legacy.py#L10)

## easyattrib.lifecycle.ledger_snapshot

`ledger_snapshot(path)`

Ignore only an incomplete final line; never modify an active writer's ledger.

[源码 / Source](../src/easyattrib/lifecycle.py#L9)

## easyattrib.lifecycle.status

`status(output)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/lifecycle.py#L23)

## easyattrib.lifecycle.method_recipe

`method_recipe(method)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/lifecycle.py#L62)

## easyattrib.lifecycle.saved_dataset

`saved_dataset(output)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/lifecycle.py#L70)

## easyattrib.lifecycle.restore

`restore(output, *, method=None, model=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/lifecycle.py#L75)

## easyattrib.method_support.fill_template

`fill_template(template, values)`

One-pass replacement: trace text is never interpreted as template syntax.

[源码 / Source](../src/easyattrib/method_support.py#L10)

## easyattrib.methods.render

`render(case, start=0, end=None, numbered=True)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L10)

## easyattrib.methods.parse_attribution

`parse_attribution(text, case)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L16)

## easyattrib.methods.messages

`messages(system, prompt)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L28)

## easyattrib.methods._method_class

`_method_class(name)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L220)

## easyattrib.methods._builtin_name

`_builtin_name(method)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L228)

## easyattrib.methods.get_method

`get_method(name, **parameters)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/methods.py#L236)

## easyattrib.options.option

`option(description, *, default=None, choices=None, required=False)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/options.py#L9)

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

[源码 / Source](../src/easyattrib/presentation.py#L8)

## easyattrib.presentation.show_status

`show_status(state)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/presentation.py#L12)

## easyattrib.presentation.show_result

`show_result(result, state, report)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/presentation.py#L37)

## easyattrib.presentation.banner

`banner()`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/presentation.py#L54)

## easyattrib.results.compare

`compare(results, output=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/results.py#L112)

## easyattrib.results.export

`export(rows, path)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/results.py#L122)

## easyattrib.storage.plain

`plain(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L10)

## easyattrib.storage.dumps

`dumps(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L14)

## easyattrib.storage.digest

`digest(value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L18)

## easyattrib.storage.file_hash

`file_hash(path)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L22)

## easyattrib.storage.atomic_json

`atomic_json(path, value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L30)

## easyattrib.storage.append_jsonl

`append_jsonl(path, value)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L41)

## easyattrib.storage.read_jsonl

`read_jsonl(path, repair=False)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L48)

## easyattrib.storage.run_lock

`run_lock(directory)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L75)

## easyattrib.storage._load_run

`_load_run(directory)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L103)

## easyattrib.storage._verify_snapshot

`_verify_snapshot(directory, spec)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L110)

## easyattrib.storage._load_dataset

`_load_dataset(directory, spec=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/storage.py#L116)

## easyattrib.task._score_repeats

`_score_repeats(dataset, task, rows, repeats, protocol_id)`

内部辅助函数 / Internal helper.

[源码 / Source](../src/easyattrib/task.py#L86)

## easyattrib.user_api.status

`status(root='runs', *, run=None, display=True)`

Show one run, or list saved runs below root. Returns machine-readable states.

[源码 / Source](../src/easyattrib/user_api.py#L7)

## easyattrib.user_api.resume

`resume(run=None, *, root='runs', retry_failed=False, replay_uncertain=False, progress=True)`

Resume a named run below root, or resume(root='/absolute/run/path').

[源码 / Source](../src/easyattrib/user_api.py#L18)

## easyattrib.user_api.export_prompts

`export_prompts(method, directory)`

Export all effective prompt slots, including the full user instruction template.

[源码 / Source](../src/easyattrib/user_api.py#L25)

## easyattrib.user_api.create_project

`create_project(directory)`

Create a self-contained user project. Never overwrite an existing directory.

[源码 / Source](../src/easyattrib/user_api.py#L40)

## easyattrib_echo.consensus.parse_analysis

`parse_analysis(raw, phase, eligible)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/consensus.py#L10)

## easyattrib_echo.consensus.aggregate_phase

`aggregate_phase(analyses, phase, threshold=0.3)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/consensus.py#L44)

## easyattrib_echo.consensus.combine

`combine(agent, step, eligible)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/consensus.py#L78)

## easyattrib_echo.context.extract

`extract(content, kind, context_type=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L37)

## easyattrib_echo.context.preprocess

`preprocess(history)`

Merge explicit tool/terminal entries into the preceding attributable turn.

Distance uses merged turn positions. All reported steps retain their original
zero-based history positions; tool outputs never become candidate actions.

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L66)

## easyattrib_echo.context.hierarchical_view

`hierarchical_view(turns, target)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L86)

## easyattrib_echo.context.format_view

`format_view(turns, target)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L100)

## easyattrib_echo.context.prepare_context

`prepare_context(sample, mode='appendix', with_reference=False)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L107)

## easyattrib_echo.normalization.normalize_agent_name

`normalize_agent_name(name)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/normalization.py#L1)

## easyattrib_echo.prompts.analyst_panel

`analyst_panel(sample_id, seed=20261011, *, roles=None, temperatures=(0.3, 0.6, 0.9))`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/prompts.py#L21)

## easyattrib_echo.prompts._default_messages

`_default_messages(context, role, phase)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/prompts.py#L29)

## easyattrib_echo.prompts.default_templates

`default_templates()`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/prompts.py#L55)

## easyattrib_echo.prompts.messages_for

`messages_for(context, role, phase, templates=None)`

内部辅助函数 / Internal helper.

[源码 / Source](../plugins/echo/src/easyattrib_echo/prompts.py#L68)
