"""Build bilingual API references and require callable documentation."""

import ast
import importlib
import inspect
import re
import sys
from dataclasses import is_dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".tools")]

# Each entry gives purpose and output. Signatures/defaults come from the implementation.
NOTES = {}


def note(names, purpose, output):
    """Register bilingual purpose and return-value descriptions for API objects."""
    for name in names.split():
        NOTES[name] = (purpose, output)


note(
    "Experiment.from_config",
    (
        "读取 JSON/YAML 或字典\uff0c校验并准备数据\uff1b不调用归因模型。 / Load "
        "configuration, validate and prepare data; no attribution model call."
    ),
    "Experiment\uff1b已绑定 output。 / Experiment with output bound.",
)
note(
    "Experiment.open",
    (
        "打开已有 run.json\uff0c不加载方法代码或调用模型。 / Open saved metadata "
        "without loading method code or calling a model."
    ),
    (
        "Experiment\uff1b元数据句柄\uff0cresume 时重建组件。 / Metadata handle; "
        "resume reconstructs components."
    ),
)
note(
    "Experiment.status",
    (
        "读取当前进度\uff0c按 display 决定是否输出。 / Read progress and "
        "optionally print it."
    ),
    (
        "dict\uff1astate、样本计数、progress_percent、响应计数、partial_record、l"
        "ast_updated\uff1b未启动时只有 state/output。 / State dictionary; "
        "not_started has only state/output."
    ),
)
note(
    "Experiment.run Experiment.resume Experiment._run ConfiguredExperiment.run",
    (
        "执行或恢复实验\uff0c验证指纹\uff0c保存逐样本结果、模型账本与报告\uff1b可"
        "能调用 API。 / Execute or resume, verify fingerprints and save "
        "predictions, calls and reports; may call APIs."
    ),
    (
        "Results。错误配置、冲突写入或不兼容恢复会抛异常\uff1b样本错误写入记录。 "
        "/ Results; setup conflicts raise; sample errors are recorded."
    ),
)
for entry in ("Experiment.run", "Experiment.resume", "ConfiguredExperiment.run"):
    purpose, output = NOTES[entry]
    NOTES[entry] = (
        purpose,
        output
        + (
            " Ctrl+C 时抛 SystemExit(130)\uff0c停止程序且不显示调用栈\uff1b保留断"
            "点。 / Ctrl+C raises SystemExit(130), stopping the program without "
            "a traceback and retaining checkpoints."
        ),
    )
