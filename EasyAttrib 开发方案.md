# EasyAttrib 开发方案

Nov 2, 2026 · @Zsx

## 产品目标

EasyAttrib 是一个失败归因实验工具：研究者接入自己的方法后，用一条命令在标准数据集上与 baseline 比较，并得到带配置、原始预测和开销记录的结果。

第一版只处理静态日志，首发数据集是 Who&When，首发 baseline 是 random、all-at-once、step-by-step 和 binary search。

用户的一次完整使用如下：

```bash
pip install easyattrib
export OPENAI_API_KEY=...

easyattrib data download whowhen
easyattrib run --dataset whowhen/algorithm --method all_at_once --model gpt-4o --reasoning none
easyattrib run --dataset whowhen/algorithm --method ./my_method.py --model gpt-4o --reasoning none
easyattrib compare runs/ --out report.md
```

产品围绕三项体验开发：

- **开始方便：** 安装并配置模型后，10 分钟内跑通一个 baseline。
- **修改方便：** 新方法只写一个文件；已有 baseline 可以导出后直接改 prompt、输入组织和搜索策略。
- **比较方便：** 所有方法共用同一套评测协议，结果可追溯、可复算。

## 研究者可以用它做什么

研究者可以用 EasyAttrib 完成一篇失败归因论文的完整实验：跑 baseline、改方法、接入自己的方法、控制开销、比较结果、分析错误，并导出论文表格。

| 研究者要做的事 | EasyAttrib 提供的功能 | 入口 | 版本 |
| --- | --- | --- | --- |
| 跑通已有方法 | 在 Who&When 上运行 random、all-at-once、step-by-step、binary search | `easyattrib run` | v0.1 |
| 设定实验条件 | 选择子集、是否提供任务答案、模型、reasoning 强度、重复次数和 seed | 命令行参数或 YAML | v0.1 |
| 改已有方法 | 导出 baseline，改 prompt、输入组织、搜索策略和输出解析 | `easyattrib eject` | v0.1 |
| 接入自己的方法 | 用一个 Python 文件接入，或上传 zip 并指定运行指令 | `easyattrib new`、`easyattrib validate` | v0.1 |
| 先估算再花钱 | 估算调用次数、token 和费用，设置预算上限 | `easyattrib estimate` | v0.1 |
| 安心跑大实验 | 自动缓存、断点续跑、失败重试、并发执行，并记录失败样本 | `easyattrib run --resume` | v0.1 |
| 比较多个方法 | 生成 Agent 与 Step 准确率、±k 容差、coverage、token、费用、耗时和置信区间对比表 | `easyattrib compare` | v0.1 |
| 分析方法错在哪里 | 查看单样本的轨迹、标签、预测、原始模型响应和失败原因 | `easyattrib inspect` | v0.1 |
| 写论文 | 导出 Markdown、CSV 和 LaTeX 表格 | `easyattrib compare --out` | v0.1 |
| 复现和分享实验 | 保存完整配置、原始预测和调用记录，其他人无需调用模型即可重算指标 | `runs/<run_id>/` | v0.1 |
| 训练自己的方法 | 使用固定 train/dev/test 划分，并在测试时隐藏标签 | `fit()` 或 `train_entry` | v0.2 |
| 换数据集评测 | 在多个 benchmark 上用同一方法做实验，也可以写 adapter 接入自己的数据 | `--dataset` | v0.2 |
| 不配环境直接使用 | 在网页上传 zip、选择实验条件、查看进度和报告 | Web 平台 | v1.0 |
| 公开展示结果 | 把平台实际运行的结果提交到排行榜 | Web 平台 | v1.0 |

当前范围是对已有静态日志做归因，不包含重新执行智能体系统或在线调试。

## 架构总览

EasyAttrib 分四层：最内层是核心契约，第二层是运行引擎，第三层是可插拔组件，最外层是用户接口。

&#91;embedded content: EasyAttrib 分层架构 · 4 层\]

