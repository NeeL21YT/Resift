# Resift — Three-Pane Screen Wireframe (Stage 1)

> Plan for `code/app.py` against the Stage 2 contract in `code/core.py` (`e547151`).
> No match scores, percentages, star ratings, rankings, or hire/reject recommendations appear anywhere.

## Global Header Bar (above all three panes)

```text
+---------------------------------------------------------------------------------------------------+
| Resift — Every hiring claim, with receipts.     [Made-up resumes only]   [Blind mode] [Demo mode] |
+---------------------------------------------------------------------------------------------------+
```

- **Data notice banner:** persistent subtle notice: `"Demo data only: do not upload real candidate resumes."`
- **Blind mode toggle:** when ON, hides `name` (shows `candidate_id`), hides `profile["qualifications"]`, displays `mask(resume_text)`, and passes every quote through `mask()` before rendering or highlighting it.
- **Demo mode toggle:** calls `set_demo_mode(on)`. Public deployments start in Demo mode; leaving Demo mode requires `APP_PASSWORD` when configured.

---

## Overall Three-Pane Layout

```text
+---------------------------+----------------------------------------+------------------------------+
| LEFT PANE (~24%)          | MIDDLE PANE (~46%)                     | RIGHT PANE (~30%)            |
| Intake, Groups & Pool Q&A | Candidate Evidence, Interview & Report | Receipts, Flags & Audit      |
+---------------------------+----------------------------------------+------------------------------+
| 1. Job Description        | Candidate header (masked if Blind ON)  | 1. Resume Viewer             |
|    - Upload .txt / sample | Candidate summary + Extracted profile  |    - HTML-escaped text       |
|    - Extract requirements |   (skills, experience, projects,       |    - Selected quote          |
|    - Editable req list    |    qualifications hidden if Blind ON)  |      highlighted             |
| 2. Resumes                |                                        |    - Masked if Blind ON      |
|    - Multi-upload / sample| Tabs:                                  |                              |
|    - Screen progress      |  [Evidence] [Interview] [Report]       | 2. Flags (prominent)         |
| 3. Candidate Groups       |                                        |    - embedded_instruction    |
|    - All must-haves       | Evidence tab:                          |    - date_conflict           |
|      evidenced            |   Table: Req | Priority | Resume |     |    - quote_rejected          |
|    - 1-2 to check         |          Interview | Override          |                              |
|    - 3 or more to check   |   Click row -> highlight quote right   | 3. Agent Steps (trace)       |
|    (alphabetical inside   |   Override form (status + req'd note)  |    - step, provider, model,  |
|     each group)           |                                        |      ms, ok/error, fallbacks |
| 4. Ask the Pool           | Interview tab:                         |                              |
|    - Plain-English input  |   Planner questions (why, good answer) | 4. Audit Log                 |
|    - Answer + clickable   |   Live controller (`next_step`):       |    - source, step, provider, |
|      source chips         |     action, reason, answer/resume      |      model per record        |
|                           |     quotes, live interview update      |    - human override history  |
|                           |                                        |      (status, note, at)      |
|                           | Report tab:                            |                              |
|                           |   Interview notes box -> Evaluate      |                              |
|                           |   Summary + mapped findings            |                              |
|                           |   "Not yet assessed" list              |                              |
|                           |   Report preview + Markdown download   |                              |
+---------------------------+----------------------------------------+------------------------------+
```

---

## Pane 1 — Left Pane: Intake, Groups & Pool Q&A

### Sections
1. **Job description intake**
   - Upload `.txt` job description or click **Load sample JD**.
   - **Extract requirements** button calls `extract_requirements(jd_text)`.
   - Editable requirements list showing `id`, `text`, `priority` (`must` / `nice`), `kind` (`experience_years` / `evidence`), `min_years`. Users can edit text/priority/years, add a row, or delete a row before screening.
2. **Resume intake**
   - Multi-file uploader (`.txt`) plus **Load sample resumes** button.
   - **Screen resumes** button calls `screen(source_name, resume_text, requirements)` one file at a time and calls `save_screening(...)`.
   - Per-file status indicator (`Queued` / `Screening` / `Done` / `Failed`). One failed resume never stops the rest.
