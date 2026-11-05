# EasyAttrib 用户手册

版本：0.1.5。适用于只有自己的 Python 文件、尚未准备实验配置或数据的用户。
[English](user-guide.en.md) · [API 与配置参考](api-reference.md)

## 1. 关于EasyAttrib

EasyAttrib是面向failure attribution研究者的工具和实验平台。当前提供Python工具包，cli和webui属于后续计划。
内置多种可以直接运行的baseline和用于测试的benchmarks。
可以修改baseline，也可以在自己的项目中接入新方法并测试、对比结果。

## 2. 从零安装

需要 Python 3.11+。本版本在 Windows / Python 3.12 上验证。

从仓库 [v0.1.5 下载目录](https://github.com/zhangshixuan323-afk/EasyAttrib/tree/main/releases/v0.1.5)下载 `easyattrib-0.1.5-py3-none-any.whl`。

选择自己的工作目录。下面以 `D:\my-research` 为例。路径可以更换。
创建目录，将下载的 wheel 放入其中，然后执行：

```powershell
cd D:\my-research
python -m pip install .\easyattrib-0.1.5-py3-none-any.whl
python -c "import easyattrib, easyattrib_echo; print(easyattrib.__version__)"
```

预期显示 0.1.5。
始终用同一个 python 安装和运行。否则可能出现 ModuleNotFoundError。
首次准备公开数据需要网络；模型 API 调用也需要网络。

## 3. 手动创建最少文件

假设现在只有 run.py，或者目录还是空的。先创建下面三份文件：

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

把 YOUR_API_KEY 替换为你的密钥。不要把此私有文件上传到公共仓库。
工具包不会把密钥复制到实验快照和报告中。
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

用户按需调用 `Experiment` 类。各方法的输入、输出和功能见 [Experiment API 参考](api-reference.md#easyattribexperimentexperiment)。全部类与函数见 [API 索引](api-reference.md)。最简单的例子：

```python
from pathlib import Path
from easyattrib import Experiment

if __name__ == "__main__":
    experiment = Experiment.from_config(
        Path(__file__).with_name("config.yaml")
    )
    experiment.run(resume="auto")
```

## 4. 运行并查看结果

```powershell
python run.py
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
用户可按需修改prompt。

## 6. 使用修改后的 prompt，并换数据集

修改config.yaml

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

再执行 `python run.py`

## 7. 查询可修改配置

新建 options.py：

```python
from easyattrib import list_options

list_options()
# 也可以只查一部分：
# list_options("dataset")
# list_options("model")
# list_options("method", method="echo")
```

运行 `python options.py`

常用选择：

| 字段 | 选项 |
| --- | --- |
| dataset.name | whowhen、tracertraj、traceelephant |
| dataset.limit | full 或正整数，默认 full |
| method.name | random、all_at_once、step_by_step、binary_search、a2p、echo |
| task.reveal_answer | true / false，默认 false |
| task.step_tolerance | 非负整数，默认 0 |
| thinking | auto、enabled、disabled |

完整字段与默认值见 [API 参考中的配置表](api-reference.md#configuration)。每个类和函数的输入、输出及功能也在同一页面。


## 8. 查看进度并从中断中恢复

新建 status.py：

```python
from pathlib import Path
from easyattrib import status

status(root=Path(__file__).with_name("runs"))
```

执行 `python status.py`，可以查看已落盘的进度，不调用模型。

Ctrl+C 停止后，保持配置、prompt 和安装版本不变，再运行原来的 `python run.py` 即可自动恢复。

## 9. 使用 resume 恢复指定实验

日常使用 `run(resume="auto")` 即可。`resume()` 是可选入口，不是额外必做步骤。
它用于直接指定已有运行目录，不需要重新寻找原来的启动脚本。

例如原配置使用 `output: ./runs/baseline`。新建 resume.py：

```python
from pathlib import Path
from easyattrib import resume

if __name__ == "__main__":
    result = resume("baseline", root=Path(__file__).with_name("runs"))
```

执行 `python resume.py`。包读取 runs/baseline 的快照，并继续未完成样本。
已完成样本不重跑。五条完成两条时，从 40% 继续。实验全部完成时返回已有结果。
凭证仍由私有 backbone 文件或环境变量提供。自定义方法代码和依赖仍须可用。

如果有请求已经发出，但结果未保存，包不会自动重发。
检查账本并接受可能重复计费后，才使用：

```python
resume("baseline", root=Path(__file__).with_name("runs"),
       retry_failed=True, replay_uncertain=True)
```

这两个开关不能修复任意失败。修改配置、prompt、方法或工具包版本后，使用新 output。
关闭终端不保证后台继续运行。恢复也不能续接服务器未保存的半段答案。
完整参数与返回值见 [resume API](api-reference.md#easyattribuser_apiresume)。