一次实验从外向内执行：接口生成 `RunSpec`，Runner 调用 Attributor，Attributor 通过 LLM Gateway 调用 Backbone，结果写入 `RunRecord` 后由 `score()` 计分。

分层遵守三条规则：

- 所有组件通过核心契约通信，不直接读取彼此的内部数据。
- 所有模型调用都经过 LLM Gateway，zip 方法只拿到临时 token。
- 方法运行时拿不到 `Label`，标签只在评分阶段加载。

## 最内层：核心契约

最内层是四个数据契约加一个确定性评分函数。它们不依赖网络、模型和具体数据集，其余所有部分都围绕它们构建。

### Trajectory 与 Label

`Trajectory` 是方法能看到的全部输入，`Label` 是只有评测器能看到的答案。两者分文件存放，防止标签进入方法。

```python
@dataclass(frozen=True)
class Step:
    index: int              # 从 0 开始
    agent: str              # 规范化后的 agent 名
    raw_agent: str          # 数据集原始名称
    content: str
    meta: dict

@dataclass(frozen=True)
class Trajectory:
    id: str                 # 例如 whowhen/algorithm/91
    dataset: str
    subset: str
    question: str
    steps: tuple[Step, ...]
    final_answer: str | None    # reveal_gt=false 时为 None
    system_prompts: dict | None
    meta: dict

@dataclass(frozen=True)
class Label:
    agent: str
    step: int
    reason: str | None
```

### Prediction

`Prediction` 是所有方法的统一输出。`agent` 和 `step` 可以为空，空值按失败样本计分。

```python
@dataclass
class Prediction:
    agent: str | None
    step: int | None
    reason: str | None = None
    ranking: list[dict] | None = None   # 可选，用于 top-k 指标
    extra: dict = field(default_factory=dict)
```

### EvalProtocol

`EvalProtocol` 定义“什么结果可以直接比较”。所有字段的 hash 就是 `protocol_id`，`compare` 只直接比较相同 `protocol_id` 的结果。

| 字段 | Who&When 默认值 | 作用 |
| --- | --- | --- |
| `dataset_version` | 数据文件 hash | 定位数据版本 |
| `subset` | `algorithm` 或 `handcrafted` | 限定子集 |
| `split` | `all` | 训练型方法使用 `test` |
| `reveal_gt` | `true` 或 `false` | 决定方法能否看到任务最终答案 |
| `scorer` | `canonical` | 复现论文数字时用 `official` |
| `step_base` | `0` | 固定 step 编号起点 |
| `missing_policy` | `count_wrong` | 失败或无预测按错误计分 |
| `metrics` | agent、step、step±k、coverage | 固定指标集合 |

### score()

`score()` 是纯函数，相同输入必须得到相同分数。它不读网络，也不调用模型。

```python
def score(preds: dict[str, Prediction],
          labels: dict[str, Label],
          protocol: EvalProtocol) -> Metrics: ...
```

评分规则固定为：

- agent 和 step 独立计分，不用其中一个推出另一个。
- 分母为协议内全部样本，`coverage` 单独报告。
- `canonical` 打分器先规范化 agent 名，例如把 `Orchestrator (thought)` 归到 `Orchestrator`，并完整保留 `Blu-Ray_Expert`。
- `official` 打分器与 Who&When 官方脚本逐条一致，只用于复现。

### RunRecord

`RunRecord` 是一次实验的标准目录。只要目录完整，就能在不调用模型的情况下重算指标并生成报告。

```text
runs/<run_id>/
├── config.yaml        # 完整配置、代码版本、数据与 prompt 的 hash
├── predictions.jsonl  # 每个样本一行，边跑边写
├── llm_calls.jsonl    # 原始请求、响应、token、费用、耗时、重试、缓存命中
├── failures.jsonl     # 失败样本、原因、traceback
├── metrics.json       # 指标与 protocol_id
└── report.md
```

## 第二层：运行引擎

运行引擎负责把一份配置可靠地执行成 `RunRecord`。它由 Runner、LLM Gateway、Recorder 和 Report 四部分组成。

### Runner

