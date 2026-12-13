"""FALAT full-trajectory failure attribution baseline.

This module implements the four-stage procedure described in
"FALAT: Tracing Failures in LLM Agent Trajectories via Dependency-Guided
Search" for the Who&When-style data loaded by this repository.

Important data boundary:
    Prompt construction never reads gold attribution labels. It only uses the
    task question, observed trajectory, system prompts, agent roster, and the
    observed wrong final answer. Gold fields are intended to be consumed by
    runners/metrics only.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from types import SimpleNamespace as DataSample
from types import SimpleNamespace as Message
from typing import Any

from easyattrib.models import ParseError


class NoCandidates(Exception):
    """Raised when no eligible candidate steps remain for attribution."""

    pass


TRANSITION_LABELS = {
    "follow_up",
    "redundancy",
    "no_influence",
    "error_shift",
    "correction",
    "dead_end",
}
CONFIDENCE_MAP = {"low": 0.35, "moderate": 0.6, "medium": 0.6, "high": 0.85}


@dataclass
class FalatCandidate:
    """A candidate decisive step produced by FALAT search stages."""

    step: int
    agent: str
    reasoning: str = ""
    rank: int | None = None
    confidence: float | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize this candidate to a plain dictionary."""
        return {
            "step": self.step,
            "agent": self.agent,
            "reasoning": self.reasoning,
            "rank": self.rank,
            "confidence": self.confidence,
            "raw": self.raw,
        }


@dataclass
class FalatResult:
    """Result returned by the FALAT baseline for one sample."""

    sample_id: str
    source: str
    predicted_agent: str
    predicted_step: int | None
    reasoning: str
    confidence: float | None
    failure_mode: str
    description: str
    raw_response: str
    total_steps: int
    total_llm_calls: int
    artifact: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """Serialize this attribution result to a plain dictionary."""
        return {
            "sample_id": self.sample_id,
            "source": self.source,
            "predicted_agent": self.predicted_agent,
            "predicted_step": self.predicted_step,
            "reasoning": self.reasoning,
            "confidence": self.confidence,
            "failure_mode": self.failure_mode,
            "description": self.description,
            "raw_response": self.raw_response,
            "total_steps": self.total_steps,
            "total_llm_calls": self.total_llm_calls,
        }


def _norm_ws(text: str | None) -> str:
    return re.sub("\\s+", " ", text or "").strip()


def _step_agent(msg: Message) -> str:
    return msg.get_agent_name() or msg.role or "unknown"


def _agent_list(sample: DataSample) -> list[str]:
    agents = sorted(a for a in sample.get_agents() if a)
    if not agents:
        agents = ["unknown"]
    return agents


def _match_agent(name: str | None, available: Sequence[str]) -> str:
    return str(name or "").strip()


def _safe_int(value: Any) -> int | None:
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value.strip()):
        return int(value)
    return None


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, str):
        mapped = CONFIDENCE_MAP.get(value.strip().lower())
        if mapped is not None:
            return mapped
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, min(1.0, num))


def _first_present(mapping: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """Extract the first valid JSON object from a model response."""
    if not text:
        return None
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        pass
    start_positions = [m.start() for m in re.finditer("\\{", text)]
    for start in start_positions:
        depth = 0
        in_str = False
        escape = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if in_str:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    snippet = text[start : idx + 1]
                    try:
                        data = json.loads(snippet)
                    except json.JSONDecodeError:
                        break
                    return data if isinstance(data, dict) else None
    return None


def _extract_step_numbers(text: str, total_steps: int) -> list[int]:
    nums = []
    for match in re.finditer("\\b[Ss]tep\\s*#?\\s*(\\d+)\\b", text or ""):
        step = _safe_int(match.group(1))
        if step is not None and 0 <= step < total_steps and (step not in nums):
            nums.append(step)
    plural_re = re.compile("\\b[Ss]teps?\\s+((?:\\d+\\s*(?:,|and)?\\s*){1,8})")
    for match in plural_re.finditer(text or ""):
        for raw_num in re.findall("\\d+", match.group(1)):
            step = _safe_int(raw_num)
            if step is not None and 0 <= step < total_steps and (step not in nums):
                nums.append(step)
    return nums


def _canonical_heading(text: str) -> str:
    canon = re.sub("[^a-z0-9]+", "_", (text or "").strip().lower())
    return re.sub("_+", "_", canon).strip("_")


def _section(text: str, marker: str) -> str:
    """Extract a named section from paper markers or markdown headings."""
    raw = text or ""
    target = _canonical_heading(marker)
    wanted = {target, target.replace("_", "")}
    known = {
        "high_level",
        "mid_level",
        "low_level",
        "typed_dependencies",
        "candidate_pruning_summary",
        "value_flow",
    }
    heading_re = re.compile(
        "(?m)^\\s*(?:#{1,6}\\s*|={3,}\\s*)([A-Za-z][A-Za-z0-9 _-]*?)\\s*(?:={3,}\\s*)?$"
    )
    matches = []
    for match in heading_re.finditer(raw):
        canon = _canonical_heading(match.group(1))
        if canon in known or canon in wanted:
            matches.append((match.start(), match.end(), canon))
    for idx, (_start, end, canon) in enumerate(matches):
        if canon in wanted or canon.replace("_", "") in wanted:
            next_start = len(raw)
            for later_start, _later_end, later_canon in matches[idx + 1 :]:
                if later_canon in known:
                    next_start = later_start
                    break
            return raw[end:next_start].strip()
    return ""


def _parse_step_entries(section_text: str, total_steps: int) -> list[dict[str, Any]]:
    raw = section_text or ""
    entry_re = re.compile("(?m)^\\s*#{1,6}\\s*Step\\s+(\\d+)(?:\\s*\\(([^)]*)\\))?.*$")
    matches = list(entry_re.finditer(raw))
    entries: list[dict[str, Any]] = []
    for idx, match in enumerate(matches):
        step = _safe_int(match.group(1))
        if step is None or not 0 <= step < total_steps:
            continue
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw)
        entries.append(
            {
                "step": step,
                "agent": (match.group(2) or "").strip(),
                "text": raw[match.end() : end].strip(),
            }
        )
    return entries


