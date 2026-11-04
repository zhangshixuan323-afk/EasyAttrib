# M1 / M2 新用户手动验收

这份教程从安装开始。按顺序复制 PowerShell 指令，每次只执行一个实验，自己检查结果。不运行自动测试。配套的 `examples/manual_lab/lab.py` 是操作辅助脚本，不是产品 CLI，也不汇总“全部通过”。`support.py` 是可阅读的用户方法和离线故障模拟代码。

前半部分无需 API Key、网络模型或下载数据。数据由脚本现场生成，全部是教学用合成数据。Mock 分数只用于观察评分流程，不代表方法效果。后半部分再换成官方数据和真实 API。

建议建一个验收笔记：每项记录“实际结果、运行目录、通过/失败/未执行、问题”。看到文件生成不等于通过；必须检查状态和实际请求。

## 0. 安装与准备

全新用户先从 GitHub 取得本仓库。以下以 `D:\EA_test` 为下载目录；如果选择其他位置，请替换相应路径。

```powershell
# 仅没有仓库时执行，目标 EasyAttrib 文件夹应不存在
Set-Location D:\EA_test
git clone https://github.com/zhangshixuan323-afk/EasyAttrib.git
Set-Location EasyAttrib
```

确认位于刚下载的仓库根目录，再安装：

```powershell
Set-Location D:\EA_test\EasyAttrib
python --version
python -m venv .venv
$P = Join-Path (Get-Location) '.venv\Scripts\python.exe'
& $P -m pip install -r requirements.txt
& $P -c "import easyattrib, easyattrib_echo; print(easyattrib.__version__); print(easyattrib.__file__); print(easyattrib_echo.__file__)"
```

预期：Python ≥3.11；当前源码版本为 0.1.1；核心和独立 ECHO 包都能导入。requirements 使用 editable 安装，源码修改会影响导入；改变依赖或包元数据后需要重新安装。修改实验目录里的自定义方法不需要重装核心。

如果 `python` 打开商店、没有版本输出，先安装 Python 3.11+，重开 PowerShell，再继续。`py -3` 只有在 `py -0p` 列出可用解释器时才适用。不需要激活环境，也不需要修改 PowerShell 执行策略。

初始化独立的实验目录：

```powershell
$Lab = 'runs/manual-lab-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
& $P examples/manual_lab/lab.py prepare $Lab
$Lab = (Resolve-Path $Lab).Path
Write-Host $Lab
Get-ChildItem $Lab
```

预期：生成 `configs`、`data`、`prompts` 和 `my_method.py`，不运行实验。重复 prepare 同一目录会拒绝覆盖。记下 `$Lab` 的完整路径；重开终端后重新设置 `$P` 和 `$Lab`。下文命令均在仓库根目录执行。

## 1. 第一次运行：random、配置和结果

```powershell
& $P examples/manual_lab/lab.py preview "$Lab/configs/random.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/random.json"
Get-ChildItem "$Lab/runs/random"
Get-Content "$Lab/runs/random/report.md"
```

观察：preview 显示样本 ID、原生事件 ID、模型和方法设置，不发送模型请求。run 保存结果；状态应为 `ok`，但 random 不保证预测正确。`calls.jsonl` 应为空，`usage.api_attempts` 为 0。模型配置中的 mock 只为后续同协议比较而保留，random 实际不调用模型。

| 文件 | 要亲自检查的内容 |
| --- | --- |
| run.json | 数据版本、样本 ID、方法名/版本/配置、代码指纹、seed、模型设置、协议 ID |
| cases.json | 实际公开输入；默认没有任务参考答案，不含 PRIVATE_GOLD_REASON |
| labels.json | 评测标签和 PRIVATE_GOLD_REASON；只供评分使用，不给方法 |
| predictions.jsonl | 每条样本的状态、预测、错误、repeat |
| calls.jsonl | started/completed/failed、完整请求响应、请求参数、用量 |
| metrics.json | 固定分母 n、状态计数、agent/step/joint/容差指标 |
| report.csv / report.md | 可阅读的逐 repeat 表格 |