Runner 是实验的主循环：

1. 解析配置，生成 `run_id` 和 `protocol_id`。
2. 加载 `Trajectory`，不加载 `Label`。
3. 读取已有 `predictions.jsonl`，跳过已完成样本。
4. 按并发数分发样本，调用方法，并执行样本超时。
5. 每完成一个样本就原子写入预测或失败记录。
6. 全部结束后加载 `Label`，调用 `score()`，生成报告。

重复实验通过 `repeats` 控制，每次使用独立 seed 并写入独立子目录。

### LLM Gateway

LLM Gateway 是所有模型调用的唯一出口。它对内提供 `llm.chat()`，对外提供 OpenAI 兼容的 `/v1/chat/completions`，两条路径进入同一条处理链。

处理顺序是：查缓存、检查预算、限流、调用 Backbone、重试、写入 `llm_calls.jsonl`。因此，单文件方法和 zip 方法都会自动获得缓存、续跑和开销统计。

缓存键由 `provider、model、messages、temperature、max_tokens、reasoning、repeat_index` 计算。包含 `repeat_index` 是为了让多次重复互相独立，而不是命中同一条缓存。

### 失败处理

| 失败类型 | 处理方式 | 样本状态 |
| --- | --- | --- |
| 限流或网络错误 | 指数退避重试 | 重试后仍失败则为 `llm_failed` |
| 模型返回无法解析 | 由方法按配置重试 | `parse_failed` |
| 方法抛出异常 | 记录 traceback 并继续下一样本 | `method_failed` |
| 样本超时 | 终止该样本并继续 | `timeout` |
| 预算耗尽 | 安全停止，待用户增加预算后续跑 | `budget_stopped` |

### Recorder 与开销估算

Recorder 以追加方式写入 JSONL，每条 LLM 记录包含样本 ID、消息 hash、原始响应、输入输出 token、reasoning token、费用、耗时、重试次数和缓存命中情况。

正式运行前，`easyattrib estimate` 使用 mock Backbone 模拟调用并统计输入 token，给出上下界。按字符数除以 4 粗算，Who&When Hand-Crafted 上的 step-by-step 最坏约 4190 万输入 token，是 all-at-once 的约 43 倍。

### Report

Report 只读 `RunRecord`，不调用模型。它输出准确率、±k 容差、coverage、token、费用、耗时、配对置信区间和分子集结果，支持 Markdown、CSV 和 LaTeX。

## 第三层：可插拔组件

组件层有四类扩展点：Dataset、Attributor、Backbone 和 Scorer。新增任意一类都不应修改 Runner 或核心契约。

### Dataset

每个数据集实现一个 adapter，把原始数据转换成 `Trajectory` 和 `Label`。

```python
class DatasetAdapter(Protocol):
    name: str
    version: str

    def download(self, root: Path) -> None: ...
    def load(self, subset: str, reveal_gt: bool) -> list[Trajectory]: ...
    def labels(self, subset: str) -> dict[str, Label]: ...
    def splits(self) -> dict | None: ...
```

### Attributor

所有归因方法实现同一个接口。training-free 方法只需实现 `attribute()`，训练型方法额外实现 `fit()`。

```python
class Attributor:
    def setup(self, ctx: RunContext) -> None: ...
    def fit(self, train: list[tuple[Trajectory, Label]], llm: LLM) -> None: ...
    def attribute(self, traj: Trajectory, llm: LLM) -> Prediction: ...
```

首批 baseline 都拆成四个可替换部分：`prompt`、`formatter`、`search` 和 `parser`。研究者可以通过配置替换，也可以导出完整代码后修改。

| Baseline | 搜索方式 | 需要 LLM | 其他说明 |
| --- | --- | --- | --- |
| `random` | 随机选择 agent 和 step | 否 | 用于测试和基线下界 |
| `all_at_once` | 一次阅读完整轨迹 | 是 | 优先实现 |
| `step_by_step` | 逐步判断，遇到错误即停 | 是 | 支持无预测时的回退策略 |
| `binary_search` | 逐步对半缩小区间 | 是 | 模糊回答时使用固定 seed |

