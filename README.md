# EasyAttrib

面向多智能体系统的失败归因工具。
A Python toolkit for failure attribution in multi-agent systems.

**用户手册：** [中文版](docs/user-guide.zh.md) · [English](docs/user-guide.en.md)

**当前安装包（0.2.0）：** [下载 wheel](releases/v0.2.0/easyattrib-0.2.0-py3-none-any.whl) · [下载交付 ZIP](releases/v0.2.0/easyattrib-0.2.0-delivery.zip) · [版本目录与校验和](releases/v0.2.0/)

**保留旧版（0.1.5）：** [下载 wheel](releases/v0.1.5/easyattrib-0.1.5-py3-none-any.whl) · [下载含旧版手册的交付 ZIP](releases/v0.1.5/easyattrib-0.1.5-delivery.zip)

当前用户手册和下方示例适用于 0.2.0。使用 0.1.5 时，请阅读其交付 ZIP 中的手册。

## 项目介绍

EasyAttrib 分析已有的多智能体执行轨迹。它帮助研究者判断：哪个 agent 导致了任务失败，以及错误发生在哪一步。

你可以用它完成以下工作：

- 运行内置方法：Random、All-at-Once、Step-by-Step、Binary Search、A2P 和 ECHO。
- 修改提示词或接入自定义方法，使用统一的数据和评分规则开展实验。
- 保存模型调用、预测和指标，并在条件一致时从中断处恢复。
- 汇总不同实验条件下的结果，使用本地 HTML 报告检查错误样本。

项目支持 Who&When、TracerTraj 和 TraceElephant 数据适配。数据按实验配置准备，不包含在安装包中。

GitHub 仓库保存源码、测试和构建工具。wheel 是可安装的程序包。普通用户安装 wheel 后，即可在自己的工作目录运行实验。ECHO 已包含在安装包中。

## 用户如何使用

**1. 下载并安装。**

需要 Python 3.11 或更高版本。下载上方的 0.2.0 wheel，将它放入自己的工作目录。在该目录打开终端，执行：

```sh
python -m pip install --upgrade easyattrib-0.2.0-py3-none-any.whl
```

安装和运行时使用同一个 Python 环境。交付 ZIP 包含同一份 wheel、用户手册和示例。

**2. 先运行离线示例。**

将下面的代码保存为 `quickstart.py`，然后运行 `python quickstart.py`：

```python
from easyattrib import Experiment, MockModel, demo_dataset

result = Experiment(
    demo_dataset(),
    method="all_at_once",
    model=MockModel(),
).run("runs/quickstart", progress=False)

print(result.table())
result.save_html("runs/quickstart.html")
```

结果保存在 `runs/quickstart/`。用浏览器打开 `runs/quickstart.html`，即可查看报告。
再次运行这个示例时，请使用新的输出目录名。

这个示例使用合成数据和 Mock 模型，不下载数据，也不调用真实模型。示例分数只用于检查流程，不代表真实归因效果。

**3. 按用户手册配置自己的实验。**

在自己的工作目录创建 `config.yaml` 和 `backbone.yaml`。选择数据范围、归因方法和模型，然后按手册运行实验。首次准备公开数据和调用真实模型时，需要网络。

建议先用少量样本确认配置，再扩大实验范围。你可以修改提示词、接入自定义方法，并查看运行目录中的预测、模型调用和指标。

升级版本后，请创建新的运行目录。恢复旧实验时，需要保留原来的包版本、配置和相关源码。
