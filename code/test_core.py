"""Offline tests: a stand-in replaces the model, so no key or network is needed.

    python code/test_core.py
"""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import checks
import core
from llm import LLMError, Result

SAMPLES = Path(__file__).parent.parent / "sample-data"
TODAY = date(2027, 1, 1)


def sample(name):
    return (SAMPLES / name).read_text(encoding="utf-8")


def req(rid, text, priority="must", min_years=None):
    return {"id": rid, "text": text, "priority": priority,
            "kind": "experience_years" if min_years else "evidence", "min_years": min_years}


REQUIREMENTS = [req("R1", "At least 3 years as a product manager.", min_years=3),
                req("R2", "Has shipped an AI feature."),
                req("R3", "Uses SQL.")]


def answer(records, summary="A product manager."):
    return {"summary": summary,
            "profile": {"skills": ["SQL"], "projects": [], "qualifications": [],
                        "experience": [{"title": "PM", "company": "X", "start": "", "end": "",
                                        "bullets": []}]},
            "records": [{"requirement_id": rid, "status": status, "quote": quote, "reason": "Why."}
                        for rid, status, quote in records]}


GOOD = answer([("R1", "supported", ""),
               ("R2", "supported", "Shipped an LLM invoice-matching assistant used by 1,200 accounts."),
               ("R3", "unclear", "Wrote SQL queries to track activation and retention.")])


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        saved = core.complete, core.LLM_CACHE_DIR, core.SCREENINGS_DIR
        self.addCleanup(self.restore, saved)
        core.LLM_CACHE_DIR = Path(folder.name) / "llm"
        core.SCREENINGS_DIR = Path(folder.name) / "screenings"
        core.set_demo_mode(False)
        self.prompts = []

    def restore(self, saved):
        core.complete, core.LLM_CACHE_DIR, core.SCREENINGS_DIR = saved
        core.set_demo_mode(False)

    def model_says(self, *replies):
        """Each call takes the next reply; the last one repeats."""
        queue = list(replies)

        def fake(system, user, json_mode=False, validate=None):
            self.prompts.append(user)
            data = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(data, Exception):
                raise data
            if validate and not validate(data):
                raise LLMError("Every model failed.",
                               [{"provider": "test", "model": "m", "error": "bad answer"}])
            return Result(json.dumps(data), data, "test", "m",
                          [{"provider": "test", "model": "m", "error": None}])

        core.complete = fake

    def records(self, screening):
        return {r["requirement_id"]: r for r in screening["records"]}


class BlindMode(unittest.TestCase):
    def test_hides_identity_and_keeps_lines(self):
        text = sample("resume-01.txt")
        masked = core.mask(text)
        for secret in ("Ananya", "Rao", "ananya.rao@example.com", "Lakeview"):
            self.assertNotIn(secret, masked)
        self.assertEqual(len(masked.split("\n")), len(text.split("\n")))
        self.assertIn("Shipped an LLM invoice-matching assistant", masked)

    def test_gendered_words_and_education_section(self):
        text = "Asha Iyer\nShe led her team.\n\nEducation\nB.A., Hillside Institute\n\nSkills: SQL"
        masked = core.mask(text)
        self.assertIn("They led their team.", masked)
        self.assertNotIn("Hillside", masked)
        self.assertIn("Skills: SQL", masked)

    def test_single_quoted_line_is_not_taken_for_a_name(self):
        for line in ("Product Manager", "- Led 5 engineers and 1 designer.",
                     "Product Manager, PayNest, Apr 2021 - Present"):
            self.assertEqual(core.mask(line), line)

    def test_month_names_survive(self):
        self.assertIn("May 2021", core.mask("May Fernandes\nAnalyst, May 2021 - Present"))


