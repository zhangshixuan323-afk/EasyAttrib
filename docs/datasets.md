# Dataset support

The complete 0.1.3 wheel supports automatic preparation:

```python
from easyattrib import prepare_dataset
dataset = prepare_dataset("whowhen", limit=1)
```

In an experiment config, use `dataset: {name: whowhen, limit: 1}` with no path.
Choose tracertraj or traceelephant the same way. Who&When fetches selected JSON
files from the pinned revision; the other datasets cache their original ZIP once.
TraceElephant defaults to the explicitly recorded text-only subset. Requested
counts must be available; the package never silently returns fewer valid samples.
Data is downloaded from the publisher, checksum-verified, and cached under
~/.cache/easyattrib/datasets (override with cache_dir). No raw data is redistributed
in the package. Offline reuse verifies cached checksums. Fixed-config resume uses
the run's saved sample snapshots, even if the data cache is no longer available.

| Dataset | Adapter input | Numbering and scope |
| --- | --- | --- |
| Who&When | Native JSON tree, JSONL, or optional Parquet. | Labels use zero-based history ordinals. Native JSON is preferred for the verified release; Parquet can lag JSON corrections. |
| TracerTraj | Released ZIP, extracted test JSONL/JSON, or optional Parquet. | Defaults to explicit `history[].step`; release archive reader selects test members only. |
| TraceElephant | Native `data.zip` or extracted `trace_metadata.json` / `step_records.json`. | Native `step_id` is retained. Full input, output, tool logs and public system metadata are preserved. |

Who&When source: [publisher](https://huggingface.co/datasets/Kevin355/Who_and_When).
The verification download uses revision `59b9fcba1aaed7bbf206b5f4d3c68b8face2f49c`.
Canonical aliases explicitly cover `Websurfer` → `WebSurfer`, and the listed
Orchestrator thought/final-answer suffixes. Other names are preserved.

TracerTraj source: [AgenTracer data v1.0.0](https://github.com/bingreeky/AgenTracer/releases/tag/data-v1.0.0).
The archive contains 790 test samples across Agentic, Coding and Math. It is an
expanded release, not the original paper's exact test set. Some Agentic samples
use the generic `assistant` label; report that domain separately. The downloaded
archive SHA-256 is `a4615b2defacc5ec181239da299055e240444b44b414bd7db3d1471c9aa5826d`.
Its release README does not specify a redistribution license. Keep raw data outside
the package and resolve terms before redistributing it.

TraceElephant source: [publisher](https://huggingface.co/datasets/TraceElephant/TraceElephant/tree/main),
CC BY 4.0. Its public archive contains 220 annotated traces. Explicit image/video/
audio input is incompatible with the M1 text-only task. Strict loading reports
these cases; `on_error="exclude"` records a named text-only subset, not a claim to
evaluate the full benchmark. The verified local archive has SHA-256
`8e5df3e402abfa6666ae1b656a5d516395134163774b5da1a3abae99cb83a582`.
The adapter explicitly aliases `MagenticOneOrchestrator` to `Orchestrator`, retaining
both the native actor in the trace and alias policy in the evaluation protocol.

All adapters fingerprint actual input content and record exclusions. They do not
copy raw datasets into source control or infer labels from predictions. Paper
licenses and repository code licenses do not automatically license every dataset;
publisher terms must be checked for a public redistribution.

