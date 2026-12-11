# Contributing to EasyAttrib

Thank you for your interest in contributing to EasyAttrib!

## Development setup

Requires Python 3.11 or later.

```sh
git clone https://github.com/zhangshixuan323-afk/EasyAttrib.git
cd EasyAttrib
python -m venv .venv
# macOS / Linux:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1

python -m pip install -e ".[dev]"
```

## Running checks locally

All CI checks run offline without calling external model APIs:

```sh
# 1. Offline unit & integration test suite (network blocked)
python -B tools/run_tests.py

# 2. Linting and formatting
python -m ruff check .
python -m ruff format --check .

# 3. Static type checking
python -m mypy src tests/typing_contract.py --check-untyped-defs --warn-unused-ignores

# 4. Offline quickstart smoke test
python examples/quickstart.py

# 5. Wheel build and verification
python tools/build_packages.py
python tools/verify_release.py --development
```

## Updating documentation

If you change public Python signatures, docstrings, or configuration options, regenerate the API reference before committing:

```sh
python tools/build_api_reference.py
```

Ensure all relative links across `README.md` and `docs/` remain valid.

## Pull request guidelines

- Keep pull requests focused on a single bug fix, feature, or documentation improvement.
- Add or update offline tests under `tests/` (use `MockModel` or `ScriptedModel`; never require live API keys or network access in tests).
- Never commit `.env`, `backbone.yaml`, real API keys, or local run artifacts (`runs/`, `data/`).
- Preserve gold-label isolation: attribution methods must never read `Label` or ground-truth fields during inference.
- For new baselines or dataset adapters, document upstream provenance and license boundaries clearly in `THIRD_PARTY_NOTICES.txt` and `licenses/`.

## Code of Conduct

All contributors and maintainers are expected to follow our [Code of Conduct](CODE_OF_CONDUCT.md).
