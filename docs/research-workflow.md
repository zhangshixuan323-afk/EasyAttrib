# Reproduction, ablations and error analysis

## Start offline

Run `python examples/quickstart.py` after installing the package, then
`python examples/research_workflow.py` to produce a summary and an HTML report.
These examples use synthetic data and explicit Mock models. Their scores say
nothing about real attribution quality.

## One pinned benchmark recipe

`configs/recipes/whowhen-hand-crafted.json` selects all 58 Hand-Crafted files
at dataset revision `59b9fcba1aaed7bbf206b5f4d3c68b8face2f49c`. It records every
filename and SHA-256; the runner rejects a mismatch with the bundled catalog.
The file set plus deterministic adapter fixes the sample set; native sample IDs
are persisted in every run. No dataset is bundled.

The method is `all_at_once`; reference answers are visible. The scorer is
`single-error-2`, with exact native event matching, zero extra tolerance and all
samples in the accuracy denominator. The selected model is `gpt-4o-2024-08-06`
at `https://api.openai.com/v1`, temperature 0, top_p 1 and max_tokens 16384.
There are three repeats, local RNG seed 42 and two retries for known retryable
failures. Local RNG seed does not guarantee deterministic provider responses.
Credentials come from `EASYATTRIB_API_KEY` and are not stored in the recipe.

This is a **unified-protocol adaptation**, not a verified exact reproduction.
[Who&When Table 1](https://arxiv.org/html/2505.00212v2#S4.T1) reports GPT-4o
All-at-Once with ground truth on Hand-Crafted: agent accuracy **55.17%** and
step accuracy **5.26%**. The paper does not uniquely specify the attribution
model snapshot and uses provider defaults for inference. Our snapshot, explicit
parameters, repeats, strict scorer and pinned public release are documented
choices; their equivalence to the original evaluation is not established.

| Metric | Paper reference | Project measured | Difference |
| --- | --- | --- | --- |
| Agent accuracy | 55.17% | Not run | Not available |
| Step accuracy | 5.26% | Not run | Not available |

The recipe is shipped with the package. From 0.2.2 the installed command runs the
same functions as `tools/run_benchmark.py`:

```sh
easyattrib recipe list
easyattrib recipe reference whowhen-hand-crafted --out runs/reference.csv
easyattrib recipe run whowhen-hand-crafted --output runs/whowhen-hand-crafted
easyattrib recipe run whowhen-hand-crafted --output runs/whowhen-hand-crafted --resume
easyattrib recipe reference whowhen-hand-crafted --results runs/whowhen-hand-crafted --out runs/measured.csv
```

Only `recipe run` downloads data and calls the model. The repository script below
remains available.

Generate the reference table without downloading or calling a model:

```sh
python tools/run_benchmark.py configs/recipes/whowhen-hand-crafted.json --output runs/reference.csv
```

To execute the real benchmark, explicitly add `--run` and set the credential:

```sh
python tools/run_benchmark.py configs/recipes/whowhen-hand-crafted.json --output runs/whowhen-hand-crafted --run
```

This command downloads pinned data and makes paid provider calls. The selected
historical model must be available to your account; there is no fallback to a
new model. It writes `reference-comparison.csv` and `analysis.html` after the run.
Use the same command with `--resume` after interruption. Unknown-completion
requests retain the standard explicit replay protection.

To regenerate the comparison offline from a completed run:

```sh
python tools/run_benchmark.py configs/recipes/whowhen-hand-crafted.json --results runs/whowhen-hand-crafted --output runs/measured.csv
```

The exporter verifies dataset hashes, selection, method configuration, model,
scorer, seed and repeats. Synthetic/Mock or unrelated runs cannot populate the
reference table. Failed predictions remain in the denominator; unfinished runs
are rejected. A numeric deviation describes the adaptation, not proof of faithful
reproduction. No real-model benchmark was executed as part of these code changes.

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
`easyattrib report RUN --out runs/analysis.html`, `easyattrib usage RUN` and `easyattrib rescore RUN`.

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