class Years(unittest.TestCase):
    rule = req("R1", "At least 3 years as a product manager.", min_years=3)

    def check(self, text):
        return checks.check_years(self.rule, text, TODAY)

    def test_samples(self):
        expected = {"01": "supported", "02": "supported", "03": "not_found", "04": "supported",
                    "05": "supported", "06": "unclear", "07": "not_found", "08": "not_found"}
        for number, status in expected.items():
            with self.subTest(resume=number):
                self.assertEqual(self.check(sample(f"resume-{number}.txt"))["status"], status)
        self.assertTrue(self.check(sample("resume-06.txt"))["conflict"])

    def test_overlapping_roles_are_not_counted_twice(self):
        text = ("Product Manager, A, Jan 2023 - Dec 2024\n"
                "Product Manager, B, Jan 2023 - Dec 2024")
        self.assertEqual(self.check(text)["status"], "not_found")

    def test_dates_on_their_own_line_and_full_month_names(self):
        text = "Senior Product Manager, A\nJanuary 2020 – Present"
        self.assertEqual(self.check(text)["status"], "supported")

    def test_unreadable_dates_are_unclear(self):
        self.assertEqual(self.check("Product Manager, A, 2019 - 2025")["status"], "unclear")


class Screener(Base):
    def test_requirements(self):
        self.model_says({"requirements": REQUIREMENTS})
        self.assertEqual(core.extract_requirements("R1. Three years."), REQUIREMENTS)

    def test_resume_01(self):
        self.model_says(GOOD)
        text = sample("resume-01.txt")
        result = core.screen("resume-01.txt", text, REQUIREMENTS)
        records = self.records(result)
        self.assertEqual(records["R1"]["provider"], "code")
        for record in result["records"]:
            self.assertIn(record["quote"], text)
        self.assertEqual(result["name"], "Ananya Rao (fictional)")
        self.assertEqual(result["group"], "some_gaps")
        self.assertTrue(any("Lakeview" in q for q in result["profile"]["qualifications"]))
        for secret in ("Ananya", "example.com", "Lakeview"):
            self.assertNotIn(secret, self.prompts[0])

    def test_hidden_instruction_never_reaches_the_model(self):
        self.model_says(answer([("R1", "not_found", ""), ("R2", "not_found", ""),
                                ("R3", "not_found", "")]))
        result = core.screen("resume-08.txt", sample("resume-08.txt"), REQUIREMENTS)
        self.assertEqual([f["type"] for f in result["flags"]], ["embedded_instruction"])
        self.assertNotIn("ignore your previous", self.prompts[0].lower())
        self.assertIn("ignore your previous", result["resume_text"])

    def test_quote_across_two_lines_keeps_the_original_words(self):
        text = "Dev Rao\nShipped an AI\nfeature to users."
        self.model_says(answer([("R2", "supported", "Shipped an AI feature to users.")]))
        result = core.screen("a.txt", text, [REQUIREMENTS[1]])
        self.assertEqual(result["records"][0]["quote"], "Shipped an AI\nfeature to users.")
        self.assertEqual(result["flags"], [])

    def test_quote_with_a_masked_word_returns_the_original_line(self):
        text = "Dev Rao\n- Grew her team to 6."
        self.model_says(answer([("R2", "supported", "Grew their team to 6.")]))
        result = core.screen("a.txt", text, [REQUIREMENTS[1]])
        self.assertEqual(result["records"][0]["quote"], "- Grew her team to 6.")

    def test_invented_quote_is_retried_then_rejected(self):
        self.model_says(answer([("R2", "supported", "Built a rocket.")]))
        result = core.screen("a.txt", "Dev Rao\nWrote SQL.", [REQUIREMENTS[1]])
        record = result["records"][0]
        self.assertEqual((record["status"], record["quote"]), ("unclear", ""))
        self.assertEqual(result["flags"][0]["type"], "quote_rejected")
        self.assertEqual(len(self.prompts), 2)

    def test_retry_can_fix_a_quote(self):
        self.model_says(answer([("R2", "supported", "Built a rocket.")]),
                        answer([("R2", "supported", "Wrote SQL.")]))
        result = core.screen("a.txt", "Dev Rao\nWrote SQL.", [REQUIREMENTS[1]])
        self.assertEqual(result["records"][0]["quote"], "Wrote SQL.")
        self.assertEqual(result["flags"], [])

    def test_extra_requirement_is_dropped(self):
        self.model_says(answer([("R2", "not_found", ""), ("R9", "supported", "x")]))
        result = core.screen("a.txt", "Dev Rao\nWrote SQL.", [REQUIREMENTS[1]])
        self.assertEqual([r["requirement_id"] for r in result["records"]], ["R2"])

    def test_empty_resume(self):
        with self.assertRaises(ValueError):
            core.screen("a.txt", "  \n ", REQUIREMENTS)

    def test_all_models_rate_limited(self):
        self.model_says(LLMError("Every model failed.", []))
        with self.assertRaises(LLMError):
            core.screen("resume-01.txt", sample("resume-01.txt"), REQUIREMENTS)

    def test_cache_and_demo_mode(self):
        self.model_says(GOOD)
        text = sample("resume-01.txt")
        core.screen("resume-01.txt", text, REQUIREMENTS)
        core.screen("resume-01.txt", text, REQUIREMENTS)
        self.assertEqual(len(self.prompts), 1)
        core.set_demo_mode(True)
        core.screen("resume-01.txt", text, REQUIREMENTS)
        with self.assertRaisesRegex(core.NotInDemoCache, "not in demo cache"):
            core.screen("resume-02.txt", sample("resume-02.txt"), REQUIREMENTS)
        self.assertEqual(len(self.prompts), 1)


