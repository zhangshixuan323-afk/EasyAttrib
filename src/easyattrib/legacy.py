"""Explicit compatibility calculation for Who&When's historical evaluate.py.

This preserves its truncating regex and substring comparisons ONLY to audit old
results. It is not canonical accuracy and is never mixed with exact-match scores.
Source: ag2ai/Agents_Failure_Attribution, Automated_FA/evaluate.py.
"""

import re


def score_whowhen_legacy(prediction_text, labels):
    """labels: {original_filename: (raw_agent, raw_step)}; fixed denominator."""
    predictions = {}
    for match in re.finditer(
        r"Prediction for ([^:]+\.json):(.*?)(?=Prediction for|\Z)",
        prediction_text,
        re.S,
    ):
        actor_match = re.search(r"Agent Name:\s*([\w_]+)", match[2], re.I)
        step_match = re.search(r"Step Number:\s*(\d+)", match[2], re.I)
        if actor_match and step_match:
            predictions[match[1].strip()] = actor_match[1], step_match[1]
    agent = step = 0
    for id, (pred_actor, pred_step) in predictions.items():
        if id in labels:
            actor, event = labels[id]
            agent += str(actor) in pred_actor
            step += str(event) in pred_step
    n = len(labels)
    return {
        "scorer": "whowhen-official-legacy-substring",
        "n": n,
        "agent_accuracy_percent": 100 * agent / n if n else 0.0,
        "step_accuracy_percent": 100 * step / n if n else 0.0,
        "warning": "Historical substring metric; not exact accuracy",
    }
