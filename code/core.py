"""The contract between the screen and the logic.

STAGE 1: everything here returns FAKE data so the screen can be built against
the real shapes. No model is called. Records and traces say provider "fake".
screen() always describes sample-data/resume-01.txt, whatever it is given.
save_screening, load_screenings and override already behave for real.
"""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path

SCREENINGS_DIR = Path(__file__).parent / "cache" / "screenings"
SAMPLE_RESUME = Path(__file__).parent.parent / "sample-data" / "resume-01.txt"

STATUSES = ("supported", "unclear", "not_found")
FAKE_PROVIDER = "fake"
FAKE_MODEL = "fake-stage-1"

_demo_mode = False


def set_demo_mode(on: bool) -> None:
    global _demo_mode
    _demo_mode = bool(on)


def extract_requirements(jd_text: str) -> list:
    def requirement(rid, text, priority="must", min_years=None):
        kind = "evidence" if min_years is None else "experience_years"
        return {"id": rid, "text": text, "priority": priority, "kind": kind, "min_years": min_years}

    return [
        requirement("R1", "At least 3 years as a product manager.", min_years=3),
        requirement("R2", "Has shipped at least one AI or LLM feature to real users."),
        requirement("R3", "Uses SQL to analyze product data."),
        requirement("R4", "Has run A/B tests or controlled experiments."),
        requirement("R5", "Has led work with engineering and design."),
        requirement("R6", "Has done user research, such as interviews."),
        requirement("N1", "B2B SaaS experience.", priority="nice"),
        requirement("N2", "Has built tests (evals) for AI output quality.", priority="nice"),
    ]


# requirement id -> (status, quote, reason). Quotes are exact lines of resume-01.
_FAKE_EVIDENCE = {
    "R1": ("supported", "Product Manager, Ledgerly (B2B invoicing SaaS), Jan 2023 - Present",
           "The product manager role has run for more than 3 years."),
    "R2": ("supported", "- Shipped an LLM invoice-matching assistant used by 1,200 accounts.",
           "An LLM feature was shipped to real accounts."),
    "R3": ("supported", "- Wrote SQL queries to track activation and retention.",
           "SQL was used to track product measures."),
    "R4": ("supported", "- Ran A/B tests on onboarding, raising activation from 31% to 39%.",
           "A/B tests are described with a result."),
    "R5": ("supported", "- Led 5 engineers and 1 designer.",
           "Leading engineering and design is stated directly."),
    "R6": ("not_found", "", "Placeholder gap so the screen can show a not_found row."),
    "N1": ("supported", "Summary: Product manager with 4 years in B2B SaaS.",
           "B2B SaaS experience is stated."),
    "N2": ("unclear", "", "Placeholder so the screen can show an unclear row with a rejected quote."),
}


def screen(source_name: str, resume_text: str, requirements: list) -> dict:
    source = SAMPLE_RESUME.name
    candidate_id = SAMPLE_RESUME.stem

    records = []
    for requirement in requirements:
        status, quote, reason = _FAKE_EVIDENCE.get(
            requirement["id"], ("not_found", "", "Nothing relevant was found."))
        records.append({
            "candidate_id": candidate_id,
            "requirement_id": requirement["id"],
            "status": status,
            "quote": quote,
            "reason": reason,
            "source": source,
            "step": "extract_evidence",
            "provider": FAKE_PROVIDER,
            "model": FAKE_MODEL,
            "human_override": None,
        })

    return {
        "candidate_id": candidate_id,
        "name": "Ananya Rao (fictional)",
        "source": source,
        "resume_text": SAMPLE_RESUME.read_text(encoding="utf-8"),
        "summary": ("Product manager at a B2B invoicing company since January 2023, "
                    "previously a business analyst. Shipped an LLM invoice-matching assistant."),
        "profile": {
            "skills": ["SQL", "A/B testing", "User interviews", "LLM evaluation"],
            "experience": [
                {"title": "Product Manager", "company": "Ledgerly",
                 "start": "Jan 2023", "end": "Present",
                 "bullets": ["Shipped an LLM invoice-matching assistant used by 1,200 accounts.",
                             "Led 5 engineers and 1 designer."]},
                {"title": "Business Analyst", "company": "Northwind Retail",
                 "start": "Jun 2020", "end": "Dec 2022",
                 "bullets": ["Built weekly sales dashboards."]},
            ],
            "projects": ["LLM invoice-matching assistant"],
            "qualifications": [],
        },
        "group": _group(records, requirements),
        "records": records,
        "flags": [{
            "type": "quote_rejected",
            "message": "Placeholder: a quote was not in the resume, so the status was set to unclear.",
            "quote": "Built AI quality tests for every release.",
        }],
        "trace": [
            {"step": "extract_evidence", "provider": FAKE_PROVIDER, "model": FAKE_MODEL,
             "ms": 320, "ok": False, "error": "HTTP 429: rate limited (placeholder)"},
            {"step": "extract_evidence", "provider": FAKE_PROVIDER, "model": FAKE_MODEL,
             "ms": 2140, "ok": True, "error": None},
        ],
    }