3. **Candidate groups** (loaded via `load_screenings()`)
   - Exact labels (no counts expressed as percentages, no rankings):
     - **All must-haves evidenced** (`group == "all_musts"`)
     - **1–2 to check** (`group == "some_gaps"`)
     - **3 or more to check** (`group == "many_gaps"`)
   - Sorted **alphabetically** within each group (`candidate_id` when Blind mode is ON, `name` when Blind mode is OFF).
   - Clicking a candidate loads them into the Middle and Right panes.
4. **Ask the pool**
   - Text input for plain-English questions (e.g., `"Who has shipped an AI feature but lacks SQL evidence?"`) + **Ask** button calling `ask_pool(question, screenings)`.
   - Renders `answer` and clickable `sources` chips (`candidate_id · requirement_id`). Clicking a source selects that candidate, selects that requirement row, and highlights the quote in the Right pane (masked if Blind mode is ON).

### States — Left Pane
| State | Display |
|---|---|
| **Empty** | JD and resume uploaders visible with short guidance and sample-data buttons. Groups show `"No candidates screened yet."` Pool Q&A input is disabled with hint `"Screen at least one candidate to ask questions."` |
| **Loading** | Requirements extraction shows spinner `"Extracting requirements..."`. Multi-resume screening shows a per-file progress list (`filename: Screening...` with count `k of N`, never a match percentage). Pool Q&A shows spinner `"Checking saved records..."` while keeping the candidate list clickable. |
| **Error** | Empty/wrong file type shows inline validation warning (no traceback). Failed JD extraction keeps the pasted/uploaded JD and shows a plain message (plus demo-cache notice if `NotInDemoCache`). Failed resume shows a red chip next to that filename only, with retry button; other resumes finish normally. Failed pool query shows inline error banner without clearing saved screenings. |

---

## Pane 2 — Middle Pane: Evidence, Interview & Report

### Candidate Header & Structured Profile (shared across tabs)
- **Header:** displays `name` (or `candidate_id` when Blind mode is ON), `source`, group pill, and count of flags (click scrolls/focuses Flags in Right pane).
- **Summary:** renders `screening["summary"]` (2–3 factual sentences).
- **Extracted profile** (collapsible expander, collapsed or compact by default):
  - **Skills** (`profile["skills"]`)
  - **Experience** (`profile["experience"]`: `title`, `company`, `start`–`end`, `bullets`)
  - **Projects** (`profile["projects"]`)
  - **Qualifications** (`profile["qualifications"]` — **hidden completely** when Blind mode is ON, replaced with `"Hidden in blind mode."`)

### Tab A — Evidence
- Table columns:
  1. **Requirement** (`id` + `text`)
  2. **Priority** (`Must` / `Nice`)
  3. **Resume evidence** — word + color pill (never numbers/percentages):
     - `Supported` (green)
     - `Unclear` (amber)
     - `Not found` (gray/red outline)
     - When `human_override` is set, displays **override status** prominently with a subtle `"Was: <original status>"` label so the original stays visible.
  4. **Interview** — live status from `record["interview"]`:
     - `—` (`null`)
     - `Covered` (green)
     - `Contradiction` (amber/red)
     - `Still open` (amber)
     - Row briefly/clearly highlighted when updated by the most recent `next_step` call.
  5. **Quote / Reason** — short reason and truncated quote (passed through `mask()` if Blind mode is ON).
- **Row selection:** clicking a row highlights that quote in the Right pane's Resume Viewer (and selects its Audit Log entry).
- **Human override control** (below table, for the selected requirement):
  - Status selector (`supported` / `unclear` / `not_found`), **required** note text box, **Save override** button calling `override(screening, requirement_id, status, note)` and `save_screening(...)`.
  - Submit stays disabled or shows inline error if note is blank.
  - Updates group membership immediately in Left pane if a must-have changed.

### Tab B — Interview
- **Interview plan** (loaded via `interview_plan(screening)`):
  - Lists planned questions (must-haves first), showing `requirement_id`, `question`, `why`, and `good_answer_includes` bullets.
