# Release notes

## 0.3.2

The new magnifying glass marks the point where a trace diverges. Run
`easyattrib report` or `easyattrib diff` again to refresh an existing HTML report.
The icons work offline. No changes to saved results or scoring are required.

## 0.3.1

This patch corrects candidate selection, reference-answer loading and test split
handling. It also improves response parsing and reports FALAT verification coverage.
See the [changelog](../CHANGELOG.md) for details.

Use a fresh output directory when comparing results with the corrected methods.
For an interrupted 0.3.0 run, resume with the original environment.

## 0.3.0

- First public PyPI release (`pip install easyattrib`) with automated Trusted Publishing workflow (`.github/workflows/publish.yml`) and root MIT `LICENSE`.
- Add sample-level concurrency (`--workers` / `max_workers`) and consecutive-failure circuit breaker (`--max-consecutive-errors` / `max_consecutive_errors`) on `run` and `resume`, preserving protocol fingerprints and deterministic per-sample seeds.
- Add `easyattrib doctor [-c CONFIG] [--ping]` for environment, cache, configuration, credential, and endpoint checks.
- Add `HF_ENDPOINT`, `HF_TOKEN`, and `EASYATTRIB_CACHE_DIR` support with transient download retries in dataset preparation, plus redacted HTTP error summaries, `Retry-After` + jittered backoff on HTTP 429, and early `/chat/completions` URL validation.
- Redesign offline HTML reports into a self-contained Error Analysis Workbench with KPI cards and diff deltas, inline SVG attribution breakdown and step-distance histogram, sticky sidebar sample navigator, clickable trajectory minimap with `+/-2` focus filter, structured Gold vs. Predicted comparison, grouped prompt/response call inspector, dark/light theme toggle, and keyboard navigation (`/` / `j` / `k` / `e` / `t`).
- Add live ETA (`TimeRemainingColumn`), `"Did you mean?"` typo suggestions, compact HTML report filters (`--errors-only`, `--limit`, `--no-calls`), and LaTeX `booktabs` (`.tex`) exports.
- Fix `easyattrib experiment new --method` rejecting `falat` and `afa`, expand `mypy` checks across `src/`, and add open-source community docs (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CITATION.cff`, `CHANGELOG.md`).

## 0.2.5

- Bundle AFA and FALAT with the existing Python/CLI configuration, prompt editing,
  source export, call accounting and recovery interfaces.
- Keep full input text and algorithm-native summaries; preserve documented FALAT
  parsing fallbacks without inventing dependencies or verification results.
- Add the pinned Who&When Pro text release: 6,257 cases across eight frameworks,
  automatic checksum-verified preparation, native coordinates and alternate labels.
- Support per-axis accepted labels, nearest-accepted-event distances and HTML
  highlighting. Metrics retain EasyAttrib's micro Who/When protocol, not the
  official framework-macro/error-mode leaderboard.
- Fix AFA empty/multiline summaries, FALAT fractional step parsing, fallback
  history mutation and incidental candidate references, and final-answer retention.
- Independent audit: 172 offline tests and 64 framework/method compatibility
  checks passed, with wheel installation and export verification.

## 0.2.4

- Add credential-only `.env` loading to the shared CLI/Python model transport, including restoration.
- Support `env_file` relative to the model configuration and custom `api_key_env`; preserve existing environment priority without changing process variables.
- Generate `.env.example` and ignore private dotenv files in new CLI/Python projects.
- Update both user guides, dependency metadata, and the unified CLI/Python wheel.

## 0.2.3

- Add `experiment new NAME` with independent dataset/method selection, editable English placeholders, 20 samples and one repeat by default.
- CLI project initialization creates model settings, runs/ and reports/; generate experiments separately.
- Replace CLI `rescore` with `metrics recompute`; add `metrics show` for saved metrics. Python `Results.rescore()` remains available.
- Remove benchmark recipes, their CLI commands, bundled presets and reference exporter.
- Shorten method help and validation success messages.
- New Windows first-run walkthrough covers five methods across three datasets.
- Existing records remain readable. Resume across package upgrades remains subject to existing compatibility checks; retain the original environment when resuming old experiments.

## Upgrading

Install the new wheel in a separate virtual environment when keeping older experiments.
Saved runs can be inspected with `status`, `report` and `Results`. Resume requires compatible
package code, method code, data selection and model settings. Keep the original environment
for interrupted older runs; use a new output directory for new experiments.

Python `Results.rescore()` is unchanged. CLI users should use `metrics recompute`.
Version 0.2.0 and earlier have no CLI entry point. The current wheel includes ECHO;
no separate ECHO package is required.
