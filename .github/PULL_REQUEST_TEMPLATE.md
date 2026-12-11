## Summary

<!-- Describe what this pull request changes and why. -->

## Type of change

- [ ] Bug fix
- [ ] New feature / baseline / dataset adapter
- [ ] Documentation update
- [ ] Refactoring / maintenance / CI

## Verification

- [ ] `python -B tools/run_tests.py`
- [ ] `python -m ruff check .` and `python -m ruff format --check .`
- [ ] `python -m mypy src tests/typing_contract.py --check-untyped-defs --warn-unused-ignores`
- [ ] `python tools/build_packages.py` and `python tools/verify_release.py --development`
- [ ] Regenerated `docs/api-reference.md` via `python tools/build_api_reference.py` (if public APIs changed)

## Checklist

- [ ] No credentials, `.env`, `backbone.yaml`, or local run outputs are included.
- [ ] No gold labels leak into inference inputs (`Case` / method prompts).
- [ ] Third-party notices / licenses updated if upstream sources were added or modified.
