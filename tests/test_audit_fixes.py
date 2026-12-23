"""Regression tests covering all findings from the EasyAttrib 0.3.0 audit."""

import io
import json
import random
import tempfile
import unittest
import zipfile
from contextlib import chdir, redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
import yaml
from test_falat import falat_responses
from test_whowhen_pro import record as whowhen_pro_record

from easyattrib import (
    A2P,
    AllAtOnce,
    BinarySearch,
    Case,
    Dataset,
    Event,
    Experiment,
    Label,
    ScriptedModel,
    SingleErrorTask,
    StepByStep,
    get_method,
    load_traceelephant,
    load_tracertraj,
    load_whowhen,
    load_whowhen_pro,
)
from easyattrib.cli import main
from easyattrib.configuration import prepare_from_config
from easyattrib.datasets import DatasetLoadError
from easyattrib.models import ParseError
from easyattrib.whowhen_pro import convert as convert_pro


class Capture:
    """Record model prompts and return scripted responses."""

    def __init__(self, responses, seed=7):
        """Initialize scripted responses and deterministic RNG."""
        self.responses = iter(responses)
        self.requests = []
        self.rng = random.Random(seed)

    def chat(self, messages, **parameters):
        """Record request and return next scripted reply."""
        self.requests.append((messages, parameters))
        return next(self.responses)


def invoke(*args, cwd):
    """Run CLI in-process and capture exit code, stdout, and stderr."""
    out, err = io.StringIO(), io.StringIO()
    with chdir(cwd), redirect_stdout(out), redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class AttributableEventMappingTests(unittest.TestCase):
    """Verify ECHO, StepByStep, and BinarySearch obey Event.attributable."""

    def test_echo_keeps_named_role_user_and_attributable_terminal_events(self):
        """Named experts with role=user and attributable terminal stay eligible."""
        case = Case(
            "Algorithm-Generated/14/sample",
            (
                Event(
                    "0",
                    "Primary_Expert",
                    "Initial plan",
                    role="assistant",
                    attributable=True,
                ),
                Event(
                    "1",
                    "Verification_Expert",
                    "Check result",
                    role="user",
                    attributable=True,
                ),
                Event(
                    "2",
                    "Computer_terminal",
                    "Exit code 1",
                    role="user",
                    attributable=True,
                ),
                Event("3", "user", "Follow-up prompt", role="user", attributable=False),
            ),
            question="Solve the task",
            reference_answer="42",
        )
        for mode in ("appendix", "expanded"):
            echo = get_method("echo", context_mode=mode)
            ctx = echo.prepare_context(case)
            eligible_ids = {case.events[idx].id for idx in ctx["eligible"]}
            scorer_ids = {e.id for e in case.events if e.attributable}
            assert eligible_ids == scorer_ids == {"0", "1", "2"}
            assert "Follow-up prompt" in ctx["text"]
            assert ctx["metadata"]["eligibility_source"] == "event.attributable"

    def test_whowhen_pro_final_answer_excluded_from_echo_step_and_binary(self):
        """Non-attributable __final_answer__ stays in context, never selectable."""
        case, label = convert_pro(whowhen_pro_record(), "text.jsonl")
        assert case.events[-1].id == "__final_answer__"
        assert not case.events[-1].attributable
        attributable_ids = {e.id for e in case.events if e.attributable}

        # ECHO excludes __final_answer__ from eligible while keeping it in context.
        echo = get_method("echo", context_mode="appendix")
        echo_ctx = echo.prepare_context(case)
        echo_ids = {case.events[idx].id for idx in echo_ctx["eligible"]}
        assert echo_ids == attributable_ids
        assert "__final_answer__" not in echo_ids
        assert "OBSERVED_OUTCOME" in echo_ctx["text"]
        assert echo_ctx["final_answer"] == "OBSERVED_OUTCOME"

        # StepByStep never queries __final_answer__ (3 attributable steps, not 4).
        step_ctx = Capture(["1. No\n2. Reason: fine"] * 3)
        step_pred = StepByStep().predict(case, step_ctx)
        assert step_pred.status == "abstained"
        assert len(step_ctx.requests) == 3

        # BinarySearch choosing lower half lands on last attributable event.
        bin_ctx = Capture(["lower half", "lower half", "lower half"])
        bin_pred = BinarySearch().predict(case, bin_ctx)
        assert bin_pred.status == "ok"
        assert bin_pred.event_id in attributable_ids
        assert bin_pred.event_id != "__final_answer__"
        assert SingleErrorTask().validate(bin_pred, case, {}) == "ok"
        assert any("OBSERVED_OUTCOME" in str(req) for req in bin_ctx.requests)
        assert label.event_id in attributable_ids
        for method in (AllAtOnce(), A2P()):
            trace = method.format_trace(case)
            assert "Context only (ineligible)" in trace
            assert "OBSERVED_OUTCOME" in trace
            assert "Step 3 -" not in trace
            assert "Step 2 -" in trace