note(
    "Experiment._report_progress",
    (
        "根据当前状态更新内置进度或调用用户回调。 / Update progress or invoke "
        "the supplied callback."
    ),
    "None\uff1b有终端或回调副作用。 / None; terminal/callback side effects.",
)
note(
    "Experiment._metrics",
    (
        "用 known 中的最新记录逐 repeat 评分\uff0c写入 metrics.json。 / Score "
        "latest known rows per repeat and write metrics.json."
    ),
    "None\uff1b写文件。 / None; writes a file.",
)
note(
    "Results.predictions",
    (
        "读取每个 repeat/sample 最后一条预测。 / Read the latest prediction for "
        "each repeat/sample."
    ),
    (
        "list[dict]\uff1b每项含 sample_id、repeat、status、prediction、error、ela"
        "psed_seconds。 / Latest result rows."
    ),
)
note(
    "Results.rescore",
    "校验输入与标签快照并离线重算。 / Verify snapshots and rescore offline.",
    (
        "dict\uff1aformat_version、protocol_id、repeats\uff1b同时写 "
        "metrics.json。 / Metric record; also writes metrics.json."
    ),
)
note(
    "Results.usage",
    "汇总调用账本\uff1b不调用模型。 / Summarize the call ledger without model calls.",
    (
        "dict\uff1a调用次数、完成响应、不确定调用、token、耗时、费用\uff1b未知值"
        "为 None。 / Usage dictionary; unknown values are None."
    ),
)
note(
    "Results.table",
    (
        "校验快照并复用指标\uff1b预测变化时重算\uff0c不写文件。 / Verify "
        "snapshots and reuse metrics; recompute on prediction changes without "
        "writing files."
    ),
    (
        "list[dict]\uff1a数据/方法身份、准确率、MAE、有效数量、容差指标及协议 "
        "ID。 / Metric rows with identities, accuracy, MAE, coverage and "
        "tolerances."
    ),
)
note(
    "Results.inspect",
    (
        "关联一个 sample/repeat 的证据、标签和调用。 / Join a sample/repeat with "
        "evidence, labels and calls."
    ),
    (
        "dict\uff1acase、gold、prediction、correct、calls\uff1b不存在时 "
        "KeyError。 / Joined record; missing sample raises KeyError."
    ),
)
note(
    "Results.save_report",
    (
        "按扩展名输出当前指标表。 / Export the current metric table according to "
        "extension."
    ),
    (
        "None\uff1b写 .csv 或 .md\uff0c不包含长预测。 / None; writes "
        "CSV/Markdown metrics, not detailed predictions."
    ),
)
note(
    "Results.save_attempt_report",
    (
        "创建唯一文件名的完整报告\uff0c先指标后逐样本预测。 / Create a uniquely "
        "named report with metrics before predictions."
    ),
    "Path\uff1a新报告路径\uff1b写入 reports/。 / New report path under reports/.",
)
note(
    "Results.save_html",
    (
        "生成独立离线 HTML\uff0c可与另一个 run 对照。 / Export self-contained "
        "HTML with an optional baseline comparison."
    ),
    (
        "Path\uff1b包含轨迹、标签、预测和调用\uff1b拒绝活动写入。 / Report path; "
        "includes evidence and calls; rejects active writers."
    ),
)
note(
    "summarize",
    (
        "按显式变化变量汇总实验\uff0c固定评测条件必须一致。 / Summarize explicit "
        "experimental variables while enforcing fixed evaluation conditions."
    ),
    (
        "list[dict]\uff1a按条件分组的均值、样本标准差和状态计数。 / Conditions, "
        "means, sample standard deviations and status counts."
    ),
)
note(
    "Case.visible SingleErrorTask.input",
    (
        "按 reveal_answer 选择是否公开任务参考答案\uff1b归因标签始终不进入 "
        "Case。 / Control task-reference visibility; attribution labels never "
        "enter Case."
    ),
    (
        "Case。input 在要求参考答案但缺失时抛 ValueError。 / Case; input rejects "
        "missing required reference answers."
    ),
)
note(
    "Dataset.subset",
    (
        "按给定 ID 顺序选择样本及标签\uff0c不修改原对象。 / Select cases and "
        "labels in ID order without mutating the original."
    ),
    (
        "Dataset\uff1b空、重复或不存在的 ID 报错。 / Dataset; empty, duplicate "
        "or missing IDs raise."
    ),
)
note(
    "Prediction.abstain",
    "创建明确弃权的预测。 / Construct an abstention.",
    'Prediction(status="abstained")。',
)
note(
    "Method.predict predict",
    (
        "执行当前方法\uff0c使用 case 的公开证据与 ctx 的模型调用/随机数。 / Run "
        "this method with public evidence and context calls/RNG."
    ),
    (
        "Prediction\uff1b可为有效归因或弃权。Method 本身只是接口约定。 / "
        "Prediction or abstention; Method is a protocol only."
    ),
)
note(
    "__post_init__",
    (
        "构造后自动校验字段并规范化容器\uff1b通常无需手工调用。 / Validate "
        "fields and normalize containers after construction."
    ),
    "None\uff1b非法设置抛 ValueError 或 TypeError。 / None; invalid settings raise.",
)
note(
    "default_prompts prompt_templates",
    (
        "读取当前方法的模板。default_prompts 返回默认值\uff1bprompt_templates "
        "合并用户覆盖。 / Read defaults or effective prompt templates with "
        "overrides."
    ),
    (
        "dict[str, str]\uff1a槽名到模板文本\uff1brandom 为空。 / "
        "Slot-to-template mapping; empty for random."
    ),
)
note(
    "prompt_variables prompt_variables_for",
    (
        "列出整个方法或指定槽允许的双花括号变量。 / List allowed double-brace "
        "variables for the method or slot."
    ),
    (
        "set[str]\uff1b字面量槽返回空集合。 / Variable names; literal slots "
        "return an empty set."
    ),
)
note(
    "prompt",
    (
        "将 values 一次性填入指定槽\uff0c不重新解析轨迹里的花括号。 / Substitute "
        "a slot once; do not reinterpret braces inside trace text."
    ),
    (
        "str\uff1b缺少变量或槽名无效时报错。 / Rendered text; invalid/missing "
        "fields raise."
    ),
)
note(
    "configuration",
    (
        "返回影响行为的可序列化设置\uff0c用于记录和恢复检查\uff1b模型配置不含密钥"
        "。 / Return serializable behavioral settings for records/recovery; "
        "model settings exclude keys."
    ),
    (
        "dict\uff1b方法保存参数、有效 prompt、哈希和来源\uff0c模型保存服务配置。 "
        "/ Configuration dictionary appropriate to the component."
    ),
)
note(
    "with_overrides",
    (
        "创建新的方法对象\uff0c合并 prompt/参数覆盖并记录来源。 / Create a new "
        "method with overrides and origin metadata."
    ),
    (
        "与原对象同类型的方法实例\uff1b原对象不变。 / Same method type; original "
        "unchanged."
    ),
)
note(
    "format_trace",
    (
        "把事件组织为方法所需文本\uff0c可限制区间或显示编号。 / Render events as "
        "method evidence, optionally by interval or numbering."
    ),
    "str\uff1b保留选定事件的完整文本。 / Text retaining selected events.",
)
note(
    "build_messages",
    (
        "把模板、问题、可见参考答案和轨迹组装成 API 消息。 / Assemble templates "
        "and visible evidence into API messages."
    ),
    (
        "list[dict]\uff1a通常为 system 和 user 消息\uff1b此函数不发送请求。 / "
        "Messages; no request is sent."
    ),
)
note(
    "AllAtOnce.parse A2P.parse",
    (
        "解析 Agent Name、Step Number、Reason for Mistake\uff0c并映射原始事件 "
        "ID。 / Parse attribution fields and map the step to its native event ID."
    ),
    (
        "Prediction\uff1b格式或编号无效时 ParseError。 / Prediction; invalid "
        "output raises ParseError."
    ),
)
note(
    "StepByStep.parse",
    (
        "判断回答是否以 1. yes 或 1. no 开头\uff1b根据配置处理其他文本。 / "
        "Recognize the official yes/no prefix and handle other text by policy."
    ),
    (
        "True / False / None\uff1b严格模式可抛 ParseError。 / Decision or "
        "unknown; strict mode raises."
    ),
)
note(
    "BinarySearch.parse",
    (
        "优先识别 upper half\uff0c再识别 lower "
        "half\uff1b其他回答按策略随机或报错。 / Prefer upper half, then lower "
        "half; otherwise use configured fallback."
    ),
    (
        "tuple[bool, bool]\uff1a(选择上半区, 是否模糊回退)。 / (select_upper, "
        "used_ambiguous_fallback)."
    ),
)
note(
    "Echo.prepare_context",
    (
        "构建 ECHO 分层证据\uff0c并保留公开上下文与原始步骤映射。 / Build "
        "hierarchical evidence and preserve public context/native step mapping."
    ),
    "dict\uff1atext、question、final_answer、reference_answer、eligible、metadata。",
)
note(
    "Echo.parse",
    (
        "解析并检查 ECHO 指定阶段的 JSON 分析结果。 / Parse and validate a "
        "phase-specific ECHO analysis."
    ),
    (
        "dict\uff1bJSON、候选或置信度不合法时报错。 / Analysis dictionary; "
        "malformed data raises."
    ),
)
note(
    "Echo.aggregate",
    (
        "分别聚合 agent/step 阶段投票\uff0c再组合结果。 / Aggregate agent/step "
        "votes independently and combine them."
    ),
    (
        "dict\uff1aok、归因结果、投票和一致性信息。 / Consensus dictionary with "
        "attribution and consistency details."
    ),
)
note(
    "SingleErrorTask.from_record",
    (
        "读取历史任务配置\uff1b忽略已删除的 profile 标签。 / Read historical "
        "task settings and ignore removed profile labels."
    ),
    "SingleErrorTask。",
)
note(
    "SingleErrorTask.normalize",
    (
        "去除名字首尾空白并应用显式别名。 / Strip actor whitespace and apply "
        "explicit aliases."
    ),
    "str\uff1a规范化名字。 / Normalized actor name.",
)
note(
    "SingleErrorTask.validate",
    (
        "检查返回类型、状态、可归因 actor 和原始事件 ID。 / Validate prediction "
        "type, status, actor and attributable event."
    ),
    (
        "str\uff1aok、abstained 或 invalid_prediction\uff1b错误返回类型/状态抛 "
        "ValueError。"
    ),
)
note(
    "SingleErrorTask.score",
    (
        "按固定样本分母评分\uff1bMAE 只用有效预测\uff0c距离使用事件顺序。 / "
        "Score with a fixed sample denominator; MAE uses valid predictions and "
        "event-order distances."
    ),
    (
        "dict\uff1an、status_counts、准确率、MAE/MAE N、±1/3/5 和配置的 ±k。 / "
        "Metrics and coverage."
    ),
)
note(
    "OpenAICompatibleModel._validate_parameters",
    (
        "检查参数可序列化\uff0c禁止把凭证或传输字段伪装成生成参数。 / Validate "
        "serializability and reject credentials/transport fields in generation "
        "parameters."
    ),
    "None\uff1b非法值抛 ValueError/TypeError。",
)
note(
    "credential",
    (
        "从环境变量、内存或私有 backbone 文件取得密钥。不要打印返回值。 / "
        "Resolve the key from environment, memory or private file. Never print "
        "it."
    ),
    "str\uff1a密钥\uff1b没有可用凭证时为空字符串。 / Key or empty string.",
)
note(
    "ensure_credentials",
    (
        "缺少凭证时在交互终端提示输入\uff1b非交互环境明确报错。 / Prompt "
        "interactively when needed; reject missing credentials in noninteractive "
        "execution."
    ),
    (
        "None\uff1b可更新内存凭证\uff0c缺失时 ModelError。 / May update "
        "in-memory credentials."
    ),
)
note(
    "redact",
    (
        "递归替换当前密钥\uff1bmock/scripted 返回原值。 / Recursively redact the "
        "active key; mock/scripted transports return the input."
    ),
    "与输入结构对应的脱敏值。 / Redacted value preserving the structure.",
)
note(
    "OpenAICompatibleModel.complete",
    (
        "调用兼容 /chat/completions API。调用覆盖优先于模型全局参数。 / Send a "
        "compatible API request; per-call parameters override globals."
    ),
    (
        "ModelResponse\uff1b传输失败抛 ModelError\uff0c可能标记 uncertain。 / "
        "Response or classified transport error."
    ),
)
note(
    "MockModel.complete",
    (
        "仅依据可见提示生成本地模拟回答\uff0c不联网、不读标签。 / Produce a "
        "local response from visible prompts without network or labels."
    ),
    (
        "ModelResponse\uff1b不能用于证明方法质量。 / Simulated response, not "
        "quality evidence."
    ),
)
note(
    "ScriptedModel.complete",
    "顺序消费构造时给出的固定响应。 / Consume the next supplied response.",
    "ModelResponse\uff1b耗尽时 ModelError。 / Response; exhaustion raises.",
)
note(
    "CallContext.chat",
    (
        "按调用序号记录、缓存、有限重试并保护不确定请求。 / Record/cache calls "
        "by ordinal, retry known failures and protect uncertain requests."
    ),
    "str\uff1a完整回答\uff1b无效输出抛 ParseError\uff0c模型失败抛 ModelError。",
)
note(
    "CallContext._write",
    (
        "脱敏并追加一条调用状态\uff0c同时更新内存账本。 / Redact and append a "
        "call event to disk and memory."
    ),
    "None。",
)
note(
    "CallContext._text",
    (
        "检查结束标记与非空文本\uff0c拒绝未完成回答。 / Check finish reason and "
        "nonempty text; reject incomplete output."
    ),
    "str\uff1b不完整或非文本响应抛 ParseError。",
)
note(
    "_ValidationContext.chat",
    (
        "消费固定响应并检查消息结构和调用上限\uff1b不创建 API 客户端。 / "
        "Validate messages/call limits and consume scripted responses offline."
    ),
    "str\uff1b响应不足或非法时 ValueError。",
)
note(
    "ValidationReport.as_dict",
    "把校验报告转成普通字典。 / Convert validation results to a plain dictionary.",
    "dict\uff1aok、errors、samples、calls。",
)
note(
    "RunProgress.update",
    (
        "用状态里的总数和已记录数更新 Rich 进度。 / Update Rich progress from "
        "recorded and total sample counts."
    ),
    "None\uff1b更新终端显示。 / Terminal side effect.",
)
note(
    "RunProgress.close",
    "停止并清理动态进度显示。 / Stop and clear the live progress display.",
    "None。",
)

