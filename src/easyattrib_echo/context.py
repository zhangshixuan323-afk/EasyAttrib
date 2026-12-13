"""Hierarchical extraction based on arXiv:2510.04886v2, Appendix A.3.

Source: Banerjee, Nair & Borogovac (2025), CC BY 4.0.
Patterns, word limits and first-match/fallback behavior adapted from A.3.
Original-index preservation and terminal recognition are local adapters.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

PATTERNS = {
    "decision": {
        "handoff": [
            "(?:received|got|obtained|from)\\s+([^.!?]*[.!?])",
            "(?:passing|providing|sending|to)\\s+([^.!?]*[.!?])",
            "(?:based on|using)\\s+([^.!?]*[.!?])",
            "(?:will|need to|should)\\s+([^.!?]*(?:next|continue)[^.!?]*[.!?])",
        ],
        "decision_quality": [
            "(?:I (?:conclude|determine|decide|believe|think))\\s+([^.!?]*[.!?])",
            "(?:Therefore|Thus|So|Hence),?\\s+([^.!?]*[.!?])",
            "(?:The (?:answer|solution|result))\\s+(?:is|appears)\\s+([^.!?]*[.!?])",
            "(?:Based on|Given)\\s+([^.!?]*[.!?])",
        ],
        "error_propagation": [
            "(?:error|mistake|wrong|incorrect|failed)\\s+([^.!?]*[.!?])",
            "(?:cannot|unable|couldn't|can't)\\s+([^.!?]*[.!?])",
            "(?:However|But|Unfortunately)\\s+([^.!?]*[.!?])",
        ],
        "general": [
            (
                "(?:I (?:will|should|need to|decided to|conclude "
                "that|believe|think|determine)) ([^.!?]*[.!?])"
            ),
            "(?:Therefore|Thus|So|Hence),? ([^.!?]*[.!?])",
            (
                "(?:The answer|The result|The solution) (?:is|appears to "
                "be|seems to be) ([^.!?]*[.!?])"
            ),
            r"Let me ([^.!?]*[.!?])",
            "(?:My approach|My strategy|My plan) (?:is|will be) ([^.!?]*[.!?])",
        ],
    },
    "summary": {
        "handoff": [
            "(?:received|got|obtained)\\s+([^.!?]*[.!?])",
            "(?:providing|sending)\\s+([^.!?]*[.!?])",
        ],
        "decision_quality": [
            "(?:conclude|determine|decide)\\s+([^.!?]*[.!?])",
            "(?:Therefore|Thus|So),?\\s+([^.!?]*[.!?])",
        ],
        "error_propagation": [
            "(?:error|mistake|failed)\\s+([^.!?]*[.!?])",
            "(?:cannot|unable)\\s+([^.!?]*[.!?])",
        ],
        "general": [
            "(?:In conclusion|To conclude|Therefore|Thus|So|Hence),? ([^.!?]*[.!?])",
            (
                "(?:The (?:answer|result|solution|output)) (?:is|appears to "
                "be|seems to be) ([^.!?]*[.!?])"
            ),
            "(?:I (?:found|determined|concluded|calculated)) ([^.!?]*[.!?])",
        ],
    },
    "milestone": {
        "handoff": [
            (
                "(?:received|obtained|got)\\s+([^.!?]*(?:from|data|information)[^"
                ".!?]*[.!?])"
            ),
            "(?:provided|sent|passed)\\s+([^.!?]*(?:to|data|information)[^.!?]*[.!?])",
            "(?:completed|finished)\\s+([^.!?]*(?:handoff|transfer)[^.!?]*[.!?])",
        ],
        "decision_quality": [
            "(?:decided|determined|concluded)\\s+([^.!?]*[.!?])",
            "(?:evaluated|assessed|analyzed)\\s+([^.!?]*[.!?])",
            "(?:final decision|ultimate choice)\\s*[:-]?\\s*([^.!?]*[.!?])",
        ],
        "error_propagation": [
            "(?:error|mistake|failure)\\s+(?:occurred|detected)\\s+([^.!?]*[.!?])",
            "(?:identified|found)\\s+(?:error|issue|problem)\\s+([^.!?]*[.!?])",
            "(?:corrected|fixed|resolved)\\s+([^.!?]*[.!?])",
        ],
        "general": [
            "(?:completed|finished|achieved|accomplished)\\s+([^.!?]*[.!?])",
            "(?:created|generated|produced|built)\\s+([^.!?]*[.!?])",
            "(?:step\\s+\\d+|phase\\s+\\d+|stage\\s+\\d+)\\s*[:-]?\\s*([^.!?]*[.!?])",
            "(?:successfully|finally)\\s+([^.!?]*[.!?])",
        ],
    },
}
LIMITS = {"decision": 50, "summary": 20, "milestone": 15}
TERMINAL_NAMES = {"computer_terminal", "terminal", "tool", "tool_output"}


def extract(content, kind, context_type=None):
    """Extract a bounded decision, summary, or milestone from turn content."""
    context_type = context_type or (
        "decision_quality" if kind == "decision" else "general"
    )
    text = content if kind == "decision" else " ".join(content.split())
    if not text.strip():
        return "No content available"
    selected = None
    for pattern in PATTERNS[kind][context_type]:
        found = re.findall(pattern, text, re.IGNORECASE)
        if found:
            selected = found[0].strip()
            break
    if selected is None:
        selected = text.split(". ")[0].strip()
        if kind == "decision" and not selected.endswith("."):
            selected += "."
    words = selected.split()
    return " ".join(words[: LIMITS[kind]]) + (
        "..." if len(words) > LIMITS[kind] else ""
    )


@dataclass
class Turn:
    """Retain original trace positions for a merged conversation turn."""

    step: int
    name: str
    role: str
    content: str
    source_steps: list[int]
    attributable: bool
    event_id: str | None = None


def preprocess(history):
    """Merge non-attributable tool/terminal entries into the preceding turn.

    Distance uses merged turn positions. All reported steps retain their original
    zero-based history positions. When messages declare ``attributable`` (from
    EasyAttrib's Event contract), candidate eligibility follows ``Event.attributable``
    directly so every dataset-allowed event remains reachable while non-attributable
    observations and final answers remain in context without becoming candidates.
    """
    turns: list[Turn] = []
    for idx, message in enumerate(history):
        name = message.get_agent_name() or message.name or message.role or "unknown"
        role = message.role or ""
        explicit = getattr(message, "attributable", None)
        event_id = getattr(message, "event_id", None)
        terminal = (
            role.lower() in {"tool", "function"} or name.lower() in TERMINAL_NAMES
        )
        if explicit is not None:
            if not explicit and terminal and turns and turns[-1].attributable:
                turns[-1].content += (
                    f"\n[Terminal output; original step {idx}; {name}]\n"
                    f"{message.content}"
                )
                turns[-1].source_steps.append(idx)
            else:
                turns.append(
                    Turn(
                        idx,
                        name,
                        role,
                        message.content,
                        [idx],
                        bool(explicit),
                        event_id=event_id,
                    )
                )
        elif terminal and turns and turns[-1].attributable:
            turns[
                -1
            ].content += (
                f"\n[Terminal output; original step {idx}; {name}]\n{message.content}"
            )
            turns[-1].source_steps.append(idx)
        else:
            attributable = (
                bool(message.content.strip())
                and not terminal
                and role.lower() not in {"user", "human", "system"}
            )
            turns.append(
                Turn(
                    idx,
                    name,
                    role,
                    message.content,
                    [idx],
                    attributable,
                    event_id=event_id,
                )
            )
    return turns


def hierarchical_view(turns, target):
    """Select a detail level for each turn by its distance from the target."""
    if not 0 <= target < len(turns):
        raise IndexError(target)
    entries = []
    for i, turn in enumerate(turns):
        distance = abs(i - target)
        level = (
            "L1"
            if distance <= 1
            else "L2"
            if distance <= 3
            else "L3"
            if distance <= 6
            else "L4"
        )
        kind = {"L2": "decision", "L3": "summary", "L4": "milestone"}.get(level)
        entries.append(
            {
                "step": turn.step,
                "name": turn.name,
                "role": turn.role,
                "source_steps": turn.source_steps,
                "level": level,
                "content": extract(turn.content, kind) if kind else turn.content,
            }
        )
    return entries


def format_view(turns, target):
    """Render hierarchical context while retaining original trace step numbers."""
    lines = [
        (
            "Target original step "
            f"{turns[target].step}"
            "; distances measured in merged turns."
        )
    ]
    for e in hierarchical_view(turns, target):
        lines.append(
            f"{e['level']}"
            " | Step "
            f"{e['step']}"
            " - "
            f"{e['name']}"
            " ("
            f"{e['role']}"
            "): "
            f"{e['content']}"
        )
    return "\n".join(lines)


def prepare_context(sample, mode="appendix", with_reference=False):
    """Build hierarchical context and eligible actions from a conversation sample."""
    turns = preprocess(sample.history)
    eligible = {t.step: t.name for t in turns if t.attributable}
    if not eligible:
        raise ValueError("No attributable agent actions in this trace")
    if mode == "appendix":
        # A.5 prints every current_agent content, then a <=1000-character first
        # hierarchy example. This is intentionally NOT advertised as globally
        # compressed input. A.5 and the narrative are not fully consistent.
        lines = ["=== CONVERSATION AGENTS ==="]
        for t in turns:
            lines.append(f"Step {t.step} - {t.name} ({t.role}):\n{t.content}\n")
        example = format_view(turns, 0)
        lines += [
            "=== HIERARCHICAL CONTEXT EXAMPLE ===",
            example[:1000] + ("..." if len(example) > 1000 else ""),
        ]
        text = "\n".join(lines)
    elif mode == "expanded":
        # Direct rendering of Algorithm 1's C_i for every position. Optional:
        # repeated contexts can be much larger than A.5's compact formatter.
        text = "\n\n".join(format_view(turns, i) for i in range(len(turns)))
    else:
        raise ValueError(f"Unknown context mode: {mode}")
    question = sample.question
    if not question:
        question = next(
            (t.content for t in turns if t.name.lower() == "human"),
            "Task is described in the execution trace.",
        )
    explicit_final = next(
        (
            t.content
            for t in reversed(turns)
            if t.event_id == "__final_answer__" and t.content.strip()
        ),
        None,
    )
    if explicit_final is not None:
        final = explicit_final
        final_policy = "explicit __final_answer__ non-attributable event"
    else:
        final = next((t.content for t in reversed(turns) if t.attributable), "")
        final_policy = (
            "last attributable merged turn; source dataset lacks a separate "
            "final_answer field"
        )
    reference = sample.ground_truth_answer if with_reference else None
    if with_reference and not reference:
        raise ValueError(
            "Reference-answer condition requested but the sample has no "
            "reference answer"
        )
    has_explicit_attr = any(
        getattr(message, "attributable", None) is not None for message in sample.history
    )
    metadata = {
        "context_mode": mode,
        "original_steps": sample.total_steps,
        "merged_turns": len(turns),
        "rendered_chars": len(text),
        "attributable_original_steps": list(eligible),
        "attributable_event_ids": [
            t.event_id for t in turns if t.attributable and t.event_id is not None
        ],
        "eligibility_source": (
            "event.attributable" if has_explicit_attr else "legacy_heuristic"
        ),
        "original_index_map": {str(t.step): t.source_steps for t in turns},
        "all_original_steps_represented": sorted(
            i for t in turns for i in t.source_steps
        )
        == list(range(sample.total_steps)),
        "uses_reference_answer": with_reference,
        "uses_attribution_labels": False,
        "final_answer_policy": final_policy,
    }
    return {
        "text": text,
        "question": question,
        "final_answer": final,
        "reference_answer": reference,
        "eligible": eligible,
        "metadata": metadata,
    }
