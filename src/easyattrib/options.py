"""Discover configuration fields without reading credentials or preparing datasets."""

import inspect
from copy import deepcopy
from dataclasses import fields

from .models import OpenAICompatibleModel
from .task import SingleErrorTask


def option(description, *, default=None, choices=None, required=False):
    """Describe a configurable field with its default and allowed choices."""
    return {
        "description": description,
        "default": default,
        "choices": choices,
        "required": required,
    }


def list_options(section=None, *, method=None, display=True):
    """Return defaults/options and optionally print English reference tables.

    section: experiment_config, dataset, method, model, task or experiment.
    method: optional built-in method name, to inspect its parameters/prompt slots.
    Provider model IDs and native generation parameters are not a closed registry.
    """
    from .methods import _BUILTINS

    methods = list(_BUILTINS)
    groups = {
        "experiment_config": {
            "dataset": option("Dataset configuration.", required=True),
            "method": option("Built-in name or method configuration.", required=True),
            "model": option(
                "Model configuration or backbone file path; required for model methods."
            ),
            "task": option("Optional evaluation settings.", default={}),
            "experiment": option("Optional execution settings.", default={}),
            "output": option(
                "Run directory, relative to the experiment config.", required=True
            ),
            "resume": option(
                "Default for run(); explicit run() arguments take precedence.",
                default=False,
                choices=[False, True, "auto"],
            ),
            "retry_failed": option("Reprocess recorded failed samples.", default=False),
            "replay_uncertain": option(
                "Explicitly permit resending uncertain requests.", default=False
            ),
        },
        "dataset": {
            "name": option(
                "Built-in dataset. Select name or entry, not both.",
                choices=["whowhen", "tracertraj", "traceelephant"],
            ),
            "entry": option(
                "Trusted module_or_path:factory returning a Dataset; relative to "
                "experiment config."
            ),
            "limit": option(
                (
                    "full or a positive integer; exceeding the valid count "
                    "raises an error."
                ),
                default="full",
            ),
            "path": option(
                "Optional local data path; omission enables automatic preparation. "
                "With entry, passed to the factory as path=."
            ),
            "parameters": option(
                "Keyword arguments for a dataset entry factory.", default={}
            ),
            "cache_dir": option(
                "Automatic download cache.", default="~/.cache/easyattrib/datasets"
            ),
            "subset": option(
                "Automatic Who&When subset only.",
                choices=["Algorithm-Generated", "Hand-Crafted"],
            ),
            "sample_ids": option("Nonempty ID list; cannot accompany numeric limit."),
        },
        "method": {
            "name": option("Select name or entry, not both.", choices=methods),
            "entry": option("Trusted module_or_path:factory."),
            "parameters": option(
                "Method-specific settings; pass method= to inspect.", default={}
            ),
            "prompts": option("Inline prompt slot overrides.", default={}),
            "prompt_files": option(
                "Slot-to-file mapping, relative to experiment config.", default={}
            ),
            "variant": option(
                "Optional display label retained for compatibility; not "
                "required for edits."
            ),
        },
        "model": {
            "backend": option(
                "mock accepts no additional settings. Select backend or entry.",
                choices=["openai-compatible", "mock"],
            ),
            "entry": option(
                "Trusted module_or_path:factory returning a model; accepts only "
                "parameters. Relative to the file that contains it."
            ),
        },
        "task": {},
        "experiment": {
            "seed": option("Integer seed for local random choices.", default=0),
            "repeats": option("Positive number of independent repeats.", default=1),
            "retries": option(
                "Nonnegative retry count for known retryable failures.", default=2
            ),
        },
    }
    descriptions = {
        "model": "Provider-defined model ID; consult the service model list.",
        "base_url": "Service URL; /chat/completions is appended.",
        "api_key_env": "Credential environment "
        "variable; takes precedence over api_key.",
        "api_key": "Private local credential; never written into run records.",
        "parameters": (
            "Provider-native fields. Default output limit: 20000 unless "
            "explicitly overridden. With entry: factory keyword arguments."
        ),
        "timeout": "Positive request timeout in seconds.",
        "thinking": (
            "auto sends no extra switch. Explicit mapping currently supports DeepSeek."
        ),
        "provider": (
            "auto recognizes the official DeepSeek host; explicit deepseek "
            "supports compatible proxies."
        ),
        "credential_file": (
            "Internal saved credential-file reference; normally assigned by "
            "configuration loading."
        ),
    }
    choices = {
        "thinking": ["auto", "enabled", "disabled"],
        "provider": ["auto", "deepseek"],
    }
    for name, p in inspect.signature(OpenAICompatibleModel).parameters.items():
        groups["model"][name] = option(
            descriptions[name],
            default=None if p.default is inspect.Parameter.empty else p.default,
            required=p.default is inspect.Parameter.empty,
            choices=choices.get(name),
        )
    task_descriptions = {
        "reveal_answer": (
            "Whether the method sees the original task reference answer; never "
            "attribution labels."
        ),
        "step_tolerance": (
            "Additional nonnegative +/-k metric. Built-in +/-1/3/5 do not "
            "require this field."
        ),
        "version": "Internal scorer version label; leave unchanged.",
    }
    for f in fields(SingleErrorTask):
        if f.name == "version":
            continue
        groups["task"][f.name] = option(
            task_descriptions[f.name],
            default=f.default,
            choices=[False, True] if f.name == "reveal_answer" else None,
        )
    if section is not None and section not in groups:
        raise ValueError(f"Unknown section {section!r}; choose from {list(groups)}")
    result = deepcopy(groups if section is None else groups[section])
    if method is not None:
        if section not in (None, "method"):
            raise ValueError('method= requires section="method" or no section')
        from .methods import get_method

        instance = get_method(method)
        target = result["method"] if section is None else result
        parameter_options = {}
        enums = {
            "unexpected_response": ["continue", "error"],
            "ambiguous_response": ["random", "error"],
            "context_mode": ["expanded", "appendix"],
        }
        descriptions = {
            "threshold": "Number from 0 to 1.",
            "temperatures": "One to len(roles) numbers, each from 0 to 2.",
            "top_p": "Number greater than 0 and at most 1.",
            "roles": (
                "Distinct names: conservative, liberal, detail_focused, "
                "pattern_focused, skeptical, general."
            ),
        }
        for f in fields(instance):
            if f.name in {"name", "version", "origin", "prompts"}:
                continue
            parameter_options[f.name] = option(
                descriptions.get(f.name, "Method parameter."),
                default=getattr(instance, f.name),
                choices=enums.get(f.name),
            )
        target["parameters"]["fields"] = parameter_options
        target["prompts"]["slots"] = {
            slot: sorted(instance.prompt_variables_for(slot))
            for slot in instance.prompt_templates()
        }
        target["prompt_files"]["slots"] = list(instance.prompt_templates())
    if display:
        from rich.table import Table

        from .presentation import console

        sections = result if section is None else {section: result}
        for name, items in sections.items():
            table = Table(title=name, show_lines=True)
            for label in ("Field", "Default", "Choices / type", "Description"):
                table.add_column(label)
            for key, value in items.items():
                table.add_row(
                    key,
                    "required" if value["required"] else str(value["default"]),
                    str(value["choices"])
                    if value["choices"] is not None
                    else "See description",
                    value["description"],
                )
            console.print(table)
            if name == "method" and method is not None:
                parameters = items["parameters"]["fields"]
                console.print(f"Method parameters for {method}:", markup=False)
                if not parameters:
                    console.print(
                        "  None. This method exposes no extra method parameters."
                    )
                for parameter, definition in parameters.items():
                    choices = definition["choices"]
                    console.print(
                        (
                            f"  {parameter}: default="
                            f"{definition['default']}; choices="
                            f"{(choices if choices is not None else 'see description')}"
                            f"; {definition['description']}"
                        ),
                        markup=False,
                    )
                console.print(
                    "Model settings, such as temperature, are separate. See "
                    "model.parameters."
                )
                slots = items["prompts"]["slots"]
                console.print("Editable prompts:")
                if not slots:
                    console.print("  None. This method uses no editable prompts.")
                for slot, variables in slots.items():
                    description = (
                        "Supported placeholders: "
                        + ", ".join("{{" + v + "}}" for v in variables)
                        if variables
                        else "Plain text. No template variables are replaced."
                    )
                    console.print(f"  {slot}: {description}", markup=False)
                meanings = {
                    "problem": "The question or task description for this sample.",
                    "chat_content": "The conversation or execution trace to analyze.",
                    "ground_truth": (
                        "The reference answer to the original task, controlled "
                        "by task.reveal_answer. It is not an attribution label."
                    ),
                }
                used = {v for variables in slots.values() for v in variables}
                for variable, meaning in meanings.items():
                    if variable in used:
                        console.print(
                            "  {{" + variable + "}}: " + meaning, markup=False
                        )
                console.print(
                    "Prompts that can be loaded from files: "
                    + (", ".join(items["prompt_files"]["slots"]) or "None."),
                    markup=False,
                )
                if slots:
                    console.print(
                        "Use prompts for inline text, or prompt_files for "
                        "file paths. Do not use both for the same prompt."
                    )
                    console.print(
                        "Relative prompt file paths start from the folder "
                        "containing the experiment config."
                    )
                    console.print(
                        "Export the built-in prompts first, then edit the "
                        "instructions. Keep the exported placeholders and "
                        "required response format."
                    )
                    if used:
                        console.print(
                            "Placeholders use double braces, for example {{"
                            + sorted(used)[0]
                            + (
                                "}}. The toolkit fills them for each sample. "
                                "Single braces are not replaced."
                            ),
                            markup=False,
                        )
                    console.print("Export command:", markup=False)
                    console.print(
                        f"  easyattrib method prompts prompts/{method} "
                        f"--method {method}",
                        markup=False,
                    )
    return result
