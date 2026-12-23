"""Self-contained, escaped HTML reports built solely from saved run artifacts."""

import hashlib
import json
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import asdict
from html import escape
from pathlib import Path
from typing import Any

from ._html_assets import DARK_ICON, LIGHT_ICON, REPORT_CSS, REPORT_JS
from .analysis import evaluation_identity
from .storage import _load_dataset, digest, read_jsonl, run_lock
from .task import SingleErrorTask


def sample_records(result):
    """Join predictions with their input cases, labels, and model calls."""
    dataset = _load_dataset(result.directory, result.run)
    predictions = {(r["repeat"], r["sample_id"]): r for r in result.predictions()}
    calls = defaultdict(list)
    for call in read_jsonl(result.directory / "calls.jsonl"):
        calls[call["sample_id"]].append(call)
    task = SingleErrorTask.from_record(result.run["protocol"]["task"])
    records = []
    for repeat in range(result.run["protocol"]["repeats"]):
        for case in dataset.cases:
            row = predictions.get(
                (repeat, case.id),
                {
                    "repeat": repeat,
                    "sample_id": case.id,
                    "status": "unfinished",
                    "prediction": None,
                },
            )
            gold = dataset.labels[case.id]
            metrics = task.score((case,), {case.id: gold}, [row], dataset.actor_aliases)
            records.append(
                {
                    "case": asdict(case),
                    "gold": asdict(gold),
                    "prediction": row,
                    "correct": metrics["joint_accuracy"] == 1,
                    "agent_hit": bool(metrics["agent_correct"]),
                    "step_hit": bool(metrics["step_correct"]),
                    "valid_step": bool(metrics["step_mae_n"]),
                    "calls": calls[f"repeat-{repeat}/{case.id}"],
                }
            )
    return records


def _json(value: Any) -> str:
    return escape(json.dumps(value, ensure_ascii=False, indent=2))


def _esc(value: Any) -> str:
    return escape("" if value is None else str(value), quote=True)


def _fmt_pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _fmt_num(value: float | int | None, *, digits: int = 2) -> str:
    if value is None:
        return "—"
    if isinstance(value, int):
        return f"{value:,}"
    return f"{value:.{digits}f}"


def _fmt_duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, rem = divmod(seconds, 60)
    if minutes < 60:
        return f"{int(minutes)}m {rem:.0f}s"
    hours, rem_m = divmod(minutes, 60)
    return f"{int(hours)}h {int(rem_m)}m"


def _actor_color(actor: str) -> str:
    digest_bytes = hashlib.sha256(actor.encode("utf-8")).digest()
    hue = int.from_bytes(digest_bytes[:2], "big") % 360
    return f"hsl({hue}, 58%, 42%)"


def _normalize_actor(actor: str | None, aliases: dict[str, str]) -> str:
    name = (actor or "").strip()
    return aliases.get(name, name)


def _record_breakdown(
    record: dict[str, Any], aliases: dict[str, str]
) -> dict[str, Any]:
    case, gold, row = record["case"], record["gold"], record["prediction"]
    pred = row.get("prediction") or {}
    status = row.get("status", "unfinished")
    accepted_actors = {
        _normalize_actor(a, aliases)
        for a in (gold.get("actor"), *gold.get("accepted_actors", []))
        if a
    }
    accepted_events = {
        e for e in (gold.get("event_id"), *gold.get("accepted_event_ids", [])) if e
    }
    positions = {e["id"]: i for i, e in enumerate(case["events"])}
    pred_actor = pred.get("actor")
    pred_event = pred.get("event_id")
    agent_ok = (
        status == "ok" and _normalize_actor(pred_actor, aliases) in accepted_actors
    )
    step_ok = status == "ok" and pred_event in accepted_events
    distance: int | None = None
    signed_delta: int | None = None
    agent_ok = record.get("agent_hit", agent_ok)
    step_ok = record.get("step_hit", step_ok)
    if record.get("valid_step", status == "ok") and pred_event in positions:
        gold_pos = [positions[eid] for eid in accepted_events if eid in positions]
        if gold_pos:
            nearest = min(gold_pos, key=lambda p: abs(positions[pred_event] - p))
            signed_delta = positions[pred_event] - nearest
            distance = abs(signed_delta)
    if status != "ok" and not (agent_ok or step_ok):
        category = "non_ok"
    elif agent_ok and step_ok:
        category = "joint"
    elif agent_ok:
        category = "agent_only"
    elif step_ok:
        category = "step_only"
    else:
        category = "both_wrong"
    return {
        "accepted_events": accepted_events,
        "accepted_actors": accepted_actors,
        "positions": positions,
        "agent_ok": agent_ok,
        "step_ok": step_ok,
        "distance": distance,
        "signed_delta": signed_delta,
        "category": category,
    }