### Backbone

Backbone 只负责把统一请求转成具体模型调用。缓存、记录和预算都留在 LLM Gateway。

```python
class Backbone(Protocol):
    def complete(self, request: LLMRequest) -> LLMResponse: ...
```

首批实现包括 `mock`、`litellm` 和 `openai_compatible`。其中 `litellm` 负责云端模型，`openai_compatible` 负责 vLLM 等自托管模型。

模型能力集中写在 `registry.yaml`：

```yaml
gpt-4o:
  backend: litellm
  reasoning: [none]
  price_per_mtok:
    input: <填入>
    output: <填入>
  price_as_of: <填入日期>
```

用户选择 `reasoning: none|low|medium|high|max`。模型不支持所选强度时直接报错，并在运行记录中同时保存请求值和实际生效值。

### Scorer

Scorer 是 `score()` 的具体策略。首批提供 `official` 和 `canonical`，后续指标通过 `@register_metric` 扩展，例如 top-k agent accuracy。

四类组件都通过统一注册表挂载：

```python
@register_dataset("whowhen")
@register_method("all_at_once")
@register_backbone("litellm")
@register_scorer("canonical")
```

## 最外层：用户接口

用户通过五个入口使用 EasyAttrib，所有入口最终都生成同一个 `RunSpec`，并交给同一个 Runner。

| 接口 | 使用者 | 用途 | 上线阶段 |
| --- | --- | --- | --- |
| CLI | 所有研究者 | 下载数据、运行实验、生成报告 | M0 |
| YAML 配置 | 批量实验用户 | 保存和分享完整实验 | M0 |
| Python API | 在 notebook 或脚本中集成的用户 | 以代码运行和读取结果 | M2 |
| 方法 SDK | 方法开发者 | 以单文件或 zip 接入方法 | M3 |
| Web 平台 | 不想配置环境的用户 | 上传方法、发起实验、查看排行榜 | M6 |

### CLI

| 命令 | 作用 |
| --- | --- |
| `easyattrib doctor` | 检查 Python、数据、API key 和模型连通性 |
| `easyattrib data download whowhen` | 下载数据集并计算 hash |
| `easyattrib run` | 运行实验，支持命令行参数或 `-c config.yaml` |
| `easyattrib run --resume <run_id>` | 从已有运行目录继续 |
| `easyattrib estimate` | 运行前估算调用次数、token 和费用 |
| `easyattrib compare runs/` | 生成对比报告 |
| `easyattrib inspect <run_id> <sample_id>` | 查看单样本的预测、调用和错误原因 |
| `easyattrib new my_method` | 生成方法模板 |
| `easyattrib eject all_at_once` | 把 baseline 导出到本地后修改 |
| `easyattrib validate my_method.zip` | 用 mock 模型校验方法包 |

### YAML 配置

```yaml
experiment: whowhen_gpt4o
dataset:
  name: whowhen
  subset: algorithm
protocol:
  reveal_gt: true
  scorer: canonical
methods:
  - all_at_once
  - step_by_step
  - binary_search
  - ./my_method.py
model:
  name: gpt-4o
  reasoning: none
  temperature: 0
  max_tokens: 1024
run:
  repeats: 3
  concurrency: 8
  max_usd: 50
  seed: 42
```

API key 只从环境变量读取，不写入配置或运行目录。

### Python API

```python
from easyattrib import Experiment

experiment = Experiment.from_config("configs/quickstart.yaml")
result = experiment.run()

print(result.table())
result.save_report("report.md")
```

### 单文件方法

方法开发者只需实现 `attribute()`。

```python
from easyattrib import Attributor, Prediction, register_method

@register_method("my_method")
class MyMethod(Attributor):
    def attribute(self, traj, llm):
        text = llm.chat([{"role": "user", "content": build_prompt(traj)}])
        return Prediction(agent=parse_agent(text), step=parse_step(text))
```

