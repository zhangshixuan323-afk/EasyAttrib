# Add a method

For executable templates, baseline exports, prompt editing, configuration loading
and offline validation, see [Modify and evaluate a method](modify-method.md).

Implement `predict(case, ctx) -> Prediction`. Pass an instance directly to
`Experiment`; no registry modification, fork or Runner edit is required.

```python
from easyattrib import Prediction

class MyMethod:
    name = "my_method"
    version = "1"

    def configuration(self):
        return {"strategy": "my-explicit-strategy"}

    def predict(self, case, ctx):
        text = ctx.chat([
            {"role": "system", "content": "Analyze this execution trace."},
            {"role": "user", "content": "\n".join(e.text for e in case.events)},
        ])
        # Parse and validate your actual response; this line only illustrates the API.
        return Prediction(case.events[0].actor, case.events[0].id, reason=text)
```

`Case` exposes the question, events, public system context and the optional task
reference answer. It has no attribution labels. `ctx.chat` provides request
recording and replay; `ctx.rng` is a stable per-sample/per-repeat local RNG.

Use `Prediction.abstain(reason)` when no attribution is produced. Keep original
event IDs in predictions. Preserve richer native output in `details` and document
any top-1 conversion. Do not infer an agent from a predicted step just to improve
an independently predicted agent result.

The ECHO module in `plugins/echo` is included in the complete wheel.
Use `from easyattrib_echo import Echo` without a second package installation. It imports public EasyAttrib classes
and never imports the Runner. Its paper-specific extraction and consensus remain
inside the extension. Inspect it as a complete example.

Methods are ordinary trusted Python code, not a sandbox. The library prevents
accidental label injection through its API; it does not prevent malicious code
from reading unrelated files. Version your method and return every behavioral
setting from `configuration()`, so resume detects configuration changes.

