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


## Follow-up review: remaining defects

The initial batch checks did not cover all acceptance conditions. The following
regressions are now included in the code verification suite:

- Mixed JSON key types and lone surrogates use the storage serializer and UTF-8 validation.
  Invalid predictions become sample failures; subsequent samples continue.
- Error messages with invalid Unicode are escaped. Disk write failures still abort.
- All dataset adapters check gold reachability before applying raise/exclude policy.
  Alias mappings and the final Dataset invariant share the same validation.
- Duplicate sample IDs and occupied output paths without run.json fail before data preparation.
- Standalone method identities follow static local imports transitively. Unrelated files
  do not block resume; changed helpers do. Computed dynamic imports require source_files.
- The lifecycle and comparison entry points have full signatures. CI checks their
  implementations, typed callers and rejected inputs, not only the schema example.

Release artifact verification is separate from source tests. The original 0.1.9
release remains immutable. A new version must be built and checked before the
README points users to the repaired package. Real-model benchmark results remain pending.

Follow-up code validation: 104 offline tests passed. Ruff checks and mypy checks across six implementation/caller files passed, including rejected-argument checks.


Follow-up release validation: version 0.2.0 has been built in releases/v0.2.0.
The exact download wheel passed isolated installation and the README quickstart.
All six methods, ECHO notices, exports, reports and resume checks passed. The
release guard verified source contents, metadata, licenses, ZIP and checksums,
and correctly rejected the outdated 0.1.9 artifact. Real-model measurements remain pending.
