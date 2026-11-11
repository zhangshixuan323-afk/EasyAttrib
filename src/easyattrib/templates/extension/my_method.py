"""A small model-based method. Replace the prompt and parser with your own."""

import re

from easyattrib import Prediction

SYSTEM = "EXTENSION-DEMO: Find the decisive error step in the numbered trace."


class KeywordMethod:
    """Ask the model for one step number and map it to the original event."""

    name = "keyword_method"
    version = "1"

    def __init__(self, instruction="Reply with 'Step: N' or 'Step: none'."):
        """Store every setting that changes behavior."""
        self.instruction = instruction

    def configuration(self):
        """Return all behavioral settings; they are saved with each run."""
        return {"system": SYSTEM, "instruction": self.instruction}

    def predict(self, case, ctx):
        """Use ctx.chat so calls are recorded and can be resumed."""
        trace = "\n".join(
            f"Step {index} - {event.actor}: {event.text}"
            for index, event in enumerate(case.events)
        )
        answer = ctx.chat(
            [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"{self.instruction}\n\n{trace}"},
            ]
        )
        match = re.search(r"Step:\s*(\d+)", answer)
        if not match:
            return Prediction.abstain("The model named no step")
        index = int(match[1])
        if not 0 <= index < len(case.events):
            raise ValueError("The model named a step outside the trace")
        event = case.events[index]
        return Prediction(event.actor, event.id, answer.strip())