# Module-level functions, including internal helpers, are also covered.
note(
    "configure_experiment",
    (
        "读取配置\uff0c校验、准备数据并创建实验\uff1b不执行模型方法。 / Read "
        "config, prepare data and construct an experiment without attribution "
        "calls."
    ),
    "ConfiguredExperiment\uff1aexperiment、output 和恢复开关。",
)
note(
    "run_config",
    "配置后立即执行实验。 / Configure and execute an experiment.",
    (
        "Results\uff1b可能下载数据、调用模型并写运行目录。执行实验时 Ctrl+C 抛 "
        "SystemExit(130)\uff0c保留断点\uff0c不显示调用栈。 / Ctrl+C during "
        "execution raises SystemExit(130), retaining checkpoints without a "
        "traceback."
    ),
)
note(
    "read_config",
    "从 UTF-8 JSON/YAML 读取对象。 / Read a UTF-8 JSON/YAML mapping.",
    "dict\uff1b非对象内容时报错。",
)
note(
    "configure_method",
    (
        "加载内置或自定义方法\uff0c解析参数及 prompt 文件。 / Load a method and "
        "resolve parameters/prompt files."
    ),
    "实现 predict 的方法对象。 / Method instance.",
)
note(
    "prepare_dataset _prepare_dataset",
    (
        "下载/校验/缓存固定版本\uff0c选择恰好 limit 条有效样本或全量。 / Prepare "
        "pinned data and select exactly limit valid samples or all."
    ),
    "Dataset\uff1b不足请求数量时报错\uff1b可下载数据但不调用模型。",
)
note(
    "_download",
    (
        "校验已有缓存或下载到临时文件\uff0c哈希一致后原子替换。 / Verify cache "
        "or download atomically after checksum validation."
    ),
    "None\uff1b写缓存文件\uff0c下载/校验失败抛异常。",
)
note(
    "_catalog",
    "读取包内固定 Who&When 文件清单。 / Read the packaged pinned Who&When catalog.",
    "dict\uff1arevision、files\uff08相对路径到 SHA-256\uff09。",
)
note(
    "load_whowhen load_tracertraj load_traceelephant",
    (
        "读取用户已有的原生文件\uff0c保留标注语义和事件映射。 / Adapt existing "
        "native dataset files and preserve labels/event mapping."
    ),
    (
        "Dataset\uff1b不下载\uff1b数据问题抛 DatasetLoadError。底层 on_error "
        "是兼容参数\uff0c不是 YAML 字段。"
    ),
)
note(
    "demo_dataset",
    (
        "创建内置单条合成教学样本\uff0c不下载。 / Create the built-in single "
        "synthetic teaching sample."
    ),
    "Dataset\uff1b不是研究 benchmark。",
)
note(
    "_json",
    "把对象转为稳定排序的 Unicode JSON。 / Serialize deterministic Unicode JSON.",
    "str。",
)
note(
    "_text",
    (
        "保留字符串\uff0c其他对象转 JSON 文本。 / Keep strings or serialize "
        "other values to JSON."
    ),
    "str。",
)
note(
    "_multimodal",
    (
        "递归检查显式图像、视频和音频输入。 / Detect explicit multimodal inputs "
        "recursively."
    ),
    "bool。",
)
note(
    "_integer",
    (
        "检查非负十进制整数表示\uff0c拒绝 bool。 / Validate a nonnegative "
        "integer representation, excluding bool."
    ),
    "int\uff1b无效值抛 ValueError。",
)
note(
    "_rows",
    (
        "迭代 JSON/JSONL/Parquet 中的原生行。 / Iterate native rows from JSON, "
        "JSONL or Parquet."
    ),
    "iterator[dict]。",
)
note(
    "_flat",
    (
        "转换一条扁平轨迹\uff0c隔离参考答案与归因标签。 / Convert one flat trace "
        "and separate attribution labels."
    ),
    "tuple[Case, Label]。",
)
note(
    "_finish",
    (
        "处理异常清单并构造带版本哈希的数据集。 / Apply anomaly policy and "
        "construct a versioned dataset."
    ),
    "Dataset 或 DatasetLoadError。",
)
note(
    "_load_flat",
    (
        "读取扁平文件/目录\uff0cZIP 只读取测试成员。 / Load flat sources; "
        "archives select test members."
    ),
    "Dataset。",
)
note(
    "load_method",
    "导入受信任的文件、包或模块工厂。 / Import a trusted file/package/module factory.",
    (
        "方法实例\uff1b会执行导入代码\uff0c无沙箱。 / Method instance; executes "
        "trusted code."
    ),
)
note(
    "load_dataset",
    (
        "导入受信任的自定义数据集工厂。 / Import a trusted custom dataset "
        "file/package/module factory."
    ),
    (
        "Dataset 实例\uff1b会执行导入代码\uff0c无沙箱。 / Dataset instance; executes "
        "trusted code."
    ),
)
note(
    "load_model",
    (
        "导入受信任的自定义模型工厂。 / Import a trusted custom model "
        "file/package/module factory."
    ),
    (
        "Model 实例\uff1b会执行导入代码\uff0c无沙箱。 / Model instance; executes "
        "trusted code."
    ),
)
note(
    "check_method",
    (
        "检查名称、版本、predict 签名和可序列化配置。 / Check identity, predict "
        "signature and serializable configuration."
    ),
    "dict\uff1a方法配置\uff1b违反契约时报错。",
)
note(
    "validate_method",
    (
        "使用用户提供的固定响应做静态和样例接口检查\uff0c不联网。 / Check "
        "contracts and samples with supplied responses, without an API client."
    ),
    "ValidationReport\uff1b未提供 cases 时只做静态检查\uff0c不证明真实准确率。",
)
note(
    "create_method_template",
    (
        "创建可运行的非 LLM 方法模板\uff0c不覆盖文件。 / Create a runnable "
        "non-LLM starter without overwriting."
    ),
    "Path\uff1a新 Python 文件。",
)
note(
    "_license_path",
    "查找源码或安装元数据中的署名文件。 / Locate a source/installed license file.",
    "Path\uff1b缺失时 FileNotFoundError。",
)
note(
    "export_baseline",
    (
        "导出六个内置方法之一的源码、模板、设置和许可证。 / Export a shipped "
        "method with source, templates, settings and notices."
    ),
    "Path\uff1a新包目录\uff1b拒绝覆盖或导出任意未知自定义类。",
)
note(
    "implementation_identity",
    (
        "计算类身份、继承源码及声明依赖的哈希与配置。 / Identify the class, "
        "inherited sources, declared dependencies and settings."
    ),
    "dict\uff1aclass、name、version、files、configuration。",
)
note(
    "score_whowhen_legacy",
    (
        "保留历史 Who&When 子串评分\uff0c仅供审计。 / Reproduce historical "
        "substring scoring for audits only."
    ),
    "dict\uff1a历史百分比指标和 warning\uff1b不是默认精确准确率。",
)
note(
    "ledger_snapshot",
    (
        "只读账本\uff0c忽略尚未完整写入的最后一行。 / Read a ledger without "
        "modifying an incomplete final line."
    ),
    "tuple[list[dict], bool]\uff1a(完整记录, 是否有不完整尾行)。",
)
note(
    "lifecycle.status",
    (
        "根据运行锁和账本计算进度\uff0c不调用模型。 / Compute progress from run "
        "locks and ledgers without model calls."
    ),
    "dict\uff1astate、样本和调用计数、progress_percent、partial_record、last_updated。",
)
note(
    "method_recipe",
    "保存可重建方法的声明式入口。 / Describe how to reconstruct a method.",
    "dict 或 None\uff1b任意自定义对象可能无法自动重建。",
)
note(
    "saved_dataset",
    (
        "验证保存的输入/标签哈希并重建数据集\uff0c不下载。 / Verify and restore "
        "dataset snapshots without downloads."
    ),
    "Dataset。",
)
note(
    "restore",
    (
        "从保存设置重建实验\uff1b仅在恢复时加载自定义代码。 / Reconstruct a "
        "saved experiment and load required trusted custom code."
    ),
    "Experiment\uff1b缺少可重建组件时要求显式提供 method/model。",
)
note(
    "fill_template",
    (
        "一次性替换双花括号变量\uff1b缺失变量报错。 / Substitute double-brace "
        "variables once; missing values raise."
    ),
    "str。",
)
note(
    "render",
    (
        "渲染选定事件区间\uff0c编号可选。 / Render a selected event interval "
        "with optional numbering."
    ),
    "str。",
)
note(
    "parse_attribution",
    (
        "解析正式归因字段并将序号映射为原始 ID。 / Parse attribution and map "
        "ordinal steps to native IDs."
    ),
    "Prediction 或 ParseError。",
)
note(
    "messages",
    "组装 system 与 user 两条消息。 / Assemble system and user messages.",
    "list[dict[str,str]]。",
)
note(
    "get_method",
    "按名称创建六个内置方法之一。 / Construct a shipped method by name.",
    "方法对象\uff1b未知名字 ValueError。 / Method instance.",
)
note(
    "option",
    "创建字段参考元数据。 / Create configuration-reference metadata.",
    "dict\uff1adescription、default、choices、required。",
)
note(
    "list_options",
    (
        "列出配置字段、默认值和方法专属参数\uff0c不读取密钥或数据。 / List "
        "config fields/defaults and method options without credentials or data."
    ),
    "dict\uff1bdisplay=True 时另打印英文表格。",
)
note(
    "line show_status show_result banner",
    (
        "输出英文摘要或显式请求的品牌横幅\uff1b不改变实验算法。 / Print English "
        "summaries or the explicitly requested banner."
    ),
    "None\uff1b终端输出。 / Terminal output.",
)
note(
    "compare",
    (
        "仅比较相同 protocol_id 的实验\uff1b可导出表格。 / Compare runs with "
        "identical protocols and optionally export."
    ),
    "list[dict]\uff1b不同条件报 ValueError。",
)
note(
    "export",
    "按扩展名导出非空指标行。 / Export nonempty rows according to extension.",
    "None\uff1b写 CSV/Markdown\uff0c其他扩展名报错。",
)
note(
    "plain",
    (
        "dataclass 转字典\uff0c其他值原样返回。 / Convert a dataclass to a "
        "dictionary; keep other values."
    ),
    "dict 或原值。 / Dictionary or original value.",
)
note(
    "dumps",
    (
        "序列化稳定 JSON\uff0c拒绝 NaN/Infinity。 / Serialize stable JSON and "
        "reject nonfinite floats."
    ),
    "str。",
)
note(
    "digest file_hash",
    (
        "计算规范化对象或文件字节的 SHA-256。 / Hash canonical objects or file "
        "bytes with SHA-256."
    ),
    "str\uff1a64 位十六进制摘要。 / 64-character hexadecimal digest.",
)
note(
    "atomic_json",
    (
        "先写临时文件并同步\uff0c再替换目标 JSON。 / Write/fsync a temporary "
        "JSON file and replace the target."
    ),
    "None\uff1b创建父目录和文件。",
)
note(
    "append_jsonl",
    "追加一条 JSONL 并刷新到磁盘。 / Append and fsync one JSONL record.",
    "None\uff1b父目录须存在。",
)
note(
    "read_jsonl",
    (
        "读取账本\uff1brepair=True 可保存并移除坏尾行\uff0c不忽略中间损坏。 / "
        "Read records; optional repair preserves/truncates only a bad tail."
    ),
    "list[dict]\uff1b修复时可能写 .interrupted 文件。",
)
note(
    "run_lock",
    (
        "取得操作系统非阻塞运行锁\uff0c退出时释放。 / Acquire an OS nonblocking "
        "writer lock and release it on exit."
    ),
    "context manager\uff1bwith 内无业务返回值\uff1b冲突时 RuntimeError。",
)
note(
    "user_api.status",
    "显示一个或多个保存实验的状态。 / Show one or more saved experiments.",
    "list[dict]\uff1bdisplay=False 禁止打印\uff0c仍返回状态。",
)
note(
    "user_api.resume",
    "按 root/run 打开并恢复已保存实验。 / Open and resume a saved root/run experiment.",
    (
        "Results\uff1b可能发送未完成部分的 API 请求。Ctrl+C 抛 "
        "SystemExit(130)\uff0c保留断点\uff0c不显示调用栈。 / Ctrl+C raises "
        "SystemExit(130), retaining checkpoints without a traceback."
    ),
)
note(
    "export_prompts",
    (
        "导出全部有效槽\uff0c包括完整 user 模板\uff0c不覆盖目标目录。 / Export "
        "every effective slot, including full user templates."
    ),
    "dict[str,str]\uff1a槽到绝对文件路径。",
)
note(
    "create_project",
    (
        "在不存在的目录生成用户脚本、配置和完整 prompt。 / Generate scripts, "
        "configs and complete prompts in a new directory."
    ),
    "Path\uff1a项目目录\uff1b不安装依赖\uff0c不运行实验。",
)
note(
    "construct_a2p_prompt",
    (
        "构建上游 A2P 三阶段提示\uff1b参考答案由调用方法另外控制。 / Build the "
        "upstream three-phase A2P prompt; the caller controls answer visibility."
    ),
    "str。",
)
note(
    "parse_analysis",
    (
        "解析 ECHO JSON\uff0c检查阶段候选、类型和有限置信度。 / Parse ECHO JSON "
        "and validate phase candidates/type/confidence."
    ),
    "dict\uff1a规范化分析结果\uff1b非法输出报错。",
)
note(
    "aggregate_phase",
    (
        "按阈值筛选\uff0c再按结论类型和候选置信度投票。 / Filter by threshold "
        "and vote over conclusion types/candidates."
    ),
    "dict\uff1aok、selected、scores、type_votes 等\uff1b无共识时 ok=False。",
)
note(
    "combine",
    (
        "组合独立 agent/step 结果\uff0c保留分歧\uff0c不静默修复不一致。 / "
        "Combine phases and retain disagreements without silent repair."
    ),
    "dict\uff1a最终候选、步骤、理由、一致性和 review 标志。",
)
note(
    "extract",
    (
        "按论文模式提取 decision/summary/milestone 并应用字数限制。 / Extract a "
        "hierarchical summary with paper-defined word limits."
    ),
    "str。",
)
note(
    "preprocess",
    (
        "将终端输出附到前一个可归因事件\uff0c并保留原始步骤映射。 / Attach tool "
        "output to the preceding action and retain source mapping."
    ),
    "list[Turn]。",
)
note(
    "hierarchical_view",
    (
        "按目标位置距离选择 L1/L2/L3/L4 证据层级。 / Select evidence levels by "
        "distance from the target turn."
    ),
    "list[dict]\uff1btarget 越界时 IndexError。",
)
note(
    "format_view",
    (
        "将分层视图转成带原始步骤编号的文本。 / Render hierarchy with original "
        "step indices."
    ),
    "str。",
)
note(
    "prepare_context",
    (
        "组装 expanded 或 appendix 上下文\uff0c保留候选与参考答案条件。 / Build "
        "expanded/appendix evidence and eligible actions."
    ),
    "dict\uff1atext、question、final_answer、reference_answer、eligible、metadata。",
)
note(
    "normalize_agent_name",
    "按 ECHO 规则规范化 agent 名称。 / Normalize an agent name for ECHO matching.",
    "str。",
)
note(
    "analyst_panel",
    (
        "按样本和 seed 选取不重复角色\uff0c并与 temperatures 配对。 / Select a "
        "seeded role panel and pair roles with temperatures."
    ),
    "list[dict]\uff1arole、temperature。",
)
note(
    "_default_messages messages_for",
    (
        "组装 ECHO 阶段消息\uff1bmessages_for 接受模板覆盖。 / Build phase "
        "messages; messages_for accepts template overrides."
    ),
    "list[dict]\uff1asystem/user\uff1b不发送请求。",
)
note(
    "default_templates",
    (
        "提取可编辑的 ECHO 阶段、用户和角色模板。 / Expose editable ECHO "
        "phase/user/role templates."
    ),
    "dict[str,str]。",
)

