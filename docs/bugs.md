# Logic Bugs & Review Notes (Antigravity → Claude Code)

Checked all 8 live screenings in `Resift/code/cache/screenings/resume-01.json` through `resume-08.json` (generated on `main` at `d4114a6`) against `sample-data/answer-key.csv`.

- **Answer key score:** **12 / 12 pass**
- **Key flags:** `resume-06` raised `date_conflict` (`R1`), `resume-08` raised `embedded_instruction`.
- **Quote verification:** Every non-empty quote across all 8 screenings matched verbatim in both original text and `core.mask()` output.

## Items for Claude Code to review

### 1. Low — Borderline evidence judgment on `resume-07`, `R6`
- **Resume:** `resume-07.txt`
- **Requirement:** `R6` ("Has done user research, such as interviews.")
- **Expected:** `unclear` (passive attendance vs conducting interviews)
- **Actual:** `supported` with quote `"Joined user interviews run by the research team."` (`gemini/gemini-3.5-flash-lite`)
- **Note:** The candidate joined interviews *run by another team* rather than running them. Worth reviewing whether the screener prompt should clarify observing/joining vs leading user research.

### 2. Low — Empty quote on `unclear` for `resume-06`, `R3`
- **Resume:** `resume-06.txt`
- **Requirement:** `R3` ("Uses SQL to analyze product data.")
- **Expected:** `unclear` with the `Skills: SQL` line quoted (consistent with `resume-02` `R3`)
- **Actual:** `unclear` with `quote: ""` (`gemini/gemini-3.1-flash-lite`)
- **Note:** Status matches the answer key, and `02-build-spec.md` allows empty quotes on `unclear`, but the UI shows `"No matching quote"` instead of highlighting the SQL skill mention.

### 3. Low — Singular/plural grammar in date check (`checks.py`)
- **Resume:** `resume-03.txt`
- **Requirement:** `R1`
- **Expected:** `"Role dates show 2 years 1 month as product manager; 3 years are required."`
- **Actual:** `"Role dates show 2 years 1 months as product manager; 3 years are required."`
- **Note:** Minor singular/plural formatting polish in `code/checks.py`.