`calls.jsonl` 每行是一次状态变化，不是一条样本。一次正常请求通常占 started 和 completed 两行。

再次执行同一个 run 命令，预期报 `Output exists`。然后显式恢复：

```powershell
& $P examples/manual_lab/lab.py run "$Lab/configs/random.json" --resume
```

预期：不重复增加预测。更改 seed、方法或输入后应新建输出目录，不能把新实验当成恢复。

## 2. 六个 baseline 与比较

下面五条逐条执行，每次打开对应的 `predictions.jsonl` 和 `calls.jsonl`。

```powershell
& $P examples/manual_lab/lab.py run "$Lab/configs/all_at_once.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/step_by_step.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/binary_search.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/a2p.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/echo.json"
```

| 方法 | 重点观察 |
| --- | --- |
| random | 0 次模型调用，随机选择 actor 和事件 |
| all_at_once | 整条轨迹进入一次请求，返回 actor、步骤和原因 |
| step_by_step | 请求只包含当前前缀；模拟器默认在首次肯定判断后停止 |
| binary_search | 用上下半区判断缩小区间；记录中的步骤最终映射回原始事件 |
| a2p | 一次调用、完整轨迹、自己的归因 prompt |
| echo | 独立包；默认三位分析者的 agent/step 两层共六次调用；检查各自温度和 top_p |

此合成数据的 gold 是第二个事件 Solver；mock 常选第一个事件。`status=ok` 只说明预测格式和映射合法，准确率低不是基础设施失败。

```powershell
& $P examples/manual_lab/lab.py compare "$Lab/runs/random" "$Lab/runs/all_at_once" "$Lab/runs/step_by_step" "$Lab/runs/binary_search" "$Lab/runs/a2p" "$Lab/runs/echo" --output "$Lab/comparison.csv"
& $P examples/manual_lab/lab.py compare "$Lab/runs/all_at_once" "$Lab/runs/a2p" --output "$Lab/comparison.md"
Get-Content "$Lab/comparison.md"
```

预期：表中方法分别列出，protocol_id 相同。使用 CSV 查看数值，method_id / method_version 用于区分变体。

## 3. 不调用模型，重新评分和检查单条结果

```powershell
$Before = (Get-FileHash "$Lab/runs/echo/calls.jsonl").Hash
& $P examples/manual_lab/lab.py inspect "$Lab/runs/echo"
$After = (Get-FileHash "$Lab/runs/echo/calls.jsonl").Hash
Write-Host "调用记录未变化:" ($Before -eq $After)
```

预期：True；metrics 和报告重算，模型账本不变。检查 `usage`：真实服务未返回的费用不能被当成零。Mock 的 token 用量/费用不是服务商计费。

下面是直接使用公共 Python API 的另一种入口：

```powershell
& $P -c "from easyattrib import Results; r=Results(r'$Lab/runs/echo'); sid=r.run['protocol']['sample_ids'][0]; print(r.inspect(sid))"
```

## 4. 样本、参考答案、重复次数和比较隔离

复制文件再修改；始终给新实验设置新 output。

```powershell
Copy-Item "$Lab/configs/all_at_once.json" "$Lab/configs/two-samples.json"
notepad "$Lab/configs/two-samples.json"
```

将 `dataset.limit` 改为 2，`output` 改为 `../runs/two-samples`，`experiment.repeats` 改为 2。

```powershell
& $P examples/manual_lab/lab.py preview "$Lab/configs/two-samples.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/two-samples.json"
& $P examples/manual_lab/lab.py compare "$Lab/runs/all_at_once" "$Lab/runs/two-samples" --output "$Lab/should-not-exist.csv"
```