def _aggregate_metrics(table: list[dict[str, Any]]) -> dict[str, float | None]:
    if not table:
        return {}
    keys = (
        "joint_accuracy",
        "agent_accuracy",
        "step_accuracy",
        "step_within_1_accuracy",
        "step_within_3_accuracy",
        "step_within_5_accuracy",
        "valid_prediction_rate",
        "step_mae",
    )
    summary: dict[str, float | None] = {}
    for key in keys:
        vals = [row[key] for row in table if row.get(key) is not None]
        summary[key] = sum(vals) / len(vals) if vals else None
    return summary


def _delta_badge(
    current: float | None,
    base: float | None,
    *,
    is_pct: bool = True,
    lower_is_better: bool = False,
) -> str:
    if current is None or base is None:
        return ""
    diff = current - base
    if abs(diff) < 1e-9:
        return '<span class="delta delta-flat">0.0</span>'
    good = diff < 0 if lower_is_better else diff > 0
    cls = "delta-up" if good else "delta-down"
    arrow = "▲" if diff > 0 else "▼"
    text = f"{diff * 100:+.1f}%" if is_pct else f"{diff:+.2f}"
    return f'<span class="delta {cls}">{arrow} {text}</span>'


def _render_kpis(
    metrics: dict[str, float | None],
    base_metrics: dict[str, float | None],
    usage: dict[str, Any],
    repeats: int,
) -> str:
    joint = metrics.get("joint_accuracy")
    agent = metrics.get("agent_accuracy")
    step = metrics.get("step_accuracy")
    mae = metrics.get("step_mae")
    valid = metrics.get("valid_prediction_rate")
    w1 = _fmt_pct(metrics.get("step_within_1_accuracy"))
    w3 = _fmt_pct(metrics.get("step_within_3_accuracy"))
    w5 = _fmt_pct(metrics.get("step_within_5_accuracy"))
    tokens = usage.get("total_tokens")
    prompt_t = usage.get("prompt_tokens")
    comp_t = usage.get("completion_tokens")
    token_detail = (
        f"{_fmt_num(prompt_t)} in / {_fmt_num(comp_t)} out"
        if prompt_t is not None and comp_t is not None
        else "tokens not reported"
    )
    cost = usage.get("cost")
    cost_str = f" · ${cost:.4f}" if isinstance(cost, (int, float)) and cost > 0 else ""
    mae_delta = _delta_badge(
        mae, base_metrics.get("step_mae"), is_pct=False, lower_is_better=True
    )
    rep_note = f"avg over {repeats} repeats" if repeats > 1 else "single repeat"
    return (
        '<section class="kpi-grid" aria-label="Key metrics">\n'
        '<div class="kpi-card hero">'
        f'<div class="kpi-label"><span>Joint Accuracy</span>'
        f"{_delta_badge(joint, base_metrics.get('joint_accuracy'))}</div>"
        f'<div class="kpi-value">{_fmt_pct(joint)}</div>'
        '<div class="progress-track"><div class="progress-fill" '
        f'style="width:{(joint or 0) * 100:.1f}%"></div></div>'
        f'<div class="kpi-sub"><span>Exact actor + step</span>'
        f"<span>{rep_note}</span></div></div>\n"
        '<div class="kpi-card">'
        f'<div class="kpi-label"><span>Agent Accuracy</span>'
        f"{_delta_badge(agent, base_metrics.get('agent_accuracy'))}</div>"
        f'<div class="kpi-value">{_fmt_pct(agent)}</div>'
        '<div class="progress-track"><div class="progress-fill" '
        f'style="width:{(agent or 0) * 100:.1f}%"></div></div>'
        '<div class="kpi-sub"><span>Who caused failure</span></div></div>\n'
        '<div class="kpi-card">'
        f'<div class="kpi-label"><span>Step Accuracy</span>'
        f"{_delta_badge(step, base_metrics.get('step_accuracy'))}</div>"
        f'<div class="kpi-value">{_fmt_pct(step)}</div>'
        '<div class="progress-track"><div class="progress-fill" '
        f'style="width:{(step or 0) * 100:.1f}%"></div></div>'
        f'<div class="kpi-sub"><span>±1: {w1}</span><span>±3: {w3}</span>'
        f"<span>±5: {w5}</span></div></div>\n"
        '<div class="kpi-card">'
        '<div class="kpi-label"><span>Step MAE / Valid</span>'
        f"{mae_delta}</div>"
        f'<div class="kpi-value">{_fmt_num(mae)}</div>'
        f'<div class="kpi-sub"><span>Valid rate: {_fmt_pct(valid)}</span>'
        "<span>event distance</span></div></div>\n"
        '<div class="kpi-card">'
        '<div class="kpi-label"><span>Calls &amp; Tokens</span></div>'
        f'<div class="kpi-value">{_fmt_num(usage.get("completed_responses", 0))}</div>'
        f'<div class="kpi-sub"><span>Attempts: '
        f"{_fmt_num(usage.get('api_attempts', 0))}</span>"
        f"<span>Time: {_fmt_duration(usage.get('elapsed_model_seconds'))}"
        f"{cost_str}</span></div>"
        f'<div class="kpi-sub"><span>Total: {_fmt_num(tokens)} '
        f"({token_detail})</span></div></div>\n"
        "</section>\n"
    )


