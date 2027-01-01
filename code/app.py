"""Resift — Stage 4 Streamlit screen.

Imports only from core.py. Supports multi-file resume upload, per-resume screening
progress with fault isolation, a candidate list, verbatim quote highlighting in an
HTML-escaped resume viewer, and Blind mode via core.mask(). Never shows match
scores, percentages, rankings, or hire/reject recommendations.
"""
from __future__ import annotations

import html
import math
import re
import sys
from pathlib import Path

import streamlit as st

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import core  # noqa: E402

SAMPLE_DIR = CODE_DIR.parent / "sample-data"
SAMPLE_JD = SAMPLE_DIR / "job-description.txt"

STATUS_LABELS = {
    "supported": ("Supported", "resift-badge-supported"),
    "unclear": ("Unclear", "resift-badge-unclear"),
    "not_found": ("Not found", "resift-badge-not-found"),
}
PRIORITY_LABELS = {"must": "Must", "nice": "Nice"}

CSS = """
<style>
  .block-container { padding-top: 3.4rem !important; padding-bottom: 1.5rem; max-width: 1480px; }
  .resift-topbar {
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;
    gap: 0.65rem; padding-bottom: 0.55rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.35);
    margin-bottom: 0.75rem;
  }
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
  .resift-card {
    background: rgba(148, 163, 184, 0.1);
    border: 1px solid rgba(148, 163, 184, 0.3); border-radius: 10px;
    padding: 0.85rem 1rem; margin-bottom: 0.7rem; color: inherit;
  }
  .resift-cand-name { font-size: 1.12rem; font-weight: 700; color: inherit; margin: 0; }
  .resift-cand-meta { font-size: 0.8rem; color: inherit; opacity: 0.72; margin-top: 0.12rem; }
  .resift-summary { font-size: 0.9rem; color: inherit; line-height: 1.48; margin: 0.5rem 0 0 0; }
  .resift-badge {
    display: inline-block; font-size: 0.74rem; font-weight: 700;
    padding: 0.16rem 0.52rem; border-radius: 999px; white-space: nowrap;
    border: 1px solid transparent;
  }
  .resift-badge-supported { color: #14532d; background: #dcfce7; border-color: #4ade80; }
  .resift-badge-unclear { color: #78350f; background: #fef3c7; border-color: #f59e0b; }
  .resift-badge-not-found { color: #7f1d1d; background: #fee2e2; border-color: #f87171; }
  .resift-prio {
    display: inline-block; font-size: 0.68rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.04em; color: #1e293b; background: #e2e8f0;
    border: 1px solid #cbd5e1; padding: 0.1rem 0.4rem; border-radius: 4px;
  }
  .resift-prio-must { color: #1e3a8a; background: #dbeafe; border-color: #60a5fa; }
  .resift-req-head { display: flex; align-items: center; gap: 0.45rem; flex-wrap: wrap; }
  .resift-req-id { font-weight: 700; color: inherit; font-size: 0.92rem; }
  .resift-req-text { font-size: 0.87rem; color: inherit; margin: 0.25rem 0 0.2rem 0; line-height: 1.38; }
  .resift-reason { font-size: 0.8rem; color: inherit; opacity: 0.76; margin: 0.15rem 0 0 0; line-height: 1.35; }
  .resift-quote-preview {
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.76rem; color: inherit; opacity: 0.92;
    background: rgba(148, 163, 184, 0.14);
    border-left: 3px solid rgba(148, 163, 184, 0.65);
    padding: 0.28rem 0.5rem; margin-top: 0.35rem;
    white-space: pre-wrap; word-break: break-word; border-radius: 0 4px 4px 0;
  }
  .resift-quote-preview-active {
    background: #fef9c3; border-left-color: #ca8a04; color: #422006; opacity: 1;
  }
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
  .resift-empty {
    background: rgba(148, 163, 184, 0.08); border: 1px dashed rgba(148, 163, 184, 0.45);
    border-radius: 10px; padding: 1.25rem 1rem; color: inherit; opacity: 0.85;
    font-size: 0.88rem; text-align: center;
  }
  .resift-was { font-size: 0.74rem; color: inherit; opacity: 0.72; margin-left: 0.35rem; }
  .resift-file-row {
    font-size: 0.78rem; padding: 0.24rem 0.45rem; margin-bottom: 0.25rem;
    border-radius: 6px; border: 1px solid rgba(148, 163, 184, 0.25);
    background: rgba(148, 163, 184, 0.07); color: inherit;
    word-break: break-word;
  }
  .resift-file-done { border-color: #4ade80; background: rgba(220, 252, 231, 0.14); }
  .resift-file-fail { border-color: #f87171; background: rgba(254, 226, 226, 0.16); }
  .resift-file-run { border-color: #f59e0b; background: rgba(254, 243, 199, 0.14); }
</style>
"""