- **Live interview controller** (`next_step(screening, history)`):
  - Shows active question (`requirement_id`, `question`).
  - Candidate answer textarea + **Submit answer** button (appends Turn `{requirement_id, question, answer}` to `history`, calls `next_step`).
  - Controller decision card for the previous turn (`history[-1]`):
    - **Action badge:** `probe`, `covered`, `contradiction`, `move_on`, or `done`
    - **Reason:** one-sentence explanation
    - **Answer quote:** verbatim from `answer_quote`
    - **Resume quote:** verbatim from `resume_quote` (passed through `mask()` if Blind mode is ON; click highlights it in Right pane)
  - Live evidence table preview / badge sync: updates `screening` in state, persists via `save_screening(...)`, and highlights the changed requirement row in Tab A.
  - **Reset interview** button clears `history` in session (with confirmation).

### Tab C — Evaluation & Report
- **Interview notes box:** multiline textarea for raw interview notes + **Generate evaluation** button calling `evaluate(screening, notes)`.
- **Evaluation summary:** renders `evaluation["summary"]`.
- **Mapped findings (`evaluation["assessed"]`):** table of `requirement_id`, `evidence_quote`, `finding`.
- **Not yet assessed (`evaluation["not_assessed"]`):** prominent checklist of requirement IDs + text with no resume support and no interview evidence.
- **Report preview & download:** renders `evaluation["report_markdown"]` (with Blind mode reminder if Blind mode is ON — note `report_markdown` comes from `core.py`, so download button exports `evaluation["report_markdown"]` as `<candidate_id>-evaluation.md`). Explicit line: `"Decision: to be made by the hiring team."`

### States — Middle Pane
| State | Display |
|---|---|
| **Empty** | No candidate selected: centered card `"Select a candidate from the left pane, or upload and screen a resume to begin."` Inside Interview tab before starting: `"Click Start interview to generate questions for unclear and missing requirements."` Inside Report tab before evaluating: `"Paste interview notes and click Generate evaluation to build the report."` |
| **Loading** | Tab-scoped spinners without wiping existing data: `"Saving override..."`, `"Choosing next interview move..."`, `"Building evaluation report..."`. Disable submit buttons during calls to prevent double clicks. |
| **Error** | Inline plain-English alert per tab (never raw traceback). Missing override note shows `"Add a short note explaining why you changed this status."` Placeholder/API failures preserve typed answer or notes so the user never loses input. `NotInDemoCache` tells the user to turn Demo mode off. |

---

## Pane 3 — Right Pane: Resume Viewer, Flags & Audit

### Sections
1. **Resume viewer**
   - Displays `mask(screening["resume_text"])` when Blind mode is ON, or `screening["resume_text"]` when OFF.
   - All resume text is **HTML-escaped (`html.escape`) before** inserting `<mark>` highlight tags around the selected quote (passed through `mask()` when Blind mode is ON).
   - Header shows current highlighted source (`Requirement ID · Resume quote` or `Interview resume quote` or `Pool source`).
   - If the selected record has no quote (e.g., `not_found` or `quote_rejected`), displays `"No matching quote in the resume for this requirement."` without fake highlighting.
2. **Flags** (shown prominently above agent steps whenever `screening["flags"]` is non-empty)
   - Distinct styled cards per flag `type`:
     - `embedded_instruction` — `"Instruction attempt ignored"`
     - `date_conflict` — `"Timeline discrepancy"`
     - `quote_rejected` — `"Quote check rejected"`
   - Shows `message` and `quote` (HTML-escaped; passed through `mask()` if Blind mode is ON).
   - Shows compact `"No flags raised"` badge when empty.
3. **Agent steps (`screening["trace"]`)**
   - Compact table/expander: `Step | Provider | Model | Time (ms) | Status | Error / fallback note`.
   - Failed fallback attempts (`ok == False`) stay visible so recruiters see model retries (e.g., Gemini rate limit falling back to Groq) and cached calls (`ms == 0`).
4. **Audit log**
   - Per-record provenance table (highlighting the selected requirement row):
     - `requirement_id`, `source`, `step`, `provider`, `model`
     - Original `status` and `quote`
     - `human_override` (`status`, `note`, `at`) when present, kept beside the original
     - `interview` (`status`, `quote`) when present

