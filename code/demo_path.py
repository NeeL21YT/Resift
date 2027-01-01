"""The scripted demo: its exact inputs, and the code that builds the cache for them.

    python code/demo_path.py --build   # real models: fills code/cache/ (needs keys)
    python code/demo_path.py           # demo mode: replays it from the cache only

Demo mode only replays inputs it has seen, so the text typed on screen must match
ANSWERS, NOTES and QUESTIONS word for word. code/demo-script.md is the copy to type from.
"""
import sys
from datetime import date
from pathlib import Path

import core

SAMPLES = Path(__file__).parent.parent / "sample-data"
CANDIDATE = "resume-06"

# Typed in this order into the interview of CANDIDATE.
ANSWERS = [
    "I have been doing product work for a while and it went well.",
    "I joined Learnloop as a product manager in 2025.",
    "Before February 2025 my title was Marketing Executive, so I have been a product manager "
    "for less than two years.",
    "I wrote the SQL myself: a weekly retention query by signup group. It showed a week-two "
    "drop on hard quizzes, so we added hints and week-two retention rose from 31% to 38%.",
]

NOTES = ("Wrote a weekly retention query in SQL and used it to decide to add quiz hints.\n"
         "Ran an A/B test on quiz difficulty and shipped the easier first round.")

QUESTIONS = ["Who has shipped an AI feature but lacks SQL evidence on their resume?",
             "Who has run A/B tests?"]


def read(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def screen_all():
    requirements = core.extract_requirements(read(SAMPLES / "job-description.txt"))
    return [core.screen(path.name, read(path), requirements)
            for path in sorted(SAMPLES.glob("resume-*.txt"))]


def run(show=print):
    """Play the whole path. Returns what happened, for checking."""
    screenings = screen_all()
    chosen = next(s for s in screenings if s["candidate_id"] == CANDIDATE)

    def pool(current):
        # The pool sees interview outcomes, so its answers are cached at every step.
        everyone = [current if s["candidate_id"] == CANDIDATE else s for s in screenings]
        return {question: core.ask_pool(question, everyone) for question in QUESTIONS}

    done = {"screenings": screenings, "pool": [pool(chosen)], "steps": []}
    for other in screenings:  # "Start interview" then works for anyone
        core.interview_plan(other)
    plan = core.interview_plan(chosen)
    question, asked = plan[0]["question"], plan[0]["requirement_id"]
    current, history = chosen, []
    for answer in ANSWERS:
        history.append({"requirement_id": asked, "question": question, "answer": answer})
        step = core.next_step(current, history)
        current = step["screening"]
        done["steps"].append((asked, question, answer, step))
        done["pool"].append(pool(current))
        show(f"\n{asked} asked: {question}\n  answer: {answer}\n  -> {step['action']}: {step['reason']}")
        if step["action"] == "done":
            break
        question, asked = step["question"], step["requirement_id"]
    done["final"] = current
    done["evaluation"] = core.evaluate(current, NOTES)
    return done


def main():
    build = "--build" in sys.argv
    if build:
        core.set_demo_mode(False)
        core.set_limits(False)  # the owner's own run, which makes many calls at once
        core.LLM_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (core.LLM_CACHE_DIR.parent / "demo-date.txt").write_text(date.today().isoformat() + "\n")
    else:
        core.set_demo_mode(True)

    done = run()
    for when, answers in (("before the interview", done["pool"][0]),
                          ("after the interview", done["pool"][-1])):
        for question, result in answers.items():
            sources = [f"{s['candidate_id']} {s['requirement_id']}" for s in result["sources"]]
            print(f"\nPool, {when}: {question}\n  {result['answer']}\n  sources: {sources}")
    evaluation = done["evaluation"]
    print(f"\nReport: {len(evaluation['assessed'])} requirements from notes, "
          f"not assessed: {evaluation['not_assessed']}")

    if build:
        # Save clean copies made from the cache alone, so no failed-call messages are stored.
        core.set_demo_mode(True)
        clean = screen_all()
        core.set_demo_mode(False)  # demo mode itself never saves
        for screening in clean:
            core.save_screening(screening)
        print("Saved the screenings to", core.SCREENINGS_DIR)


if __name__ == "__main__":
    main()