```bash
easyattrib run --method ./my_method.py --dataset whowhen/algorithm --model gpt-4o
```

### zip 方法

zip 适合有复杂依赖、已有代码或非 Python 实现的方法。压缩包根目录必须有 `easyattrib.yaml`。

```text
my_method.zip
├── easyattrib.yaml
├── run.py
└── requirements.txt
```

```yaml
name: my_method
setup: pip install -r requirements.txt
entry: python run.py --input {input} --output {output}
train_entry: python train.py --train {train_input} --output {model_dir}  # 可选
needs_gpu: false
timeout_s: 7200
```

平台向方法提供以下运行环境：

- `{input}`：不含标签的 `input.jsonl`，一行一个 `Trajectory`。
- `{output}`：方法逐行追加 `predictions.jsonl`。
- `OPENAI_BASE_URL` 和 `OPENAI_API_KEY`：指向本次运行的 LLM Gateway，密钥只是临时 token。
- `EASYATTRIB_MODEL`、`EASYATTRIB_REASONING`、`EASYATTRIB_SEED`：本次实验参数。

输出每行格式如下：

```json
{"id": "whowhen/algorithm/91", "agent": "Blu-Ray_Expert", "step": 3, "reason": "..."}
```

续跑时，平台只把未完成样本放入 `{input}`，并由 Gateway 缓存复用已完成的模型请求。

### Web 平台

Web 端是 CLI 的外层包装，首版用 Gradio 实现。页面包括新建实验、运行进度、对比报告、轨迹查看器和排行榜。

上传代码在 Docker 沙箱中运行：默认断网，只能访问 Gateway，并限制 CPU、内存、时长和预算。

## 代码仓库结构

仓库按分层组织，`core/` 不导入其他业务目录。

```text
EasyAttrib/
├── easyattrib/
│   ├── core/                 # 最内层：契约和确定性评分
│   │   ├── schema.py          # Trajectory、Label、Prediction
│   │   ├── protocol.py        # EvalProtocol、protocol_id
│   │   ├── record.py          # RunRecord 目录格式
│   │   └── score.py
│   ├── engine/               # 运行引擎
│   │   ├── runner.py
│   │   ├── gateway.py
│   │   ├── cache.py
│   │   ├── recorder.py
│   │   ├── estimate.py
│   │   └── external.py        # zip 与子进程执行
│   ├── components/           # 可插拔组件
│   │   ├── registry.py
│   │   ├── datasets/whowhen.py
│   │   ├── methods/
│   │   │   ├── base.py
│   │   │   ├── random.py
│   │   │   ├── all_at_once.py
│   │   │   ├── step_by_step.py
│   │   │   └── binary_search.py
│   │   ├── backbones/{mock,litellm,openai_compatible}.py
│   │   ├── backbones/registry.yaml
│   │   └── scorers/{official,canonical}.py
│   ├── report/               # 对比、统计、导出
│   └── interfaces/           # 最外层
│       ├── cli.py
│       ├── api.py
│       └── web/app.py
├── configs/quickstart.yaml
├── templates/{method_file,method_zip}/
├── examples/
├── notebooks/
├── tests/
├── docs/
├── Dockerfile
├── pyproject.toml
└── README.md
```

## 逐步开发路线

开发顺序是先打通最小链路，再复现 baseline，然后加固运行层和方法接入，最后扩展到训练型方法和 Web 平台。

&#91;embedded content: 开发路线 · 8 个阶段，4 个关卡\]

