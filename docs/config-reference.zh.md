# Python 用户接口与配置参考（0.1.5）

用户只维护实验配置、backbone 配置与方法修改。默认终端输出全部使用英文。
不需要自行打印指标、预测或进度，也不需要自行遍历运行目录。

## 安装与开始

在自己的代码目录执行以下命令，安装到同一个 python 对应的环境：

```powershell
python -m pip install .\easyattrib-0.1.5-py3-none-any.whl
```

不要求创建虚拟环境。pip 的标准安装目标是当前解释器的 site-packages，不是当前工作目录。
在项目文件夹执行安装后，直接用同一解释器执行 `python run.py` 即可。
不要把 `--target` 安装方式作为默认，否则还需要配置模块搜索路径。

可从 Python 创建完整用户项目（目标目录必须不存在）：

```python
from easyattrib import create_project
create_project("my_experiment")
```

生成 baseline.yaml、modified.yaml、backbone.yaml、完整 system/user prompt、run.py、status.py 和 resume.py。
默认 limit 是 full；要先试一条就改为 1。公开数据的有效条数不足时会报错，不静默少跑。
修改 backbone.yaml 的服务、模型与凭证一次，两份实验配置即可共用。

## 最短调用

```python
from easyattrib import Experiment, status, resume

experiment = Experiment.from_config("D:/my_experiment/baseline.yaml")
experiment.run(resume="auto")
status(root="D:/my_experiment/runs")
resume("baseline", root="D:/my_experiment/runs")
```

run 自动打印进度、摘要、指标与报告位置。status/resume 内置英文输出。
`experiment.status(display=False)`、`status(..., display=False)` 返回状态而不打印。
`run(progress=False)` 或 `resume(..., progress=False)` 关闭运行输出。
程序返回对象仍然可供研究代码处理，不需要 print 整个字典。

## 路径契约

- 配置文件可在任何目录。向 from_config 传绝对路径最明确。
- 相对配置文件路径以调用进程当前目录为基准。
- 配置中的数据、prompt、方法文件、输出和 backbone 文件路径，以实验配置所在目录为基准。
- Python 字典配置必须提供 base_dir，作为上述路径的基准。
- backbone 文件路径在加载时固定为绝对路径。resume 从该文件重新读取凭证，不保存凭证副本。
- code 不必和 YAML 放在同一个目录。推荐用 `Path(__file__).with_name("baseline.yaml")` 定位旁边的配置，或直接传绝对路径。

包不会扫描整台电脑猜测用户指的是哪个同名 YAML 或 prompt。没有显式路径时不能可靠找到任意位置的文件。
修改 prompt 的默认入口由配置中的 method.prompt_files 指定。

## 实验 YAML：全部支持的字段

| 字段 | 默认值 / 要求 |
| --- | --- |
| dataset | 必填对象；字段见下一表。 |
| method | 必填；内置方法名称，或方法配置对象。 |
| model | 模型方法必填；内联对象或独立 backbone YAML/JSON 路径。random 可省略。 |
| task | 默认空对象，使用下表默认值。 |
| experiment | 默认空对象，使用下表默认值。 |
| output | 必填，实验运行目录。新配置必须使用新目录。 |
| resume | false；也可 true 或 auto。用于 run_config/configure_experiment().run()。 |
| retry_failed | false。 |
| replay_uncertain | false，不自动重发结果未知的请求。 |

Experiment.from_config(...).run(...) 的运行开关以 run 参数为准。未知顶层字段报错。

| dataset 字段 | 默认值 / 要求 |
| --- | --- |
| name | 必填：whowhen、tracertraj、traceelephant。 |
| limit | full。允许任意正整数或 full；旧配置 null 兼容为全量。超出有效样本数报错。 |
| path | 省略则自动下载与缓存；指定则加载本地数据。 |
| subset | 自动 Who&When 可选 Algorithm-Generated / Hand-Crafted；其他情况不支持。 |
| cache_dir | 自动下载默认 ~/.cache/easyattrib/datasets。 |
| sample_ids | 可选非空样本 ID 列表；不能同时指定数值 limit。 |

| method 对象字段 | 默认值 / 要求 |
| --- | --- |
| name / entry | 二选一必填；内置方法名或 module_or_path:factory。 |
| parameters | 默认 {}；只接受所选方法构造器支持的参数，见方法改装文档。 |
| prompts | 默认 {}，按槽名提供内联模板。 |
| prompt_files | 默认 {}，按槽名提供文件路径；同一槽不能与 prompts 重复。 |
| variant | 可选变体名称；修改内置方法后默认追加 -variant。 |

| task / experiment 字段 | 默认值 / 要求 |
| --- | --- |
| task.reveal_answer | false。控制任务参考答案，不允许暴露归因标签。 |
| task.step_tolerance | 0，非负整数；额外的可配置 ±k 指标。 |
| experiment.seed | 0，整数。 |
| experiment.repeats | 1，正整数。 |
| experiment.retries | 2，非负整数。 |

