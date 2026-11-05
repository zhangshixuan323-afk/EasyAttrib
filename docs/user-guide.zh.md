# EasyAttrib 用户手册

版本：0.1.5。适用于只有自己的 Python 文件、尚未准备 YAML 或数据的用户。
[English](user-guide.en.md) · [完整配置参考](config-reference.zh.md)

## 1. 你需要了解什么

EasyAttrib 分析失败的 agent 执行日志。它预测责任 agent 和错误事件，并与数据集标签比较。
它不重新执行原始任务，也不自动修复 agent。

你只需要理解五个概念：

| 概念 | 作用 |
| --- | --- |
| 数据集 | 提供执行日志和评测标签。 |
| 方法 | 决定如何组织输入、调用模型和解析归因。 |
| backbone | 方法调用的模型服务。 |
| 配置文件 | 保存你的实验选择。 |
| 运行目录 | 保存进度、模型响应、预测和指标。 |

`easyattrib` 是 Python 包。`Experiment` 是包中的实验类。
运行内置方法不需要阅读 Runner、评分器或缓存源码。
ECHO 已包含在同一个 wheel 中。不要另装旧的 easyattrib-echo 发行包。

## 2. 从零安装

需要 Python 3.11+。本版本在 Windows / Python 3.12 上验证。
Windows 用户可以用 PowerShell 安装 Python：

```powershell
winget install --id Python.Python.3.12 --exact --source winget --scope user
```

安装后重开终端，执行 `python --version`。
如果 python 命令仍不可用，但 `py -3.12 --version` 可用，可在下面所有命令中用 `py -3.12` 替代 python。