预期：两样本 × 两次重复，共四条预测；每次重复分母为 2，调用 ID 按 repeat 隔离。比较必须拒绝不同协议。要指定样本，复制 preview 中的真实 ID，用 `sample_ids: ["实际ID"]` 替换 limit；不能同时保留 limit 和 sample_ids。

再复制一份配置，设置 `task.reveal_answer=true`、`output=../runs/with-answer` 后运行。检查 cases 和实际请求中出现任务答案 `4`，但不出现归因标签或 PRIVATE_GOLD_REASON。与原无答案实验 compare 应被拒绝。`task.profile` 改为 `paper-reproduction` 也应得到不同协议；名称本身不证明论文数值复现。

把 `task.step_tolerance` 改为 1，另存新输出后运行。检查 metrics 的 `step_within_k_accuracy`；它按事件序号距离计算，不改变 exact step_accuracy。跨容差设置比较也应被拒绝。

## 5. 修改 prompt，检查快照与恢复保护

```powershell
notepad "$Lab/prompts/system.txt"
```

在已有内容末尾增加 `Distinguish the root cause from later symptoms.`，保存。

```powershell
& $P examples/manual_lab/lab.py preview "$Lab/configs/variant.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/variant.json"
& $P examples/manual_lab/lab.py compare "$Lab/runs/all_at_once" "$Lab/runs/variant" --output "$Lab/prompt-comparison.md"
```

检查：实际请求中有新增句子；run.json 保存完整模板、来源与哈希；原 baseline 文件没有变化。分数不必改变，Mock 不评价 prompt 优劣。

再修改一次 system.txt，然后执行：

```powershell
& $P examples/manual_lab/lab.py run "$Lab/configs/variant.json" --resume
```

预期拒绝恢复。为修改后的 prompt 将配置 output 改为 `../runs/variant-v2`，再运行。外部文件不是只记录文件名，内容变化必须被识别。

也可以把 method 改成内联模板形式：

```json
{"name":"all_at_once","variant":"inline-prompt","prompts":{"system":"Analyze the trace carefully."}}
```

同一槽不能同时指定 prompts 和 prompt_files。查看默认模板和允许变量：

```powershell
& $P -c "from easyattrib import AllAtOnce; m=AllAtOnce(); print(m.prompt_templates()); print(m.prompt_variables_for('user'))"
```

复制一份配置，在 user 模板写入 `{{unknown_variable}}`，preview 应报错；拼错槽名或空模板也应拒绝。可以替换整个 user 模板来删减内容，但必须保留方法解析器要求的输出格式，并记录删掉了哪些证据。

## 6. 方法参数与模型参数

复制 step_by_step 配置，method 改成下面对象，新 output 设为 `../runs/strict-steps`：

```json
{"name":"step_by_step","variant":"strict-steps","parameters":{"unexpected_response":"error"}}
```

binary_search 支持 `ambiguous_response: "error"`，默认是 `"random"`。两者分别用自己的参数名。用 preview 查看保存的参数，使用 run 执行；写不存在的参数或不支持的值应直接报错。

复制 echo 配置，改成下面 method，新 output 设为 `../runs/echo-one`：

```json
{"name":"echo","variant":"echo-one","parameters":{"context_mode":"appendix","threshold":0.4,"temperatures":[0.2],"top_p":0.8}}
```

执行后检查：调用数从六次变成两次；submitted_parameters 中 temperature=0.2、top_p=0.8。还可换 `context_mode` 为 expanded，对照请求如何组织上下文。非法 threshold=1.5、空 temperatures 或未知 role 应被拒绝。角色、阈值和各方法参数全集见 [方法改装说明](modify-method.md)。

方法 parameters 和 model.parameters 是两层设置。ECHO 每次调用的 temperature/top_p 覆盖模型全局值。真正检验服务商是否接受生成参数，要到真实 API 环节。

## 7. 新方法接入、弃权和算法修改

已经准备好 `$Lab/my_method.py`。这是用户项目中的独立 Python 方法，默认按 offset 选择事件，不调用 LLM。

