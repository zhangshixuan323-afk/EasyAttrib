# Custom methods, datasets and models

使用 `Experiment.from_config(...).run(...)` 运行实验，使用 `Results` 查看结果。
Use `Experiment.from_config(...).run(...)` to run experiments and `Results` to read results.

## 自定义方法 / Custom methods

- 提供 `name`、`version`、`configuration()` 和 `predict(case, ctx)`，返回 `Prediction`。不要求继承内置 baseline。
- Implement `name`, `version`, `configuration()` and `predict(case, ctx)`, returning `Prediction`. Inheritance is optional.
- 使用 `ctx.chat()` 调用模型，以保留用量记录和恢复能力。归因标签不传给方法。
- Use `ctx.chat()` for recorded, resumable model calls. Attribution labels are not passed to methods.
- 用 `validate_method()` 离线校验；需要改造现有算法时用 `export_baseline()` 导出源码。
- Validate offline with `validate_method()`; use `export_baseline()` to edit an existing algorithm.

完整示例：[中文](user-guide.python.zh.md#8-接入自己的-method-并指定数据集测试) · [English](user-guide.python.en.md#8-add-your-own-method-and-select-a-dataset).
接口签名见 [公共 API](api-reference.md)。`EditableMethod` 是可选的 prompt 编辑基类。
See the public API for signatures. `EditableMethod` is an optional base for prompt editing.

## 自定义数据 / Custom datasets

将数据转换为 `Dataset`，其中 `Case` / `Event` 保存可见输入，`Label` 单独保存评测答案。
Convert data to `Dataset`: `Case` / `Event` contain visible inputs, while `Label` stores evaluation targets separately.
通过 `Experiment(dataset, method=..., model=...)` 测试，保留原始事件 ID 和数据来源。
Run it with `Experiment(dataset, method=..., model=...)`, preserving original event IDs and provenance.

完整示例见用户手册第 9 节：[中文](user-guide.python.zh.md) · [English](user-guide.python.en.md)。

## 可复用组件的配置入口 / Configuration entries for reusable components

可复用的数据集和模型像方法一样，通过配置中的 `entry: 模块或文件:工厂` 加载。CLI 与 Python 共用同一加载器。
Reusable datasets and models load like methods, by `entry: module_or_file:factory` in the configuration. The CLI and Python share one loader.

| 组件 / Component | 配置 / Configuration | Python | 工厂返回 / Factory returns |
| --- | --- | --- | --- |
| 方法 / Method | `method.entry`, `method.parameters` | `load_method` | `name`, `version`, `configuration()`, `predict()` |
| 数据集 / Dataset | `dataset.entry`, `dataset.path`, `dataset.parameters` | `load_dataset` | `Dataset` |
| 模型 / Model | `model.entry`, `model.parameters` | `load_model` | `configuration()`, `redact()`, `complete()` |

- 工厂源码按方法的规则哈希。代码或参数变化后，恢复被拒绝。
- Factory sources are hashed with the method rules. Changed code or parameters stop a resume.
- `easyattrib resume RUN_DIR` 在新进程中重建方法和模型；数据使用运行快照。
- `easyattrib resume RUN_DIR` rebuilds the method and model in a new process; data comes from the run snapshot.
- 模型参数会写入记录，不得包含凭证。请在工厂内读取环境变量。
- Model parameters are recorded and must not contain credentials. Read environment variables inside the factory.
- 示例项目：`easyattrib init DIR --template extension`。用法见 [CLI reference](cli-reference.md)。

临时 Python 对象、运行时替换组件（`Experiment.open(...).resume(method=..., model=...)`）和进度回调只在 Python API 中提供。
Temporary Python objects, runtime component replacement and progress callbacks remain Python-only.
