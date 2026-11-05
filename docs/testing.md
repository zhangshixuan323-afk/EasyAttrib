# Testing and release verification

Release 0.1.5 was checked locally on Windows with Python 3.12.

- 72 offline tests passed. Network connections are disabled by the test runner.
- A separate installation target received only the complete EasyAttrib wheel and
  its declared dependencies. No separate ECHO distribution was installed.
- Installed checks covered six methods, six method exports, the prompt catalog,
  YAML configuration, source-independent recovery, project generation, status,
  resume and list_options.
- Recovery tests cover a five-sample run interrupted after two recorded samples:
  the next run starts at 40% and does not repeat those two samples.
- Other tests cover provider parameter mapping, secret redaction, prompt fidelity,
  native event IDs, fixed metric denominators, MAE coverage, damaged-tail inspection
  and rejection of changed experiment conditions.

These checks do not establish real-model attribution accuracy or original-paper
numerical reproduction. Cross-platform CI results must be read from the workflow;
the configured CI matrix is not a claim that every environment passed locally.

After source installation:

```sh
python -B tools/run_tests.py
python -B tools/build_packages.py
```

Building requires setuptools>=77. The installed-wheel verifier uses cached
dependency wheels, which must match the Python and platform running the check:

```sh
python -m pip download PyYAML pyarrow rich --dest .tools/wheels
python -B tools/verify_install.py --output verification/install.json
```

Local detailed records and project planning documents are intentionally excluded
from the public checkout. The tests and verification scripts remain public.
