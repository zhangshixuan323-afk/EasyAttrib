# EasyAttrib 命令行教程

[English](cli.en.md) · [用户手册](user-guide.zh.md) · [API 与配置参考](api-reference.md)

适用版本：0.2.2 及以后。第 6 至 9 节的命令自 0.2.2 起提供；0.2.0 及更早版本没有命令行入口。

安装工具包后，可以直接用 `easyattrib` 命令配置、运行和管理实验，不需要编写运行脚本。
`python -m easyattrib` 与 `easyattrib` 完全相同。当 `easyattrib` 不在 PATH 中时，使用前者。
命令行与 Python API 使用同一套配置校验、实验内核、评分和记录格式。

## 1. 检查安装

```sh
easyattrib --version
python -m easyattrib --help
```

## 2. 离线示例：无需密钥，无需网络

```sh
easyattrib init demo-project --template demo
cd demo-project
easyattrib run -c demo.yaml
easyattrib status
easyattrib run -c demo.yaml --set method=random --output runs/random
easyattrib compare runs --out runs/compare.md
easyattrib report runs/demo --out runs/demo.html
```

示例使用两条 Who&When 格式的合成轨迹和离线 Mock 模型。
分数只用于检查流程，不代表归因效果。
用浏览器打开 `runs/demo.html` 查看报告。

## 3. 运行真实实验

1. 新建项目：

   ```sh
   easyattrib init my-project
   cd my-project
   ```

2. 编辑 `backbone.yaml`，填写模型 ID、Base URL 和 API Key 的环境变量名。
   `backbone.yaml` 是私有文件，不要随实验配置分享。
3. 查询可配置字段：

   ```sh
   easyattrib options
   easyattrib options model
   easyattrib options method --method a2p
   ```

   `options` 不读取凭证，不准备数据，也不调用模型。
4. 先用少量样本检查配置：

   ```sh
   easyattrib run -c baseline.yaml --set dataset.limit=2 --output runs/small
   ```

5. 正式运行：

   ```sh
   easyattrib run -c baseline.yaml
   ```

注意：

- 自动数据集在首次运行时下载、校验并缓存。`run` 加载配置就会准备数据。只想准备数据时用 `easyattrib prepare`；只检查方法契约、不读数据时用 `easyattrib method validate`（见第 7、8 节）。
- 方法调用模型时会产生费用，由你的模型服务计费。
- 修改 prompt、方法参数或接入自定义方法，使用配置中的 `method.prompt_files`、`method.prompts`、`method.parameters` 与 `method.entry`。字段说明见[用户手册](user-guide.zh.md)第 5 至 8 节。

## 4. 查看进度、恢复与重试

```sh
easyattrib status                     # 列出 ./runs 下的全部运行
easyattrib status runs/baseline       # 查看一个运行
easyattrib status -c baseline.yaml    # 查看配置 output 指向的运行
easyattrib resume runs/baseline       # 用运行目录中的记录恢复，不需要原配置文件
easyattrib resume -c baseline.yaml    # 按原配置恢复，并检查配置未改变
```

- 按 Ctrl+C 中断时，已保存的进度保留，运行锁会释放，退出码为 130。
- 恢复时复用已完成的样本和模型响应。
- 已记录的失败样本默认不重做。加 `--retry-failed` 重做。
- 结果不确定的请求（例如中断时已发出的请求）默认不重发。
  只有接受可能重复计费时，才加 `--replay-uncertain`。已记录为失败的样本须同时加 `--retry-failed`：

  ```sh
  easyattrib resume runs/baseline --retry-failed --replay-uncertain
  ```

- 配置、覆盖值、数据选择、包版本或方法代码变化时，恢复会被拒绝。请改用新的输出目录。

## 5. 比较与报告

```sh
easyattrib compare runs/a runs/b --out compare.md
easyattrib compare runs --out compare.csv
easyattrib report runs/a
easyattrib report runs/a --out a.html
easyattrib report runs/a --out a.md
```

- `compare` 只比较评测协议完全相同的运行：数据集、样本、可见信息、评分和模型设置都须一致。不同条件请分组比较。
- `report` 不带 `--out` 时，在 `运行目录/reports/` 写入一份新报告，先列指标，再列逐样本预测。
- `.md`、`.csv` 写指标表；`.html` 写可离线打开的本地报告。
- 已有的 `--out` 文件不会被覆盖，除非加 `--force`。

## 6. 研究扩展：自己的数据集、方法和模型

