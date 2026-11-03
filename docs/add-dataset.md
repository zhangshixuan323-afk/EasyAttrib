# Add a dataset

Create a `Dataset` from separate `Case` and `Label` objects. No Runner changes
are needed. A dataset adapter is responsible for the original annotation semantics.

```python
from easyattrib import Dataset, Case, Event, Label

case = Case("case-1", (
    Event("source-step-17", "Planner", "Original text", source_ref="trace.json#/events/0"),
    Event("source-step-41", "Solver", "Original text", source_ref="trace.json#/events/1"),
), question="Original task")
dataset = Dataset("my-dataset", "revision-or-hash", (case,),
                  {case.id: Label("Solver", "source-step-41")},
                  provenance={"source": "publisher URL", "license": "verified terms"})
```

Keep original text and an exact source reference for every event. Do not inject
gold agent, gold step, reasons or annotation metadata into `Case.context` or text.
Only a genuine task reference answer belongs in `Case.reference_answer`.

Numbering must be explicit. Native event IDs are strings and need not be contiguous.
Methods may present zero-based ordinals to the model, but map predictions back to
the original IDs before scoring. Do not subtract one from a label just because it
looks out of range; inspect the publisher's protocol instead.

Use documented `actor_aliases` only for dataset-defined equivalent names. Never
derive aliases from the answer label or replace unknown actors with the gold actor.

Public adapters default to strict loading. `on_error="exclude"` is an explicit
alternative and records every exclusion in `dataset.provenance`. Freeze the
resulting sample list before experiments. This changes the evaluation population;
an excluded subset is not a full-benchmark result.

When public files are ambiguous, report the issue. Do not collapse multiple
annotated errors into one or discard multimodal evidence to manufacture a text case.