def _render_analytics(
    breakdowns: list[dict[str, Any]],
    change_counts: Counter[str],
    *,
    is_diff: bool,
) -> str:
    total = len(breakdowns)
    cat_counts = Counter(b["category"] for b in breakdowns)
    segments = [
        ("joint", "Joint correct", "#15803d"),
        ("agent_only", "Agent only", "#2563eb"),
        ("step_only", "Step only", "#d97706"),
        ("both_wrong", "Both wrong", "#dc2626"),
        ("non_ok", "Failed / Abstained", "#64748b"),
    ]
    bar_parts, legend_parts = [], []
    for key, label, color in segments:
        cnt = cat_counts.get(key, 0)
        if cnt and total:
            pct = 100.0 * cnt / total
            bar_parts.append(
                f'<div class="stacked-seg" style="width:{pct:.2f}%;background:{color}" '
                f'title="{label}: {cnt} ({pct:.1f}%)"></div>'
            )
        legend_parts.append(
            f'<span class="legend-item"><span class="dot" style="background:{color}">'
            f"</span>{label}: <strong>{cnt}</strong></span>"
        )
    outcome_panel = (
        '<div class="panel">'
        f'<div class="panel-title"><span>Attribution Breakdown</span>'
        f"<span>{total} shown</span></div>"
        f'<div class="stacked-bar">{"".join(bar_parts)}</div>'
        f'<div class="legend">{"".join(legend_parts)}</div></div>'
    )

    buckets = [
        ("0", "exact"),
        ("±1", ""),
        ("±2-3", ""),
        ("±4-5", ""),
        (">5", "miss"),
        ("N/A", "miss"),
    ]
    hist_counts: Counter[str] = Counter()
    for b in breakdowns:
        d = b["distance"]
        if d is None:
            hist_counts["N/A"] += 1
        elif d == 0:
            hist_counts["0"] += 1
        elif d == 1:
            hist_counts["±1"] += 1
        elif d <= 3:
            hist_counts["±2-3"] += 1
        elif d <= 5:
            hist_counts["±4-5"] += 1
        else:
            hist_counts[">5"] += 1
    peak = max(hist_counts.values(), default=1) or 1
    svg_bars = []
    for idx, (label, cls) in enumerate(buckets):
        cnt = hist_counts[label]
        x = 12 + idx * 54
        bar_h = int(44 * cnt / peak) if cnt else 2
        y = 62 - bar_h
        bar_cls = f"hist-bar {cls}".strip()
        svg_bars.append(
            f'<rect x="{x}" y="{y}" width="38" height="{bar_h}" class="{bar_cls}"/>'
            f'<text x="{x + 19}" y="{y - 4}" text-anchor="middle" '
            f'class="hist-val">{cnt}</text>'
            f'<text x="{x + 19}" y="79" text-anchor="middle" '
            f'class="hist-label">{label}</text>'
        )
    hist_panel = (
        '<div class="panel">'
        '<div class="panel-title"><span>Step Distance Distribution</span>'
        "<span>ordinal events</span></div>"
        '<svg class="hist-svg" viewBox="0 0 340 86" role="img" '
        'aria-label="Step error distance histogram">'
        f"{''.join(svg_bars)}</svg></div>"
    )

    diff_panel = ""
    if is_diff:
        tiles = "".join(
            f'<button type="button" class="diff-tile {key}" '
            f'data-change-filter="{key}">'
            f'<span class="n">{change_counts.get(key, 0)}</span>'
            f'<span class="lbl">{label}</span></button>'
            for key, label in (
                ("improved", "Improved"),
                ("regressed", "Regressed"),
                ("changed", "Changed"),
                ("unchanged", "Unchanged"),
            )
        )
        diff_panel = (
            '<div class="panel">'
            '<div class="panel-title"><span>Diff Transitions</span>'
            "<span>click to filter</span></div>"
            f'<div class="diff-pills">{tiles}</div></div>'
        )
    return (
        f'<section class="analytics-grid">'
        f"{outcome_panel}{hist_panel}{diff_panel}</section>\n"
    )