CLASSES = {
    "Experiment": "实验组装、执行、状态和恢复 / Experiment execution and recovery",
    "ConfiguredExperiment": "配置后的实验、输出路径和恢复开关 / "
    "Configured experiment and run options",
    "Results": "保存结果的离线读取、评分与报告 / Offline "
    "result inspection and reporting",
    "Event": "不可变的原始事件 / Immutable native event",
    "Case": "不含归因标签的公开样本 / Public case without attribution labels",
    "Label": "仅用于评分的责任 agent、事件与解释 / Evaluation-only attribution label",
    "Prediction": "方法返回的归因或弃权 / Method attribution or abstention",
    "Dataset": (
        "样本、标签、版本、来源与别名映射 / Cases, labels, version, provenance "
        "and aliases"
    ),
    "Method": (
        "predict 接口协议\uff1b不直接实例化 / Predict protocol, not directly "
        "instantiable"
    ),
    "SingleErrorTask": "单决定性错误的可见性、合法性与评分规则 / "
    "Single-error evaluation rules",
    "EditableMethod": "可编辑模板、参数与来源快照的基类 / Editable-method base",
    "WhoWhenMethod": "Who&When 模板组织的共用基类 / Shared Who&When input assembly",
    "Random": "独立随机选择 actor 与事件 / Independent random actor/event baseline",
    "AllAtOnce": "完整轨迹单次归因 / One-pass full-trace attribution",
    "StepByStep": "前缀逐步判断\uff0c首个 Yes 停止 / Sequential prefix attribution",
    "BinarySearch": "按模型选择缩小区间 / Model-directed interval search",
    "A2P": "完整轨迹的 Abduct\u2013Act\u2013Predict 提示方法 / Full-trace A2P method",
    "Echo": "分层证据、独立分析与投票 / Hierarchical evidence and consensus",
    "CallContext": "方法调用上下文\uff1b由 Runner 提供 / Runner-provided call context",
    "OpenAICompatibleModel": "兼容 Chat Completions 的远程服务 "
    "/ Compatible remote transport",
    "MockModel": "无网络模拟响应 / Offline simulated transport",
    "ScriptedModel": "依次返回固定响应 / Scripted sequential responses",
    "ModelResponse": "模型文本、原始响应、用量与费用 / Model response record",
    "ModelError": "带可重试和不确定标志的模型异常 / Classified model exception",
    "ParseError": "模型输出格式或完整性异常 / Invalid/incomplete response exception",
    "UncertainCall": "先前请求完成状态未知 / Unknown completion state exception",
    "DatasetLoadError": "包含 anomalies 列表的数据加载异常 / Dataset anomaly exception",
    "ValidationReport": "离线校验结果 / Offline validation result",
    "_ValidationContext": "固定响应校验器的内部上下文 / Internal "
    "scripted validation context",
    "RunProgress": "终端进度呈现\uff0c不是执行调度器 / "
    "Terminal progress, not a scheduler",
    "Turn": "ECHO 合并后的轨迹轮次 / ECHO merged turn",
}

