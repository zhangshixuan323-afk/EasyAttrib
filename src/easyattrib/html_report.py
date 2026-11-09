"""Self-contained, escaped HTML reports built solely from saved run artifacts."""

from collections import defaultdict
from contextlib import ExitStack
from dataclasses import asdict
from html import escape
import json
from pathlib import Path

from .analysis import evaluation_identity
from .storage import _load_dataset, digest, read_jsonl, run_lock
from .task import SingleErrorTask


def sample_records(result):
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
                    "calls": calls[f"repeat-{repeat}/{case.id}"],
                }
            )
    return records


def _json(value):
    return escape(json.dumps(value, ensure_ascii=False, indent=2))


def save_html(result, path, *, other=None):
    """Write an offline report; optional other run is the baseline for differences."""
    from .results import Results

    path = Path(path)
    if path.suffix.lower() != ".html":
        raise ValueError("HTML report path must end in .html")
    if other is not None and not isinstance(other, Results):
        other = Results(other)
    runs = [result] if other is None else [result, other]
    with ExitStack() as stack:
        for directory in sorted({r.directory.resolve() for r in runs}):
            stack.enter_context(run_lock(directory))
        baseline = {}
        if other is not None:
            if (
                digest(evaluation_identity(result.run)) != digest(evaluation_identity(other.run))
                or result.run["protocol"]["repeats"] != other.run["protocol"]["repeats"]
                or result.run["engine_hashes"] != other.run["engine_hashes"]
            ):
                raise ValueError(
                    "Difference reports require identical evaluation, repeats and engine"
                )
            baseline = {
                (r["prediction"]["repeat"], r["case"]["id"]): r for r in sample_records(other)
            }
        records = sample_records(result)
        sections = []
        for record in records:
            case, gold, row = record["case"], record["gold"], record["prediction"]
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
            outcome = "correct" if record["correct"] else "incorrect"
            events = []
            predicted_event = (row.get("prediction") or {}).get("event_id")
            for event in case["events"]:
                markers = []
                if event["id"] == gold["event_id"]:
                    markers.append("Gold event")
                if event["id"] == predicted_event:
                    markers.append("Predicted event")
                events.append(
                    f"<li><strong>{escape(event['id'])} · {escape(event['actor'])}</strong> "
                    f"<span>{escape(' / '.join(markers))}</span><pre>{escape(event['text'])}</pre></li>"
                )
            old = (
                ""
                if previous is None
                else (
                    f"<details><summary>Baseline prediction · {change}</summary><pre>{_json(previous['prediction'])}</pre></details>"
                )
            )
            sections.append(f'''<article data-status="{escape(row["status"], quote=True)}" data-outcome="{outcome}" data-change="{change}">
<h2>{escape(case["id"])} · repeat {row["repeat"] + 1}</h2>
<p class="badge">{escape(row["status"])} · {outcome} · {change}</p>
<p>{escape(case["question"])}</p>
<details><summary>Task context and reference answer</summary><pre>{_json({"context": case["context"], "reference_answer": case["reference_answer"]})}</pre></details>
<div class="columns"><section><h3>Gold attribution</h3><pre>{_json(gold)}</pre></section>
<section><h3>Prediction and diagnostic</h3><pre>{_json(row)}</pre></section></div>
{old}<details open><summary>Original trajectory</summary><ol>{"".join(events)}</ol></details>
<details><summary>Calls · prompts, responses, usage and timing ({len(record["calls"])} records)</summary><pre>{_json(record["calls"])}</pre></details>
</article>''')
        statuses = sorted({r["prediction"]["status"] for r in records})
        options = "".join(f"<option>{escape(status)}</option>" for status in statuses)
        comparison = "" if other is None else f"<p>Baseline: {escape(str(other.directory))}</p>"
        document = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EasyAttrib error analysis</title>
<style>body{{max-width:1100px;margin:auto;padding:28px;font:16px/1.6 system-ui;color:#24332d;background:#f7f8f5}}
h1,h2,h3{{line-height:1.3}}article{{background:white;border:1px solid #ccd6cf;padding:24px;margin:22px 0;border-radius:10px}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;background:#f1f4f0;padding:12px}}
.columns{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}summary{{cursor:pointer;color:#275c46}}
input,select,button{{font:inherit;padding:8px;max-width:100%;margin:4px}}.badge{{color:#275c46}}li span{{font-weight:bold;color:#8d4829}}
[hidden]{{display:none!important}}@media(max-width:650px){{.columns{{grid-template-columns:1fr}}body{{padding:14px}}article{{padding:14px}}}}</style>
<h1>EasyAttrib error analysis</h1><p>Run: {escape(str(result.directory))}</p>{comparison}
<details><summary>Run conditions</summary><pre>{_json(result.run["protocol"])}</pre></details>
<details open><summary>Metrics and usage</summary><pre>{_json({"metrics": result.table(), "usage": result.usage()})}</pre></details>
<label>Search <input id="search" placeholder="Sample ID, actor or text"></label>
<label>Status <select id="status"><option value="">All</option>{options}</select></label>
<label>Outcome <select id="outcome"><option value="">All</option><option>correct</option><option>incorrect</option></select></label>
<label>Change <select id="change"><option value="">All</option><option>improved</option><option>regressed</option><option>changed</option><option>unchanged</option></select></label>
<button id="errors">Show errors</button><p id="count" aria-live="polite"></p>
{"".join(sections)}
<script>
const fields=['search','status','outcome','change'].map(id=>document.getElementById(id));
function filter(){{let count=0;for(const card of document.querySelectorAll('article')){{
card.hidden=!card.textContent.toLowerCase().includes(fields[0].value.toLowerCase()) ||
fields.slice(1).some(field=>field.value && card.dataset[field.id]!==field.value);
if(!card.hidden) count++;}}document.getElementById('count').textContent=count+' samples shown';}}
for(const field of fields) field.addEventListener('input',filter);
document.getElementById('errors').addEventListener('click',()=>{{fields[2].value='incorrect';filter();}});filter();
</script></html>"""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(document, encoding="utf-8")
    return path