当前源码已删除 task.profile 与 dataset.on_error，不区分用户层级。
数据处理规则由适配器固定并记录；旧配置包含这两个字段时会明确提示删除。
历史结果中的 profile 标签仍可读取，不影响离线评分。
task.step_tolerance 保留，配置的 ±k 与固定的 ±1/3/5 都进入指标记录。
可用 list_options() 查询全部字段，或 list_options("method", method="echo") 查询方法参数与模板变量。
这些接口已包含在 0.1.5 安装包中。

## 独立 backbone.yaml

实验中只写 `model: ./backbone.yaml`。backbone 文件直接包含下面这些字段，不再套一层 model。

```yaml
backend: openai-compatible
provider: auto
model: deepseek-flash
base_url: https://api.deepseek.com
api_key: "YOUR_API_KEY"
api_key_env: EASYATTRIB_API_KEY
thinking: disabled
timeout: 120
parameters:
  temperature: 0
  max_tokens: 20000
```

| 字段 | 默认值 / 要求 |
| --- | --- |
| backend | 必填，openai-compatible 或 mock；mock 不接受其他字段。 |
| model | API 模式必填，服务商实际模型 ID。 |
| base_url | API 模式必填，客户端追加 /chat/completions。 |
| api_key | 可选。用户明确选择的本地明文凭证，环境变量优先。 |
| api_key_env | EASYATTRIB_API_KEY。 |
| thinking | auto：不额外发送思考参数，沿用服务默认；enabled / disabled 需要已知映射。 |
| provider | auto；官方 api.deepseek.com 自动识别；兼容代理可显式指定 deepseek。 |
| timeout | 120 秒，正数。 |
| parameters | 默认 max_tokens=20000；可传服务商支持的其他生成字段。 |

当前明确支持的思考开关映射为 DeepSeek。其他服务不被假定默认 enabled。
未知服务要求显式开关时会报错，应使用 auto 和服务商明确支持的原生参数。
不能同时用顶层显式 thinking 开关和 parameters 中的 thinking / reasoning_effort。
明确提供 max_tokens 或 max_completion_tokens 会覆盖包的默认输出上限。
20000 是默认请求上限，不保证模型实际生成这么多，也不保证所有服务支持该上限。
DeepSeek 思考模式会忽略 temperature；包不将提交的 temperature 伪称为实际生效温度。
依据：https://api-docs.deepseek.com/guides/thinking_mode/ （核对日期：2026-11-05）。

backbone.yaml 保存在用户本地，不应随实验报告分享。模板 .gitignore 排除此文件。
运行快照保存模型设置和凭证文件位置，不保存 api_key；原始响应、报告也会脱敏。
没有可用凭证时，交互式终端由包提示输入；非交互进程明确报错，不阻塞等待。

## 完整 baseline prompt

all-at-once 的 system prompt 确实只有一句通用角色说明。
完整归因任务、轨迹、步骤示例与输出格式在 user prompt 中，两者一起构成正式 baseline。
默认实现使用固定官方 API 源码提取的完整模板，测试逐字核对实际消息。

```python
from easyattrib import export_prompts
export_prompts("all_at_once", "my_prompts")
```

生成 system.txt 与完整 user.txt；不会覆盖已有目录。
修改 user.txt 时保留 {{problem}}、{{chat_content}} 等变量，以及输出解析器要求的字段。
可通过 method.prompt_files.user 指向文件。变量是双花括号，一次替换；轨迹内容不再当作模板解析。
全部可用变量可调用 `method.prompt_variables_for("user")` 查看。

## 结果、预测与内部字段

prediction 指责任 agent、错误事件 ID 和归因理由，不是预测原始任务的最终答案。
每次 run/resume 完成会新建 runs/<实验>/reports/<UTC时间>-<标识>.md。
文件先展示指标，再按 sample/repeat 保存预测、理由和错误；终端只输出摘要与路径。
report.md、report.csv 仍提供当前指标表；原始 JSONL 账本继续保留。

Step ±1/3/5 使用原轨迹中的事件序号距离。Accuracy 以全部样本为分母，失败、弃权与未完成不删除。
Step MAE 只对有效预测计算绝对步骤误差平均值，并报告 step_mae_n；无有效预测时为 N/A。
MAE 必须结合有效预测率解读，不能把无预测当作误差 0。

| 内部字段 | 含义 |
| --- | --- |
| partial_record | 账本最后一行是否尚未完整写完；false 表示未发现此情况，不代表归因正确。 |
| method_id | 保存的方法身份（代码、版本、配置等）的 SHA-256 摘要前 16 位。 |
| method_version | 方法实现声明的版本标签，不是模型版本。 |
| protocol_id | 数据、样本、任务可见信息、模型、seed、重复次数等评测条件的 SHA-256 摘要。 |
| elapsed_seconds | time.monotonic() 测得的样本方法执行耗时；包含方法调用等待，不等于整个数据下载时间。 |

这些字段保留给程序和复查记录，默认不打印长哈希或原始预测字典。
所有终端摘要标签为英文。数据本身和模型生成理由可以保留原语言。

## 可选品牌横幅

`from easyattrib import banner; banner()` 显示英文 ASCII 标识。
默认 import、pip install 和 Python 实验不会自动显示；留作未来 CLI 使用。