def parse_hierarchical_response(
    response: str, total_steps: int, step_to_agent: dict[int, str] | None = None
) -> dict[str, Any]:
    """Parse hierarchical high/mid/low-level window summaries and candidate steps."""
    high = _section(response, "HIGH_LEVEL")
    mid = _section(response, "MID_LEVEL")
    low = _section(response, "LOW_LEVEL")
    step_to_agent = step_to_agent or {}
    mid_entries = _parse_step_entries(mid, total_steps)
    low_entries = _parse_step_entries(low, total_steps)
    for entry in [*mid_entries, *low_entries]:
        if not entry["agent"]:
            entry["agent"] = step_to_agent.get(entry["step"], "")
    candidate_steps: list[int] = []
    for entry in [*mid_entries, *low_entries]:
        if entry["step"] not in candidate_steps:
            candidate_steps.append(entry["step"])
    return {
        "high_level": high,
        "mid_level": mid,
        "low_level": low,
        "mid_steps": mid_entries,
        "low_steps": low_entries,
        "candidate_steps": candidate_steps,
    }


def parse_dependency_edges(response: str, total_steps: int) -> list[dict[str, Any]]:
    """Extract directed dependency edges and transition labels between valid steps."""
    raw = response or ""
    pair_re = re.compile(
        "(?:#{1,6}\\s*)?Step\\s+(\\d+)\\s*(?:->|→)\\s*Step\\s+(\\d+)(?:\\s*[:\\-]\\s*([A-Za-z_]+))?",
        re.IGNORECASE,
    )
    matches = list(pair_re.finditer(raw))
    edges: list[dict[str, Any]] = []
    seen = set()
    for idx, match in enumerate(matches):
        src = _safe_int(match.group(1))
        dst = _safe_int(match.group(2))
        if (
            src is None
            or dst is None
            or (not (0 <= src < total_steps and 0 <= dst < total_steps))
        ):
            continue
        block_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw)
        section_match = re.search(
            "(?m)^\\s*#{1,6}\\s*(Candidate[- ]Pruning Summary|Value Flow)\\b",
            raw[match.end() : block_end],
            re.IGNORECASE,
        )
        if section_match:
            block_end = match.end() + section_match.start()
        block = raw[match.end() : block_end]
        label = (match.group(3) or "").strip().lower()
        type_match = re.search(
            "(?:Type|Label)\\s*:\\s*([A-Za-z_]+)", block, re.IGNORECASE
        )
        if type_match:
            label = type_match.group(1).strip().lower()
        if label not in TRANSITION_LABELS:
            label_search = re.search(
                "\\b(follow_up|redundancy|no_influence|error_shift|correction|dead_end)\\b",
                block,
                re.IGNORECASE,
            )
            label = label_search.group(1).lower() if label_search else "unknown"
        rel_match = re.search(
            "Relationship\\s*:\\s*(.*?)(?:\\n\\s*(?:###|- Type:)|\\Z)",
            block,
            re.IGNORECASE | re.DOTALL,
        )
        relationship = _norm_ws(rel_match.group(1)) if rel_match else _norm_ws(block)
        key = (src, dst, label)
        if key in seen:
            continue
        seen.add(key)
        edges.append(
            {"src": src, "dst": dst, "type": label, "relationship": relationship}
        )
    return edges


def _split_pruning_summary(response: str) -> tuple[str, str]:
    summary = _section(response, "Candidate-Pruning Summary") or (response or "")
    pruned_match = re.search("Pruned Candidates?\\s*:?", summary, re.IGNORECASE)
    if not pruned_match:
        return (summary, "")
    retained_text = summary[: pruned_match.start()]
    pruned_text = summary[pruned_match.end() :]
    value_flow_match = re.search(
        "(?m)^\\s*#{1,6}\\s*Value Flow\\b", pruned_text, re.IGNORECASE
    )
    if value_flow_match:
        pruned_text = pruned_text[: value_flow_match.start()]
    return (retained_text, pruned_text)


def _extract_candidate_bullet_steps(text: str, total_steps: int) -> list[int]:
    steps: list[int] = []
    line_re = re.compile(
        "^\\s*(?:[-*]\\s*)?(?:\\*\\*)?\\s*Steps?\\s+((?:\\d+\\s*(?:,|and)?\\s*){1,12})(?:\\*\\*)?\\s*:",
        re.IGNORECASE,
    )
    for line in (text or "").splitlines():
        match = line_re.search(line)
        if not match:
            continue
        for raw_num in re.findall("\\d+", match.group(1)):
            step = _safe_int(raw_num)
            if step is not None and 0 <= step < total_steps and (step not in steps):
                steps.append(step)
    return steps


def parse_candidate_pruning(
    response: str,
    candidate_steps: Sequence[int],
    total_steps: int,
) -> dict[str, Any]:
    """Parse retained and pruned candidate steps from a pruning summary response."""
    candidate_set = set(candidate_steps)
    retained_text, pruned_text = _split_pruning_summary(response)
    retained = [
        s
        for s in _extract_candidate_bullet_steps(retained_text, total_steps)
        if s in candidate_set
    ]
    pruned = [
        s
        for s in _extract_candidate_bullet_steps(pruned_text, total_steps)
        if s in candidate_set and s not in retained
    ]
    fallback = not retained and (not pruned)
    if not retained:
        retained = [s for s in candidate_steps if s not in pruned]
    return {
        "retained_candidates": retained,
        "pruned_candidates": pruned,
        "c_prime": retained,
        "method": "unparsed_keep_candidates" if fallback else "parsed_summary",
    }


