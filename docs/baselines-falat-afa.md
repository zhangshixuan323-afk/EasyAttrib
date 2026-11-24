# FALAT and AFA

Both methods are bundled paper reconstructions, not official author implementations.
Select `method: falat` or `method: afa` in the same experiment YAML used by existing
baselines. Dataset, model, run, resume, report and compare interfaces are unchanged.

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
unspecified. Reference answers are unused by both paper-default methods.

```yaml
method:
  name: afa
  parameters:
    parse_retries: 2
```

AFA tracks step summaries and positive/negative experience, generates plans using
all previous summary-plan pairs, and stops at the first detected attributable
error. It does not truncate memories, plans or raw steps. No error returns
abstention; malformed output is retried and then raises ParseError, never No.
Plan generation and first-step extraction branching are reconstruction choices.
Input event order and original IDs are preserved. Tool observations remain
context even when the dataset marks them non-attributable.

Both inherit EditableMethod: use `list_options('method', method='falat')`,
`export_prompts`, `prompts`/`prompt_files`, and `export_baseline` exactly as for
existing baselines. Internal response formats remain algorithm-specific; the
external result is always Prediction. Full requests and responses use the shared
call ledger, including format repairs and resume replay. Context overflow is a
model failure, not a signal to truncate evidence.

Use ScriptedModel for deterministic algorithm validation. Offline verification
does not establish real-model accuracy or reproduce published scores.

Sources: FALAT arXiv:2606.00765v1; AFA locally supplied anonymous ACL manuscript
"AFA: Agentic Method for Multi-Agent System Failure Attribution", sections 3.1–3.2
and Appendix A.2. See the bundled FALAT-NOTICE.txt and AFA-NOTICE.txt.
