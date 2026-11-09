# EasyAttrib

A Python toolkit for failure attribution in static agent traces.

Start offline after installation (no credentials or downloads):

```python
from easyattrib import Experiment, MockModel, demo_dataset, summarize

runs = [
    Experiment(demo_dataset(), "all_at_once", MockModel(), seed=seed).run(
        f"runs/quickstart-{seed}", progress=False
    )
    for seed in (0, 1, 2)
]
print(summarize(runs, varying=("seed",)))
runs[0].save_html("runs/quickstart-analysis.html")
```

Use fresh output directories when rerunning. Mock scores only validate execution.
Next: [pinned benchmark recipe and research workflow](docs/research-workflow.md).
The recipe includes paper references, exact dataset files and explicit adaptation
notes; real-model measurements are still pending. Model-based/custom methods now
require an explicit model, including `MockModel()` for offline experiments.

- [中文用户手册](docs/user-guide.zh.md)
- [English user guide](docs/user-guide.en.md)
- [API 与配置参考 / API and configuration reference](docs/api-reference.md)
- [扩展开发 / Extension development](docs/extensions.md)
- [Download wheel / delivery ZIP 0.2.0](releases/v0.2.0/)
- [Historical wheel 0.1.5](releases/v0.1.5/easyattrib-0.1.5-py3-none-any.whl)

The quickstart and current manuals target 0.2.0. For 0.1.5, use the manuals in
[the 0.1.5 delivery ZIP](releases/v0.1.5/easyattrib-0.1.5-delivery.zip).

```sh
python -m pip install easyattrib-0.2.0-py3-none-any.whl
```

Use Python 3.11+ and the same interpreter for installation and execution.
The complete wheel includes ECHO. See the manuals to create your own config.yaml,
backbone.yaml and run.py. No Git clone or prepared project is required.

Inspect the settings and editable prompts for a method:

```sh
python -c "from easyattrib import list_options; list_options('method', method='all_at_once')"
```

The output explains method parameters, editable prompts, supported placeholders,
and prompt file paths. Export the built-in text before editing:

```sh
python -c "from easyattrib import export_prompts; export_prompts('all_at_once', 'prompts/all_at_once')"
```

Keep placeholders such as `{{chat_content}}` with **double braces**. The toolkit
fills them for each sample. Single braces are not replaced. Use `prompts` for
inline text or `prompt_files` for file paths; choose one per prompt.
Model settings such as temperature belong to `model.parameters`.

Version 0.2.0 fixes validation, dataset exclusion and dependency tracking.
It includes typed lifecycle APIs, ablation summaries and offline HTML reports.
See [release notes and migration](docs/release-notes.md).
Stopping during a blocking API read can still be delayed.
Use a new output directory after upgrading. Existing runs require their original
package version for resume.

[Third-party notices](THIRD_PARTY_NOTICES.txt) · [ECHO attribution](licenses/ECHO-NOTICE.txt)
