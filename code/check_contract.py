"""Call every function in core.py and check each result has exactly the documented keys."""
import tempfile
from pathlib import Path

import core

ROOT = Path(__file__).parent.parent
REQUIREMENT = {"id", "text", "priority", "kind", "min_years"}
SCREENING = {"candidate_id", "name", "source", "resume_text", "summary", "profile", "group",
             "records", "flags", "trace"}
PROFILE = {"skills", "experience", "projects", "qualifications"}
EXPERIENCE = {"title", "company", "start", "end", "bullets"}
RECORD = {"candidate_id", "requirement_id", "status", "quote", "reason", "source", "step",
          "provider", "model", "human_override"}
OVERRIDE = {"status", "note", "at"}
FLAG = {"type", "message", "quote"}
TRACE = {"step", "provider", "model", "ms", "ok", "error"}
QUESTION = {"requirement_id", "question", "why", "good_answer_includes"}
EVALUATION = {"summary", "assessed", "not_assessed", "report_markdown"}
ASSESSED = {"requirement_id", "evidence_quote", "finding"}
POOL_ANSWER = {"answer", "sources"}
SOURCE = {"candidate_id", "requirement_id", "quote"}


def keys(item, expected, label):
    assert set(item) == expected, f"{label}: got {sorted(item)}, expected {sorted(expected)}"


def each(items, expected, label):
    assert items, f"{label}: empty, so its shape was not checked"
    for item in items:
        keys(item, expected, label)


def check_screening(screening):
    keys(screening, SCREENING, "Screening")
    keys(screening["profile"], PROFILE, "profile")
    each(screening["profile"]["experience"], EXPERIENCE, "experience")
    each(screening["records"], RECORD, "Record")
    each(screening["flags"], FLAG, "Flag")
    each(screening["trace"], TRACE, "Trace")


def main():
    jd = (ROOT / "sample-data" / "job-description.txt").read_text(encoding="utf-8")
    resume = (ROOT / "sample-data" / "resume-01.txt").read_text(encoding="utf-8")

    core.set_demo_mode(True)
    core.set_demo_mode(False)

    requirements = core.extract_requirements(jd)
    each(requirements, REQUIREMENT, "Requirement")

    screening = core.screen("resume-01.txt", resume, requirements)
    check_screening(screening)
    assert [r["requirement_id"] for r in screening["records"]] == [r["id"] for r in requirements]
    assert {"unclear", "not_found"} <= {r["status"] for r in screening["records"]}
    assert len(screening["flags"]) == 1 and len(screening["trace"]) == 2
    for record in screening["records"]:
        assert record["quote"] in screening["resume_text"], f"quote not in resume: {record['quote']}"

    questions = core.interview_plan(screening)
    each(questions, QUESTION, "Question")

    vague = core.follow_up(screening, "R6", "?", "We did lots of testing and it went well")
    strong = core.follow_up(screening, "R6", "?",
                            "I wrote 60 cases, found 14 failures and blocked the release")
    assert isinstance(vague, str) and strong is None

    evaluation = core.evaluate(screening, "I interviewed 14 users.")
    keys(evaluation, EVALUATION, "Evaluation")
    each(evaluation["assessed"], ASSESSED, "assessed")

    changed = core.override(screening, "R6", "supported", "Confirmed in interview")
    check_screening(changed)
    record = next(r for r in changed["records"] if r["requirement_id"] == "R6")
    keys(record["human_override"], OVERRIDE, "human_override")
    assert record["status"] == "not_found", "override must not replace the original status"
    assert all(r["human_override"] is None for r in screening["records"]), "input was changed"

    # Use a temporary folder so fake data never lands in the real cache.
    with tempfile.TemporaryDirectory() as folder:
        core.SCREENINGS_DIR = Path(folder) / "screenings"
        assert core.load_screenings() == []
        core.save_screening(changed)
        loaded = core.load_screenings()
        assert loaded == [changed], "saved and loaded screening differ"

    answer = core.ask_pool("Who uses SQL?", loaded)
    keys(answer, POOL_ANSWER, "PoolAnswer")
    each(answer["sources"], SOURCE, "source")

    print("All contract checks passed.")


if __name__ == "__main__":
    main()
