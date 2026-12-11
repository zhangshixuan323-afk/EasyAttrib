"""Separate confidence votes: A.7 core rules + documented I4 adaptations."""

import json
import math
import re
from collections import defaultdict
from typing import Any

from .normalization import normalize_agent_name


def parse_analysis(raw, phase, eligible):
    """Decode an analyst response and validate its eligible attribution targets."""
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    text = re.sub(r"^<json>\s*|\s*</json>$", "", text)
    data = json.loads(text)
    conclusion = data["primary_conclusion"]
    kind = conclusion.get("type")
    if kind not in {"single_agent", "multi_agent"}:
        raise ValueError("primary_conclusion.type must be single_agent or multi_agent")
    conf = conclusion.get("confidence")
    if (
        isinstance(conf, bool)
        or not isinstance(conf, (float, int))
        or not math.isfinite(conf)
        or not 0 <= conf <= 1
    ):
        raise ValueError("confidence must be finite and within [0,1]")
    if phase == "agent":
        names = {normalize_agent_name(n): n for n in eligible.values()}
        attribution = conclusion.get("attribution")
        if not isinstance(attribution, list) or not attribution:
            raise ValueError("agent attribution must be a nonempty list")
        matched = []
        for name in attribution:
            if not isinstance(name, str) or normalize_agent_name(name) not in names:
                raise ValueError("attribution contains an unknown agent")
            name = names[normalize_agent_name(name)]
            if name not in matched:
                matched.append(name)
        if kind == "single_agent" and len(matched) != 1:
            raise ValueError("single_agent needs exactly one attribution")
        conclusion["attribution"] = matched
    else:
        step = conclusion.get("mistake_step")
        if type(step) is not int or step not in eligible:
            raise ValueError("mistake_step must be an attributable original step ID")
    return data


def aggregate_phase(analyses, phase, threshold=0.3):
    """Aggregate confidence-weighted votes for one attribution phase."""
    groups = defaultdict(list)
    for analysis in analyses:
        c = analysis["primary_conclusion"]
        if c["confidence"] >= threshold:
            groups[c["type"]].append(c)
    if not groups:
        return {
            "ok": False,
            "error": "No valid conclusions above confidence threshold",
            "phase": phase,
        }
    type_votes = {kind: sum(c["confidence"] for c in cs) for kind, cs in groups.items()}
    kind = max(
        type_votes, key=lambda item: type_votes[item]
    )  # A.7 preserves insertion order on ties.
    chosen = groups[kind]
    scores: defaultdict[Any, float] = defaultdict(float)
    display: dict[Any, Any] = {}
    for c in chosen:
        candidates = c["attribution"] if phase == "agent" else [c["mistake_step"]]
        for candidate in candidates:
            key = normalize_agent_name(candidate) if phase == "agent" else candidate
            scores[key] += c["confidence"]
            display.setdefault(key, candidate)
    ranked = sorted(scores, key=lambda item: scores[item], reverse=True)
    selected = (
        [display[k] for k in ranked if scores[k] >= threshold]
        if phase == "agent" and kind == "multi_agent"
        else [display[ranked[0]]]
    )
    confidences = [c["confidence"] for cs in groups.values() for c in cs]
    spread = max(confidences) - min(confidences)
    # A.7 checks >2 conclusion types despite a two-type schema. Preserve it,
    # and expose meaningful conflict flags separately instead of silently fixing.
    return {
        "ok": True,
        "phase": phase,
        "type": kind,
        "selected": selected,
        "top_prediction": display[ranked[0]],
        "scores": dict(scores),
        "type_votes": type_votes,
        "confidence": sum(c["confidence"] for c in chosen) / len(chosen),
        "reasoning": max(chosen, key=lambda c: c["confidence"]).get("reasoning", ""),
        "confidence_spread": spread,
        "appendix_requires_review": len(groups) > 2 or spread > 0.5,
        "conclusion_type_disagreement": len(groups) > 1,
        "valid_analyses": len(analyses),
        "accepted_votes": sum(map(len, groups.values())),
    }


def combine(agent, step, eligible):
    """Combine agent and step consensus into one attribution decision."""
    if not agent["ok"] or not step["ok"]:
        return {
            "ok": False,
            "error": "At least one attribution phase has no consensus",
            "agent": agent,
            "step": step,
        }
    actor = eligible[step["top_prediction"]]
    consistent = normalize_agent_name(actor) in {
        normalize_agent_name(n) for n in agent["selected"]
    }
    return {
        "ok": True,
        "predicted_agent": agent["top_prediction"],
        "predicted_agents": agent["selected"],
        "predicted_step": step["top_prediction"],
        "reasoning": agent["reasoning"] + "\n" + step["reasoning"],
        "agent": agent,
        "step": step,
        "acting_agent_at_predicted_step": actor,
        "agent_step_consistent": consistent,
        "requires_review": (
            not consistent
            or agent["type"] != step["type"]
            or agent["appendix_requires_review"]
            or step["appendix_requires_review"]
            or agent["conclusion_type_disagreement"]
            or step["conclusion_type_disagreement"]
        ),
    }
