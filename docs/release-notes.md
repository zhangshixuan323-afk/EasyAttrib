# Version 0.2.3

- Add `experiment new NAME` with independent dataset/method selection, editable English placeholders, 20 samples and one repeat by default.
- CLI project initialization creates model settings, runs/ and reports/; generate experiments separately.
- Replace CLI `rescore` with `metrics recompute`; add `metrics show` for saved metrics. Python `Results.rescore()` remains available.
- Remove benchmark recipes, their CLI commands, bundled presets and reference exporter.
- Shorten method help and validation success messages.
- New Windows first-run walkthrough covers five methods across three datasets.
- Existing records remain readable. Resume across package upgrades remains subject to existing compatibility checks; retain the original environment when resuming old experiments.

## Historical releases

# EasyAttrib 0.2.2 (unreleased source)

This source version adds the research-extension and analysis commands. It is not
yet published; `releases/` still holds 0.2.0 as the current release.

- User datasets and models load from the configuration by `entry`, like methods:
  `dataset.entry` (with optional `path` and `parameters`) and `model.entry` (with
  `parameters`). Python: `load_dataset` and `load_model`.
- Factory source files are hashed. Model factories are saved in
  `reconstruction.model`; dataset factories in the new optional
  `dataset_implementation` field of `run.json`. `easyattrib resume RUN_DIR` rebuilds
  them in a new process and rejects changed code or parameters. Built-in runs keep
  their record format.
- New commands: `prepare`, `rescore`, `usage`, `inspect`, `summarize`, `diff`,
  `method template|export|prompts|validate`, (benchmark commands removed in 0.2.3), and
  `init --template extension`. See `docs/cli.en.md`, sections 6 to 9.
- `method validate` separates the static contract check (default) from the sample
  check with scripted `--responses`.
- `compare` remains the strict same-protocol comparison. `summarize` requires
  explicit `--vary` variables.
- The pinned recipe is shipped inside the package (`easyattrib/recipes/`). The copy
  in `configs/recipes/` remains for `tools/run_benchmark.py`.
- Scoring, prompts, method behavior and the recovery checks are unchanged. Runs
  created with 0.2.1 cannot be resumed with 0.2.2 because the engine files changed.

# EasyAttrib 0.2.1 (unreleased source)

This source version adds the command-line interface. It is not yet published as a
release artifact; `releases/` still holds 0.2.0 as the current release.

- `easyattrib` is installed as a console command. `python -m easyattrib` is identical.
- Commands: `version`, `init` (`baseline` or offline `demo` template), `options`,
  `run`, `status`, `resume`, `compare` and `report`. See `docs/cli.en.md`.
- The CLI calls the existing configuration, execution, recovery, comparison and
  report APIs. Scoring, prompts, method behavior and record formats are unchanged.
- `--set KEY=VALUE` overrides configuration fields. Omitted boolean options inherit
  the configuration; `--no-...` options set an explicit false.
- `--json` writes one JSON document to stdout; progress, data preparation messages
  and diagnostics go to stderr. `--quiet` suppresses them.
- Exit codes: 0 success, 1 runtime error, 2 usage or input error, 3 finished with
  failed samples or unconfirmed requests, 130 interrupted.
- `create_project` also writes a `README.md` with the CLI commands. Other generated
  files are unchanged. Python API signatures are unchanged.
- Runs created with 0.2.0 cannot be resumed with 0.2.1 because the engine files
  changed. Use a new run directory.

# EasyAttrib 0.2.0

This release includes the review fixes and the consolidated ECHO source layout.
The 0.1.9 release artifacts remain unchanged. Install the new wheel from
`releases/v0.2.0/`; its checksum is listed in `SHA256SUMS.txt`.

## Ruff maintenance refresh (2026-11-10)

The 0.2.0 wheel and delivery ZIP have been rebuilt from the Ruff-compliant source.
The refresh adds public API docstrings, standardizes imports and formatting,
and makes exception handling and test assertions more explicit. Public APIs,
model prompt text, and the pinned upstream reference data are preserved.

Development dependencies now include Ruff and pytest. CI checks the whole
repository, and the offline test suite retains its unittest runner. The upstream
reference fixture is stored as checksum-verified `.py.txt` data.

Existing experiments still require the exact source or wheel used to create
them, even when the package version is the same. Use a new run directory with
this refreshed wheel.

## Migration

- Pass a model explicitly for model-based and custom methods. Select `MockModel()`
  for offline simulations. The built-in random method may omit a model.
- Only the built-in `SingleErrorTask` is supported. Subclasses are rejected.
- Use actual booleans for answer visibility. Labels must be reachable in the
  attributable output space. Actor and event remain independent axes.
- Start new run directories after upgrading. Old runs require their original
  package version and source files. Historical scoring equivalence across package
  versions is not promised.
- `from easyattrib_echo import Echo` is unchanged. ECHO is included in this wheel.
  New editable baseline exports require `easyattrib>=0.2,<0.3`.

## Correctness

Prediction validation uses the storage serializer and UTF-8 encoding rules.
Sets, non-finite numbers, mixed incomparable dictionary keys and lone surrogates
become recorded sample failures. Later samples continue. Storage I/O errors stop
execution. Error text is escaped when it contains invalid Unicode.

Dataset adapters apply gold validation before raise/exclude policy. Bad labels
are excluded per sample when requested; the final Dataset invariant stays strict.
Duplicate sample IDs and occupied paths without run.json fail before data preparation.
Rescoring and report writes use the run lock.

Standalone methods track transitively imported local helpers. Changing a helper
rejects resume; adding an unrelated file does not. Computed dynamic imports and
external resources require an explicit source_files declaration. Package methods
retain their package boundary.

## Research and maintenance

The release includes `summarize`, local HTML reports, joined sample inspection,
a pinned Who&When recipe, and its reference-table exporter. The real-model
benchmark has not been executed. Reference tables retain null measurements.

Lifecycle and comparison entry points have annotated signatures. CI checks their
implementations and both accepted and rejected calls. Wheels carry py.typed markers.
The call ledger is indexed once per run. Progress uses memory counters; final
metrics and offline scoring retain the full denominator.

## Release verification

`tools/verify_release.py` compares the actual download wheel with current source,
package metadata and notices. It checks the delivery ZIP, checksums and README links.
`tools/verify_install.py --wheel releases/v0.2.0/easyattrib-0.2.0-py3-none-any.whl`
installs that exact artifact in isolation and runs the README quickstart plus
six-method, export, resume, configuration and report checks without model network calls.


Local verification completed on Windows with Python 3.12: 104 offline tests,
Ruff format/lint, six-file mypy implementation/caller checks, isolated installation
of the actual release wheel, and the README quickstart. The release guard also
rejected the historical 0.1.9 wheel. Linux and other Python versions remain covered
by the configured CI matrix; this local check does not assert a remote CI result.


## Development and release verification

Pushes and pull requests build the current source wheel and check it with
`python tools/verify_release.py --development`. This checks the source version,
package contents and licenses in `dist/`; it does not require a published release.
Installation checks use that development wheel.

Version tags (`vX.Y.Z`) additionally run the strict release verification. The tag
must match `pyproject.toml`, and `releases/vX.Y.Z` must contain the matching wheel,
delivery archive and checksums, with README links to that release. Run
`python tools/verify_release.py --install --allow-index` to check release artifacts.
