# Changelog

All notable changes to EasyAttrib are documented in this file.
For detailed upgrade and compatibility guidance, see [docs/release-notes.md](docs/release-notes.md).

## [Unreleased]

## [0.4.0] - 2026-12-23

- Add CORRECT with frozen embedding and TF-IDF retrieval on the original Who&When release.
- Score Who&When agent and step independently. Normalize agent names, allow substring matches and include human turns in attribution.
- Parse All-at-Once fields independently, including comma-separated and Markdown replies.
- Remove AFA from the built-in registry. Use 0.3.2 to reproduce prior AFA runs.
- Pin exported methods to the exporting version and verify all packaged method resources.

## [0.3.2] - 2026-12-14

### Changed
- The GitHub and PyPI project pages now use the EasyAttrib magnifying glass wordmark.
- Single-run and comparison reports embed the hollow red ring icon in the header and browser tab. Both light and dark icons ship with the package.

## [0.3.1] - 2026-12-13

### Fixed
- ECHO follows dataset attribution eligibility. Step-by-step and binary search exclude context-only events from their candidate sets.
- Both Who&When subsets load reference answers for experiments with `reveal_answer` enabled.
- The CLI checks local data paths, explains recovery by failure type and creates random experiments without requiring a backbone.
- TracerTraj now recognizes explicit split markers and preserves the official archive's sample IDs when loading its extracted release root. Sample selections can also use older root-relative IDs.
- Who&When Pro reports malformed nested records with their source line. JSONL loaders preserve Unicode line separators inside text fields.
- All-at-once and A2P require a complete attribution in one response block and label context-only observations in mixed traces. Step-by-step records a parse failure when every eligible step has an unreadable reply.
- FALAT validates verification criteria and counterfactual tests before reporting evidence for the selected step.

## [0.3.0] - 2026-12-11

### Added
- Sample-level concurrency (`max_workers` / `--workers`) and consecutive-failure circuit breaker (`max_consecutive_errors` / `--max-consecutive-errors`) on `run` and `resume`, preserving protocol fingerprints and deterministic per-sample seeds.
- `easyattrib doctor [-c CONFIG] [--ping]` preflight diagnostics for environment, cache paths, configuration, credentials, and optional endpoint connectivity probes.
- `HF_ENDPOINT`, `HF_TOKEN`, and `EASYATTRIB_CACHE_DIR` environment support with transient download retries in dataset preparation.
- Safe, redacted HTTP error diagnostics, `Retry-After` + jittered exponential backoff on HTTP 429, and early detection of `base_url` mistakenly ending in `/chat/completions`.
- Live ETA (`TimeRemainingColumn`) and `ok/fail/calls` counters in `RunProgress`, plus close-match `"Did you mean?"` suggestions for CLI subcommands, methods, datasets, and config fields.
- Compact HTML report filters (`--errors-only`, `--limit`, `--no-calls`) for `report` and `diff`, redesigned offline HTML Error Analysis Workbench (KPI cards with diff deltas, attribution breakdown & step-distance SVG charts, sticky sidebar sample navigator, trajectory minimap with `+/-2` focus toggle, grouped prompt/response call inspector, dark/light theme, and keyboard shortcuts), and LaTeX `booktabs` (`.tex`) export for `compare`, `summarize`, and `report`.
- Open-source community files (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CITATION.cff`, `CHANGELOG.md`, root MIT `LICENSE`, and GitHub Issue/PR templates).
- GitHub Actions PyPI/TestPyPI Trusted Publishing workflow (`.github/workflows/publish.yml`) and `[tool.pytest.ini_options]` configuration.

### Fixed
- Fixed `easyattrib experiment new --method` rejecting `falat` by deriving CLI choices dynamically from the built-in method and dataset registries.
- Fixed outdated model example (`deepseek-flash` -> `deepseek-chat`) and platform-specific install wording in user guides, and replaced placeholder docstrings in `easyattrib_falat/engine.py`.

### Changed
- Complete `pyproject.toml` packaging metadata (`license`, `authors`, `keywords`, `classifiers`, `project.urls`) and align Ruff `target-version` with Python 3.11+.
- Include `mypy` in `dev` optional dependencies, add a `py.typed` marker for `easyattrib_falat`, and remove legacy empty `parquet` extra and `requirements-parquet.txt`.
- Expand CI static type checking (`mypy`) across the entire `src/` tree and resolve all 52 type errors.
- Regenerate `docs/api-reference.md` with accurate relative source links, update `docs/user-guide.cli.zh.md` for cross-platform usage, clean internal references in `THIRD_PARTY_NOTICES.txt`, and enhance `README.md`.

## [0.2.5] - 2026-11-23

### Added
- Bundled the `falat` paper reconstruction with shared configuration, prompt editing, source export, call accounting, and recovery interfaces.
- Added pinned Who&When Pro text release support (`whowhen_pro`, 6,257 cases across eight frameworks) with checksum-verified preparation, native coordinates, and per-axis accepted labels.
- Added nearest-accepted-event distance scoring and HTML report highlighting for multi-label alternatives.

### Fixed
- Fixed FALAT fractional step parsing, fallback history mutation, incidental candidate references, and final-answer retention.
- Fixed dotenv working-directory test portability on Windows Python 3.13.

## [0.2.4] - 2026-11-17

### Added
- Automatic credential-only `.env` loading in shared CLI and Python model transports, including resume restoration and `env_file` / `api_key_env` support.
- Generated `.env.example` and private dotenv `.gitignore` rules in new CLI and Python projects.

## [0.2.3] - 2026-11-13

### Added
- Added `easyattrib experiment new NAME` with independent dataset/method selection and editable placeholders.
- Replaced CLI `rescore` with `metrics recompute` and added read-only `metrics show`.

### Removed
- Removed bundled benchmark recipes, their CLI commands, presets, and reference exporter.

## [0.2.0] - 2026-11-09

### Added
- Unified run contracts, persisted writer locks, ablation summaries, offline HTML reports, and consolidated `easyattrib_echo` under `src/`.