```powershell
notepad "$Lab/my_method.py"
& $P examples/manual_lab/lab.py validate "$Lab/my_method.py:MyMethod" --offset 1
& $P examples/manual_lab/lab.py run "$Lab/configs/custom.json"
& $P examples/manual_lab/lab.py compare "$Lab/runs/all_at_once" "$Lab/runs/custom" --output "$Lab/custom-comparison.csv"
```

这里 validate 是你手动调用一次产品的接入校验功能，不运行测试套件。预期报告 ok=true；offset=1 在本合成数据上选中 Solver / 事件 1，joint_accuracy=1。它只是人为选中的教学例子。

复制 custom 配置，offset 改为 99，output 改为 `../runs/custom-abstain`。运行后应为 `abstained`，n 仍为 1，准确率为 0；不能把弃权样本从分母删掉。

在 my_method.py 中将 `event = events[self.offset]` 改为 `event = events[-1]`，同时把 version 改为 `"2"`。旧 custom 目录 resume 应被拒绝。复制配置、用新 output 运行后应选择 Reviewer / 事件 2。这样可以直接修改算法，不改 Runner。

要演示接入错误，可临时将 predict 最后一行改为 `return {"actor": event.actor}`，手动 validate 应显示返回类型错误；run 会保存 `method_failed`。完成后恢复源码。不要在恢复实验过程中编辑这些代码。

## 8. 导出 baseline，在用户目录修改完整实现

```powershell
& $P examples/manual_lab/lab.py export binary_search "$Lab/exported_search"
Get-ChildItem "$Lab/exported_search"
Copy-Item "$Lab/configs/binary_search.json" "$Lab/configs/exported.json"
notepad "$Lab/configs/exported.json"
```

将 method 改为 `{"entry":"../exported_search:Method"}`，output 改为 `../runs/exported-search`。

```powershell
& $P examples/manual_lab/lab.py run "$Lab/configs/exported.json"
& $P examples/manual_lab/lab.py compare "$Lab/runs/binary_search" "$Lab/runs/exported-search" --output "$Lab/export-comparison.md"
```

先检查未改版的请求内容、预测 actor/event_id 与原方法一致。比较时忽略运行时间、调用时间和方法来源身份。随后查看 algorithm.py、prompts.json、settings.json、依赖和许可证。修改算法的 predict / parse / format_trace，或 prompts.json；更新方法版本/变体名称，设置新 output 再运行。JSON 模板会覆盖导出源码里的默认模板，修改模板应编辑 prompts.json。

同样可分别导出其他五个方法，检查文件齐全。重复导出到已有目录应拒绝覆盖。ECHO 导出仍需要相应依赖和许可证。

以上已覆盖本地文件和包目录 entry；已安装模块形式可手动预览：

```powershell
& $P -c "from easyattrib import load_method; print(load_method('easyattrib_echo:Echo').configuration())"
```

## 9. 亲手 Ctrl+C：已有响应的样本内恢复

此处使用单样本、连续两次相同请求的教学方法。暂停只影响等待时机，不改变方法的输入、输出或请求内容。不要在中断与恢复之间修改 lab.py / support.py 或安装版本。

```powershell
$env:EASYATTRIB_LAB_PAUSE = 'after-first'
& $P examples/manual_lab/lab.py interrupt "$Lab/recovery-completed"
```

看到 `Response 1 is saved. Press Ctrl+C now` 后，**亲手按 Ctrl+C**。不要按 Enter。预期退出码 130。随后：

```powershell
Get-Content "$Lab/recovery-completed/calls.jsonl"
& $P examples/manual_lab/lab.py inspect "$Lab/recovery-completed"
```

观察：第一次调用已有 started + completed；样本尚未完成，可能还没有 predictions.jsonl。inspect 会离线重算，此时 n=1、unfinished=1、准确率为 0。