def _group_calls(calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[Any, Any], dict[str, Any]] = {}
    order: list[tuple[Any, Any]] = []
    for entry in calls:
        key = (entry.get("call_id"), entry.get("attempt", 0))
        if key not in grouped:
            grouped[key] = {"call_id": entry.get("call_id"), "entries": []}
            order.append(key)
        grouped[key]["entries"].append(entry)
    result = []
    for key in order:
        entries = grouped[key]["entries"]
        started: dict[str, Any] = next(
            (e for e in entries if e.get("state") == "started"), {}
        )
        final: dict[str, Any] = next(
            (e for e in reversed(entries) if e.get("state") != "started"), {}
        )
        result.append(
            {
                "call_index": started.get("call_index", final.get("call_index")),
                "attempt": key[1],
                "state": final.get("state", started.get("state", "started")),
                "request": started.get("request", {}),
                "response": final.get("response", {}),
                "error": final.get("error"),
                "elapsed_seconds": final.get("elapsed_seconds"),
                "raw_entries": entries,
            }
        )
    return result


def _render_calls(calls: list[dict[str, Any]], *, include_calls: bool) -> str:
    if not include_calls:
        return f"<p>Calls omitted ({len(calls)} records in ledger).</p>\n"
    grouped = _group_calls(calls)
    items = []
    for idx, call in enumerate(grouped, 1):
        state = call["state"]
        state_cls = "pill-ok" if state == "completed" else "pill-err"
        resp = call["response"] or {}
        usage = resp.get("usage") or {}
        model_name = resp.get("model") or ""
        elapsed = _fmt_duration(call.get("elapsed_seconds"))
        tok = usage.get("total_tokens")
        tok_str = f" · {tok:,} tok" if isinstance(tok, (int, float)) else ""
        model_str = f" · {_esc(model_name)}" if model_name else ""
        msg_blocks = []
        for msg in call["request"].get("messages") or []:
            role = str(msg.get("role") or "user")
            content = msg.get("content", "")
            text = (
                content
                if isinstance(content, str)
                else json.dumps(content, ensure_ascii=False, indent=2)
            )
            msg_blocks.append(
                '<div class="call-msg">'
                f'<div class="call-role">{_esc(role)}</div>'
                f"<pre>{_esc(text)}</pre></div>"
            )
        if resp.get("text"):
            msg_blocks.append(
                '<div class="call-msg">'
                '<div class="call-role role-assistant">assistant response</div>'
                f"<pre>{_esc(resp['text'])}</pre></div>"
            )
        if call.get("error"):
            msg_blocks.append(f'<div class="error-callout">{_esc(call["error"])}</div>')
        items.append(
            '<details class="call-item">'
            '<summary class="call-summary">'
            f"<span>Call #{idx}{model_str}</span>"
            f'<span class="badge-row"><span class="pill {state_cls}">'
            f"{_esc(state)}</span>"
            f'<span class="pill pill-neutral">{elapsed}{tok_str}</span></span>'
            "</summary>"
            f"{''.join(msg_blocks)}"
            f"<details><summary>Raw call JSON</summary>"
            f"<pre>{_json(call['raw_entries'])}</pre></details>"
            "</details>"
        )
    body = (
        f'<div class="calls-list">{"".join(items)}</div>'
        if items
        else "<p>No model calls recorded for this sample.</p>"
    )
    return (
        "<details><summary>Calls · prompts, responses, usage and timing "
        f"({len(calls)} records)</summary>{body}</details>\n"
    )


