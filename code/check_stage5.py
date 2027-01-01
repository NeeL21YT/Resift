"""Stage 5: interview questions and the controller, with real models.

    python code/check_stage5.py

Needs a key in code/.env.
"""
from pathlib import Path

import core

SAMPLES = Path(__file__).parent.parent / "sample-data"
CASES = [  # (requirement, answer, expected action)
    ("N2", "We did lots of testing and it went well", "probe"),
    ("N2", "I wrote 60 cases, found 14 failures and blocked the release", "covered"),
    ("R1", "I joined in 2025", "contradiction"),
]


def main():
    requirements = core.extract_requirements((SAMPLES / "job-description.txt").read_text(encoding="utf-8"))
    screening = core.screen("resume-06.txt",
                            (SAMPLES / "resume-06.txt").read_text(encoding="utf-8"), requirements)

    print("Questions for resume-06 (check that the R1 one is a neutral timeline question):")
    questions = core.interview_plan(screening)
    for question in questions:
        print(f"  {question['requirement_id']}: {question['question']}")

    passed = True
    for rid, answer, expected in CASES:
        asked = next((q["question"] for q in questions if q["requirement_id"] == rid),
                     "Tell me about this.")
        step = core.next_step(screening, [{"requirement_id": rid, "question": asked, "answer": answer}])
        record = next(r for r in step["screening"]["records"] if r["requirement_id"] == rid)
        # "done" means nothing else is open, so read the outcome from the record.
        outcome = step["action"]
        if outcome == "done":
            outcome = record["interview"]["status"]
        passed = passed and outcome == expected
        print(f"\n{'PASS' if outcome == expected else 'FAIL'}  {rid}: {answer!r}")
        print(f"  expected {expected}, got {outcome}")
        print(f"  reason: {step['reason']}")
        print(f"  answer quote: {step['answer_quote']!r}   resume quote: {step['resume_quote']!r}")
        print(f"  next: {step['requirement_id']} {step['question']}")
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
