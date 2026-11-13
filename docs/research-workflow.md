# Reproduction, ablations and error analysis

## Start offline

Run `python examples/quickstart.py` after installing the package, then
`python examples/research_workflow.py` to produce a summary and an HTML report.
These examples use synthetic data and explicit Mock models. Their scores say
nothing about real attribution quality.

## Explicit-variable ablations

Command line: `easyattrib summarize RUN... --vary model.model --vary seed --out runs/backbone-summary.csv`.

```python
from easyattrib import Results, summarize

rows = summarize(
    [Results(path) for path in run_paths],
    varying=("model.model", "seed"),
    output="runs/backbone-summary.csv",
)
```

Model conditions remain separate rows. Seeds/repeats are replicate axes and their
values/counts remain visible. Metrics are equally weighted across repeats; sample
standard deviation is null with only one repeat. Tables include successful,
failed, abstained and unfinished counts. These are descriptive statistics, not
confidence intervals. Independent run directories must not be supplied twice.

Allowed variable paths are `model`, `model.*`, `method`, `method.*`, `seed` and
`repeats`. Unlisted settings and engine identity must match. Evaluation snapshots,
labels, sample ordering, aliases and scorer must always match. Declare only the
variables you actually changed; broad `model`/`method` declarations intentionally
permit more differences. `compare()` remains the strict same-protocol entry.

## Offline error analysis

Command line: `easyattrib inspect RUN SAMPLE_ID`, `easyattrib diff RUN BASELINE --out runs/differences.html`,
`easyattrib report RUN --out runs/analysis.html`, `easyattrib usage RUN` and `easyattrib metrics recompute RUN`.

```python
result = Results("runs/experiment")
record = result.inspect("sample-id", repeat=0)
result.save_html("runs/analysis.html")
result.save_html("runs/differences.html", other=Results("runs/baseline"))
```

`inspect` includes case, gold, prediction, correctness and calls, including
unfinished samples. HTML embeds all data and scripts locally: search text, filter
status/correctness/change, inspect marked gold/predicted events, and expand
prompts, raw responses, usage and timing. Sample text is escaped, never executed.
Differences mean current run relative to baseline; comparisons require matching
evaluation snapshots, repeat count and engine. Active writers are rejected while
reports take a consistent snapshot. Reports contain the recorded traces and labels.
