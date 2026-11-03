# 从 GitHub 安装与使用

主交付方式为 GitHub 源码加 requirements。无需下载开发者的运行目录或配置文件。
Python API 是当前正式入口；CLI 与 Web UI 后续复用同一配置接口和实验内核。

## 检查前置工具

在 Windows PowerShell 中执行：

```powershell
git --version
python --version
```

需要 Git 和 Python 3.11+。没有 Git 时从 https://git-scm.com/downloads 安装。
没有可用 Python 时从 https://www.python.org/downloads/windows/ 安装，然后重新打开终端。
若 `python` 不可用而 `py -3 --version` 显示支持的版本，可用 `py -3` 创建环境。

## 获取与安装

先在你希望保存项目的父文件夹打开终端，然后执行：

```powershell
git clone https://github.com/zhangshixuan323-afk/EasyAttrib.git
cd EasyAttrib
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import easyattrib, easyattrib_echo; print('EasyAttrib', easyattrib.__version__)"
```

每一步成功后再继续。若使用 `py`，创建环境的一行替换为 `py -3 -m venv .venv`。
之后统一使用刚创建的 `.venv`，无需激活或猜测系统 Python 安装路径。
macOS/Linux 对应环境解释器为 `.venv/bin/python`。
可选 Parquet 依赖通过 `-r requirements-parquet.txt` 安装。JSON/JSONL 不需要额外依赖。

## 配置真实实验

从原发布方获取数据，参见 [数据说明](datasets.md)。
可以放到仓库的 `data/`，也可以使用你自己的绝对路径。

```powershell
Copy-Item configs/user-model.example.json configs/experiment.json
notepad configs/experiment.json
```

填写数据路径、方法、模型与 Base URL。默认 `limit=5`；设为 null 才使用全部样本。
路径相对于配置文件所在目录，所以 `../data/Who&When` 指向仓库的 `data/Who&When`。
`output` 同样按配置文件目录解析。密钥只从环境变量读取：

```powershell
$env:EASYATTRIB_API_KEY = '你的密钥'
.\.venv\Scripts\python.exe examples/configured_run.py configs/experiment.json
```

选择 `random` 可直接在真实数据上运行，无需模型密钥。其他方法需要显式模型配置。
结果目录包含配置、预测、调用记录、评分，以及 CSV/Markdown 报告。

## 恢复与复用

Ctrl+C 中断后，保留结果目录，将配置的 `resume` 改为 true，执行同一条命令。
未知请求结果不会自动重发。只有明确决定重新尝试时才设置 `retry_failed=true` 和 `replay_uncertain=true`。
新实验使用新输出目录。源码、依赖或配置变化后，旧运行可能拒绝恢复；不要在正在运行的实验中更新代码。

在自己的 Python 文件中，也可直接调用：

```python
from easyattrib import run_config, Results

result = run_config("configs/experiment.json")
print(result.table())
# Results("已有结果目录").rescore() 只做离线重算。
```

仓库示例与可选 wheel/ZIP 调用同一公共配置接口，不维护两套实现。
源码安装采用可编辑模式，修改源码会直接影响下一次运行。