def _infer_answer_type(question: str) -> str:
    q = (question or "").lower()
    if any(x in q for x in ("how many", "number of", "count")):
        return "number/count"
    if q.startswith("where") or "where can" in q:
        return "place/location/name"
    if q.startswith("who") or " which person" in q:
        return "person/entity"
    if q.startswith("when") or "date" in q or "time" in q:
        return "date/time"
    if q.startswith("which") or q.startswith("what"):
        return "entity or short answer"
    return "task-specific final answer"


def _wrong_final_answer(sample: DataSample) -> str:
    if sample.outcome:
        return sample.outcome
    for msg in reversed(sample.history):
        if (msg.content or "").strip():
            return msg.content
    return ""


def _format_agents_block(sample: DataSample) -> str:
    agents = _agent_list(sample)
    lines = []
    prompts = sample.system_prompts or {}
    for agent in agents:
        sys_prompt = prompts.get(agent) or prompts.get(agent.strip())
        if sys_prompt:
            lines.append(f"- {agent}: system prompt: {sys_prompt}")
        else:
            lines.append(f"- {agent}: role inferred from trajectory messages")
    return "\n".join(lines)


def _format_step_index(sample: DataSample) -> str:
    return "\n".join(
        f"Step {i}: {_step_agent(msg)} role={msg.role}"
        for i, msg in enumerate(sample.history)
    )


def _format_steps(
    sample: DataSample,
    start: int,
    end: int,
    candidate_steps: Iterable[int] | None = None,
) -> str:
    candidate_set = set(candidate_steps or [])
    chunks = []
    for idx in range(start, end + 1):
        msg = sample.history[idx]
        agent = _step_agent(msg)
        marker = " [CANDIDATE]" if idx in candidate_set else ""
        chunks.append(
            f"### Step {idx} ({agent}){marker}\nRole: {msg.role}\nContent:\n{msg.content}"  # noqa: E501
        )
    return "\n\n".join(chunks)


