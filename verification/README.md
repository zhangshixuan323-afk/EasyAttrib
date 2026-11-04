# M2 evidence

Version 0.1.1 implementation and offline checks are recorded in [M2.md](M2.md).
The historical M1 evidence below remains unchanged. Real API validation and
external researcher trials remain pending.

# M1 offline verification — 2026-11-03

Milestone update, 2026-11-04: M1 is marked complete by the project owner's decision.
The evidence below is unchanged. Live model validation and external trials are
follow-up work, not new checks claimed by this milestone update.

Status: offline implementation verified on Windows / Python 3.12. No real model
API was called. This is not a published-accuracy reproduction or an external user trial.

| Check | Evidence | Outcome |
| --- | --- | --- |
| Behavioral tests | `tests.log` | 37 passed (including five shared-configuration tests): label isolation, full A2P inputs, search, ECHO phases/voting, original ID mapping, independent sampling, recovery, uncertain calls, fixed denominators, locking and credential redaction. |
| Native data loading | `public-data.json` | Who&When 184; TracerTraj test 790; TraceElephant text-only 147, with 73 explicit multimodal exclusions. Included gold actors/events are reachable under declared alias rules. |
| Native JSON versus Parquet | Revision in `docs/datasets.md` | Who&When JSON loads all 184. Parquet produced three out-of-range labels; it is not the validation source. No labels were repaired locally. |
| 18 dataset/method combinations | `public-data.json` and linked runs | Each combination ran with MockModel on 2 or 3 explicit representative samples, saved artifacts and rescored offline. Smoke coverage, not full-cohort inference. |
| Legacy scorer cross-check | `public-data.json: legacy_scorer` | Matches actual upstream `evaluate.py` on adversarial fixed predictions, including substring/actor-regex behavior. Canonical scoring remains strict equality. |
| Independent extension packaging | `install.json` | Both wheels installed into a temporary target; all six methods ran from installed files, including separate ECHO distribution. |
| User distribution | `delivery.json` | Shipped ZIP installed into a clean venv; Python isolated mode, no repository path injection. Real Who&When data, five random-attribution samples, normal resume and export passed. No model requests. |
| Source manifest | `source-manifest.json` | Hashes of implementation, tests, configs and distribution files at this checkpoint. |

MockModel may choose an ordinary user message as the error. Who&When smoke runs
therefore include `invalid_prediction` records for some methods. These stay in
the denominator and exercise failure reporting. There were no parse failures or
unhandled method failures in the final matrix. Mock accuracy is not model quality.

TraceElephant exclusions define an explicit text-only scope. Strict loading fails
with an anomaly report; callers must select `on_error="exclude"` for that subset.
Archive provenance uses content hashes, not historical sidecar metadata.

## Support matrix

Each cell means native adapter plus representative-sample mock execution and
offline rescoring passed. Real-model validation is pending for every model-based
method. Random does not require a model.

| Dataset / declared scope | random | all-at-once | step-by-step | binary search | A2P | ECHO |
| --- | --- | --- | --- | --- | --- | --- |
| Who&When, native JSON, 184 loaded | Offline | Offline | Offline | Offline | Offline | Offline |
| TracerTraj v1.0.0 test, 790 loaded | Offline | Offline | Offline | Offline | Offline | Offline |
| TraceElephant text-only, 147 loaded | Offline | Offline | Offline | Offline | Offline | Offline |

The matrix smoke cohorts contain 2, 3 and 3 samples respectively. The complete
loaded populations were checked for schema and label mapping, not model inference.

## Re-run

```sh
python -B tools/run_tests.py
python -B tools/build_packages.py
python -B tools/verify_install.py
python -B tools/validate_public_data.py --traceelephant /path/to/data.zip --upstream-scorer /path/to/Automated_FA/evaluate.py
```

The public data retrieval script is separate from model inference. It obtains
Who&When Parquet and the TracerTraj release. Full Who&When validation uses the
native JSON tree at the revision in `docs/datasets.md`.

Pending: user-selected live model configurations and budgets, real experiments,
formal evaluation cohorts, external method-integration/usability trial, public
release maintenance ownership, and the remaining CI platforms/Python versions.
CI is configured but has not run on a hosted service in this task.


## Source-first delivery update

The primary install is now `python -m pip install -r requirements.txt` from the
GitHub checkout. `configure_experiment` and `run_config` provide shared configuration
validation and config-relative paths. Source examples and optional ZIP use that API.
Historical wheel/data evidence above predates this refactor; current source-install
evidence is in `source-install.json`. Raw dataset audits and local source manifests
are retained locally, not redistributed in Git.
