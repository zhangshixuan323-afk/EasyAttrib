# EasyAttrib Python 用户指南

版本：0.2.5。适用于只有自己的 Python 文件、尚未准备实验配置或数据的用户。
[English](user-guide.python.en.md) · [API 与配置参考](api-reference.md)

## 1. 关于EasyAttrib

EasyAttrib 是面向 failure attribution 研究者的工具和实验平台。
CLI 是主要入口，保留 Python API。
本手册继续说明 Python 用法。第 3、5 至 8 节的配置文件写法同样适用于命令行。本地 HTML 报告保留。
内置多种可以直接运行的baseline和用于测试的benchmarks。
可以修改baseline，也可以在自己的项目中接入新方法并测试、对比结果。

## 2. 从零安装

需要 Python 3.11+。本版本在 Windows / Python 3.12 上验证。

从仓库 [v0.2.5 下载目录](https://github.com/zhangshixuan323-afk/EasyAttrib/tree/main/releases/v0.2.5)下载 `easyattrib-0.2.5-py3-none-any.whl`。

选择自己的工作目录。下面以 `D:\my-research` 为例。路径可以更换。
创建目录，将下载的 wheel 放入其中，然后执行：

```powershell
cd D:\my-research
python -m pip install .\easyattrib-0.2.5-py3-none-any.whl
python -c "import easyattrib, easyattrib_echo; print(easyattrib.__version__)"
```

预期显示 0.2.5。
已安装旧版时，用同一解释器升级：

```powershell
python -m pip install --upgrade .\easyattrib-0.2.5-py3-none-any.whl
```

首次准备公开数据需要网络；模型 API 调用也需要网络。

下文的一行命令在项目目录执行，即 config.yaml 所在的目录。
`python -c` 直接执行引号内的 Python 代码，不需要另建辅助脚本。

## 3. 手动创建最少文件

假设现在只有 run.py，或者目录还是空的。先创建 config.yaml 和 backbone.yaml。
run.py 可选；需要复用脚本时按第 3.3 节编写，也可直接执行第 4 节的一行命令。

```text
my-research/
    run.py
    config.yaml
    backbone.yaml
```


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

把 YOUR_API_KEY 替换为你的密钥。
也可以省略 api_key，使用 EASYATTRIB_API_KEY 环境变量。

thinking 支持 auto、enabled、disabled。
auto 不添加思考开关，使用服务商默认。
20000 是默认输出上限，不是保证输出数量。服务商可能有不同限制。

暂时没有 API 时，将整个文件替换为：

```yaml
backend: mock
```

mock 不需要密钥。它只检查程序流程，不证明归因效果。

### 3.2 新建 config.yaml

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
包自动准备数据，不需要手动下载。
cache_dir 可指定缓存位置；默认在用户目录的 .cache/easyattrib/datasets。

### 3.3 新建或编辑 run.py

需要复用实验入口时，保留 run.py。只想执行配置时，也可使用第 4 节的一行命令。

用户按需调用 `Experiment` 类。各方法的输入、输出和功能见 [Experiment API 参考](api-reference.md#easyattribexperimentexperiment)。全部类与函数见 [API 索引](api-reference.md)。最简单的例子：

```python
from pathlib import Path
from easyattrib import Experiment

if __name__ == "__main__":
    experiment = Experiment.from_config(Path(__file__).with_name("config.yaml"))
    experiment.run(resume="auto")
```

推荐统一使用 `Experiment.from_config(...).run(...)`。配置中的 `resume`、`retry_failed`、`replay_uncertain` 是运行默认值；显式传给 `run()` 的值优先，包括 `False`。省略参数或传 `None` 时继承配置；无配置时均为 `False`。


## 4. 运行并查看结果

```powershell
python run.py
```

也可以直接执行配置，不需要创建 run.py：

```powershell
python -c "from easyattrib import Experiment; Experiment.from_config('config.yaml').run(resume='auto')"
```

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


## 5. 取得并修改原始 prompt

内置方法不需要本地 prompt 文件。`method: all_at_once` 会直接使用包内的完整官方模板。
只有用户要修改时，才导出副本。

直接执行：

```powershell
python -c "from easyattrib import export_prompts; export_prompts('all_at_once', 'prompts/all_at_once')"
```

命令会生成：

```text
prompts/all_at_once/system.txt
prompts/all_at_once/user.txt
```
用户可按需修改prompt。
已有同名目录时不会覆盖。需要重新导出时，请指定新目录。

## 6. 使用修改后的 prompt

在 config.yaml 中修改prompt相关的配置（注意同时修改output路径）。先按第 5 节导出并修改 prompt，保留第 3 节的 backbone.yaml：

```yaml

method:
  name: all_at_once
  prompt_files:
    user: ./prompts/all_at_once/user.txt

```

再执行 `python run.py`，或使用第 4 节的一行命令。

如果要换一种内置baseline或benchmark，修改yaml后重新运行即可。
也可新建一份yaml，此时需要替换运行命令或run.py中的配置路径。

## 7. 查询可修改配置

查看全部选项：

```powershell
python -c "from easyattrib import list_options; list_options()"
```

也可按需执行下面某一条：

```powershell
python -c "from easyattrib import list_options; list_options('dataset')"
python -c "from easyattrib import list_options; list_options('model')"
python -c "from easyattrib import list_options; list_options('method', method='echo')"
```

常用选择：

查看 `all_at_once` 的参数和 prompt：

```powershell
python -c "from easyattrib import list_options; list_options('method', method='all_at_once')"
```

`Method parameters: None` 表示没有额外的方法参数，不包含模型的 temperature。模型参数在 `model.parameters` 中设置。
`Editable prompts` 列出可修改的 prompt。system 是普通文本；user 支持以下占位符：

| 占位符 | 工具包填入的内容 |
| --- | --- |
| `{{problem}}` | 样本的问题或任务描述 |
| `{{chat_content}}` | 待分析的对话或执行轨迹 |
| `{{ground_truth}}` | 原任务的参考答案，由 task.reveal_answer 控制；不是归因标签 |

占位符使用双花括号。单花括号不会被替换。先导出内置 prompt，再修改说明文字，保留原有占位符和输出格式要求。
使用 `prompts` 直接填写文本，或使用 `prompt_files` 指定文件。同一个 prompt 不能同时使用这两种方式。
prompt 文件的相对路径从实验 YAML 所在文件夹开始计算。其他方法的可修改项以查询结果为准。

字段选项：

| 字段 | 选项 |
| --- | --- |
| dataset.name | whowhen、tracertraj、traceelephant、whowhen_pro |
| dataset.limit | full 或正整数，默认 full |
| method.name | random、all_at_once、step_by_step、binary_search、a2p、echo、falat、afa |
| task.reveal_answer | true / false，默认 false |
| task.step_tolerance | 非负整数，默认 0 |
| thinking | auto、enabled、disabled |

完整字段与默认值见 [API 参考中的配置表](api-reference.md#configuration)。每个类和函数的输入、输出及功能也在同一页面。


## 8. 接入自己的 method 并指定数据集测试

当前通过本地 Python 文件或已安装的 Python 包接入方法，不上传到服务器。
不需要修改 EasyAttrib 源码。当前不支持上传 ZIP 后自动安装并执行。

### 8.1 新建 my_method.py

方法需要提供 name、version、configuration() 和 predict(case, ctx)。
下面是可运行的最小示例。它按 offset 选择事件，不调用模型，也不代表有效的研究算法。
把 predict 中的选择逻辑替换为自己的方法。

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

case 提供问题、轨迹和协议允许的公开信息，不提供归因标签。
预测的 event_id 必须使用原始事件 ID。
需要调用模型时，使用 ctx.chat(messages)，再将响应解析为 Prediction。
所有影响行为的参数都应写入 configuration()。修改算法后更新 version，并使用新 output。

### 8.2 先校验方法

在 my_method.py 所在目录直接执行：

```powershell
python -c "from easyattrib import demo_dataset, validate_method; from my_method import MyMethod; report = validate_method(MyMethod(offset=0), demo_dataset().cases); print(report.ok); print(report.errors)"
```

预期为 True 和空错误列表。
如果方法调用模型，校验时需要通过 responses 提供匹配的固定响应。
校验通过只表示接口和样例输出合法，不证明真实归因效果。
具体参数见 [validate_method API](api-reference.md#easyattribdevelopmentvalidate_method)。

### 8.3 在 config.yaml 中选择方法和数据集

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

entry 中冒号前是文件，冒号后是类名。相对路径以 config.yaml 所在目录为基准。
parameters 会传给类的构造函数。
本示例不调用模型，使用显式 mock 配置即可。
自己的方法需要真实模型时，将 model 改为 `model: ./backbone.yaml`。

执行第 4 节的一行命令，或继续使用自己的 run.py。
包会准备数据、运行方法、评分并保存报告。
更换 dataset.name 即可测试其他内置数据集；同时使用新的 output。
已安装包也可写为 `entry: my_package:MyMethod`，前提是包在同一个 Python 环境中可导入。

## 9. 接入自己的 benchmark 并指定 method 测试

benchmark 的文件保存在本地。当前任务仍是静态文本日志上的单错误归因。
计算准确率需要标签。没有标签的轨迹不能直接计算这些指标。

如果数据字段与现有适配器一致，可以使用 dataset.path 指向本地文件。
例如选择 whowhen 适配器并填写 `path: ./data/my_cases.json`。
这表示复用数据格式，不表示这些文件属于官方 Who&When benchmark。

任意自定义格式需要先转换为 Dataset。
不能只在 YAML 中填写一个新 dataset.name，就自动识别该格式。
可在配置中用 `dataset.entry` 指定转换函数，命令行和 Python 都能加载并恢复，见[CLI 参考](cli-reference.md)。
下面演示自定义 JSON 的完整接入过程。

### 9.1 新建 benchmark.json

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

这是教学数据。使用自己的数据时，保留原始事件标识和真实标签含义。
每条样本需要唯一 ID。每条样本内部的事件 ID 也必须唯一。
这是单错误benchmark，不要从多个错误标签中任意取一个来满足单错误格式。

### 9.2 新建 my_benchmark.py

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

Case 和 Event 保存方法可以看到的轨迹。Label 单独保存评测答案，不传给方法。
Dataset 会检查样本 ID、标签覆盖和事件映射。语义是否正确仍需由数据提供者确认。
如果自己的 JSON 字段不同，只修改这层转换逻辑。
数据发生变化时更新版本，并建立新的实验目录。

### 9.3 新建 run_benchmark.py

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

执行 `python run_benchmark.py`。本例只评测一条，不调用真实 API。
去掉 subset 那一行即可评测全部已加载样本。
更换 method 可测试其他内置方法。也可导入第 8 节的 MyMethod，传入 `method=MyMethod()`。
直接传入自定义方法对象时，优先使用原脚本恢复。仅凭运行目录恢复时，可能需要重新提供方法对象。

需要真实模型时，将 MockModel() 换为你创建的 OpenAICompatibleModel 对象。例如：

```python
from easyattrib import OpenAICompatibleModel

model = OpenAICompatibleModel(
    model="YOUR_MODEL_ID",
    base_url="https://YOUR_PROVIDER/v1",
    api_key_env="EASYATTRIB_API_KEY",
    parameters={"max_tokens": 20000},
)
```

填写实际服务配置，将这个对象传给 Experiment 的 model 参数。
凭证可来自上述环境变量；交互终端缺少凭证时由包提示输入。
从 mock 切换到真实模型时使用新 output。
接口详情见 [Dataset](api-reference.md#easyattribschemadataset)、[Case](api-reference.md#easyattribschemacase) 和 [Prediction](api-reference.md#easyattribschemaprediction)。

## 10. 查看进度并从中断中恢复

直接执行：

```powershell
python -c "from easyattrib import status; status(root='runs')"
```

查看已落盘的进度，不调用模型。若 output 不在 runs 下，请替换 root 路径。

实验运行时，按 Ctrl+C 停止。包显示简短的中断提示，并以退出码 130 结束程序。不显示 Python 调用栈，不需要在 run.py 中编写异常处理。`run()` 不会返回成功结果，后面的代码不会继续执行。`progress=False` 时不显示提示。

已保存的进度会保留。保持配置、prompt 和安装版本不变，再执行原来的运行命令即可恢复。如果存在未确认请求，包不会自动重发。请按下一节的说明处理。

## 11. 使用 resume 恢复指定实验

日常使用 `run(resume="auto")` 即可。`resume()` 是可选入口，不是额外必做步骤。
它用于直接指定已有运行目录，不需要重新寻找原来的启动脚本。

例如原配置使用 `output: ./runs/baseline`，直接执行：

```powershell
python -c "from easyattrib import resume; resume('baseline', root='runs')"
```

包读取 runs/baseline 的快照，并继续未完成样本。
恢复其他实验时，将 baseline 替换为对应的运行目录名；root 指向这些目录的父目录。
已完成样本不重跑。五条完成两条时，从 40% 继续。实验全部完成时返回已有结果。
凭证仍由私有 backbone 文件或环境变量提供。自定义方法代码和依赖仍须可用。

对于已明确失败的请求（例如限流重试次数耗尽），服务恢复后可显式重试：

```powershell
python -c "from easyattrib import resume; resume('baseline', root='runs', retry_failed=True)"
```

这会复用已保存的成功响应，仅重新发送失败的请求；普通恢复不会重跑已记录的失败样本。
如果有请求已经发出，但结果未保存，包不会自动重发。
检查账本并接受可能重复计费后，才使用：

```powershell
python -c "from easyattrib import resume; resume('baseline', root='runs', retry_failed=True, replay_uncertain=True)"
```

这两个开关不能修复任意失败。修改配置、prompt、方法或工具包版本后，使用新 output。
关闭终端不保证后台继续运行。恢复也不能续接服务器未保存的半段答案。
完整参数与返回值见 [resume API](api-reference.md#easyattribuser_apiresume)。

## 12. 查看调用用量与成本

直接查询已有运行目录，不调用模型：

```powershell
python -c "from easyattrib import Results; print(Results('runs/baseline').usage())"
```

命令返回调用尝试次数、完成响应数、不确定请求数、服务商返回的 token 用量和模型调用耗时。
`cost` 未知时为 `None`；当前内置真实 API 接口不自动计算金额。token 统计也可能不包含未返回用量的失败请求，最终账单以服务商为准。



## 使用 .env 加载凭证（自 0.2.4 起）

在 `backbone.yaml` 同目录创建 `.env`（新建项目可复制 `.env.example`）：

```dotenv
EASYATTRIB_API_KEY=你的实际密钥
```

CLI 和 `Experiment.from_config(...)` 自动读取它，无须调用 `load_dotenv()`。
将 `backbone.yaml` 的 `api_key` 留空；模型名称、地址和实验参数仍在 YAML 中配置。
`.env` 不提交 Git，也不随实验结果分享。`.env.example` 中密钥应留空。

默认读取模型配置文件旁的 `.env`；模型内联时读取实验配置文件旁的 `.env`。
可在模型配置中添加 `env_file: ./credentials/local.env`，相对路径以模型配置文件所在目录为基准。
直接调用 `OpenAICompatibleModel(...)` 时默认使用构造时当前目录的 `.env`，也可传入 `env_file`。
只读取 `api_key_env` 指定的变量（默认 `EASYATTRIB_API_KEY`），不修改进程环境，不展开 `${...}`。
优先使用非空环境变量，其次是显式 `api_key`、`.env`，最后是恢复时私有 backbone 文件中的密钥。
缺少 `.env` 或对应变量时沿用现有凭证处理；交互终端提示输入，非交互运行报告缺少凭证。
恢复记录保存已解析的绝对路径，不保存密钥；换目录启动恢复仍读取原路径。移动项目后应确保该路径可用，或设置环境变量。
