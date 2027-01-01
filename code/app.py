"""Resift — Stage 6 Streamlit screen.

Imports only from core.py. Three-pane layout with candidate groups and pool Q&A
(left), evidence table + human override + live interview controller + evaluation
and Markdown report download (middle), and HTML-escaped resume viewer with quote
highlighting and flags (right). Never shows match scores, percentages, rankings,
or hire/reject recommendations.
"""
from __future__ import annotations

import base64
import copy
import hmac
import html
import logging
import math
import os
import re
import sys
import threading
import time
from pathlib import Path

import streamlit as st

logger = logging.getLogger("resift")

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import core  # noqa: E402

SAMPLE_DIR = CODE_DIR.parent / "sample-data"
SAMPLE_JD = SAMPLE_DIR / "job-description.txt"
ASSET_DIR = CODE_DIR.parent / "assets"
FAVICON_PATH = ASSET_DIR / "favicon.png"
EVAL_RESULTS_PATH = CODE_DIR / "eval-results.txt"
MAX_UPLOAD_BYTES = 200_000
MAX_PDF_BYTES = 5_000_000
PW_MAX_FAILURES = 5
PW_LOCKOUT_SECONDS = 15 * 60

STATUS_LABELS = {
    "supported": ("Supported", "resift-badge-supported"),
    "unclear": ("Unclear", "resift-badge-unclear"),
    "not_found": ("Not found", "resift-badge-not-found"),
}
STATUS_CHOICES = ("supported", "unclear", "not_found")
INTERVIEW_LABELS = {
    "covered": ("Covered", "resift-badge-supported"),
    "contradiction": ("Contradiction", "resift-badge-contradiction"),
    "still_open": ("Still open", "resift-badge-unclear"),
}
ACTION_LABELS = {
    "probe": ("Probe", "resift-badge-unclear"),
    "covered": ("Covered", "resift-badge-supported"),
    "contradiction": ("Contradiction", "resift-badge-contradiction"),
    "move_on": ("Move on", "resift-badge-neutral"),
    "done": ("Done", "resift-badge-done"),
}
GROUPS = (
    ("all_musts", "All must-haves evidenced"),
    ("some_gaps", "1–2 to check"),
    ("many_gaps", "3 or more to check"),
)
PRIORITY_LABELS = {"must": "Must", "nice": "Nice"}

CSS = """
<style>
  .block-container { padding-top: 3.4rem !important; padding-bottom: 1.5rem; max-width: 1500px; }
  .resift-topbar {
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;
    gap: 0.65rem; padding-bottom: 0.55rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.35);
    margin-bottom: 0.75rem;
  }
  .resift-logo { width: 2rem; height: 2rem; margin-right: 0.55rem; vertical-align: -0.4rem; }
  .resift-title { font-size: 1.5rem; font-weight: 700; color: inherit; letter-spacing: -0.02em; }
  .resift-tagline { font-size: 0.92rem; color: inherit; opacity: 0.75; margin-left: 0.55rem; font-weight: 400; }
  .resift-notice {
    display: inline-block; font-size: 0.78rem; font-weight: 600;
    color: #78350f; background: #fef3c7; border: 1px solid #f59e0b;
    padding: 0.22rem 0.65rem; border-radius: 999px;
  }
  .resift-pane-title {
    font-size: 0.76rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.06em; color: inherit; opacity: 0.68; margin: 0 0 0.55rem 0;
  }
  .resift-group-title {
    font-size: 0.73rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.04em; color: inherit; opacity: 0.78;
    margin: 0.62rem 0 0.26rem 0; padding-top: 0.42rem;
    border-top: 1px solid rgba(148, 163, 184, 0.22);
  }
  .resift-group-title:first-of-type { margin-top: 0.22rem; border-top: none; padding-top: 0; }
  .resift-card {
    background: rgba(148, 163, 184, 0.1);
    border: 1px solid rgba(148, 163, 184, 0.3); border-radius: 10px;
    padding: 0.82rem 0.95rem; margin-bottom: 0.65rem; color: inherit;
  }
  .resift-card-updated {
    background: rgba(250, 204, 21, 0.12);
    border: 1.5px solid #eab308;
    border-left: 5px solid #eab308;
    border-radius: 10px; padding: 0.68rem 0.85rem; margin-bottom: 0.45rem; color: inherit;
  }
  .resift-card-decision {
    background: rgba(148, 163, 184, 0.11);
    border: 1px solid rgba(148, 163, 184, 0.38);
    border-left: 4px solid #3b82f6;
    border-radius: 8px; padding: 0.7rem 0.85rem; margin: 0.55rem 0; color: inherit;
  }
  .resift-decision-probe { border-left-color: #f59e0b; background: rgba(245, 158, 11, 0.1); }
  .resift-decision-covered { border-left-color: #22c55e; background: rgba(34, 197, 94, 0.1); }
  .resift-decision-contradiction { border-left-color: #ef4444; background: rgba(239, 68, 68, 0.11); }
  .resift-decision-move_on { border-left-color: #64748b; }
  .resift-decision-done { border-left-color: #3b82f6; background: rgba(59, 130, 246, 0.1); }
  .resift-cand-name { font-size: 1.12rem; font-weight: 700; color: inherit; margin: 0; }
  .resift-cand-meta { font-size: 0.8rem; color: inherit; opacity: 0.72; margin-top: 0.12rem; }
  .resift-summary { font-size: 0.89rem; color: inherit; line-height: 1.46; margin: 0.48rem 0 0 0; }
  .resift-badge {
    display: inline-block; font-size: 0.72rem; font-weight: 700;
    padding: 0.14rem 0.48rem; border-radius: 999px; white-space: nowrap;
    border: 1px solid transparent;
  }
  .resift-badge-supported { color: #14532d; background: #dcfce7; border-color: #4ade80; }
  .resift-badge-unclear { color: #78350f; background: #fef3c7; border-color: #f59e0b; }
  .resift-badge-not-found { color: #7f1d1d; background: #fee2e2; border-color: #f87171; }
  .resift-badge-contradiction { color: #7f1d1d; background: #fecaca; border-color: #ef4444; }
  .resift-badge-neutral { color: #1e293b; background: #e2e8f0; border-color: #94a3b8; }
  .resift-badge-done { color: #1e3a8a; background: #dbeafe; border-color: #60a5fa; }
  .resift-badge-updated { color: #713f12; background: #fef08a; border-color: #ca8a04; }
  .resift-prio {
    display: inline-block; font-size: 0.67rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.04em; color: #1e293b; background: #e2e8f0;
    border: 1px solid #cbd5e1; padding: 0.08rem 0.38rem; border-radius: 4px;
  }
  .resift-prio-must { color: #1e3a8a; background: #dbeafe; border-color: #60a5fa; }
  .resift-req-head { display: flex; align-items: center; gap: 0.4rem; flex-wrap: wrap; }
  .resift-req-id { font-weight: 700; color: inherit; font-size: 0.9rem; }
  .resift-req-text { font-size: 0.85rem; color: inherit; margin: 0.2rem 0 0.16rem 0; line-height: 1.35; }
  .resift-reason { font-size: 0.78rem; color: inherit; opacity: 0.76; margin: 0.1rem 0 0 0; line-height: 1.34; }
  .resift-lbl { font-size: 0.71rem; font-weight: 700; text-transform: uppercase; opacity: 0.68; margin-right: 0.2rem; }
  .resift-quote-preview {
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.74rem; color: inherit; opacity: 0.92;
    background: rgba(148, 163, 184, 0.14);
    border-left: 3px solid rgba(148, 163, 184, 0.65);
    padding: 0.24rem 0.48rem; margin-top: 0.28rem;
    white-space: pre-wrap; word-break: break-word; border-radius: 0 4px 4px 0;
  }
  .resift-quote-preview-active {
    background: #fef9c3; border-left-color: #ca8a04; color: #422006; opacity: 1;
  }
  .resift-quote-interview { background: rgba(59, 130, 246, 0.1); border-left-color: #3b82f6; }
  .resift-quote-contradiction { background: rgba(239, 68, 68, 0.12); border-left-color: #ef4444; }
  .resift-quote-override { background: rgba(168, 85, 247, 0.1); border-left-color: #a855f7; }
  .resift-resume {
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace !important;
    font-size: 0.8rem !important; line-height: 1.56 !important; color: inherit;
    background: rgba(148, 163, 184, 0.08);
    border: 1px solid rgba(148, 163, 184, 0.32); border-radius: 10px;
    padding: 0.9rem 1rem; white-space: pre-wrap !important; word-break: break-word;
    margin: 0; max-height: 560px; overflow-y: auto;
  }
  .resift-hl {
    background: #fde047; color: #1c1917; padding: 0.06rem 0.16rem;
    border-radius: 3px; border-bottom: 2px solid #a16207; font-weight: 600;
  }
  .resift-flag {
    background: #ffedd5; border: 1px solid #fb923c; border-left: 4px solid #ea580c;
    border-radius: 6px; padding: 0.55rem 0.75rem; margin-top: 0.5rem; font-size: 0.81rem;
    color: #7c2d12;
  }
  .resift-not-assessed {
    background: rgba(245, 158, 11, 0.1); border: 1px solid rgba(245, 158, 11, 0.5);
    border-left: 4px solid #f59e0b; border-radius: 8px;
    padding: 0.65rem 0.85rem; margin: 0.45rem 0; color: inherit; font-size: 0.85rem;
  }
  .resift-pool-answer {
    background: rgba(59, 130, 246, 0.09); border: 1px solid rgba(59, 130, 246, 0.35);
    border-left: 4px solid #3b82f6; border-radius: 8px;
    padding: 0.6rem 0.75rem; margin: 0.45rem 0; font-size: 0.83rem; color: inherit;
    line-height: 1.44;
  }
  .resift-empty {
    background: rgba(148, 163, 184, 0.08); border: 1px dashed rgba(148, 163, 184, 0.45);
    border-radius: 10px; padding: 1.25rem 1rem; color: inherit; opacity: 0.85;
    font-size: 0.88rem; text-align: center;
  }
  .resift-was { font-size: 0.74rem; color: inherit; opacity: 0.72; margin-left: 0.35rem; }
  .resift-file-row {
    font-size: 0.78rem; padding: 0.24rem 0.45rem; margin-bottom: 0.25rem;
    border-radius: 6px; border: 1px solid rgba(148, 163, 184, 0.25);
    background: rgba(148, 163, 184, 0.07); color: inherit; word-break: break-word;
  }
  .resift-file-done { border-color: #4ade80; background: rgba(220, 252, 231, 0.14); }
  .resift-file-fail { border-color: #f87171; background: rgba(254, 226, 226, 0.16); }
  .resift-file-run { border-color: #f59e0b; background: rgba(254, 243, 199, 0.14); }
  .resift-q-box {
    font-size: 0.94rem; font-weight: 600; color: inherit; line-height: 1.44;
    margin: 0.25rem 0 0.35rem 0;
  }
  .resift-good-list { font-size: 0.8rem; color: inherit; opacity: 0.84; margin: 0.2rem 0 0 1.1rem; }
  .resift-trace-row {
    font-size: 0.76rem; padding: 0.36rem 0.55rem; margin-bottom: 0.3rem;
    border-radius: 6px; border: 1px solid rgba(148, 163, 184, 0.28);
    background: rgba(148, 163, 184, 0.08); color: inherit; line-height: 1.38;
  }
  .resift-trace-fail { border-left: 3px solid #f59e0b; background: rgba(245, 158, 11, 0.1); }
  .resift-audit-row {
    font-size: 0.76rem; padding: 0.4rem 0.55rem; margin-bottom: 0.32rem;
    border-radius: 6px; border: 1px solid rgba(148, 163, 184, 0.28);
    background: rgba(148, 163, 184, 0.07); color: inherit; line-height: 1.4;
  }
  .resift-audit-active { border: 1.5px solid #eab308; background: rgba(250, 204, 21, 0.1); }
  .resift-mode-demo { color: #1e3a8a; background: #dbeafe; border: 1px solid #60a5fa; }
  .resift-mode-live { color: #14532d; background: #dcfce7; border: 1px solid #4ade80; }
</style>
"""