可复用的自定义组件写在自己的 Python 文件或已安装的包中，由配置中的 `entry` 加载。
格式为 `模块或文件:工厂`，与 `method.entry` 相同。不需要修改 EasyAttrib 源码或 Runner。
先生成一个离线示例项目：

```sh
easyattrib init ext-project --template extension
cd ext-project
easyattrib run -c extension.yaml
```

`extension.yaml` 的关键字段：

```yaml
dataset:
  entry: ./my_dataset.py:load      # 返回 Dataset 的工厂
  path: ./data/benchmark.json      # 可选；以 path= 传给工厂
  parameters: {}                   # 可选；其余关键字参数
method:
  entry: ./my_method.py:KeywordMethod
model:
  entry: ./my_model.py:create      # 返回模型对象的工厂
  parameters: {keywords: ["5", "Lyon"]}
```

- `dataset.entry` 与 `dataset.name` 二选一。`limit`、`sample_ids` 规则不变。`subset`、`cache_dir` 只用于内置自动数据集。
- `model.entry` 与 `model.backend` 二选一，只接受 `parameters`。模型须提供 `configuration()`、`redact()` 和 `complete()`。
- `model.parameters` 会写入运行记录。凭证类字段名（如 `api_key`、`token`）会被拒绝。请在工厂内从环境变量读取凭证。
- backbone 文件中也可以写 `entry`。其中的相对路径以 backbone 文件所在目录为基准。
- 工厂文件及其静态导入的本地模块会被哈希。数据集工厂的身份写入 `run.json` 的 `dataset_implementation`；模型工厂的重建方式写入 `reconstruction.model`。

恢复规则：

- `easyattrib resume RUN_DIR` 在新进程中按保存的工厂重建方法和模型，再检查代码与参数身份。数据使用运行目录中的快照，不重新执行数据工厂。
- 模型或方法代码、参数变化时，恢复被拒绝（退出码 2），不会静默替换组件。工厂文件缺失时同样拒绝。
- `easyattrib resume -c CONFIG` 会重新执行数据工厂。数据工厂代码或参数变化时也被拒绝。

Python 中可用 `load_dataset(entry, path=..., parameters=..., base_dir=...)` 和 `load_model(entry, parameters=..., base_dir=...)` 获得相同对象。
它们与配置共用同一加载器，结果同样可以恢复。

## 7. 方法开发工具

`easyattrib method` 下的命令都不调用模型。

```sh
easyattrib method template my_new_method.py                 # 生成可运行的方法文件，不覆盖已有文件
easyattrib method export exported_a2p --method a2p           # 导出内置方法源码与 prompt，可编辑
easyattrib method export exported_variant -c variant.yaml    # 导出配置中带 prompt 修改的内置方法
easyattrib method prompts prompts/a2p --method a2p           # 导出全部 prompt 槽位为 .txt
easyattrib method prompts prompts/mine --entry ./my_method.py:MyMethod
```

方法来源三选一：`--method NAME`（内置）、`--entry ENTRY [--param KEY=VALUE]...`（以当前目录为基准）或 `-c CONFIG [--set ...]`（使用配置的 method 部分）。
导出的包用 `entry: ./exported_a2p:Method` 加载。

离线校验有两种模式，二者明确分开：

```sh
easyattrib method validate --entry ./my_new_method.py:MyMethod            # static（默认）
easyattrib method validate -c extension.yaml --mode samples --responses responses.yaml
```

| 模式 | 检查内容 | 数据 | 模型 |
| --- | --- | --- | --- |
| `static` | 方法接口、`configuration()` 可序列化。 | 不读取。 | 不构造。 |
| `samples` | 按 `-c` 的数据和任务逐样本执行 `predict`，检查预测合法性。 | 按配置准备；内置自动数据集可能下载。 | 不调用。`ctx.chat` 按顺序返回 `--responses` 中的模拟响应。 |

`--responses` 是 YAML 或 JSON 映射：样本 ID → 响应字符串列表。未知样本 ID 报错（退出码 2）。
校验通过退出码为 0；方法出错或预测不合法时退出码为 3，错误列在 `report.errors`。
校验只检查接口和输出格式，不证明归因效果。

推荐流程：`method export` 或 `method prompts` → 编辑 → `method validate`（static，再 samples）→ `run` → `compare`。

## 8. 数据准备与离线分析

