# EasyAttrib API 参考 / API reference

对应 0.1.5 源码。此页列出所有源码定义的类、构造函数、类方法和模块级函数。项目内继承的方法也在子类下列出。
Covers all source-defined classes, constructors, methods and module-level functions, including inherited project methods.
Python 自动生成的通用 repr/eq 等特殊方法不重复列出。下划线名称是实现细节，不是另一类用户接口；通常无需直接调用。
Generic Python-generated repr/eq methods are not repeated. Underscore helpers are implementation details, not a separate user tier.
签名由代码提取。实例方法通过对象调用；类方法通过类调用。方法详情中的输入不重复列 self/cls。
Signatures come from code. Call instance methods on an object and class methods on the class. self/cls are omitted.

```python
from easyattrib import Experiment, list_options
experiment = Experiment.from_config("config.yaml")
result = experiment.run(resume="auto")
experiment.status()
list_options("method", method="all_at_once")
```

## 类型约定 / Type conventions

Path 接受 pathlib.Path；注明 path-like 的入口也接受字符串。Case 不含归因标签。Label 仅评分使用。
Case contains no attribution labels; Label is evaluation-only. Path is pathlib.Path. Path-like inputs also accept strings.
Prediction 的 actor/event_id 是归因结果，reason 是解释。Results 指保存记录的读取对象，不是准确率数值。
Prediction carries actor/event_id/reason. Results is a saved-run object, not an accuracy number.
相对配置入口从当前工作目录解析；配置内部路径从实验配置目录解析；字典配置必须提供 base_dir。
Relative config paths use the working directory. Paths inside configs use the experiment config directory. Mappings require base_dir.

## 索引 / Index