def _init_state() -> None:
    defaults = {
        "jd_text": "",
        "jd_source": "",
        "requirements": [],
        "resume_queue": [],
        "batch_results": [],
        "batch_summary": "",
        "screenings": [],
        "selected_cand_id": None,
        "selected_req_id": None,
        "override_quote": None,    # (label, quote)
        "interview_states": {},    # cid -> {"plan", "history", "active", "last_decision", "changed_req_id"}
        "evaluations": {},         # cid -> Evaluation dict
        "notes_by_cand": {},       # cid -> str
        "pool_result": None,       # PoolAnswer dict
        "pool_question": "",
        "blind_mode": False,
        "demo_mode": True,
        "demo_toggle_rev": 0,
        "live_unlocked": False,
        "show_pw_prompt": False,
        "load_warning": "",
        "loaded_saved": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    if not st.session_state["loaded_saved"]:
        st.session_state["loaded_saved"] = True
        _reload_saved_screenings()


def _get_secret(name: str) -> str:
    """Read a host secret or environment variable without ever printing or logging it."""
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    if not value:
        value = os.environ.get(name, "")
    return str(value).strip()


@st.cache_resource
def _password_limiter() -> dict:
    """Shared across all visitor sessions/tabs in this server process."""
    return {"failures": 0, "blocked_until": 0.0, "lock": threading.Lock()}


def _pw_lock_status(limiter: dict, now: float | None = None) -> tuple[int, int]:
    """Return (remaining_lock_seconds, remaining_tries) and clear expired lockouts."""
    ts = time.monotonic() if now is None else now
    with limiter["lock"]:
        if limiter["blocked_until"] > 0 and ts >= limiter["blocked_until"]:
            limiter["failures"] = 0
            limiter["blocked_until"] = 0.0
        if ts < limiter["blocked_until"]:
            return int(math.ceil(limiter["blocked_until"] - ts)), 0
        return 0, max(0, PW_MAX_FAILURES - limiter["failures"])


def _verify_app_password(
    entered: str, expected: str, limiter: dict, now: float | None = None
) -> tuple[bool, int, int]:
    """Check APP_PASSWORD with a shared 5-failure / 15-minute lockout.

    Returns (ok, remaining_lock_seconds, remaining_tries).
    """
    ts = time.monotonic() if now is None else now
    with limiter["lock"]:
        if limiter["blocked_until"] > 0 and ts >= limiter["blocked_until"]:
            limiter["failures"] = 0
            limiter["blocked_until"] = 0.0
        if ts < limiter["blocked_until"]:
            return False, int(math.ceil(limiter["blocked_until"] - ts)), 0
        if entered and hmac.compare_digest(entered, expected):
            limiter["failures"] = 0
            limiter["blocked_until"] = 0.0
            return True, 0, PW_MAX_FAILURES
        limiter["failures"] += 1
        if limiter["failures"] >= PW_MAX_FAILURES:
            limiter["blocked_until"] = ts + PW_LOCKOUT_SECONDS
            return False, PW_LOCKOUT_SECONDS, 0
        return False, 0, PW_MAX_FAILURES - limiter["failures"]


def _format_duration(seconds: int) -> str:
    mins, secs = divmod(max(0, seconds), 60)
    if mins and secs:
        return f"{mins}m {secs}s"
    if mins:
        return f"{mins} min"
    return f"{secs}s"


def _sync_demo_mode() -> None:
    core.set_demo_mode(bool(st.session_state["demo_mode"]))


def _clear_evaluations(cid: str) -> None:
    """Drop cached evaluation reports for one candidate so stale reports never show."""
    evals = st.session_state["evaluations"]
    for key in [k for k in evals if k[0] == cid]:
        del evals[key]


def _reload_saved_screenings() -> None:
    try:
        saved = core.load_screenings()
    except Exception:
        saved = []
        st.session_state["load_warning"] = (
            "Saved screenings could not be read. Re-screen candidates or restore code/cache."
        )
    else:
        st.session_state["load_warning"] = ""
    if saved:
        st.session_state["screenings"] = saved
        st.session_state["evaluations"] = {}
        if not st.session_state["requirements"]:
            first_reqs = next((s.get("requirements") for s in saved if s.get("requirements")), None)
            if first_reqs:
                st.session_state["requirements"] = first_reqs
        ids = {s["candidate_id"] for s in saved}
        if st.session_state["selected_cand_id"] not in ids:
            st.session_state["selected_cand_id"] = saved[0]["candidate_id"]
            if saved[0].get("records"):
                st.session_state["selected_req_id"] = saved[0]["records"][0]["requirement_id"]


def _upsert_screening(screening: dict) -> None:
    items = [s for s in st.session_state["screenings"] if s["candidate_id"] != screening["candidate_id"]]
    items.append(screening)
    st.session_state["screenings"] = items
    _clear_evaluations(screening["candidate_id"])


def _current_screening() -> dict | None:
    cid = st.session_state["selected_cand_id"]
    screenings = st.session_state["screenings"]
    if not screenings:
        return None
    match = next((s for s in screenings if s["candidate_id"] == cid), None)
    if match is None:
        match = screenings[0]
        st.session_state["selected_cand_id"] = match["candidate_id"]
    return match


def _interview_state(cid: str) -> dict:
    states = st.session_state["interview_states"]
    if cid not in states:
        states[cid] = {
            "plan": [], "history": [], "active": None, "last_decision": None, "changed_req_id": None,
        }
    return states[cid]


def _group_key(screening: dict) -> str:
    group = screening.get("group")
    if group in ("all_musts", "some_gaps", "many_gaps"):
        return group
    musts = {r["id"] for r in screening.get("requirements") or [] if r.get("priority") == "must"}
    gaps = sum(
        1 for r in screening.get("records") or []
        if r["requirement_id"] in musts and _effective_status(r) != "supported"
    )
    if gaps == 0:
        return "all_musts"
    return "some_gaps" if gaps <= 2 else "many_gaps"


def _read_uploaded_txt(uploaded_file, label: str) -> tuple[str | None, str | None]:
    name = uploaded_file.name
    suffix = Path(name).suffix.lower()
    if suffix not in (".txt", ".pdf"):
        return None, f"{label}: please upload a .txt or .pdf file (got '{name}')."
    raw = uploaded_file.getvalue()
    if not raw or not raw.strip():
        return None, f"{label}: '{name}' is empty."
    if suffix == ".pdf":
        if len(raw) > MAX_PDF_BYTES:
            return None, f"{label}: '{name}' is too large (over 5 MB)."
        try:
            return core.pdf_text(raw), None
        except ValueError as exc:
            return None, f"{label}: '{name}' {exc}"
    if len(raw) > MAX_UPLOAD_BYTES:
        return None, (
            f"{label}: '{name}' is too large (over 200 KB). Upload a single plain-text file."
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, f"{label}: '{name}' is not valid UTF-8 text."
    return text.replace("\r\n", "\n"), None


def _sample_resumes() -> list[Path]:
    if not SAMPLE_DIR.exists():
        return []
    return sorted(SAMPLE_DIR.glob("resume-*.txt"))


def _effective_status(record: dict) -> str:
    override = record.get("human_override")
    return override["status"] if override else record["status"]


def _badge_html(status: str, table: dict[str, tuple[str, str]]) -> str:
    label, cls = table.get(status, (status.replace("_", " ").title(), "resift-badge-neutral"))
    return f'<span class="resift-badge {cls}">{html.escape(label)}</span>'


def _mask_if_blind(text: str, blind: bool, resume_text: str) -> str:
    return core.mask(text, resume_text) if (blind and text) else text


def _highlight_resume(resume_text: str, quote: str, blind: bool) -> tuple[str, str]:
    display_text = core.mask(resume_text) if blind else resume_text
    display_text = display_text.replace("\r\n", "\n")
    display_quote = core.mask(quote, resume_text).strip() if (blind and quote) else quote.strip()
    if not display_quote:
        return html.escape(display_text).replace("\n", "<br/>"), "empty"

    words = display_quote.split()
    if not words:
        return html.escape(display_text).replace("\n", "<br/>"), "empty"

    start = end = None
    if len(words) > 200:
        idx = display_text.find(display_quote)
        if idx >= 0:
            start, end = idx, idx + len(display_quote)
    else:
        pattern = r"\s+".join(re.escape(word) for word in words)
        try:
            match = re.search(pattern, display_text)
        except re.error:
            match = None
        if match:
            start, end = match.start(), match.end()

    if start is None or end is None:
        return html.escape(display_text).replace("\n", "<br/>"), "missing"

    before = html.escape(display_text[:start])
    hit = html.escape(display_text[start:end])
    after = html.escape(display_text[end:])
    rendered = f'{before}<mark class="resift-hl">{hit}</mark>{after}'.replace("\n", "<br/>")
    return rendered, "matched"


def _normalize_requirements(rows: list[dict]) -> tuple[list[dict] | None, str | None]:
    if not rows:
        return None, "Add at least one requirement before screening."
    normalized = []
    seen = set()
    for index, row in enumerate(rows, start=1):
        rid = str(row.get("id") or "").strip()
        text = str(row.get("text") or "").strip()
        priority = str(row.get("priority") or "must").strip().lower()
        kind = str(row.get("kind") or "evidence").strip().lower()
        raw_years = row.get("min_years")

        if not rid or not text:
            return None, f"Row {index}: both ID and requirement text are required."
        if rid in seen:
            return None, f"Duplicate requirement ID '{rid}'. Each requirement needs a unique ID."
        seen.add(rid)
        if priority not in ("must", "nice"):
            return None, f"Requirement '{rid}': priority must be 'must' or 'nice'."
        if kind not in ("experience_years", "evidence"):
            return None, f"Requirement '{rid}': kind must be 'experience_years' or 'evidence'."

        min_years = None
        if kind == "experience_years":
            if raw_years is None or str(raw_years).strip() == "":
                return None, f"Requirement '{rid}': enter a positive number for min_years."
            try:
                value = float(raw_years)
            except (TypeError, ValueError):
                return None, f"Requirement '{rid}': min_years must be a number."
            if math.isnan(value) or value <= 0:
                return None, f"Requirement '{rid}': min_years must be greater than zero."
            min_years = int(value) if value.is_integer() else value

        normalized.append({
            "id": rid, "text": text, "priority": priority, "kind": kind, "min_years": min_years,
        })
    return normalized, None


def _friendly_error(exc: Exception, action: str) -> str:
    if isinstance(exc, core.NotInDemoCache):
        return f"{action}: {exc}"
    if isinstance(exc, ValueError):
        return f"{action}: {exc}"
    message = str(exc).strip()
    if message:
        return f"{action} failed: {message}"
    return f"{action} failed. Check your API keys or try again."


def _render_batch_progress(container, rows: list[dict]) -> None:
    cls_map = {
        "done": ("Done", "resift-file-row resift-file-done"),
        "failed": ("Failed", "resift-file-row resift-file-fail"),
        "running": ("Screening...", "resift-file-row resift-file-run"),
        "queued": ("Queued", "resift-file-row"),
    }
    html_rows = []
    for item in rows:
        label, cls = cls_map.get(item["state"], ("Queued", "resift-file-row"))
        detail = f" — {html.escape(item['detail'])}" if item.get("detail") else ""
        html_rows.append(
            f'<div class="{cls}"><strong>{html.escape(item["name"])}</strong>: '
            f'{html.escape(label)}{detail}</div>'
        )
    container.markdown("".join(html_rows), unsafe_allow_html=True)


def _logo_html() -> str:
    if not FAVICON_PATH.exists():
        return ""
    data = base64.b64encode(FAVICON_PATH.read_bytes()).decode("ascii")
    return f'<img class="resift-logo" src="data:image/png;base64,{data}" alt="">'


def _render_header() -> None:
    demo_locked = _get_secret("DEMO_MODE") == "1"
    app_password = _get_secret("APP_PASSWORD")
    if demo_locked and not app_password:
        st.session_state["demo_mode"] = True

    top_left, top_mid, top_right = st.columns([0.66, 0.18, 0.16], vertical_alignment="center")
    with top_left:
        mode_pill = (
            '<span class="resift-badge resift-mode-demo">Demo mode (cached)</span>'
            if st.session_state["demo_mode"]
            else '<span class="resift-badge resift-mode-live">Live API mode</span>'
        )
        st.markdown(
            '<div class="resift-topbar">'
            f'<div>{_logo_html()}<span class="resift-title">Resift</span>'
            '<span class="resift-tagline">Every hiring claim, with receipts.</span></div>'
            '<div style="display:flex;gap:0.45rem;align-items:center;flex-wrap:wrap;">'
            f'{mode_pill}'
            '<span class="resift-notice">Made-up resumes only — do not upload real candidate data</span>'
            '</div></div>',
            unsafe_allow_html=True,
        )
    with top_mid:
        toggle_key = f"demo_mode_toggle_{st.session_state['demo_toggle_rev']}"
        desired_demo = st.toggle(
            "Demo mode",
            value=bool(st.session_state["demo_mode"]),
            key=toggle_key,
            disabled=demo_locked and not app_password,
            help="Reads only cached responses so public links never burn API quota.",
        )
        if desired_demo != st.session_state["demo_mode"]:
            if desired_demo:
                st.session_state["demo_mode"] = True
                st.session_state["show_pw_prompt"] = False
            elif app_password and not st.session_state["live_unlocked"]:
                st.session_state["show_pw_prompt"] = not st.session_state["show_pw_prompt"]
            else:
                st.session_state["demo_mode"] = False
                st.session_state["show_pw_prompt"] = False
            st.session_state["demo_toggle_rev"] += 1
            _sync_demo_mode()
            st.rerun()
    with top_right:
        st.toggle(
            "Blind mode",
            key="blind_mode",
            help="Hides candidate name and education, masks the resume viewer, and masks quotes.",
        )

    if demo_locked and not app_password:
        st.caption("Demo mode is locked on because `DEMO_MODE=1` is set.")

    if st.session_state["show_pw_prompt"] and st.session_state["demo_mode"]:
        limiter = _password_limiter()
        locked_secs, tries_left = _pw_lock_status(limiter)
        with st.container(border=True):
            if locked_secs > 0:
                st.error(
                    f"Too many incorrect password attempts. Live mode unlock is blocked for "
                    f"{_format_duration(locked_secs)} — staying in Demo mode."
                )
                if st.button("Close", key="cancel_live_btn"):
                    st.session_state["show_pw_prompt"] = False
                    st.session_state["demo_toggle_rev"] += 1
                    st.rerun()
            else:
                pw_col, btn_col, cancel_col = st.columns([0.62, 0.22, 0.16], vertical_alignment="bottom")
                with pw_col:
                    entered = st.text_input(
                        "Enter APP_PASSWORD to enable live API mode",
                        type="password",
                        key="live_pw_input",
                        placeholder="Password",
                    )
                with btn_col:
                    if st.button("Unlock live mode", type="primary", width="stretch", key="unlock_live_btn"):
                        ok, lock_s, left = _verify_app_password(entered, app_password, limiter)
                        if ok:
                            st.session_state["live_unlocked"] = True
                            st.session_state["demo_mode"] = False
                            st.session_state["show_pw_prompt"] = False
                            st.session_state["demo_toggle_rev"] += 1
                            _sync_demo_mode()
                            st.rerun()
                        elif lock_s > 0:
                            st.error(
                                f"Too many incorrect attempts — live mode unlock is blocked for "
                                f"{_format_duration(lock_s)}."
                            )
                        else:
                            word = "try" if left == 1 else "tries"
                            st.error(
                                f"Incorrect password — staying in Demo mode ({left} {word} left "
                                "before a 15-minute lockout)."
                            )
                with cancel_col:
                    if st.button("Cancel", width="stretch", key="cancel_live_btn"):
                        st.session_state["show_pw_prompt"] = False
                        st.session_state["demo_toggle_rev"] += 1
                        st.rerun()


def _render_pool_search(screenings: list[dict], blind: bool) -> None:
    with st.container(border=True):
        st.markdown("**Ask the pool**")
        if not screenings:
            st.text_input(
                "Ask a question",
                placeholder="Screen at least one candidate first",
                disabled=True,
                label_visibility="collapsed",
                key="pool_q_disabled",
            )
            return

        q = st.text_input(
            "Ask a question",
            value=st.session_state["pool_question"],
            placeholder="Who shipped an AI feature but lacks SQL evidence?",
            label_visibility="collapsed",
            key="pool_q_input",
        )
        if st.button("Ask pool", width="stretch", key="ask_pool_btn"):
            st.session_state["pool_question"] = q
            if not q.strip():
                st.warning("Type a question about the candidate pool first.")
            else:
                with st.spinner("Checking saved records..."):
                    try:
                        res = core.ask_pool(q.strip(), screenings)
                    except Exception as exc:
                        st.error(_friendly_error(exc, "Pool search"))
                    else:
                        st.session_state["pool_result"] = res

        result = st.session_state.get("pool_result")
        if result:
            by_id = {s["candidate_id"]: s for s in screenings}
            ans = result.get("answer") or ""
            if blind:
                for cand_item in screenings:
                    ans = core.mask(ans, cand_item.get("resume_text", ""))
            st.markdown(
                f'<div class="resift-pool-answer">{html.escape(ans)}</div>',
                unsafe_allow_html=True,
            )
            sources = result.get("sources") or []
            if sources:
                def _show_pool_sources() -> None:
                    for idx, src in enumerate(sources):
                        cid = src["candidate_id"]
                        rid = src["requirement_id"]
                        cand = by_id.get(cid)
                        label_name = cid if blind else ((cand or {}).get("name") or cid)
                        if st.button(
                            f"{label_name} · {rid}",
                            key=f"pool_src_{idx}_{cid}_{rid}",
                            width="stretch",
                        ):
                            st.session_state["selected_cand_id"] = cid
                            st.session_state["selected_req_id"] = rid
                            st.session_state["override_quote"] = (
                                f"{rid} · Pool source",
                                src.get("quote") or "",
                            )
                            st.rerun()

                if len(sources) > 6:
                    with st.expander(f"Sources ({len(sources)}) — click to expand", expanded=False):
                        _show_pool_sources()
                else:
                    st.caption("Sources (click to jump & highlight):")
                    _show_pool_sources()


def _render_accuracy_card() -> None:
    with st.container(border=True):
        st.markdown("**Evaluation results**")
        if not EVAL_RESULTS_PATH.exists():
            st.caption("Not measured yet — run `code/eval.py` to generate `code/eval-results.txt`.")
            return
        try:
            content = EVAL_RESULTS_PATH.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            st.warning("Could not read `code/eval-results.txt`.")
            return
        if not content:
            st.caption("`code/eval-results.txt` is empty.")
            return
        with st.expander("View `code/eval-results.txt`", expanded=True):
            st.code(content, language=None)


def _render_left_pane(blind: bool) -> None:
    st.markdown('<p class="resift-pane-title">1 · Groups, pool &amp; intake</p>', unsafe_allow_html=True)
    if st.session_state.get("load_warning"):
        st.warning(st.session_state["load_warning"])
    screenings = st.session_state["screenings"]

    # --- Candidate groups (alphabetical inside each group, no ranking) ---
    with st.container(border=True):
        st.markdown(f"**Candidate groups ({len(screenings)})**")
        if not screenings:
            st.caption("No candidates screened yet.")
        else:
            grouped: dict[str, list[dict]] = {key: [] for key, _ in GROUPS}
            for item in screenings:
                grouped[_group_key(item)].append(item)

            selected_cid = st.session_state["selected_cand_id"]
            for gkey, glabel in GROUPS:
                members = grouped[gkey]
                if not members:
                    continue
                st.markdown(
                    f'<div class="resift-group-title">{html.escape(glabel)} ({len(members)})</div>',
                    unsafe_allow_html=True,
                )
                members.sort(
                    key=lambda s: (s["candidate_id"] if blind else (s.get("name") or s["candidate_id"])).lower()
                )
                for item in members:
                    cid = item["candidate_id"]
                    shown = cid if blind else (item.get("name") or cid)
                    flag_mark = " · Flag" if item.get("flags") else ""
                    if st.button(
                        f"{shown}{flag_mark}",
                        key=f"cand_{cid}",
                        type="primary" if cid == selected_cid else "secondary",
                        width="stretch",
                    ):
                        st.session_state["selected_cand_id"] = cid
                        st.session_state["override_quote"] = None
                        if item.get("records"):
                            st.session_state["selected_req_id"] = item["records"][0]["requirement_id"]
                        st.rerun()

        if st.button("Reload saved candidates", width="stretch"):
            _reload_saved_screenings()
            st.rerun()

    # --- Ask the pool ---
    _render_pool_search(screenings, blind)

    # --- Accuracy card (reads code/eval-results.txt) ---
    _render_accuracy_card()

    # --- Job description & editable requirements ---
    with st.expander("Job description & requirements", expanded=not screenings):
        jd_upload = st.file_uploader(
            "Upload JD (.txt or .pdf)", type=["txt", "pdf"], key="jd_uploader", label_visibility="collapsed"
        )
        if st.button("Load sample JD", width="stretch", disabled=not SAMPLE_JD.exists()):
            st.session_state["jd_text"] = SAMPLE_JD.read_text(encoding="utf-8").replace("\r\n", "\n")
            st.session_state["jd_source"] = SAMPLE_JD.name
            st.rerun()
        extract_clicked = st.button(
            "Extract requirements",
            type="primary",
            width="stretch",
            disabled=not st.session_state["jd_text"].strip() and jd_upload is None,
        )

        if jd_upload is not None and st.session_state.get("_last_jd_file") != (jd_upload.name, jd_upload.size):
            text, err = _read_uploaded_txt(jd_upload, "Job description")
            st.session_state["_last_jd_file"] = (jd_upload.name, jd_upload.size)
            if err:
                st.error(err)
            elif text is not None:
                st.session_state["jd_text"] = text
                st.session_state["jd_source"] = jd_upload.name

        if st.session_state["jd_text"]:
            st.caption(f"Loaded: `{st.session_state['jd_source'] or 'job description'}`")

        if extract_clicked:
            if not st.session_state["jd_text"].strip():
                st.warning("Upload a job description or click 'Load sample JD' first.")
            else:
                with st.spinner("Extracting requirements..."):
                    try:
                        reqs = core.extract_requirements(st.session_state["jd_text"])
                    except Exception as exc:
                        st.error(_friendly_error(exc, "Extracting requirements"))
                    else:
                        st.session_state["requirements"] = reqs
                        st.rerun()

        st.markdown("**Requirements (editable)**")
        editor_seed = st.session_state["requirements"] or [
            {"id": "", "text": "", "priority": "must", "kind": "evidence", "min_years": None}
        ]
        edited_rows = st.data_editor(
            editor_seed,
            num_rows="dynamic",
            width="stretch",
            hide_index=True,
            key="req_editor",
            column_config={
                "id": st.column_config.TextColumn("ID", width="small"),
                "text": st.column_config.TextColumn("Requirement", width="large"),
                "priority": st.column_config.SelectboxColumn(
                    "Priority", options=["must", "nice"], width="small", default="must"
                ),
                "kind": st.column_config.SelectboxColumn(
                    "Kind", options=["evidence", "experience_years"], width="medium", default="evidence"
                ),
                "min_years": st.column_config.NumberColumn("Years", min_value=0, step=1, width="small"),
            },
        )
        cleaned_draft = [
            row for row in edited_rows
            if str(row.get("id") or "").strip() or str(row.get("text") or "").strip()
        ]
        if st.session_state["requirements"] != cleaned_draft and cleaned_draft:
            st.session_state["requirements"] = cleaned_draft

    # --- Multi-resume upload & batch screening ---
    with st.expander(
        "Upload & screen resumes",
        expanded=not screenings or bool(st.session_state["batch_summary"]),
    ):
        uploads = st.file_uploader(
            "Upload resumes (.txt or .pdf)",
            accept_multiple_files=True,
            key="resume_uploader",
            label_visibility="collapsed",
        )
        if uploads:
            sig = tuple((f.name, f.size) for f in uploads)
            if st.session_state.get("_last_upload_sig") != sig:
                st.session_state["_last_upload_sig"] = sig
                queue = []
                seen_ids = set()
                for uploaded in uploads:
                    text, err = _read_uploaded_txt(uploaded, "Resume")
                    stem_key = Path(uploaded.name).stem.lower()
                    if err is None and stem_key in seen_ids:
                        text = None
                        err = (
                            f"Resume: duplicate filename '{uploaded.name}' — "
                            "rename the second file to screen both."
                        )
                    elif err is None:
                        seen_ids.add(stem_key)
                    queue.append({"name": uploaded.name, "text": text, "error": err})
                st.session_state["resume_queue"] = queue
                st.session_state["batch_results"] = [
                    {
                        "name": item["name"],
                        "state": "failed" if item["error"] else "queued",
                        "detail": item["error"] or "",
                    }
                    for item in queue
                ]

        samples = _sample_resumes()
        if samples:
            if st.button(f"Load all {len(samples)} sample resumes", width="stretch"):
                queue = [
                    {
                        "name": path.name,
                        "text": path.read_text(encoding="utf-8").replace("\r\n", "\n"),
                        "error": None,
                    }
                    for path in samples
                ]
                st.session_state["resume_queue"] = queue
                st.session_state["batch_results"] = [
                    {"name": item["name"], "state": "queued", "detail": ""} for item in queue
                ]
                st.rerun()

        queue = st.session_state["resume_queue"]
        valid_count = sum(1 for item in queue if not item.get("error"))
        if queue:
            st.caption(f"Queued: {valid_count} ready, {len(queue) - valid_count} invalid")
            if st.button("Clear queue", width="stretch"):
                st.session_state["resume_queue"] = []
                st.session_state["batch_results"] = []
                st.session_state["batch_summary"] = ""
                st.session_state["_last_upload_sig"] = None
                st.rerun()

        screen_label = f"Screen {valid_count} resumes" if valid_count != 1 else "Screen 1 resume"
        screen_clicked = st.button(
            screen_label, type="primary", width="stretch", disabled=valid_count == 0
        )

        progress_heading = st.empty()
        progress_box = st.empty()
        if st.session_state["batch_results"] and not screen_clicked:
            if st.session_state["batch_summary"]:
                progress_heading.caption(st.session_state["batch_summary"])
            _render_batch_progress(progress_box, st.session_state["batch_results"])

        if screen_clicked:
            reqs, err = _normalize_requirements(cleaned_draft)
            if err:
                st.warning(err)
            else:
                st.session_state["requirements"] = reqs
                results = [
                    {
                        "name": item["name"],
                        "state": "failed" if item.get("error") else "queued",
                        "detail": item["error"] or "",
                    }
                    for item in queue
                ]
                total = len(results)
                first_new_id = None
                done_count = 0
                fail_count = 0

                for idx, item in enumerate(queue):
                    if item.get("error"):
                        fail_count += 1
                        continue
                    results[idx]["state"] = "running"
                    results[idx]["detail"] = ""
                    progress_heading.caption(f"Screening {idx + 1} of {total}: {item['name']}")
                    _render_batch_progress(progress_box, results)
                    try:
                        screening = core.screen(item["name"], item["text"], reqs)
                        core.save_screening(screening)
                    except Exception as exc:
                        fail_count += 1
                        results[idx]["state"] = "failed"
                        results[idx]["detail"] = _friendly_error(exc, "Error")
                    else:
                        done_count += 1
                        results[idx]["state"] = "done"
                        results[idx]["detail"] = (
                            "Done" if st.session_state["demo_mode"] else "Saved"
                        )
                        _upsert_screening(screening)
                        if first_new_id is None:
                            first_new_id = screening["candidate_id"]
                    _render_batch_progress(progress_box, results)

                done_word = "done" if st.session_state["demo_mode"] else "saved"
                summary_msg = f"Finished: {done_count} {done_word}, {fail_count} failed."
                progress_heading.caption(summary_msg)
                st.session_state["batch_results"] = results
                st.session_state["batch_summary"] = summary_msg
                if first_new_id is not None:
                    st.session_state["selected_cand_id"] = first_new_id
                    st.session_state["override_quote"] = None
                    chosen = _current_screening()
                    if chosen and chosen.get("records"):
                        st.session_state["selected_req_id"] = chosen["records"][0]["requirement_id"]
                st.rerun()


def _render_override_control(screening: dict, selected_id: str) -> None:
    cid = screening["candidate_id"]
    records = screening.get("records") or []
    record = next((r for r in records if r["requirement_id"] == selected_id), None)
    if record is None:
        return

    with st.expander(f"Override status for {selected_id} (human decision)", expanded=False):
        orig_label = STATUS_LABELS.get(record["status"], (record["status"], ""))[0]
        st.caption(f"Original AI status remains visible: **{orig_label}**")
        existing = record.get("human_override")
        default_idx = STATUS_CHOICES.index(_effective_status(record)) if _effective_status(record) in STATUS_CHOICES else 0
        new_status = st.selectbox(
            "New status",
            options=list(STATUS_CHOICES),
            index=default_idx,
            format_func=lambda s: STATUS_LABELS[s][0],
            key=f"ov_status_{cid}_{selected_id}",
        )
        note = st.text_input(
            "Reason (required)",
            value=(existing or {}).get("note", ""),
            placeholder="Explain why you changed this status...",
            key=f"ov_note_{cid}_{selected_id}",
        )
        if st.button("Save override", key=f"ov_save_{cid}_{selected_id}", width="stretch"):
            if not note.strip():
                st.warning("Add a short note explaining why you changed this status.")
            else:
                try:
                    updated = core.override(screening, selected_id, new_status, note.strip())
                    core.save_screening(updated)
                except Exception as exc:
                    st.error(_friendly_error(exc, "Override"))
                else:
                    _upsert_screening(updated)
                    st.success(f"Saved human override for {selected_id}.")
                    st.rerun()


def _render_interview_panel(screening: dict, blind: bool) -> None:
    cid = screening["candidate_id"]
    resume_text = screening.get("resume_text", "")
    istate = _interview_state(cid)
    plan = istate["plan"]
    history = istate["history"]
    active = istate["active"]
    last = istate["last_decision"]

    st.markdown('<p class="resift-pane-title" style="margin-top:0.85rem;">Interview controller</p>', unsafe_allow_html=True)

    with st.container(border=True):
        btn_c1, btn_c2 = st.columns([0.65, 0.35])
        with btn_c1:
            start_label = "Refresh interview plan" if plan else "Start interview"
            if st.button(
                start_label,
                key=f"start_iv_{cid}",
                type="primary" if not active else "secondary",
                width="stretch",
            ):
                with st.spinner("Planning role-specific interview questions..."):
                    try:
                        new_plan = core.interview_plan(screening)
                    except Exception as exc:
                        st.error(_friendly_error(exc, "Interview plan"))
                    else:
                        istate["plan"] = new_plan
                        if not history:
                            istate["active"] = (
                                {"requirement_id": new_plan[0]["requirement_id"], "question": new_plan[0]["question"]}
                                if new_plan else None
                            )
                            istate["last_decision"] = None
                            istate["changed_req_id"] = None
                        if not new_plan:
                            st.info("No open requirements need interview questions.")
                        st.rerun()
        with btn_c2:
            has_saved_iv = any(r.get("interview") for r in screening.get("records") or [])
            if st.button(
                "Reset interview",
                key=f"reset_iv_{cid}",
                width="stretch",
                disabled=not (plan or history or last or has_saved_iv),
            ):
                cleared = copy.deepcopy(screening)
                for rec in cleared.get("records") or []:
                    rec["interview"] = None
                try:
                    core.save_screening(cleared)
                except Exception as exc:
                    st.error(_friendly_error(exc, "Reset interview"))
                else:
                    _upsert_screening(cleared)
                    st.session_state["interview_states"][cid] = {
                        "plan": [], "history": [], "active": None,
                        "last_decision": None, "changed_req_id": None,
                    }
                    st.session_state["override_quote"] = None
                    st.rerun()

        if last:
            action = last["action"]
            decision_cls = f"resift-card-decision resift-decision-{html.escape(action)}"
            a_quote = _mask_if_blind(last.get("answer_quote") or "", blind, resume_text)
            r_quote = _mask_if_blind(last.get("resume_quote") or "", blind, resume_text)
            reason = _mask_if_blind(last.get("reason") or "", blind, resume_text)

            quotes_html = ""
            if a_quote:
                quotes_html += (
                    '<div class="resift-quote-preview resift-quote-interview">'
                    f'<strong>Answer quote:</strong> {html.escape(a_quote)}</div>'
                )
            if r_quote:
                q_cls = "resift-quote-preview resift-quote-contradiction" if action == "contradiction" else "resift-quote-preview"
                quotes_html += (
                    f'<div class="{q_cls}"><strong>Resume quote:</strong> {html.escape(r_quote)}</div>'
                )
            st.markdown(
                f'<div class="{decision_cls}">'
                '<div class="resift-req-head">'
                f'<span class="resift-req-id">{html.escape(last["asked_id"])}</span>'
                f'{_badge_html(action, ACTION_LABELS)}'
                '</div>'
                f'<p class="resift-reason" style="opacity:0.92;margin-top:0.28rem;">{html.escape(reason)}</p>'
                f'{quotes_html}</div>',
                unsafe_allow_html=True,
            )
            if r_quote:
                if st.button("Show resume quote", key=f"show_iv_quote_{cid}_{len(history)}", width="stretch"):
                    st.session_state["selected_req_id"] = last["asked_id"]
                    st.session_state["override_quote"] = (
                        f"{last['asked_id']} · Controller resume quote",
                        last["resume_quote"],
                    )
                    st.rerun()

        if active and active.get("requirement_id"):
            plan_item = next((p for p in plan if p["requirement_id"] == active["requirement_id"]), None)
            shown_q = _mask_if_blind(active["question"], blind, resume_text)
            st.markdown(
                '<div class="resift-req-head" style="margin-top:0.45rem;">'
                f'<span class="resift-req-id">Ask about {html.escape(active["requirement_id"])}</span>'
                '</div>'
                f'<p class="resift-q-box">{html.escape(shown_q)}</p>',
                unsafe_allow_html=True,
            )
            if plan_item:
                shown_why = _mask_if_blind(plan_item.get("why") or "", blind, resume_text)
                good_items = plan_item.get("good_answer_includes") or []
                bullets = "".join(
                    f"<li>{html.escape(_mask_if_blind(g, blind, resume_text))}</li>" for g in good_items
                )
                why_html = f'<p class="resift-reason"><strong>Why:</strong> {html.escape(shown_why)}</p>' if shown_why else ""
                good_html = (
                    '<p class="resift-reason" style="margin-top:0.25rem;"><strong>Good answer includes:</strong></p>'
                    f'<ul class="resift-good-list">{bullets}</ul>'
                    if bullets else ""
                )
                st.markdown(why_html + good_html, unsafe_allow_html=True)

            answer = st.text_area(
                "Candidate answer",
                key=f"iv_ans_{cid}_{len(history)}",
                height=90,
                placeholder="Paste or type the candidate's answer...",
            )
            if st.button("Submit answer", key=f"submit_iv_{cid}_{len(history)}", type="primary", width="stretch"):
                if not answer.strip():
                    st.warning("Enter the candidate's answer before submitting.")
                else:
                    asked_id = active["requirement_id"]
                    new_history = history + [{
                        "requirement_id": asked_id,
                        "question": active["question"],
                        "answer": answer.strip(),
                    }]
                    with st.spinner("Choosing next interview move..."):
                        try:
                            step = core.next_step(screening, new_history)
                            updated_screening = step["screening"]
                            core.save_screening(updated_screening)
                        except Exception as exc:
                            st.error(_friendly_error(exc, "Interview controller"))
                        else:
                            _upsert_screening(updated_screening)
                            istate["history"] = new_history
                            istate["changed_req_id"] = asked_id
                            istate["last_decision"] = {
                                "action": step["action"],
                                "asked_id": asked_id,
                                "reason": step.get("reason", ""),
                                "answer_quote": step.get("answer_quote", ""),
                                "resume_quote": step.get("resume_quote", ""),
                            }
                            if step["action"] == "done" or not step.get("requirement_id"):
                                istate["active"] = None
                            else:
                                istate["active"] = {
                                    "requirement_id": step["requirement_id"],
                                    "question": step["question"],
                                }
                            st.session_state["selected_req_id"] = asked_id
                            if step.get("resume_quote"):
                                st.session_state["override_quote"] = (
                                    f"{asked_id} · Controller resume quote",
                                    step["resume_quote"],
                                )
                            else:
                                st.session_state["override_quote"] = None
                            st.rerun()
        elif last and last["action"] == "done":
            st.success("Interview complete — no open requirements remain.")
        elif not plan:
            st.caption("Click **Start interview** to generate questions for unclear and missing requirements.")

        if plan:
            with st.expander(f"Planned questions ({len(plan)})", expanded=False):
                for item in plan:
                    st.markdown(
                        f"**{item['requirement_id']}** — {_mask_if_blind(item['question'], blind, resume_text)}\n\n"
                        f"*Why:* {_mask_if_blind(item.get('why', ''), blind, resume_text)}"
                    )
                    for point in item.get("good_answer_includes") or []:
                        st.markdown(f"- {_mask_if_blind(point, blind, resume_text)}")

        if history:
            with st.expander(f"Interview turns ({len(history)})", expanded=False):
                for idx, turn in enumerate(history, start=1):
                    st.markdown(
                        f"**Turn {idx} ({turn['requirement_id']}):** "
                        f"{_mask_if_blind(turn['question'], blind, resume_text)}\n\n"
                        f"> {_mask_if_blind(turn['answer'], blind, resume_text)}"
                    )


def _render_report_tab(screening: dict, blind: bool) -> None:
    cid = screening["candidate_id"]
    req_by_id = {req["id"]: req for req in screening.get("requirements") or []}
    resume_text = screening.get("resume_text", "")

    notes_key = f"notes_input_{cid}"
    default_notes = st.session_state["notes_by_cand"].get(cid, "")
    notes = st.text_area(
        "Interview notes",
        value=default_notes,
        height=125,
        placeholder="Paste interview notes here. Only verbatim quotes from these notes are mapped.",
        key=notes_key,
    )
    if notes != default_notes:
        st.session_state["notes_by_cand"][cid] = notes
        _clear_evaluations(cid)

    eval_key = (cid, blind)
    if st.button("Generate evaluation", type="primary", key=f"eval_btn_{cid}", width="stretch"):
        with st.spinner("Mapping interview notes and building evaluation report..."):
            try:
                evaluation = core.evaluate(screening, notes, blind=blind)
            except Exception as exc:
                st.error(_friendly_error(exc, "Evaluation"))
            else:
                st.session_state["evaluations"][eval_key] = evaluation

    evaluation = st.session_state["evaluations"].get(eval_key)
    if not evaluation:
        st.caption("Paste interview notes (optional if live interview answers exist) and click **Generate evaluation**.")
        return

    st.markdown(
        '<div class="resift-card">'
        '<strong>Evaluation summary</strong>'
        f'<p class="resift-summary">{html.escape(_mask_if_blind(evaluation.get("summary") or "", blind, resume_text))}</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    assessed = evaluation.get("assessed") or []
    st.markdown(f"**Mapped interview findings ({len(assessed)})**")
    if not assessed:
        st.caption("No notes lines were mapped to requirements.")
    else:
        for item in assessed:
            rid = item.get("requirement_id", "")
            quote = _mask_if_blind(item.get("evidence_quote") or "", blind, resume_text)
            finding = _mask_if_blind(item.get("finding") or "", blind, resume_text)
            st.markdown(
                '<div class="resift-card">'
                f'<div class="resift-req-head"><span class="resift-req-id">{html.escape(rid)}</span></div>'
                f'<p class="resift-reason" style="opacity:0.92;">{html.escape(finding)}</p>'
                f'<div class="resift-quote-preview resift-quote-interview">{html.escape(quote)}</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    not_assessed = evaluation.get("not_assessed") or []
    st.markdown(f"**Not yet assessed ({len(not_assessed)})**")
    if not not_assessed:
        st.success("Nothing outstanding — every requirement has resume support or interview evidence.")
    else:
        items_html = "".join(
            f"<li><strong>{html.escape(rid)}:</strong> "
            f"{html.escape(req_by_id.get(rid, {}).get('text', ''))}</li>"
            for rid in not_assessed
        )
        st.markdown(
            f'<div class="resift-not-assessed"><ul style="margin:0 0 0 1.1rem;padding:0;">{items_html}</ul></div>',
            unsafe_allow_html=True,
        )

    report_md = evaluation.get("report_markdown") or ""
    # Shrink markdown headings in the on-screen preview only; downloaded .md stays untouched.
    preview_md = re.sub(
        r"^(#{1,4})(\s)",
        lambda match: "#" * min(6, len(match.group(1)) + 2) + match.group(2),
        report_md,
        flags=re.M,
    )
    with st.expander("Standard evaluation report preview", expanded=True):
        st.markdown(preview_md)
    st.download_button(
        "Download report (.md)",
        data=report_md,
        file_name=f"{cid}-evaluation.md",
        mime="text/markdown",
        key=f"dl_report_{cid}",
        width="stretch",
    )


def _render_middle_pane(blind: bool) -> None:
    st.markdown('<p class="resift-pane-title">2 · Evidence, interview &amp; report</p>', unsafe_allow_html=True)
    screening = _current_screening()
    if screening is None:
        st.markdown(
            '<div class="resift-empty">'
            '<strong>No candidates screened yet.</strong><br/>'
            'Load a job description and resumes on the left, extract or enter requirements, '
            'and click <b>Screen resumes</b>. Evidence, interview controls, and reports appear here.'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    cid = screening["candidate_id"]
    resume_text = screening.get("resume_text", "")
    istate = _interview_state(cid)
    changed_id = istate["changed_req_id"]

    display_name = cid if blind else (screening.get("name") or cid)
    summary_text = _mask_if_blind(screening.get("summary") or "", blind, resume_text)
    gkey = _group_key(screening)
    glabel = dict(GROUPS).get(gkey, gkey)
    st.markdown(
        '<div class="resift-card">'
        f'<p class="resift-cand-name">{html.escape(display_name)}</p>'
        f'<p class="resift-cand-meta">Group: {html.escape(glabel)} · Source: {html.escape(screening.get("source", ""))}'
        + (" · Blind mode active" if blind else "")
        + '</p>'
        f'<p class="resift-summary">{html.escape(summary_text)}</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    profile = screening.get("profile") or {}
    with st.expander("Extracted profile (skills, experience, projects, qualifications)", expanded=False):
        skills = profile.get("skills") or []
        st.markdown("**Skills:** " + (", ".join(skills) if skills else "None extracted"))
        experience = profile.get("experience") or []
        if experience:
            st.markdown("**Experience**")
            for job in experience:
                dates = " – ".join(p for p in (job.get("start"), job.get("end")) if p)
                st.markdown(f"- **{job.get('title', '')}**, {job.get('company', '')} ({dates})")
        projects = profile.get("projects") or []
        st.markdown("**Projects:** " + (", ".join(projects) if projects else "None extracted"))
        if blind:
            st.markdown("**Qualifications:** Hidden in blind mode.")
        else:
            quals = profile.get("qualifications") or []
            st.markdown("**Qualifications:** " + (", ".join(quals) if quals else "None extracted"))

    tab_ev, tab_rep = st.tabs(["Evidence & Interview", "Evaluation & Report"])

    with tab_ev:
        req_by_id = {req["id"]: req for req in screening.get("requirements") or []}
        records = screening.get("records") or []
        if not records:
            st.info("No requirement records returned for this screening.")
        else:
            selected_id = st.session_state["selected_req_id"]
            if not any(r["requirement_id"] == selected_id for r in records):
                selected_id = records[0]["requirement_id"]
                st.session_state["selected_req_id"] = selected_id

            st.caption("Columns shown: **Resume evidence** and **Interview**. Click Highlight to inspect the quote.")
            for record in records:
                rid = record["requirement_id"]
                req = req_by_id.get(rid, {"text": rid, "priority": "must"})
                eff_status = _effective_status(record)
                orig_status = record["status"]
                override = record.get("human_override")
                iv = record.get("interview")
                is_selected = rid == selected_id
                is_updated = rid == changed_id
                prio = req.get("priority", "must")
                prio_cls = "resift-prio resift-prio-must" if prio == "must" else "resift-prio"

                shown_quote = _mask_if_blind(record.get("quote") or "", blind, resume_text).strip()
                shown_reason = _mask_if_blind(record.get("reason") or "", blind, resume_text)

                was_html = ""
                ov_note_html = ""
                if override:
                    orig_label = STATUS_LABELS.get(orig_status, (orig_status, ""))[0]
                    was_html = f'<span class="resift-was">Was: {html.escape(orig_label)}</span>'
                    ov_note = _mask_if_blind(override.get("note") or "", blind, resume_text)
                    if ov_note:
                        ov_note_html = (
                            '<div class="resift-quote-preview resift-quote-override">'
                            f'<strong>Override note:</strong> {html.escape(ov_note)}</div>'
                        )

                iv_badge_html = ""
                iv_quote_html = ""
                if iv and iv.get("status"):
                    iv_badge_html = (
                        f' <span class="resift-lbl">Interview:</span>'
                        f'{_badge_html(iv["status"], INTERVIEW_LABELS)}'
                    )
                    iv_q = _mask_if_blind(iv.get("quote") or "", blind, resume_text).strip()
                    if iv_q:
                        iv_q_cls = (
                            "resift-quote-preview resift-quote-contradiction"
                            if iv["status"] == "contradiction"
                            else "resift-quote-preview resift-quote-interview"
                        )
                        iv_quote_html = f'<div class="{iv_q_cls}"><strong>Interview quote:</strong> {html.escape(iv_q)}</div>'

                updated_pill = (
                    ' <span class="resift-badge resift-badge-updated">Updated live</span>'
                    if is_updated else ""
                )

                quote_html = ""
                if shown_quote:
                    q_cls = "resift-quote-preview resift-quote-preview-active" if is_selected else "resift-quote-preview"
                    quote_html = f'<div class="{q_cls}">{html.escape(shown_quote)}</div>'

                prov_source = str(record.get("source") or "")
                prov_step = str(record.get("step") or "")
                prov_provider = str(record.get("provider") or "")
                prov_model = str(record.get("model") or "")
                prov_model_str = f"{prov_provider}/{prov_model}" if prov_model else prov_provider
                prov_html = (
                    '<div style="font-size:0.71rem;opacity:0.66;margin-top:0.26rem;'
                    'font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">'
                    f'{html.escape(prov_source)} · {html.escape(prov_step)} · '
                    f'{html.escape(prov_model_str)}</div>'
                )

                card_html = (
                    '<div class="resift-req-head">'
                    f'<span class="resift-req-id">{html.escape(rid)}</span>'
                    f'<span class="{prio_cls}">{html.escape(PRIORITY_LABELS.get(prio, prio))}</span>'
                    f'<span class="resift-lbl">Resume:</span>{_badge_html(eff_status, STATUS_LABELS)}{was_html}'
                    f'{iv_badge_html}{updated_pill}'
                    '</div>'
                    f'<p class="resift-req-text">{html.escape(req.get("text", ""))}</p>'
                    f'<p class="resift-reason">{html.escape(shown_reason)}</p>'
                    f'{quote_html}{iv_quote_html}{ov_note_html}{prov_html}'
                )

                if is_updated:
                    info_col, btn_col = st.columns([0.80, 0.20], vertical_alignment="center")
                    with info_col:
                        st.markdown(f'<div class="resift-card-updated">{card_html}</div>', unsafe_allow_html=True)
                    with btn_col:
                        if st.button(
                            "Showing" if is_selected else "Highlight",
                            key=f"row_{cid}_{rid}",
                            type="primary" if is_selected else "secondary",
                            width="stretch",
                        ):
                            st.session_state["selected_req_id"] = rid
                            st.session_state["override_quote"] = None
                            st.rerun()
                else:
                    with st.container(border=True):
                        info_col, btn_col = st.columns([0.80, 0.20], vertical_alignment="center")
                        with info_col:
                            st.markdown(card_html, unsafe_allow_html=True)
                        with btn_col:
                            if st.button(
                                "Showing" if is_selected else "Highlight",
                                key=f"row_{cid}_{rid}",
                                type="primary" if is_selected else "secondary",
                                width="stretch",
                            ):
                                st.session_state["selected_req_id"] = rid
                                st.session_state["override_quote"] = None
                                st.rerun()

            _render_override_control(screening, selected_id)
            _render_interview_panel(screening, blind)

    with tab_rep:
        _render_report_tab(screening, blind)


def _render_trust_panels(screening: dict, blind: bool) -> None:
    resume_text = screening.get("resume_text", "")
    flags = screening.get("flags") or []
    if flags:
        st.markdown(f"**Flags ({len(flags)})**")
        for flag in flags:
            ftype = html.escape(str(flag.get("type", "flag")).replace("_", " ").title())
            fmsg = _mask_if_blind(str(flag.get("message", "")), blind, resume_text)
            fquote = _mask_if_blind(str(flag.get("quote", "")), blind, resume_text)
            quote_line = (
                f'<div style="margin-top:0.25rem;font-family:monospace;">{html.escape(fquote)}</div>'
                if fquote else ""
            )
            st.markdown(
                f'<div class="resift-flag"><strong>{ftype}:</strong> {html.escape(fmsg)}{quote_line}</div>',
                unsafe_allow_html=True,
            )
    else:
        st.caption("Flags: none raised for this candidate.")

    # --- Agent steps (trace) ---
    trace = screening.get("trace") or []
    failed_count = sum(1 for entry in trace if not entry.get("ok", True))
    trace_label = f"Agent steps ({len(trace)} calls · {failed_count} fallback/failed)" if trace else "Agent steps (0)"
    with st.expander(trace_label, expanded=bool(trace)):
        if not trace:
            st.caption("No model call trace recorded for this screening.")
        else:
            rows_html = []
            for entry in trace:
                ok = bool(entry.get("ok", True))
                step = html.escape(str(entry.get("step", "")))
                provider = html.escape(str(entry.get("provider", "")))
                model = html.escape(str(entry.get("model", "")))
                ms = entry.get("ms", 0)
                time_label = "Cached (0 ms)" if (ok and ms == 0) else f"{ms} ms"
                badge = (
                    '<span class="resift-badge resift-badge-supported">OK</span>'
                    if ok else '<span class="resift-badge resift-badge-unclear">Fallback</span>'
                )
                err_text = entry.get("error") or ""
                err_html = (
                    f'<div style="opacity:0.85;margin-top:0.15rem;">'
                    f'{html.escape(_mask_if_blind(str(err_text), blind, resume_text))}</div>'
                    if err_text else ""
                )
                cls = "resift-trace-row" if ok else "resift-trace-row resift-trace-fail"
                model_str = f"{provider} / {model}" if model else provider
                rows_html.append(
                    f'<div class="{cls}">'
                    f'<div class="resift-req-head"><strong>{step}</strong> {badge} '
                    f'<span style="opacity:0.75;">{html.escape(time_label)}</span></div>'
                    f'<div style="font-family:monospace;opacity:0.88;">{model_str}</div>'
                    f'{err_html}</div>'
                )
            st.markdown("".join(rows_html), unsafe_allow_html=True)

    # --- Audit trail ---
    records = screening.get("records") or []
    selected_id = st.session_state["selected_req_id"]
    with st.expander(f"Audit trail ({len(records)} records)", expanded=bool(records)):
        if not records:
            st.caption("No requirement records to audit.")
        else:
            audit_html = []
            for rec in records:
                rid = rec["requirement_id"]
                is_active = rid == selected_id
                cls = "resift-audit-row resift-audit-active" if is_active else "resift-audit-row"
                source = html.escape(str(rec.get("source", "")))
                step = html.escape(str(rec.get("step", "")))
                provider = html.escape(str(rec.get("provider", "")))
                model = html.escape(str(rec.get("model", "")))
                model_str = f"{provider}/{model}" if model else provider
                orig_label = STATUS_LABELS.get(rec["status"], (rec["status"], ""))[0]
                rec_quote = _mask_if_blind(rec.get("quote") or "", blind, resume_text)
                q_line = (
                    f'<div style="font-family:monospace;opacity:0.85;">Resume: {html.escape(rec_quote)}</div>'
                    if rec_quote else ""
                )
                iv = rec.get("interview")
                iv_line = ""
                if iv and iv.get("status"):
                    iv_q = _mask_if_blind(iv.get("quote") or "", blind, resume_text)
                    iv_lbl = INTERVIEW_LABELS.get(iv["status"], (iv["status"], ""))[0]
                    iv_line = (
                        f'<div style="opacity:0.9;">Interview: <strong>{html.escape(iv_lbl)}</strong>'
                        + (f" — {html.escape(iv_q)}" if iv_q else "")
                        + '</div>'
                    )
                ov = rec.get("human_override")
                ov_line = ""
                if ov:
                    ov_lbl = STATUS_LABELS.get(ov.get("status", ""), (ov.get("status", ""), ""))[0]
                    ov_note = _mask_if_blind(ov.get("note") or "", blind, resume_text)
                    ov_at = html.escape(str(ov.get("at", "")))
                    ov_line = (
                        f'<div style="color:#d8b4fe;">Override: <strong>{html.escape(ov_lbl)}</strong>'
                        f' ({ov_at}) — {html.escape(ov_note)}</div>'
                    )
                audit_html.append(
                    f'<div class="{cls}">'
                    f'<strong>{html.escape(rid)}</strong> · AI: {html.escape(orig_label)} · '
                    f'<span style="opacity:0.78;">{source} · {step} · {model_str}</span>'
                    f'{q_line}{iv_line}{ov_line}</div>'
                )
            st.markdown("".join(audit_html), unsafe_allow_html=True)


def _render_right_pane(blind: bool) -> None:
    st.markdown('<p class="resift-pane-title">3 · Resume viewer &amp; trust</p>', unsafe_allow_html=True)
    screening = _current_screening()
    if screening is None:
        st.markdown(
            '<div class="resift-empty">'
            'Resume text, flags, agent steps, and audit log appear here once a candidate is '
            'selected. Clicking any evidence row or pool source highlights the exact quoted line.'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    resume_text = screening.get("resume_text", "")
    records = screening.get("records") or []
    selected = next(
        (r for r in records if r["requirement_id"] == st.session_state["selected_req_id"]),
        None,
    )
    override_q = st.session_state.get("override_quote")
    if override_q:
        source_label, quote = override_q
    else:
        source_label = selected["requirement_id"] if selected else ""
        quote = (selected or {}).get("quote") or ""

    resume_html, match_state = _highlight_resume(resume_text, quote, blind)

    flags_count = len(screening.get("flags") or [])
    mode_label = "Masked view (Blind mode)" if blind else "Original text"
    flag_tag = f" · **{flags_count} flag{'s' if flags_count != 1 else ''}**" if flags_count else ""
    st.caption(
        f"{mode_label} · Selected: **{source_label}**{flag_tag}"
        if source_label else f"{mode_label}{flag_tag}"
    )

    if source_label and match_state == "empty":
        st.info(f"No matching quote in the resume for {source_label}.")
    elif source_label and match_state == "missing":
        st.warning("Selected quote could not be matched verbatim in the displayed text.")

    st.markdown(f'<div class="resift-resume">{resume_html}</div>', unsafe_allow_html=True)
    _render_trust_panels(screening, blind)


def main() -> None:
    st.set_page_config(
        page_title="Resift",
        page_icon=str(FAVICON_PATH) if FAVICON_PATH.exists() else None,
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(CSS, unsafe_allow_html=True)
    try:
        _init_state()
        _sync_demo_mode()
        blind = bool(st.session_state["blind_mode"])
        _render_header()

        left_col, mid_col, right_col = st.columns([0.26, 0.44, 0.30], gap="medium")
        with left_col:
            _render_left_pane(blind)
        with mid_col:
            _render_middle_pane(blind)
        with right_col:
            _render_right_pane(blind)
    except Exception:
        logger.exception("Unhandled error while rendering Resift")
        st.error(
            "Something went wrong while displaying Resift. Refresh the page and try again."
        )


if __name__ == "__main__":
    main()