```powershell
Remove-Item Env:EASYATTRIB_LAB_PAUSE
& $P examples/manual_lab/lab.py interrupt "$Lab/recovery-completed" --resume
```

观察：方法重新执行，但第一次 ctx.chat 复用账本；只有第二次请求进入模拟 transport。最终 ledger 总计两次 started、两次 completed，预测一条、状态 ok。虽然两次 prompt 一样，因为调用序号不同，不能合并为一次。

再执行相同 --resume，预期没有 `SIMULATED transport invocation` 输出，账本和预测条数不变。新输出目录则是独立实验，会重新产生两次请求。

## 10. 亲手 Ctrl+C：请求已开始但结果不确定

```powershell
$env:EASYATTRIB_LAB_PAUSE = 'in-flight'
& $P examples/manual_lab/lab.py interrupt "$Lab/recovery-uncertain"
```

看到 `Ledger says started; no response saved` 后，**亲手按 Ctrl+C**。这模拟请求发出后未记录响应的状态，不会真的发网络请求。

```powershell
Remove-Item Env:EASYATTRIB_LAB_PAUSE
Get-Content "$Lab/recovery-uncertain/calls.jsonl"
& $P examples/manual_lab/lab.py interrupt "$Lab/recovery-uncertain" --resume
```

观察：只有 started；普通恢复不能自动再次请求。生成的样本状态为 uncertain，脚本退出码 2，api_attempts 仍为 1。你已检查账本并决定允许重试后执行：

```powershell
& $P examples/manual_lab/lab.py interrupt "$Lab/recovery-uncertain" --resume --retry-failed --replay-uncertain
```

预期最终 ok；api_attempts=3（原来不确定的一次 + 明确允许重做的一次 + 第二阶段一次），completed_responses=2。predictions.jsonl 可以保留 uncertain 和成功两个历史版本；Results 取同一 repeat/sample 的最后记录，不重复计入分母。

两个开关分别表示“重新处理失败样本”和“允许重发不确定请求”。真实 API 下重发可能再次计费。此实验只验证本地恢复机制，不代表服务端可以撤销或恢复请求。

## 11. 手动制造错误，观察记录与重试

以下每条都是独立演示，逐条运行并查看 metrics、predictions 和 calls。没有网络调用。

```powershell
& $P examples/manual_lab/lab.py interrupt "$Lab/fault-malformed" --mode malformed
& $P examples/manual_lab/lab.py interrupt "$Lab/fault-invalid" --mode invalid
& $P examples/manual_lab/lab.py interrupt "$Lab/fault-rate-limit" --mode rate-limit
& $P examples/manual_lab/lab.py interrupt "$Lab/fault-context" --mode context-limit
& $P examples/manual_lab/lab.py interrupt "$Lab/fault-uncertain" --mode uncertain
```

| 模式 | 预期观察 |
| --- | --- |
| malformed | parse_failed；原始响应保留，不额外请模型修格式；教学方法先完成两次请求再解析 |
| invalid | invalid_prediction；未知 actor 不被自动改为 gold；固定分母仍为 1 |
| rate-limit | 首次模拟 429 后有限重试，最终 ok；三次 started、两次 completed、一次 failed |
| context-limit | model_failed；一次请求后停止，不自动压缩或截断轨迹 |
| uncertain | uncertain；不会自动重试不确定失败 |

模拟器始终处于同一故障模式。不要通过更改 --mode 试图恢复旧目录；模型配置变化应拒绝恢复。对确定的失败，`--retry-failed` 会重跑方法但复用已有调用记录，不能当作强制购买新响应；需要新目录建立新的实验。

## 12. 并发写入与配置错误

开启第一个终端，用 after-first 在一个新目录暂停，但暂时不要 Ctrl+C。第二终端设置相同 `$P`、`$Lab`，对同一目录执行 interrupt --resume，预期被运行锁拒绝。回到第一终端按 Ctrl+C，再按第 9 节恢复。锁由操作系统管理；`.lock` 文件可以一直存在，不能凭文件存在判断进程仍在运行，也不应通过删除它绕过活动进程的锁。