```sh
easyattrib prepare whowhen --subset Hand-Crafted --limit 5 --cache-dir .cache/datasets
easyattrib prepare -c baseline.yaml
easyattrib rescore runs/a
easyattrib usage runs
easyattrib inspect runs/a SAMPLE_ID --repeat 0
easyattrib summarize runs/a runs/b --vary seed --out summary.csv
easyattrib diff runs/variant runs/baseline --out diff.html
```

| 命令 | 作用 | 副作用 |
| --- | --- | --- |
| `prepare NAME` | 下载、校验并缓存内置数据集的选定样本。 | 联网下载；不调用模型；不写运行目录。 |
| `prepare -c CONFIG` | 只准备配置的 dataset 部分。 | 内置自动数据集会下载；`dataset.entry` 执行本地代码；不构造方法和模型。 |
| `rescore RUN...` | 用保存的预测重算并写入 `metrics.json`。 | 不调用模型。活动运行会被拒绝。 |
| `usage RUN...` | 已记录的请求数、token、费用和模型耗时。无法确认的值为空（`unknown`）。 | 只读。 |
| `inspect RUN ID` | 单个样本的可见轨迹、标签、预测、是否正确和模型调用。 | 只读。`--json` 含完整 prompt 与原始响应。 |
| `summarize PATH... --vary VAR` | 按声明的变量分组，给出各 repeat 的均值和样本标准差。 | 只读。 |
| `diff CURRENT BASELINE --out F.html` | 本地 HTML 报告，标出 CURRENT 相对 BASELINE 的变化。 | 只读；写 HTML 文件。 |

严格比较与显式变量汇总不混用：

- `compare` 只接受 protocol_id 完全相同的运行。例如不同 seed 的运行会被拒绝。
- `summarize` 必须用 `--vary` 声明可变的变量：`seed`、`repeats`、`model`、`model.*`、`method` 或 `method.*`。未声明的设置、样本、评分和实现必须一致，否则拒绝。
- `summarize` 给出均值与样本标准差，不是置信区间。
- `diff` 要求两个运行的评测条件、repeat 数和引擎一致。

## 9. 固定 benchmark 配方

配方随包安装。`list`、`show`、`reference` 只读本地文件，不下载，不调用模型。

```sh
easyattrib recipe list
easyattrib recipe show whowhen-hand-crafted
easyattrib recipe reference whowhen-hand-crafted --out reference.csv
```

运行配方会下载固定版本的数据，并调用配方指定的模型（付费）：

```sh
export EASYATTRIB_API_KEY=...
easyattrib recipe run whowhen-hand-crafted --output runs/whowhen-hand-crafted
easyattrib recipe run whowhen-hand-crafted --output runs/whowhen-hand-crafted --resume
easyattrib recipe reference whowhen-hand-crafted --results runs/whowhen-hand-crafted --out measured.csv
```

- `recipe run` 完成后写入 `reference-comparison.csv` 和 `analysis.html`。退出码规则与 `run` 相同。
- `--resume` 复用已保存的响应；未确认请求不自动重发。
- `reference --results` 先校验运行与配方的数据、方法、模型和评分条件一致，不一致时拒绝（退出码 2）。mock 或无关运行不能填入参考表。
- 配方是统一协议下的适配，不声明精确复现论文。详见[研究流程](research-workflow.md)。

## 10. 命令一览

| 命令 | 作用 |
| --- | --- |
| `easyattrib --version` / `easyattrib version` | 显示版本。 |
| `easyattrib init DIR [--template baseline\|demo\|extension]` | 新建项目。不覆盖已有目录。 |
| `easyattrib options [SECTION] [--method NAME]` | 查询配置字段、默认值和选项。 |
| `easyattrib run -c CONFIG [--output DIR] [--set KEY=VALUE]...` | 准备数据并运行实验。 |
| `easyattrib status [PATH] [-c CONFIG]` | 查看保存的进度。不调用模型。 |
| `easyattrib resume RUN_DIR` / `resume -c CONFIG` | 恢复运行。 |
| `easyattrib compare PATH... [--out FILE]` | 严格协议比较。 |
| `easyattrib report RUN_DIR [--out FILE]` | 导出单次实验报告。 |
| `easyattrib prepare NAME` / `prepare -c CONFIG` | 只准备数据。不构造方法和模型。 |
| `easyattrib rescore RUN...` | 离线重算指标。 |
| `easyattrib usage RUN...` | 查看已记录的用量。 |
| `easyattrib inspect RUN SAMPLE_ID [--repeat N]` | 查看单个样本。 |
| `easyattrib summarize PATH... --vary VAR` | 显式变量汇总（消融）。 |
| `easyattrib diff CURRENT BASELINE --out F.html` | HTML 差异报告。 |
| `easyattrib method template\|export\|prompts\|validate` | 方法模板、baseline 导出、prompt 导出、离线校验。 |
| `easyattrib recipe list\|show\|reference\|run` | 固定 benchmark 配方与参考表。 |