PARAMS = {
    "answer": "模型的区间判断文本 / model interval decision",
    "experiment": "Experiment 对象 / experiment object",
    "obj": "需要计算实现身份的组件对象 / component to identify",
    "results": "Results 对象或运行目录序列 / result objects or run paths",
    "spec": "内置方法名称或配置对象 / method name or configuration",
    "case": (
        "Case\uff1b公开轨迹\uff0c不含归因标签 / public trace, no attribution labels"
    ),
    "cases": "Case 序列 / sequence of cases",
    "dataset": "Dataset 对象 / dataset object",
    "ctx": "CallContext 或兼容上下文\uff1b含 chat 与 rng / compatible call context",
    "config": "JSON/YAML 路径或配置字典 / config path or dictionary",
    "base_dir": "字典配置或相对入口的路径基准 / path base",
    "output": "运行目录或报告路径\uff0c见功能说明 / run/report destination",
    "directory": "目录路径 / directory path",
    "destination": "新文件或新目录\uff1b不覆盖 / new file/directory, no overwrite",
    "root": "运行目录的父目录\uff0c或一个完整运行目录 / run root",
    "run": "运行目录名\uff1b可为 None / run name",
    "path": "文件或目录路径\uff0c见功能说明 / file or directory path",
    "filename": "文件名 / filename",
    "entry": "module_or_path:factory\uff1b受信任代码 / trusted factory entry",
    "method": "内置名称或方法对象 / method name or object",
    "model": "模型对象或服务模型 ID\uff0c见所属类 / transport or model ID",
    "task": "SingleErrorTask\uff0c可省略 / optional task",
    "seed": "整数随机种子 / integer local seed",
    "repeats": "正整数重复次数 / positive repeat count",
    "retries": "非负重试次数 / nonnegative retry bound",
    "resume": (
        "None 继承配置\uff0c否则 bool 或 auto / None inherits config; otherwise "
        "bool or auto"
    ),
    "retry_failed": (
        "None 继承配置\uff1b是否重处理失败样本 / None inherits config; retry "
        "failed samples"
    ),
    "replay_uncertain": (
        "是否明确允许重发未知结果请求\uff1bExperiment 中 None 继承配置 / allow "
        "uncertain replay; None inherits config on Experiment"
    ),
    "progress": (
        "bool 或 run 的状态回调\uff1bprepare_dataset 使用 bool / display or run "
        "callback"
    ),
    "display": "是否打印\uff1b仍返回结构化值 / print toggle",
    "parameters": "生成参数或方法参数字典 / parameter dictionary",
    "overrides": "本次调用的生成参数覆盖 / per-call generation overrides",
    "prompts": "槽名到模板文本的映射 / slot-to-template mapping",
    "slot": "模板槽名 / prompt slot",
    "values": "模板变量或记录字段字典 / template values or saved fields",
    "template": "双花括号模板文本 / double-brace template",
    "templates": "可选的完整模板映射 / optional template mapping",
    "system": "system 提示文本 / system text",
    "prompt": "user 提示文本 / user text",
    "messages": "role/content 消息字典列表 / role-content message list",
    "responses": "固定响应序列或 case ID 到响应列表\uff0c见函数 / scripted responses",
    "response": "ModelResponse / response record",
    "raw": "模型原始文本\uff0c或 ModelResponse 的原始响应字典 / raw text or payload",
    "text": "模型输出或文本内容 / text",
    "prediction": "Prediction 对象 / prediction object",
    "prediction_text": "历史控制台预测文本 / historical prediction text",
    "labels": (
        "sample ID 到 Label 的映射\uff1blegacy 使用文件名到元组 / evaluation labels"
    ),
    "rows": "预测记录或指标行序列 / prediction or metric rows",
    "known": "(repeat,sample ID) 到最新结果的映射 / latest checkpoint rows",
    "record": "调用事件字典 / call event",
    "aliases": "显式 actor 别名字典 / actor alias mapping",
    "actor_aliases": "显式 actor 别名字典 / actor alias mapping",
    "actor": "agent 名称 / agent name",
    "agent": "agent 阶段的共识结果 / agent consensus",
    "step": "step 阶段结果或原始步号 / step result or index",
    "event_id": "原始事件 ID 字符串 / native event ID",
    "reason": "归因或弃权解释 / explanation",
    "status": "预测状态\uff1b通常 ok 或 abstained / prediction status",
    "details": "额外原生输出字典 / extra native output",
    "id": "唯一样本或事件 ID / unique sample/event ID",
    "ids": "非空且不重复的样本 ID 序列 / selected sample IDs",
    "events": "Event 序列 / event sequence",
    "question": "原任务问题 / task question",
    "reference_answer": "可选原任务参考答案\uff0c不是归因标签 / optional task answer",
    "context": "公开上下文文本或 ECHO 上下文字典 / public context",
    "source_ref": "原始日志定位信息 / original source location",
    "role": "消息角色\uff0c或 ECHO 分析者角色 / message or analyst role",
    "attributable": "是否可作为归因候选 / candidate eligibility",
    "name": "名称\uff1b方法、数据集、actor 等由所在类型决定 / component name",
    "version": "组件版本标签 / component version",
    "provenance": "数据来源和筛选记录字典 / provenance",
    "origin": "父方法身份与配置来源 / method origin",
    "reveal_answer": "是否提供原任务参考答案 / task-answer visibility",
    "step_tolerance": "额外 ±k\uff0c非负整数 / extra step tolerance",
    "sample_id": "样本 ID / sample ID",
    "repeat": "从 0 开始的重复编号 / zero-based repeat index",
    "limit": "full、正整数\uff1bNone 兼容为全量 / sample count or full",
    "subset": "Who&When 子集名或 None / optional Who&When subset",
    "cache_dir": "数据缓存目录 / data cache directory",
    "on_error": "底层加载兼容参数 raise/exclude\uff1b不是 YAML 字段 / loader policy",
    "step_mode": "source 或 ordinal / native-step or ordinal mapping",
    "source": "原始文件位置或来源说明 / source identity",
    "anomalies": "数据异常条目列表 / anomaly records",
    "hashes": "源文件哈希映射 / source hashes",
    "url": "固定公开下载地址 / pinned download URL",
    "expected": "预期 SHA-256 字符串 / expected checksum",
    "row": "一条原生数据记录 / native row",
    "value": "待转换、序列化或脱敏的值 / value",
    "repair": "是否允许修复坏尾行 / repair bad final record",
    "max_calls": "校验上下文的正整数调用上限 / validation call bound",
    "ok": "校验是否通过 / validation result",
    "errors": "错误字符串列表 / errors",
    "samples": "样例状态列表 / sample states",
    "calls": "调用记录列表 / call records",
    "base_url": "模型服务根地址 / service base URL",
    "env_file": "凭证 .env 文件路径 / credential dotenv file path",
    "api_key_env": "凭证环境变量名 / credential environment name",
    "api_key": "私有密钥\uff1b不要打印或分享 / private key",
    "credential_file": "内部保存的私有 backbone 路径 / "
    "private credential-file reference",
    "timeout": "正数秒 / positive timeout seconds",
    "thinking": "auto/enabled/disabled\uff1b显式映射当前"
    "支持 DeepSeek / thinking policy",
    "provider": "auto/deepseek / provider mapping",
    "usage": "供应商用量字典 / provider usage",
    "cost": "费用数值或 None / cost or unknown",
    "message": "异常说明 / error message",
    "retryable": "已知失败是否可有限重试 / known retry eligibility",
    "uncertain": "服务是否可能已处理请求 / uncertain completion",
    "start": "区间开始\uff08含\uff09\uff0c从 0 开始 / inclusive start",
    "end": "区间结束\uff08不含\uff09\uff0cNone 表示末尾 / exclusive end",
    "numbered": "是否显示序号 / numbering toggle",
    "unexpected_response": "continue/error / unexpected-answer policy",
    "ambiguous_response": "random/error / ambiguous-answer policy",
    "context_mode": "expanded/appendix / ECHO evidence mode",
    "threshold": "0 到 1 的置信度阈值 / confidence threshold",
    "roles": "已知且不重复的 ECHO 角色列表 / distinct known roles",
    "temperatures": "每位分析者温度\uff0c数量决定 panel 大小 / analyst temperatures",
    "top_p": "大于 0 且不超过 1 / sampling parameter",
    "phase": "agent/step / attribution phase",
    "eligible": "原始步骤到 actor 的映射 / eligible original actions",
    "outputs": "agent/step 分析列表字典 / phase analyses",
    "analyses": "解析后的分析结果列表 / parsed analyses",
    "sample": (
        "ECHO 适配对象\uff0c含 history/question/total_steps/ground_truth_answer "
        "/ adapted sample"
    ),
    "history": (
        "具有 content/name/role/get_agent_name 的消息序列 / adapted message sequence"
    ),
    "turns": "Turn 列表 / merged turns",
    "target": "合并轮次中的位置 / merged turn position",
    "content": "文本内容 / text content",
    "kind": "decision/summary/milestone / extraction kind",
    "context_type": "提取模式类别\uff0cNone 使用默认 / extraction context",
    "mode": "expanded/appendix / context mode",
    "with_reference": "是否包含任务答案 / task-answer inclusion",
    "source_steps": "合并前的原始步骤编号 / source step indices",
    "problem": "原任务问题 / task question",
    "numbered_conversation": "完整编号轨迹 / full numbered trace",
    "section": (
        "experiment_config/dataset/method/model/task/experiment 或 None / "
        "options section"
    ),
    "description": "字段说明 / field description",
    "default": "默认值 / default value",
    "choices": "允许值或 None / choices",
    "required": "是否必填 / required flag",
    "label": "终端字段名称 / display label",
    "state": "status 返回的字典 / state dictionary",
    "result": "Results 对象 / result object",
    "report": "报告文件路径 / report path",
}


