"""Shared editing and snapshot helpers; algorithms remain in their method classes."""

import re
from copy import deepcopy
from dataclasses import dataclass, field, fields, replace
from typing import Any

from .storage import digest

_FIELD = re.compile(r"\{\{([a-zA-Z_][a-zA-Z_0-9]*)\}\}")


def fill_template(template, values):
    """One-pass replacement: trace text is never interpreted as template syntax."""
    missing = set(_FIELD.findall(template)) - set(values)
    if missing:
        raise ValueError(f"Unknown template variables: {sorted(missing)}")
    return _FIELD.sub(lambda match: str(values[match[1]]), template)


@dataclass(frozen=True, kw_only=True)
class EditableMethod:
    """Support validated parameter and prompt overrides for attribution methods."""

    prompts: dict = field(default_factory=dict)
    origin: dict = field(default_factory=dict)

    def default_prompts(self):
        """Return the default templates for each supported prompt slot."""
        return {}

    def prompt_variables(self):
        """Return the variable names accepted by this method's templates."""
        return set()

    def prompt_variables_for(self, slot):
        """Return the variable names accepted by the selected prompt slot."""
        return self.prompt_variables()

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        if not isinstance(self.prompts, dict) or not isinstance(self.origin, dict):
            raise ValueError("prompts and origin must be mappings")
        object.__setattr__(self, "prompts", deepcopy(self.prompts))
        object.__setattr__(self, "origin", deepcopy(self.origin))
        unknown = set(self.prompts) - set(self.default_prompts())
        if unknown:
            raise ValueError(f"Unknown prompt slots: {sorted(unknown)}")
        for key, value in self.prompt_templates().items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Prompt {key} must be a nonempty string")
            missing = set(_FIELD.findall(value)) - self.prompt_variables_for(key)
            if missing:
                raise ValueError(f"Prompt {key}: unknown variables {sorted(missing)}")

    def prompt_templates(self):
        """Return the effective templates with user overrides applied."""
        return {**self.default_prompts(), **self.prompts}

    def prompt(self, slot, **values):
        """Substitute variables once into the selected prompt template."""
        return fill_template(self.prompt_templates()[slot], values)

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        parameters = {
            f.name: deepcopy(getattr(self, f.name))
            for f in fields(self)
            if f.name not in {"name", "version", "prompts", "origin"}
        }
        prompts = self.prompt_templates()
        return {
            "parameters": parameters,
            "prompts": prompts,
            "prompt_hash": digest(prompts),
            "origin": deepcopy(self.origin),
        }

    def with_overrides(self, *, name=None, prompts=None, **parameters):
        """Return a method variant with validated parameters and prompt overrides."""
        current_name = str(getattr(self, "name", ""))
        current_version = str(getattr(self, "version", ""))
        origin = {
            "name": current_name,
            "version": current_version,
            "configuration_hash": digest(self.configuration()),
        }
        updates: dict[str, Any] = {
            "name": name or current_name + "-variant",
            "origin": origin,
            "prompts": {**self.prompts, **(prompts or {})},
            **parameters,
        }
        return replace(self, **updates)