每个子命令都支持 `-h`、`--json`、`--quiet` 和 `--traceback`。

## 11. 配置覆盖

优先级从低到高：配置文件、`--set`（按顺序应用）、`--output`、恢复参数。

- `--set KEY=VALUE` 使用点分字段名，例如 `--set dataset.limit=5`、`--set method.parameters.threshold=0.5`。
- VALUE 按 YAML 解析：`5` 是整数，`false` 是布尔值，`[a, b]` 是列表，`{name: a2p}` 是对象。像数字的字符串须加引号，例如 `--set 'dataset.sample_ids=["001", "002"]'`。
- 不能用 `--set` 设置 `output`、`resume`、`retry_failed`、`replay_uncertain`。请使用对应的专用参数。
- `model` 写成 backbone 文件路径时，不能用 `--set model.xxx` 修改，请直接编辑该文件。
- 布尔参数：不写时继承配置文件中的值（配置未写时为 false）；`--retry-failed` 设为 true；`--no-retry-failed` 显式设为 false，并覆盖配置中的 true。`--replay-uncertain` 同理。
- `run --resume auto|true|false`：`auto` 有记录时恢复，否则新建；不写时继承配置。
- 用 `resume -c` 恢复时，须给出与原运行相同的 `--set` 和 `--output`。

## 12. 路径规则

- 命令行上的路径（`-c`、`--output`、`--out`、运行目录、`init` 目录）以当前目录为基准。
- 配置文件内的路径（`output`、`dataset.path`、`dataset.cache_dir`、`dataset.entry`、backbone 文件、`prompt_files`、`method.entry`、`model.entry`）以配置文件所在目录为基准。backbone 文件内的 `entry` 以该文件所在目录为基准。
- `method --entry` 与 `--responses` 写在命令行上，以当前目录为基准。
- `--set` 写入的路径与写在配置文件中相同，也以配置文件所在目录为基准。
- 支持中文和空格路径；含空格时请加引号。
- 新运行的输出目录不能已存在。已有运行记录时，请恢复或换目录。

## 13. 输出模式

| 模式 | stdout | stderr |
| --- | --- | --- |
| 默认 | 进度、数据准备信息、摘要、下一步提示 | 错误与提示 |
| `--json` | 只有一个 JSON 对象 | 进度、数据准备信息、摘要、错误 |
| `--quiet` | 无 | 只有错误 |

JSON 对象总含 `schema`（当前为 `easyattrib.cli/1`）、`command`、`ok`、`exit_code`。
出错时含 `error.type`、`error.category`、`error.message`、`error.hint`。
`run`、`resume` 另含 `output`、`status`、`metrics`、`usage`、`report`。
JSON 中的非 ASCII 字符以 `\uXXXX` 转义，可直接解析。

Windows 终端若不是 UTF-8 编码，人类可读输出中的中文路径会显示为转义字符。
需要原样显示时，设置环境变量 `PYTHONUTF8=1`。

## 14. 退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 成功。`run`、`resume` 要求全部样本完成且无待处理问题。 |
| 1 | 运行时错误，例如另一个进程正在写同一运行目录。 |
| 2 | 用法或输入错误：参数、配置、文件缺失、输出目录已存在、配置变化后恢复、协议不同的比较。 |
| 3 | 运行已结束，但有失败样本或未确认请求。结果已保存，可查看报告后重试。`method validate` 发现错误时也返回 3。 |
| 130 | 被 Ctrl+C 中断。进度已保存，锁已释放。 |

加 `--traceback` 可查看完整的 Python 调用栈。

## 15. 与 Python API 的关系

相同配置下，`easyattrib run -c config.yaml` 与 `Experiment.from_config("config.yaml").run()` 的输入、请求、预测和评分相同。
可复用的自定义数据集、方法和模型通过 `entry` 从命令行加载（第 6 节）。只有临时 Python 对象、运行时替换组件和进度回调需要 Python API。
命令行可以查看、比较和导出任何运行的报告。若运行使用了无法从记录重建的方法或模型对象，`easyattrib resume` 会给出提示；请改用 `Experiment.open(...).resume(method=..., model=...)`。
