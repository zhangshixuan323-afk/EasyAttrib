# EasyAttrib M1 — 本地试用包

主交付入口已改为 https://github.com/zhangshixuan323-afk/EasyAttrib 的源码与 requirements 安装。
本 ZIP 是可选离线安装附件，使用相同的公共配置接口和算法。

这是提供给使用者的可安装交付包。不需要克隆源码，也不需要上传文件或启动 Web 服务。
运行用户自己配置的数据与模型服务，结果保存在本机。

## 1. 安装

以下命令用于 Windows PowerShell，不假设你已经安装 Python，也不要求你知道安装路径。
先解压整个交付包。打开解压后的文件夹，确认其中能看到 `wheels` 和 `user_project`。
在文件资源管理器的地址栏输入 `powershell` 并按 Enter，即可在该目录打开终端。

先检查 Python：

```powershell
python --version
```

如果显示 `Python 3.11` 或更高版本，使用下面的环境创建命令：

```powershell
python -m venv .venv
```

如果 `python` 找不到、打开商店或版本低于 3.11，再检查：

```powershell
py -3 --version
```

若该命令显示 Python 3.11 或更高版本，改用：

```powershell
py -3 -m venv .venv
```

两种方式选成功的一种即可。若都没有可用的 Python，从 [Python 官方下载页](https://www.python.org/downloads/windows/)安装 Python 3.11 或以上版本。
安装后关闭并重新打开终端，再从版本检查开始。不要继续运行失败步骤之后的命令。

确认独立环境已经创建成功：

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
```

两条都正常显示版本后，安装工具包：

```powershell
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheels easyattrib==0.1.0 easyattrib-echo==0.1.0
.\.venv\Scripts\python.exe -c "import easyattrib, easyattrib_echo; print('EasyAttrib', easyattrib.__version__, 'installed successfully')"
```

最后应显示 `EasyAttrib 0.1.0 installed successfully`。
这里的 `.venv` 是你刚创建的环境，不是预先假定存在的安装目录。
工具包从随包 wheel 安装，不访问 PyPI，也不需要激活环境。
当前实际验证平台为 Windows / Python 3.12；其他平台的安装指令需单独提供。

核心包与 ECHO 没有必需的第三方依赖。若使用 Parquet 文件，再安装可选依赖：

```powershell
.\.venv\Scripts\python.exe -m pip install "easyattrib[parquet]==0.1.0" --find-links wheels
```

Parquet 依赖下载需要网络。原始 JSON、JSONL 和已选 TracerTraj ZIP 不需要此依赖。

## 2. 准备真实数据

原始数据不随软件包分发。选择一个公开数据集下载到本机：

| 数据集 | 下载入口 | 传给工具包的路径 |
| --- | --- | --- |
| Who&When | [官方原始 JSON](https://huggingface.co/datasets/Kevin355/Who_and_When/tree/59b9fcba1aaed7bbf206b5f4d3c68b8face2f49c/Who%26When) | 含 Algorithm-Generated / Hand-Crafted JSON 的目录；也可以直接指定其中一个子集目录。 |
| TracerTraj | [官方 data-v1.0.0 发布](https://github.com/bingreeky/AgenTracer/releases/tag/data-v1.0.0) | 下载的 agentracer-data-v1.0.0.zip。程序只加载 test 文件。 |
| TraceElephant | [官方 data.zip](https://huggingface.co/datasets/TraceElephant/TraceElephant/tree/main) | 下载的 data.zip。文本范围需显式配置 on_error=exclude；不会静默剥离图像。 |

你可以使用已有的本地数据，不必重复下载。填写你自己的路径，不依赖开发者的历史实验目录。
Who&When 推荐原始 JSON，当前公开 Parquet 与原始 JSON 存在内容差异。
数据修订与已验证范围见 `guides/datasets.md`。

## 3. 编辑实验配置

打开 `user_project/experiment.json`。至少填写：

- `dataset.name` 与 `dataset.path`。
- `method`：random、all_at_once、step_by_step、binary_search、a2p 或 echo。
- 模型的 `model`、`base_url`、生成 `parameters`。
- `output`：本次实验使用的新目录。

所有相对路径以配置文件所在目录为基准。也可以填写绝对路径。
Windows JSON 路径可写成 `D:/my-data/Who&When`，避免反斜杠转义。
默认 `dataset.limit=5`，只选择加载顺序中的前 5 条；设为 null 才运行所选路径下的全部数据。
配置 `sample_ids` 时移除 `limit`。实际样本清单会写入运行记录。

使用真实模型时，在当前终端设置配置所指的环境变量：

```powershell
$env:EASYATTRIB_API_KEY = '你的密钥'
```

不要把密钥写入 JSON。Base URL 应包含供应商要求的 API 路径（例如 `/v1`），不包含 `/chat/completions`。
该入口适用于 Chat Completions 兼容服务。服务商不支持的参数会报错，不会静默替换。
如果先选 `random`，它在真实数据上运行随机归因，不需要模型配置或密钥。

## 4. 运行

```powershell
.\.venv\Scripts\python.exe user_project/run.py
```

也可指定另一份配置：

```powershell
.\.venv\Scripts\python.exe user_project/run.py user_project/another-experiment.json
```

这是使用安装包公共 Python API 的项目脚本，不会访问仓库源码路径。
结果目录包括 run.json、predictions.jsonl、calls.jsonl、metrics.json、report.csv 与 report.md。
检查 `metrics.json` 的 `status_counts` 判断成功、失败和未完成数量；不能只看程序有没有正常退出。
默认不调用模型的修复环节，也不自动压缩或截断过长输入。ECHO 保留其论文固有的分层处理。

## 5. 正常中断与恢复

在运行终端按 Ctrl+C。保留原配置和整个结果目录。
将同一配置文件的 `resume` 改为 true，然后重新运行第 4 步。
已完成样本会跳过；已经保存的模型响应会复用。

若中断发生在请求发出之后、响应保存之前，对应样本可能是 `uncertain`。
普通恢复不会自动重发未知请求。你确定要再次尝试时，再设置：

```json
"resume": true,
"retry_failed": true,
"replay_uncertain": true
```

重发未知请求可能再次计费。`retry_failed` 不是强制重新采样所有失败结果。
修改数据、模型、方法、seed 或生成参数时，请使用新结果目录，并将 resume 改回 false。

## 6. 查看、重算与比较

下面路径与命令以交付包根目录为当前目录：

```powershell
.\.venv\Scripts\python.exe user_project/results.py runs/a2p-first
.\.venv\Scripts\python.exe user_project/results.py runs/a2p-first --out runs/a2p-first/export.csv
```

这些操作不调用模型。单样本 ID 可以在 predictions.jsonl 中查到：

```powershell
.\.venv\Scripts\python.exe user_project/results.py runs/a2p-first --sample '实际样本ID'
```

将第二份配置的方法改为另一种 baseline，结果写入新目录，保持其余比较条件相同：

```powershell
.\.venv\Scripts\python.exe user_project/results.py runs/a2p-first runs/other-method --out runs/comparison.csv
```

不同数据、可见答案条件、模型或其他协议设置不会直接混排。

## 交付范围

此包包含两个 wheel、真实数据/模型配置模板、正常运行与结果处理脚本、使用说明和校验和。
不包含密钥、研究数据、历史运行结果、开发环境或 Web UI。
M1 已于 2026-11-04 按项目负责人决定结项；程序与离线验证为已有成果，真实模型效果验证和外部用户试用转为后续工作。
本地安装和试用无需上传。以后需要公共安装入口时，可以另行发布到 PyPI 或提供下载链接。