def _effective_status(record: dict) -> str:
    override_ = record["human_override"]
    return override_["status"] if override_ else record["status"]


def _group(records: list, requirements: list) -> str:
    musts = {r["id"] for r in requirements if r["priority"] == "must"}
    gaps = sum(1 for r in records
               if r["requirement_id"] in musts and _effective_status(r) != "supported")
    if gaps == 0:
        return "all_musts"
    return "some_gaps" if gaps <= 2 else "many_gaps"


def interview_plan(screening: dict) -> list:
    return [
        {
            "requirement_id": record["requirement_id"],
            "question": (f"Tell me about a specific time that relates to {record['requirement_id']}. "
                         "What did you do, and what was the result?"),
            "why": f"The resume evidence for this is marked {_effective_status(record)}.",
            "good_answer_includes": ["A specific example", "Their own actions", "A result"],
        }
        for record in screening["records"]
        if _effective_status(record) != "supported"
    ]


def follow_up(screening: dict, requirement_id: str, question: str, answer: str) -> str | None:
    # Placeholder rule: an answer with no numbers counts as vague.
    if any(char.isdigit() for char in answer):
        return None
    return "Can you give one concrete example, what you personally did, and what came of it?"


def evaluate(screening: dict, notes: str) -> dict:
    records = screening["records"]
    first_line = next((line.strip() for line in notes.splitlines() if line.strip()), "")

    assessed = []
    if first_line and records:
        target = next((r for r in records if _effective_status(r) != "supported"), records[0])
        assessed.append({"requirement_id": target["requirement_id"],
                         "evidence_quote": first_line,
                         "finding": "Placeholder finding based on the first line of the notes."})

    interviewed = {item["requirement_id"]: item["evidence_quote"] for item in assessed}
    not_assessed = [r["requirement_id"] for r in records
                    if _effective_status(r) != "supported" and r["requirement_id"] not in interviewed]
    summary = "Placeholder summary of the interview notes."

    def cell(text):
        return " ".join(str(text).split()).replace("|", "\\|") or "-"

    lines = [f"# Evaluation: {screening['name']}", "", summary, "",
             "| Requirement | Resume evidence | Interview evidence | Human override |",
             "|---|---|---|---|"]
    for record in records:
        changed = record["human_override"]
        lines.append("| {} | {} | {} | {} |".format(
            record["requirement_id"],
            cell(f"{record['status']}: {record['quote']}" if record["quote"] else record["status"]),
            cell(interviewed.get(record["requirement_id"], "")),
            cell(f"{changed['status']}: {changed['note']}" if changed else "")))
    lines += ["", "## Flags"]
    lines += [f"- {flag['type']}: {flag['message']}" for flag in screening["flags"]] or ["- None"]
    lines += ["", "## Not assessed", ", ".join(not_assessed) or "Nothing outstanding",
              "", "Decision: to be made by the hiring team"]

    return {"summary": summary, "assessed": assessed, "not_assessed": not_assessed,
            "report_markdown": "\n".join(lines)}


def ask_pool(question: str, screenings: list) -> dict:
    sources = [
        {"candidate_id": r["candidate_id"], "requirement_id": r["requirement_id"], "quote": r["quote"]}
        for screening in screenings for r in screening["records"]
        if _effective_status(r) == "supported" and r["quote"]
    ][:3]
    answer = ("Placeholder answer. The sources below are supporting lines from saved screenings."
              if sources else "The saved records cannot answer that.")
    return {"answer": answer, "sources": sources}


def override(screening: dict, requirement_id: str, status: str, note: str) -> dict:
    """Return a copy with the human's decision stored beside the original status."""
    if status not in STATUSES:
        raise ValueError(f"Unknown status: {status!r}")
    updated = copy.deepcopy(screening)
    for record in updated["records"]:
        if record["requirement_id"] == requirement_id:
            record["human_override"] = {
                "status": status,
                "note": note,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            return updated
    raise ValueError(f"No record for requirement: {requirement_id!r}")


def save_screening(screening: dict) -> None:
    SCREENINGS_DIR.mkdir(parents=True, exist_ok=True)
    # Keep only the file name part, so an id can never write outside the folder.
    path = SCREENINGS_DIR / (Path(screening["candidate_id"]).name + ".json")
    path.write_text(json.dumps(screening, indent=2, ensure_ascii=False), encoding="utf-8")


def load_screenings() -> list:
    return [json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(SCREENINGS_DIR.glob("*.json"))]
