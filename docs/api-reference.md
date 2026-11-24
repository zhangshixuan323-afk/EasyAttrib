# EasyAttrib API 参考 / API reference

Version 0.2.5. Public Python APIs for running experiments, analyzing results and adding custom components.

[Python guide](user-guide.python.en.md) · [CLI guide](user-guide.cli.en.md) · [Custom components](customization-reference.md)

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

- [easyattrib.development.ValidationReport](#easyattribdevelopmentvalidationreport)
- [easyattrib.experiment.Experiment](#easyattribexperimentexperiment)
- [easyattrib.method_support.EditableMethod](#easyattribmethod_supporteditablemethod)
- [easyattrib.models.OpenAICompatibleModel](#easyattribmodelsopenaicompatiblemodel)
- [easyattrib.models.MockModel](#easyattribmodelsmockmodel)
- [easyattrib.results.Results](#easyattribresultsresults)
- [easyattrib.schema.Event](#easyattribschemaevent)
- [easyattrib.schema.Case](#easyattribschemacase)
- [easyattrib.schema.Label](#easyattribschemalabel)
- [easyattrib.schema.Prediction](#easyattribschemaprediction)
- [easyattrib.schema.Method](#easyattribschemamethod)
- [easyattrib.schema.Dataset](#easyattribschemadataset)
- [easyattrib.task.SingleErrorTask](#easyattribtasksingleerrortask)

[模块级函数 / Module functions](#module-functions)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/development.py#L95)

## easyattrib.experiment.Experiment

实验组装、执行、状态和恢复 / Experiment execution and recovery

### `Experiment`

```python
Experiment(dataset: 'Dataset', method: 'str | Method' = 'random', model: 'Model | None' = None, *, task: 'SingleErrorTask | None' = None, seed: 'int' = 0, repeats: 'int' = 1, retries: 'int' = 2) -> 'None'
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
Experiment.from_config(config: 'str | Path | dict[str, Any]', *, base_dir: 'str | Path | None' = None) -> 'Experiment'
```

**功能 / Purpose：** 读取 JSON/YAML 或字典，校验并准备数据；不调用归因模型。 / Load configuration, validate and prepare data; no attribution model call.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `config` | `必填 / required` | JSON/YAML 路径或配置字典 / config path or dictionary |
| `base_dir` | `None` | 字典配置或相对入口的路径基准 / path base |

**输出 / Output：** Experiment；已绑定 output。 / Experiment with output bound.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/experiment.py#L110)

### `Experiment.open`

```python
Experiment.open(output: 'str | Path') -> 'Experiment'
```

**功能 / Purpose：** 打开已有 run.json，不加载方法代码或调用模型。 / Open saved metadata without loading method code or calling a model.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `必填 / required` | 运行目录或报告路径，见功能说明 / run/report destination |

**输出 / Output：** Experiment；元数据句柄，resume 时重建组件。 / Metadata handle; resume reconstructs components.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/experiment.py#L119)

### `Experiment.status`

```python
Experiment.status(*, display: 'bool' = True) -> 'dict[str, Any]'
```

**功能 / Purpose：** 读取当前进度，按 display 决定是否输出。 / Read progress and optionally print it.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `display` | `True` | 是否打印；仍返回结构化值 / print toggle |

**输出 / Output：** dict：state、样本计数、progress_percent、响应计数、partial_record、last_updated；未启动时只有 state/output。 / State dictionary; not_started has only state/output.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/experiment.py#L132)

### `Experiment.resume`

```python
Experiment.resume(*, retry_failed: 'bool | None' = None, replay_uncertain: 'bool | None' = None, progress: 'bool | Callable[[dict[str, Any]], None]' = True, method: 'Method | None' = None, model: 'Model | None' = None) -> 'Results'
```

**功能 / Purpose：** 执行或恢复实验，验证指纹，保存逐样本结果、模型账本与报告；可能调用 API。 / Execute or resume, verify fingerprints and save predictions, calls and reports; may call APIs.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `retry_failed` | `None` | None 继承配置；是否重处理失败样本 / None inherits config; retry failed samples |
| `replay_uncertain` | `None` | 是否明确允许重发未知结果请求；Experiment 中 None 继承配置 / allow uncertain replay; None inherits config on Experiment |
| `progress` | `True` | bool 或 run 的状态回调；prepare_dataset 使用 bool / display or run callback |
| `method` | `None` | 内置名称或方法对象 / method name or object |
| `model` | `None` | 模型对象或服务模型 ID，见所属类 / transport or model ID |

**输出 / Output：** Results。错误配置、冲突写入或不兼容恢复会抛异常；样本错误写入记录。 / Results; setup conflicts raise; sample errors are recorded. Ctrl+C 时抛 SystemExit(130)，停止程序且不显示调用栈；保留断点。 / Ctrl+C raises SystemExit(130), stopping the program without a traceback and retaining checkpoints.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/experiment.py#L146)

### `Experiment.run`

```python
Experiment.run(output: 'str | Path | None' = None, *, resume: "bool | Literal['auto'] | None" = None, retry_failed: 'bool | None' = None, replay_uncertain: 'bool | None' = None, progress: 'bool | Callable[[dict[str, Any]], None]' = True) -> 'Results'
```

**功能 / Purpose：** 执行或恢复实验，验证指纹，保存逐样本结果、模型账本与报告；可能调用 API。 / Execute or resume, verify fingerprints and save predictions, calls and reports; may call APIs.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `output` | `None` | 运行目录或报告路径，见功能说明 / run/report destination |
| `resume` | `None` | None 继承配置，否则 bool 或 auto / None inherits config; otherwise bool or auto |
| `retry_failed` | `None` | None 继承配置；是否重处理失败样本 / None inherits config; retry failed samples |
| `replay_uncertain` | `None` | 是否明确允许重发未知结果请求；Experiment 中 None 继承配置 / allow uncertain replay; None inherits config on Experiment |
| `progress` | `True` | bool 或 run 的状态回调；prepare_dataset 使用 bool / display or run callback |

**输出 / Output：** Results。错误配置、冲突写入或不兼容恢复会抛异常；样本错误写入记录。 / Results; setup conflicts raise; sample errors are recorded. Ctrl+C 时抛 SystemExit(130)，停止程序且不显示调用栈；保留断点。 / Ctrl+C raises SystemExit(130), stopping the program without a traceback and retaining checkpoints.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/experiment.py#L208)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/method_support.py#L27)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/method_support.py#L31)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/method_support.py#L35)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/method_support.py#L55)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/method_support.py#L59)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/method_support.py#L63)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/method_support.py#L78)

## easyattrib.models.OpenAICompatibleModel

兼容 Chat Completions 的远程服务 / Compatible remote transport

### `OpenAICompatibleModel`

```python
OpenAICompatibleModel(*, model, base_url, api_key_env='EASYATTRIB_API_KEY', parameters=None, timeout=120, thinking='auto', provider='auto', api_key=None, credential_file=None, env_file=None)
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
| `env_file` | `None` | 凭证 .env 路径；默认模型配置旁，直接构造时为当前目录 / credential dotenv path; defaults beside model config, or cwd for direct construction |

**输出 / Output：** OpenAICompatibleModel 实例 / instance.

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/models.py#L130)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/models.py#L142)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/models.py#L157)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/models.py#L168)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/models.py#L179)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/models.py#L225)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/models.py#L229)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/models.py#L233)

## easyattrib.results.Results

保存结果的离线读取、评分与报告 / Offline result inspection and reporting

### `Results`

```python
Results(directory: 'str | Path') -> 'None'
```

**功能 / Purpose：** 构造 保存结果的离线读取、评分与报告 / Offline result inspection and reporting。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `directory` | `必填 / required` | 目录路径 / directory path |

**输出 / Output：** Results 实例 / instance.

### `Results.predictions`

```python
Results.predictions() -> 'list[dict[str, Any]]'
```

**功能 / Purpose：** 读取每个 repeat/sample 最后一条预测。 / Read the latest prediction for each repeat/sample.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** list[dict]；每项含 sample_id、repeat、status、prediction、error、elapsed_seconds。 / Latest result rows.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L36)

### `Results.rescore`

```python
Results.rescore() -> 'dict[str, Any]'
```

**功能 / Purpose：** 校验输入与标签快照并离线重算。 / Verify snapshots and rescore offline.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict：format_version、protocol_id、repeats；同时写 metrics.json。 / Metric record; also writes metrics.json.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L72)

### `Results.usage`

```python
Results.usage() -> 'dict[str, Any]'
```

**功能 / Purpose：** 汇总调用账本；不调用模型。 / Summarize the call ledger without model calls.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict：调用次数、完成响应、不确定调用、token、耗时、费用；未知值为 None。 / Usage dictionary; unknown values are None.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L81)

### `Results.table`

```python
Results.table() -> 'list[dict[str, Any]]'
```

**功能 / Purpose：** 校验快照并复用指标；预测变化时重算，不写文件。 / Verify snapshots and reuse metrics; recompute on prediction changes without writing files.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** list[dict]：数据/方法身份、准确率、MAE、有效数量、容差指标及协议 ID。 / Metric rows with identities, accuracy, MAE, coverage and tolerances.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L116)

### `Results.inspect`

```python
Results.inspect(sample_id: 'str', repeat: 'int' = 0) -> 'dict[str, Any]'
```

**功能 / Purpose：** 关联一个 sample/repeat 的证据、标签和调用。 / Join a sample/repeat with evidence, labels and calls.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `sample_id` | `必填 / required` | 样本 ID / sample ID |
| `repeat` | `0` | 从 0 开始的重复编号 / zero-based repeat index |

**输出 / Output：** dict：case、gold、prediction、correct、calls；不存在时 KeyError。 / Joined record; missing sample raises KeyError.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L150)

### `Results.save_html`

```python
Results.save_html(path: 'str | Path', *, other: 'Results | str | Path | None' = None) -> 'Path'
```

**功能 / Purpose：** 生成独立离线 HTML，可与另一个 run 对照。 / Export self-contained HTML with an optional baseline comparison.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |
| `other` | `None` | 可选对照 Results 或 run 路径 / Optional baseline Results or run directory |

**输出 / Output：** Path；包含轨迹、标签、预测和调用；拒绝活动写入。 / Report path; includes evidence and calls; rejects active writers.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L163)

### `Results.save_report`

```python
Results.save_report(path: 'str | Path') -> 'None'
```

**功能 / Purpose：** 按扩展名输出当前指标表。 / Export the current metric table according to extension.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `path` | `必填 / required` | 文件或目录路径，见功能说明 / file or directory path |

**输出 / Output：** None；写 .csv 或 .md，不包含长预测。 / None; writes CSV/Markdown metrics, not detailed predictions.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L171)

### `Results.save_attempt_report`

```python
Results.save_attempt_report() -> 'Path'
```

**功能 / Purpose：** 创建唯一文件名的完整报告，先指标后逐样本预测。 / Create a uniquely named report with metrics before predictions.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** Path：新报告路径；写入 reports/。 / New report path under reports/.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L179)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/schema.py#L78)

## easyattrib.schema.Label

仅用于评分的责任 agent、事件与解释 / Evaluation-only attribution label

### `Label`

```python
Label(actor: str, event_id: str, reason: str = '', accepted_actors: tuple[str, ...] = (), accepted_event_ids: tuple[str, ...] = ()) -> None
```

**功能 / Purpose：** 构造 仅用于评分的责任 agent、事件与解释 / Evaluation-only attribution label。 / Construct this object.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `actor` | `必填 / required` | agent 名称 / agent name |
| `event_id` | `必填 / required` | 原始事件 ID 字符串 / native event ID |
| `reason` | `''` | 归因或弃权解释 / explanation |

`accepted_actors` 和 `accepted_event_ids` 默认为空，分别补充每个轴上合法的答案；始终包含 actor/event_id 指定的答案。它们只用于评分，不传给方法。Who&When Pro 用这些字段保留多角色和轮次级标签。
Optional accepted_actors/accepted_event_ids extend the independently accepted values on each axis; they never enter method inputs.

**输出 / Output：** Label 实例 / instance.


## easyattrib.schema.Prediction

方法返回的归因或弃权 / Method attribution or abstention

### `Prediction`

```python
Prediction(actor: str | None = None, event_id: str | None = None, reason: str = '', status: str = 'ok', details: dict[str, str | int | float | bool | list['JSONValue'] | dict[str, 'JSONValue'] | None] = <factory>) -> None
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


### `Prediction.abstain`

```python
Prediction.abstain(reason="No decisive error found")
```

**功能 / Purpose：** 创建明确弃权的预测。 / Construct an abstention.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `reason` | `'No decisive error found'` | 归因或弃权解释 / explanation |

**输出 / Output：** Prediction(status="abstained")。

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/schema.py#L102)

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

### `Method.configuration`

```python
Method.configuration() -> dict
```

**功能 / Purpose：** 返回影响行为的可序列化设置，用于记录和恢复检查；模型配置不含密钥。 / Return serializable behavioral settings for records/recovery; model settings exclude keys.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| — | — | 无显式输入 / No explicit inputs. |

**输出 / Output：** dict；方法保存参数、有效 prompt、哈希和来源，模型保存服务配置。 / Configuration dictionary appropriate to the component.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/schema.py#L121)

### `Method.predict`

```python
Method.predict(case: easyattrib.schema.Case, ctx: easyattrib.schema.Context) -> easyattrib.schema.Prediction
```

**功能 / Purpose：** 执行当前方法，使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run this method with public evidence and context calls/RNG.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `case` | `必填 / required` | Case；公开轨迹，不含归因标签 / public trace, no attribution labels |
| `ctx` | `必填 / required` | CallContext 或兼容上下文；含 chat 与 rng / compatible call context |

**输出 / Output：** Prediction；可为有效归因或弃权。Method 本身只是接口约定。 / Prediction or abstention; Method is a protocol only.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/schema.py#L125)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/schema.py#L153)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/task.py#L25)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/task.py#L32)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/task.py#L38)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/task.py#L44)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/task.py#L74)

## Module functions

### `easyattrib.analysis.summarize`

```python
easyattrib.analysis.summarize(results: 'Iterable[Results | str | Path]', *, varying: 'Iterable[str]', output: 'str | Path | None' = None) -> 'list[dict[str, Any]]'
```

**功能 / Purpose：** 按显式变化变量汇总实验，固定评测条件必须一致。 / Summarize explicit experimental variables while enforcing fixed evaluation conditions.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `results` | `必填 / required` | Results 对象或运行目录序列 / result objects or run paths |
| `varying` | `必填 / required` | 显式允许变化的配置字段路径 / Explicit configuration paths allowed to vary |
| `output` | `None` | 运行目录或报告路径，见功能说明 / run/report destination |

**输出 / Output：** list[dict]：按条件分组的均值、样本标准差和状态计数。 / Conditions, means, sample standard deviations and status counts.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/analysis.py#L42)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/data_preparation.py#L175)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/datasets.py#L352)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/development.py)

### `easyattrib.development.load_dataset`

```python
easyattrib.development.load_dataset(entry, *, path=None, parameters=None, base_dir=None)
```

**功能 / Purpose：** 导入受信任的数据集工厂，配置字段为 `dataset.entry`。 / Import a trusted dataset factory; configuration field `dataset.entry`.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `entry` | `必填 / required` | module_or_path:factory；受信任代码 / trusted factory entry |
| `path` | `None` | 数据文件或目录，以 `path=` 传给工厂 / data path passed as `path=` |
| `parameters` | `None` | 工厂的其余关键字参数，须为 JSON 数据 / other factory keyword arguments, JSON data |
| `base_dir` | `None` | 相对入口和数据路径的基准 / base for relative entry and data paths |

**输出 / Output：** `Dataset`；工厂、参数与源码哈希随运行记录保存。 / `Dataset`; factory, arguments and source hashes are saved with runs.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/development.py)

### `easyattrib.development.load_model`

```python
easyattrib.development.load_model(entry, *, parameters=None, base_dir=None)
```

**功能 / Purpose：** 导入受信任的模型工厂，配置字段为 `model.entry`。 / Import a trusted model factory; configuration field `model.entry`.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `entry` | `必填 / required` | module_or_path:factory；受信任代码 / trusted factory entry |
| `parameters` | `None` | 工厂关键字参数；拒绝凭证类字段名 / factory keyword arguments; credential-like names rejected |
| `base_dir` | `None` | 相对入口的路径基准 / path base |

**输出 / Output：** 模型对象（`configuration`、`redact`、`complete`）；运行记录保存其重建方式，恢复时校验源码身份。 / Model object; runs save how to rebuild it and check its source identity on resume.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/development.py)

### `easyattrib.development.validate_method`

```python
easyattrib.development.validate_method(method, cases=(), *, responses=None, task=None, seed=0, max_calls=1000, actor_aliases=None)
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
| `actor_aliases` | `None` | 显式 actor 别名字典 / actor alias mapping |

**输出 / Output：** ValidationReport；未提供 cases 时只做静态检查，不证明真实准确率。

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/development.py#L133)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/development.py#L181)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/development.py#L219)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/methods.py#L361)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/options.py#L21)

### `easyattrib.results.compare`

```python
easyattrib.results.compare(results: 'Iterable[Results | str | Path]', output: 'str | Path | None' = None) -> 'list[dict[str, Any]]'
```

**功能 / Purpose：** 仅比较相同 protocol_id 的实验；可导出表格。 / Compare runs with identical protocols and optionally export.

**输入 / Inputs：**

| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |
| --- | --- | --- |
| `results` | `必填 / required` | Results 对象或运行目录序列 / result objects or run paths |
| `output` | `None` | 运行目录或报告路径，见功能说明 / run/report destination |

**输出 / Output：** list[dict]；不同条件报 ValueError。

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/results.py#L222)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/user_api.py#L9)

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
| `retry_failed` | `False` | None 继承配置；是否重处理失败样本 / None inherits config; retry failed samples |
| `replay_uncertain` | `False` | 是否明确允许重发未知结果请求；Experiment 中 None 继承配置 / allow uncertain replay; None inherits config on Experiment |
| `progress` | `True` | bool 或 run 的状态回调；prepare_dataset 使用 bool / display or run callback |

**输出 / Output：** Results；可能发送未完成部分的 API 请求。Ctrl+C 抛 SystemExit(130)，保留断点，不显示调用栈。 / Ctrl+C raises SystemExit(130), retaining checkpoints without a traceback.

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/user_api.py#L28)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/user_api.py#L38)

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

[源码 / Source](https://github.com/zhangshixuan323-afk/EasyAttrib/blob/main/src/easyattrib/user_api.py#L53)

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
| `resume` | `False` | [False, True, 'auto'] | Default for run(); explicit run() arguments take precedence. |
| `retry_failed` | `False` | None | Reprocess recorded failed samples. |
| `replay_uncertain` | `False` | None | Explicitly permit resending uncertain requests. |

### dataset

| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |
| --- | --- | --- | --- |
| `name` | `required / 必填` | ['whowhen', 'tracertraj', 'traceelephant', 'whowhen_pro'] | Built-in dataset. |
| `limit` | `'full'` | None | full or a positive integer; exceeding the valid count raises an error. |
| `path` | `None` | None | Optional local data path; omission enables automatic preparation. |
| `cache_dir` | `'~/.cache/easyattrib/datasets'` | None | Automatic download cache. |
| `subset` | `None` | ['Algorithm-Generated', 'Hand-Crafted'] | Automatic Who&When subset only. |
| `sample_ids` | `None` | None | Nonempty ID list; cannot accompany numeric limit. |

### method

| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |
| --- | --- | --- | --- |
| `name` | `None` | ['random', 'all_at_once', 'step_by_step', 'binary_search', 'a2p', 'echo', 'falat', 'afa'] | Select name or entry, not both. |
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
- [Third-party notices](../THIRD_PARTY_NOTICES.txt) and [ECHO attribution](../licenses/ECHO-NOTICE.txt).

See [research workflow](results-reference.md) for ablations, offline HTML reports.

输入、原始响应、预测和指标保存在各自运行目录中。方法不能读取评测标签。离线验证不证明真实模型效果。
Inputs, calls, predictions and metrics are saved separately. Methods must not read labels. Offline checks do not establish model quality.
