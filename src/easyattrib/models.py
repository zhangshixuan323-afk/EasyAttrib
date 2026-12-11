"""User-configured model transports. MockModel never consults labels."""

import json
import os
import re
import sys
from dataclasses import dataclass, field
from getpass import getpass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class ModelError(RuntimeError):
    """Describe a model failure and its retry and completion uncertainty."""

    def __init__(self, message, *, retryable=False, uncertain=False, retry_after=None):
        """Record whether the failure is retryable or has an uncertain completion."""
        super().__init__(message)
        self.retryable = retryable
        self.uncertain = uncertain
        self.retry_after = retry_after


class ParseError(ValueError):
    """Report a model response that violates the expected output format."""

    pass


class UncertainCall(ModelError):
    """Signal a request whose completion must be resolved before retrying."""

    pass


@dataclass
class ModelResponse:
    """Carry response text, token usage, and provider metadata."""

    text: str
    raw: dict = field(default_factory=dict)
    usage: dict = field(default_factory=dict)
    cost: float | None = None
    model: str = ""


class OpenAICompatibleModel:
    """Send chat completions with user-supplied endpoint and model settings.

    The env name, not the credential value, is persisted. No automatic provider
    fallback, truncation, hidden prompt repair, or reasoning parameter mapping.
    """

    def __init__(
        self,
        *,
        model,
        base_url,
        api_key_env="EASYATTRIB_API_KEY",
        parameters=None,
        timeout=120,
        thinking="auto",
        provider="auto",
        api_key=None,
        credential_file=None,
        env_file=None,
    ):
        """Configure the model endpoint, credentials, parameters, and timeout."""
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("base_url must be an HTTP(S) URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError(
                "Keep credentials, query strings and fragments out of base_url"
            )
        if parsed.path.rstrip("/").endswith("/chat/completions"):
            raise ValueError(
                "base_url should end at the API root (for example .../v1), "
                "not /chat/completions"
            )
        if not model or not api_key_env or timeout <= 0:
            raise ValueError("model, api_key_env and positive timeout are required")
        self.model, self.base_url, self.api_key_env = (
            model,
            base_url.rstrip("/"),
            api_key_env,
        )
        self.parameters, self.timeout = dict(parameters or {}), timeout
        self._api_key = api_key
        self.credential_file = credential_file
        self.env_file = str(Path(env_file or ".env").resolve())
        self.thinking, self.provider = thinking, provider
        if api_key is not None and not isinstance(api_key, str):
            raise ValueError("api_key must be a string")
        if thinking not in {"auto", "enabled", "disabled"}:
            raise ValueError("thinking must be auto, enabled or disabled")
        if provider not in {"auto", "deepseek"}:
            raise ValueError(
                "provider must be auto or deepseek; other services use "
                "native parameters"
            )
        if thinking != "auto":
            if "thinking" in self.parameters or "reasoning_effort" in self.parameters:
                raise ValueError(
                    "Use the thinking setting or native reasoning parameters, not both"
                )
            if provider != "deepseek" and parsed.hostname != "api.deepseek.com":
                raise ValueError(
                    "Explicit thinking mapping is not registered for this "
                    "provider; use auto and documented native parameters"
                )
            self.parameters["thinking"] = {"type": thinking}
        if not {"max_tokens", "max_completion_tokens"} & set(self.parameters):
            self.parameters["max_tokens"] = 20000
        self._validate_parameters(self.parameters)

    @staticmethod
    def _validate_parameters(parameters):
        blocked = {
            "messages",
            "model",
            "stream",
            "api_key",
            "authorization",
            "headers",
            "base_url",
        }
        if any(
            k.lower() in blocked or "secret" in k.lower() or "api_key" in k.lower()
            for k in parameters
        ):
            raise ValueError(
                "Credentials and transport fields are not generation parameters"
            )
        json.dumps(parameters, allow_nan=False)

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {
            "transport": "openai-compatible-chat-v1",
            "model": self.model,
            "base_url": self.base_url,
            "api_key_env": self.api_key_env,
            "parameters": self.parameters,
            "timeout": self.timeout,
            "credential_file": self.credential_file,
            "env_file": self.env_file,
        }

    def credential(self):
        """Read the configured API credential without including it in saved settings."""
        value = os.environ.get(self.api_key_env) or self._api_key
        if not value and Path(self.env_file).is_file():
            from dotenv import dotenv_values

            # Read only the selected credential; do not mutate process settings.
            value = dotenv_values(
                self.env_file, encoding="utf-8-sig", interpolate=False
            ).get(self.api_key_env)
        if not value and self.credential_file:
            import yaml

            saved = yaml.safe_load(
                Path(self.credential_file).read_text(encoding="utf-8-sig")
            )
            value = saved.get("api_key") if isinstance(saved, dict) else None
            self._api_key = (
                value  # Cache only in memory; never persist a credential snapshot.
            )
        return value if isinstance(value, str) and not value.startswith("YOUR_") else ""

    def ensure_credentials(self):
        """Fail early when the required model credential is unavailable."""
        if not self.credential():
            if not sys.stdin.isatty():
                raise ModelError(
                    f"Set {self.api_key_env} in your environment or .env, "
                    "or api_key in your private backbone YAML"
                )
            self._api_key = getpass("API key: ")
            if not self.credential():
                raise ModelError("An API key is required")

    def redact(self, value):
        """Remove configured secrets from values before recording model activity."""
        key = self.credential()
        if isinstance(value, str):
            return value.replace(key, "[REDACTED]") if key else value
        if isinstance(value, tuple):
            return tuple(self.redact(x) for x in value)
        if isinstance(value, list):
            return [self.redact(x) for x in value]
        if isinstance(value, dict):
            return {self.redact(k): self.redact(v) for k, v in value.items()}
        return value

    @staticmethod
    def _retry_after(exc):
        headers = getattr(exc, "headers", None)
        raw = headers.get("Retry-After") if headers else None
        if raw is None:
            return None
        try:
            seconds = float(str(raw).strip())
        except ValueError:
            return None
        if seconds < 0:
            return None
        return min(seconds, 60.0)

    def _http_error_detail(self, exc):
        """Extract a redacted, bounded diagnostic summary from an HTTP error body."""
        try:
            body = exc.read(4096)
        except Exception:
            return ""
        if not body:
            return ""
        text = body.decode("utf-8", errors="replace").strip()
        parts = []
        try:
            payload = json.loads(text)
        except ValueError:
            payload = None
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict):
                kind = err.get("code") or err.get("type")
                msg = err.get("message")
                if isinstance(kind, str) and kind.strip():
                    parts.append(kind.strip())
                if isinstance(msg, str) and msg.strip():
                    parts.append(" ".join(msg.split()))
            elif isinstance(err, str) and err.strip():
                parts.append(" ".join(err.split()))
            elif isinstance(payload.get("message"), str):
                parts.append(" ".join(payload["message"].split()))
        summary = ": ".join(parts)
        if not summary:
            return ""
        redacted = str(self.redact(summary))
        return redacted if len(redacted) <= 160 else redacted[:157] + "..."

    def complete(self, messages, **overrides):
        """Execute a model request and return its response and usage metadata."""
        self._validate_parameters(overrides)
        key = self.credential()
        if not key:
            raise ModelError(f"Set the {self.api_key_env} environment variable")
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            **self.parameters,
            **overrides,
        }
        request = Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as f:
                raw = json.load(f)
        except HTTPError as exc:
            detail = self._http_error_detail(exc)
            retry_after = self._retry_after(exc) if exc.code == 429 else None
            message = f"Model HTTP {exc.code}" + (f" ({detail})" if detail else "")
            raise ModelError(
                message,
                retryable=exc.code == 429,
                uncertain=exc.code in {408, 500, 502, 503, 504},
                retry_after=retry_after,
            ) from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise ModelError(
                "Model transport failed; completion state unknown", uncertain=True
            ) from None
        choices = raw.get("choices") or []
        text = "" if not choices else choices[0].get("message", {}).get("content") or ""
        return ModelResponse(
            text, raw, raw.get("usage") or {}, model=raw.get("model", self.model)
        )


