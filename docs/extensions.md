# 扩展开发 / Extension development

普通实验使用 `Experiment.from_config(...).run(...)`，查看结果使用 `Results`；无需了解配置解析器或运行账本。
For ordinary experiments use `Experiment.from_config(...).run(...)` and `Results`; configuration parsers and call ledgers are internal.

## 自定义方法 / Custom methods

- 提供 `name`、`version`、`configuration()` 和 `predict(case, ctx)`，返回 `Prediction`。不要求继承内置 baseline。
- Implement `name`, `version`, `configuration()` and `predict(case, ctx)`, returning `Prediction`. Inheritance is optional.
- 使用 `ctx.chat()` 调用模型，以保留用量记录和恢复能力。归因标签不传给方法。
- Use `ctx.chat()` for recorded, resumable model calls. Attribution labels are not passed to methods.
- 用 `validate_method()` 离线校验；需要改造现有算法时用 `export_baseline()` 导出源码。
- Validate offline with `validate_method()`; use `export_baseline()` to edit an existing algorithm.

完整示例：[中文](user-guide.zh.md#8-接入自己的-method-并指定数据集测试) · [English](user-guide.en.md#8-add-your-own-method-and-select-a-dataset).
接口签名见 [公共 API](api-reference.md)。`EditableMethod` 是可选的 prompt 编辑基类。
See the public API for signatures. `EditableMethod` is an optional base for prompt editing.

## 自定义数据 / Custom datasets

将数据转换为 `Dataset`，其中 `Case` / `Event` 保存可见输入，`Label` 单独保存评测答案。
Convert data to `Dataset`: `Case` / `Event` contain visible inputs, while `Label` stores evaluation targets separately.
通过 `Experiment(dataset, method=..., model=...)` 测试，保留原始事件 ID 和数据来源。
Run it with `Experiment(dataset, method=..., model=...)`, preserving original event IDs and provenance.

完整示例见用户手册第 9 节：[中文](user-guide.zh.md) · [English](user-guide.en.md)。

## 兼容入口 / Compatibility entry points

已有顶层导入继续可用，不要求立即迁移。新代码优先使用下表推荐方式。
Existing top-level imports remain available. Prefer the following paths for new code.

| 现有入口 / Existing | 推荐方式 / Preferred |
| --- | --- |
| `configure_experiment(config)` / `ConfiguredExperiment` | `Experiment.from_config(config)` |
| `run_config(config)` | `Experiment.from_config(config).run()` |
| `configure_method`, `fill_template`, `banner` | 如确实需要，从所属模块导入 / Import from the owning module when needed |
| 直接使用 baseline 类 / Direct baseline classes | 简单实验使用方法名；高级代码可从 `easyattrib.methods` 导入 / Use method names for ordinary runs; import classes from `easyattrib.methods` for advanced use |

`ConfiguredExperiment` 继续支持修改 `output` 和恢复开关后调用 `run()`。
The compatibility wrapper still supports changing its output and recovery flags before `run()`.

## 维护者 / Maintainers

内置方法身份统一由 `methods._BUILTINS` 管理，创建、恢复、导出和选项查询使用同一份清单。
Built-in identity is centralized in `methods._BUILTINS` for construction, restoration, export and option discovery.
新增不同源码组织的算法时，仍需检查导出打包规则并添加测试。
New source layouts still require checking export packaging and adding tests.

快照读取在 `storage`，逐 repeat 指标组装在 `task`。`Results.table()` 可复用指标且不写文件；`rescore()` 显式重算并保存。
Snapshot loading lives in `storage`, repeat scoring in `task`. `Results.table()` reuses metrics without writing files; `rescore()` explicitly recomputes and saves.
内部签名和源码链接见 [开发者参考](developer-reference.md)。


## Public contract checks

Model-based and custom methods require an explicit model. Use `MockModel()` for
an offline simulation; only the built-in `random` method may omit it. Methods
must expose nonempty `name`, `version`, `configuration()` and `predict(case, ctx)`.
Only the built-in `SingleErrorTask` is supported; subclasses are rejected because
their behavior cannot be reconstructed from saved task fields.

`validate_method(method, dataset)` uses dataset actor aliases. Case-list calls may
supply `actor_aliases=dataset.actor_aliases`. Predictions must contain JSON details
with finite numbers. Invalid outputs become sample failures; storage failures stop
execution. Gold actor and event each belong to the attributable output space, but
may refer to different events. `reveal_answer` accepts actual booleans only.
Rescoring and report writes reject an active writer through the same run lock.


## Source identity and diagnostics

Standalone methods hash their defining modules and transitively imported local Python
helpers, including inherited implementations.
Package methods hash their package tree. To define a narrower dependency boundary,
implement `source_files()` returning an ordered list of helper/prompt/resource paths;
defining class modules and statically imported local helpers are always included.
Computed or relative dynamic imports in standalone methods require explicit
`source_files()`. Literal absolute `import_module()` / `__import__()` calls are
tracked automatically. Arbitrary runtime loading and non-Python resources must
be declared; use an algorithm package when dependencies cannot be listed reliably.
Unrelated sibling scripts beside a
standalone method are excluded. Framework hashes are recorded separately.

`Context` exposes `rng` and `chat`; `Model` exposes `configuration`, `redact` and
`complete`. See `tests/typing_contract.py` for a statically checked method example.
Method failures include a redacted traceback without local variable values.

Active runs load the call ledger once and update its index and progress counters
incrementally. Metrics checkpoints occur at geometrically increasing sample counts;
all predictions are durable after each sample, and final/offline metrics are exact.
A metrics checkpoint may lag the prediction log during an interrupted run.


## Source layout

The single `easyattrib` distribution contains two sibling Python packages:
`src/easyattrib/` for the experiment framework and built-in methods, and
`src/easyattrib_echo/` for the ECHO algorithm and its helpers. ECHO retains its
module boundary and `from easyattrib_echo import Echo` import. It is loaded lazily
through `get_method("echo")` and installed with the complete package.

There is one build configuration at the repository root. ECHO source attribution
is preserved in `licenses/ECHO-NOTICE.txt`, included in source/wheel distributions
and copied into editable ECHO exports. Framework and ECHO source now share the
same formatting/static-check scope. Historical run fingerprints still require
their original code version; start new runs after changing the installation.