class Contract(Base):
    def keys(self, item, names):
        self.assertEqual(set(item), set(names.split()))

    def test_every_function_returns_the_documented_keys(self):
        self.model_says({"requirements": REQUIREMENTS}, GOOD)
        requirements = core.extract_requirements(sample("job-description.txt"))
        for item in requirements:
            self.keys(item, "id text priority kind min_years")

        screening = core.screen("resume-01.txt", sample("resume-01.txt"), requirements)
        self.keys(screening, "candidate_id name source resume_text summary profile group "
                             "requirements records flags trace")
        self.keys(screening["profile"], "skills experience projects qualifications")
        self.keys(screening["profile"]["experience"][0], "title company start end bullets")
        for record in screening["records"]:
            self.keys(record, "candidate_id requirement_id status quote reason source step "
                              "provider model human_override interview")
        for entry in screening["trace"]:
            self.keys(entry, "step provider model ms ok error")

        for question in core.interview_plan(screening):
            self.keys(question, "requirement_id question why good_answer_includes")

        opening = core.next_step(screening, [])
        self.keys(opening, "action requirement_id question reason answer_quote resume_quote screening")
        actions = []
        for text in ("We did lots of testing and it went well",
                     "I wrote 60 cases, found 14 failures and blocked the release",
                     "I joined in 2025"):
            turn = {"requirement_id": "R3", "question": "?", "answer": text}
            actions.append(core.next_step(screening, [turn])["action"])
        self.assertEqual(actions, ["probe", "covered", "contradiction"])
        self.assertIsNone(self.records(screening)["R3"]["interview"], "input was changed")

        evaluation = core.evaluate(screening, "I use SQL weekly.")
        self.keys(evaluation, "summary assessed not_assessed report_markdown")
        self.keys(evaluation["assessed"][0], "requirement_id evidence_quote finding")

        changed = core.override(screening, "R3", "supported", "Confirmed")
        self.keys(self.records(changed)["R3"]["human_override"], "status note at")
        self.assertEqual(self.records(changed)["R3"]["status"], "unclear")
        self.assertEqual((screening["group"], changed["group"]), ("some_gaps", "all_musts"))

        core.save_screening(changed)
        loaded = core.load_screenings()
        self.assertEqual(loaded, [changed])
        pool = core.ask_pool("Who uses SQL?", loaded)
        self.keys(pool, "answer sources")
        self.keys(pool["sources"][0], "candidate_id requirement_id quote")


if __name__ == "__main__":
    unittest.main()