def _render_trajectory(
    card_id: str,
    events: list[dict[str, Any]],
    accepted_events: set[str],
    predicted_event: str | None,
) -> tuple[str, str | None, str | None]:
    marked_indices = {
        i
        for i, e in enumerate(events)
        if e["id"] in accepted_events or e["id"] == predicted_event
    }
    near_indices = {
        idx
        for m in marked_indices
        for idx in range(max(0, m - 2), min(len(events), m + 3))
    }
    minimap_cells = []
    step_items = []
    first_gold_anchor: str | None = None
    pred_anchor: str | None = None
    for i, event in enumerate(events):
        anchor = f"{card_id}-s{i}"
        is_gold = event["id"] in accepted_events
        is_pred = event["id"] == predicted_event
        if is_gold and first_gold_anchor is None:
            first_gold_anchor = anchor
        if is_pred and pred_anchor is None:
            pred_anchor = anchor
        markers = []
        if is_gold:
            markers.append("Gold event")
        if is_pred:
            markers.append("Predicted event")
        if is_gold and is_pred:
            step_cls, mm_cls = "step step-both", "mm-cell both"
            marker_html = (
                '<span class="pill pill-match">Gold event / Predicted event</span>'
            )
        elif is_gold:
            step_cls, mm_cls = "step step-gold", "mm-cell gold"
            marker_html = '<span class="pill pill-gold">Gold event</span>'
        elif is_pred:
            step_cls, mm_cls = "step step-pred", "mm-cell pred"
            marker_html = '<span class="pill pill-err">Predicted event</span>'
        else:
            step_cls, mm_cls = "step", "mm-cell"
            marker_html = ""
        attributable = event.get("attributable", True)
        if not attributable:
            step_cls += " step-nonattr"
            mm_cls += " nonattr"
        near_flag = "1" if (i in near_indices or not marked_indices) else "0"
        title = f"Step {i} ({event['id']}) · {event['actor']}"
        if markers:
            title += f" — {' / '.join(markers)}"
        minimap_cells.append(
            f'<a class="{mm_cls}" href="#{anchor}" title="{_esc(title)}"></a>'
        )
        nonattr_pill = (
            ""
            if attributable
            else '<span class="pill pill-neutral">non-attributable</span>'
        )
        role_val = event.get("role")
        role_pill = (
            f'<span class="pill pill-neutral">{_esc(role_val)}</span>'
            if role_val and role_val != "assistant"
            else ""
        )
        actor_bg = _actor_color(event["actor"])
        step_items.append(
            f'<li class="{step_cls}" id="{anchor}" data-near="{near_flag}">'
            '<div class="step-head">'
            '<div class="step-who">'
            f'<span class="step-idx">#{i}</span>'
            f'<span class="actor-dot" style="background:{actor_bg}"></span>'
            f"<strong>{_esc(event['id'])} · {_esc(event['actor'])}</strong>"
            f"{role_pill}{nonattr_pill}"
            "</div>"
            f'<div class="step-markers">{marker_html}</div>'
            "</div>"
            f'<pre class="step-body">{_esc(event["text"])}</pre>'
            "</li>"
        )
    focus_btn = (
        '<button type="button" class="btn btn-xs btn-pill traj-focus-btn" '
        'data-focused="0">Focus marked (+/-2)</button>'
        if len(events) > 6 and marked_indices
        else ""
    )
    html_block = (
        "<details open><summary>Original trajectory "
        f"({len(events)} steps)</summary>"
        f'<div class="minimap" aria-label="Trajectory minimap">'
        f"{''.join(minimap_cells)}</div>"
        '<div class="traj-toolbar">'
        "<span>Gold: amber · Predicted: red · Match: teal · click bar to jump</span>"
        f"{focus_btn}</div>"
        f'<ol class="timeline">{"".join(step_items)}</ol></details>\n'
    )
    return html_block, first_gold_anchor, pred_anchor


