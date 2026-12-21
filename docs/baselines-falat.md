# FALAT

EasyAttrib reconstructs FALAT from the paper. This is not an official author
implementation. Select `method: falat` in your experiment YAML or customize it
with the following parameters:

```yaml
method:
  name: falat
  parameters:
    window_size: 40
    top_k: 3
    parse_retries: 2
```

FALAT uses the paper's prior, windowed hierarchy, dependencies, candidate selection,
verification and local re-search. Original event text and stage outputs are not
truncated. Window size 40 is a local default, not a verified paper hyperparameter.
Missing dependencies are not converted to no-influence. Verification fields are
not synthesized as true. Parsing retries and fallbacks are recorded in
`Prediction.details`: candidate-selection failure uses retained candidates;
verification failure uses the highest-ranked candidate; local re-search failure
retains the prior selection. A missing pruning summary preserves candidates.
The observation used as final output is the last nonempty event text. Public
system context is retained; unavailable structured role/tool descriptions remain
unspecified. FALAT does not use reference answers by default.

FALAT inherits `EditableMethod`: use `list_options('method', method='falat')`,
`export_prompts`, `prompts`/`prompt_files`, and `export_baseline` exactly as for
existing baselines. Internal response formats remain algorithm-specific; the
external result is always Prediction. Full requests and responses use the shared
call ledger, including format repairs and resume replay. Context overflow is a
model failure, not a signal to truncate evidence.

Use ScriptedModel for deterministic algorithm validation. Offline verification
does not establish real-model accuracy or reproduce published scores.

Source: [FALAT, arXiv:2606.00765v1](https://arxiv.org/abs/2606.00765v1).
See the [reconstruction notice](../licenses/FALAT-NOTICE.txt).