- [easyattrib.calls.CallContext](#easyattribcallscallcontext)
- [easyattrib.configuration.ConfiguredExperiment](#easyattribconfigurationconfiguredexperiment)
- [easyattrib.datasets.DatasetLoadError](#easyattribdatasetsdatasetloaderror)
- [easyattrib.development.ValidationReport](#easyattribdevelopmentvalidationreport)
- [easyattrib.development._ValidationContext](#easyattribdevelopment_validationcontext)
- [easyattrib.experiment.Experiment](#easyattribexperimentexperiment)
- [easyattrib.method_support.EditableMethod](#easyattribmethod_supporteditablemethod)
- [easyattrib.methods.Random](#easyattribmethodsrandom)
- [easyattrib.methods.WhoWhenMethod](#easyattribmethodswhowhenmethod)
- [easyattrib.methods.AllAtOnce](#easyattribmethodsallatonce)
- [easyattrib.methods.StepByStep](#easyattribmethodsstepbystep)
- [easyattrib.methods.BinarySearch](#easyattribmethodsbinarysearch)
- [easyattrib.methods.A2P](#easyattribmethodsa2p)
- [easyattrib.models.ModelError](#easyattribmodelsmodelerror)
- [easyattrib.models.ParseError](#easyattribmodelsparseerror)
- [easyattrib.models.UncertainCall](#easyattribmodelsuncertaincall)
- [easyattrib.models.ModelResponse](#easyattribmodelsmodelresponse)
- [easyattrib.models.OpenAICompatibleModel](#easyattribmodelsopenaicompatiblemodel)
- [easyattrib.models.MockModel](#easyattribmodelsmockmodel)
- [easyattrib.models.ScriptedModel](#easyattribmodelsscriptedmodel)
- [easyattrib.presentation.RunProgress](#easyattribpresentationrunprogress)
- [easyattrib.results.Results](#easyattribresultsresults)
- [easyattrib.schema.Event](#easyattribschemaevent)
- [easyattrib.schema.Case](#easyattribschemacase)
- [easyattrib.schema.Label](#easyattribschemalabel)
- [easyattrib.schema.Prediction](#easyattribschemaprediction)
- [easyattrib.schema.Method](#easyattribschemamethod)
- [easyattrib.schema.Dataset](#easyattribschemadataset)
- [easyattrib.task.SingleErrorTask](#easyattribtasksingleerrortask)
- [easyattrib_echo.Echo](#easyattrib_echoecho)
- [easyattrib_echo.context.Turn](#easyattrib_echocontextturn)

[模块级函数 / Module functions](#module-functions)

## easyattrib.calls.CallContext

方法调用上下文；由 Runner 提供 / Runner-provided call context

### `CallContext`

```python
CallContext(model, path, sample_id, seed, *, retries=2, retry_failed=False, replay_uncertain=False)
```

**功能 / Purpose：** 构造 方法调用上下文；由 Runner 提供 / Runner-provided call context。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `model` | `必填 / required` | 模型对象或服务模型 ID，见所属类 / transport or model ID |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `sample_id` | `必填 / required` | 样本 ID / sample ID |
| `seed` | `必填 / required` | 整数随机种子 / integer local seed |
| `retries` | `2` | 非负重试次数 / nonnegative retry bound |
| `retry_failed` | `False` | 是否重处理失败样本 / reprocess failed samples |
| `replay_uncertain` | `False` | 是否明确允许重发未知结果请求 / explicitly allow uncertain replay |

**输出 / Output：** CallContext 实例 / instance.

### `CallContext.chat`

```python
CallContext.chat(messages, **parameters)
```

**功能 / Purpose：** 按调用序号记录、缓存、有限重试并保护不确定请求。 / Record/cache calls by ordinal, retry known failures and protect uncertain requests.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `messages` | `必填 / required` | role/content 消息字典列表 / role-content message list |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** str：完整回答；无效输出抛 ParseError，模型失败抛 ModelError。

[源码 / Source](../src/easyattrib/calls.py#L18)

### `CallContext._write`

```python
CallContext._write(record)
```

**功能 / Purpose：** 脱敏并追加一条调用状态，同时更新内存账本。 / Redact and append a call event to disk and memory.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `record` | `必填 / required` | 调用事件字典 / call event |

**输出 / Output：** None。

[源码 / Source](../src/easyattrib/calls.py#L64)

### `CallContext._text`

```python
CallContext._text(response)
```

**功能 / Purpose：** 检查结束标记与非空文本，拒绝未完成回答。 / Check finish reason and nonempty text; reject incomplete output.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `response` | `必填 / required` | ModelResponse / response record |

**输出 / Output：** str；不完整或非文本响应抛 ParseError。

[源码 / Source](../src/easyattrib/calls.py#L69)

## easyattrib.configuration.ConfiguredExperiment

配置后的实验、输出路径和恢复开关 / Configured experiment and run options

### `ConfiguredExperiment`

```python
ConfiguredExperiment(experiment: easyattrib.experiment.Experiment, output: pathlib.Path, resume: bool = False, retry_failed: bool = False, replay_uncertain: bool = False) -> None
```

**功能 / Purpose：** 构造 配置后的实验、输出路径和恢复开关 / Configured experiment and run options。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `experiment` | `必填 / required` | Experiment 对象 / experiment object |
| `output` | `必填 / required` | 运行目录或报告路径，见功能说明 / run/report destination |
| `resume` | `False` | bool 或 auto（run）；已有实验恢复控制 / recovery policy |
| `retry_failed` | `False` | 是否重处理失败样本 / reprocess failed samples |
| `replay_uncertain` | `False` | 是否明确允许重发未知结果请求 / explicitly allow uncertain replay |

**输出 / Output：** ConfiguredExperiment 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `ConfiguredExperiment.run`

```python
ConfiguredExperiment.run()
```

**功能 / Purpose：** 执行或恢复实验，验证指纹，保存逐样本结果、模型账本与报告；可能调用 API。 / Execute or resume, verify fingerprints and save predictions, calls and reports; may call APIs.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** Results。错误配置、冲突写入或不兼容恢复会抛异常；样本错误写入记录。 / Results; setup conflicts raise; sample errors are recorded.

[源码 / Source](../src/easyattrib/configuration.py#L35)

## easyattrib.datasets.DatasetLoadError

包含 anomalies 列表的数据加载异常 / Dataset anomaly exception

### `DatasetLoadError`

```python
DatasetLoadError(anomalies)
```

**功能 / Purpose：** 构造 包含 anomalies 列表的数据加载异常 / Dataset anomaly exception。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `anomalies` | `必填 / required` | 数据异常条目列表 / anomaly records |

**输出 / Output：** DatasetLoadError 实例 / instance.

## easyattrib.development.ValidationReport

离线校验结果 / Offline validation result

### `ValidationReport`

```python
ValidationReport(ok: bool, errors: list = <factory>, samples: list = <factory>, calls: list = <factory>) -> None
```

**功能 / Purpose：** 构造 离线校验结果 / Offline validation result。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `ok` | `必填 / required` | 校验是否通过 / validation result |
| `errors` | `<factory>` | 错误字符串列表 / errors |
| `samples` | `<factory>` | 样例状态列表 / sample states |
| `calls` | `<factory>` | 调用记录列表 / call records |

**输出 / Output：** ValidationReport 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `ValidationReport.as_dict`

```python
ValidationReport.as_dict()
```

**功能 / Purpose：** 把校验报告转成普通字典。 / Convert validation results to a plain dictionary.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict：ok、errors、samples、calls。

[源码 / Source](../src/easyattrib/development.py#L89)

## easyattrib.development._ValidationContext

固定响应校验器的内部上下文 / Internal scripted validation context

### `_ValidationContext`

```python
_ValidationContext(responses, seed, max_calls)
```

**功能 / Purpose：** 构造 固定响应校验器的内部上下文 / Internal scripted validation context。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `responses` | `必填 / required` | 固定响应序列或 case ID 到响应列表，见函数 / scripted responses |
| `seed` | `必填 / required` | 整数随机种子 / integer local seed |
| `max_calls` | `必填 / required` | 校验上下文的正整数调用上限 / validation call bound |

**输出 / Output：** _ValidationContext 实例 / instance.

### `_ValidationContext.chat`

```python
_ValidationContext.chat(messages, **parameters)
```

**功能 / Purpose：** 消费固定响应并检查消息结构和调用上限；不创建 API 客户端。 / Validate messages/call limits and consume scripted responses offline.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `messages` | `必填 / required` | role/content 消息字典列表 / role-content message list |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** str；响应不足或非法时 ValueError。

[源码 / Source](../src/easyattrib/development.py#L100)

## easyattrib.experiment.Experiment

实验组装、执行、状态和恢复 / Experiment execution and recovery

### `Experiment`

```python
Experiment(dataset, method='random', model=None, *, task=None, seed=0, repeats=1, retries=2)
```

**功能 / Purpose：** 构造 实验组装、执行、状态和恢复 / Experiment execution and recovery。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `dataset` | `必填 / required` | Dataset 对象 / dataset object |
| `method` | `'random'` | 内置名称或方法对象 / method name or object |
| `model` | `None` | 模型对象或服务模型 ID，见所属类 / transport or model ID |
| `task` | `None` | SingleErrorTask，可省略 / optional task |
| `seed` | `0` | 整数随机种子 / integer local seed |
| `repeats` | `1` | 正整数重复次数 / positive repeat count |
| `retries` | `2` | 非负重试次数 / nonnegative retry bound |

**输出 / Output：** Experiment 实例 / instance.

### `Experiment.from_config`

```python
Experiment.from_config(config, *, base_dir=None)
```

**功能 / Purpose：** 读取 JSON/YAML 或字典，校验并准备数据；不调用归因模型。 / Load configuration, validate and prepare data; no attribution model call.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `config` | `必填 / required` | JSON/YAML 路径或配置字典 / config path or dictionary |
| `base_dir` | `None` | 字典配置或相对入口的路径基准 / path base |

**输出 / Output：** Experiment；已绑定 output。 / Experiment with output bound.

[源码 / Source](../src/easyattrib/experiment.py#L55)

### `Experiment.open`

```python
Experiment.open(output)
```

**功能 / Purpose：** 打开已有 run.json，不加载方法代码或调用模型。 / Open saved metadata without loading method code or calling a model.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `必填 / required` | 运行目录或报告路径，见功能说明 / run/report destination |

**输出 / Output：** Experiment；元数据句柄，resume 时重建组件。 / Metadata handle; resume reconstructs components.

[源码 / Source](../src/easyattrib/experiment.py#L62)

### `Experiment.status`

```python
Experiment.status(*, display=True)
```

**功能 / Purpose：** 读取当前进度，按 display 决定是否输出。 / Read progress and optionally print it.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `display` | `True` | 是否打印；仍返回结构化值 / print toggle |

**输出 / Output：** dict：state、样本计数、progress_percent、响应计数、partial_record、last_updated；未启动时只有 state/output。 / State dictionary; not_started has only state/output.

[源码 / Source](../src/easyattrib/experiment.py#L72)

### `Experiment.resume`

```python
Experiment.resume(*, retry_failed=False, replay_uncertain=False, progress=True, method=None, model=None)
```

**功能 / Purpose：** 执行或恢复实验，验证指纹，保存逐样本结果、模型账本与报告；可能调用 API。 / Execute or resume, verify fingerprints and save predictions, calls and reports; may call APIs.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `retry_failed` | `False` | 是否重处理失败样本 / reprocess failed samples |
| `replay_uncertain` | `False` | 是否明确允许重发未知结果请求 / explicitly allow uncertain replay |
| `progress` | `True` | bool 或 run 的状态回调；prepare_dataset 使用 bool / display or run callback |
| `method` | `None` | 内置名称或方法对象 / method name or object |
| `model` | `None` | 模型对象或服务模型 ID，见所属类 / transport or model ID |

**输出 / Output：** Results。错误配置、冲突写入或不兼容恢复会抛异常；样本错误写入记录。 / Results; setup conflicts raise; sample errors are recorded.

[源码 / Source](../src/easyattrib/experiment.py#L83)

### `Experiment._report_progress`

```python
Experiment._report_progress()
```

**功能 / Purpose：** 根据当前状态更新内置进度或调用用户回调。 / Update progress or invoke the supplied callback.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；有终端或回调副作用。 / None; terminal/callback side effects.

[源码 / Source](../src/easyattrib/experiment.py#L96)

### `Experiment.run`

```python
Experiment.run(output=None, *, resume=False, retry_failed=False, replay_uncertain=False, progress=True)
```

**功能 / Purpose：** 执行或恢复实验，验证指纹，保存逐样本结果、模型账本与报告；可能调用 API。 / Execute or resume, verify fingerprints and save predictions, calls and reports; may call APIs.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `None` | 运行目录或报告路径，见功能说明 / run/report destination |
| `resume` | `False` | bool 或 auto（run）；已有实验恢复控制 / recovery policy |
| `retry_failed` | `False` | 是否重处理失败样本 / reprocess failed samples |
| `replay_uncertain` | `False` | 是否明确允许重发未知结果请求 / explicitly allow uncertain replay |
| `progress` | `True` | bool 或 run 的状态回调；prepare_dataset 使用 bool / display or run callback |

**输出 / Output：** Results。错误配置、冲突写入或不兼容恢复会抛异常；样本错误写入记录。 / Results; setup conflicts raise; sample errors are recorded.

[源码 / Source](../src/easyattrib/experiment.py#L108)

### `Experiment._run`

```python
Experiment._run(output, resume, retry_failed, replay_uncertain)
```

**功能 / Purpose：** 执行或恢复实验，验证指纹，保存逐样本结果、模型账本与报告；可能调用 API。 / Execute or resume, verify fingerprints and save predictions, calls and reports; may call APIs.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `必填 / required` | 运行目录或报告路径，见功能说明 / run/report destination |
| `resume` | `必填 / required` | bool 或 auto（run）；已有实验恢复控制 / recovery policy |
| `retry_failed` | `必填 / required` | 是否重处理失败样本 / reprocess failed samples |
| `replay_uncertain` | `必填 / required` | 是否明确允许重发未知结果请求 / explicitly allow uncertain replay |

**输出 / Output：** Results。错误配置、冲突写入或不兼容恢复会抛异常；样本错误写入记录。 / Results; setup conflicts raise; sample errors are recorded.

[源码 / Source](../src/easyattrib/experiment.py#L159)

### `Experiment._metrics`

```python
Experiment._metrics(output, known)
```

**功能 / Purpose：** 用 known 中的最新记录逐 repeat 评分，写入 metrics.json。 / Score latest known rows per repeat and write metrics.json.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `必填 / required` | 运行目录或报告路径，见功能说明 / run/report destination |
| `known` | `必填 / required` | (repeat,sample ID) 到最新结果的映射 / latest checkpoint rows |

**输出 / Output：** None；写文件。 / None; writes a file.

[源码 / Source](../src/easyattrib/experiment.py#L240)

## easyattrib.method_support.EditableMethod

可编辑模板、参数与来源快照的基类 / Editable-method base

### `EditableMethod`

```python
EditableMethod(*, prompts: dict = <factory>, origin: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 可编辑模板、参数与来源快照的基类 / Editable-method base。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `prompts` | `<factory>` | 槽名到模板文本的映射 / slot-to-template mapping |
| `origin` | `<factory>` | 父方法身份与配置来源 / method origin |

**输出 / Output：** EditableMethod 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `EditableMethod.default_prompts`

```python
EditableMethod.default_prompts()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L23)

### `EditableMethod.prompt_variables`

```python
EditableMethod.prompt_variables()
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/method_support.py#L26)

### `EditableMethod.prompt_variables_for`

```python
EditableMethod.prompt_variables_for(slot)
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/method_support.py#L29)

### `EditableMethod.__post_init__`

```python
EditableMethod.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/method_support.py#L32)

### `EditableMethod.prompt_templates`

```python
EditableMethod.prompt_templates()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L47)

### `EditableMethod.prompt`

```python
EditableMethod.prompt(slot, **values)
```

**功能 / Purpose：** 将 values 一次性填入指定槽，不重新解析轨迹里的花括号。 / Substitute a slot once; do not reinterpret braces inside trace text.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str；缺少变量或槽名无效时报错。 / Rendered text; invalid/missing fields raise.

[源码 / Source](../src/easyattrib/method_support.py#L50)

### `EditableMethod.configuration`

```python
EditableMethod.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/method_support.py#L53)

### `EditableMethod.with_overrides`

```python
EditableMethod.with_overrides(*, name=None, prompts=None, **parameters)
```

**功能 / Purpose：** 创建新的方法对象，合并 prompt/参数覆盖并记录来源。 / Create a new method with overrides and origin metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `prompts` | `None` | 槽名到模板文本的映射 / slot-to-template mapping |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 与原对象同类型的方法实例；原对象不变。 / Same method type; original unchanged.

[源码 / Source](../src/easyattrib/method_support.py#L60)

## easyattrib.methods.Random

独立随机选择 actor 与事件 / Independent random actor/event baseline

### `Random`

```python
Random(name: str = 'random', version: str = '1', *, prompts: dict = <factory>, origin: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 独立随机选择 actor 与事件 / Independent random actor/event baseline。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `'random'` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `version` | `'1'` | 组件版本标签 / component version |
| `prompts` | `<factory>` | 槽名到模板文本的映射 / slot-to-template mapping |
| `origin` | `<factory>` | 父方法身份与配置来源 / method origin |

**输出 / Output：** Random 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Random.default_prompts`

```python
Random.default_prompts()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L23)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Random.prompt_variables`

```python
Random.prompt_variables()
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/method_support.py#L26)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Random.prompt_variables_for`

```python
Random.prompt_variables_for(slot)
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/method_support.py#L29)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Random.__post_init__`

```python
Random.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/method_support.py#L32)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Random.prompt_templates`

```python
Random.prompt_templates()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L47)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Random.prompt`

```python
Random.prompt(slot, **values)
```

**功能 / Purpose：** 将 values 一次性填入指定槽，不重新解析轨迹里的花括号。 / Substitute a slot once; do not reinterpret braces inside trace text.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str；缺少变量或槽名无效时报错。 / Rendered text; invalid/missing fields raise.

[源码 / Source](../src/easyattrib/method_support.py#L50)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Random.configuration`

```python
Random.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/method_support.py#L53)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Random.with_overrides`

```python
Random.with_overrides(*, name=None, prompts=None, **parameters)
```

**功能 / Purpose：** 创建新的方法对象，合并 prompt/参数覆盖并记录来源。 / Create a new method with overrides and origin metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `prompts` | `None` | 槽名到模板文本的映射 / slot-to-template mapping |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 与原对象同类型的方法实例；原对象不变。 / Same method type; original unchanged.

[源码 / Source](../src/easyattrib/method_support.py#L60)

### `Random.predict`

```python
Random.predict(case, ctx)
```

**功能 / Purpose：** 执行当前方法，使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run this method with public evidence and context calls/RNG.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** Prediction；可为有效归因或弃权。Method 本身只是接口约定。 / Prediction or abstention; Method is a protocol only.

[源码 / Source](../src/easyattrib/methods.py#L37)

## easyattrib.methods.WhoWhenMethod

Who&When 模板组织的共用基类 / Shared Who&When input assembly

### `WhoWhenMethod`

```python
WhoWhenMethod(*, prompts: dict = <factory>, origin: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 Who&When 模板组织的共用基类 / Shared Who&When input assembly。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `prompts` | `<factory>` | 槽名到模板文本的映射 / slot-to-template mapping |
| `origin` | `<factory>` | 父方法身份与配置来源 / method origin |

**输出 / Output：** WhoWhenMethod 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `WhoWhenMethod.default_prompts`

```python
WhoWhenMethod.default_prompts()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L23)

### `WhoWhenMethod.prompt_variables`

```python
WhoWhenMethod.prompt_variables()
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L51)

### `WhoWhenMethod.prompt_variables_for`

```python
WhoWhenMethod.prompt_variables_for(slot)
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L45)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `WhoWhenMethod.__post_init__`

```python
WhoWhenMethod.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/method_support.py#L32)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `WhoWhenMethod.prompt_templates`

```python
WhoWhenMethod.prompt_templates()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L47)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `WhoWhenMethod.prompt`

```python
WhoWhenMethod.prompt(slot, **values)
```

**功能 / Purpose：** 将 values 一次性填入指定槽，不重新解析轨迹里的花括号。 / Substitute a slot once; do not reinterpret braces inside trace text.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str；缺少变量或槽名无效时报错。 / Rendered text; invalid/missing fields raise.

[源码 / Source](../src/easyattrib/method_support.py#L50)

### `WhoWhenMethod.configuration`

```python
WhoWhenMethod.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/methods.py#L72)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `WhoWhenMethod.with_overrides`

```python
WhoWhenMethod.with_overrides(*, name=None, prompts=None, **parameters)
```

**功能 / Purpose：** 创建新的方法对象，合并 prompt/参数覆盖并记录来源。 / Create a new method with overrides and origin metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `prompts` | `None` | 槽名到模板文本的映射 / slot-to-template mapping |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 与原对象同类型的方法实例；原对象不变。 / Same method type; original unchanged.

[源码 / Source](../src/easyattrib/method_support.py#L60)

### `WhoWhenMethod.format_trace`

```python
WhoWhenMethod.format_trace(case, start=0, end=None, numbered=False)
```

**功能 / Purpose：** 把事件组织为方法所需文本，可限制区间或显示编号。 / Render events as method evidence, optionally by interval or numbering.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `start` | `0` | 区间开始（含），从 0 开始 / inclusive start |
| `end` | `None` | 区间结束（不含），None 表示末尾 / exclusive end |
| `numbered` | `False` | 是否显示序号 / numbering toggle |

**输出 / Output：** str；保留选定事件的完整文本。 / Text retaining selected events.

[源码 / Source](../src/easyattrib/methods.py#L56)

### `WhoWhenMethod.build_messages`

```python
WhoWhenMethod.build_messages(case, **values)
```

**功能 / Purpose：** 把模板、问题、可见参考答案和轨迹组装成 API 消息。 / Assemble templates and visible evidence into API messages.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** list[dict]：通常为 system 和 user 消息；此函数不发送请求。 / Messages; no request is sent.

[源码 / Source](../src/easyattrib/methods.py#L59)

## easyattrib.methods.AllAtOnce

完整轨迹单次归因 / One-pass full-trace attribution

### `AllAtOnce`

```python
AllAtOnce(name: str = 'all_at_once', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 完整轨迹单次归因 / One-pass full-trace attribution。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `'all_at_once'` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `version` | `'whowhen-api-1bcbbd96-2'` | 组件版本标签 / component version |
| `prompts` | `<factory>` | 槽名到模板文本的映射 / slot-to-template mapping |
| `origin` | `<factory>` | 父方法身份与配置来源 / method origin |

**输出 / Output：** AllAtOnce 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `AllAtOnce.default_prompts`

```python
AllAtOnce.default_prompts()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/methods.py#L82)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `AllAtOnce.prompt_variables`

```python
AllAtOnce.prompt_variables()
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L51)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `AllAtOnce.prompt_variables_for`

```python
AllAtOnce.prompt_variables_for(slot)
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L45)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `AllAtOnce.__post_init__`

```python
AllAtOnce.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/method_support.py#L32)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `AllAtOnce.prompt_templates`

```python
AllAtOnce.prompt_templates()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L47)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `AllAtOnce.prompt`

```python
AllAtOnce.prompt(slot, **values)
```

**功能 / Purpose：** 将 values 一次性填入指定槽，不重新解析轨迹里的花括号。 / Substitute a slot once; do not reinterpret braces inside trace text.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str；缺少变量或槽名无效时报错。 / Rendered text; invalid/missing fields raise.

[源码 / Source](../src/easyattrib/method_support.py#L50)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `AllAtOnce.configuration`

```python
AllAtOnce.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/methods.py#L72)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `AllAtOnce.with_overrides`

```python
AllAtOnce.with_overrides(*, name=None, prompts=None, **parameters)
```

**功能 / Purpose：** 创建新的方法对象，合并 prompt/参数覆盖并记录来源。 / Create a new method with overrides and origin metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `prompts` | `None` | 槽名到模板文本的映射 / slot-to-template mapping |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 与原对象同类型的方法实例；原对象不变。 / Same method type; original unchanged.

[源码 / Source](../src/easyattrib/method_support.py#L60)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `AllAtOnce.format_trace`

```python
AllAtOnce.format_trace(case, start=0, end=None, numbered=False)
```

**功能 / Purpose：** 把事件组织为方法所需文本，可限制区间或显示编号。 / Render events as method evidence, optionally by interval or numbering.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `start` | `0` | 区间开始（含），从 0 开始 / inclusive start |
| `end` | `None` | 区间结束（不含），None 表示末尾 / exclusive end |
| `numbered` | `False` | 是否显示序号 / numbering toggle |

**输出 / Output：** str；保留选定事件的完整文本。 / Text retaining selected events.

[源码 / Source](../src/easyattrib/methods.py#L56)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `AllAtOnce.build_messages`

```python
AllAtOnce.build_messages(case, **values)
```

**功能 / Purpose：** 把模板、问题、可见参考答案和轨迹组装成 API 消息。 / Assemble templates and visible evidence into API messages.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** list[dict]：通常为 system 和 user 消息；此函数不发送请求。 / Messages; no request is sent.

[源码 / Source](../src/easyattrib/methods.py#L59)

### `AllAtOnce.parse`

```python
AllAtOnce.parse(text, case)
```

**功能 / Purpose：** 解析 Agent Name、Step Number、Reason for Mistake，并映射原始事件 ID。 / Parse attribution fields and map the step to its native event ID.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `text` | `必填 / required` | 模型输出或文本内容 / text |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |

**输出 / Output：** Prediction；格式或编号无效时 ParseError。 / Prediction; invalid output raises ParseError.

[源码 / Source](../src/easyattrib/methods.py#L86)

### `AllAtOnce.predict`

```python
AllAtOnce.predict(case, ctx)
```

**功能 / Purpose：** 执行当前方法，使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run this method with public evidence and context calls/RNG.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** Prediction；可为有效归因或弃权。Method 本身只是接口约定。 / Prediction or abstention; Method is a protocol only.

[源码 / Source](../src/easyattrib/methods.py#L89)

## easyattrib.methods.StepByStep

前缀逐步判断，首个 Yes 停止 / Sequential prefix attribution

### `StepByStep`

```python
StepByStep(unexpected_response: str = 'continue', name: str = 'step_by_step', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 前缀逐步判断，首个 Yes 停止 / Sequential prefix attribution。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `unexpected_response` | `'continue'` | continue/error / unexpected-answer policy |
| `name` | `'step_by_step'` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `version` | `'whowhen-api-1bcbbd96-2'` | 组件版本标签 / component version |
| `prompts` | `<factory>` | 槽名到模板文本的映射 / slot-to-template mapping |
| `origin` | `<factory>` | 父方法身份与配置来源 / method origin |

**输出 / Output：** StepByStep 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `StepByStep.default_prompts`

```python
StepByStep.default_prompts()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/methods.py#L104)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `StepByStep.prompt_variables`

```python
StepByStep.prompt_variables()
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L51)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `StepByStep.prompt_variables_for`

```python
StepByStep.prompt_variables_for(slot)
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L45)

### `StepByStep.__post_init__`

```python
StepByStep.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/methods.py#L99)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `StepByStep.prompt_templates`

```python
StepByStep.prompt_templates()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L47)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `StepByStep.prompt`

```python
StepByStep.prompt(slot, **values)
```

**功能 / Purpose：** 将 values 一次性填入指定槽，不重新解析轨迹里的花括号。 / Substitute a slot once; do not reinterpret braces inside trace text.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str；缺少变量或槽名无效时报错。 / Rendered text; invalid/missing fields raise.

[源码 / Source](../src/easyattrib/method_support.py#L50)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `StepByStep.configuration`

```python
StepByStep.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/methods.py#L72)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `StepByStep.with_overrides`

```python
StepByStep.with_overrides(*, name=None, prompts=None, **parameters)
```

**功能 / Purpose：** 创建新的方法对象，合并 prompt/参数覆盖并记录来源。 / Create a new method with overrides and origin metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `prompts` | `None` | 槽名到模板文本的映射 / slot-to-template mapping |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 与原对象同类型的方法实例；原对象不变。 / Same method type; original unchanged.

[源码 / Source](../src/easyattrib/method_support.py#L60)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `StepByStep.format_trace`

```python
StepByStep.format_trace(case, start=0, end=None, numbered=False)
```

**功能 / Purpose：** 把事件组织为方法所需文本，可限制区间或显示编号。 / Render events as method evidence, optionally by interval or numbering.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `start` | `0` | 区间开始（含），从 0 开始 / inclusive start |
| `end` | `None` | 区间结束（不含），None 表示末尾 / exclusive end |
| `numbered` | `False` | 是否显示序号 / numbering toggle |

**输出 / Output：** str；保留选定事件的完整文本。 / Text retaining selected events.

[源码 / Source](../src/easyattrib/methods.py#L56)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `StepByStep.build_messages`

```python
StepByStep.build_messages(case, **values)
```

**功能 / Purpose：** 把模板、问题、可见参考答案和轨迹组装成 API 消息。 / Assemble templates and visible evidence into API messages.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** list[dict]：通常为 system 和 user 消息；此函数不发送请求。 / Messages; no request is sent.

[源码 / Source](../src/easyattrib/methods.py#L59)

### `StepByStep.parse`

```python
StepByStep.parse(text)
```

**功能 / Purpose：** 判断回答是否以 1. yes 或 1. no 开头；根据配置处理其他文本。 / Recognize the official yes/no prefix and handle other text by policy.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `text` | `必填 / required` | 模型输出或文本内容 / text |

**输出 / Output：** True / False / None；严格模式可抛 ParseError。 / Decision or unknown; strict mode raises.

[源码 / Source](../src/easyattrib/methods.py#L107)

### `StepByStep.predict`

```python
StepByStep.predict(case, ctx)
```

**功能 / Purpose：** 执行当前方法，使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run this method with public evidence and context calls/RNG.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** Prediction；可为有效归因或弃权。Method 本身只是接口约定。 / Prediction or abstention; Method is a protocol only.

[源码 / Source](../src/easyattrib/methods.py#L117)

## easyattrib.methods.BinarySearch

按模型选择缩小区间 / Model-directed interval search

### `BinarySearch`

```python
BinarySearch(ambiguous_response: str = 'random', name: str = 'binary_search', version: str = 'whowhen-api-1bcbbd96-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 按模型选择缩小区间 / Model-directed interval search。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `ambiguous_response` | `'random'` | random/error / ambiguous-answer policy |
| `name` | `'binary_search'` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `version` | `'whowhen-api-1bcbbd96-2'` | 组件版本标签 / component version |
| `prompts` | `<factory>` | 槽名到模板文本的映射 / slot-to-template mapping |
| `origin` | `<factory>` | 父方法身份与配置来源 / method origin |

**输出 / Output：** BinarySearch 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `BinarySearch.default_prompts`

```python
BinarySearch.default_prompts()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/methods.py#L144)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `BinarySearch.prompt_variables`

```python
BinarySearch.prompt_variables()
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L51)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `BinarySearch.prompt_variables_for`

```python
BinarySearch.prompt_variables_for(slot)
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L45)

### `BinarySearch.__post_init__`

```python
BinarySearch.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/methods.py#L139)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `BinarySearch.prompt_templates`

```python
BinarySearch.prompt_templates()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L47)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `BinarySearch.prompt`

```python
BinarySearch.prompt(slot, **values)
```

**功能 / Purpose：** 将 values 一次性填入指定槽，不重新解析轨迹里的花括号。 / Substitute a slot once; do not reinterpret braces inside trace text.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str；缺少变量或槽名无效时报错。 / Rendered text; invalid/missing fields raise.

[源码 / Source](../src/easyattrib/method_support.py#L50)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `BinarySearch.configuration`

```python
BinarySearch.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/methods.py#L72)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `BinarySearch.with_overrides`

```python
BinarySearch.with_overrides(*, name=None, prompts=None, **parameters)
```

**功能 / Purpose：** 创建新的方法对象，合并 prompt/参数覆盖并记录来源。 / Create a new method with overrides and origin metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `prompts` | `None` | 槽名到模板文本的映射 / slot-to-template mapping |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 与原对象同类型的方法实例；原对象不变。 / Same method type; original unchanged.

[源码 / Source](../src/easyattrib/method_support.py#L60)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `BinarySearch.format_trace`

```python
BinarySearch.format_trace(case, start=0, end=None, numbered=False)
```

**功能 / Purpose：** 把事件组织为方法所需文本，可限制区间或显示编号。 / Render events as method evidence, optionally by interval or numbering.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `start` | `0` | 区间开始（含），从 0 开始 / inclusive start |
| `end` | `None` | 区间结束（不含），None 表示末尾 / exclusive end |
| `numbered` | `False` | 是否显示序号 / numbering toggle |

**输出 / Output：** str；保留选定事件的完整文本。 / Text retaining selected events.

[源码 / Source](../src/easyattrib/methods.py#L56)

继承自 / Inherited from: `easyattrib.methods.WhoWhenMethod`

### `BinarySearch.build_messages`

```python
BinarySearch.build_messages(case, **values)
```

**功能 / Purpose：** 把模板、问题、可见参考答案和轨迹组装成 API 消息。 / Assemble templates and visible evidence into API messages.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** list[dict]：通常为 system 和 user 消息；此函数不发送请求。 / Messages; no request is sent.

[源码 / Source](../src/easyattrib/methods.py#L59)

### `BinarySearch.parse`

```python
BinarySearch.parse(answer, ctx)
```

**功能 / Purpose：** 优先识别 upper half，再识别 lower half；其他回答按策略随机或报错。 / Prefer upper half, then lower half; otherwise use configured fallback.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `answer` | `必填 / required` | 模型的区间判断文本 / model interval decision |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** tuple[bool, bool]：(选择上半区, 是否模糊回退)。 / (select_upper, used_ambiguous_fallback).

[源码 / Source](../src/easyattrib/methods.py#L148)

### `BinarySearch.predict`

```python
BinarySearch.predict(case, ctx)
```

**功能 / Purpose：** 执行当前方法，使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run this method with public evidence and context calls/RNG.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** Prediction；可为有效归因或弃权。Method 本身只是接口约定。 / Prediction or abstention; Method is a protocol only.

[源码 / Source](../src/easyattrib/methods.py#L158)

## easyattrib.methods.A2P

完整轨迹的 Abduct–Act–Predict 提示方法 / Full-trace A2P method

### `A2P`

```python
A2P(name: str = 'a2p', version: str = 'a2p-paper-v2-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 完整轨迹的 Abduct–Act–Predict 提示方法 / Full-trace A2P method。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `'a2p'` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `version` | `'a2p-paper-v2-2'` | 组件版本标签 / component version |
| `prompts` | `<factory>` | 槽名到模板文本的映射 / slot-to-template mapping |
| `origin` | `<factory>` | 父方法身份与配置来源 / method origin |

**输出 / Output：** A2P 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `A2P.default_prompts`

```python
A2P.default_prompts()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/methods.py#L183)

### `A2P.prompt_variables`

```python
A2P.prompt_variables()
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L187)

### `A2P.prompt_variables_for`

```python
A2P.prompt_variables_for(slot)
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../src/easyattrib/methods.py#L190)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `A2P.__post_init__`

```python
A2P.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/method_support.py#L32)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `A2P.prompt_templates`

```python
A2P.prompt_templates()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L47)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `A2P.prompt`

```python
A2P.prompt(slot, **values)
```

**功能 / Purpose：** 将 values 一次性填入指定槽，不重新解析轨迹里的花括号。 / Substitute a slot once; do not reinterpret braces inside trace text.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str；缺少变量或槽名无效时报错。 / Rendered text; invalid/missing fields raise.

[源码 / Source](../src/easyattrib/method_support.py#L50)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `A2P.configuration`

```python
A2P.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/method_support.py#L53)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `A2P.with_overrides`

```python
A2P.with_overrides(*, name=None, prompts=None, **parameters)
```

**功能 / Purpose：** 创建新的方法对象，合并 prompt/参数覆盖并记录来源。 / Create a new method with overrides and origin metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `prompts` | `None` | 槽名到模板文本的映射 / slot-to-template mapping |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 与原对象同类型的方法实例；原对象不变。 / Same method type; original unchanged.

[源码 / Source](../src/easyattrib/method_support.py#L60)

### `A2P.format_trace`

```python
A2P.format_trace(case)
```

**功能 / Purpose：** 把事件组织为方法所需文本，可限制区间或显示编号。 / Render events as method evidence, optionally by interval or numbering.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |

**输出 / Output：** str；保留选定事件的完整文本。 / Text retaining selected events.

[源码 / Source](../src/easyattrib/methods.py#L193)

### `A2P.build_messages`

```python
A2P.build_messages(case)
```

**功能 / Purpose：** 把模板、问题、可见参考答案和轨迹组装成 API 消息。 / Assemble templates and visible evidence into API messages.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |

**输出 / Output：** list[dict]：通常为 system 和 user 消息；此函数不发送请求。 / Messages; no request is sent.

[源码 / Source](../src/easyattrib/methods.py#L196)

### `A2P.parse`

```python
A2P.parse(text, case)
```

**功能 / Purpose：** 解析 Agent Name、Step Number、Reason for Mistake，并映射原始事件 ID。 / Parse attribution fields and map the step to its native event ID.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `text` | `必填 / required` | 模型输出或文本内容 / text |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |

**输出 / Output：** Prediction；格式或编号无效时 ParseError。 / Prediction; invalid output raises ParseError.

[源码 / Source](../src/easyattrib/methods.py#L206)

### `A2P.predict`

```python
A2P.predict(case, ctx)
```

**功能 / Purpose：** 执行当前方法，使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run this method with public evidence and context calls/RNG.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** Prediction；可为有效归因或弃权。Method 本身只是接口约定。 / Prediction or abstention; Method is a protocol only.

[源码 / Source](../src/easyattrib/methods.py#L209)

## easyattrib.models.ModelError

带可重试和不确定标志的模型异常 / Classified model exception

### `ModelError`

```python
ModelError(message, *, retryable=False, uncertain=False)
```

**功能 / Purpose：** 构造 带可重试和不确定标志的模型异常 / Classified model exception。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `message` | `必填 / required` | 异常说明 / error message |
| `retryable` | `False` | 已知失败是否可有限重试 / known retry eligibility |
| `uncertain` | `False` | 服务是否可能已处理请求 / uncertain completion |

**输出 / Output：** ModelError 实例 / instance.

## easyattrib.models.ParseError

模型输出格式或完整性异常 / Invalid/incomplete response exception

### `ParseError`

```python
ParseError(*args)
```

**功能 / Purpose：** 构造 模型输出格式或完整性异常 / Invalid/incomplete response exception。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `args` | `可变参数 / variadic` | 额外输入 / Additional arguments |

**输出 / Output：** ParseError 实例 / instance.

## easyattrib.models.UncertainCall

先前请求完成状态未知 / Unknown completion state exception

### `UncertainCall`

```python
UncertainCall(message, *, retryable=False, uncertain=False)
```

**功能 / Purpose：** 构造 先前请求完成状态未知 / Unknown completion state exception。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `message` | `必填 / required` | 异常说明 / error message |
| `retryable` | `False` | 已知失败是否可有限重试 / known retry eligibility |
| `uncertain` | `False` | 服务是否可能已处理请求 / uncertain completion |

**输出 / Output：** UncertainCall 实例 / instance.

## easyattrib.models.ModelResponse

模型文本、原始响应、用量与费用 / Model response record

### `ModelResponse`

```python
ModelResponse(text: str, raw: dict = <factory>, usage: dict = <factory>, cost: float | None = None, model: str = '') -> None
```

**功能 / Purpose：** 构造 模型文本、原始响应、用量与费用 / Model response record。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `text` | `必填 / required` | 模型输出或文本内容 / text |
| `raw` | `<factory>` | 模型原始文本，或 ModelResponse 的原始响应字典 / raw text or payload |
| `usage` | `<factory>` | 供应商用量字典 / provider usage |
| `cost` | `None` | 费用数值或 None / cost or unknown |
| `model` | `''` | 模型对象或服务模型 ID，见所属类 / transport or model ID |

**输出 / Output：** ModelResponse 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

## easyattrib.models.OpenAICompatibleModel

兼容 Chat Completions 的远程服务 / Compatible remote transport

### `OpenAICompatibleModel`

```python
OpenAICompatibleModel(*, model, base_url, api_key_env='EASYATTRIB_API_KEY', parameters=None, timeout=120, thinking='auto', provider='auto', api_key=None, credential_file=None)
```

**功能 / Purpose：** 构造 兼容 Chat Completions 的远程服务 / Compatible remote transport。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `model` | `必填 / required` | 模型对象或服务模型 ID，见所属类 / transport or model ID |
| `base_url` | `必填 / required` | 模型服务根地址 / service base URL |
| `api_key_env` | `'EASYATTRIB_API_KEY'` | 凭证环境变量名 / credential environment name |
| `parameters` | `None` | 生成参数或方法参数字典 / parameter dictionary |
| `timeout` | `120` | 正数秒 / positive timeout seconds |
| `thinking` | `'auto'` | auto/enabled/disabled；显式映射当前支持 DeepSeek / thinking policy |
| `provider` | `'auto'` | auto/deepseek / provider mapping |
| `api_key` | `None` | 私有密钥；不要打印或分享 / private key |
| `credential_file` | `None` | 内部保存的私有 backbone 路径 / private credential-file reference |

**输出 / Output：** OpenAICompatibleModel 实例 / instance.

### `OpenAICompatibleModel._validate_parameters`

```python
OpenAICompatibleModel._validate_parameters(parameters)
```

**功能 / Purpose：** 检查参数可序列化，禁止把凭证或传输字段伪装成生成参数。 / Validate serializability and reject credentials/transport fields in generation parameters.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `parameters` | `必填 / required` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** None；非法值抛 ValueError/TypeError。

[源码 / Source](../src/easyattrib/models.py#L73)

### `OpenAICompatibleModel.configuration`

```python
OpenAICompatibleModel.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/models.py#L80)

### `OpenAICompatibleModel.credential`

```python
OpenAICompatibleModel.credential()
```

**功能 / Purpose：** 从环境变量、内存或私有 backbone 文件取得密钥。不要打印返回值。 / Resolve the key from environment, memory or private file. Never print it.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** str：密钥；没有可用凭证时为空字符串。 / Key or empty string.

[源码 / Source](../src/easyattrib/models.py#L86)

### `OpenAICompatibleModel.ensure_credentials`

```python
OpenAICompatibleModel.ensure_credentials()
```

**功能 / Purpose：** 缺少凭证时在交互终端提示输入；非交互环境明确报错。 / Prompt interactively when needed; reject missing credentials in noninteractive execution.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；可更新内存凭证，缺失时 ModelError。 / May update in-memory credentials.

[源码 / Source](../src/easyattrib/models.py#L95)

### `OpenAICompatibleModel.redact`

```python
OpenAICompatibleModel.redact(value)
```

**功能 / Purpose：** 递归替换当前密钥；mock/scripted 返回原值。 / Recursively redact the active key; mock/scripted transports return the input.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** 与输入结构对应的脱敏值。 / Redacted value preserving the structure.

[源码 / Source](../src/easyattrib/models.py#L103)

### `OpenAICompatibleModel.complete`

```python
OpenAICompatibleModel.complete(messages, **overrides)
```

**功能 / Purpose：** 调用兼容 /chat/completions API。调用覆盖优先于模型全局参数。 / Send a compatible API request; per-call parameters override globals.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `messages` | `必填 / required` | role/content 消息字典列表 / role-content message list |
| `overrides` | `可变参数 / variadic` | 本次调用的生成参数覆盖 / per-call generation overrides |

**输出 / Output：** ModelResponse；传输失败抛 ModelError，可能标记 uncertain。 / Response or classified transport error.

[源码 / Source](../src/easyattrib/models.py#L113)

## easyattrib.models.MockModel

无网络模拟响应 / Offline simulated transport

### `MockModel`

```python
MockModel()
```

**功能 / Purpose：** 构造 无网络模拟响应 / Offline simulated transport。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** MockModel 实例 / instance.

### `MockModel.configuration`

```python
MockModel.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/models.py#L141)

### `MockModel.redact`

```python
MockModel.redact(value)
```

**功能 / Purpose：** 递归替换当前密钥；mock/scripted 返回原值。 / Recursively redact the active key; mock/scripted transports return the input.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** 与输入结构对应的脱敏值。 / Redacted value preserving the structure.

[源码 / Source](../src/easyattrib/models.py#L144)

### `MockModel.complete`

```python
MockModel.complete(messages, **parameters)
```

**功能 / Purpose：** 仅依据可见提示生成本地模拟回答，不联网、不读标签。 / Produce a local response from visible prompts without network or labels.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `messages` | `必填 / required` | role/content 消息字典列表 / role-content message list |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** ModelResponse；不能用于证明方法质量。 / Simulated response, not quality evidence.

[源码 / Source](../src/easyattrib/models.py#L147)

## easyattrib.models.ScriptedModel

依次返回固定响应 / Scripted sequential responses

### `ScriptedModel`

```python
ScriptedModel(responses)
```

**功能 / Purpose：** 构造 依次返回固定响应 / Scripted sequential responses。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `responses` | `必填 / required` | 固定响应序列或 case ID 到响应列表，见函数 / scripted responses |

**输出 / Output：** ScriptedModel 实例 / instance.

### `ScriptedModel.configuration`

```python
ScriptedModel.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../src/easyattrib/models.py#L183)

### `ScriptedModel.redact`

```python
ScriptedModel.redact(value)
```

**功能 / Purpose：** 递归替换当前密钥；mock/scripted 返回原值。 / Recursively redact the active key; mock/scripted transports return the input.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** 与输入结构对应的脱敏值。 / Redacted value preserving the structure.

[源码 / Source](../src/easyattrib/models.py#L186)

### `ScriptedModel.complete`

```python
ScriptedModel.complete(messages, **parameters)
```

**功能 / Purpose：** 顺序消费构造时给出的固定响应。 / Consume the next supplied response.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `messages` | `必填 / required` | role/content 消息字典列表 / role-content message list |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** ModelResponse；耗尽时 ModelError。 / Response; exhaustion raises.

[源码 / Source](../src/easyattrib/models.py#L189)

## easyattrib.presentation.RunProgress

终端进度呈现，不是执行调度器 / Terminal progress, not a scheduler

### `RunProgress`

```python
RunProgress()
```

**功能 / Purpose：** 构造 终端进度呈现，不是执行调度器 / Terminal progress, not a scheduler。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** RunProgress 实例 / instance.

### `RunProgress.update`

```python
RunProgress.update(state)
```

**功能 / Purpose：** 用状态里的总数和已记录数更新 Rich 进度。 / Update Rich progress from recorded and total sample counts.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `state` | `必填 / required` | status 返回的字典 / state dictionary |

**输出 / Output：** None；更新终端显示。 / Terminal side effect.

[源码 / Source](../src/easyattrib/presentation.py#L30)

### `RunProgress.close`

```python
RunProgress.close()
```

**功能 / Purpose：** 停止并清理动态进度显示。 / Stop and clear the live progress display.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None。

[源码 / Source](../src/easyattrib/presentation.py#L33)

## easyattrib.results.Results

保存结果的离线读取、评分与报告 / Offline result inspection and reporting

### `Results`

```python
Results(directory)
```

**功能 / Purpose：** 构造 保存结果的离线读取、评分与报告 / Offline result inspection and reporting。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `directory` | `必填 / required` | 目录路径 / directory path |

**输出 / Output：** Results 实例 / instance.

### `Results.predictions`

```python
Results.predictions()
```

**功能 / Purpose：** 读取每个 repeat/sample 最后一条预测。 / Read the latest prediction for each repeat/sample.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** list[dict]；每项含 sample_id、repeat、status、prediction、error、elapsed_seconds。 / Latest result rows.

[源码 / Source](../src/easyattrib/results.py#L19)

### `Results.rescore`

```python
Results.rescore()
```

**功能 / Purpose：** 校验输入与标签快照并离线重算。 / Verify snapshots and rescore offline.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict：format_version、protocol_id、repeats；同时写 metrics.json。 / Metric record; also writes metrics.json.

[源码 / Source](../src/easyattrib/results.py#L25)

### `Results.usage`

```python
Results.usage()
```

**功能 / Purpose：** 汇总调用账本；不调用模型。 / Summarize the call ledger without model calls.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict：调用次数、完成响应、不确定调用、token、耗时、费用；未知值为 None。 / Usage dictionary; unknown values are None.

[源码 / Source](../src/easyattrib/results.py#L41)

### `Results.table`

```python
Results.table()
```

**功能 / Purpose：** 重算后生成每个 repeat 的指标行。 / Rescore and create one metric row per repeat.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** list[dict]：数据/方法身份、准确率、MAE、有效数量、容差指标及协议 ID。 / Metric rows with identities, accuracy, MAE, coverage and tolerances.

[源码 / Source](../src/easyattrib/results.py#L60)

### `Results.inspect`

```python
Results.inspect(sample_id, repeat=0)
```

**功能 / Purpose：** 读取一个 sample/repeat 的预测和对应调用。 / Inspect a sample/repeat and its calls.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `sample_id` | `必填 / required` | 样本 ID / sample ID |
| `repeat` | `0` | 从 0 开始的重复编号 / zero-based repeat index |

**输出 / Output：** dict：prediction、calls；不存在时 KeyError。 / Dictionary; missing sample raises KeyError.

[源码 / Source](../src/easyattrib/results.py#L74)

### `Results.save_report`

```python
Results.save_report(path)
```

**功能 / Purpose：** 按扩展名输出当前指标表。 / Export the current metric table according to extension.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |

**输出 / Output：** None；写 .csv 或 .md，不包含长预测。 / None; writes CSV/Markdown metrics, not detailed predictions.

[源码 / Source](../src/easyattrib/results.py#L81)

### `Results.save_attempt_report`

```python
Results.save_attempt_report()
```

**功能 / Purpose：** 创建唯一文件名的完整报告，先指标后逐样本预测。 / Create a uniquely named report with metrics before predictions.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** Path：新报告路径；写入 reports/。 / New report path under reports/.

[源码 / Source](../src/easyattrib/results.py#L84)

## easyattrib.schema.Event

不可变的原始事件 / Immutable native event

### `Event`

```python
Event(id: str, actor: str, text: str, role: str = 'assistant', source_ref: str = '', attributable: bool = True) -> None
```

**功能 / Purpose：** 构造 不可变的原始事件 / Immutable native event。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `id` | `必填 / required` | 唯一样本或事件 ID / unique sample/event ID |
| `actor` | `必填 / required` | agent 名称 / agent name |
| `text` | `必填 / required` | 模型输出或文本内容 / text |
| `role` | `'assistant'` | 消息角色，或 ECHO 分析者角色 / message or analyst role |
| `source_ref` | `''` | 原始日志定位信息 / original source location |
| `attributable` | `True` | 是否可作为归因候选 / candidate eligibility |

**输出 / Output：** Event 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

## easyattrib.schema.Case

不含归因标签的公开样本 / Public case without attribution labels

### `Case`

```python
Case(id: str, events: tuple[easyattrib.schema.Event, ...], question: str = '', reference_answer: str | None = None, context: str = '') -> None
```

**功能 / Purpose：** 构造 不含归因标签的公开样本 / Public case without attribution labels。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `id` | `必填 / required` | 唯一样本或事件 ID / unique sample/event ID |
| `events` | `必填 / required` | Event 序列 / event sequence |
| `question` | `''` | 原任务问题 / task question |
| `reference_answer` | `None` | 可选原任务参考答案，不是归因标签 / optional task answer |
| `context` | `''` | 公开上下文文本或 ECHO 上下文字典 / public context |

**输出 / Output：** Case 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `Case.__post_init__`

```python
Case.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/schema.py#L24)

### `Case.visible`

```python
Case.visible(reveal_answer: bool)
```

**功能 / Purpose：** 按 reveal_answer 选择是否公开任务参考答案；归因标签始终不进入 Case。 / Control task-reference visibility; attribution labels never enter Case.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `reveal_answer` | `必填 / required` | 是否提供原任务参考答案 / task-answer visibility |

**输出 / Output：** Case。input 在要求参考答案但缺失时抛 ValueError。 / Case; input rejects missing required reference answers.

[源码 / Source](../src/easyattrib/schema.py#L34)

## easyattrib.schema.Label

仅用于评分的责任 agent、事件与解释 / Evaluation-only attribution label

### `Label`

```python
Label(actor: str, event_id: str, reason: str = '') -> None
```

**功能 / Purpose：** 构造 仅用于评分的责任 agent、事件与解释 / Evaluation-only attribution label。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `actor` | `必填 / required` | agent 名称 / agent name |
| `event_id` | `必填 / required` | 原始事件 ID 字符串 / native event ID |
| `reason` | `''` | 归因或弃权解释 / explanation |

**输出 / Output：** Label 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

## easyattrib.schema.Prediction

方法返回的归因或弃权 / Method attribution or abstention

### `Prediction`

```python
Prediction(actor: str | None = None, event_id: str | None = None, reason: str = '', status: str = 'ok', details: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 方法返回的归因或弃权 / Method attribution or abstention。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `actor` | `None` | agent 名称 / agent name |
| `event_id` | `None` | 原始事件 ID 字符串 / native event ID |
| `reason` | `''` | 归因或弃权解释 / explanation |
| `status` | `'ok'` | 预测状态；通常 ok 或 abstained / prediction status |
| `details` | `<factory>` | 额外原生输出字典 / extra native output |

**输出 / Output：** Prediction 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `Prediction.abstain`

```python
Prediction.abstain(reason='No decisive error found')
```

**功能 / Purpose：** 创建明确弃权的预测。 / Construct an abstention.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `reason` | `'No decisive error found'` | 归因或弃权解释 / explanation |

**输出 / Output：** Prediction(status="abstained")。

[源码 / Source](../src/easyattrib/schema.py#L53)

## easyattrib.schema.Method

predict 接口协议；不直接实例化 / Predict protocol, not directly instantiable

### `Method`

```python
Method(*args, **kwargs)
```

**功能 / Purpose：** 构造 predict 接口协议；不直接实例化 / Predict protocol, not directly instantiable。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `args` | `可变参数 / variadic` | 额外输入 / Additional arguments |
| `kwargs` | `可变参数 / variadic` | 额外输入 / Additional arguments |

**输出 / Output：** Method 实例 / instance. Method 是 Protocol，不能直接实例化。

### `Method.predict`

```python
Method.predict(case: easyattrib.schema.Case, ctx) -> easyattrib.schema.Prediction
```

**功能 / Purpose：** 执行当前方法，使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run this method with public evidence and context calls/RNG.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** Prediction；可为有效归因或弃权。Method 本身只是接口约定。 / Prediction or abstention; Method is a protocol only.

[源码 / Source](../src/easyattrib/schema.py#L62)

## easyattrib.schema.Dataset

样本、标签、版本、来源与别名映射 / Cases, labels, version, provenance and aliases

### `Dataset`

```python
Dataset(name: str, version: str, cases: tuple[easyattrib.schema.Case, ...], labels: dict[str, easyattrib.schema.Label], provenance: dict = <factory>, actor_aliases: dict[str, str] = <factory>) -> None
```

**功能 / Purpose：** 构造 样本、标签、版本、来源与别名映射 / Cases, labels, version, provenance and aliases。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `必填 / required` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `version` | `必填 / required` | 组件版本标签 / component version |
| `cases` | `必填 / required` | Case 序列 / sequence of cases |
| `labels` | `必填 / required` | sample ID 到 Label 的映射；legacy 使用文件名到元组 / evaluation labels |
| `provenance` | `<factory>` | 数据来源和筛选记录字典 / provenance |
| `actor_aliases` | `<factory>` | 显式 actor 别名字典 / actor alias mapping |

**输出 / Output：** Dataset 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `Dataset.__post_init__`

```python
Dataset.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/schema.py#L75)

### `Dataset.subset`

```python
Dataset.subset(ids)
```

**功能 / Purpose：** 按给定 ID 顺序选择样本及标签，不修改原对象。 / Select cases and labels in ID order without mutating the original.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `ids` | `必填 / required` | 非空且不重复的样本 ID 序列 / selected sample IDs |

**输出 / Output：** Dataset；空、重复或不存在的 ID 报错。 / Dataset; empty, duplicate or missing IDs raise.

[源码 / Source](../src/easyattrib/schema.py#L87)

## easyattrib.task.SingleErrorTask

单决定性错误的可见性、合法性与评分规则 / Single-error evaluation rules

### `SingleErrorTask`

```python
SingleErrorTask(reveal_answer: bool = False, step_tolerance: int = 0, version: str = 'single-error-2') -> None
```

**功能 / Purpose：** 构造 单决定性错误的可见性、合法性与评分规则 / Single-error evaluation rules。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `reveal_answer` | `False` | 是否提供原任务参考答案 / task-answer visibility |
| `step_tolerance` | `0` | 额外 ±k，非负整数 / extra step tolerance |
| `version` | `'single-error-2'` | 组件版本标签 / component version |

**输出 / Output：** SingleErrorTask 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `SingleErrorTask.__post_init__`

```python
SingleErrorTask.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../src/easyattrib/task.py#L13)

### `SingleErrorTask.from_record`

```python
SingleErrorTask.from_record(values)
```

**功能 / Purpose：** 读取历史任务配置；忽略已删除的 profile 标签。 / Read historical task settings and ignore removed profile labels.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `values` | `必填 / required` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** SingleErrorTask。

[源码 / Source](../src/easyattrib/task.py#L17)

### `SingleErrorTask.input`

```python
SingleErrorTask.input(case)
```

**功能 / Purpose：** 按 reveal_answer 选择是否公开任务参考答案；归因标签始终不进入 Case。 / Control task-reference visibility; attribution labels never enter Case.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |

**输出 / Output：** Case。input 在要求参考答案但缺失时抛 ValueError。 / Case; input rejects missing required reference answers.

[源码 / Source](../src/easyattrib/task.py#L24)

### `SingleErrorTask.normalize`

```python
SingleErrorTask.normalize(actor, aliases)
```

**功能 / Purpose：** 去除名字首尾空白并应用显式别名。 / Strip actor whitespace and apply explicit aliases.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `actor` | `必填 / required` | agent 名称 / agent name |
| `aliases` | `必填 / required` | 显式 actor 别名字典 / actor alias mapping |

**输出 / Output：** str：规范化名字。 / Normalized actor name.

[源码 / Source](../src/easyattrib/task.py#L29)

### `SingleErrorTask.validate`

```python
SingleErrorTask.validate(prediction, case, aliases)
```

**功能 / Purpose：** 检查返回类型、状态、可归因 actor 和原始事件 ID。 / Validate prediction type, status, actor and attributable event.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `prediction` | `必填 / required` | Prediction 对象 / prediction object |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `aliases` | `必填 / required` | 显式 actor 别名字典 / actor alias mapping |

**输出 / Output：** str：ok、abstained 或 invalid_prediction；错误返回类型/状态抛 ValueError。

[源码 / Source](../src/easyattrib/task.py#L34)

### `SingleErrorTask.score`

```python
SingleErrorTask.score(cases, labels, rows, aliases=None)
```

**功能 / Purpose：** 按固定样本分母评分；MAE 只用有效预测，距离使用事件顺序。 / Score with a fixed sample denominator; MAE uses valid predictions and event-order distances.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `cases` | `必填 / required` | Case 序列 / sequence of cases |
| `labels` | `必填 / required` | sample ID 到 Label 的映射；legacy 使用文件名到元组 / evaluation labels |
| `rows` | `必填 / required` | 预测记录或指标行序列 / prediction or metric rows |
| `aliases` | `None` | 显式 actor 别名字典 / actor alias mapping |

**输出 / Output：** dict：n、status_counts、准确率、MAE/MAE N、±1/3/5 和配置的 ±k。 / Metrics and coverage.

[源码 / Source](../src/easyattrib/task.py#L47)

## easyattrib_echo.Echo

分层证据、独立分析与投票 / Hierarchical evidence and consensus

### `Echo`

```python
Echo(context_mode: str = 'expanded', threshold: float = 0.3, roles: tuple = ('conservative', 'liberal', 'detail_focused', 'pattern_focused', 'skeptical', 'general'), temperatures: tuple = (0.3, 0.6, 0.9), top_p: float = 0.9, name: str = 'echo', version: str = 'echo-paper-v2-i4-2', *, prompts: dict = <factory>, origin: dict = <factory>) -> None
```

**功能 / Purpose：** 构造 分层证据、独立分析与投票 / Hierarchical evidence and consensus。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `context_mode` | `'expanded'` | expanded/appendix / ECHO evidence mode |
| `threshold` | `0.3` | 0 到 1 的置信度阈值 / confidence threshold |
| `roles` | `('conservative', 'liberal', 'detail_focused', 'pattern_focused', 'skeptical', 'general')` | 已知且不重复的 ECHO 角色列表 / distinct known roles |
| `temperatures` | `(0.3, 0.6, 0.9)` | 每位分析者温度，数量决定 panel 大小 / analyst temperatures |
| `top_p` | `0.9` | 大于 0 且不超过 1 / sampling parameter |
| `name` | `'echo'` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `version` | `'echo-paper-v2-i4-2'` | 组件版本标签 / component version |
| `prompts` | `<factory>` | 槽名到模板文本的映射 / slot-to-template mapping |
| `origin` | `<factory>` | 父方法身份与配置来源 / method origin |

**输出 / Output：** Echo 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

### `Echo.default_prompts`

```python
Echo.default_prompts()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L38)

### `Echo.prompt_variables`

```python
Echo.prompt_variables()
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L41)

### `Echo.prompt_variables_for`

```python
Echo.prompt_variables_for(slot)
```

**功能 / Purpose：** 列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace variables for the method or slot.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |

**输出 / Output：** set[str]；字面量槽返回空集合。 / Variable names; literal slots return an empty set.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L44)

### `Echo.__post_init__`

```python
Echo.__post_init__()
```

**功能 / Purpose：** 构造后自动校验字段并规范化容器；通常无需手工调用。 / Validate fields and normalize containers after construction.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L26)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Echo.prompt_templates`

```python
Echo.prompt_templates()
```

**功能 / Purpose：** 读取当前方法的模板。default_prompts 返回默认值；prompt_templates 合并用户覆盖。 / Read defaults or effective prompt templates with overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str, str]：槽名到模板文本；random 为空。 / Slot-to-template mapping; empty for random.

[源码 / Source](../src/easyattrib/method_support.py#L47)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Echo.prompt`

```python
Echo.prompt(slot, **values)
```

**功能 / Purpose：** 将 values 一次性填入指定槽，不重新解析轨迹里的花括号。 / Substitute a slot once; do not reinterpret braces inside trace text.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `slot` | `必填 / required` | 模板槽名 / prompt slot |
| `values` | `可变参数 / variadic` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str；缺少变量或槽名无效时报错。 / Rendered text; invalid/missing fields raise.

[源码 / Source](../src/easyattrib/method_support.py#L50)

### `Echo.configuration`

```python
Echo.configuration()
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L47)

继承自 / Inherited from: `easyattrib.method_support.EditableMethod`

### `Echo.with_overrides`

```python
Echo.with_overrides(*, name=None, prompts=None, **parameters)
```

**功能 / Purpose：** 创建新的方法对象，合并 prompt/参数覆盖并记录来源。 / Create a new method with overrides and origin metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `prompts` | `None` | 槽名到模板文本的映射 / slot-to-template mapping |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 与原对象同类型的方法实例；原对象不变。 / Same method type; original unchanged.

[源码 / Source](../src/easyattrib/method_support.py#L60)

### `Echo.prepare_context`

```python
Echo.prepare_context(case)
```

**功能 / Purpose：** 构建 ECHO 分层证据，并保留公开上下文与原始步骤映射。 / Build hierarchical evidence and preserve public context/native step mapping.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |

**输出 / Output：** dict：text、question、final_answer、reference_answer、eligible、metadata。

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L51)

### `Echo.build_messages`

```python
Echo.build_messages(context, role, phase)
```

**功能 / Purpose：** 把模板、问题、可见参考答案和轨迹组装成 API 消息。 / Assemble templates and visible evidence into API messages.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `context` | `必填 / required` | 公开上下文文本或 ECHO 上下文字典 / public context |
| `role` | `必填 / required` | 消息角色，或 ECHO 分析者角色 / message or analyst role |
| `phase` | `必填 / required` | agent/step / attribution phase |

**输出 / Output：** list[dict]：通常为 system 和 user 消息；此函数不发送请求。 / Messages; no request is sent.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L62)

### `Echo.parse`

```python
Echo.parse(raw, phase, eligible)
```

**功能 / Purpose：** 解析并检查 ECHO 指定阶段的 JSON 分析结果。 / Parse and validate a phase-specific ECHO analysis.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `raw` | `必填 / required` | 模型原始文本，或 ModelResponse 的原始响应字典 / raw text or payload |
| `phase` | `必填 / required` | agent/step / attribution phase |
| `eligible` | `必填 / required` | 原始步骤到 actor 的映射 / eligible original actions |

**输出 / Output：** dict；JSON、候选或置信度不合法时报错。 / Analysis dictionary; malformed data raises.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L65)

### `Echo.aggregate`

```python
Echo.aggregate(outputs, eligible)
```

**功能 / Purpose：** 分别聚合 agent/step 阶段投票，再组合结果。 / Aggregate agent/step votes independently and combine them.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `outputs` | `必填 / required` | agent/step 分析列表字典 / phase analyses |
| `eligible` | `必填 / required` | 原始步骤到 actor 的映射 / eligible original actions |

**输出 / Output：** dict：ok、归因结果、投票和一致性信息。 / Consensus dictionary with attribution and consistency details.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L68)

### `Echo.predict`

```python
Echo.predict(case, ctx)
```

**功能 / Purpose：** 执行当前方法，使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run this method with public evidence and context calls/RNG.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** Prediction；可为有效归因或弃权。Method 本身只是接口约定。 / Prediction or abstention; Method is a protocol only.

[源码 / Source](../plugins/echo/src/easyattrib_echo/__init__.py#L72)

## easyattrib_echo.context.Turn

ECHO 合并后的轨迹轮次 / ECHO merged turn

### `Turn`

```python
Turn(step: 'int', name: 'str', role: 'str', content: 'str', source_steps: 'list[int]', attributable: 'bool') -> None
```

**功能 / Purpose：** 构造 ECHO 合并后的轨迹轮次 / ECHO merged turn。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `step` | `必填 / required` | step 阶段结果或原始步号 / step result or index |
| `name` | `必填 / required` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `role` | `必填 / required` | 消息角色，或 ECHO 分析者角色 / message or analyst role |
| `content` | `必填 / required` | 文本内容 / text content |
| `source_steps` | `必填 / required` | 合并前的原始步骤编号 / source step indices |
| `attributable` | `必填 / required` | 是否可作为归因候选 / candidate eligibility |

**输出 / Output：** Turn 实例 / instance.

字段保存在同名属性中；若定义 __post_init__，构造时自动调用。 / Fields use the same attribute names; a defined __post_init__ runs automatically after construction.

## Module functions

### `easyattrib.a2p_prompt.construct_a2p_prompt`

```python
easyattrib.a2p_prompt.construct_a2p_prompt(problem: str, numbered_conversation: str) -> str
```

**功能 / Purpose：** 构建上游 A2P 三阶段提示；参考答案由调用方法另外控制。 / Build the upstream three-phase A2P prompt; the caller controls answer visibility.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `problem` | `必填 / required` | 原任务问题 / task question |
| `numbered_conversation` | `必填 / required` | 完整编号轨迹 / full numbered trace |

**输出 / Output：** str。

[源码 / Source](../src/easyattrib/a2p_prompt.py#L14)

### `easyattrib.configuration.read_config`

```python
easyattrib.configuration.read_config(path)
```

**功能 / Purpose：** 从 UTF-8 JSON/YAML 读取对象。 / Read a UTF-8 JSON/YAML mapping.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |

**输出 / Output：** dict；非对象内容时报错。

[源码 / Source](../src/easyattrib/configuration.py#L14)

### `easyattrib.configuration.configure_method`

```python
easyattrib.configuration.configure_method(spec, *, base_dir)
```

**功能 / Purpose：** 加载内置或自定义方法，解析参数及 prompt 文件。 / Load a method and resolve parameters/prompt files.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `spec` | `必填 / required` | 内置方法名称或配置对象 / method name or configuration |
| `base_dir` | `必填 / required` | 字典配置或相对入口的路径基准 / path base |

**输出 / Output：** 实现 predict 的方法对象。 / Method instance.

[源码 / Source](../src/easyattrib/configuration.py#L40)

### `easyattrib.configuration.configure_experiment`

```python
easyattrib.configuration.configure_experiment(config, *, base_dir=None)
```

**功能 / Purpose：** 读取配置，校验、准备数据并创建实验；不执行模型方法。 / Read config, prepare data and construct an experiment without attribution calls.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `config` | `必填 / required` | JSON/YAML 路径或配置字典 / config path or dictionary |
| `base_dir` | `None` | 字典配置或相对入口的路径基准 / path base |

**输出 / Output：** ConfiguredExperiment：experiment、output 和恢复开关。

[源码 / Source](../src/easyattrib/configuration.py#L74)

### `easyattrib.configuration.run_config`

```python
easyattrib.configuration.run_config(config, *, base_dir=None)
```

**功能 / Purpose：** 配置后立即执行实验。 / Configure and execute an experiment.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `config` | `必填 / required` | JSON/YAML 路径或配置字典 / config path or dictionary |
| `base_dir` | `None` | 字典配置或相对入口的路径基准 / path base |

**输出 / Output：** Results；可能下载数据、调用模型并写运行目录。

[源码 / Source](../src/easyattrib/configuration.py#L193)

### `easyattrib.data_preparation._download`

```python
easyattrib.data_preparation._download(url, destination, expected)
```

**功能 / Purpose：** 校验已有缓存或下载到临时文件，哈希一致后原子替换。 / Verify cache or download atomically after checksum validation.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `url` | `必填 / required` | 固定公开下载地址 / pinned download URL |
| `destination` | `必填 / required` | 新文件或新目录；不覆盖 / new file/directory, no overwrite |
| `expected` | `必填 / required` | 预期 SHA-256 字符串 / expected checksum |

**输出 / Output：** None；写缓存文件，下载/校验失败抛异常。

[源码 / Source](../src/easyattrib/data_preparation.py#L29)

### `easyattrib.data_preparation._catalog`

```python
easyattrib.data_preparation._catalog()
```

**功能 / Purpose：** 读取包内固定 Who&When 文件清单。 / Read the packaged pinned Who&When catalog.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict：revision、files（相对路径到 SHA-256）。

[源码 / Source](../src/easyattrib/data_preparation.py#L56)

### `easyattrib.data_preparation._prepare_dataset`

```python
easyattrib.data_preparation._prepare_dataset(name, *, limit='full', subset=None, cache_dir=None)
```

**功能 / Purpose：** 下载/校验/缓存固定版本，选择恰好 limit 条有效样本或全量。 / Prepare pinned data and select exactly limit valid samples or all.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `必填 / required` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `limit` | `'full'` | full、正整数；None 兼容为全量 / sample count or full |
| `subset` | `None` | Who&When 子集名或 None / optional Who&When subset |
| `cache_dir` | `None` | 数据缓存目录 / data cache directory |

**输出 / Output：** Dataset；不足请求数量时报错；可下载数据但不调用模型。

[源码 / Source](../src/easyattrib/data_preparation.py#L60)

### `easyattrib.data_preparation.prepare_dataset`

```python
easyattrib.data_preparation.prepare_dataset(name, *, limit='full', subset=None, cache_dir=None, progress=True)
```

**功能 / Purpose：** 下载/校验/缓存固定版本，选择恰好 limit 条有效样本或全量。 / Prepare pinned data and select exactly limit valid samples or all.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `必填 / required` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `limit` | `'full'` | full、正整数；None 兼容为全量 / sample count or full |
| `subset` | `None` | Who&When 子集名或 None / optional Who&When subset |
| `cache_dir` | `None` | 数据缓存目录 / data cache directory |
| `progress` | `True` | bool 或 run 的状态回调；prepare_dataset 使用 bool / display or run callback |

**输出 / Output：** Dataset；不足请求数量时报错；可下载数据但不调用模型。

[源码 / Source](../src/easyattrib/data_preparation.py#L116)

### `easyattrib.datasets._json`

```python
easyattrib.datasets._json(value)
```

**功能 / Purpose：** 把对象转为稳定排序的 Unicode JSON。 / Serialize deterministic Unicode JSON.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** str。

[源码 / Source](../src/easyattrib/datasets.py#L18)

### `easyattrib.datasets._text`

```python
easyattrib.datasets._text(value)
```

**功能 / Purpose：** 保留字符串，其他对象转 JSON 文本。 / Keep strings or serialize other values to JSON.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** str。

[源码 / Source](../src/easyattrib/datasets.py#L22)

### `easyattrib.datasets._multimodal`

```python
easyattrib.datasets._multimodal(value)
```

**功能 / Purpose：** 递归检查显式图像、视频和音频输入。 / Detect explicit multimodal inputs recursively.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** bool。

[源码 / Source](../src/easyattrib/datasets.py#L26)

### `easyattrib.datasets._integer`

```python
easyattrib.datasets._integer(value)
```

**功能 / Purpose：** 检查非负十进制整数表示，拒绝 bool。 / Validate a nonnegative integer representation, excluding bool.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** int；无效值抛 ValueError。

[源码 / Source](../src/easyattrib/datasets.py#L34)

### `easyattrib.datasets._rows`

```python
easyattrib.datasets._rows(path)
```

**功能 / Purpose：** 迭代 JSON/JSONL/Parquet 中的原生行。 / Iterate native rows from JSON, JSONL or Parquet.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |

**输出 / Output：** iterator[dict]。

[源码 / Source](../src/easyattrib/datasets.py#L40)

### `easyattrib.datasets._flat`

```python
easyattrib.datasets._flat(row, id, source, step_mode)
```

**功能 / Purpose：** 转换一条扁平轨迹，隔离参考答案与归因标签。 / Convert one flat trace and separate attribution labels.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `row` | `必填 / required` | 一条原生数据记录 / native row |
| `id` | `必填 / required` | 唯一样本或事件 ID / unique sample/event ID |
| `source` | `必填 / required` | 原始文件位置或来源说明 / source identity |
| `step_mode` | `必填 / required` | source 或 ordinal / native-step or ordinal mapping |

**输出 / Output：** tuple[Case, Label]。

[源码 / Source](../src/easyattrib/datasets.py#L57)

### `easyattrib.datasets._finish`

```python
easyattrib.datasets._finish(name, cases, labels, provenance, anomalies, on_error, aliases=None)
```

**功能 / Purpose：** 处理异常清单并构造带版本哈希的数据集。 / Apply anomaly policy and construct a versioned dataset.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `必填 / required` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `cases` | `必填 / required` | Case 序列 / sequence of cases |
| `labels` | `必填 / required` | sample ID 到 Label 的映射；legacy 使用文件名到元组 / evaluation labels |
| `provenance` | `必填 / required` | 数据来源和筛选记录字典 / provenance |
| `anomalies` | `必填 / required` | 数据异常条目列表 / anomaly records |
| `on_error` | `必填 / required` | 底层加载兼容参数 raise/exclude；不是 YAML 字段 / loader policy |
| `aliases` | `None` | 显式 actor 别名字典 / actor alias mapping |

**输出 / Output：** Dataset 或 DatasetLoadError。

[源码 / Source](../src/easyattrib/datasets.py#L87)

### `easyattrib.datasets.load_whowhen`

```python
easyattrib.datasets.load_whowhen(path, *, on_error='raise')
```

**功能 / Purpose：** 读取用户已有的原生文件，保留标注语义和事件映射。 / Adapt existing native dataset files and preserve labels/event mapping.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `on_error` | `'raise'` | 底层加载兼容参数 raise/exclude；不是 YAML 字段 / loader policy |

**输出 / Output：** Dataset；不下载；数据问题抛 DatasetLoadError。底层 on_error 是兼容参数，不是 YAML 字段。

[源码 / Source](../src/easyattrib/datasets.py#L96)

### `easyattrib.datasets.load_tracertraj`

```python
easyattrib.datasets.load_tracertraj(path, *, on_error='raise', step_mode='source')
```

**功能 / Purpose：** 读取用户已有的原生文件，保留标注语义和事件映射。 / Adapt existing native dataset files and preserve labels/event mapping.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `on_error` | `'raise'` | 底层加载兼容参数 raise/exclude；不是 YAML 字段 / loader policy |
| `step_mode` | `'source'` | source 或 ordinal / native-step or ordinal mapping |

**输出 / Output：** Dataset；不下载；数据问题抛 DatasetLoadError。底层 on_error 是兼容参数，不是 YAML 字段。

[源码 / Source](../src/easyattrib/datasets.py#L101)

### `easyattrib.datasets._load_flat`

```python
easyattrib.datasets._load_flat(path, name, *, step_mode, on_error, source)
```

**功能 / Purpose：** 读取扁平文件/目录，ZIP 只读取测试成员。 / Load flat sources; archives select test members.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `name` | `必填 / required` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `step_mode` | `必填 / required` | source 或 ordinal / native-step or ordinal mapping |
| `on_error` | `必填 / required` | 底层加载兼容参数 raise/exclude；不是 YAML 字段 / loader policy |
| `source` | `必填 / required` | 原始文件位置或来源说明 / source identity |

**输出 / Output：** Dataset。

[源码 / Source](../src/easyattrib/datasets.py#L111)

### `easyattrib.datasets.load_traceelephant`

```python
easyattrib.datasets.load_traceelephant(path, *, on_error='raise')
```

**功能 / Purpose：** 读取用户已有的原生文件，保留标注语义和事件映射。 / Adapt existing native dataset files and preserve labels/event mapping.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `on_error` | `'raise'` | 底层加载兼容参数 raise/exclude；不是 YAML 字段 / loader policy |

**输出 / Output：** Dataset；不下载；数据问题抛 DatasetLoadError。底层 on_error 是兼容参数，不是 YAML 字段。

[源码 / Source](../src/easyattrib/datasets.py#L155)

### `easyattrib.datasets.demo_dataset`

```python
easyattrib.datasets.demo_dataset()
```

**功能 / Purpose：** 创建内置单条合成教学样本，不下载。 / Create the built-in single synthetic teaching sample.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** Dataset；不是研究 benchmark。

[源码 / Source](../src/easyattrib/datasets.py#L213)

### `easyattrib.development.load_method`

```python
easyattrib.development.load_method(entry, *, parameters=None, base_dir=None)
```

**功能 / Purpose：** 导入受信任的文件、包或模块工厂。 / Import a trusted file/package/module factory.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `entry` | `必填 / required` | module_or_path:factory；受信任代码 / trusted factory entry |
| `parameters` | `None` | 生成参数或方法参数字典 / parameter dictionary |
| `base_dir` | `None` | 字典配置或相对入口的路径基准 / path base |

**输出 / Output：** 方法实例；会执行导入代码，无沙箱。 / Method instance; executes trusted code.

[源码 / Source](../src/easyattrib/development.py#L16)

### `easyattrib.development.check_method`

```python
easyattrib.development.check_method(method)
```

**功能 / Purpose：** 检查名称、版本、predict 签名和可序列化配置。 / Check identity, predict signature and serializable configuration.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `method` | `必填 / required` | 内置名称或方法对象 / method name or object |

**输出 / Output：** dict：方法配置；违反契约时报错。

[源码 / Source](../src/easyattrib/development.py#L66)

### `easyattrib.development.validate_method`

```python
easyattrib.development.validate_method(method, cases=(), *, responses=None, task=None, seed=0, max_calls=1000)
```

**功能 / Purpose：** 使用用户提供的固定响应做静态和样例接口检查，不联网。 / Check contracts and samples with supplied responses, without an API client.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `method` | `必填 / required` | 内置名称或方法对象 / method name or object |
| `cases` | `()` | Case 序列 / sequence of cases |
| `responses` | `None` | 固定响应序列或 case ID 到响应列表，见函数 / scripted responses |
| `task` | `None` | SingleErrorTask，可省略 / optional task |
| `seed` | `0` | 整数随机种子 / integer local seed |
| `max_calls` | `1000` | 校验上下文的正整数调用上限 / validation call bound |

**输出 / Output：** ValidationReport；未提供 cases 时只做静态检查，不证明真实准确率。

[源码 / Source](../src/easyattrib/development.py#L117)

### `easyattrib.development.create_method_template`

```python
easyattrib.development.create_method_template(destination, *, name='my_method')
```

**功能 / Purpose：** 创建可运行的非 LLM 方法模板，不覆盖文件。 / Create a runnable non-LLM starter without overwriting.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `destination` | `必填 / required` | 新文件或新目录；不覆盖 / new file/directory, no overwrite |
| `name` | `'my_method'` | 名称；方法、数据集、actor 等由所在类型决定 / component name |

**输出 / Output：** Path：新 Python 文件。

[源码 / Source](../src/easyattrib/development.py#L149)

### `easyattrib.development._license_path`

```python
easyattrib.development._license_path(filename)
```

**功能 / Purpose：** 查找源码或安装元数据中的署名文件。 / Locate a source/installed license file.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `filename` | `必填 / required` | 文件名 / filename |

**输出 / Output：** Path；缺失时 FileNotFoundError。

[源码 / Source](../src/easyattrib/development.py#L181)

### `easyattrib.development.export_baseline`

```python
easyattrib.development.export_baseline(method, destination, *, name=None)
```

**功能 / Purpose：** 导出六个内置方法之一的源码、模板、设置和许可证。 / Export a shipped method with source, templates, settings and notices.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `method` | `必填 / required` | 内置名称或方法对象 / method name or object |
| `destination` | `必填 / required` | 新文件或新目录；不覆盖 / new file/directory, no overwrite |
| `name` | `None` | 名称；方法、数据集、actor 等由所在类型决定 / component name |

**输出 / Output：** Path：新包目录；拒绝覆盖或导出任意未知自定义类。

[源码 / Source](../src/easyattrib/development.py#L193)

### `easyattrib.experiment.implementation_identity`

```python
easyattrib.experiment.implementation_identity(obj)
```

**功能 / Purpose：** 计算类身份、继承源码及声明依赖的哈希与配置。 / Identify the class, inherited sources, declared dependencies and settings.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `obj` | `必填 / required` | 需要计算实现身份的组件对象 / component to identify |

**输出 / Output：** dict：class、name、version、files、configuration。

[源码 / Source](../src/easyattrib/experiment.py#L16)

### `easyattrib.legacy.score_whowhen_legacy`

```python
easyattrib.legacy.score_whowhen_legacy(prediction_text, labels)
```

**功能 / Purpose：** 保留历史 Who&When 子串评分，仅供审计。 / Reproduce historical substring scoring for audits only.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `prediction_text` | `必填 / required` | 历史控制台预测文本 / historical prediction text |
| `labels` | `必填 / required` | sample ID 到 Label 的映射；legacy 使用文件名到元组 / evaluation labels |

**输出 / Output：** dict：历史百分比指标和 warning；不是默认精确准确率。

[源码 / Source](../src/easyattrib/legacy.py#L10)

### `easyattrib.lifecycle.ledger_snapshot`

```python
easyattrib.lifecycle.ledger_snapshot(path)
```

**功能 / Purpose：** 只读账本，忽略尚未完整写入的最后一行。 / Read a ledger without modifying an incomplete final line.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |

**输出 / Output：** tuple[list[dict], bool]：(完整记录, 是否有不完整尾行)。

[源码 / Source](../src/easyattrib/lifecycle.py#L9)

### `easyattrib.lifecycle.status`

```python
easyattrib.lifecycle.status(output)
```

**功能 / Purpose：** 根据运行锁和账本计算进度，不调用模型。 / Compute progress from run locks and ledgers without model calls.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `必填 / required` | 运行目录或报告路径，见功能说明 / run/report destination |

**输出 / Output：** dict：state、样本和调用计数、progress_percent、partial_record、last_updated。

[源码 / Source](../src/easyattrib/lifecycle.py#L23)

### `easyattrib.lifecycle.method_recipe`

```python
easyattrib.lifecycle.method_recipe(method)
```

**功能 / Purpose：** 保存可重建方法的声明式入口。 / Describe how to reconstruct a method.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `method` | `必填 / required` | 内置名称或方法对象 / method name or object |

**输出 / Output：** dict 或 None；任意自定义对象可能无法自动重建。

[源码 / Source](../src/easyattrib/lifecycle.py#L64)

### `easyattrib.lifecycle.saved_dataset`

```python
easyattrib.lifecycle.saved_dataset(output)
```

**功能 / Purpose：** 验证保存的输入/标签哈希并重建数据集，不下载。 / Verify and restore dataset snapshots without downloads.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `必填 / required` | 运行目录或报告路径，见功能说明 / run/report destination |

**输出 / Output：** Dataset。

[源码 / Source](../src/easyattrib/lifecycle.py#L74)

### `easyattrib.lifecycle.restore`

```python
easyattrib.lifecycle.restore(output, *, method=None, model=None)
```

**功能 / Purpose：** 从保存设置重建实验；仅在恢复时加载自定义代码。 / Reconstruct a saved experiment and load required trusted custom code.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `必填 / required` | 运行目录或报告路径，见功能说明 / run/report destination |
| `method` | `None` | 内置名称或方法对象 / method name or object |
| `model` | `None` | 模型对象或服务模型 ID，见所属类 / transport or model ID |

**输出 / Output：** Experiment；缺少可重建组件时要求显式提供 method/model。

[源码 / Source](../src/easyattrib/lifecycle.py#L89)

### `easyattrib.method_support.fill_template`

```python
easyattrib.method_support.fill_template(template, values)
```

**功能 / Purpose：** 一次性替换双花括号变量；缺失变量报错。 / Substitute double-brace variables once; missing values raise.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `template` | `必填 / required` | 双花括号模板文本 / double-brace template |
| `values` | `必填 / required` | 模板变量或记录字段字典 / template values or saved fields |

**输出 / Output：** str。

[源码 / Source](../src/easyattrib/method_support.py#L10)

### `easyattrib.methods.render`

```python
easyattrib.methods.render(case, start=0, end=None, numbered=True)
```

**功能 / Purpose：** 渲染选定事件区间，编号可选。 / Render a selected event interval with optional numbering.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `start` | `0` | 区间开始（含），从 0 开始 / inclusive start |
| `end` | `None` | 区间结束（不含），None 表示末尾 / exclusive end |
| `numbered` | `True` | 是否显示序号 / numbering toggle |

**输出 / Output：** str。

[源码 / Source](../src/easyattrib/methods.py#L10)

### `easyattrib.methods.parse_attribution`

```python
easyattrib.methods.parse_attribution(text, case)
```

**功能 / Purpose：** 解析正式归因字段并将序号映射为原始 ID。 / Parse attribution and map ordinal steps to native IDs.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `text` | `必填 / required` | 模型输出或文本内容 / text |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |

**输出 / Output：** Prediction 或 ParseError。

[源码 / Source](../src/easyattrib/methods.py#L16)

### `easyattrib.methods.messages`

```python
easyattrib.methods.messages(system, prompt)
```

**功能 / Purpose：** 组装 system 与 user 两条消息。 / Assemble system and user messages.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `system` | `必填 / required` | system 提示文本 / system text |
| `prompt` | `必填 / required` | user 提示文本 / user text |

**输出 / Output：** list[dict[str,str]]。

[源码 / Source](../src/easyattrib/methods.py#L28)

### `easyattrib.methods.get_method`

```python
easyattrib.methods.get_method(name, **parameters)
```

**功能 / Purpose：** 按名称创建六个内置方法之一。 / Construct a shipped method by name.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `必填 / required` | 名称；方法、数据集、actor 等由所在类型决定 / component name |
| `parameters` | `可变参数 / variadic` | 生成参数或方法参数字典 / parameter dictionary |

**输出 / Output：** 方法对象；未知名字 ValueError。 / Method instance.

[源码 / Source](../src/easyattrib/methods.py#L213)

### `easyattrib.options.option`

```python
easyattrib.options.option(description, *, default=None, choices=None, required=False)
```

**功能 / Purpose：** 创建字段参考元数据。 / Create configuration-reference metadata.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `description` | `必填 / required` | 字段说明 / field description |
| `default` | `None` | 默认值 / default value |
| `choices` | `None` | 允许值或 None / choices |
| `required` | `False` | 是否必填 / required flag |

**输出 / Output：** dict：description、default、choices、required。

[源码 / Source](../src/easyattrib/options.py#L9)

### `easyattrib.options.list_options`

```python
easyattrib.options.list_options(section=None, *, method=None, display=True)
```

**功能 / Purpose：** 列出配置字段、默认值和方法专属参数，不读取密钥或数据。 / List config fields/defaults and method options without credentials or data.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `section` | `None` | experiment_config/dataset/method/model/task/experiment 或 None / options section |
| `method` | `None` | 内置名称或方法对象 / method name or object |
| `display` | `True` | 是否打印；仍返回结构化值 / print toggle |

**输出 / Output：** dict；display=True 时另打印英文表格。

[源码 / Source](../src/easyattrib/options.py#L14)

### `easyattrib.presentation.line`

```python
easyattrib.presentation.line(label, value)
```

**功能 / Purpose：** 输出英文摘要或显式请求的品牌横幅；不改变实验算法。 / Print English summaries or the explicitly requested banner.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `label` | `必填 / required` | 终端字段名称 / display label |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** None；终端输出。 / Terminal output.

[源码 / Source](../src/easyattrib/presentation.py#L8)

### `easyattrib.presentation.show_status`

```python
easyattrib.presentation.show_status(state)
```

**功能 / Purpose：** 输出英文摘要或显式请求的品牌横幅；不改变实验算法。 / Print English summaries or the explicitly requested banner.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `state` | `必填 / required` | status 返回的字典 / state dictionary |

**输出 / Output：** None；终端输出。 / Terminal output.

[源码 / Source](../src/easyattrib/presentation.py#L12)

### `easyattrib.presentation.show_result`

```python
easyattrib.presentation.show_result(result, state, report)
```

**功能 / Purpose：** 输出英文摘要或显式请求的品牌横幅；不改变实验算法。 / Print English summaries or the explicitly requested banner.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `result` | `必填 / required` | Results 对象 / result object |
| `state` | `必填 / required` | status 返回的字典 / state dictionary |
| `report` | `必填 / required` | 报告文件路径 / report path |

**输出 / Output：** None；终端输出。 / Terminal output.

[源码 / Source](../src/easyattrib/presentation.py#L37)

### `easyattrib.presentation.banner`

```python
easyattrib.presentation.banner()
```

**功能 / Purpose：** 输出英文摘要或显式请求的品牌横幅；不改变实验算法。 / Print English summaries or the explicitly requested banner.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** None；终端输出。 / Terminal output.

[源码 / Source](../src/easyattrib/presentation.py#L54)

### `easyattrib.results.compare`

```python
easyattrib.results.compare(results, output=None)
```

**功能 / Purpose：** 仅比较相同 protocol_id 的实验；可导出表格。 / Compare runs with identical protocols and optionally export.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `results` | `必填 / required` | Results 对象或运行目录序列 / result objects or run paths |
| `output` | `None` | 运行目录或报告路径，见功能说明 / run/report destination |

**输出 / Output：** list[dict]；不同条件报 ValueError。

[源码 / Source](../src/easyattrib/results.py#L103)

### `easyattrib.results.export`

```python
easyattrib.results.export(rows, path)
```

**功能 / Purpose：** 按扩展名导出非空指标行。 / Export nonempty rows according to extension.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `rows` | `必填 / required` | 预测记录或指标行序列 / prediction or metric rows |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |

**输出 / Output：** None；写 CSV/Markdown，其他扩展名报错。

[源码 / Source](../src/easyattrib/results.py#L113)

### `easyattrib.storage.plain`

```python
easyattrib.storage.plain(value)
```

**功能 / Purpose：** dataclass 转字典，其他值原样返回。 / Convert a dataclass to a dictionary; keep other values.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** dict 或原值。 / Dictionary or original value.

[源码 / Source](../src/easyattrib/storage.py#L10)

### `easyattrib.storage.dumps`

```python
easyattrib.storage.dumps(value)
```

**功能 / Purpose：** 序列化稳定 JSON，拒绝 NaN/Infinity。 / Serialize stable JSON and reject nonfinite floats.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** str。

[源码 / Source](../src/easyattrib/storage.py#L14)

### `easyattrib.storage.digest`

```python
easyattrib.storage.digest(value)
```

**功能 / Purpose：** 计算规范化对象或文件字节的 SHA-256。 / Hash canonical objects or file bytes with SHA-256.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** str：64 位十六进制摘要。 / 64-character hexadecimal digest.

[源码 / Source](../src/easyattrib/storage.py#L18)

### `easyattrib.storage.file_hash`

```python
easyattrib.storage.file_hash(path)
```

**功能 / Purpose：** 计算规范化对象或文件字节的 SHA-256。 / Hash canonical objects or file bytes with SHA-256.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |

**输出 / Output：** str：64 位十六进制摘要。 / 64-character hexadecimal digest.

[源码 / Source](../src/easyattrib/storage.py#L22)

### `easyattrib.storage.atomic_json`

```python
easyattrib.storage.atomic_json(path, value)
```

**功能 / Purpose：** 先写临时文件并同步，再替换目标 JSON。 / Write/fsync a temporary JSON file and replace the target.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** None；创建父目录和文件。

[源码 / Source](../src/easyattrib/storage.py#L30)

### `easyattrib.storage.append_jsonl`

```python
easyattrib.storage.append_jsonl(path, value)
```

**功能 / Purpose：** 追加一条 JSONL 并刷新到磁盘。 / Append and fsync one JSONL record.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `value` | `必填 / required` | 待转换、序列化或脱敏的值 / value |

**输出 / Output：** None；父目录须存在。

[源码 / Source](../src/easyattrib/storage.py#L41)

### `easyattrib.storage.read_jsonl`

```python
easyattrib.storage.read_jsonl(path, repair=False)
```

**功能 / Purpose：** 读取账本；repair=True 可保存并移除坏尾行，不忽略中间损坏。 / Read records; optional repair preserves/truncates only a bad tail.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `repair` | `False` | 是否允许修复坏尾行 / repair bad final record |

**输出 / Output：** list[dict]；修复时可能写 .interrupted 文件。

[源码 / Source](../src/easyattrib/storage.py#L48)

### `easyattrib.storage.run_lock`

```python
easyattrib.storage.run_lock(directory)
```

**功能 / Purpose：** 取得操作系统非阻塞运行锁，退出时释放。 / Acquire an OS nonblocking writer lock and release it on exit.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `directory` | `必填 / required` | 目录路径 / directory path |

**输出 / Output：** context manager；with 内无业务返回值；冲突时 RuntimeError。

### `easyattrib.user_api.status`

```python
easyattrib.user_api.status(root='runs', *, run=None, display=True)
```

**功能 / Purpose：** 显示一个或多个保存实验的状态。 / Show one or more saved experiments.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `root` | `'runs'` | 运行目录的父目录，或一个完整运行目录 / run root |
| `run` | `None` | 运行目录名；可为 None / run name |
| `display` | `True` | 是否打印；仍返回结构化值 / print toggle |

**输出 / Output：** list[dict]；display=False 禁止打印，仍返回状态。

[源码 / Source](../src/easyattrib/user_api.py#L7)

### `easyattrib.user_api.resume`

```python
easyattrib.user_api.resume(run=None, *, root='runs', retry_failed=False, replay_uncertain=False, progress=True)
```

**功能 / Purpose：** 按 root/run 打开并恢复已保存实验。 / Open and resume a saved root/run experiment.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `run` | `None` | 运行目录名；可为 None / run name |
| `root` | `'runs'` | 运行目录的父目录，或一个完整运行目录 / run root |
| `retry_failed` | `False` | 是否重处理失败样本 / reprocess failed samples |
| `replay_uncertain` | `False` | 是否明确允许重发未知结果请求 / explicitly allow uncertain replay |
| `progress` | `True` | bool 或 run 的状态回调；prepare_dataset 使用 bool / display or run callback |

**输出 / Output：** Results；可能发送未完成部分的 API 请求。

[源码 / Source](../src/easyattrib/user_api.py#L18)

### `easyattrib.user_api.export_prompts`

```python
easyattrib.user_api.export_prompts(method, directory)
```

**功能 / Purpose：** 导出全部有效槽，包括完整 user 模板，不覆盖目标目录。 / Export every effective slot, including full user templates.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `method` | `必填 / required` | 内置名称或方法对象 / method name or object |
| `directory` | `必填 / required` | 目录路径 / directory path |

**输出 / Output：** dict[str,str]：槽到绝对文件路径。

[源码 / Source](../src/easyattrib/user_api.py#L25)

### `easyattrib.user_api.create_project`

```python
easyattrib.user_api.create_project(directory)
```

**功能 / Purpose：** 在不存在的目录生成用户脚本、配置和完整 prompt。 / Generate scripts, configs and complete prompts in a new directory.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `directory` | `必填 / required` | 目录路径 / directory path |

**输出 / Output：** Path：项目目录；不安装依赖，不运行实验。

[源码 / Source](../src/easyattrib/user_api.py#L40)

### `easyattrib_echo.consensus.parse_analysis`

```python
easyattrib_echo.consensus.parse_analysis(raw, phase, eligible)
```

**功能 / Purpose：** 解析 ECHO JSON，检查阶段候选、类型和有限置信度。 / Parse ECHO JSON and validate phase candidates/type/confidence.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `raw` | `必填 / required` | 模型原始文本，或 ModelResponse 的原始响应字典 / raw text or payload |
| `phase` | `必填 / required` | agent/step / attribution phase |
| `eligible` | `必填 / required` | 原始步骤到 actor 的映射 / eligible original actions |

**输出 / Output：** dict：规范化分析结果；非法输出报错。

[源码 / Source](../plugins/echo/src/easyattrib_echo/consensus.py#L10)

### `easyattrib_echo.consensus.aggregate_phase`

```python
easyattrib_echo.consensus.aggregate_phase(analyses, phase, threshold=0.3)
```

**功能 / Purpose：** 按阈值筛选，再按结论类型和候选置信度投票。 / Filter by threshold and vote over conclusion types/candidates.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `analyses` | `必填 / required` | 解析后的分析结果列表 / parsed analyses |
| `phase` | `必填 / required` | agent/step / attribution phase |
| `threshold` | `0.3` | 0 到 1 的置信度阈值 / confidence threshold |

**输出 / Output：** dict：ok、selected、scores、type_votes 等；无共识时 ok=False。

[源码 / Source](../plugins/echo/src/easyattrib_echo/consensus.py#L44)

### `easyattrib_echo.consensus.combine`

```python
easyattrib_echo.consensus.combine(agent, step, eligible)
```

**功能 / Purpose：** 组合独立 agent/step 结果，保留分歧，不静默修复不一致。 / Combine phases and retain disagreements without silent repair.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `agent` | `必填 / required` | agent 阶段的共识结果 / agent consensus |
| `step` | `必填 / required` | step 阶段结果或原始步号 / step result or index |
| `eligible` | `必填 / required` | 原始步骤到 actor 的映射 / eligible original actions |

**输出 / Output：** dict：最终候选、步骤、理由、一致性和 review 标志。

[源码 / Source](../plugins/echo/src/easyattrib_echo/consensus.py#L78)

### `easyattrib_echo.context.extract`

```python
easyattrib_echo.context.extract(content, kind, context_type=None)
```

**功能 / Purpose：** 按论文模式提取 decision/summary/milestone 并应用字数限制。 / Extract a hierarchical summary with paper-defined word limits.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `content` | `必填 / required` | 文本内容 / text content |
| `kind` | `必填 / required` | decision/summary/milestone / extraction kind |
| `context_type` | `None` | 提取模式类别，None 使用默认 / extraction context |

**输出 / Output：** str。

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L37)

### `easyattrib_echo.context.preprocess`

```python
easyattrib_echo.context.preprocess(history)
```

**功能 / Purpose：** 将终端输出附到前一个可归因事件，并保留原始步骤映射。 / Attach tool output to the preceding action and retain source mapping.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `history` | `必填 / required` | 具有 content/name/role/get_agent_name 的消息序列 / adapted message sequence |

**输出 / Output：** list[Turn]。

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L66)

### `easyattrib_echo.context.hierarchical_view`

```python
easyattrib_echo.context.hierarchical_view(turns, target)
```

**功能 / Purpose：** 按目标位置距离选择 L1/L2/L3/L4 证据层级。 / Select evidence levels by distance from the target turn.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `turns` | `必填 / required` | Turn 列表 / merged turns |
| `target` | `必填 / required` | 合并轮次中的位置 / merged turn position |

**输出 / Output：** list[dict]；target 越界时 IndexError。

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L86)

### `easyattrib_echo.context.format_view`

```python
easyattrib_echo.context.format_view(turns, target)
```

**功能 / Purpose：** 将分层视图转成带原始步骤编号的文本。 / Render hierarchy with original step indices.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `turns` | `必填 / required` | Turn 列表 / merged turns |
| `target` | `必填 / required` | 合并轮次中的位置 / merged turn position |

**输出 / Output：** str。

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L100)

### `easyattrib_echo.context.prepare_context`

```python
easyattrib_echo.context.prepare_context(sample, mode='appendix', with_reference=False)
```

**功能 / Purpose：** 组装 expanded 或 appendix 上下文，保留候选与参考答案条件。 / Build expanded/appendix evidence and eligible actions.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `sample` | `必填 / required` | ECHO 适配对象，含 history/question/total_steps/ground_truth_answer / adapted sample |
| `mode` | `'appendix'` | expanded/appendix / context mode |
| `with_reference` | `False` | 是否包含任务答案 / task-answer inclusion |

**输出 / Output：** dict：text、question、final_answer、reference_answer、eligible、metadata。

[源码 / Source](../plugins/echo/src/easyattrib_echo/context.py#L107)

### `easyattrib_echo.normalization.normalize_agent_name`

```python
easyattrib_echo.normalization.normalize_agent_name(name)
```

**功能 / Purpose：** 按 ECHO 规则规范化 agent 名称。 / Normalize an agent name for ECHO matching.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `name` | `必填 / required` | 名称；方法、数据集、actor 等由所在类型决定 / component name |

**输出 / Output：** str。

[源码 / Source](../plugins/echo/src/easyattrib_echo/normalization.py#L1)

### `easyattrib_echo.prompts.analyst_panel`

```python
easyattrib_echo.prompts.analyst_panel(sample_id, seed=20261011, *, roles=None, temperatures=(0.3, 0.6, 0.9))
```

**功能 / Purpose：** 按样本和 seed 选取不重复角色，并与 temperatures 配对。 / Select a seeded role panel and pair roles with temperatures.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `sample_id` | `必填 / required` | 样本 ID / sample ID |
| `seed` | `20261011` | 整数随机种子 / integer local seed |
| `roles` | `None` | 已知且不重复的 ECHO 角色列表 / distinct known roles |
| `temperatures` | `(0.3, 0.6, 0.9)` | 每位分析者温度，数量决定 panel 大小 / analyst temperatures |

**输出 / Output：** list[dict]：role、temperature。

[源码 / Source](../plugins/echo/src/easyattrib_echo/prompts.py#L21)

### `easyattrib_echo.prompts._default_messages`

```python
easyattrib_echo.prompts._default_messages(context, role, phase)
```

**功能 / Purpose：** 组装 ECHO 阶段消息；messages_for 接受模板覆盖。 / Build phase messages; messages_for accepts template overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `context` | `必填 / required` | 公开上下文文本或 ECHO 上下文字典 / public context |
| `role` | `必填 / required` | 消息角色，或 ECHO 分析者角色 / message or analyst role |
| `phase` | `必填 / required` | agent/step / attribution phase |

**输出 / Output：** list[dict]：system/user；不发送请求。

[源码 / Source](../plugins/echo/src/easyattrib_echo/prompts.py#L29)

### `easyattrib_echo.prompts.default_templates`

```python
easyattrib_echo.prompts.default_templates()
```

**功能 / Purpose：** 提取可编辑的 ECHO 阶段、用户和角色模板。 / Expose editable ECHO phase/user/role templates.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict[str,str]。

[源码 / Source](../plugins/echo/src/easyattrib_echo/prompts.py#L55)

### `easyattrib_echo.prompts.messages_for`

```python
easyattrib_echo.prompts.messages_for(context, role, phase, templates=None)
```

**功能 / Purpose：** 组装 ECHO 阶段消息；messages_for 接受模板覆盖。 / Build phase messages; messages_for accepts template overrides.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `context` | `必填 / required` | 公开上下文文本或 ECHO 上下文字典 / public context |
| `role` | `必填 / required` | 消息角色，或 ECHO 分析者角色 / message or analyst role |
| `phase` | `必填 / required` | agent/step / attribution phase |
| `templates` | `None` | 可选的完整模板映射 / optional template mapping |

**输出 / Output：** list[dict]：system/user；不发送请求。

[源码 / Source](../plugins/echo/src/easyattrib_echo/prompts.py#L68)

## Configuration

以下字段由 list_options() 同步生成。必填字段没有通用默认值。model 可为私有 backbone 文件路径。
These fields come from list_options(). Required fields have no universal default. model may reference a private backbone file.
密钥只放私有文件或环境变量。不要分享私有 backbone。绝对路径直接使用，相对路径按实验配置目录解析。
Keep keys in private files/environment variables. Do not share the private backbone. Paths inside config are relative to the experiment config directory.
没有用户层级分类。task.profile 和 dataset.on_error 已删除；task.step_tolerance 保留。
There are no user tiers. task.profile and dataset.on_error were removed; task.step_tolerance remains.

### experiment_config

| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |
| --- | --- | --- | --- |
| `dataset` | `required / 必填` | None | Dataset configuration. |
| `method` | `required / 必填` | None | Built-in name or method configuration. |
| `model` | `None` | None | Model configuration or backbone file path; required for model methods. |
| `task` | `{}` | None | Optional evaluation settings. |
| `experiment` | `{}` | None | Optional execution settings. |
| `output` | `required / 必填` | None | Run directory, relative to the experiment config. |
| `resume` | `False` | [False, True, 'auto'] | For run_config; run() arguments take precedence. |
| `retry_failed` | `False` | None | Reprocess recorded failed samples. |
| `replay_uncertain` | `False` | None | Explicitly permit resending uncertain requests. |

### dataset

| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |
| --- | --- | --- | --- |
| `name` | `required / 必填` | ['whowhen', 'tracertraj', 'traceelephant'] | Built-in dataset. |
| `limit` | `'full'` | None | full or a positive integer; exceeding the valid count raises an error. |
| `path` | `None` | None | Optional local data path; omission enables automatic preparation. |
| `cache_dir` | `'~/.cache/easyattrib/datasets'` | None | Automatic download cache. |
| `subset` | `None` | ['Algorithm-Generated', 'Hand-Crafted'] | Automatic Who&When subset only. |
| `sample_ids` | `None` | None | Nonempty ID list; cannot accompany numeric limit. |

### method

| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |
| --- | --- | --- | --- |
| `name` | `None` | ['random', 'all_at_once', 'step_by_step', 'binary_search', 'a2p', 'echo'] | Select name or entry, not both. |
| `entry` | `None` | None | Trusted module_or_path:factory. |
| `parameters` | `{}` | None | Method-specific settings; pass method= to inspect. |
| `prompts` | `{}` | None | Inline prompt slot overrides. |
| `prompt_files` | `{}` | None | Slot-to-file mapping, relative to experiment config. |
| `variant` | `None` | None | Optional display label retained for compatibility; not required for edits. |

### model

| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |
| --- | --- | --- | --- |
| `backend` | `required / 必填` | ['openai-compatible', 'mock'] | mock accepts no additional settings. |
| `model` | `required / 必填` | None | Provider-defined model ID; consult the service model list. |
| `base_url` | `required / 必填` | None | Service URL; /chat/completions is appended. |
| `api_key_env` | `'EASYATTRIB_API_KEY'` | None | Credential environment variable; takes precedence over api_key. |
| `parameters` | `None` | None | Provider-native fields. Default output limit: 20000 unless explicitly overridden. |
| `timeout` | `120` | None | Positive request timeout in seconds. |
| `thinking` | `'auto'` | ['auto', 'enabled', 'disabled'] | auto sends no extra switch. Explicit mapping currently supports DeepSeek. |
| `provider` | `'auto'` | ['auto', 'deepseek'] | auto recognizes the official DeepSeek host; explicit deepseek supports compatible proxies. |
| `api_key` | `None` | None | Private local credential; never written into run records. |
| `credential_file` | `None` | None | Internal saved credential-file reference; normally assigned by configuration loading. |

### task

| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |
| --- | --- | --- | --- |
| `reveal_answer` | `False` | [False, True] | Whether the method sees the original task reference answer; never attribution labels. |
| `step_tolerance` | `0` | None | Additional nonnegative +/-k metric. Built-in +/-1/3/5 do not require this field. |

### experiment

| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |
| --- | --- | --- | --- |
| `seed` | `0` | None | Integer seed for local random choices. |
| `repeats` | `1` | None | Positive number of independent repeats. |
| `retries` | `2` | None | Nonnegative retry count for known retryable failures. |

## Research sources

默认 baseline 保留各自算法。用户修改 prompt 后属于变体，不计为新增正式 baseline。
Default baselines retain their own algorithms. Prompt edits create variants, not additional published baselines.
- Who&When: [paper](https://arxiv.org/abs/2505.00212), [pinned API source](https://github.com/ag2ai/Agents_Failure_Attribution/blob/1bcbbd96ba563400cededae6189833b8ea59dcae/Automated_FA/Lib/utils.py). Reference visibility, public context, native IDs, local RNG and strict structured parsing are explicit toolkit adaptations.
- A2P: [paper](https://arxiv.org/abs/2509.10401), [prompt source](https://github.com/ResearAI/A2P/blob/7953d780c85054721a7b4bf246bcf60a16bb28af/Automated_FA/Lib/utils.py). Full numbered trace; no common compressor.
- ECHO: [paper and appendices](https://arxiv.org/html/2510.04886v2). Project reconstruction, not an official author implementation. Expanded contexts are the default; appendix mode is an explicit alternate packaging. Role temperatures, phase instructions and top-1 projection are recorded reconstruction choices.
- Who&When data: [publisher](https://huggingface.co/datasets/Kevin355/Who_and_When), pinned revision 59b9fcba1aaed7bbf206b5f4d3c68b8face2f49c; catalog has 184 records.
- TracerTraj: [release](https://github.com/bingreeky/AgenTracer/releases/tag/data-v1.0.0), 790 test samples. Expanded release, not the original paper dataset. Raw data is not redistributed.
- TraceElephant: [publisher](https://huggingface.co/datasets/TraceElephant/TraceElephant). Text-only scope; explicit multimodal inputs are excluded and recorded. The verified pinned archive yields 147 text cases and 73 exclusions; it is not full multimodal evaluation.
- [Third-party notices](../THIRD_PARTY_NOTICES.txt) and [ECHO attribution](../plugins/echo/NOTICE.txt).

输入、原始响应、预测和指标保存在各自运行目录中。方法不能读取评测标签。离线验证不证明真实模型效果。
Inputs, calls, predictions and metrics are saved separately. Methods must not read labels. Offline checks do not establish model quality.