| 阶段 | 开发内容 | 验收标准 |
| --- | --- | --- |
| M0 最小链路 | 核心契约、Who&When adapter、`mock`、`random`、`all_at_once`、Runner、`easyattrib run` | `--limit 5` 生成完整运行目录，没有 API key 时 mock 也能跑通 |
| M1 官方复现 | `step_by_step`、`binary_search`、`official` 和 `canonical` 打分器、重复实验 | `official` 分数与官方脚本一致；3 次均值在论文值 ±5 个百分点内，方法排序一致 |
| M2 可靠运行 | LLM Gateway、缓存、续跑、重试、预算、`estimate`、reasoning 配置、Python API | 中途强杀后重跑，不重复付费，最终结果一致 |
| M3 方法接入 | 单文件方法、zip 方法、`new`、`eject`、`validate`、模板和示例 | 未参与开发的同学 30 分钟内完成接入 |
| M4 对比发布 | `compare`、置信区间、错误样本查看、文档、notebook、Docker、PyPI | 2–3 位外部研究者完成真实对比，并愿意再次使用 |
| M5 扩展方法 | 固定数据划分、`fit()`、hybrid、训练型方法、新增数据集 adapter | 新数据集只写 adapter，新方法不改核心代码 |
| M6 Web 平台 | Gradio 页面、任务队列、Docker 沙箱、轨迹查看器、排行榜 | 新用户从上传 zip 到拿到报告，全程无需开发者介入 |
| M7 生态运营 | 方法支持矩阵、教程、贡献流程、社区 PR、工具论文 | 每个新增方法都带配置、复现结果和 Quick Start |

M1 的复现目标来自 Who&When 论文表 1，设置为 with GT、GPT-4o，单位为百分比。

| 方法 | Algorithm-Generated Agent | Algorithm-Generated Step | Hand-Crafted Agent | Hand-Crafted Step |
| --- | --- | --- | --- | --- |
| all-at-once | 54.33 | 12.50 | 55.17 | 5.26 |
| step-by-step | 35.20 | 25.51 | 34.48 | 7.02 |
| binary search | 44.13 | 23.98 | 51.72 | 6.90 |

复现时逐字保留官方 prompt，并为模型版本、seed 和原始响应建立记录。如果未达标，先记录差异，不改变协议来追赶数字。

## 第一周开发清单

第一周只完成 M0 和 M1 的前半部分，先用 mock 打通完整链路，再接真实模型。

- [ ] 建立 `pyproject.toml`、包目录和 `easyattrib` CLI 入口
- [ ] 实现 `core/schema.py`、`core/protocol.py`、`core/record.py`
- [ ] 实现 Who&When adapter，分别处理 Algorithm-Generated 的 `name` 和 Hand-Crafted 的 `role`
- [ ] 实现 `official` 与 `canonical` 打分器，并为 `Blu-Ray_Expert`、`Orchestrator (thought)` 写测试
- [ ] 实现 `mock` 和 `random`，在不调用模型时生成完整 `RunRecord`
- [ ] 实现 Runner 主循环和 `predictions.jsonl` 追加写入
- [ ] 实现 `all_at_once`，先用 mock 验证 prompt 与解析
- [ ] 接入一个真实模型，跑通 `--limit 5`
- [ ] 用同一批预测对照 Who&When 官方 `evaluate.py`，确保 `official` 分数一致

## 待验证事项

- [ ] 实测 LiteLLM 对目标模型的 `reasoning_effort` 映射，并确认是否返回独立 reasoning token。LiteLLM 必须固定已核验版本，避开 1.82.7 和 1.82.8。
- [ ] 确认 GPT-4o 复现实验使用的具体模型版本和供应商。
- [ ] 确认 AgenTracer、FAMAS 等方法的代码与权重是否公开，再决定 M5 接入顺序。
- [ ] 确认 Who&When 数据的分发条款，默认只提供下载脚本，不在仓库中复制数据。

## Sources

- [Who&When 官方仓库](https://github.com/ag2ai/Agents_Failure_Attribution)
- [Who&When 论文](https://arxiv.org/pdf/2505.00212)
- [Who&When 数据集](https://huggingface.co/datasets/Kevin355/Who_and_When)
- [LiteLLM reasoning 文档](https://docs.litellm.ai/docs/reasoning_content)
- [LiteLLM 2026 年 3 月安全公告](https://docs.litellm.ai/blog/security-update-march-2026)
- [AgenTracer 论文](https://arxiv.org/abs/2509.03312)
- [FAMAS 论文](https://arxiv.org/abs/2509.13782)