def anchor(value):
    """Build a Markdown section anchor from a public object name."""
    return re.sub("[^a-z0-9_-]", "", value.lower())


def cell(value):
    """Escape a value for use in a Markdown table cell."""
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def signature(obj):
    """Render an inspectable callable signature for the API reference."""
    try:
        sig = inspect.signature(obj)
        parameters = [
            p for p in sig.parameters.values() if p.name not in {"self", "cls"}
        ]
        return sig.replace(parameters=parameters), parameters
    except (TypeError, ValueError):
        return "(*args)", [inspect.Parameter("args", inspect.Parameter.VAR_POSITIONAL)]


def describe(obj, owner, name):
    """Look up the documented purpose and return value of an API object."""
    for key in (
        (owner.__name__ + "." + name) if owner else "",
        obj.__module__.split(".")[-1] + "." + name,
        name,
    ):
        if key in NOTES:
            return NOTES[key]
    raise ValueError(f"Missing callable documentation: {obj.__module__}.{name}")


PARAMS.update(
    {
        "other": (
            "可选对照 Results 或 run 路径 / Optional baseline Results or run directory"
        ),
        "varying": (
            "显式允许变化的配置字段路径 / Explicit configuration paths allowed to vary"
        ),
        "accepted_actors": (
            "额外可接受的归因角色集合\uff08评测用\uff0c不传给方法\uff09 / "
            "Additional accepted actors for evaluation only"
        ),
        "accepted_event_ids": (
            "额外可接受的归因事件 ID 集合\uff08评测用\uff0c不传给方法\uff09 / "
            "Additional accepted event IDs for evaluation only"
        ),
        "max_workers": (
            "样本级并发工作线程数\uff08默认 1\uff0c不改变协议指纹\uff09 / "
            "Concurrent sample worker count (default 1; protocol unchanged)"
        ),
        "max_consecutive_errors": (
            "连续模型或不确定失败达到该阈值后暂停调度 / "
            "Pause scheduling after N consecutive model or uncertain failures"
        ),
        "errors_only": (
            "仅包含错误、失败、弃权或未完成样本 / "
            "Include only incorrect, failed, abstained or unfinished samples"
        ),
        "include_calls": (
            "是否在 HTML 中内联原始模型调用记录 / "
            "Whether to embed raw model call payloads in HTML"
        ),
    }
)


