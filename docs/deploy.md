# Resift — Streamlit Community Cloud Deploy Guide (Stage 8)

> No API keys or passwords ever belong in Git. All sample data and cached demo responses use fictional resumes only.

## Before deploying (checklist)

1. Confirm `code/cache/` is committed on `main` (contains only fictional `sample-data/` results).
2. Confirm `ui` and `main` are merged and pushed to GitHub.
3. Confirm no `.env`, `docs/post*`, `docs/narration*`, or real candidate files are tracked in Git.

## Manual deployment steps (Streamlit Community Cloud)

1. Open https://share.streamlit.io and sign in with GitHub.
2. Click **Create app**, then choose your Resift GitHub repository.
3. Set:
   - **Branch:** `main`
   - **Main file path:** `code/app.py`
4. Open **Advanced settings -> Secrets** and add (replace placeholders with your real values — **do not commit these**). Streamlit secrets are **TOML**, so **every value needs quotes**:
   ```toml
   GEMINI_API_KEY = "<your-gemini-key>"
   GROQ_API_KEY = "<your-groq-key>"
   APP_PASSWORD = "<strong-password-for-live-mode>"
   DEMO_MODE = "1"
   LIMIT_PER_MINUTE = "20"
   LIMIT_PER_DAY = "200"
   ```
   Real model calls are capped across all visitors at **20 a minute** and **200 a day** by default (controlled by `LIMIT_PER_MINUTE` and `LIMIT_PER_DAY`). Cached answers and demo mode do not count. Password guesses are locked for 15 minutes after 5 wrong tries across all sessions. Both limits reset when the app restarts.
5. Click **Deploy** and wait for the build to finish (installs `code/requirements.txt`: `requests`, `streamlit`, `pypdf`).

## Post-deploy verification (golden path)

1. Open the live public URL in a fresh browser window (incognito).
2. Confirm the app starts in **Demo mode (cached)** with the **Made-up resumes only** notice visible.
3. Try toggling **Demo mode** off: confirm it prompts for `APP_PASSWORD`, rejects a wrong password, and stays in Demo mode (clicking the toggle again closes the prompt).
4. Walk the golden path in Demo mode:
   - Check the candidate groups (`All must-haves evidenced`, `1–2 to check`, `3 or more to check`).
   - Open `Arjun Das (fictional)` (`resume-06`) and check the `Date Conflict` flag and highlighted `R1` line.
   - Start interview -> copy the exact vague answer (and subsequent scripted answers) from `code/demo-script.md` (demo mode only replays cached inputs) -> verify `Probe` + live row update.
   - Open `Evaluation & Report` -> paste the exact notes from `code/demo-script.md` -> generate report -> download `.md`.
   - Ask `"Who is best?"` (or a scripted question from `code/demo-script.md`) in **Ask the pool** -> confirm ranking refusal + clickable sources.
   - Toggle **Blind mode** on -> confirm names, email, education lines, and quotes are masked.
   - Expand **Agent steps** (`trace`) and **Audit trail** -> confirm source, step, provider, model, timing, and override provenance appear.
5. Check the same URL on a phone viewport for readability.
6. Note that new `.pdf` or `.txt` files outside the demo cache can only be screened in live mode (unlocked with `APP_PASSWORD`).
