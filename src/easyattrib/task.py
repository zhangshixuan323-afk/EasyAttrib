"""Single-decisive-error protocol, validation and deterministic scoring."""

from collections import Counter
from dataclasses import dataclass

from .schema import Prediction
from .storage import dumps


@dataclass(frozen=True)
class SingleErrorTask:
    """Validate and score one actor-and-event attribution per sample."""

    WHOWHEN = "whowhen-independent-1"
    reveal_answer: bool = False
    step_tolerance: int = 0
    version: str = "single-error-3"

    def __post_init__(self):
        """Validate and normalize the configured fields after construction."""
        if type(self.reveal_answer) is not bool:
            raise ValueError("reveal_answer must be a boolean")
        if type(self.step_tolerance) is not int or self.step_tolerance < 0:
            raise ValueError("step_tolerance must be a nonnegative integer")

    @classmethod
    def from_record(cls, values):
        """Read task settings, ignoring the obsolete profile label."""
        values = dict(values)
        values.pop("profile", None)
        return cls(**values)

    def input(self, case):
        """Apply the reference-answer visibility policy to the case."""
        if self.reveal_answer and case.reference_answer is None:
            raise ValueError(f"Reference task answer unavailable for {case.id}")
        return case.visible(self.reveal_answer)

    @staticmethod
    def normalize(actor, aliases):
        """Resolve an actor name through the dataset's explicit aliases."""
        name = (actor or "").strip()
        return aliases.get(name, name)

    def actor_hit(self, predicted, accepted, aliases):
        """Who&When permits a normalized gold name within the prediction."""

        def norm(name):
            value = self.normalize(name, aliases)
            if self.version != self.WHOWHEN:
                return value
            value = value.casefold()
            return "orchestrator" if "orchestrator" in value else value

        pred = norm(predicted)
        if self.version == self.WHOWHEN:
            return any(g and g in pred for g in map(norm, accepted))
        return pred in {norm(a) for a in accepted}

    def validate(self, prediction, case, aliases):
        """Check whether a prediction names an eligible actor and event."""
        if not isinstance(prediction, Prediction):
            raise ValueError("Methods must return Prediction")
        if not isinstance(prediction.reason, str) or not isinstance(
            prediction.details, dict
        ):
            raise ValueError(
                "Prediction reason must be text and details must be a dictionary"
            )
        if any(
            value is not None and not isinstance(value, str)
            for value in (prediction.actor, prediction.event_id)
        ):
            raise ValueError("Prediction actor and event_id must be strings or None")
        dumps(prediction)
        if prediction.status == "abstained":
            return "abstained"
        if prediction.status != "ok":
            raise ValueError("Method status must be ok or abstained")
        actors = {
            self.normalize(e.actor, aliases) for e in case.events if e.attributable
        }
        if prediction.event_id not in {
            e.id for e in case.events if e.attributable
        } or not self.actor_hit(prediction.actor, actors, aliases):
            return "invalid_prediction"
        return "ok"

    def score(self, cases, labels, rows, aliases=None):
        """Score predictions against labels with the configured step tolerances."""
        aliases = aliases or {}
        by_id = {r["sample_id"]: r for r in rows}
        if len(by_id) != len(rows) or not set(by_id) <= {c.id for c in cases}:
            raise ValueError("Duplicate or unknown predictions")
        counts: Counter[str] = Counter()
        agent = step = joint = tolerant = 0
        distances = []
        for case in cases:
            row = by_id.get(case.id, {"status": "unfinished"})
            counts[row["status"]] += 1
            partial = (
                self.version == self.WHOWHEN and row["status"] == "invalid_prediction"
            )
            if row["status"] != "ok" and not partial:
                continue
            p = Prediction(**row["prediction"])
            if self.validate(p, case, aliases) != row["status"]:
                raise ValueError("Stored prediction is marked ok but invalid")
            gold = labels[case.id]
            accepted_actors = {gold.actor, *gold.accepted_actors}
            accepted_steps = {gold.event_id, *gold.accepted_event_ids}
            a = self.actor_hit(p.actor, accepted_actors, aliases)
            s = p.event_id in accepted_steps
            positions = {e.id: i for i, e in enumerate(case.events)}
            agent += a
            step += s
            joint += a and s
            if p.event_id not in positions:
                continue
            distance = min(
                abs(positions[p.event_id] - positions[step]) for step in accepted_steps
            )
            distances.append(distance)
            tolerant += distance <= self.step_tolerance
        n = len(cases)
        return {
            "n": n,
            "status_counts": dict(counts),
            "agent_correct": agent,
            "step_correct": step,
            "joint_correct": joint,
            "agent_accuracy": agent / n,
            "step_accuracy": step / n,
            "joint_accuracy": joint / n,
            "valid_prediction_rate": counts["ok"] / n,
            "step_mae": sum(distances) / len(distances) if distances else None,
            "step_mae_n": len(distances),
            **{
                f"step_within_{k}_accuracy": sum(d <= k for d in distances) / n
                for k in (1, 3, 5)
            },
            "step_tolerance": self.step_tolerance,
            "step_tolerance_unit": "event ordinal distance",
            "step_within_k_accuracy": tolerant / n,
            "scorer": self.version,
        }


def _score_repeats(dataset, task, rows, repeats, protocol_id):
    groups: list[list[dict]] = [[] for _ in range(repeats)]
    for row in rows:
        groups[row["repeat"]].append(row)
    scores = []
    for group in groups:
        metrics = task.score(
            dataset.cases, dataset.labels, group, dataset.actor_aliases
        )
        reported = fallbacks = with_evidence = 0
        for row in group:
            details = (row.get("prediction") or {}).get("details", {})
            summary = details.get("verification_summary")
            if not isinstance(summary, dict) or summary.get("schema_version") != 2:
                continue
            reported += 1
            fallbacks += summary.get("used_fallback") is True
            with_evidence += (
                summary.get("candidate_verification_has_criteria") is True
                and summary.get("local_research_has_counterfactuals") is True
            )
        if reported:
            metrics["falat_verification"] = {
                "reported_samples": reported,
                "samples_with_fallback": fallbacks,
                "samples_with_both_checks": with_evidence,
            }
        scores.append(metrics)
    return {
        "format_version": 1,
        "protocol_id": protocol_id,
        "repeats": scores,
    }
