# EasyAttrib CLI 用户指南

适用版本：0.3.0。支持 Windows、macOS 与 Linux 终端。
[English](user-guide.cli.en.md) · [CLI 命令参考](cli-reference.md) · [Python 用户指南](user-guide.python.zh.md)

CLI、生成的配置注释和占位符使用英文。本教程不需要编写 Python 脚本。

## 1. 安装

需要 Python 3.11 或更高版本。在一个新的工作目录中创建独立虚拟环境：

```sh
mkdir easyattrib-workspace
cd easyattrib-workspace
python -m venv .venv
```

激活虚拟环境：
- **macOS / Linux**：`source .venv/bin/activate`
- **Windows PowerShell**：`.\.venv\Scripts\Activate.ps1`（若被执行策略阻止，可直接将 `.venv\Scripts` 加入当前会话 PATH：`$env:Path = "$PWD\.venv\Scripts;" + $env:Path`，并设置 `$env:PYTHONUTF8 = '1'`）

在该虚拟环境中通过 PyPI 安装 EasyAttrib（也可从源码 `pip install -e .` 或 [releases/](../releases) 预构建 wheel 安装）：

```sh
python -m pip install easyattrib
easyattrib --version
```

虚拟环境是独立 Python 安装环境，不是容器。
安装依赖需要网络。任一步失败先解决该步；不要继续执行后续命令。
若无法直接找到 `easyattrib`，可用 `python -m easyattrib` 替代。

## 2. 新建项目，填写模型

```sh
easyattrib init project
cd project
```

使用任意文本编辑器打开 `backbone.yaml` 并完成配置。

项目自动包含 `runs/`、`reports/`，不需要再执行 `mkdir reports`。
替换 `[Enter model ID]`、`[Enter API base URL]`，删除方括号及其中的说明文字，保留引号。
在 `api_key` 填写密钥，或使用 `EASYATTRIB_API_KEY` 环境变量。不要分享填有密钥的文件。
API 地址应为模型接口地址，不是服务商公告页。双引号和单引号不能混用来包围同一个值。
模型名以你的服务提供商为准；整个五组实验使用相同模型配置。

## 3. 用命令生成实验配置

```powershell
easyattrib experiment new ww-all --dataset whowhen --method all_at_once
easyattrib experiment new ww-step --dataset whowhen --method step_by_step
easyattrib experiment new tt-binary --dataset tracertraj --method binary_search
easyattrib experiment new tt-a2p --dataset tracertraj --method a2p
easyattrib experiment new te-echo --dataset traceelephant --method echo
```

每条命令生成对应的 YAML；已经存在的文件不会覆盖。
默认 20 条、1 次重复、seed=42、不向方法公开参考答案。Who&When 默认 Hand-Crafted。
不需要手写配置，也不需要复制后清理不适用的 subset 字段。

| 配置 | 方法 | 数据集 |
|---|---|---|
| ww-all.yaml | All-at-Once | Who&When / Hand-Crafted |
| ww-step.yaml | Step-by-Step | 相同的 Who&When 样本 |
| tt-binary.yaml | Binary Search | TracerTraj |
| tt-a2p.yaml | A2P | 相同的 TracerTraj 样本 |
| te-echo.yaml | ECHO | TraceElephant 文本样本 |

共五组、100 次样本归因。样本按数据适配器的默认顺序选择，不是随机抽样。
也可以执行 `easyattrib experiment new my-test` 得到带占位符的框架，自己填写 dataset 和 method。

## 4. 查看选项、校验方法、准备数据

```powershell
easyattrib options dataset
easyattrib options model
easyattrib options method --method a2p
easyattrib options method --method echo
easyattrib method validate -c ww-all.yaml
easyattrib prepare -c ww-all.yaml
easyattrib prepare -c tt-binary.yaml
easyattrib prepare -c te-echo.yaml
```

`method validate` 默认检查方法加载、接口与配置序列化。成功输出 `Method validation: passed.`。
`prepare` 下载并校验选定数据，不调用模型。归档型数据集可能需要下载完整压缩包；20 条不等于只下载 20 条对应的字节。

## 5. 逐组运行

