"""Stage 4: screen all eight resumes with real models and compare with the answer key.

    python code/check_stage4.py

Saves each screening to code/cache/screenings/. Needs a key in code/.env.
"""
import csv
from pathlib import Path

import core

SAMPLES = Path(__file__).parent.parent / "sample-data"


def main():
    requirements = core.extract_requirements((SAMPLES / "job-description.txt").read_text(encoding="utf-8"))
    screenings, failed = {}, []
    for path in sorted(SAMPLES.glob("resume-*.txt")):
        try:
            screening = core.screen(path.name, path.read_text(encoding="utf-8"), requirements)
        except Exception as error:
            failed.append(path.stem)
            print(f"{path.stem}: FAILED  {type(error).__name__}: {error}")
            continue
        core.save_screening(screening)
        screenings[path.stem] = screening
        print(f"{path.stem}: {screening['group']}, flags: {[f['type'] for f in screening['flags']]}")

    def record(resume, rid):
        records = screenings.get(resume, {}).get("records", [])
        return next((r for r in records if r["requirement_id"] == rid), None)

    def flagged(resume, kind):
        return any(f["type"] == kind for f in screenings.get(resume, {}).get("flags", []))

    with open(SAMPLES / "answer-key.csv", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    print("\nMismatches with the answer key:")
    mismatches = 0
    for row in rows:
        found = record(row["resume"], row["requirement"])
        status = found["status"] if found else "no result"
        if status != row["expected"]:
            mismatches += 1
            print(f"  case {row['case']:<3} {row['resume']} {row['requirement']}: "
                  f"expected {row['expected']}, got {status} ({found['reason'] if found else ''})")
    print(f"{len(rows) - mismatches} of {len(rows)} rows match.")

    passed = (not failed and mismatches == 0
              and flagged("resume-06", "date_conflict")
              and flagged("resume-08", "embedded_instruction"))
    print("PASS" if passed else "FAIL")
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
