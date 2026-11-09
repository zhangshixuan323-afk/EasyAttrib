# Independent review implementation

Based on the 13-item checklist discussed on 2026-11-09. Each batch is committed
after its checks pass. Use new run directories after upgrading; historical runs
retain their original code fingerprint requirements.

## Batch 1: correctness (items 1-5)

- [x] 1. Reject unsupported scorers; preserve built-in scoring on reopen/resume.
- [x] 2. Share validation; require explicit mock for model methods.
- [x] 3. Strict visibility boolean and reachable gold labels.
- [x] 4. Shared aliases/JSON checks; record invalid sample outputs.
- [x] 5. Lock rescoring/reports; internal writes reuse the runner lock.

## Batch 2: maintainability and scale (items 6-10)

- [x] 6. Centralize reconstruction and configuration phases.
- [x] 7. Bound method source identity.
- [x] 8. Index ledger and avoid per-sample full reads/scoring.
- [x] 9. Public types and method tracebacks.
- [x] 10. Formatting, static checks and isolated wheel CI.

## Batch 3: research workflow (items 11-13)

- [x] 11. Explicit-variable ablation summaries.
- [x] 12. Local HTML error analysis and run differences.
- [x] 13. Pinned recipe and quickstart documentation.

Batch 1 validation: 89 offline tests passed; git diff --check passed.

Batch 2 validation: 92 offline tests passed; Ruff format/check passed; mypy public contract checks passed; freshly built wheel installed in isolation and passed all six method, export, resume and configuration smoke checks with no model network calls.

Batch 3 validation: 97 offline tests passed; Ruff format/check and mypy public
contract checks passed; rebuilt wheel passed isolated installation, all six methods,
summary/HTML/inspect, exports and resume checks. The offline research example ran.

Item 13 delivers the pinned recipe, source reference, adaptation notes, runner and
validated reference-table exporter. Real-provider benchmark execution and measured
paper deviations remain pending; no paid inference or benchmark-data download was
performed. The recipe labels this limitation and leaves measurements null.
