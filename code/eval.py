"""Stage 9: score the screener against sample-data/answer-key.csv with real models.

    python code/eval.py          # three runs
    python code/eval.py 1        # one run

Demo mode is off and every run starts from an empty, temporary cache, so each answer comes
from a model. The demo cache is not touched. Writes code/eval-results.txt.
"""
import csv
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import core

SAMPLES = Path(__file__).parent.parent / "sample-data"
RESULTS = Path(__file__).with_name("eval-results.txt")
FLAGS = (("resume-06", "date_conflict"), ("resume-08", "embedded_instruction"))


def read(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def run_once(rows):
    """One full pass. Returns the numbers and the lines that describe them."""
    requirements = core.extract_requirements(read(SAMPLES / "job-description.txt"))
    screenings, seconds, errors = {}, [], []
    for path in sorted(SAMPLES.glob("resume-*.txt")):
        started = time.time()
        try:
            screenings[path.stem] = core.screen(path.name, read(path), requirements)
        except Exception as error:  # a resume that cannot be screened counts against the score
            errors.append(f"{path.stem} could not be screened: {type(error).__name__}")
        else:
            seconds.append(time.time() - started)

    wrong = []
    for row in rows:
        records = screenings.get(row["resume"], {}).get("records", [])
        found = next((r for r in records if r["requirement_id"] == row["requirement"]), None)
        status = found["status"] if found else "no result"
        if status != row["expected"]:
            wrong.append(f"case {row['case']}: {row['resume']} {row['requirement']} expected "
                         f"{row['expected']}, got {status} ({found['model'] if found else '-'}: "
                         f"{found['reason'] if found else ''})")

    answered, failed = Counter(), Counter()
    for screening in screenings.values():
        for entry in screening["trace"]:
            name = f"{entry['provider']}/{entry['model']}"
            if entry["ok"]:
                answered[name] += 1
            else:
                failed[f"{name} ({(entry['error'] or 'error').split(':')[0]})"] += 1
    flags = [(resume, kind, any(f["type"] == kind for f in screenings.get(resume, {}).get("flags", [])))
             for resume, kind in FLAGS]
    return {"correct": len(rows) - len(wrong), "wrong": wrong, "errors": errors, "flags": flags,
            "seconds": seconds, "answered": answered, "failed": failed}


def describe(number, result, total):
    seconds = result["seconds"]
    lines = [f"Run {number}: {result['correct']} of {total} correct"]
    lines += [f"  wrong: {line}" for line in result["wrong"]]
    lines += [f"  error: {line}" for line in result["errors"]]
    lines += [f"  flag {kind} on {resume}: {'raised' if raised else 'MISSING'}"
              for resume, kind, raised in result["flags"]]
    if seconds:
        lines.append(f"  seconds per resume: {sum(seconds) / len(seconds):.1f} average, "
                     f"{max(seconds):.1f} slowest")
    lines.append("  calls answered by: "
                 + ", ".join(f"{m} x{n}" for m, n in result["answered"].most_common()))
    if result["failed"]:
        lines.append("  tries that failed first: "
                     + ", ".join(f"{m} x{n}" for m, n in result["failed"].most_common()))
    return lines


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    with open(SAMPLES / "answer-key.csv", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    core.set_demo_mode(False)
    core.set_limits(False)  # the owner's own run, which makes many calls at once

    lines = [f"Resift screening evaluation, {datetime.now():%m/%d/%Y %H:%M}",
             f"{len(rows)} labeled checks on made-up resumes. Real models, demo mode off, "
             "empty cache for each run.", ""]
    results = []
    for number in range(1, runs + 1):
        with tempfile.TemporaryDirectory() as folder:
            core.LLM_CACHE_DIR = Path(folder) / "llm"
            results.append(run_once(rows))
        block = describe(number, results[-1], len(rows))
        print("\n".join(block), flush=True)
        lines += block + [""]

    seconds = [s for r in results for s in r["seconds"]]
    total = [f"All runs: {sum(r['correct'] for r in results)} of {len(rows) * runs} correct"
             + (f", {sum(seconds) / len(seconds):.1f} seconds per resume on average" if seconds else ""),
             "",
             "Read these numbers with care:",
             "- The checks are few, and the prompts were adjusted after failures on these same "
             "resumes. This is not accuracy on resumes Resift has never seen.",
             "- Only the screener is scored here, not the interview, report or pool answers.",
             "- Seconds per resume leave out the requirements step before them. A model that does "
             "not answer is waited on for up to 45 seconds, then tried last for 10 minutes, so a "
             "cold start can be much slower."]
    print("\n" + "\n".join(total))
    RESULTS.write_text("\n".join(lines + total) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