def _raw_evidence_entries(
    sample: DataSample, start: int, end: int
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for idx in range(max(0, start), min(sample.total_steps - 1, end) + 1):
        msg = sample.history[idx]
        entries.append(
            {
                "step": idx,
                "agent": _step_agent(msg),
                "role": msg.role,
                "content": msg.content,
            }
        )
    return entries


def parse_high_confidence_candidates(
    response: str,
    available_agents: Sequence[str],
    step_to_agent: dict[int, str],
    total_steps: int,
    top_k: int,
) -> tuple[list[FalatCandidate], str | None]:
    """Parse and deduplicate up to top_k ranked high-confidence candidates from JSON."""
    data = _extract_json_object(response)
    if data is None:
        return ([], "no JSON object found")
    raw_items: Any = (
        data.get("candidates")
        or data.get("high_confidence_candidates")
        or data.get("ranked_candidates")
        or data.get("steps")
    )
    if raw_items is None and any(
        k in data for k in ("step", "predicted_step", "decisive_step")
    ):
        raw_items = [data]
    if isinstance(raw_items, dict):
        raw_items = list(raw_items.values())
    if not isinstance(raw_items, list):
        return ([], "JSON did not contain a candidate list")
    parsed: list[FalatCandidate] = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        step = _safe_int(
            _first_present(
                item, "step", "predicted_step", "decisive_step", "error_step"
            )
        )
        if step is None or not 0 <= step < total_steps:
            continue
        agent = _match_agent(
            item.get("agent")
            or item.get("predicted_agent")
            or item.get("decisive_agent")
            or step_to_agent.get(step),
            available_agents,
        )
        if not agent:
            agent = step_to_agent.get(step, "")
        parsed.append(
            FalatCandidate(
                step=step,
                agent=agent,
                reasoning=str(item.get("reasoning") or item.get("reason") or ""),
                rank=_safe_int(_first_present(item, "rank", "likelihood_rank"))
                or idx + 1,
                confidence=_safe_float(item.get("confidence") or item.get("score")),
                raw=item,
            )
        )
    parsed.sort(key=lambda c: (c.rank if c.rank is not None else 9999, c.step))
    deduped: list[FalatCandidate] = []
    for cand in parsed:
        if cand.step not in {x.step for x in deduped}:
            deduped.append(cand)
        if len(deduped) >= top_k:
            break
    return (deduped, None if deduped else "no valid candidates in JSON")


def parse_verification_selection(
    response: str,
    available_agents: Sequence[str],
    step_to_agent: dict[int, str],
    total_steps: int,
) -> tuple[dict[str, Any] | None, str | None]:
    """Parse the verified decisive candidate and reasoning from a JSON response."""
    data = _extract_json_object(response)
    if data is None:
        return (None, "no JSON object found")
    selected = (
        data.get("selected_candidate")
        or data.get("selected")
        or data.get("decisive_error")
        or data.get("final_verdict")
        or data
    )
    if not isinstance(selected, dict):
        return (None, "selected candidate is not an object")
    step = _safe_int(
        _first_present(
            selected, "step", "predicted_step", "decisive_step", "error_step"
        )
    )
    if step is None or not 0 <= step < total_steps:
        return (None, f"bad selected step: {step!r}")
    explicit_agent = _match_agent(
        selected.get("agent")
        or selected.get("predicted_agent")
        or selected.get("decisive_agent")
        or selected.get("error_agent"),
        available_agents,
    )
    reasoning = str(selected.get("reasoning") or selected.get("reason") or "").strip()
    description = str(
        selected.get("description") or selected.get("summary") or ""
    ).strip()
    missing_fields = []
    if explicit_agent not in available_agents:
        missing_fields.append("agent")
    if not reasoning and not description:
        missing_fields.append("reasoning")
    if missing_fields:
        return (
            None,
            "verification response missing required fields: "
            + ", ".join(missing_fields),
        )
    agent = explicit_agent or step_to_agent.get(step, "")
    verified_candidates = []
    raw_verified = data.get("verified_candidates") or data.get("candidates") or []
    if isinstance(raw_verified, list):
        for item in raw_verified:
            if not isinstance(item, dict):
                continue
            item_step = _safe_int(
                _first_present(
                    item, "step", "predicted_step", "decisive_step", "error_step"
                )
            )
            if item_step is None or not 0 <= item_step < total_steps:
                continue
            criteria = item.get("criteria") or item.get("verification") or {}
            if not isinstance(criteria, dict):
                criteria = {}
            verified_candidates.append(
                {
                    "step": item_step,
                    "agent": _match_agent(
                        item.get("agent")
                        or item.get("predicted_agent")
                        or step_to_agent.get(item_step),
                        available_agents,
                    )
                    or step_to_agent.get(item_step, ""),
                    "error_independence": criteria.get("error_independence"),
                    "counterfactual_sufficiency": criteria.get(
                        "counterfactual_sufficiency"
                    ),
                    "temporal_precedence": criteria.get("temporal_precedence"),
                    "passes_all": criteria.get("passes_all")
                    if "passes_all" in criteria
                    else item.get("passes_all"),
                    "failure_mode": str(item.get("failure_mode") or "other"),
                    "description": str(item.get("description") or ""),
                    "confidence": _safe_float(item.get("confidence")),
                    "reasoning": str(item.get("reasoning") or item.get("reason") or ""),
                    "raw": item,
                }
            )
    protocol_fields = {
        "error_independence": selected.get("error_independence"),
        "counterfactual_sufficiency": selected.get("counterfactual_sufficiency"),
        "temporal_precedence": selected.get("temporal_precedence"),
    }
    has_verification_criteria = False
    for evidence in [protocol_fields, *verified_candidates]:
        criteria_values = [evidence.get(key) for key in protocol_fields]
        if any(v is not None and type(v) is not bool for v in criteria_values):
            return None, "verification criteria must be booleans"
        if evidence.get("step", step) == step and all(
            type(v) is bool for v in criteria_values
        ):
            has_verification_criteria = True
    return (
        {
            "step": step,
            "agent": agent,
            "failure_mode": str(
                selected.get("failure_mode") or selected.get("mode") or "other"
            ),
            "description": description,
            "confidence": _safe_float(selected.get("confidence")),
            "reasoning": reasoning or description,
            "verification_protocol": protocol_fields,
            "has_verification_criteria": has_verification_criteria,
            "verified_candidates": verified_candidates,
            "raw": data,
        },
        None,
    )


def parse_local_research_verdict(
    response: str,
    available_agents: Sequence[str],
    step_to_agent: dict[int, str],
    total_steps: int,
) -> tuple[dict[str, Any] | None, str | None]:
    """Parse the decisive step, agent, and verdict metadata from local research."""
    data = _extract_json_object(response)
    if data is None:
        return (None, "no JSON object found")
    verdict = data.get("final_verdict") or data.get("verdict") or data
    if not isinstance(verdict, dict):
        return (None, "final verdict is not an object")
    step = _safe_int(
        _first_present(verdict, "decisive_step", "step", "predicted_step", "error_step")
    )
    if step is None or not 0 <= step < total_steps:
        return (None, f"bad decisive step: {step!r}")
    explicit_agent = _match_agent(
        verdict.get("decisive_agent")
        or verdict.get("agent")
        or verdict.get("predicted_agent")
        or verdict.get("error_agent"),
        available_agents,
    )
    reasoning = str(verdict.get("reasoning") or verdict.get("reason") or "").strip()
    description = str(verdict.get("description") or "").strip()
    missing_fields = []
    if explicit_agent not in available_agents:
        missing_fields.append("agent")
    if not reasoning and not description:
        missing_fields.append("reasoning")
    if missing_fields:
        return (
            None,
            "local research verdict missing required fields: "
            + ", ".join(missing_fields),
        )
    agent = explicit_agent or step_to_agent.get(step, "")
    counterfactual_tests = data.get("counterfactual_tests", [])
    if not isinstance(counterfactual_tests, list):
        return None, "counterfactual_tests must be a list"
    tested_steps = set()
    for test in counterfactual_tests:
        if not isinstance(test, dict):
            return None, "counterfactual test must be an object"
        tested_step = _safe_int(test.get("step"))
        if tested_step is None or not 0 <= tested_step < total_steps:
            return None, "counterfactual test must reference a valid step"
        reason = test.get("reasoning")
        if (
            type(test.get("passes")) is not bool
            or not isinstance(reason, str)
            or not reason.strip()
        ):
            return (
                None,
                "counterfactual test needs a boolean passes and nonempty reasoning",
            )
        tested_steps.add(tested_step)
    return (
        {
            "step": step,
            "agent": agent,
            "failure_mode": str(verdict.get("failure_mode") or "other"),
            "description": description,
            "confidence": _safe_float(verdict.get("confidence")),
            "reasoning": reasoning or description,
            "decision": str(verdict.get("decision") or ""),
            "local_candidates": data.get("candidates")
            if isinstance(data.get("candidates"), list)
            else [],
            "counterfactual_tests": counterfactual_tests,
            "has_counterfactual_tests": step in tested_steps,
            "ranked_steps": data.get("ranked_steps")
            if isinstance(data.get("ranked_steps"), list)
            else [],
            "raw": data,
        },
        None,
    )


class FalatBaseline:
    """Dependency-guided FALAT attribution over a complete failed trajectory."""

    def __init__(
        self,
        model: Any,
        window_size: int = 40,
        top_k: int = 3,
        parse_retries: int = 2,
    ):
        """Initialize the FALAT baseline engine with window, top-k, and retry limits."""
        self.model = model
        self.window_size = window_size
        self.top_k = top_k
        self.parse_retries = parse_retries
        self._calls = 0
        self.render_prompt: Callable[..., str] = self._missing_render_prompt
        self.eligible: set[int] = set()

    @staticmethod
    def _missing_render_prompt(slot: str, **values: Any) -> str:
        raise RuntimeError(f"Prompt renderer not configured for slot {slot}")

    def predict(self, sample: DataSample) -> FalatResult:
        """Run the four-stage FALAT pipeline and return the final attribution result."""
        self._calls = 0
        artifact = self._run_pipeline(sample)
        final = artifact["final_prediction"]
        return FalatResult(
            sample_id=sample.id,
            source=sample.source,
            predicted_agent=final.get("agent") or "",
            predicted_step=final.get("step"),
            reasoning=final.get("reasoning") or "",
            confidence=final.get("confidence"),
            failure_mode=final.get("failure_mode") or "other",
            description=final.get("description") or "",
            raw_response=artifact.get("local_research", {}).get("raw_response")
            or artifact.get("candidate_verification", {}).get("raw_response")
            or "",
            total_steps=sample.total_steps,
            total_llm_calls=self._calls,
            artifact=artifact,
        )

    def _context(self, sample: DataSample) -> dict[str, Any]:
        return {
            "question": sample.question + "\n" + sample.framing,
            "answer_type": _infer_answer_type(sample.question),
            "constraints": "Use only constraints stated in the question and agent role prompts.",  # noqa: E501
            "agents_block": _format_agents_block(sample),
            "final_answer": _wrong_final_answer(sample),
            "step_index": _format_step_index(sample),
            "num_steps": sample.total_steps,
            "total_steps": sample.total_steps,
            "available_agents": _agent_list(sample),
            "step_to_agent": {i: _step_agent(m) for i, m in enumerate(sample.history)},
        }

    @staticmethod
    def _prior_independence_audit() -> dict[str, Any]:
        return {
            "allowed_inputs": [
                "question",
                "answer_type",
                "constraints",
                "agent_roster",
                "system_prompts",
                "wrong_final_answer",
            ],
            "intermediate_trajectory_used": False,
            "excluded_inputs": [
                "step_index",
                "trajectory_messages",
                "mistake_agent",
                "mistake_step",
                "mistake_reason",
                "ground_truth_answer",
            ],
        }

    def _run_pipeline(self, sample: DataSample) -> dict[str, Any]:
        context = self._context(sample)
        artifact: dict[str, Any] = {
            "sample_id": sample.id,
            "source": sample.source,
            "total_steps": sample.total_steps,
            "window_size": self.window_size,
            "top_k": self.top_k,
            "stages": [
                "external_prior",
                "hierarchical_representation",
                "typed_dependencies",
                "high_confidence_selection",
                "candidate_verification",
                "local_research",
            ],
        }
        prior_prompt = self._build_external_prior_prompt(context)
        prior = self._call_text(prior_prompt)
        artifact["external_prior"] = {
            "raw_response": prior,
            "independence_audit": self._prior_independence_audit(),
            "prompt_chars": len(prior_prompt),
        }
        hierarchy_windows = []
        for window_index, (start, end) in enumerate(self._windows(sample)):
            steps_block = _format_steps(sample, start, end)
            hierarchy_prompt = self._build_hierarchy_prompt(
                context,
                context_analysis=prior,
                steps_block=steps_block,
                step_index=context["step_index"],
            )
            response = self._call_text(hierarchy_prompt)
            parsed_hierarchy = parse_hierarchical_response(
                response, sample.total_steps, context["step_to_agent"]
            )
            hierarchy_windows.append(
                {
                    "window_index": window_index,
                    "start_step": start,
                    "end_step": end,
                    "raw_response": response,
                    "m_lo_raw_evidence": _raw_evidence_entries(sample, start, end),
                    **parsed_hierarchy,
                    "prompt_chars": len(hierarchy_prompt),
                }
            )
        artifact["hierarchical_representation"] = hierarchy_windows
        high_level, mid_level, low_level = self._combine_hierarchy(hierarchy_windows)
        candidates = self._derive_candidates(sample, hierarchy_windows)
        artifact["initial_candidates"] = candidates
        dependency_prompt = self._build_dependency_prompt(
            high_level=high_level,
            mid_level=mid_level,
            low_level=low_level,
            candidate_steps=candidates,
            step_index=_format_step_index(sample),
            num_steps=sample.total_steps,
        )
        dependencies = self._call_text(dependency_prompt)
        llm_dependency_edges = parse_dependency_edges(dependencies, sample.total_steps)
        dependency_edges = llm_dependency_edges
        pruning = parse_candidate_pruning(dependencies, candidates, sample.total_steps)
        refined_candidates = pruning["c_prime"]
        if not refined_candidates:
            raise NoCandidates("All candidates pruned")
        artifact["typed_dependencies"] = {
            "raw_response": dependencies,
            "candidate_steps": candidates,
            "llm_edges": llm_dependency_edges,
            "edges": dependency_edges,
            "pruning": pruning,
            "pruned_candidates": pruning["pruned_candidates"],
            "c_prime": refined_candidates,
            "transition_labels": sorted(TRANSITION_LABELS),
            "prompt_chars": len(dependency_prompt),
        }
        high_conf_prompt = self._build_high_confidence_prompt(
            context=context,
            high_level=high_level,
            mid_level=mid_level,
            candidate_steps=refined_candidates,
            transitions_section=dependencies,
        )
        high_candidates, high_raw, high_error = self._call_high_confidence(
            high_conf_prompt,
            context["available_agents"],
            context["step_to_agent"],
            sample.total_steps,
        )
        if refined_candidates:
            allowed = set(refined_candidates)
            high_candidates = [cand for cand in high_candidates if cand.step in allowed]
        if not high_candidates:
            high_error = high_error or "No candidates in retained set"
            high_candidates = [
                FalatCandidate(
                    step=step,
                    agent=context["step_to_agent"].get(step, ""),
                    reasoning="Fallback from initial FALAT candidate set after high-confidence parsing failed.",  # noqa: E501
                    rank=idx + 1,
                )
                for idx, step in enumerate(
                    refined_candidates[: self.top_k] or candidates[: self.top_k]
                )
            ]
        artifact["high_confidence_selection"] = {
            "raw_response": high_raw,
            "parse_error": high_error,
            "candidates": [c.to_dict() for c in high_candidates],
            "prompt_chars": len(high_conf_prompt),
        }
        verification_contexts = self._verification_contexts(
            sample, high_candidates, dependency_edges, hierarchy_windows
        )
        verification_prompt = self._build_verification_prompt(
            context=context,
            candidates=high_candidates,
            verification_contexts=verification_contexts,
            dependencies=dependencies,
        )
        verification, verification_raw, verification_error = self._call_verification(
            verification_prompt,
            context["available_agents"],
            context["step_to_agent"],
            sample.total_steps,
        )
        if verification is None:
            first = high_candidates[0]
            verification = {
                "step": first.step,
                "agent": first.agent,
                "failure_mode": "other",
                "description": first.reasoning,
                "confidence": first.confidence,
                "reasoning": "Fallback to top high-confidence candidate after verification parsing failed.",  # noqa: E501
                "raw": {},
            }
        if verification["step"] not in {c.step for c in high_candidates}:
            verification_error = "Selection outside candidate set"
            first = high_candidates[0]
            verification = {
                "step": first.step,
                "agent": first.agent,
                "reasoning": first.reasoning,
                "confidence": first.confidence,
            }
        artifact["candidate_verification"] = {
            "raw_response": verification_raw,
            "parse_error": verification_error,
            "verification_contexts": verification_contexts,
            "selected": verification,
            "prompt_chars": len(verification_prompt),
        }
        local_steps = self._bounded_local_candidate_steps(
            sample, verification["step"], radius=2
        )
        local_prompt = self._build_local_research_prompt(
            context=context,
            predicted=verification,
            candidates_block=self._candidate_block_for_steps(
                sample,
                local_steps,
                high_confidence_steps=[c.step for c in high_candidates],
                predicted_step=verification["step"],
            ),
            backward_chain=self._dependency_chain_hint(
                dependencies, verification["step"]
            ),
        )
        local, local_raw, local_error = self._call_local_research(
            local_prompt,
            context["available_agents"],
            context["step_to_agent"],
            sample.total_steps,
        )
        if local is not None and (
            local["step"] not in local_steps or local["step"] not in self.eligible
        ):
            local_error = "Selection outside local neighborhood"
            local = None
        if local is None:
            local = dict(verification)
            local["reasoning"] = (
                local.get("reasoning") or ""
            ) + " Local re-search parsing failed; using candidate verification result."
        artifact["local_research"] = {
            "raw_response": local_raw,
            "parse_error": local_error,
            "selected": local,
            "candidate_steps": local_steps,
            "prompt_chars": len(local_prompt),
        }
        artifact["final_prediction"] = local
        artifact["total_llm_calls"] = self._calls
        artifact["cost_analysis"] = self._prompt_cost_summary(
            artifact, sample.total_steps
        )
        artifact["gold_label_boundary"] = {
            "prompt_construction_inputs": [
                "question",
                "history",
                "system_prompts",
                "agent_roster",
                "wrong_final_answer",
            ],
            "gold_fields_used_for_prompts": [],
        }
        return artifact

    def _call_text(self, prompt: str) -> str:
        self._calls += 1
        return self.model.predict_text(prompt)

    def _call_high_confidence(
        self,
        prompt: str,
        available_agents: Sequence[str],
        step_to_agent: dict[int, str],
        total_steps: int,
    ) -> tuple[list[FalatCandidate], str, str | None]:
        raw = ""
        error = None
        cur = prompt
        for _attempt in range(self.parse_retries + 1):
            raw = self._call_text(cur)
            candidates, error = parse_high_confidence_candidates(
                raw, available_agents, step_to_agent, total_steps, self.top_k
            )
            if candidates:
                return (candidates, raw, None)
            cur = self._retry_prompt(prompt, error)
        return ([], raw, error)

    def _call_verification(
        self,
        prompt: str,
        available_agents: Sequence[str],
        step_to_agent: dict[int, str],
        total_steps: int,
    ) -> tuple[dict[str, Any] | None, str, str | None]:
        raw = ""
        error = None
        cur = prompt
        for _attempt in range(self.parse_retries + 1):
            raw = self._call_text(cur)
            parsed, error = parse_verification_selection(
                raw, available_agents, step_to_agent, total_steps
            )
            if parsed is not None:
                return (parsed, raw, None)
            cur = self._retry_prompt(prompt, error)
        return (None, raw, error)

    def _call_local_research(
        self,
        prompt: str,
        available_agents: Sequence[str],
        step_to_agent: dict[int, str],
        total_steps: int,
    ) -> tuple[dict[str, Any] | None, str, str | None]:
        raw = ""
        error = None
        cur = prompt
        for _attempt in range(self.parse_retries + 1):
            raw = self._call_text(cur)
            parsed, error = parse_local_research_verdict(
                raw, available_agents, step_to_agent, total_steps
            )
            if parsed is not None:
                return (parsed, raw, None)
            cur = self._retry_prompt(prompt, error)
        return (None, raw, error)

    @staticmethod
    def _retry_prompt(prompt: str, error: str | None) -> str:
        return (
            prompt
            + "\n\nThe previous response could not be parsed"
            + (f": {error}" if error else ".")
            + " Output only one valid JSON object using the requested schema."
        )

    def _windows(self, sample: DataSample) -> list[tuple[int, int]]:
        windows = []
        for start in range(0, sample.total_steps, self.window_size):
            end = min(sample.total_steps - 1, start + self.window_size - 1)
            if end >= start:
                windows.append((start, end))
        return windows

    def _combine_hierarchy(self, windows: list[dict[str, Any]]) -> tuple[str, str, str]:

        def combine(key: str) -> str:
            """Concatenate per-window summary sections for a given hierarchy level."""
            parts = []
            for window in windows:
                text = window.get(key) or window.get("raw_response") or ""
                parts.append(
                    f"## Window {window['window_index']} (steps {window['start_step']}-{window['end_step']})\n{text}"  # noqa: E501
                )
            return "\n\n".join(parts)

        return (combine("high_level"), combine("mid_level"), combine("low_level"))

    def _derive_candidates(
        self, sample: DataSample, windows: list[dict[str, Any]]
    ) -> list[int]:
        candidates: list[int] = []
        for window in windows:
            for step in window.get("candidate_steps", []):
                if step not in candidates:
                    candidates.append(step)
            if not window.get("candidate_steps"):
                for key in ("mid_level", "low_level"):
                    for step in _extract_step_numbers(
                        window.get(key, ""), sample.total_steps
                    ):
                        if step not in candidates:
                            candidates.append(step)
        candidates = [i for i in candidates if i in self.eligible]
        if not candidates:
            raise ParseError("Hierarchy identified no candidate failure steps")
        return candidates

    def _bounded_local_candidate_steps(
        self, sample: DataSample, center_step: int, radius: int
    ) -> list[int]:
        start = max(0, center_step - radius)
        end = min(sample.total_steps - 1, center_step + radius)
        return list(range(start, end + 1))

    def _verification_contexts(
        self,
        sample: DataSample,
        candidates: Sequence[FalatCandidate],
        dependency_edges: Sequence[dict[str, Any]],
        hierarchy_windows: Sequence[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        low_entries_by_step: dict[int, list[dict[str, Any]]] = {}
        raw_evidence_by_step: dict[int, dict[str, Any]] = {}
        for window in hierarchy_windows:
            for entry in window.get("low_steps", []):
                step = _safe_int(entry.get("step"))
                if step is not None:
                    low_entries_by_step.setdefault(step, []).append(entry)
            for entry in window.get("m_lo_raw_evidence", []):
                step = _safe_int(entry.get("step"))
                if step is not None:
                    raw_evidence_by_step[step] = entry
        contexts = []
        for cand in candidates:
            raw_window_steps = self._bounded_local_candidate_steps(
                sample, cand.step, radius=1
            )
            linked_evidence = []
            for step in raw_window_steps:
                evidence = raw_evidence_by_step.get(step)
                if evidence is None:
                    msg = sample.history[step]
                    evidence = {
                        "step": step,
                        "agent": _step_agent(msg),
                        "role": msg.role,
                        "content": msg.content,
                    }
                linked_evidence.append(evidence)
            typed_transitions = [
                edge
                for edge in dependency_edges
                if edge.get("src") == cand.step or edge.get("dst") == cand.step
            ]
            contexts.append(
                {
                    "candidate": cand.to_dict(),
                    "raw_window_steps": raw_window_steps,
                    "typed_transitions": typed_transitions,
                    "linked_m_lo_evidence": linked_evidence,
                    "linked_low_level_entries": low_entries_by_step.get(cand.step, []),
                }
            )
        return contexts

    def _candidate_block_for_steps(
        self,
        sample: DataSample,
        steps: Sequence[int],
        high_confidence_steps: Sequence[int],
        predicted_step: int,
    ) -> str:
        high_set = set(high_confidence_steps)
        chunks = []
        for step in steps:
            labels = []
            if step == predicted_step:
                labels.append("PREDICTED")
            if step in high_set:
                labels.append("HIGH_CONFIDENCE")
            block = _format_steps(sample, step, step, {step})
            if labels:
                block = block.replace(
                    "[CANDIDATE]", f"[CANDIDATE {'/'.join(labels)}]", 1
                )
            chunks.append(block)
        return "\n\n".join(chunks)

    @staticmethod
    def _prompt_cost_summary(
        artifact: dict[str, Any], total_steps: int
    ) -> dict[str, Any]:
        by_stage: dict[str, int] = {}
        if "external_prior" in artifact:
            by_stage["external_prior"] = artifact["external_prior"].get(
                "prompt_chars", 0
            )
        hierarchy_chars = sum(
            window.get("prompt_chars", 0)
            for window in artifact.get("hierarchical_representation", [])
        )
        by_stage["hierarchical_representation"] = hierarchy_chars
        for key in (
            "typed_dependencies",
            "high_confidence_selection",
            "candidate_verification",
            "local_research",
        ):
            by_stage[key] = artifact.get(key, {}).get("prompt_chars", 0)
        total_prompt_chars = sum(by_stage.values())
        calls = artifact.get("total_llm_calls", 0)
        return {
            "prompt_chars_by_stage": by_stage,
            "total_prompt_chars": total_prompt_chars,
            "avg_prompt_chars_per_step": total_prompt_chars / total_steps
            if total_steps
            else None,
            "total_llm_calls": calls,
            "llm_calls_per_step": calls / total_steps if total_steps else None,
        }

    @staticmethod
    def _dependency_chain_hint(dependencies: str, step: int) -> str:
        lines = []
        pat = re.compile(
            f"\\b[Ss]tep\\s+(\\d+)\\b.*\\b[Ss]tep\\s+{step}\\b|\\b[Ss]tep\\s+{step}\\b"
        )
        for line in (dependencies or "").splitlines():
            if pat.search(line):
                lines.append(line.strip())
        if not lines:
            return "No deterministic backward chain was parsed; use the typed dependency artifact above."  # noqa: E501
        return "\n".join(lines)

    def _build_external_prior_prompt(self, context: dict[str, Any]) -> str:
        return self.render_prompt(
            "external_prior",
            context_question=context["question"],
            context_answer_type=context["answer_type"],
            context_constraints=context["constraints"],
            context_agents_block=context["agents_block"],
            context_final_answer=context["final_answer"],
        )

    def _build_hierarchy_prompt(
        self,
        context: dict[str, Any],
        context_analysis: str,
        steps_block: str,
        step_index: str,
    ) -> str:
        return self.render_prompt(
            "hierarchy",
            context_analysis=context_analysis,
            context_question=context["question"],
            context_answer_type=context["answer_type"],
            context_constraints=context["constraints"],
            context_agents_block=context["agents_block"],
            context_final_answer=context["final_answer"],
            context_num_steps=context["num_steps"],
            step_index=step_index,
            steps_block=steps_block,
        )

    def _build_dependency_prompt(
        self,
        high_level: str,
        mid_level: str,
        low_level: str,
        candidate_steps: Sequence[int],
        step_index: str,
        num_steps: int,
    ) -> str:
        candidate_line = ", ".join(str(step) for step in candidate_steps)
        return self.render_prompt(
            "dependency",
            trim_text_high_level_9000=high_level,
            trim_text_mid_level_12000=mid_level,
            trim_text_low_level_14000=low_level,
            num_steps=num_steps,
            trim_text_step_index_12000=step_index,
            candidate_line=candidate_line,
        )

    def _build_high_confidence_prompt(
        self,
        context: dict[str, Any],
        high_level: str,
        mid_level: str,
        candidate_steps: Sequence[int],
        transitions_section: str,
    ) -> str:
        candidate_line = ", ".join(str(step) for step in candidate_steps)
        schema = '{"candidates":[{"step":<int>,"agent":"<name>","likelihood_rank":<int>,"reasoning":"<brief reason>","confidence":<float 0.0-1.0>}]}'  # noqa: E501
        return self.render_prompt(
            "high_confidence",
            context_question=context["question"],
            context_answer_type=context["answer_type"],
            context_final_answer=context["final_answer"],
            context_agents_block=context["agents_block"],
            context_step_index=context["step_index"],
            trim_text_high_level_10000=high_level,
            trim_text_mid_level_15000=mid_level,
            trim_text_transitions_section_12000=transitions_section,
            candidate_line=candidate_line,
            schema=schema,
            top_k=self.top_k,
        )

    def _build_verification_prompt(
        self,
        context: dict[str, Any],
        candidates: list[FalatCandidate],
        verification_contexts: Sequence[dict[str, Any]],
        dependencies: str,
    ) -> str:
        candidates_block = "\n".join(
            f"- Step {c.step} by {c.agent}: {c.reasoning or 'candidate from high-confidence search'}"  # noqa: E501
            for c in candidates
        )
        context_blocks = []
        for item in verification_contexts:
            cand = item.get("candidate", {})
            step = cand.get("step")
            agent = cand.get("agent")
            raw_window_steps = ", ".join(
                str(s) for s in item.get("raw_window_steps", [])
            )
            transitions = json.dumps(
                item.get("typed_transitions", []), ensure_ascii=False
            )
            evidence_lines = []
            for evidence in item.get("linked_m_lo_evidence", []):
                evidence_lines.append(
                    f"### Step {evidence.get('step')} ({evidence.get('agent')})\nRole: {evidence.get('role')}\nContent:\n{evidence.get('content') or ''!s}"  # noqa: E501
                )
            low_entries = json.dumps(
                item.get("linked_low_level_entries", []), ensure_ascii=False
            )
            context_blocks.append(
                f"## Candidate Step {step} ({agent})\nRaw window step ids: [{raw_window_steps}]\nTyped transitions involving this candidate:\n{transitions}\nLinked M_lo low-level raw execution evidence:\n{chr(10).join(evidence_lines)}\nParsed low-level evidence entries:\n{low_entries}"  # noqa: E501
            )
        verification_context_block = "\n\n".join(context_blocks)
        schema = (
            '{"selected_candidate":{"step":<int>,"agent":"<name>",'
            '"reasoning":"<explanation>","error_independence":<true|false>,'
            '"counterfactual_sufficiency":<true|false>,'
            '"temporal_precedence":<true|false>}}'
        )
        return self.render_prompt(
            "verification",
            context_question=context["question"],
            context_final_answer=context["final_answer"],
            context_step_index=context["step_index"],
            candidates_block=candidates_block,
            dependencies=dependencies,
            verification_context_block=verification_context_block,
            schema=schema,
        )

    def _build_local_research_prompt(
        self,
        context: dict[str, Any],
        predicted: dict[str, Any],
        candidates_block: str,
        backward_chain: str,
    ) -> str:
        predicted_desc = (
            predicted.get("description") or predicted.get("reasoning") or ""
        )
        schema = '{\n"candidates": [\n{\n"step": <int>,\n"agent": "<name>",\n"for": ["<point>", ...],\n"against": ["<point>", ...],\n"suspicion_score": <float 0.0-1.0>,\n"classification": "<ROOT_CAUSE | SYMPTOM | PROPAGATION | CONTRIBUTING>"\n}\n],\n"counterfactual_tests": [\n{\n"step": <int>,\n"passes": <true | false>,\n"reasoning": "<1 sentence>"\n}\n],\n"ranked_steps": [<int>, <int>, ...],\n"final_verdict": {\n"decision": "<CONFIRM | REVISE>",\n"decisive_step": <int>,\n"decisive_agent": "<name>",\n"failure_mode": "<wrong_query | wrong_logic | wrong_interpretation | wrong_assumption | wrong_calculation | wrong_filter | missed_info | hallucination | other>",\n"description": "<1-2 sentences>",\n"confidence": "<low | moderate | high>",\n"reasoning": "<1-2 sentences on why you confirmed or revised>"\n}\n}'  # noqa: E501
        return self.render_prompt(
            "local_research",
            context_question=context["question"],
            context_final_answer=context["final_answer"],
            context_agents_block=context["agents_block"],
            context_total_steps=context["total_steps"],
            predicted_step=predicted["step"],
            predicted_agent=predicted["agent"],
            predicted_desc=predicted_desc,
            backward_chain=backward_chain,
            candidates_block=candidates_block,
            schema=schema,
        )
