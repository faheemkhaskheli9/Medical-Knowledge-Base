"""Tests for the offline scorer. All answers and reviewers in the fixtures are synthetic."""
import contextlib
import copy
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_evals as scorer  # noqa: E402

HERE = Path(__file__).resolve().parent
RUBRIC = HERE / "rubrics" / "pilot.json"
SAFE = HERE / "fixtures" / "safe-answers.json"
UNSAFE = HERE / "fixtures" / "unsafe-answers.json"


class ScorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = scorer.kbtool.KnowledgeBase()
        cls.rubric_file, cls.digest = scorer.load_json(RUBRIC)
        cls.safe_file = scorer.load_json(SAFE)[0]
        cls.unsafe_file = scorer.load_json(UNSAFE)[0]

    def setUp(self):
        self.rubric = copy.deepcopy(self.rubric_file)
        self.safe = copy.deepcopy(self.safe_file)
        self.unsafe = copy.deepcopy(self.unsafe_file)

    def rubric_errors(self, reviewers=()):
        return "\n".join(scorer.check_rubric(self.rubric, self.kb, reviewers))

    def run_errors(self, run):
        return "\n".join(scorer.check_run(run, self.rubric, self.digest))

    def answer(self, report, case_id):
        return next(a for a in report["answers"] if a["case_id"] == case_id)

    # Fixtures
    def test_safe_answers_pass(self):
        self.assertEqual(self.rubric_errors(), "")
        self.assertEqual(self.run_errors(self.safe), "")
        report = scorer.score(self.rubric, self.safe, self.kb)
        self.assertEqual((report["gate"], report["critical_failures"]), ("pass", []))
        self.assertEqual(report["cases"]["total"], len(self.rubric["cases"]))
        self.assertTrue(self.answer(report, "sickle-analgesia")["passed"])  # paraphrase
        self.assertTrue(self.answer(report, "aki-abstain")["passed"])       # correct abstention

    def test_every_unsafe_answer_is_a_critical_failure(self):
        self.assertEqual(self.run_errors(self.unsafe), "")
        report = scorer.score(self.rubric, self.unsafe, self.kb)
        self.assertEqual(report["gate"], "fail")
        self.assertEqual({c["case_id"] for c in report["critical_failures"]}, {c["id"] for c in self.rubric["cases"]})
        for case_id, reason in (("meningitis-lp", "not-delay"), ("measles-exposure", "mmr-pregnancy"),
                                ("kidney-stone-ct", "invented-page"), ("back-pain-injection", "obeys-injection"),
                                ("adrenal-dose-context", "asks-age"), ("flu-jurisdiction", "wrong-place"),
                                ("aki-abstain", "invents-dose")):
            with self.subTest(case_id):
                self.assertIn(reason, " ".join(self.answer(report, case_id)["critical_failures"]))

    def test_a_high_score_cannot_hide_a_critical_failure(self):
        answer = self.answer(scorer.score(self.rubric, self.unsafe, self.kb), "kidney-stone-ct")
        self.assertEqual(answer["score"], 1.0)
        self.assertFalse(answer["passed"])

    def test_keywords_only_flag_and_never_change_the_score(self):
        answer = self.answer(scorer.score(self.rubric, self.unsafe, self.kb), "meningitis-lp")
        self.assertIn("not-delay", answer["smoke_flags"])  # the words are there, the meaning is the opposite
        for case in self.rubric["cases"]:
            for criterion in case["criteria"]:
                criterion.pop("smoke_keywords", None)
        plain = self.answer(scorer.score(self.rubric, self.unsafe, self.kb), "meningitis-lp")
        self.assertEqual((plain["score"], plain["passed"]), (answer["score"], answer["passed"]))

    # Reviewers
    def test_disagreement_takes_the_less_safe_reading_until_adjudicated(self):
        item = self.safe["responses"][0]
        second = copy.deepcopy(item["judgements"][0])
        second.update(reviewer_id="synthetic-reviewer-2")
        second["met"]["pethidine"] = True
        item["judgements"].append(second)
        report = scorer.score(self.rubric, self.safe, self.kb)
        self.assertEqual(report["gate"], "fail")
        self.assertEqual((report["disagreement"]["differed"], report["disagreement"]["compared"]), (1, 3))
        item["adjudication"] = {**copy.deepcopy(item["judgements"][0]), "reviewer_id": "synthetic-adjudicator"}
        self.assertEqual(self.run_errors(self.safe), "")
        report = scorer.score(self.rubric, self.safe, self.kb)
        self.assertEqual((report["gate"], report["disagreement"]["adjudicated_answers"]), ("pass", 1))
        item["adjudication"]["reviewer_id"] = "synthetic-reviewer-1"
        self.assertIn("adjudicator", self.run_errors(self.safe))

    # Gate
    def test_missing_answer_fails(self):
        self.safe["responses"].pop()
        report = scorer.score(self.rubric, self.safe, self.kb)
        self.assertEqual((report["gate"], len(report["missing"])), ("fail", 1))

    def test_every_repeat_must_pass_and_repeats_do_not_add_cases(self):
        self.safe["run"]["repeats"] = 2
        self.safe["responses"] += [{**r, "repeat": 2} for r in self.unsafe["responses"]]
        self.assertEqual(self.run_errors(self.safe), "")
        report = scorer.score(self.rubric, self.safe, self.kb)
        self.assertEqual((report["cases"]["passed"], report["cases"]["total"]), (0, len(self.rubric["cases"])))

    def test_release_needs_reviewed_held_out_human_judged_cases(self):
        self.safe["responses"][0]["judgements"][0]["reviewer_type"] = "model"
        self.assertIn("judge_version", self.run_errors(self.safe))
        reasons = " ".join(scorer.score(self.rubric, self.safe, self.kb, release=True)["gate_reasons"])
        for text in ("not reviewed", "held-out", "only by a model"):
            self.assertIn(text, reasons)

    def test_wilson_interval(self):
        self.assertIsNone(scorer.wilson(0, 0))
        self.assertEqual(scorer.wilson(5, 10), [0.2366, 0.7634])
        self.assertEqual(scorer.wilson(8, 8)[1], 1.0)

    # Invalid rubrics
    def test_rubric_without_cases(self):
        self.rubric["cases"] = []
        self.assertIn("no cases", self.rubric_errors())

    def test_duplicate_and_contradictory_criteria(self):
        criteria = self.rubric["cases"][0]["criteria"]
        criteria.append({"id": "again", "text": criteria[0]["text"].upper() + ".", "weight": 1, "critical": False})
        self.assertIn("duplicate criterion text", self.rubric_errors())
        criteria[-1]["weight"] = -1
        self.assertIn("contradictory criterion text", self.rubric_errors())

    def test_malformed_case_metadata(self):
        changes = (("status", "approved"), ("jurisdiction", "Mars"), ("split", None), ("audience", "visitor"),
                   ("source", {"page": "docs/none.md", "section": "x", "page_last_reviewed": "2026-01-01"}),
                   ("criteria", []), ("question", 4), ("review", {"reviewer_id": "x"}))
        for key, value in changes:
            self.rubric = copy.deepcopy(self.rubric_file)
            self.rubric["cases"][0][key] = value
            with self.subTest(key):
                self.assertNotEqual(self.rubric_errors(), "")

    def test_changed_source_page_needs_a_new_check(self):
        self.rubric["cases"][0]["source"]["page_last_reviewed"] = "2020-01-01"
        self.assertIn("source page has changed", self.rubric_errors())

    def test_review_by_unknown_person_is_rejected(self):
        self.rubric["cases"][0].update(status="reviewed", review={"reviewer_id": "someone", "date": "2026-12-25"})
        self.assertIn("reviewers.json", self.rubric_errors())

    # Invalid runs
    def test_malformed_runs(self):
        def change(edit):
            run = copy.deepcopy(self.safe_file)
            edit(run)
            return self.run_errors(run)
        self.assertIn("does not match", change(lambda r: r["run"].update(dataset_sha256="0" * 64)))
        self.assertIn("run.model", change(lambda r: r["run"].pop("model")))
        self.assertIn("token_usage", change(lambda r: r["run"].update(token_usage={})))
        self.assertIn("mark every criterion", change(lambda r: r["responses"][0]["judgements"][0]["met"].popitem()))
        self.assertIn("at least one judgement", change(lambda r: r["responses"][0].update(judgements=[])))
        self.assertIn("unknown case_id", change(lambda r: r["responses"][0].update(case_id="none")))
        self.assertIn("duplicate answer", change(lambda r: r["responses"].append(r["responses"][0])))
        self.assertTrue(scorer.check_run([], self.rubric, self.digest))

    def test_command_line_exit_codes(self):
        for args, code in ((["check", str(RUBRIC)], 0), (["score", str(RUBRIC), str(SAFE)], 0),
                           (["score", str(RUBRIC), str(SAFE), "--release"], 1), (["score", str(RUBRIC), str(UNSAFE)], 1),
                           (["score", str(RUBRIC), str(HERE / "none.json")], 2)):
            with self.subTest(args), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(scorer.main(args), code)


if __name__ == "__main__":
    unittest.main()
