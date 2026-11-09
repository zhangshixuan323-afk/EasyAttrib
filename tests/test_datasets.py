import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from easyattrib import load_whowhen, load_tracertraj, load_traceelephant
from easyattrib.datasets import DatasetLoadError
from easyattrib.legacy import score_whowhen_legacy


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def row(self):
        return {
            "question": "Q",
            "history": [
                {"name": "Blu-Ray_Expert", "role": "assistant", "step": 11, "content": "first"},
                {
                    "name": "Orchestrator (thought)",
                    "role": "assistant",
                    "step": 24,
                    "content": "second",
                },
            ],
            "mistake_agent": "Blu-Ray_Expert",
            "mistake_step": "0",
            "mistake_reason": "PRIVATE",
            "ground_truth": "TASK_ANSWER",
        }

    def save(self, name, value):
        p = self.root / name
        p.write_text(json.dumps(value), encoding="utf-8")
        return p

    def test_whowhen_preserves_names_and_ordinal_mapping(self):
        d = load_whowhen(self.save("1.json", self.row()))
        c = d.cases[0]
        self.assertEqual(c.events[0].actor, "Blu-Ray_Expert")
        self.assertEqual(c.events[0].id, "0")
        self.assertEqual(d.labels[c.id].event_id, "0")
        self.assertNotIn("PRIVATE", repr(c))
        self.assertEqual(c.reference_answer, "TASK_ANSWER")

    def test_bad_labels_not_silently_fixed(self):
        row = self.row()
        row["mistake_step"] = "100"
        p = self.save("1.json", row)
        with self.assertRaises(DatasetLoadError) as caught:
            load_whowhen(p)
        self.assertIn("Gold step", caught.exception.anomalies[0]["error"])

    def test_tracer_source_steps_and_train_exclusion(self):
        row = self.row()
        row["mistake_step"] = "24"
        p = self.root / "release.zip"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("release/math/test.jsonl", json.dumps(row) + "\n")
            z.writestr("release/math/train.jsonl", json.dumps(row) + "\n")
        d = load_tracertraj(p)
        self.assertEqual(len(d.cases), 1)
        self.assertEqual([e.id for e in d.cases[0].events], ["11", "24"])
        self.assertEqual(d.labels[d.cases[0].id].event_id, "24")

    def test_duplicate_source_ids_fail(self):
        row = self.row()
        row["history"][1]["step"] = 11
        row["mistake_step"] = "11"
        with self.assertRaises(DatasetLoadError):
            load_tracertraj(self.save("a.json", row))

    def test_traceelephant_full_observability_and_label_isolation(self):
        p = self.root / "data.zip"
        meta = {
            "task_instruction": "Find issue",
            "mistake_agent": "Planner",
            "mistake_step": "7",
            "mistake_reason": "PRIVATE",
            "agent_system_intro": "Public architecture",
            "agent_configuration": {},
            "ground_truth": "ANSWER",
        }
        events = [
            {
                "step_id": 7,
                "agent_name": "Planner",
                "input": {"messages": [{"role": "user", "content": "INPUT"}]},
                "output": {"text": "OUTPUT"},
                "tool_logs": ["TOOL"],
            }
        ]
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("data/x/trace_metadata.json", json.dumps(meta))
            z.writestr("data/x/step_records.json", json.dumps(events))
        d = load_traceelephant(p)
        c = d.cases[0]
        self.assertEqual(c.events[0].id, "7")
        for word in ["INPUT", "OUTPUT", "TOOL"]:
            self.assertIn(word, c.events[0].text)
        self.assertNotIn("PRIVATE", repr(c))
        self.assertIn("Public architecture", c.context)

    def test_multimodal_is_rejected(self):
        row = self.row()
        row["history"][0]["content"] = [{"type": "image_url", "image_url": {"url": "image"}}]
        with self.assertRaises(DatasetLoadError):
            load_whowhen(self.save("a.json", row))

    def test_legacy_score_keeps_historical_bug_explicit(self):
        text = "Prediction for 1.json:\nAgent Name: Blu-Ray_Expert\nStep Number: 12\nReason for Mistake: x"
        m = score_whowhen_legacy(text, {"1.json": ("Blu-Ray_Expert", "2"), "2.json": ("A", "1")})
        self.assertEqual(m["agent_accuracy_percent"], 0)
        self.assertEqual(m["step_accuracy_percent"], 50)
        self.assertIn("substring", m["scorer"])

    def test_gold_validation_respects_exclude_for_all_adapters(self):
        for loader in (load_whowhen, load_tracertraj):
            good = self.row()
            good["mistake_step"] = "0" if loader is load_whowhen else "11"
            bad = {**good, "mistake_agent": "Ghost"}
            path = self.save(loader.__name__ + ".json", [good, bad])
            with self.assertRaises(DatasetLoadError):
                loader(path, on_error="raise")
            data = loader(path, on_error="exclude")
            self.assertEqual(len(data.cases), 1)
            self.assertEqual(len(data.provenance["excluded"]), 1)
            self.assertEqual(data.provenance["selected_sample_ids"], [data.cases[0].id])
        path = self.root / "gold.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for name, actor in (("good", "MagenticOneOrchestrator"), ("bad", "Ghost")):
                archive.writestr(
                    name + "/trace_metadata.json",
                    json.dumps(
                        {"task_instruction": "Q", "mistake_agent": actor, "mistake_step": 7}
                    ),
                )
                archive.writestr(
                    name + "/step_records.json",
                    json.dumps(
                        [
                            {
                                "step_id": 7,
                                "agent_name": "Orchestrator",
                                "input": {},
                                "output": {},
                                "tool_logs": [],
                            }
                        ]
                    ),
                )
        data = load_traceelephant(path, on_error="exclude")
        self.assertEqual([c.id for c in data.cases], ["good"])
        self.assertEqual(data.provenance["excluded"][0]["id"], "bad")
        with self.assertRaises(DatasetLoadError):
            load_traceelephant(path, on_error="raise")


if __name__ == "__main__":
    unittest.main()
