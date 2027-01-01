"""Stage 2 pass test with real models. Needs a key in code/.env.

    python code/check_stage2.py
"""
from pathlib import Path

import core

SAMPLES = Path(__file__).parent.parent / "sample-data"


def read(name):
    return (SAMPLES / name).read_text(encoding="utf-8")


def show(screening):
    print(f"\n== {screening['candidate_id']}  ({screening['group']})")
    for record in screening["records"]:
        print(f"  {record['requirement_id']:<3} {record['status']:<10} {record['quote']!r}")
    for flag in screening["flags"]:
        print(f"  flag: {flag['type']}: {flag['message']}")


def main():
    requirements = core.extract_requirements(read("job-description.txt"))
    got = [(r["id"], r["priority"], r["min_years"]) for r in requirements]
    first = core.screen("resume-01.txt", read("resume-01.txt"), requirements)
    second = core.screen("resume-02.txt", read("resume-02.txt"), requirements)
    again = core.screen("resume-01.txt", read("resume-01.txt"), requirements)
    show(first)
    show(second)

    statuses = {r["requirement_id"]: r["status"] for r in second["records"]}
    results = {
        "requirements are R1-R6 must, N1-N2 nice, R1 needs 3 years":
            got == [("R1", "must", 3)] + [(f"R{n}", "must", None) for n in range(2, 7)]
            + [("N1", "nice", None), ("N2", "nice", None)],
        "every supported quote on resume-01 is in the file":
            all(r["quote"] and r["quote"] in first["resume_text"]
                for r in first["records"] if r["status"] == "supported"),
        "resume-02 R2 and R3 are unclear":
            statuses.get("R2") == statuses.get("R3") == "unclear",
        "a second run uses the cache":
            all(entry["ms"] == 0 and entry["ok"] for entry in again["trace"]),
    }
    print()
    for label, passed in results.items():
        print("PASS" if passed else "FAIL", label)
    raise SystemExit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