从仓库 [v0.1.5 下载目录](https://github.com/zhangshixuan323-afk/EasyAttrib/tree/main/releases/v0.1.5)下载 `easyattrib-0.1.5-py3-none-any.whl`。
不需要 Git，也不需要 clone 本仓库。可选的交付 ZIP 包含同一个 wheel、两版手册和校验值。
wheel 本身是安装文件，不用解压。

选择自己的工作目录。下面以 `D:\my-research` 为例。路径可以更换。
创建目录，将下载的 wheel 放入其中，然后执行：

```powershell
cd D:\my-research
python -m pip install .\easyattrib-0.1.5-py3-none-any.whl
python -c "import easyattrib, easyattrib_echo; print(easyattrib.__version__)"
```

预期显示 0.1.5。pip 会安装 PyYAML、PyArrow 和 Rich 等依赖，需要访问安装源。
不要求虚拟环境。包安装在该 Python 的 site-packages，不是当前代码目录。
始终用同一个 python 安装和运行。否则可能出现 ModuleNotFoundError。
首次准备公开数据需要网络；模型 API 调用也需要网络。

## 3. 手动创建最少文件

假设现在只有 run.py，或者目录还是空的。先创建下面三份文件：

```text
my-research/
    run.py
    baseline.yaml
    backbone.yaml
```

文件必须保存为实际的 .py 或 .yaml，不要保存成 .yaml.txt。
此时不需要 prompts、data、.cache 或 runs 文件夹。

### 3.1 新建 backbone.yaml

这是你自己的模型配置。多个实验可以引用同一份文件。
下面是 DeepSeek 官方 API 的例子。第三方平台须使用该平台的模型标识和地址。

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

把 YOUR_API_KEY 替换为你的密钥。不要把此私有文件上传到公共仓库。
工具包不会把密钥复制到实验快照和报告中。
也可以省略 api_key，使用 EASYATTRIB_API_KEY 环境变量。环境变量优先。
没有可用密钥时，包会在交互式终端提示输入；非交互进程会报告错误。

thinking 支持 auto、enabled、disabled。
auto 不添加思考开关，使用服务商默认。它不表示所有模型默认开启思考。
显式开关目前映射 DeepSeek；其他服务需要使用 auto 及其已支持的原生参数。
首次只检查流程时，可对 DeepSeek 设置 disabled。
20000 是默认输出上限，不是保证输出数量。服务商可能有不同限制。

暂时没有 API 时，将整个文件替换为：

```yaml
backend: mock
```

mock 不需要密钥。它只检查程序流程，不证明归因效果。
mock 和真实模型不能混用同一个运行目录。

### 3.2 新建 baseline.yaml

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

本例只跑一条。省略 limit 时默认 full，表示所选数据范围的全部有效样本。
limit 也接受任意正整数。超过可用数量时明确报错。
包自动准备数据，不需要你手动下载 JSON 或 ZIP。
Who&When 按固定清单下载选择的 JSON；TracerTraj 和 TraceElephant 首次下载完整归档，再选择样本。
TraceElephant 默认使用有排除记录的文本范围，不代表评测全部多模态数据。
cache_dir 可指定缓存位置；默认在用户目录的 .cache/easyattrib/datasets。

### 3.3 新建或编辑 run.py

```python
from pathlib import Path
from easyattrib import Experiment

if __name__ == "__main__":
    experiment = Experiment.from_config(
        Path(__file__).with_name("baseline.yaml")
    )
    experiment.run(resume="auto")
```

不要添加密钥输入、进度条、状态遍历或长字典打印。包负责这些操作。
`__file__` 由 Python 设置，表示当前脚本的位置。你不需要为它赋值。
`with_name("baseline.yaml")` 保留脚本目录，只替换路径中的文件名。它不会重命名文件。
`if __name__ == "__main__"` 防止其他程序导入此脚本时意外启动实验。

## 4. 运行并查看结果

```powershell
python run.py
```

程序先显示数据准备状态，再执行方法并显示英文进度和指标摘要。
不要把进度 100% 当作预测正确。它表示样本处理已经结束，仍要检查失败数量和准确率。
只有一条 sample 时，进度主要是 0% 和 100%。

程序自动创建 runs/baseline：

| 文件 | 内容 |
| --- | --- |
| reports/每次新建的文件.md | 先指标，后逐样本预测、理由和错误。 |
| report.md / report.csv | 当前指标表。 |
| run.json | 样本、协议、方法与模型设置。 |
| predictions.jsonl | 逐样本预测和执行状态。 |
| calls.jsonl | 模型请求、原始响应和用量。 |
| cases.json / labels.json | 公开输入快照与单独保存的评测标签。 |
| metrics.json | 指标、分母及各状态计数。 |

prediction 是责任 agent、错误事件和归因理由。它不是原任务的最终答案。
指标包括 Agent、Step、Joint Accuracy、有效预测率、Step MAE 和 ±1/3/5 准确率。
step_tolerance 可增加你指定的 ±k 指标。
步骤距离按事件顺序计算，不按任意原始 ID 的数字相减。
MAE 只使用有效预测，并报告 step_mae_n。无有效预测时为 N/A。
准确率使用全部样本作分母，失败、弃权和未完成不会被删除。

## 5. 取得并修改原始 prompt

内置方法不需要本地 prompt 文件。`method: all_at_once` 会直接使用包内的完整官方模板。
只有你要修改时，才导出副本。

新建 export_prompts.py：

```python
from pathlib import Path
from easyattrib import export_prompts

if __name__ == "__main__":
    export_prompts(
        "all_at_once",
        Path(__file__).parent / "prompts" / "all_at_once",
    )
```

运行 `python export_prompts.py`。此时才会生成：

```text
prompts/all_at_once/system.txt
prompts/all_at_once/user.txt
```

已存在的目标目录会报错，以保护你的修改。需要重新导出时换一个新目录。
system.txt 是角色说明。它只有一句话是官方实现的原有设计。
完整任务、轨迹变量、步骤解释和输出格式在 user.txt 中。
两部分一起组成 all-at-once 的 prompt，不能只看 system.txt。

编辑 user.txt，增加或修改分析要求。例如加入：

```text
Distinguish the root cause from later symptoms.
Support the attribution with explicit evidence from the conversation.
```

保留你需要的模板变量，如 {{problem}} 和 {{chat_content}}。
保留 Agent Name、Step Number 和 Reason for Mistake 输出要求，除非同时修改解析器。
不要把 gold agent、gold step 或人工归因解释写进 prompt。

## 6. 使用修改后的 prompt，并换数据集

复制 baseline.yaml，新建 modified.yaml。
替换下面三个部分，其他设置保持不变：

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

只替换 user 时，system 继续使用包内默认值。需要替换 system 时，在 prompt_files 中增加 system 路径。
不需要写 variant 或 my_prompt_v1。包会保存实际模板与配置身份。
model 继续引用同一个 backbone.yaml，不需要复制密钥。

把 run.py 中的 baseline.yaml 改为 modified.yaml，再执行 `python run.py`。
工具包会自动准备 TracerTraj，并使用新 prompt 评测一条样本。
同时改变数据与 prompt，不能证明提升来自 prompt。研究 prompt 效果时应固定数据和模型。

## 7. 知道哪些配置可改

新建 options.py：

```python
from easyattrib import list_options

list_options()
# 也可以只查一部分：
# list_options("dataset")
# list_options("model")
# list_options("method", method="echo")
```

运行 `python options.py`。它显示字段、默认值、选项和含义，不调用模型或下载数据。
所有用户使用同一套接口，不区分用户层级。

常用选择：

| 字段 | 选项 |
| --- | --- |
| dataset.name | whowhen、tracertraj、traceelephant |
| dataset.limit | full 或正整数，默认 full |
| method.name | random、all_at_once、step_by_step、binary_search、a2p、echo |
| task.reveal_answer | true / false，默认 false |
| task.step_tolerance | 非负整数，默认 0 |
| thinking | auto、enabled、disabled |

不要使用已删除的 task.profile 或 dataset.on_error。
模型 ID 和原生生成参数由服务商决定，包不能枚举所有服务的所有字段。
完整字段与默认值见[配置参考](config-reference.zh.md)。

## 8. 确认修改是否规范

分三个层次检查：

1. 创建实验。检查 YAML、字段、路径和模板变量。此步可能准备数据，不调用归因模型。
2. 使用固定响应检查方法接口和解析器。此步不验证模型效果。
3. 用一条真实样本检查服务参数、实际回答和格式，再扩大样本量。

可新建 check_config.py：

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

这个固定响应例子适用于 all-at-once。其他方法需要匹配其调用次数和输出格式。
校验通过不保证真实模型一定遵守格式，也不证明方法更准确。
服务不支持的模型 ID 或参数，需要真实请求才能确认。

| 可以直接修改 | 修改时需要注意 |
| --- | --- |
| 模型、参数、数据集、条数 | 使用服务支持的参数；改变实验条件后使用新 output。 |
| prompt 指令 | 保持模板变量和解析格式一致，不泄露归因标签。 |
| task.step_tolerance | 不改变原预测；记录新的评测条件。 |
| 方法算法 | 在自己的方法文件或导出源码中修改，并记录版本与配置。 |

不要手工修改历史 run.json、预测账本、标签或哈希来绕过恢复检查。
不要直接修改安装目录的 baseline 源码来做普通 prompt 实验。

## 9. 代码、YAML 和 prompt 可以放在哪里

没有强制文件夹名称。必须明确路径。

- from_config 的绝对路径直接指向配置。
- from_config 的相对路径以终端当前目录为基准。
- YAML 内的相对数据、prompt、backbone 和 output 路径，以实验 YAML 所在目录为基准。
- Python 字典配置必须给 base_dir。

例如脚本在 D:/code/run.py，配置在 D:/configs/experiment.yaml。可以写：

```python
Experiment.from_config("D:/configs/experiment.yaml").run(resume="auto")
```

该 YAML 的 `model: ./backbone.yaml` 指向 D:/configs/backbone.yaml，与脚本目录无关。
`Path(__file__).with_name("modified.yaml")` 则明确选择脚本旁边的配置。
即使终端停在 C:/Users，你通过绝对路径启动脚本，它仍然选择脚本旁边的 YAML。
包不会扫描整台电脑猜测同名文件。

## 10. 查看进度并恢复

新建 status.py：

```python
from pathlib import Path
from easyattrib import status

status(root=Path(__file__).with_name("runs"))
```

另一个终端执行 `python status.py`，可以查看已落盘的进度，不调用模型。
running 表示存在活动运行进程；completed 表示处理完成；interrupted 表示仍有未完成部分；needs_attention 表示失败、不确定请求或不完整记录。

Ctrl+C 停止后，保持配置、prompt 和安装版本不变，再运行原来的 `python run.py` 即可自动恢复。
五条完成两条时，从 40% 继续，不重跑这两条。
单条样本通常只有 0% 和 100%，没有可显示的模型内部生成百分比。
关闭终端不保证后台继续运行。恢复也不能续接服务器未完成的半段答案。

显式 resume 是可选入口，不是自动恢复必须执行的额外步骤：

```python
from easyattrib import resume
resume("baseline", root="D:/my-research/runs")
```

它根据保存的实验快照恢复。自定义代码和依赖仍须可用；私有 backbone 文件或环境变量仍须提供凭证。
对已发出但结果未知的请求，包默认不重发。检查账本并接受可能重复计费后才使用：

```python
resume("baseline", root="D:/my-research/runs",
       retry_failed=True, replay_uncertain=True)
```

两个开关不能修复任意错误，也不应默认开启。
确定失败的已保存调用仍复用原失败记录；修正配置后使用新目录重新实验。

## 11. 比较结果与开发新方法

同一数据、样本、模型和评分设置下，可比较原版与修改版：

```python
from easyattrib import compare
compare(["runs/original", "runs/modified"], output="comparison.csv")
```

不同数据集或不同评测协议会被拒绝直接混排。
开发新方法时实现 `predict(case, ctx) -> Prediction`，并用 configuration() 记录设置。
调用模型时使用 ctx.chat，以复用记录和恢复。
方法必须返回原始事件 ID，不读取评测标签。
参见[方法接入](add-method.md)与[方法改装](modify-method.md)。

## 12. 常见问题

| 问题 | 操作 |
| --- | --- |
| Python was not found | 安装 Python，重开终端；检查 python 或 py -3.12。 |
| No module named easyattrib | 用运行脚本的同一个 Python 执行 -m pip install。 |
| 找不到 YAML 或 prompt | 核对文件扩展名和路径基准，不依赖猜测。 |
| 未知配置字段 | 用 list_options() 查拼写；删除 profile/on_error 等已移除字段。 |
| Output exists / 配置改变 | 恢复原实验用原配置；新实验换 output，不删除旧记录强行续跑。 |
| finish_reason=length | 输出被截断。调整输出上限或思考设置，使用新 output。 |
| needs_attention | 查看独立报告中的错误和 calls.jsonl，不把 100% 当成功。 |
| 只有 system 一句话 | 同时查看完整 user prompt；它包含归因任务。 |

## 13. 版本和能力边界

升级会改变代码指纹。旧结果仍可查看，但不要用新版本假装恢复旧版本断点。
保留旧环境或先完成旧实验。新版本实验使用新 output。
本版本没有并发、CLI、Web UI、本地权重推理或自动预算控制。
离线测试与安装验证通过不等于所有服务的真实效果已验证。
可选 `banner()` 只在用户明确调用时显示品牌横幅。