class MockModel:
    """Simulate model protocols offline using only the visible prompts."""

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {"transport": "mock-v1", "model": "offline-mock"}

    def redact(self, value):
        """Return the value unchanged because the mock model has no credentials."""
        return value

    def complete(self, messages, **parameters):
        """Execute a model request and return its response and usage metadata."""
        text = messages[-1]["content"]
        system = messages[0]["content"]
        if "performing progress tracking" in text:
            answer = (
                "Step summary: Offline observation\nPositive information: []"
                "\nNegative information: []"
            )
        elif (
            "extract the plan proposed" in text
            or "planning the remaining steps" in text
        ):
            answer = "Plan: Verify the result."
        elif "======= Subsequent Planning =======" in text:
            answer = "1. Yes\n2. Explanation: Offline simulated decision."
        elif "# AGENT'S FINAL ANSWER (WRONG)" in text:
            answer = "===QUESTION_ANALYSIS===\nOffline task prior."
        elif any(
            marker in text
            for marker in (
                "# CONTEXT ANALYSIS",
                "# HIERARCHICAL REPRESENTATION",
                "# REFINED CANDIDATE SET",
                "# CANDIDATES TO VERIFY",
                "# PRELIMINARY DIAGNOSIS",
            )
        ):
            matches = re.findall(r"Step (\d+) \(([^)]+)\)", text)
            if not matches:
                matches = re.findall(r"Step (\d+): (.+?) role=", text)
            if not matches:
                matches = re.findall(r"Step (\d+) by (.+?):", text)
            step, actor = matches[0] if matches else ("0", "Solver")
            if "# CONTEXT ANALYSIS" in text:
                answer = (
                    f"===HIGH_LEVEL===\nOffline\n===MID_LEVEL===\n"
                    f"### Step {step} ({actor})\nChoice\n===LOW_LEVEL===\n"
                    f"### Step {step} ({actor})\nEvidence"
                )
            elif "# HIERARCHICAL REPRESENTATION" in text:
                answer = f"## Candidate-Pruning Summary\n- Step {step}: retained"
            elif "# REFINED CANDIDATE SET" in text:
                answer = json.dumps(
                    {"candidates": [{"step": int(step), "agent": actor}]}
                )
            elif "# CANDIDATES TO VERIFY" in text:
                answer = json.dumps(
                    {
                        "selected_candidate": {
                            "step": int(step),
                            "agent": actor,
                            "reasoning": "Offline verification",
                        }
                    }
                )
            else:
                answer = json.dumps(
                    {
                        "final_verdict": {
                            "decisive_step": int(step),
                            "decisive_agent": actor,
                            "reasoning": "Offline local verdict",
                            "decision": "CONFIRM",
                        }
                    }
                )
        elif ("localizing errors in conversation segments") in system:
            answer = "upper half"
        elif ("precise step-by-step conversation evaluator") in system:
            answer = "1. Yes.\n2. Reason: Offline simulated decision."
        elif "objective analyst" in system.lower():
            eligible = json.loads(
                text.split(
                    "Attributable original step IDs and their acting agents:\n", 1
                )[1].split("\n\n", 1)[0]
            )
            step, actor = next(iter(eligible.items()))
            c = {
                "type": "single_agent",
                "confidence": 0.8,
                "reasoning": "Offline simulated analysis.",
            }
            if "location independently" in system:
                c["mistake_step"] = int(step)
            else:
                c["attribution"] = [actor]
            answer = json.dumps({"primary_conclusion": c, "alternative_hypotheses": []})
        else:
            fragment = text.split("CONVERSATION HISTORY:\n", 1)[-1]
            if "Here's the conversation:\n\n" in text:
                fragment = text.split("Here's the conversation:\n\n", 1)[1]
            match = re.match(r"Step (\d+) - ([^:\n]+):", fragment)
            if not match:
                # all-at-once deliberately preserves the paper's unnumbered rendering
                actor = fragment.split(":", 1)[0].strip()
                step = "0"
            else:
                step, actor = match.groups()
            answer = (
                "Agent Name: "
                f"{actor}"
                "\nStep Number: "
                f"{step}"
                "\nReason for Mistake: Offline simulated "
                "decision."
            )
        return ModelResponse(
            answer,
            {
                "model": "offline-mock",
                "choices": [{"finish_reason": "stop", "message": {"content": answer}}],
            },
            {},
            0.0,
            "offline-mock",
        )


class ScriptedModel:
    """Deterministic offline responses for experiments with known protocol outcomes."""

    def __init__(self, responses):
        """Store the deterministic response sequence used for offline execution."""
        self.responses, self.index = tuple(responses), 0

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {"transport": "scripted-v1", "responses": self.responses}

    def redact(self, value):
        """Return the value unchanged because scripted responses use no credentials."""
        return value

    def complete(self, messages, **parameters):
        """Execute a model request and return its response and usage metadata."""
        if self.index >= len(self.responses):
            raise ModelError("Scripted responses exhausted")
        value = self.responses[self.index]
        self.index += 1
        return ModelResponse(value, {"text": value}, {}, 0.0, "scripted")
