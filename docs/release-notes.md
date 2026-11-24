# Release notes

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