### States — Right Pane
| State | Display |
|---|---|
| **Empty** | No candidate selected: `"Resume text, flags, agent steps, and audit log appear here once a candidate is selected."` Candidate selected with no row clicked: full resume rendered without highlights and hint `"Click an evidence row or pool source to highlight its quote."` |
| **Loading** | When switching/screening a candidate, shows `"Loading resume and audit trail..."` skeleton/spinner. Keeps prior pane layout stable so the screen doesn't jump. |
| **Error** | If a quote cannot be located verbatim inside the displayed (or masked) resume text, renders the escaped resume safely without highlight and shows `"Selected quote could not be matched verbatim in the displayed text."` Never injects unescaped HTML or shows a traceback. |

---

## Requirement Coverage Check (all 13 items from `AGENTS.md` §3)

| # | Problem statement requirement | Pane | Widget / Section | `core.py` source |
|---|---|---|---|---|
| 1 | Upload a job description and resumes | Left | JD uploader + multi-resume uploader (+ sample loaders) | `extract_requirements`, `screen`, `save_screening` |
| 2 | Extract skills, experience, projects, qualifications | Middle | Candidate header -> Extracted profile expander (qualifications hidden in Blind mode) | `screening["profile"]` |
| 3 | Map experience to each job requirement | Middle + Right | Evidence table rows linked to highlighted quote in Resume viewer | `screening["records"]` |
| 4 | Flag missing or unclear information | Middle + Right | `Unclear` / `Not found` pills in Evidence table + prominent Flags cards | `record["status"]`, `screening["flags"]` |
| 5 | Group candidates | Left | Candidate groups (`All must-haves evidenced`, `1–2 to check`, `3 or more to check`, alphabetical) | `screening["group"]` |
| 6 | Structured candidate summaries | Middle | Candidate summary block above tabs | `screening["summary"]` |
| 7 | Role-specific interview questions per candidate | Middle (Interview tab) | Interview plan list (`question`, `why`, `good_answer_includes`) | `interview_plan` |
| 8 | Live follow-up questions chosen by controller | Middle (Interview tab) | Answer box -> controller decision card (`action`, `reason`, `answer_quote`, `resume_quote`) + live `Interview` column | `next_step`, `record["interview"]` |
| 9 | Summarize interview notes and map evidence | Middle (Report tab) | Notes input -> evaluation summary + `assessed` table | `evaluate` |
| 10 | List evaluation areas still unanswered | Middle (Report tab) | `"Not yet assessed"` checklist | `evaluation["not_assessed"]` |
| 11 | Standard evaluation report | Middle (Report tab) | Markdown preview + download button (`.md`) | `evaluation["report_markdown"]` |
| 12 | Natural-language queries over candidate pool | Left | Ask the pool input + answer + clickable source chips | `ask_pool` |
| 13 | Audit trail of what produced each insight | Right | Agent steps (`trace`) + Audit log (`source`, `step`, `provider`, `model`, `human_override`) | `screening["trace"]`, `screening["records"]` |

---

## Explicitly Prohibited in the UI
- Match scores, percentages, fit meters, progress-as-fit bars, star ratings, or numeric candidate ranks.
- Hire / reject / shortlist / advance recommendations.
- Raw Python tracebacks or printing `.env` / API keys.
- Rendering unescaped resume text as HTML.
- Replacing or hiding original AI status after a human override.
- Sorting candidates by gap count *within* a group (always alphabetical inside each group).

## Contract Status Note (as of `e547151`)
- **Real in `core.py`:** `extract_requirements`, `screen`, `mask`, `override`, `save_screening`, `load_screenings`.
- **Placeholders in `core.py` (wired in Stages 5–6):** `interview_plan`, `next_step`, `evaluate`, `ask_pool`.
- **Minor detail to verify in Stage 6:** `evaluate()["report_markdown"]` includes `screening["name"]` — in Stage 6/8 confirm whether Blind mode should hide or warn on download (do not modify `core.py` from `ui`; log in `docs/bugs.md` if needed).
