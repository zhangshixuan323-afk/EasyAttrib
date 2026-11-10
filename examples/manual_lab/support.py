"""Editable user code for the manual lab; never contacts a model service."""

import os

from easyattrib import AllAtOnce, MockModel
from easyattrib.models import ModelError, ModelResponse


class TwoCalls:
    """Exercise recovery by making two sequential model calls per sample."""

    name = "manual-two-calls"
    version = "1"

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {"calls": 2, "policy": "repeat-identical-request-for-recovery-demo"}

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        baseline = AllAtOnce()
        messages = baseline.build_messages(
            case, chat_content=baseline.format_trace(case)
        )
        ctx.chat(messages)
        print("First response available (new or cached).", flush=True)
        if os.environ.get("EASYATTRIB_LAB_PAUSE") == "after-first":
            input("Response 1 is saved. Press Ctrl+C now; Enter continues: ")
        second = ctx.chat(messages)
        return baseline.parse(second, case)


class ManualModel(MockModel):
    """Faults are local simulations, not HTTP/API compatibility evidence."""

    def __init__(self, mode="normal"):
        """Select the mock behavior for manual recovery scenarios."""
        self.mode = mode
        self.attempt = 0

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {"transport": "manual-offline", "mode": self.mode, "version": "1"}

    def complete(self, messages, **parameters):
        """Execute a model request and return its response and usage metadata."""
        self.attempt += 1
        print(f"SIMULATED transport invocation {self.attempt}", flush=True)
        if os.environ.get("EASYATTRIB_LAB_PAUSE") == "in-flight":
            input("Ledger says started; no response saved. Press Ctrl+C now: ")
        if self.mode == "malformed":
            return ModelResponse("This is not the requested format.")
        if self.mode == "invalid":
            return ModelResponse(
                "Agent Name: UnknownActor\nStep Number: 0\nReason for "
                "Mistake: manual fixture"
            )
        if self.mode == "rate-limit" and self.attempt == 1:
            raise ModelError("SIMULATED HTTP 429", retryable=True)
        if self.mode == "context-limit":
            raise ModelError("SIMULATED context limit", retryable=False)
        if self.mode == "uncertain":
            raise ModelError("SIMULATED ambiguous transport failure", uncertain=True)
        return super().complete(messages, **parameters)