```powershell
easyattrib run -c ww-all.yaml --resume auto
easyattrib run -c ww-step.yaml --resume auto
easyattrib run -c tt-binary.yaml --resume auto
easyattrib run -c tt-a2p.yaml --resume auto
easyattrib run -c te-echo.yaml --resume auto
```

逐条执行并查看结果。模型调用由服务商计费；20 条样本可能需要远多于 20 次请求。
出现认证或模型名错误时，先解决再运行下一组。
首次 `--resume auto` 创建运行，再次执行复用已保存进度。

## 6. 查看状态与恢复

```powershell
easyattrib status
easyattrib status runs/ww-all
easyattrib resume runs/ww-all
```

确需重试失败样本时执行 `easyattrib resume runs/ww-all --retry-failed`。
结果不确定的请求默认不会重发；只有接受可能重复计费才使用 `--replay-uncertain`。
退出码 0 表示成功，2 表示输入错误，3 表示仍有失败或不确定请求，130 表示中断。
开始运行后不要修改公共模型配置再尝试恢复；已有旧版本运行应保留原环境。

## 7. 看用量、比较和报告

```powershell
easyattrib usage runs
easyattrib metrics show runs/ww-all
easyattrib compare runs/ww-all runs/ww-step --out reports/whowhen.csv
easyattrib compare runs/tt-binary runs/tt-a2p --out reports/tracertraj.csv
easyattrib diff runs/ww-step runs/ww-all --out reports/whowhen-diff.html
easyattrib diff runs/tt-a2p runs/tt-binary --out reports/tracertraj-diff.html
easyattrib report runs/te-echo --out reports/echo.html
```

双击 reports 目录下的 HTML 查看。文件已存在时换名字，或明确加 `--force`。
比较 agent、step、joint accuracy，再结合有效率、失败、弃权、请求数、token 和耗时；unknown 不表示零费用。

不能把不同数据集的分数直接用于方法排名，也不能用 `compare runs` 混合三个数据集。
ECHO 没有同数据集对照，是这次五组分配的限制，不是方法限制。
20 条、一次重复是小规模体验，不是论文结果的精确复现。

## 8. 看同一个样本的不同预测

使用 `prepare --json` 获取样本 ID 后，用 `inspect` 查看同一条样本的推理过程与调用记录：

```sh
# macOS / Linux (需安装 jq，或直接查看 prepare --json 输出中的 sample_ids)
ID=$(easyattrib prepare -c ww-all.yaml --json | python -c "import json,sys; print(json.load(sys.stdin)['sample_ids'][0])")
easyattrib inspect runs/ww-all "$ID"
easyattrib inspect runs/ww-step "$ID"
easyattrib inspect runs/ww-all "$ID" --json > reports/one-sample.json
```

Windows PowerShell 等价写法：

```powershell
$data = easyattrib prepare -c ww-all.yaml --json | ConvertFrom-Json
$id = $data.sample_ids[0]
easyattrib inspect runs/ww-all $id
easyattrib inspect runs/ww-step $id
easyattrib inspect runs/ww-all $id --json | Set-Content -Encoding utf8 reports/one-sample.json
```

JSON 包含 prompt 和原始响应。优先寻找两种方法判断不同的样本，观察它们依据什么信息定位。

## 9. 可选进阶功能

```powershell
easyattrib metrics recompute runs/ww-all
easyattrib summarize runs/ww-all runs/ww-step --vary method --out reports/whowhen-summary.csv
easyattrib method prompts exported-prompts/a2p --method a2p
easyattrib method export exported-methods/a2p --method a2p
```

`metrics recompute` 从保存的预测和标签重新计算指标；不重新生成预测，正常运行后通常无需执行。
`summarize` 按明确允许变化的条件汇总，并计算各 repeat 的均值和样本标准差。单次重复时统计价值有限。
导出提示词后，可读 A2P 的推理框架。提示词里的 `{{...}}` 是程序填入的变量，必须保留；它与配置里的 `[Enter ...]` 不同。

All-at-Once 一次整体判断；Step-by-Step 逐步检查；Binary Search 缩小位置范围；A2P 用推理框架一次归因；ECHO 用多角色分析和置信度聚合。实际差异以保存的响应和用量为准。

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
