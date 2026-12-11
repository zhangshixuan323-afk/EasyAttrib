"""Keep independent call records for repeats and identical model requests."""

import random
import threading
import time
from collections import defaultdict
from dataclasses import asdict

from .models import ModelError, ModelResponse, ParseError, UncertainCall
from .storage import append_jsonl, digest, read_jsonl


class PersistenceError(OSError):
    """Signal a fatal failure to preserve model-call evidence."""


class CallLedger:
    """Index calls in memory while retaining the append-only log as authority."""

    def __init__(self, path):
        """Load prior call records and build the replay index."""
        self.path = path
        self.by_call = defaultdict(list)
        self.completed_responses = 0
        self.unconfirmed_requests = 0
        self._lock = threading.Lock()
        for record in read_jsonl(path, repair=True):
            self.remember(record)

    @staticmethod
    def uncertain(record):
        """Return whether a recorded request has an unconfirmed completion."""
        return record["state"] == "started" or record.get("uncertain", False)

    def records_for(self, call_id):
        """Return a thread-safe snapshot of recorded entries for one call ID."""
        with self._lock:
            return list(self.by_call.get(call_id, []))

    def remember(self, record):
        """Index a call record for replay and recovery decisions."""
        with self._lock:
            self._remember_unlocked(record)

    def _remember_unlocked(self, record):
        history = self.by_call[record["call_id"]]
        if history:
            self.unconfirmed_requests -= int(self.uncertain(history[-1]))
        history.append(record)
        self.completed_responses += int(record["state"] == "completed")
        self.unconfirmed_requests += int(self.uncertain(record))

    def append(self, record):
        """Persist a call record and update the in-memory replay index."""
        with self._lock:
            append_jsonl(self.path, record)
            self._remember_unlocked(record)


class CallContext:
    """Record model calls and replay completed responses during recovery."""

    def __init__(
        self,
        model,
        path,
        sample_id,
        seed,
        *,
        retries=2,
        retry_failed=False,
        replay_uncertain=False,
        ledger=None,
    ):
        """Bind the model, call ledger, sample seed, and recovery policy."""
        self.model, self.path, self.sample_id = model, path, sample_id
        self.rng = random.Random(seed)
        self.index = 0
        self.retries, self.replay_uncertain = retries, replay_uncertain
        self.retry_failed = retry_failed
        self.ledger = ledger if ledger is not None else CallLedger(path)

    def chat(self, messages, **parameters):
        """Submit chat messages and return the response text."""
        index = self.index
        self.index += 1
        call_id = f"{self.sample_id}:{index}"
        request = {"messages": messages, "parameters": parameters}
        model_parameters = self.model.configuration().get("parameters", {})
        fingerprint = digest(request)
        records = self.ledger.records_for(call_id)
        if records:
            if any(r["request_hash"] != fingerprint for r in records):
                raise ValueError("Resumed method produced a different request")
            completed = [r for r in records if r["state"] == "completed"]
            if completed:
                response = ModelResponse(**completed[-1]["response"])
                return self._text(response)
            last = records[-1]
            uncertain = last["state"] == "started" or last.get("uncertain", False)
            if uncertain and not self.replay_uncertain:
                raise UncertainCall(
                    (
                        "Previous request completion is unknown; explicitly "
                        "allow a new attempt"
                    ),
                    uncertain=True,
                )
            if not uncertain and not self.retry_failed:
                raise ModelError(last.get("error", "Saved model failure"))
        if hasattr(self.model, "ensure_credentials"):
            self.model.ensure_credentials()
        previous_attempts = len(records)
        for attempt in range(self.retries + 1):
            base = {
                "call_id": call_id,
                "request_hash": fingerprint,
                "sample_id": self.sample_id,
                "call_index": index,
                "attempt": previous_attempts + attempt,
                "time": time.time(),
            }
            self._write(
                {
                    **base,
                    "state": "started",
                    "request": request,
                    "submitted_parameters": {**model_parameters, **parameters},
                }
            )
            started = time.monotonic()
            try:
                response = self.model.complete(messages, **parameters)
            except ModelError as exc:
                self._write(
                    {
                        **base,
                        "state": "failed",
                        "error": str(exc),
                        "uncertain": exc.uncertain,
                        "elapsed_seconds": time.monotonic() - started,
                    }
                )
                if exc.retryable and not exc.uncertain and attempt < self.retries:
                    delay = (
                        exc.retry_after
                        if exc.retry_after is not None
                        else min(2**attempt, 8) + random.uniform(0.0, 0.5)
                    )
                    time.sleep(delay)
                    continue
                raise
            except Exception:
                self._write(
                    {
                        **base,
                        "state": "failed",
                        "error": "Model exception; completion unknown",
                        "uncertain": True,
                    }
                )
                raise ModelError(
                    "Model exception; completion unknown", uncertain=True
                ) from None
            self._write(
                {
                    **base,
                    "state": "completed",
                    "response": asdict(response),
                    "elapsed_seconds": time.monotonic() - started,
                }
            )
            return self._text(response)

    def _write(self, record):
        try:
            record = self.model.redact(record)
            self.ledger.append(record)
        except Exception as exc:
            raise PersistenceError("Could not persist model call") from exc

    @staticmethod
    def _text(response):
        choices = response.raw.get("choices") or []
        if choices and choices[0].get("finish_reason") not in (None, "stop"):
            raise ParseError(
                "Incomplete model completion (finish_reason="
                f"{choices[0].get('finish_reason')}"
                "); raw response retained"
            )
        if not isinstance(response.text, str) or not response.text.strip():
            raise ParseError("Empty or non-text completion; raw response retained")
        return response.text