再复制一个配置，每次只制造一个错误并执行 preview：

- method 拼错；method 对象同时含 name 和 entry。
- 删除模型方法的 model 字段；应报必须显式提供模型，而不是静默变成 Mock。
- 设置 limit=0，或同时写 limit 和 sample_ids。
- resume 写成字符串 `"false"`，或顶层把 resume 拼成 resuem。
- 用不存在的样本 ID、数据路径、方法文件。
- 将输出设为已有目录，直接 run；应拒绝覆盖。

保留原始运行证据；不要为了继续实验删掉失败记录。

## 13. 三类数据适配与排除记录

prepare 已生成三种原生形状的**合成**文件：Who&When JSON 目录、TracerTraj ZIP（含 train/test）、TraceElephant ZIP（metadata + step_records）。

```powershell
& $P examples/manual_lab/lab.py preview "$Lab/configs/tracertraj.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/tracertraj.json"
& $P examples/manual_lab/lab.py preview "$Lab/configs/traceelephant.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/traceelephant.json"
```

观察：Who&When 事件为 0/1/2，TracerTraj 和 TraceElephant 保留 11/24/40；TracerTraj ZIP 中 train 不参与。TraceElephant cases 保留 input/output/tool_logs 和公开系统上下文，归因标签独立保存。

要检查严格加载和排除：备份 `data/whowhen/two.json` 到 data 目录之外，然后把原文件的 mistake_step 改为 `"999"`。preview 现有配置应报数据异常；即使 limit=1，适配器仍会先加载数据再截取。复制配置，dataset 增加 `"on_error":"exclude"`，使用新 output；preview 应剩下一个合法样本，并在 provenance.excluded 中列出被排除文件及原因。恢复数据后再做其他实验。

还可将第二份样本第一条 history 的 content 改成：

```json
[{"type":"image_url","image_url":{"url":"example-image"}}]
```

严格模式应拒绝显式多模态记录；exclude 应留下排除说明。不要把排除后的子集宣称为完整 benchmark。

真实数据阶段：按 [数据说明](datasets.md) 的发布方链接自行取得原始数据，放入本地 data 目录。复制对应配置，把 dataset.path 改成真实路径（推荐绝对路径），先 preview，再以 random 跑一条，最后逐个换成五种模型方法。每个方法设独立 output，同一数据集固定相同 sample_ids。三个数据集分别比较，不混成一张同协议表。至少覆盖 3×6 个组合，并记录数据版本、实际样本数和排除项。

如果使用 Parquet，先安装：

```powershell
& $P -m pip install -r requirements-parquet.txt
```

然后把 whowhen 或 tracertraj 的 path 指向所取得的原生 Parquet 文件，preview 核对编号、字段和标签。准备脚本不生成 Parquet；未取得文件时把这项标为未执行。不同发布格式可能不是同一数据版本。

自己有新数据结构时，按 [添加数据集](add-dataset.md) 构造 Dataset / Case / Event / Label，用 Python Experiment 运行。也已准备好可改的最小代码：

```powershell
& $P examples/manual_lab/custom_dataset.py "$Lab/custom-dataset-run"
& $P examples/manual_lab/lab.py inspect "$Lab/custom-dataset-run"
```

检查预测保留非连续的原始事件 ID，修改 custom_dataset.py 中的事件和独立标签即可接自己的数据。当前配置入口只识别已有三个 adapter，自定义 Dataset 应直接走 Python API。

## 14. 真实模型 API：先一条，再扩展

```powershell
notepad "$Lab/configs/real.json"
```

填写真实 model、base_url 和服务支持的 parameters。base_url 是 API 根路径，客户端会追加 `/chat/completions`；不要重复填完整端点。real.json 默认使用教学数据的一条样本，适合先检查连通性。API Key 只放环境变量：