def _render_sample_card(
    index: int,
    record: dict[str, Any],
    breakdown: dict[str, Any],
    previous: dict[str, Any] | None,
    change: str,
    *,
    include_calls: bool,
) -> tuple[str, str]:
    case, gold, row = record["case"], record["gold"], record["prediction"]
    card_id = f"sample-{index}"
    outcome = "correct" if record["correct"] else "incorrect"
    pred = row.get("prediction") or {}
    pred_actor = pred.get("actor")
    pred_event = pred.get("event_id")
    pred_reason = pred.get("reason") or ""
    status = row["status"]

    outcome_cls = "pill-ok" if record["correct"] else "pill-err"
    status_cls = "pill-ok" if status == "ok" else "pill-err"
    change_cls = {
        "improved": "pill-ok",
        "regressed": "pill-err",
        "changed": "pill-info",
    }.get(change, "pill-neutral")

    dist = breakdown["distance"]
    s_delta = breakdown["signed_delta"]
    if dist is None:
        dist_label = status
        dist_pill = '<span class="pill pill-err">unscored</span>'
    elif dist == 0:
        dist_label = "exact"
        dist_pill = '<span class="pill pill-match">step exact (Δ=0)</span>'
    else:
        sign = "+" if (s_delta or 0) > 0 else ""
        dist_label = f"Δ{sign}{s_delta}"
        dist_pill = f'<span class="pill pill-err">step {dist_label}</span>'

    actor_pill = (
        '<span class="pill pill-ok">agent match</span>'
        if breakdown["agent_ok"]
        else '<span class="pill pill-err">agent miss</span>'
    )

    traj_html, gold_anchor, pred_anchor = _render_trajectory(
        card_id, case["events"], breakdown["accepted_events"], pred_event
    )
    jump_buttons = []
    if gold_anchor:
        jump_buttons.append(
            f'<a class="btn btn-xs" href="#{gold_anchor}">Jump to Gold</a>'
        )
    if pred_anchor and pred_anchor != gold_anchor:
        jump_buttons.append(
            f'<a class="btn btn-xs" href="#{pred_anchor}">Jump to Predicted</a>'
        )

    alt_actors = [a for a in gold.get("accepted_actors", []) if a != gold.get("actor")]
    alt_events = [
        e for e in gold.get("accepted_event_ids", []) if e != gold.get("event_id")
    ]
    gold_reason = gold.get("reason") or ""
    gold_box = (
        '<section class="attrib-box gold-box">'
        "<h3><span>Gold attribution</span>"
        '<span class="pill pill-gold">Reference</span></h3>'
        '<div class="kv-grid">'
        '<span class="kv-k">Actor</span>'
        f'<span class="kv-v">{_esc(gold.get("actor"))}</span>'
        '<span class="kv-k">Event ID</span>'
        f'<span class="kv-v">{_esc(gold.get("event_id"))}</span>'
        + (
            f'<span class="kv-k">Alt actors</span><span class="kv-v">'
            f"{_esc(', '.join(alt_actors))}</span>"
            if alt_actors
            else ""
        )
        + (
            f'<span class="kv-k">Alt events</span><span class="kv-v">'
            f"{_esc(', '.join(alt_events))}</span>"
            if alt_events
            else ""
        )
        + "</div>"
        + (f'<div class="reason-text">{_esc(gold_reason)}</div>' if gold_reason else "")
        + f"<details><summary>Raw gold JSON</summary><pre>{_json(gold)}</pre></details>"
        "</section>"
    )

    pred_box_cls = "pred-ok" if record["correct"] else "pred-err"
    pred_error = row.get("error")
    pred_tb = row.get("traceback")
    elapsed_str = _fmt_duration(row.get("elapsed_seconds"))
    pred_box = (
        f'<section class="attrib-box {pred_box_cls}">'
        "<h3><span>Prediction and diagnostic</span>"
        f'<span class="badge-row">{actor_pill}{dist_pill}</span></h3>'
        '<div class="kv-grid">'
        f'<span class="kv-k">Status</span><span class="kv-v">{_esc(status)}</span>'
        f'<span class="kv-k">Actor</span><span class="kv-v">'
        f"{_esc(pred_actor if pred_actor is not None else '—')}</span>"
        f'<span class="kv-k">Event ID</span><span class="kv-v">'
        f"{_esc(pred_event if pred_event is not None else '—')}</span>"
        f'<span class="kv-k">Elapsed</span><span class="kv-v">{elapsed_str}</span>'
        "</div>"
        + (f'<div class="reason-text">{_esc(pred_reason)}</div>' if pred_reason else "")
        + (f'<div class="error-callout">{_esc(pred_error)}</div>' if pred_error else "")
        + (
            f"<details><summary>Traceback</summary><pre>{_esc(pred_tb)}</pre></details>"
            if pred_tb
            else ""
        )
        + f"<details><summary>Raw prediction JSON</summary>"
        f"<pre>{_json(row)}</pre></details>"
        "</section>"
    )

    old_block = ""
    if previous is not None:
        prev_row = previous["prediction"]
        prev_p = prev_row.get("prediction") or {}
        prev_actor = prev_p.get("actor") or prev_row.get("status", "—")
        prev_ev = prev_p.get("event_id") or "—"
        curr_actor = pred_actor or status
        curr_ev = pred_event or "—"
        old_block = (
            '<div class="baseline-strip">'
            f'<span class="pill {change_cls}">{_esc(change)}</span>'
            f"<span>Baseline: <strong>{_esc(prev_actor)} @ {_esc(prev_ev)}</strong>"
            f" → Current: <strong>{_esc(curr_actor)} @ {_esc(curr_ev)}</strong></span>"
            "</div>"
            f"<details><summary>Baseline prediction · {_esc(change)}</summary>"
            f"<pre>{_json(prev_row)}</pre></details>\n"
        )

    task_context = {
        "context": case["context"],
        "reference_answer": case["reference_answer"],
    }
    has_context = bool(case["context"] or case["reference_answer"] is not None)
    context_block = (
        "<details><summary>Task context and reference answer</summary>"
        f"<pre>{_json(task_context)}</pre></details>\n"
        if has_context
        else ""
    )

    calls_block = _render_calls(record["calls"], include_calls=include_calls)
    change_pill = (
        f'<span class="pill {change_cls}">{_esc(change)}</span>'
        if previous is not None
        else ""
    )

    call_count = len(_group_calls(record["calls"]))
    card_html = (
        f'<article class="sample-card" id="{card_id}" '
        f'data-status="{_esc(status)}" data-outcome="{outcome}" '
        f'data-change="{change}">\n'
        '<div class="card-header">'
        '<div class="card-title-group">'
        f"<h2>{_esc(case['id'])} · repeat {row['repeat'] + 1}</h2>"
        '<p class="badge-row">'
        f'<span class="pill {status_cls}">{_esc(status)}</span>'
        f'<span class="pill {outcome_cls}">{outcome}</span>'
        f"{change_pill}"
        f'<span class="pill pill-neutral">{len(case["events"])} steps</span>'
        f'<span class="pill pill-neutral">{call_count} calls</span>'
        "</p></div>"
        f'<div class="card-actions">{"".join(jump_buttons)}</div>'
        "</div>\n"
        '<div class="question-box">'
        '<span class="question-label">Task Question</span>'
        f"{_esc(case['question'])}</div>\n"
        f"{context_block}"
        f'<div class="columns">{gold_box}\n{pred_box}</div>\n'
        f"{old_block}"
        f"{traj_html}"
        f"{calls_block}"
        "</article>\n"
    )

    dot_color = (
        "#15803d" if record["correct"] else ("#64748b" if status != "ok" else "#dc2626")
    )
    diff_mark = {"improved": " +", "regressed": " -", "changed": " ~"}.get(change, "")
    nav_html = (
        f'<a class="nav-item" href="#{card_id}" data-target="{card_id}">'
        f'<span class="dot" style="background:{dot_color}"></span>'
        f'<span class="nav-id" title="{_esc(case["id"])}">{_esc(case["id"])}</span>'
        f'<span class="nav-meta">{_esc(dist_label)}{diff_mark}</span></a>'
    )
    return card_html, nav_html