def _init_state() -> None:
    defaults = {
        "jd_text": "",
        "jd_source": "",
        "requirements": [],
        "resume_queue": [],
        "batch_results": [],
        "screenings": [],
        "selected_cand_id": None,
        "selected_req_id": None,
        "blind_mode": False,
        "loaded_saved": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    if not st.session_state["loaded_saved"]:
        st.session_state["loaded_saved"] = True
        _reload_saved_screenings()


def _reload_saved_screenings() -> None:
    try:
        saved = core.load_screenings()
    except Exception:
        saved = []
    if saved:
        st.session_state["screenings"] = saved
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


def _read_uploaded_txt(uploaded_file, label: str) -> tuple[str | None, str | None]:
    """Validate and decode an uploaded .txt file without leaking tracebacks."""
    name = uploaded_file.name
    if Path(name).suffix.lower() != ".txt":
        return None, f"{label}: please upload a plain text (.txt) file (got '{name}')."
    raw = uploaded_file.getvalue()
    if not raw or not raw.strip():
        return None, f"{label}: '{name}' is empty."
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


def _status_badge_html(status: str) -> str:
    label, cls = STATUS_LABELS.get(status, (status.replace("_", " ").title(), "resift-badge-unclear"))
    return f'<span class="resift-badge {cls}">{html.escape(label)}</span>'


def _highlight_resume(resume_text: str, quote: str, blind: bool) -> tuple[str, str]:
    """Return (safe_html, match_state) where match_state is matched|empty|missing.

    Escapes all resume text before inserting the highlight <mark> tag.
    """
    display_text = core.mask(resume_text) if blind else resume_text
    display_text = display_text.replace("\r\n", "\n")
    display_quote = (core.mask(quote) if blind else quote).strip()
    if not display_quote:
        return html.escape(display_text).replace("\n", "<br/>"), "empty"

    words = display_quote.split()
    pattern = r"\s+".join(re.escape(word) for word in words)
    match = re.search(pattern, display_text)
    if not match:
        return html.escape(display_text).replace("\n", "<br/>"), "missing"

    before = html.escape(display_text[:match.start()])
    hit = html.escape(display_text[match.start():match.end()])
    after = html.escape(display_text[match.end():])
    rendered = f'{before}<mark class="resift-hl">{hit}</mark>{after}'.replace("\n", "<br/>")
    return rendered, "matched"


def _normalize_requirements(rows: list[dict]) -> tuple[list[dict] | None, str | None]:
    """Validate rows from the editable table before passing them to core.screen()."""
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
            "id": rid,
            "text": text,
            "priority": priority,
            "kind": kind,
            "min_years": min_years,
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


def _render_header() -> None:
    top_left, top_right = st.columns([0.82, 0.18], vertical_alignment="center")
    with top_left:
        st.markdown(
            '<div class="resift-topbar">'
            '<div><span class="resift-title">Resift</span>'
            '<span class="resift-tagline">Every hiring claim, with receipts.</span></div>'
            '<span class="resift-notice">Made-up resumes only — do not upload real candidate data</span>'
            '</div>',
            unsafe_allow_html=True,
        )
    with top_right:
        st.toggle(
            "Blind mode",
            key="blind_mode",
            help="Hides candidate name and education, masks the resume viewer, and masks quotes.",
        )


def _render_left_pane(blind: bool) -> None:
    st.markdown('<p class="resift-pane-title">1 · Intake &amp; candidates</p>', unsafe_allow_html=True)

    # --- Job description ---
    with st.container(border=True):
        st.markdown("**Job description**")
        jd_upload = st.file_uploader(
            "Upload JD (.txt)", type=["txt"], key="jd_uploader", label_visibility="collapsed"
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
            with st.expander("View job description", expanded=False):
                st.text(st.session_state["jd_text"])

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

    # --- Editable requirements ---
    with st.container(border=True):
        st.markdown("**Requirements (editable)**")
        if not st.session_state["requirements"]:
            st.caption("Extract from a job description, or add rows below.")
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
    with st.container(border=True):
        st.markdown("**Resumes (upload one or more)**")
        uploads = st.file_uploader(
            "Upload resumes (.txt)",
            accept_multiple_files=True,
            key="resume_uploader",
            label_visibility="collapsed",
        )
        if uploads:
            sig = tuple((f.name, f.size) for f in uploads)
            if st.session_state.get("_last_upload_sig") != sig:
                st.session_state["_last_upload_sig"] = sig
                queue = []
                for uploaded in uploads:
                    text, err = _read_uploaded_txt(uploaded, "Resume")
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
                st.session_state["_last_upload_sig"] = None
                st.rerun()

        screen_label = f"Screen {valid_count} resumes" if valid_count != 1 else "Screen 1 resume"
        screen_clicked = st.button(
            screen_label,
            type="primary",
            width="stretch",
            disabled=valid_count == 0,
        )

        progress_heading = st.empty()
        progress_box = st.empty()
        if st.session_state["batch_results"] and not screen_clicked:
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
                        "detail": item.get("error") or "",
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
                        results[idx]["detail"] = "Saved"
                        _upsert_screening(screening)
                        if first_new_id is None:
                            first_new_id = screening["candidate_id"]
                    _render_batch_progress(progress_box, results)

                progress_heading.caption(f"Finished: {done_count} saved, {fail_count} failed.")
                st.session_state["batch_results"] = results
                if first_new_id is not None:
                    st.session_state["selected_cand_id"] = first_new_id
                    chosen = _current_screening()
                    if chosen and chosen.get("records"):
                        st.session_state["selected_req_id"] = chosen["records"][0]["requirement_id"]

    # --- Candidate list (alphabetical, no rankings) ---
    with st.container(border=True):
        screenings = st.session_state["screenings"]
        st.markdown(f"**Candidates ({len(screenings)})**")
        if not screenings:
            st.caption("No candidates screened yet.")
        else:
            def _sort_key(item: dict) -> str:
                label = item["candidate_id"] if blind else (item.get("name") or item["candidate_id"])
                return label.lower()

            selected_cid = st.session_state["selected_cand_id"]
            for item in sorted(screenings, key=_sort_key):
                cid = item["candidate_id"]
                shown = cid if blind else (item.get("name") or cid)
                flag_mark = " · Flag" if item.get("flags") else ""
                is_active = cid == selected_cid
                if st.button(
                    f"{shown}{flag_mark}",
                    key=f"cand_{cid}",
                    type="primary" if is_active else "secondary",
                    width="stretch",
                ):
                    st.session_state["selected_cand_id"] = cid
                    if item.get("records"):
                        st.session_state["selected_req_id"] = item["records"][0]["requirement_id"]
                    st.rerun()

        if st.button("Reload saved candidates", width="stretch"):
            _reload_saved_screenings()
            st.rerun()


def _render_middle_pane(blind: bool) -> None:
    st.markdown('<p class="resift-pane-title">2 · Evidence table</p>', unsafe_allow_html=True)
    screening = _current_screening()
    if screening is None:
        st.markdown(
            '<div class="resift-empty">'
            '<strong>No candidates screened yet.</strong><br/>'
            'Load a job description and one or more resumes on the left, extract or enter '
            'requirements, and click <b>Screen resumes</b>. Every claim appears here with its '
            'exact resume line.'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    display_name = screening["candidate_id"] if blind else (screening.get("name") or screening["candidate_id"])
    summary_text = core.mask(screening.get("summary") or "") if blind else (screening.get("summary") or "")
    st.markdown(
        '<div class="resift-card">'
        f'<p class="resift-cand-name">{html.escape(display_name)}</p>'
        f'<p class="resift-cand-meta">Source: {html.escape(screening.get("source", ""))}'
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

    req_by_id = {req["id"]: req for req in screening.get("requirements") or []}
    records = screening.get("records") or []
    if not records:
        st.info("No requirement records returned for this screening.")
        return

    selected_id = st.session_state["selected_req_id"]
    if not any(r["requirement_id"] == selected_id for r in records):
        selected_id = records[0]["requirement_id"]
        st.session_state["selected_req_id"] = selected_id

    st.caption("Select a row to highlight its exact line in the resume viewer.")
    for record in records:
        rid = record["requirement_id"]
        req = req_by_id.get(rid, {"text": rid, "priority": "must"})
        eff_status = _effective_status(record)
        orig_status = record["status"]
        override = record.get("human_override")
        is_selected = rid == selected_id
        prio = req.get("priority", "must")
        prio_cls = "resift-prio resift-prio-must" if prio == "must" else "resift-prio"

        raw_quote = record.get("quote") or ""
        shown_quote = core.mask(raw_quote).strip() if (blind and raw_quote) else raw_quote.strip()
        shown_reason = core.mask(record.get("reason") or "") if blind else (record.get("reason") or "")

        was_html = ""
        if override:
            orig_label = STATUS_LABELS.get(orig_status, (orig_status, ""))[0]
            was_html = f'<span class="resift-was">Was: {html.escape(orig_label)}</span>'

        quote_html = ""
        if shown_quote:
            q_cls = "resift-quote-preview resift-quote-preview-active" if is_selected else "resift-quote-preview"
            quote_html = f'<div class="{q_cls}">{html.escape(shown_quote)}</div>'

        with st.container(border=True):
            info_col, btn_col = st.columns([0.80, 0.20], vertical_alignment="center")
            with info_col:
                st.markdown(
                    '<div class="resift-req-head">'
                    f'<span class="resift-req-id">{html.escape(rid)}</span>'
                    f'<span class="{prio_cls}">{html.escape(PRIORITY_LABELS.get(prio, prio))}</span>'
                    f'{_status_badge_html(eff_status)}{was_html}'
                    '</div>'
                    f'<p class="resift-req-text">{html.escape(req.get("text", ""))}</p>'
                    f'<p class="resift-reason">{html.escape(shown_reason)}</p>'
                    f'{quote_html}',
                    unsafe_allow_html=True,
                )
            with btn_col:
                if st.button(
                    "Showing" if is_selected else "Highlight",
                    key=f"row_{screening['candidate_id']}_{rid}",
                    type="primary" if is_selected else "secondary",
                    width="stretch",
                ):
                    st.session_state["selected_req_id"] = rid
                    st.rerun()


def _render_right_pane(blind: bool) -> None:
    st.markdown('<p class="resift-pane-title">3 · Resume viewer</p>', unsafe_allow_html=True)
    screening = _current_screening()
    if screening is None:
        st.markdown(
            '<div class="resift-empty">'
            'Resume text appears here once a candidate is selected. Clicking any evidence row '
            'highlights the exact quoted line.'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    records = screening.get("records") or []
    selected = next(
        (r for r in records if r["requirement_id"] == st.session_state["selected_req_id"]),
        None,
    )
    quote = (selected or {}).get("quote") or ""
    resume_html, match_state = _highlight_resume(screening.get("resume_text", ""), quote, blind)

    mode_label = "Masked view (Blind mode)" if blind else "Original text"
    if selected:
        st.caption(f"{mode_label} · Selected: **{selected['requirement_id']}**")
    else:
        st.caption(mode_label)

    if selected and match_state == "empty":
        st.info(f"No matching quote in the resume for {selected['requirement_id']}.")
    elif selected and match_state == "missing":
        st.warning("Selected quote could not be matched verbatim in the displayed text.")

    st.markdown(f'<div class="resift-resume">{resume_html}</div>', unsafe_allow_html=True)

    flags = screening.get("flags") or []
    if flags:
        st.markdown("**Flags**")
        for flag in flags:
            ftype = html.escape(str(flag.get("type", "flag")).replace("_", " ").title())
            fmsg = str(flag.get("message", ""))
            fquote = str(flag.get("quote", ""))
            if blind:
                fmsg = core.mask(fmsg)
                fquote = core.mask(fquote)
            quote_line = (
                f'<div style="margin-top:0.25rem;font-family:monospace;">{html.escape(fquote)}</div>'
                if fquote
                else ""
            )
            st.markdown(
                f'<div class="resift-flag"><strong>{ftype}:</strong> {html.escape(fmsg)}{quote_line}</div>',
                unsafe_allow_html=True,
            )


def main() -> None:
    st.set_page_config(page_title="Resift", layout="wide", initial_sidebar_state="collapsed")
    st.markdown(CSS, unsafe_allow_html=True)
    _init_state()
    blind = bool(st.session_state["blind_mode"])
    _render_header()

    left_col, mid_col, right_col = st.columns([0.27, 0.41, 0.32], gap="medium")
    with left_col:
        _render_left_pane(blind)
    with mid_col:
        _render_middle_pane(blind)
    with right_col:
        _render_right_pane(blind)


if __name__ == "__main__":
    main()
