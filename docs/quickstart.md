# Quick start

Install the core package and the ECHO companion from the repository root:

```sh
python -m pip install -r requirements.txt
python examples/quickstart.py
```

The example runs all six methods with a deterministic mock on a synthetic trace.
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

