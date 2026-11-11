"""An offline model transport. Replace complete() to call your own service."""

import re

from easyattrib import MockModel
from easyattrib.models import ModelResponse

STEP = re.compile(r"^Step (\d+) - [^:\n]+: (.*)$", re.M)


class RuleModel(MockModel):
    """Answer the demo method by keyword; built-in prompts use MockModel rules.

    This is an offline example. It does not measure attribution quality.
    Read credentials from environment variables, never from parameters.
    """

    def __init__(self, keywords):
        """Store the settings that change responses."""
        self.keywords = list(keywords)

    def configuration(self):
        """Return the settings that identify this transport."""
        return {
            "transport": "extension-rule-v1",
            "model": "offline-rule",
            "keywords": self.keywords,
        }

    def complete(self, messages, **parameters):
        """Return a response for one chat request."""
        if not messages[0]["content"].startswith("EXTENSION-DEMO"):
            return super().complete(messages, **parameters)
        steps = STEP.findall(messages[-1]["content"])
        found = next(
            (n for n, text in steps if any(k in text for k in self.keywords)), None
        )
        text = "Step: none" if found is None else f"Step: {found}"
        raw = {"choices": [{"finish_reason": "stop", "message": {"content": text}}]}
        return ModelResponse(text, raw, {}, 0.0, "offline-rule")


def create(keywords=("5",)):
    """Build the model from the configuration parameters."""
    return RuleModel(keywords)