def document_callable(label, obj, owner=None, name=None, constructor=False):
    """Render a callable's signature, parameters, and source link."""
    sig, parameters = signature(obj)
    if constructor:
        purpose = "构造 " + CLASSES[owner.__name__] + "。 / Construct this object."
        output = (
            owner.__name__
            + " 实例 / instance. "
            + (
                "Method 是 Protocol\uff0c不能直接实例化。"
                if owner.__name__ == "Method"
                else ""
            )
        )
    else:
        purpose, output = describe(obj, owner, name)
    lines = [
        f"### `{label}`",
        "",
        f"```python\n{label}{sig}\n```",
        "",
        (f"**功能 / Purpose\uff1a** {purpose}"),
        "",
        "**输入 / Inputs\uff1a**",
        "",
        "| 参数 / Parameter | 默认值 / Default | 说明 / Meaning |",
        "| --- | --- | --- |",
    ]
    if not parameters:
        lines.append("| — | — | 无显式输入 / No explicit inputs. |")
    for p in parameters:
        if p.name not in PARAMS and p.kind not in {p.VAR_POSITIONAL, p.VAR_KEYWORD}:
            raise ValueError(f"Missing parameter documentation: {label}.{p.name}")
        default = (
            "必填 / required"
            if p.default is inspect.Parameter.empty
            else repr(p.default)
        )
        if p.kind in {p.VAR_POSITIONAL, p.VAR_KEYWORD}:
            default = "可变参数 / variadic"
        lines.append(
            f"| `{p.name}` | `{cell(default)}` | "
            f"{cell(PARAMS.get(p.name, '额外输入 / Additional arguments'))} |"
        )
    lines += ["", (f"**输出 / Output\uff1a** {output}"), ""]
    if not constructor:
        try:
            path = Path(inspect.getfile(obj)).resolve().relative_to(ROOT).as_posix()
            lineno = inspect.getsourcelines(obj)[1]
            lines += [f"[源码 / Source](../{path}#L{lineno})", ""]
        except (OSError, TypeError, ValueError):
            pass
    return lines