class WhoWhenReferenceAnswerTests(unittest.TestCase):
    """Verify Hand-Crafted groundtruth and Algorithm-Generated ground_truth loading."""

    def test_groundtruth_and_ground_truth_both_populate_reference_answer(self):
        """Both Who&When spellings load reference_answer and obey reveal_answer."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hc = {
                "question": "Hand-crafted Q",
                "history": [
                    {"role": "Orchestrator", "content": "plan"},
                    {"role": "WebSurfer", "content": "wrong step"},
                ],
                "mistake_agent": "WebSurfer",
                "mistake_step": "1",
                "mistake_reason": "SECRET_HC_REASON",
                "groundtruth": "HC_REF_ANSWER",
            }
            ag = {
                "question": "Algo-generated Q",
                "history": [
                    {"name": "ExpertA", "role": "assistant", "content": "step 0"},
                    {"name": "ExpertB", "role": "user", "content": "step 1"},
                ],
                "mistake_agent": "ExpertB",
                "mistake_step": 1,
                "mistake_reason": "SECRET_AG_REASON",
                "ground_truth": "AG_REF_ANSWER",
            }
            (root / "Hand-Crafted").mkdir()
            (root / "Algorithm-Generated").mkdir()
            (root / "Hand-Crafted" / "1.json").write_text(
                json.dumps(hc), encoding="utf-8"
            )
            (root / "Algorithm-Generated" / "1.json").write_text(
                json.dumps(ag), encoding="utf-8"
            )

            dataset = load_whowhen(root)
            by_prefix = {c.id.split("/")[0]: c for c in dataset.cases}
            assert by_prefix["Hand-Crafted"].reference_answer == "HC_REF_ANSWER"
            assert by_prefix["Algorithm-Generated"].reference_answer == "AG_REF_ANSWER"

            for subset_name, ref_answer, secret in (
                ("Hand-Crafted", "HC_REF_ANSWER", "SECRET_HC_REASON"),
                ("Algorithm-Generated", "AG_REF_ANSWER", "SECRET_AG_REASON"),
            ):
                case = by_prefix[subset_name]
                revealed = SingleErrorTask(reveal_answer=True).input(case)
                hidden = SingleErrorTask(reveal_answer=False).input(case)
                assert revealed.reference_answer == ref_answer
                assert hidden.reference_answer is None

                for method, replies in (
                    (
                        AllAtOnce(),
                        [
                            "Agent Name: WebSurfer\nStep Number: 1\n"
                            "Reason for Mistake: err"
                        ],
                    ),
                    (
                        A2P(),
                        [
                            "Agent Name: WebSurfer\nStep Number: 1\n"
                            "Reason for Mistake: err"
                        ],
                    ),
                    (StepByStep(), ["1. Yes\n2. Reason: err"]),
                    (BinarySearch(), ["lower half"]),
                ):
                    ctx_on = Capture(replies)
                    method.predict(revealed, ctx_on)
                    prompt_on = str(ctx_on.requests[0][0])
                    assert ref_answer in prompt_on
                    assert secret not in prompt_on

                    ctx_off = Capture(replies)
                    method.predict(hidden, ctx_off)
                    prompt_off = str(ctx_off.requests[0][0])
                    assert ref_answer not in prompt_off
                    assert secret not in prompt_off

                echo = get_method("echo")
                echo_on = echo.build_messages(
                    echo.prepare_context(revealed), "general", "step"
                )
                echo_off = echo.build_messages(
                    echo.prepare_context(hidden), "general", "step"
                )
                assert ref_answer in str(echo_on)
                assert secret not in str(echo_on)
                assert ref_answer not in str(echo_off)
                assert secret not in str(echo_off)


class TracerTrajSplitAndStepTests(unittest.TestCase):
    """Verify ZIP/dir parity, train exclusion, and strict source step numbering."""

    def _row(self, step_a=11, step_b=24, *, with_step=True):
        h0 = {"name": "A", "role": "assistant", "content": "first"}
        h1 = {"name": "B", "role": "assistant", "content": "second"}
        if with_step:
            h0["step"] = step_a
            h1["step"] = step_b
        return {
            "question": "Q",
            "history": [h0, h1],
            "mistake_agent": "B",
            "mistake_step": str(step_b if with_step else 1),
            "ground_truth": "ans",
        }

    def test_zip_and_extracted_directory_produce_identical_test_sample_ids(self):
        """Unzipping a TracerTraj release archive yields the exact same test set."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "release.zip"
            test_row = self._row()
            train_row = {**self._row(), "question_ID": "train-0"}
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("domain/test.jsonl", json.dumps(test_row) + "\n")
                zf.writestr("domain/train.jsonl", json.dumps(train_row) + "\n")
                zf.writestr("MANIFEST.json", json.dumps({"release": "v1"}))

            extracted = root / "extracted"
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(extracted)

            from_zip = load_tracertraj(archive)
            from_dir = load_tracertraj(extracted)
            assert [c.id for c in from_zip.cases] == [c.id for c in from_dir.cases]
            assert len(from_dir.cases) == 1
            assert from_dir.provenance["selected_split"] == "test"
            assert from_dir.provenance["step_numbering"] == "native_source_step"
            assert "domain/train.jsonl" in from_dir.provenance["skipped_files"]
            assert "MANIFEST.json" in from_dir.provenance["skipped_files"]

    def test_train_only_directory_is_rejected(self):
        """A directory with only training split files raises an explicit error."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "math").mkdir()
            (root / "math" / "train.jsonl").write_text(
                json.dumps(self._row()) + "\n", encoding="utf-8"
            )
            with pytest.raises(
                ValueError, match="non-test split files without test files"
            ):
                load_tracertraj(root)

    def test_release_roots_keep_archive_ids_and_ignore_latest_in_split_names(self):
        """Wrappers, direct roots and manifests preserve the official ID namespace."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            release = "agentracer-data-v1.0.0"
            archive = root / "release.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                for split in ("test", "train"):
                    zf.writestr(
                        f"{release}/latest/{split}.jsonl", json.dumps(self._row())
                    )
                zf.writestr(
                    f"{release}/MANIFEST.json", json.dumps({"release": release})
                )
                zf.extractall(root / "unzipped")
            expected = f"{release}/latest/test/0"
            for path in (archive, root / "unzipped", root / "unzipped" / release):
                dataset = load_tracertraj(path)
                assert list(dataset.labels) == [expected]
                assert dataset.subset(["latest/test/0"]).cases[0].id == expected

    def test_whowhen_json_without_native_step_rejected_under_source_mode(self):
        """Missing history[*].step raises instead of falling back to ordinal."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "whowhen.json"
            path.write_text(json.dumps(self._row(with_step=False)), encoding="utf-8")
            with pytest.raises(DatasetLoadError) as caught:
                load_tracertraj(path)
            assert "history[*].step" in caught.value.anomalies[0]["error"]
            # Explicit ordinal opt-in succeeds and records the numbering convention.
            ordinal = load_tracertraj(path, step_mode="ordinal")
            assert ordinal.provenance["step_numbering"] == "zero_based_ordinal"
            assert ordinal.provenance["selected_split"] == "explicit_file"


class ResponseParserAndFalatTests(unittest.TestCase):
    """Verify markdown, punctuation, correction, conflict, and FALAT checks."""

    def setUp(self):
        """Create a three-event test case."""
        self.case = Case(
            "p",
            (
                Event("e0", "Planner", "step 0"),
                Event("e1", "Solver", "step 1"),
                Event("e2", "Reporter", "step 2"),
            ),
            question="Q",
        )

    def test_all_at_once_and_a2p_markdown_blank_reason_and_correction(self):
        """Only A2P requires an explanation. Final self-correction wins."""
        markdown = (
            "**Agent Name:** **Solver**\n"
            "**Step Number:** **1**\n"
            "**Reason for Mistake:** Wrong addition."
        )
        blank_reason = "Agent Name: Solver\nStep Number: 1\nReason for Mistake:   \n   "
        corrected = (
            "Initial thought:\n"
            "Agent Name: Planner\n"
            "Step Number: 0\n"
            "Reason for Mistake: Maybe planner.\n\n"
            "Actually, looking closer:\n"
            "**Agent Name:** Solver\n"
            "**Step Number:** 1\n"
            "**Reason for Mistake:** Solver miscalculated."
        )
        for method in (AllAtOnce(), A2P()):
            p = method.parse(markdown, self.case)
            assert (p.actor, p.event_id, p.reason) == (
                "Solver",
                "e1",
                "Wrong addition.",
            )

            if isinstance(method, A2P):
                with pytest.raises(ParseError):
                    method.parse(blank_reason, self.case)
            else:
                assert method.parse(blank_reason, self.case).event_id == "e1"

            p_corr = method.parse(corrected, self.case)
            assert (p_corr.actor, p_corr.event_id) == ("Solver", "e1")
            assert "miscalculated" in p_corr.reason

    def test_step_by_step_markdown_and_all_unparsed_reporting(self):
        """StepByStep parses bold **1. Yes** and reports total parse failures."""
        bold_yes = "**1. Yes**\n**2. Reason:** Wrong calculation."
        ctx = Capture([bold_yes])
        pred = StepByStep().predict(self.case, ctx)
        assert pred.status == "ok"
        assert (pred.actor, pred.event_id) == ("Planner", "e0")
        assert "Wrong calculation" in pred.reason

        # Continue mode tries every eligible step before reporting parse failure.
        bad_ctx = Capture(["garbage"] * 3)
        with pytest.raises(ParseError, match="All 3 step responses failed"):
            StepByStep().predict(self.case, bad_ctx)
        assert len(bad_ctx.requests) == 3

        # Genuine "1. No" abstention reports all_responses_unparsed=False.
        no_ctx = Capture(["1. No\n2. Reason: fine"] * 3)
        no_pred = StepByStep().predict(self.case, no_ctx)
        assert no_pred.status == "abstained"
        assert no_pred.details["all_responses_unparsed"] is False
        assert no_pred.details["valid_decisions"] == 3

    def test_incomplete_corrections_cannot_supply_fields_to_other_blocks(self):
        """AAO keeps the last partial block, A2P the last complete block."""
        broken = (
            "Agent Name: Planner\nStep Number: 0\nCorrection:\n"
            "Agent Name: Solver\nReason for Mistake: arithmetic"
        )
        with pytest.raises(ParseError):
            A2P().parse(broken, self.case)
        reply = (
            "Agent Name: Reporter\nStep Number: 2\nReason for Mistake: final\n" + broken
        )
        prediction = A2P().parse(reply, self.case)
        assert (prediction.actor, prediction.event_id, prediction.reason) == (
            "Reporter",
            "e2",
            "final",
        )
        for text in (broken, reply):
            partial = AllAtOnce().parse(text, self.case)
            assert (partial.actor, partial.event_id) == ("Solver", None)

    def test_whowhen_independent_fields(self):
        """Missing or incorrect fields do not erase the other axis."""
        from dataclasses import asdict

        from easyattrib.schema import Label
        from easyattrib.task import SingleErrorTask

        task = SingleErrorTask(version=SingleErrorTask.WHOWHEN)
        for text, expected in (
            (
                "Agent Name: (the SOLVER)\n, Step Number: (1)\n, Reason for Mistake: x",
                (1, 1),
            ),
            ("Agent Name: Solver, Step Number: 99", (1, 0)),
            ("Step Number: 1", (0, 1)),
            ("Agent Name: Unknown, Step Number: 1", (0, 1)),
            ("Agent Name: Solver", (1, 0)),
        ):
            p = AllAtOnce().parse(text, self.case)
            row = {
                "sample_id": self.case.id,
                "prediction": asdict(p),
                "status": task.validate(p, self.case, {}),
            }
            metrics = task.score(
                [self.case], {self.case.id: Label("Solver", "e1")}, [row]
            )
            assert (metrics["agent_correct"], metrics["step_correct"]) == expected
            assert metrics["joint_correct"] == int(all(expected))

    def test_binary_search_contradictory_both_halves_handling(self):
        """Both-halves reply raises under error mode and flags ambiguity in random."""
        contradiction = "lower half, because the upper half is correct."
        strict = BinarySearch(ambiguous_response="error")
        with pytest.raises(ParseError, match="both upper half and lower half"):
            strict.predict(self.case, Capture([contradiction]))

        compat = BinarySearch(ambiguous_response="random")
        pred = compat.predict(self.case, Capture([contradiction, "lower half"]))
        assert pred.event_id == "e1"
        assert pred.details["decisions"][0]["ambiguous"] is True
        assert pred.details["decisions"][0]["both_halves_mentioned"] is True
        assert pred.details["both_halves_decisions"] == 1

    def test_falat_rejects_minimal_step_only_verification_and_records_fallbacks(self):
        """Bare {"step": 0} verification cannot appear as clean completion."""
        responses = falat_responses()
        responses[4] = json.dumps({"step": 0})
        responses[5] = json.dumps({"step": 0})
        case = Case("f", (Event("e0", "A", "action"),), question="Task")
        pred = get_method("falat", parse_retries=0).predict(case, Capture(responses))
        assert pred.event_id == "e0"
        stages = {fb["stage"] for fb in pred.details["fallbacks"]}
        assert stages == {"candidate_verification", "local_research"}
        summary = pred.details["verification_summary"]
        assert summary["candidate_verification_completed"] is False
        assert summary["local_research_completed"] is False
        assert summary["used_fallback"] is True
        assert pred.reason.strip() != ""

    def test_falat_validates_evidence_before_marking_stages_complete(self):
        """Empty evidence triggers fallback; a genuine negative test is evidence."""
        case = Case("f", (Event("e0", "A", "action"),), question="Task")
        for valid in (False, True):
            responses = falat_responses()
            selected = json.loads(responses[4])
            selected["selected_candidate"].update(
                error_independence=True if valid else [],
                counterfactual_sufficiency=False,
                temporal_precedence=True,
            )
            local = json.loads(responses[5])
            local["counterfactual_tests"] = [
                {"step": 0, "passes": False, "reasoning": "insufficient"}
                if valid
                else {}
            ]
            responses[4:] = [json.dumps(selected), json.dumps(local)]
            result = get_method("falat", parse_retries=0).predict(
                case, Capture(responses)
            )
            summary = result.details["verification_summary"]
            assert summary["candidate_verification_has_criteria"] is valid
            assert summary["local_research_has_counterfactuals"] is valid
            assert summary["used_fallback"] is not valid
            dataset = Dataset("tiny", "1", (case,), {"f": Label("A", "e0")})
            with tempfile.TemporaryDirectory() as tmp:
                run = Experiment(
                    dataset,
                    get_method("falat", parse_retries=0),
                    ScriptedModel(responses),
                )
                table = run.run(Path(tmp) / "run", progress=False).table()[0]
                assert table["falat_reported_samples"] == 1
                assert table["falat_samples_with_both_checks"] == int(valid)
                assert table["falat_samples_with_fallback"] == int(not valid)


class BadDataAndOperationalTests(unittest.TestCase):
    """Verify bad-data isolation, subset metadata, random, doctor, and retry hints."""

    def test_pro_nested_bad_record_and_unicode_line_separator(self):
        """Nested invalid fields preserve surrounding JSONL records and line numbers."""
        first = whowhen_pro_record()
        first["task"] = {"query": "A\u2028B"}
        rows = [first, {**first, "id": "bad", "task": None}, {**first, "id": "third"}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "text.jsonl"
            path.write_text(
                "\n".join(json.dumps(row, ensure_ascii=False) for row in rows),
                encoding="utf-8",
            )
            dataset = load_whowhen_pro(path, on_error="exclude")
            assert len(dataset.cases) == 2
            assert dataset.cases[0].question == "A\u2028B"
            assert dataset.provenance["excluded"][0]["line"] == 2
            with pytest.raises(DatasetLoadError, match="task must be"):
                load_whowhen_pro(path)

    def test_run_summary_counts_all_unparsed_as_failed(self):
        """A run with no valid step judgements reports a failed sample."""
        case = Case("s", (Event("a", "A", "first"),))
        dataset = Dataset("tiny", "1", (case,), {"s": Label("A", "a")})
        with tempfile.TemporaryDirectory() as tmp:
            exp = Experiment(dataset, StepByStep(), ScriptedModel(["unclear"]))
            result = exp.run(Path(tmp) / "run", progress=False)
            assert result.predictions()[0]["status"] == "parse_failed"
            state = exp.status(display=False)
            assert state["failed_samples"] == 1
            assert state["abstained_samples"] == 0

    def _valid_row(self, qid="q0"):
        return {
            "question_ID": qid,
            "question": "Q",
            "history": [{"name": "A", "role": "assistant", "step": 0, "content": "x"}],
            "mistake_agent": "A",
            "mistake_step": 0,
        }

    def test_jsonl_middle_bad_line_and_null_array_item_handled_with_locations(self):
        """Bad JSONL lines and null array items are excluded with locations."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jsonl = root / "mixed.jsonl"
            jsonl.write_text(
                json.dumps(self._valid_row("a"))
                + "\n{not valid json\n"
                + json.dumps(self._valid_row("b"))
                + "\n",
                encoding="utf-8",
            )
            with pytest.raises(DatasetLoadError) as strict:
                load_whowhen(jsonl, on_error="raise")
            assert strict.value.anomalies[0]["line"] == 2
            assert "mixed.jsonl:2" in strict.value.anomalies[0]["error"]

            excluded = load_whowhen(jsonl, on_error="exclude")
            assert [c.id for c in excluded.cases] == ["mixed/a", "mixed/b"]
            assert excluded.provenance["excluded"][0]["line"] == 2

            arr = root / "with_null.json"
            arr.write_text(
                json.dumps([self._valid_row("a"), None, self._valid_row("b")]),
                encoding="utf-8",
            )
            with pytest.raises(DatasetLoadError) as strict_null:
                load_whowhen(arr, on_error="raise")
            assert "NoneType" in strict_null.value.anomalies[0]["error"]

            excluded_null = load_whowhen(arr, on_error="exclude")
            assert [c.id for c in excluded_null.cases] == ["with_null/a", "with_null/b"]

            # Who&When Pro bad middle JSONL line
            pro_jsonl = root / "text.jsonl"
            pro_row = whowhen_pro_record()
            pro_jsonl.write_text(json.dumps(pro_row) + "\n{bad\n", encoding="utf-8")
            pro_data = load_whowhen_pro(pro_jsonl, on_error="exclude")
            assert len(pro_data.cases) == 1
            assert pro_data.provenance["excluded"][0]["line"] == 2

    def test_traceelephant_missing_step_records_excluded_in_directory_mode(self):
        """Missing step_records.json in extracted directory becomes an anomaly."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good"
            bad = root / "missing_steps"
            good.mkdir()
            bad.mkdir()
            meta = {"task_instruction": "Q", "mistake_agent": "A", "mistake_step": 1}
            (good / "trace_metadata.json").write_text(
                json.dumps(meta), encoding="utf-8"
            )
            (good / "step_records.json").write_text(
                json.dumps(
                    [{"step_id": 1, "agent_name": "A", "input": {}, "output": {}}]
                ),
                encoding="utf-8",
            )
            (bad / "trace_metadata.json").write_text(json.dumps(meta), encoding="utf-8")

            data = load_traceelephant(root, on_error="exclude")
            assert [c.id for c in data.cases] == ["good"]
            assert data.provenance["excluded"][0]["id"] == "missing_steps"
            assert "step_records.json" in data.provenance["excluded"][0]["error"]
            with pytest.raises(DatasetLoadError):
                load_traceelephant(root, on_error="raise")

    def test_cli_dataset_load_error_prints_anomalies_and_no_invalid_config_advice(self):
        """CLI prepare shows anomalies without suggesting dataset.on_error."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = {**self._valid_row("bad1"), "mistake_step": 99}
            (root / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
            cfg = root / "exp.yaml"
            cfg.write_text(
                yaml.safe_dump({"dataset": {"name": "whowhen", "path": "bad.json"}}),
                encoding="utf-8",
            )
            code, out, err = invoke("prepare", "-c", "exp.yaml", "--json", cwd=root)
            assert code == 2
            doc = json.loads(out)
            assert doc["total_anomalies"] == 1
            assert doc["anomalies"][0]["id"] == "bad/bad1"
            assert "do not accept dataset.on_error" in doc["error"]["hint"]
            assert "bad/bad1" in err

    def test_subset_provenance_matches_selected_cases_and_preserves_source_count(self):
        """Subsets keep selected_sample_ids consistent and save source count."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.json").write_text(
                json.dumps(self._valid_row("1")), encoding="utf-8"
            )
            (root / "b.json").write_text(
                json.dumps(self._valid_row("2")), encoding="utf-8"
            )
            (root / "c.json").write_text(
                json.dumps(self._valid_row("3")), encoding="utf-8"
            )

            limited = prepare_from_config(
                {"dataset": {"name": "whowhen", "path": ".", "limit": 2}},
                base_dir=root,
            )
            assert [c.id for c in limited.cases] == ["a/1", "b/2"]
            assert limited.provenance["selected_sample_ids"] == ["a/1", "b/2"]
            assert limited.provenance["source_sample_count"] == 3

            chained = limited.subset(["b/2"])
            assert chained.provenance["selected_sample_ids"] == ["b/2"]
            assert chained.provenance["source_sample_count"] == 3
            # Parent provenance is not mutated.
            assert limited.provenance["selected_sample_ids"] == ["a/1", "b/2"]

            by_ids = prepare_from_config(
                {
                    "dataset": {
                        "name": "whowhen",
                        "path": ".",
                        "sample_ids": ["c/3", "a/1"],
                    }
                },
                base_dir=root,
            )
            assert by_ids.provenance["selected_sample_ids"] == ["c/3", "a/1"]
            assert by_ids.provenance["source_sample_count"] == 3

    def test_random_experiment_template_runs_without_filling_model_placeholder(self):
        """A newly generated --method random experiment runs with zero model calls."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            assert invoke("init", "proj", cwd=root)[0] == 0
            proj = root / "proj"
            assert (
                invoke(
                    "experiment",
                    "new",
                    "rand-exp",
                    "--dataset",
                    "whowhen",
                    "--method",
                    "random",
                    cwd=proj,
                )[0]
                == 0
            )
            data_file = proj / "sample.json"
            data_file.write_text(json.dumps(self._valid_row("1")), encoding="utf-8")
            cfg_path = proj / "rand-exp.yaml"
            cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
            assert "model" not in cfg
            cfg["dataset"] = {"name": "whowhen", "path": "./sample.json"}
            cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

            code, out, err = invoke("run", "-c", "rand-exp.yaml", "--json", cwd=proj)
            assert code == 0, err
            doc = json.loads(out)
            assert doc["usage"]["api_attempts"] == 0

    def test_doctor_checks_local_dataset_path_existence_and_shape(self):
        """Doctor fails on missing local dataset.path and reports check scope."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "missing.yaml"
            cfg.write_text(
                yaml.safe_dump(
                    {
                        "dataset": {"name": "whowhen", "path": "./does_not_exist.json"},
                        "method": "random",
                        "output": "./runs/missing",
                    }
                ),
                encoding="utf-8",
            )
            code, out, _ = invoke("doctor", "-c", "missing.yaml", "--json", cwd=root)
            assert code == 3
            doc = json.loads(out)
            by_name = {c["check"]: c for c in doc["checks"]}
            assert by_name["dataset"]["ok"] is False
            assert "not found" in by_name["dataset"]["detail"]

            # Automatic dataset config reports syntax-only scope clearly.
            auto_cfg = root / "auto.yaml"
            auto_cfg.write_text(
                yaml.safe_dump(
                    {
                        "dataset": {"name": "whowhen", "limit": 1},
                        "method": "random",
                        "output": "./runs/auto",
                    }
                ),
                encoding="utf-8",
            )
            code, out, _ = invoke("doctor", "-c", "auto.yaml", "--json", cwd=root)
            assert code == 0
            by_name = {c["check"]: c for c in json.loads(out)["checks"]}
            assert "config syntax checked" in by_name["dataset"]["detail"]

    def test_cli_parse_failed_guidance_explains_deterministic_replay(self):
        """parse_failed keeps deterministic replay; CLI explains no new calls."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = Case("c1", (Event("e0", "A", "x"),), question="Q")
            dataset = Dataset("tiny", "1", (case,), {"c1": Label("A", "e0")})
            model = ScriptedModel(
                [
                    "unparseable reply",
                    "Agent Name: A\nStep Number: 0\nReason for Mistake: ok",
                ]
            )
            run_dir = root / "run"
            exp = Experiment(dataset, AllAtOnce(), model)
            first = exp.run(run_dir, progress=False)
            assert first.predictions()[0]["status"] == "parse_failed"
            assert first.usage()["api_attempts"] == 1

            # Deterministic replay: retry_failed reuses completed bad response.
            second = exp.run(run_dir, resume=True, retry_failed=True, progress=False)
            assert second.predictions()[0]["status"] == "parse_failed"
            assert second.usage()["api_attempts"] == 1

            # CLI resume distinguishes completed-response from transport failures.
            code, out, err = invoke("resume", str(run_dir), "--json", cwd=root)
            assert code == 3
            doc = json.loads(out)
            recovery = doc["recovery"]
            assert len(recovery) == 1
            assert recovery[0]["kind"] == "completed_response_failure"
            assert recovery[0]["makes_new_model_calls"] is False
            assert "will NOT make new model calls" in recovery[0]["message"]
            assert "Retry transport/model failures" not in err


if __name__ == "__main__":
    unittest.main()
