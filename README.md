<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/zhangshixuan323-afk/EasyAttrib/main/docs/assets/easyattrib-dark.png">
    <img src="https://raw.githubusercontent.com/zhangshixuan323-afk/EasyAttrib/main/docs/assets/easyattrib-light.png" alt="EasyAttrib" width="278">
  </picture>
</h1>

[![Offline verification](https://github.com/zhangshixuan323-afk/EasyAttrib/actions/workflows/offline.yml/badge.svg)](https://github.com/zhangshixuan323-afk/EasyAttrib/actions/workflows/offline.yml)
[![PyPI version](https://img.shields.io/pypi/v/easyattrib.svg)](https://pypi.org/project/easyattrib/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

![EasyAttrib magnifying glass tracing a map and settling where the red and green paths meet](https://raw.githubusercontent.com/zhangshixuan323-afk/EasyAttrib/main/docs/assets/easyattrib-search.webp)

Find which agent caused a multi-agent task to fail, and at which step.
EasyAttrib runs failure-attribution methods on recorded traces and saves
predictions, model call ledgers, evaluation metrics, and self-contained offline
HTML reports.

## What's new in 0.4.0

Upgrade with `python -m pip install --upgrade easyattrib`. CORRECT now ships
with precomputed embedding and TF-IDF retrieval for Who&When.

**Comparing results with 0.3.2**. On Who&When, agent and step now score
independently. A correct agent earns credit even when the step is missing or
out of range. The scorer accepts a normalized gold agent name within the
prediction, and human turns are eligible. All-at-Once also accepts replies
with a missing explanation. Rerun baselines under one version for comparisons.
Use `easyattrib==0.3.2` for previous AFA experiments. AFA has been removed.

## Key capabilities

- **Built-in baselines** include `random`, `all_at_once`, `step_by_step`,
  `binary_search`, `a2p`, `echo`, `correct`, and `falat`.
- **Four benchmark adapters**: `whowhen`, `tracertraj`, `traceelephant`, and
  `whowhen_pro` (official text subset, 6,257 cases across eight frameworks).
- **Auditable, resumable runs**: durable JSONL call/prediction ledgers,
  credential redaction, source-identity checks, writer locks, and `--resume auto`.
- **Unified CLI & Python API**: share the exact same experiment YAML configs,
  scoring protocols, prompt overrides, and comparison tools.
- **Offline error inspection**: filterable, self-contained HTML single-run and
  diff reports with gold/predicted event highlighting.

## Installation

**Python 3.11+**

### Install from PyPI

```sh
pip install easyattrib
```

All baselines are included. Datasets are downloaded and verified separately on first use.

### Install from source

```sh
git clone https://github.com/zhangshixuan323-afk/EasyAttrib.git
cd EasyAttrib
python -m pip install -e .
```

Or install directly from Git:

```sh
python -m pip install "git+https://github.com/zhangshixuan323-afk/EasyAttrib.git"
```

For development tools (`ruff`, `mypy`, `pytest`):

```sh
python -m pip install -e ".[dev]"
```

### Prebuilt distributions

Source archives (`.tar.gz`) and wheels (`.whl`) are published on
[PyPI](https://pypi.org/project/easyattrib/) and
[GitHub Releases](https://github.com/zhangshixuan323-afk/EasyAttrib/releases).

## Choose your guide

| Interface | English | 中文 |
| --- | --- | --- |
| CLI: run experiments from a terminal | [CLI user guide](docs/user-guide.cli.en.md) | [CLI 用户指南](docs/user-guide.cli.zh.md) |
| Python: use EasyAttrib in your scripts | [Python user guide](docs/user-guide.python.en.md) | [Python 用户指南](docs/user-guide.python.zh.md) |

See the [documentation index](docs/README.md) for command, API, customization, and analysis references.

## Try it offline

```sh
easyattrib init demo-project --template demo
cd demo-project
easyattrib run -c demo.yaml
easyattrib report runs/demo --out reports/demo.html
```

Open `reports/demo.html` in a browser. This uses synthetic data and a Mock model;
the scores demonstrate the workflow, not real attribution quality.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/zhangshixuan323-afk/EasyAttrib/main/docs/assets/report-preview-dark.png">
  <img src="https://raw.githubusercontent.com/zhangshixuan323-afk/EasyAttrib/main/docs/assets/report-preview-light.png" alt="EasyAttrib demo report showing two samples and the reference and predicted agents and steps for the first error">
</picture>

## Run your first experiment

```sh
easyattrib init my-project
cd my-project
```

Edit `backbone.yaml` with your model ID, API Base URL, and credentials. Replace
`[Enter ...]` values, removing the brackets and keeping the quotes. Then run:

```sh
easyattrib experiment new ww-all --dataset whowhen --method all_at_once
easyattrib prepare -c ww-all.yaml
easyattrib run -c ww-all.yaml --resume auto
easyattrib status
easyattrib report runs/ww-all --out reports/ww-all.html
```

Generated experiments default to 20 samples and one repeat. Real model calls are
billed by your provider. `python -m easyattrib` works when the command is not on PATH.

API credentials can be stored in `.env` beside `backbone.yaml`: copy `.env.example`
and fill `EASYATTRIB_API_KEY`. CLI and Python load it automatically. Keep `.env` private.

## Supported methods and datasets

| Component | Built-in configuration names |
| --- | --- |
| Methods | `random`, `all_at_once`, `step_by_step`, `binary_search`, `a2p`, `echo`, `correct`, `falat` |
| Datasets | `whowhen`, `tracertraj`, `traceelephant`, `whowhen_pro` |

Who&When Pro supports the official text subset (6,257 cases, eight frameworks).
Its alternative accepted labels and native coordinates are preserved; metrics
use EasyAttrib's Who/When protocol. See [dataset scope and metrics](docs/whowhen-pro.md).
FALAT is a paper reconstruction with full input text and the standard
toolkit interfaces; see [method behavior](docs/baselines-falat.md).

Choose dataset, method, and model independently in each experiment configuration.
Compare methods on the same samples and evaluation settings. Preserve the original
environment when resuming older experiments. See [CHANGELOG.md](CHANGELOG.md) and
[release notes](docs/release-notes.md) for upgrade advice.

## CORRECT on Who&When

```python
from easyattrib import get_method

correct = get_method("correct")
correct_text = get_method("correct", retrieval="tfidf")
```

Use `get_method("correct")` for embedding retrieval or
`get_method("correct", retrieval="tfidf")` for text retrieval. In YAML, set
`method.name` to `correct` and `method.parameters.retrieval` to either value.
Both modes use bundled rankings for the original 184 Who&When trajectories.
The model receives one historical schema for Algorithm-Generated and ten for
Hand-Crafted, then makes one diagnosis. Each prediction records its neighbors.

The [CORRECT protocol](https://arxiv.org/html/2509.24088) uses leave-one-out
retrieval. Even when evaluating a subset, the reference pool contains all
other labeled trajectories from its original split. The frozen index excludes
the query and requires an unchanged trajectory. It does not support Who&When Pro.
The step numbers for Hand-Crafted 34, 53 and 54 match the current release
(4, 24 and 15). Their error analyses are unchanged. No embedding service is needed.

## Who&When Pro with FALAT

Inside your initialized project, using your configured `backbone.yaml`:

```sh
easyattrib experiment new pro-falat --dataset whowhen_pro --method falat
easyattrib prepare -c pro-falat.yaml
easyattrib run -c pro-falat.yaml --resume auto
```

The generated configuration selects 20 samples;
set `dataset.limit: full` to evaluate the entire text subset.

## Contributing

Contributions, bug reports, and new benchmark/method adapters are welcome.
Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our
[Code of Conduct](CODE_OF_CONDUCT.md) before submitting a pull request.
For security issues, see [SECURITY.md](SECURITY.md).

## Citation

If you use EasyAttrib in your research, please cite it using [CITATION.cff](CITATION.cff) or the BibTeX entry below:

```bibtex
@software{zhang2026easyattrib,
  author  = {Zhang, Shixuan},
  title   = {EasyAttrib: Failure attribution toolkit for multi-agent LLM systems},
  version = {0.4.0},
  year    = {2026},
  url     = {https://github.com/zhangshixuan323-afk/EasyAttrib}
}
```

## License

EasyAttrib is released under the **[MIT License](LICENSE)**.
Bundled third-party attributions, reconstruction boundaries, and upstream notices
are documented in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) and the
[licenses/](licenses/) directory.