def build():
    """Generate the public API and developer reference documents."""
    modules = []
    for base, package in (
        (ROOT / "src/easyattrib", "easyattrib"),
        (ROOT / "src/easyattrib_echo", "easyattrib_echo"),
    ):
        for path in sorted(base.glob("*.py")):
            module_name = (
                package if path.stem == "__init__" else package + "." + path.stem
            )
            module = importlib.import_module(module_name)
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            modules.append((module, tree))
    classes = []
    functions = []
    for module, tree in modules:
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                classes.append(getattr(module, node.name))
            elif isinstance(node, ast.FunctionDef):
                functions.append((module, node.name, getattr(module, node.name)))
    # Compact implementation reference: own definitions only, never inherited
    # duplicates.
    internal = [
        "# 开发者参考 / Developer reference",
        "",
        "这些是实现细节或兼容入口\uff1b新用户请先看 [公共 API](api-reference.md)。",
        "Implementation details and compatibility APIs; prefer the public reference.",
        "",
    ]
    for cls in classes:
        internal += [
            f"## {cls.__module__}.{cls.__name__}",
            "",
            f"`{cls.__name__}{signature(cls)[0]}`",
            "",
        ]
        for name, obj in cls.__dict__.items():
            function = (
                obj.__func__ if isinstance(obj, (classmethod, staticmethod)) else obj
            )
            if inspect.isfunction(function):
                try:
                    source = (
                        Path(inspect.getfile(function))
                        .resolve()
                        .relative_to(ROOT)
                        .as_posix()
                    )
                    line = inspect.getsourcelines(function)[1]
                except (OSError, TypeError, ValueError):
                    continue  # Dataclass-generated methods have no source definition.
                internal += [
                    f"- [`{name}{signature(function)[0]}`](../{source}#L{line})"
                ]
        internal += [""]
    for module, name, obj in functions:
        internal += [
            f"## {module.__name__}.{name}",
            "",
            f"`{name}{signature(obj)[0]}`",
            "",
            inspect.getdoc(obj) or "内部辅助函数 / Internal helper.",
            "",
            (
                "[源码 / Source](../"
                f"{Path(inspect.getfile(inspect.unwrap(obj))).resolve().relative_to(ROOT).as_posix()}"
                f"#L{inspect.getsourcelines(inspect.unwrap(obj))[1]})"
            ),
            "",
        ]
    (ROOT / "docs/internal").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/internal/developer-reference.md").write_text(
        "\n".join(internal), encoding="utf-8"
    )
    import easyattrib

    public = {
        getattr(easyattrib, name)
        for names in easyattrib._PUBLIC_API.values()
        for name in names
    }
    classes = [cls for cls in classes if cls in public]
    functions = [
        (module, name, obj) for module, name, obj in functions if obj in public
    ]
    class_names = {c.__module__ + "." + c.__name__ for c in classes}
    lines = [
        "# EasyAttrib API 参考 / API reference",
        "",
        f"Version {easyattrib.__version__}. Public Python APIs.",
        "",
        "[Python guide](user-guide.python.en.md) · [CLI guide](user-guide.cli.en.md)",
        "",
        "```python",
        "from easyattrib import Experiment, list_options",
        'experiment = Experiment.from_config("config.yaml")',
        'result = experiment.run(resume="auto")',
        "experiment.status()",
        'list_options("method", method="all_at_once")',
        "```",
        "",
        "## 类型约定 / Type conventions",
        "",
        (
            "Path 接受 pathlib.Path\uff1b注明 path-like 的入口也接受字符串。Case "
            "不含归因标签。Label 仅评分使用。"
        ),
        (
            "Case contains no attribution labels; Label is evaluation-only. Path "
            "is pathlib.Path. Path-like inputs also accept strings."
        ),
        (
            "Prediction 的 actor/event_id 是归因结果\uff0creason 是解释。Results "
            "指保存记录的读取对象\uff0c不是准确率数值。"
        ),
        (
            "Prediction carries actor/event_id/reason. Results is a saved-run "
            "object, not an accuracy number."
        ),
        (
            "相对配置入口从当前工作目录解析\uff1b配置内部路径从实验配置目录解析"
            "\uff1b字典配置必须提供 base_dir。"
        ),
        (
            "Relative config paths use the working directory. Paths inside "
            "configs use the experiment config directory. Mappings require "
            "base_dir."
        ),
        "",
        "## 索引 / Index",
        "",
    ]
    for cls in classes:
        qualified = cls.__module__ + "." + cls.__name__
        lines.append(f"- [{qualified}](#{anchor(qualified)})")
    lines += ["", "[模块级函数 / Module functions](#module-functions)", ""]
    count = 0
    for cls in classes:
        qualified = cls.__module__ + "." + cls.__name__
        lines += [f"## {qualified}", "", CLASSES[cls.__name__], ""]
        lines += document_callable(cls.__name__, cls, owner=cls, constructor=True)
        if is_dataclass(cls):
            lines += [
                (
                    "字段保存在同名属性中\uff1b若定义 __post_init__\uff0c构造时自"
                    "动调用。 / Fields use the same attribute names; a defined "
                    "__post_init__ runs automatically after construction."
                ),
                "",
            ]
        members = {}
        for base in reversed(cls.__mro__):
            if base.__module__ + "." + base.__name__ not in class_names:
                continue
            for name, obj in base.__dict__.items():
                if name.startswith("_"):
                    continue
                function = (
                    obj.__func__
                    if isinstance(obj, (classmethod, staticmethod))
                    else obj
                )
                if inspect.isfunction(function):
                    members[name] = (getattr(cls, name), base)
        for name, (obj, base) in members.items():
            if base is not cls:
                lines += [
                    (
                        f"继承方法 / Inherited: `{name}` — [{base.__name__}](#"
                        f"{anchor(base.__module__ + '.' + base.__name__)})"
                    ),
                    "",
                ]
                continue
            lines += document_callable(cls.__name__ + "." + name, obj, base, name)
            count += 1
    lines += ["## Module functions", ""]
    for module, name, obj in functions:
        lines += document_callable(module.__name__ + "." + name, obj, name=name)
    from easyattrib import list_options

    lines += [
        "## Configuration",
        "",
        (
            "以下字段由 list_options() 同步生成。必填字段没有通用默认值。model "
            "可为私有 backbone 文件路径。"
        ),
        (
            "These fields come from list_options(). Required fields have no "
            "universal default. model may reference a private backbone file."
        ),
        (
            "密钥只放私有文件或环境变量。不要分享私有 "
            "backbone。绝对路径直接使用\uff0c相对路径按实验配置目录解析。"
        ),
        (
            "Keep keys in private files/environment variables. Do not share the "
            "private backbone. Paths inside config are relative to the "
            "experiment config directory."
        ),
        (
            "没有用户层级分类。task.profile 和 dataset.on_error "
            "已删除\uff1btask.step_tolerance 保留。"
        ),
        (
            "There are no user tiers. task.profile and dataset.on_error were "
            "removed; task.step_tolerance remains."
        ),
        "",
    ]
    for section, entries in list_options(display=False).items():
        lines += [
            f"### {section}",
            "",
            "| 字段 / Field | 默认 / Default | 可选值 / Choices | 说明 / Meaning |",
            "| --- | --- | --- | --- |",
        ]
        for name, info in entries.items():
            default = "required / 必填" if info["required"] else repr(info["default"])
            lines.append(
                "| `"
                f"{name}"
                "` | `"
                f"{cell(default)}"
                "` | "
                f"{cell(info['choices'])}"
                " | "
                f"{cell(info['description'])}"
                " |"
            )
        lines.append("")
    lines += [
        "## Research sources",
        "",
        (
            "默认 baseline 保留各自算法。用户修改 prompt "
            "后属于变体\uff0c不计为新增正式 baseline。"
        ),
        (
            "Default baselines retain their own algorithms. Prompt edits create "
            "variants, not additional published baselines."
        ),
        (
            "- Who&When: [paper](https://arxiv.org/abs/2505.00212), [pinned API "
            "source](https://github.com/ag2ai/Agents_Failure_Attribution/blob/1bc"
            "bbd96ba563400cededae6189833b8ea59dcae/Automated_FA/Lib/utils.py). "
            "Reference visibility, public context, native IDs, local RNG and "
            "strict structured parsing are explicit toolkit adaptations."
        ),
        (
            "- A2P: [paper](https://arxiv.org/abs/2509.10401), [prompt "
            "source](https://github.com/ResearAI/A2P/blob/7953d780c85054721a7b4bf"
            "246bcf60a16bb28af/Automated_FA/Lib/utils.py). Full numbered trace; "
            "no common compressor."
        ),
        (
            "- ECHO: [paper and appendices](https://arxiv.org/html/2510.04886v2)."
            " Project reconstruction, not an official author implementation. "
            "Expanded contexts are the default; appendix mode is an explicit "
            "alternate packaging. Role temperatures, phase instructions and "
            "top-1 projection are recorded reconstruction choices."
        ),
        (
            "- Who&When data: [publisher](https://huggingface.co/datasets/Kevin35"
            "5/Who_and_When), pinned revision 59b9fcba1aaed7bbf206b5f4d3c68b8face"
            "2f49c; catalog has 184 records."
        ),
        (
            "- TracerTraj: [release](https://github.com/bingreeky/AgenTracer/rele"
            "ases/tag/data-v1.0.0), 790 test samples. Expanded release, not the "
            "original paper dataset. Raw data is not redistributed."
        ),
        (
            "- TraceElephant: [publisher](https://huggingface.co/datasets/TraceEl"
            "ephant/TraceElephant). Text-only scope; explicit multimodal inputs "
            "are excluded and recorded. The verified pinned archive yields 147 "
            "text cases and 73 exclusions; it is not full multimodal evaluation."
        ),
        (
            "- [Third-party notices](../THIRD_PARTY_NOTICES.txt) and [ECHO "
            "attribution](../licenses/ECHO-NOTICE.txt)."
        ),
        "",
        (
            "See [research workflow](results-reference.md) for ablations, "
            "offline HTML reports."
        ),
        "",
        (
            "输入、原始响应、预测和指标保存在各自运行目录中。方法不能读取评测标签"
            "。离线验证不证明真实模型效果。"
        ),
        (
            "Inputs, calls, predictions and metrics are saved separately. "
            "Methods must not read labels. Offline checks do not establish model "
            "quality."
        ),
        "",
    ]
    output = ROOT / "docs/api-reference.md"
    output.write_text("\n".join(line.rstrip() for line in lines), encoding="utf-8")
    print(
        "Documented "
        f"{len(classes)}"
        " public classes, "
        f"{count}"
        " methods, "
        f"{len(functions)}"
        " functions; wrote developer reference."
    )


if __name__ == "__main__":
    build()
