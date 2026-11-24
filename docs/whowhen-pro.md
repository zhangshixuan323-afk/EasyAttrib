# Who&When Pro (text)

Use `dataset.name: whowhen_pro`. Only the official **text** release is supported:
6,257 cases across alfagent, debate, dylan, macnet, magentic-one, mathchat,
metagpt and smolagents. Image/video records are not silently converted or skipped.

```yaml
dataset:
  name: whowhen_pro
  limit: 10
method: falat
model: ./backbone.yaml
output: ./runs/pro-falat
```

Omitting `path` downloads only `data/text.jsonl` (about 76 MB) into the usual
dataset cache. Revision `0bd196c8a040841c4ae167ab33cc8151de246f1f` and SHA256
`51403bfd1b6570d0a9f8e62d25a50aa62504cb1264c33a3627ead893b7e2dd51` are pinned.
The whole text file is downloaded even for a small limit. `limit: full` selects
all text records. No local train/test split is applied or implied.

Offline use accepts a local text.jsonl, a folder containing it, or the release
root containing data/text.jsonl:

```yaml
dataset:
  name: whowhen_pro
  path: ./data/text.jsonl
  limit: full
```

Python: `from easyattrib import load_whowhen_pro`.
CLI: `easyattrib experiment new pro-falat --dataset whowhen_pro --method falat`.
Existing run/resume/report/compare, sample_ids, limit and prompt editing apply.
Reference task answers are unavailable; keep `task.reveal_answer: false`.

Official renderer/scorer commit: `2c0d925a224a0a207cdd9669ffed5db911d19abd`
from ag2ai/whowhen_pro. Rendered action coordinates remain strings (including
`0`, `0.1`, `1.0`). Full rendered text is retained without additional compression.
Separate observed final answers are non-attributable trailing context events.
Only public task query, trajectory and agent roster enter inference. Injection
metadata, accepted_predictions and ground_truth remain outside Case.

Label.accepted_actors and Label.accepted_event_ids preserve independently accepted
axes, including round-level labels and alternate annotations. The original actor
and event_id fields are representative accepted values, not exclusive answers.
Snapshots and HTML reports retain/display alternatives. MAE and tolerance metrics
use ordinal distance to the nearest accepted action, not numeric subtraction of
composite coordinates. The scorer version is single-error-3; older single-label
snapshots load with empty alternatives and retain their original scoring semantics.

Metrics follow **EasyAttrib's sample-level micro average**, including single-agent
cases. Joint means Who AND When; invalid/abstained predictions count as incorrect.
These are not the official framework-macro leaderboard, its multi-agent-only Who
denominator, error-mode macro-F1 or three-axis joint accuracy. Existing baselines
do not predict error mode. Benchmark comparisons must use the same selected cases
and this documented protocol.

Sources: https://huggingface.co/datasets/Leoxx/whowhen_pro and
https://github.com/ag2ai/whowhen_pro. See licenses/WhoWhenPro-NOTICE.txt.
