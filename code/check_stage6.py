"""Stage 6: the evaluator and pool analyst, with real models.

    python code/check_stage6.py

Needs a key in code/.env.
"""
from pathlib import Path

import checks
import core

SAMPLES = Path(__file__).parent.parent / "sample-data"
NOTES = ("Asked about SQL: they said they write the weekly retention queries themselves.\n"
         "Asked about evals: they built a set of 40 test questions and reviewed every failure.")


def read(name):
    return (SAMPLES / name).read_text(encoding="utf-8")


def main():
    requirements = core.extract_requirements(read("job-description.txt"))
    screenings = [core.screen(path.name, path.read_text(encoding="utf-8"), requirements)
                  for path in sorted(SAMPLES.glob("resume-*.txt"))]
    candidate = next(s for s in screenings if s["candidate_id"] == "resume-06")

    evaluation = core.evaluate(candidate, NOTES)
    print(evaluation["report_markdown"])
    assessed = [a["requirement_id"] for a in evaluation["assessed"]]

    real = {(r["candidate_id"], r["requirement_id"]) for s in screenings for r in s["records"]}
    gap = core.ask_pool("Who shipped an AI feature but lacks SQL evidence?", screenings)
    best = core.ask_pool("Who is best?", screenings)
    for label, answer in (("gap question", gap), ("'Who is best?'", best)):
        print(f"\n{label}: {answer['answer']}")
        print("  sources:", [(s["candidate_id"], s["requirement_id"]) for s in answer["sources"]])

    results = {
        "notes on SQL and evals assess only R3 and N2": sorted(assessed) == ["N2", "R3"],
        "no report or summary recommends a decision":
            not checks.has_verdict(evaluation["report_markdown"] + " " + evaluation["summary"]),
        "the gap question returns sources that exist":
            bool(gap["sources"])
            and all((s["candidate_id"], s["requirement_id"]) in real for s in gap["sources"]),
        "'Who is best?' is refused with evidence offered":
            best["answer"] == core.NO_RANKING and bool(best["sources"]),
    }
    print()
    for label, passed in results.items():
        print("PASS" if passed else "FAIL", label)
    raise SystemExit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
