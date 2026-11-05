# Quick start

Install the complete wheel. ECHO is included:

```sh
python -m pip install easyattrib-0.1.5-py3-none-any.whl
```

Create your own quickstart.py:

```python
from easyattrib import Experiment, MockModel, demo_dataset

Experiment(demo_dataset(), "all_at_once", MockModel()).run("runs/demo", resume="auto")
```

Run `python quickstart.py`. No key or dataset download is needed.
For the complete workflow, read the [English](user-guide.en.md) or [Chinese](user-guide.zh.md) manual.

If you have a source checkout, `python examples/quickstart.py` additionally runs all six methods with a deterministic mock on a synthetic trace.
It writes one run per method and CSV/Markdown comparison tables. This checks
execution, not model quality. The synthetic trace is not a fourth benchmark.

Each run contains:

| File | Purpose |
| --- | --- |
| `run.json` | Effective settings, selected sample IDs, source hashes and protocol identity. |
| `cases.json` | Visible input snapshot for offline inspection and scoring. |
| `labels.json` | Evaluation-only attribution labels. Never passed to a method. |
| `predictions.jsonl` | Durable per-sample predictions and statuses, across repeats. |
| `calls.jsonl` | Request starts, responses, usage, failures and uncertain requests. |
| `metrics.json` | Per-repeat scores with fixed selected-sample denominators. |

Use `Results(path).inspect(sample_id)` to inspect a prediction and its calls.
Use `Results(path).rescore()` to score without model access. Evaluation snapshots
are hash-checked; accidental changes cause an error rather than a new score.

Start with the Python API. `examples/configured_run.py` also demonstrates reading
a JSON config, but is an example script rather than an additional CLI product.

