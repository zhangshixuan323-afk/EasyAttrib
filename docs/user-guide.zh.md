# EasyAttrib 用户手册

版本：0.1.5。适用于只有自己的 Python 文件、尚未准备实验配置或数据的用户。
[English](user-guide.en.md) · [完整配置参考](config-reference.zh.md)

## 1. 关于EasyAttrib

EasyAttrib是一个针对failure attribution的研究者发布的工具和实验平台。预计将发布Python工具包、cli、webui三种可用形式。
内置多种可以直接运行的baseline和用于测试的benchmarks。
可以修改baseline，也可以上传自己的新方法并测试，对比结果。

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

mock 不需要密钥。它只检查程序流程，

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

用户按需调用experiment类（具体包含哪些东西见xx链接）。最简单的例子：
```python
from pathlib import Path
from easyattrib import Experiment

if __name__ == "__main__":
    experiment = Experiment.from_config(
        Path(__file__).with_name("baseline.yaml")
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

完整字段与默认值见[配置参考](config-reference.zh.md)。


## 8. 查看进度并从中断中恢复

新建 status.py：

```python
from pathlib import Path
from easyattrib import status

status(root=Path(__file__).with_name("runs"))
```

执行 `python status.py`，可以查看已落盘的进度，不调用模型。

Ctrl+C 停止后，保持配置、prompt 和安装版本不变，再运行原来的 `python run.py` 即可自动恢复。


