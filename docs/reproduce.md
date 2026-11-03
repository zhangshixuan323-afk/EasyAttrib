# Reproduce and compare baselines

1. Obtain the dataset from its publisher. Record its revision, file hashes and license.
2. Load its native adapter. Inspect any `DatasetLoadError.anomalies`.
3. Select explicit sample IDs with `dataset.subset(ids)`.
4. Choose visible task information through `SingleErrorTask(reveal_answer=...)`.
5. Supply your model ID, base URL, credential environment name and generation parameters.
6. Run each method in a separate directory using the same dataset, task and model configuration.
7. Compare only runs with the same protocol identity.

```python
from easyattrib import Experiment, SingleErrorTask, compare

task = SingleErrorTask(profile="unified", reveal_answer=False, step_tolerance=0)
a = Experiment(dataset, "all_at_once", model, task=task, seed=42).run("runs/a")
b = Experiment(dataset, "a2p", model, task=task, seed=42).run("runs/b")
compare([a, b], "runs/comparison.csv")
```

`unified` means shared comparison conditions. `paper-reproduction` identifies
an intended original-experiment configuration; it does not certify matching
published numbers. The latter is a separate protocol and cannot be directly
mixed with unified runs. See the two example configs in `configs/`.

For the original A2P experiment, consult arXiv:2509.10401v2 for the gpt-oss-120b
backbone and 20,000 output-token limit. For ECHO, consult arXiv:2510.04886v2 for
Claude 3.5 Sonnet v2, three analysts, temperatures 0.3–0.9 and threshold 0.3.
Supply an available, pinned model endpoint yourself. Changing the backbone is
a method-transfer experiment, not original-paper numerical reproduction.

Canonical scoring uses exact event IDs and explicit dataset actor aliases.
Agent and step scores are independent; Joint Accuracy requires both. Abstention,
invalid predictions, parse failures, model failures, uncertainty and unfinished
samples remain in the fixed denominator. Step ±k uses event ordinal distance,
not the numeric difference between arbitrary original event IDs.

The historical Who&When `evaluate.py` uses substring matching and a restrictive
actor regex. `easyattrib.legacy.score_whowhen_legacy` reproduces that calculation
for auditing old outputs and labels it explicitly. It is never the default scorer
and must not be presented as exact accuracy.

## Resume and independent sampling

`resume=True` validates effective settings, inputs, labels and implementation
hashes. Completed samples are skipped. For an interrupted sample, each method
call reuses a saved response with the same call ordinal and request hash.

Identical prompts at different call ordinals are **not** merged. Repeats and
new run directories have independent request namespaces. Seed controls local
random choices; it does not promise deterministic remote model sampling.

A request saved as started but without a confirmed outcome is uncertain. Resume
does not automatically purchase it again. After inspecting the ledger, explicitly
use `replay_uncertain=True` (and `retry_failed=True` if the uncertain sample already
has a prediction record) to permit a new attempt. This can incur another charge.
Known completed responses are always reused. A fresh remote retry of an already
recorded terminal failure should be a separately identified new experiment.

Only rate-limit responses with a known failure are automatically retried, up to
the configured bound. Ambiguous network/server failures are marked uncertain.
Context-limit errors and malformed model answers do not trigger summarization,
truncation or another judging call. Unknown fees remain `null`.

