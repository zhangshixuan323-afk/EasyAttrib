"""Offline scoring, inspection and comparison; never calls a model."""
import csv
import json
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path
from .schema import Case, Event, Label
from .task import SingleErrorTask
from .storage import atomic_json, read_jsonl, file_hash, digest


class Results:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.run = json.loads((self.directory / "run.json").read_text(encoding="utf-8"))
        if self.run["format_version"] != 1:
            raise ValueError("Unsupported result format")

    def predictions(self):
        latest = {}
        for row in read_jsonl(self.directory / "predictions.jsonl"):
            latest[row["repeat"], row["sample_id"]] = row
        return list(latest.values())

    def rescore(self):
        for name, expected in self.run["evaluation_hashes"].items():
            if file_hash(self.directory/name) != expected:
                raise ValueError(f"Evaluation snapshot changed: {name}")
        raw = json.loads((self.directory / "cases.json").read_text(encoding="utf-8"))
        cases = tuple(Case(**{**c, "events": tuple(Event(**e) for e in c["events"])}) for c in raw)
        labels = {k: Label(**v) for k, v in json.loads((self.directory / "labels.json").read_text(encoding="utf-8")).items()}
        protocol = self.run["protocol"]
        task = SingleErrorTask.from_record(protocol["task"])
        rows = self.predictions()
        value = {"format_version": 1, "protocol_id": self.run["protocol_id"],
                 "repeats": [task.score(cases, labels, [r for r in rows if r["repeat"] == rep], protocol["actor_aliases"])
                             for rep in range(protocol["repeats"])]}
        atomic_json(self.directory / "metrics.json", value)
        return value

    def usage(self):
        ledger = read_jsonl(self.directory / "calls.jsonl")
        completions = [r for r in ledger if r["state"] == "completed"]
        latest = {}
        for r in ledger:
            latest[r["call_id"]] = r
        token_keys = ("prompt_tokens", "completion_tokens", "total_tokens")
        value = {"api_attempts": sum(r["state"] == "started" for r in ledger),
                 "completed_responses": len(completions),
                 "uncertain_calls": sum(r["state"] == "started" or r.get("uncertain", False) for r in latest.values()),
                 "cost": 0.0 if not ledger else None,
                 "elapsed_model_seconds": sum(r.get("elapsed_seconds", 0) for r in ledger if r["state"] != "started")}
        for key in token_keys:
            reported = [r["response"]["usage"].get(key) for r in completions]
            value[key] = sum(reported) if all(isinstance(v, (int, float)) for v in reported) else None
        if completions and all(r["response"]["cost"] is not None for r in completions) and not value["uncertain_calls"]:
            value["cost"] = sum(r["response"]["cost"] for r in completions)
        return value

    def table(self):
        metrics = self.rescore()["repeats"]
        rows = []
        for repeat, values in enumerate(metrics):
            rows.append({"dataset": self.run["protocol"]["dataset"], "method": self.run["method"]["name"],
                         "method_id": digest(self.run['method'])[:16],
                         "method_version": self.run['method']['version'],
                         "repeat": repeat, "n": values["n"],
                         **{k: values[k] for k in ("agent_accuracy", "step_accuracy", "joint_accuracy", "valid_prediction_rate",
                            'step_mae','step_mae_n','step_within_1_accuracy','step_within_3_accuracy','step_within_5_accuracy',
                            'step_tolerance','step_within_k_accuracy')},
                         "protocol_id": self.run["protocol_id"]})
        return rows

    def inspect(self, sample_id, repeat=0):
        rows = [r for r in self.predictions() if r["sample_id"] == sample_id and r["repeat"] == repeat]
        if not rows:
            raise KeyError(sample_id)
        return {"prediction": rows[0], "calls": [r for r in read_jsonl(self.directory / "calls.jsonl")
                                                  if r["sample_id"] == f"repeat-{repeat}/{sample_id}"]}

    def save_report(self, path):
        export(self.table(), path)

    def save_attempt_report(self):
        """A unique readable report for each successful run/resume invocation."""
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        path = self.directory/'reports'/f'{stamp}-{uuid4().hex[:8]}.md'
        self.save_report(path)  # Metrics first, including denominators and MAE coverage.
        expected = [(repeat,sid) for repeat in range(self.run['protocol']['repeats'])
                    for sid in self.run['protocol']['sample_ids']]
        actual = {(row['repeat'],row['sample_id']):row for row in self.predictions()}
        with path.open('a',encoding='utf-8') as stream:
            stream.write('\nStep distances use original event order. MAE uses valid predictions only; '
                         'MAE N reports its denominator. Accuracy and tolerance metrics use all samples.\n')
            for repeat,sid in expected:
                row = actual.get((repeat,sid),{'sample_id':sid,'repeat':repeat,'status':'unfinished'})
                # Indent JSON rather than interpreting model output as Markdown/HTML.
                stream.write(f'\n## Sample / repeat {repeat+1}\n\n')
                stream.write('\n'.join('    '+line for line in json.dumps(row,ensure_ascii=False,indent=2).splitlines())+'\n')
        return path


def compare(results, output=None):
    results = [r if isinstance(r, Results) else Results(r) for r in results]
    if not results or len({r.run["protocol_id"] for r in results}) != 1:
        raise ValueError("Compare only identical protocols; group different datasets or settings separately")
    rows = [row for r in results for row in r.table()]
    if output:
        export(rows, output)
    return rows


def export(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as f:
        if path.suffix.lower() == ".csv":
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)
        elif path.suffix.lower() == ".md":
            def cell(value):
                return str(value).replace("|", "\\|").replace("\n", " ")
            f.write("| " + " | ".join(keys) + " |\n| " + " | ".join("---" for _ in keys) + " |\n")
            for row in rows:
                f.write("| " + " | ".join(cell(row[k]) for k in keys) + " |\n")
        else:
            raise ValueError("Report extension must be .csv or .md")

