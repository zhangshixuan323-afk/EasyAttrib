# EasyAttrib

Find which agent caused a multi-agent task to fail, and at which step.
Run attribution methods on recorded traces and save predictions, model calls,
evaluation metrics and local HTML reports.

## Download

**Version 0.2.5 · Python 3.11+**

- [Installable wheel](releases/v0.2.5/easyattrib-0.2.5-py3-none-any.whl)
- [Wheel, user guides and examples](releases/v0.2.5/easyattrib-0.2.5-delivery.zip)
- [Checksums](releases/v0.2.5/SHA256SUMS.txt)

Download the wheel and install it in your Python environment:

```sh
python -m pip install easyattrib-0.2.5-py3-none-any.whl
```

All eight baselines are included. Datasets are downloaded separately when requested.

## Choose your guide

| Interface | English | 中文 |
| --- | --- | --- |
| CLI: run experiments from a terminal | [CLI user guide](docs/user-guide.cli.en.md) | [CLI 用户指南](docs/user-guide.cli.zh.md) |
| Python: use EasyAttrib in your scripts | [Python user guide](docs/user-guide.python.en.md) | [Python 用户指南](docs/user-guide.python.zh.md) |

See the [documentation index](docs/README.md) for command, API, customization and analysis references.

## Try it offline

```sh
easyattrib init demo-project --template demo
cd demo-project
easyattrib run -c demo.yaml
easyattrib report runs/demo --out reports/demo.html
```

Open `reports/demo.html` in a browser. This uses synthetic data and a Mock model;
the scores demonstrate the workflow, not real attribution quality.

## Run your first experiment

```sh
easyattrib init my-project
cd my-project
```

Edit `backbone.yaml` with your model ID, API Base URL and credentials. Replace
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

## Supported methods and datasets

| Component | Built-in configuration names |
| --- | --- |
| Methods | `random`, `all_at_once`, `step_by_step`, `binary_search`, `a2p`, `echo`, `falat`, `afa` |
| Datasets | `whowhen`, `tracertraj`, `traceelephant`, `whowhen_pro` |

Who&When Pro supports the official text subset (6,257 cases, eight frameworks).
Its alternative accepted labels and native coordinates are preserved; metrics
use EasyAttrib's Who/When protocol. See [dataset scope and metrics](docs/whowhen-pro.md).
AFA and FALAT are paper reconstructions with full input text and the standard
toolkit interfaces; see [method behavior](docs/baselines-falat-afa.md).

Choose dataset, method and model independently in each experiment configuration.

Compare methods on the same samples and evaluation settings. Preserve the original
environment when resuming older experiments. See [release notes](docs/release-notes.md)
for upgrade advice and [third-party notices](THIRD_PARTY_NOTICES.txt) for licenses.

API credentials can be stored in `.env` beside `backbone.yaml`: copy `.env.example` and fill `EASYATTRIB_API_KEY`. CLI and Python load it automatically. Keep `.env` private.

## Who&When Pro with FALAT or AFA

Inside your initialized project, using your configured `backbone.yaml`:

```sh
easyattrib experiment new pro-falat --dataset whowhen_pro --method falat
easyattrib prepare -c pro-falat.yaml
easyattrib run -c pro-falat.yaml --resume auto
```

Use `--method afa` for AFA. The generated configuration selects 20 samples;
set `dataset.limit: full` to evaluate the entire text subset.
