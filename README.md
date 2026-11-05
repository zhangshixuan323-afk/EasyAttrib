# EasyAttrib

A Python toolkit for failure attribution in static agent traces.

- [中文用户手册](docs/user-guide.zh.md)
- [English user guide](docs/user-guide.en.md)
- [API 与配置参考 / API and configuration reference](docs/api-reference.md)
- [扩展开发 / Extension development](docs/extensions.md)
- [Download wheel / delivery ZIP 0.1.9](releases/v0.1.9/)

```sh
python -m pip install easyattrib-0.1.9-py3-none-any.whl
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

Version 0.1.9 improves these English configuration explanations. It retains clean
Ctrl+C exit handling; stopping during a blocking API read can still be delayed.
Use a new output directory after upgrading. Existing runs require their original
package version for resume.

[Third-party notices](THIRD_PARTY_NOTICES.txt) · [ECHO attribution](plugins/echo/NOTICE.txt)