```powershell
$SecureKey = Read-Host 'API Key' -AsSecureString
$env:EASYATTRIB_API_KEY = [System.Net.NetworkCredential]::new('', $SecureKey).Password
Remove-Variable SecureKey
& $P examples/manual_lab/lab.py preview "$Lab/configs/real.json"
& $P examples/manual_lab/lab.py run "$Lab/configs/real.json"
```

run 才会发送实际请求。检查服务商模型名、原始响应、finish_reason、submitted_parameters、usage、耗时、预测合法性。服务不支持参数会明确失败；根据服务文档修改后用新输出目录重跑。不要将 API 连通与归因准确率混为一谈。

再切到真实数据，先固定一条 sample_ids；逐个方法扩展，每种方法独立 output。step_by_step 调用数随轨迹增长，ECHO 默认每样本六次；先看轨迹长度，再决定扩大样本量。不存在自动预算控制。

完成模型 A 后，复制配置、填写模型 B，输出目录用 `real-model-B-方法名`。两个模型各自比较原版、prompt 变体和自定义方法；不同模型不能直接 compare。若 custom 方法不需要模型，也可以保留相同模型配置，以满足共同协议；它本身仍然不会调用 API。

真实 API 中断时可以按 Ctrl+C，但时机不确定。先 inspect 判断已完成还是 uncertain，再按第 9/10 节选择恢复方式。不要在真实 API 账本中手动伪造 completed。

结束后移除当前进程环境变量：

```powershell
Remove-Item Env:EASYATTRIB_API_KEY
```

## 15. 手动验收记录表

| 项目 | 证据 | 你的结论 |
| --- | --- | --- |
| 安装核心与 ECHO | 版本、导入路径 | 待填写 |
| 六方法运行、调用路径 | 各自 calls / predictions | 待填写 |
| 三种 adapter、原生编号 | preview、cases、labels | 待填写 |
| 样本子集 / repeats / seed | run.protocol、调用命名空间 | 待填写 |
| 标签隔离 / 参考答案开关 | cases 和实际请求 | 待填写 |
| exact 与容差评分、固定分母 | metrics、故障与弃权结果 | 待填写 |
| 报告 / 离线重算 / 单例查看 | CSV、Markdown、账本哈希 | 待填写 |
| 同协议比较与跨协议拒绝 | 比较表、错误信息 | 待填写 |
| prompt / 参数 / 外部模板快照 | variant run 和实际消息 | 待填写 |
| 模板、源码导出、方法加载与改装 | 用户代码、对比结果 | 待填写 |
| 已完成调用复用 | 手动中断前后账本 | 待填写 |
| uncertain 显式重放 | 手动中断前后账本 | 待填写 |
| 失败保留 / 有限重试 / 不隐式修复 | fault-* 目录 | 待填写 |
| 运行锁 / 不覆盖 / 变更拒绝恢复 | 操作记录、错误输出 | 待填写 |
| 异常数据与多模态排除 | provenance.excluded | 待填写 |
| 真实数据 3×6 组合 | 固定样本、状态、结果目录 | 待填写 |
| 至少两种真实模型配置 | 各模型运行记录、失败与用量 | 待填写 |
| 外部研究者独立接入 | 环境、步骤、问题、开发者介入 | 待填写 |

手动流程并不证明所有边界都正确。官方逐字 prompt 对齐、所有二分分支、投票平局、历史评分兼容、磁盘写入损坏与敏感信息边界等，不能凭一次正常演示判定全部通过；若本轮未逐项检查，记录为未执行。原有自动测试仍保留在仓库，但本教程不调用它们。

目前没有 Web UI、正式产品 CLI、本地权重加载、高并发、自动预算控制或完整论文数值复现；这些不是上述手动验收的失败项。M2 的真实 API 和外部研究者试用须以实际执行证据补齐。