def save_html(
    result,
    path,
    *,
    other=None,
    errors_only=False,
    limit=None,
    include_calls=True,
):
    """Write an offline report; optional other run is the baseline for differences."""
    from .results import Results

    path = Path(path)
    if path.suffix.lower() != ".html":
        raise ValueError("HTML report path must end in .html")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("limit must be a positive integer or None")
    if other is not None and not isinstance(other, Results):
        other = Results(other)
    runs = [result] if other is None else [result, other]
    with ExitStack() as stack:
        for directory in sorted({r.directory.resolve() for r in runs}):
            stack.enter_context(run_lock(directory))
        baseline = {}
        base_metrics: dict[str, float | None] = {}
        if other is not None:
            if (
                digest(evaluation_identity(result.run))
                != digest(evaluation_identity(other.run))
                or result.run["protocol"]["repeats"] != other.run["protocol"]["repeats"]
                or result.run["engine_hashes"] != other.run["engine_hashes"]
            ):
                raise ValueError(
                    "Difference reports require identical evaluation, "
                    "repeats and engine"
                )
            baseline = {
                (r["prediction"]["repeat"], r["case"]["id"]): r
                for r in sample_records(other)
            }
            base_metrics = _aggregate_metrics(other.table())

        dataset = _load_dataset(result.directory, result.run)
        aliases = dataset.actor_aliases or {}
        all_records = sample_records(result)
        total_records = len(all_records)
        records = (
            [r for r in all_records if not r["correct"]]
            if errors_only
            else list(all_records)
        )
        if limit is not None:
            records = records[:limit]

        filter_notes = []
        if errors_only:
            filter_notes.append("errors only")
        if limit is not None:
            filter_notes.append(f"limit={limit}")
        if not include_calls:
            filter_notes.append("calls omitted")
        scope_note = (
            ""
            if not filter_notes
            else (
                f'<div class="scope-banner">Showing {len(records)} of '
                f"{total_records} samples ({_esc(', '.join(filter_notes))}).</div>"
            )
        )

        sections: list[str] = []
        nav_items: list[str] = []
        breakdowns: list[dict[str, Any]] = []
        change_counts: Counter[str] = Counter()
        for index, record in enumerate(records):
            case, row = record["case"], record["prediction"]
            previous = baseline.get((row["repeat"], case["id"]))
            change = "unchanged"
            if previous is not None:
                if record["correct"] and not previous["correct"]:
                    change = "improved"
                elif previous["correct"] and not record["correct"]:
                    change = "regressed"
                elif (row.get("prediction"), row["status"]) != (
                    previous["prediction"].get("prediction"),
                    previous["prediction"]["status"],
                ):
                    change = "changed"
            change_counts[change] += 1
            breakdown = _record_breakdown(record, aliases)
            breakdowns.append(breakdown)
            card_html, nav_html = _render_sample_card(
                index,
                record,
                breakdown,
                previous,
                change,
                include_calls=include_calls,
            )
            sections.append(card_html)
            nav_items.append(nav_html)

        table = result.table()
        usage = result.usage()
        agg_metrics = _aggregate_metrics(table)
        protocol = result.run["protocol"]
        method_name = result.run.get("method", {}).get("name", "—")
        model_info = result.run.get("model") or {}
        model_name = model_info.get("model") or model_info.get("transport") or "—"
        dataset_name = protocol.get("dataset", "—")
        repeats = protocol.get("repeats", 1)
        seed = protocol.get("seed", "—")

        statuses = sorted({r["prediction"]["status"] for r in records})
        status_options = "".join(
            f"<option>{_esc(status)}</option>" for status in statuses
        )
        mode_label = "Diff Report" if other is not None else "Single Run"
        comparison_html = (
            ""
            if other is None
            else (
                f'<p>Baseline: <span class="run-path">{_esc(other.directory)}'
                "</span></p>"
            )
        )
        diff_quick_pills = (
            ""
            if other is None
            else (
                '<button type="button" class="btn btn-xs btn-pill quick-pill" '
                'data-quick="improved">Improved</button>'
                '<button type="button" class="btn btn-xs btn-pill quick-pill" '
                'data-quick="regressed">Regressed</button>'
            )
        )
        empty_cards = (
            '<div class="empty-state">No samples match the report scope.</div>'
            if not sections
            else ""
        )

        document = (
            '<!doctype html><html lang="en" data-theme="light">'
            '<head><meta charset="utf-8">\n'
            f'<link rel="icon" type="image/svg+xml" href="{LIGHT_ICON}">\n'
            f'<link rel="icon" type="image/svg+xml" href="{DARK_ICON}" '
            'media="(prefers-color-scheme: dark)">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>EasyAttrib · {_esc(dataset_name)} / {_esc(method_name)}</title>\n"
            f"<style>{REPORT_CSS}</style></head>\n<body>\n"
            '<header class="topbar"><div class="topbar-inner">'
            '<div class="brand">'
            f'<img class="brand-logo light" alt="" src="{LIGHT_ICON}">'
            f'<img class="brand-logo dark" alt="" src="{DARK_ICON}">'
            "<h1><strong>EasyAttrib</strong> Error Analysis</h1>"
            f'<span class="mode-pill">{mode_label}</span>'
            "</div>"
            '<div class="topbar-actions">'
            '<div class="meta-chips">'
            f'<span class="chip">Dataset <strong>{_esc(dataset_name)}</strong></span>'
            f'<span class="chip">Method <strong>{_esc(method_name)}</strong></span>'
            f'<span class="chip">Model <strong>{_esc(model_name)}</strong></span>'
            f'<span class="chip">Seed <strong>{_esc(seed)}</strong></span>'
            "</div>"
            '<button type="button" class="btn btn-xs" id="expand-all">'
            "Expand all</button>"
            '<button type="button" class="btn btn-xs" id="collapse-all">'
            "Collapse all</button>"
            '<button type="button" class="btn btn-xs" id="theme-toggle">'
            "Dark mode</button>"
            "</div></div></header>\n"
            '<main class="shell">\n'
            '<div class="run-banner"><div>'
            f'<p>Run: <span class="run-path">{_esc(result.directory)}</span></p>'
            f"{comparison_html}</div>"
            f"<p>Offline self-contained report · {total_records} total samples</p>"
            "</div>\n"
            f"{scope_note}\n"
            f"{_render_kpis(agg_metrics, base_metrics, usage, repeats)}"
            f"{_render_analytics(breakdowns, change_counts, is_diff=other is not None)}"
            '<div class="drawer-row">'
            f"<details><summary>Run conditions</summary><pre>{_json(protocol)}"
            "</pre></details>"
            "<details><summary>Metrics and usage (raw JSON)</summary>"
            f"<pre>{_json({'metrics': table, 'usage': usage})}</pre></details>"
            "</div>\n"
            '<div class="workspace">\n'
            '<aside class="sidebar" aria-label="Sample navigation and filters">'
            '<div class="sidebar-controls">'
            '<label>Search<input id="search" type="search" '
            'placeholder="Sample ID, actor, question, text"></label>'
            '<div class="quick-pills">'
            '<button type="button" class="btn btn-xs btn-pill quick-pill" '
            'data-quick="all">All</button>'
            '<button type="button" class="btn btn-xs btn-pill quick-pill" '
            'data-quick="incorrect">Errors</button>'
            '<button type="button" class="btn btn-xs btn-pill quick-pill" '
            'data-quick="correct">Correct</button>'
            f"{diff_quick_pills}"
            "</div>"
            '<div class="filter-row">'
            '<label>Status<select id="status"><option value="">All</option>'
            f"{status_options}</select></label>"
            '<label>Outcome<select id="outcome"><option value="">All</option>'
            "<option>correct</option><option>incorrect</option></select></label>"
            "</div>"
            '<label>Change<select id="change"><option value="">All</option>'
            "<option>improved</option><option>regressed</option>"
            "<option>changed</option><option>unchanged</option></select></label>"
            '<div class="count-row">'
            '<p id="count" aria-live="polite"></p>'
            '<button type="button" class="btn btn-primary btn-xs" id="errors">'
            "Show errors</button>"
            "</div></div>"
            f'<nav class="nav-list" aria-label="Samples">{"".join(nav_items)}</nav>'
            '<div class="kbd-hint">'
            "<span><kbd>/</kbd> search</span>"
            "<span><kbd>j</kbd>/<kbd>k</kbd> nav</span>"
            "<span><kbd>e</kbd> errors</span>"
            "<span><kbd>t</kbd> theme</span>"
            "</div></aside>\n"
            '<section class="cards" aria-label="Sample cards">\n'
            f"{''.join(sections)}{empty_cards}"
            '<div class="empty-state" id="empty-filter" hidden>'
            "No samples match the active filters.</div>\n"
            "</section></div>\n"
            "</main>\n"
            f"<script>{REPORT_JS}</script>\n"
            "</body></html>\n"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(document, encoding="utf-8")
    return path
