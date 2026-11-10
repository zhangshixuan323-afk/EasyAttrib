from dataclasses import dataclass

from easyattrib import AllAtOnce


@dataclass(frozen=True)
class MyMethod(AllAtOnce):
    """An editable API-backed extension example, not a new published baseline."""

    name: str = "my_method"
    version: str = "1"
    instruction: str = "Distinguish the root cause from later symptoms."

    def build_messages(self, case, **values):
        """Build model messages from the visible case and effective templates."""
        messages = super().build_messages(case, **values)
        messages[0]["content"] += "\n" + self.instruction
        return messages
