# Resift — Streamlit Community Cloud Deploy Guide (Stage 8)

> No API keys or passwords ever belong in Git. All sample data and cached demo responses use fictional resumes only.

## Before deploying (checklist)

1. Confirm Claude Code has finished Stage 8 on `main` (demo cache committed in `code/cache/`, `DEMO_MODE=1` supported, `code/cache/` contains only fictional `sample-data/` results).
2. Confirm `ui` and `main` are merged and pushed to GitHub.
3. Confirm no `.env`, `docs/post*`, or real candidate files are tracked in Git.

## Manual deployment steps (Streamlit Community Cloud)

1. Open https://share.streamlit.io and sign in with GitHub.
2. Click **Create app** → choose your Resift GitHub repository.
3. Set:
   - **Branch:** `main`
   - **Main file path:** `code/app.py`
4. Open **Advanced settings → Secrets** and add (replace placeholders with your real values — **do not commit these**):
   ```toml
   GEMINI_API_KEY = "<your-gemini-key>"
   GROQ_API_KEY = "<your-groq-key>"
   APP_PASSWORD = "<strong-password-for-live-mode>"
   DEMO_MODE = "1"
   ```
5. Click **Deploy** and wait for the build to finish (installs `code/requirements.txt`: `requests`, `streamlit`).

## Post-deploy verification (golden path)

1. Open the live public URL in a fresh browser window (incognito).
2. Confirm the app starts in **Demo mode (cached)** with the **Made-up resumes only** notice visible.
3. Try toggling **Demo mode** OFF: confirm it prompts for `APP_PASSWORD`, rejects a wrong password, and stays in Demo mode.
4. Walk the golden path in Demo mode:
   - Load sample candidate groups (`All must-haves evidenced`, `1–2 to check`, `3 or more to check`).
   - Open `Arjun Das (fictional)` (`resume-06`) and check the `Date Conflict` flag and highlighted `R1` line.
   - Start interview → copy the exact vague answer (and subsequent scripted answers) from `code/demo-script.md` (demo mode only replays cached inputs) → verify `Probe` + live row update.
   - Open `Evaluation & Report` → generate report → download `.md`.
   - Ask `"Who is best?"` in **Ask the pool** → confirm ranking refusal + clickable sources.
   - Toggle **Blind mode** ON → confirm names, email, education, and quotes are masked.
   - Expand **Agent steps** (`trace`) and **Audit log** → confirm provider, model, timing, and override provenance appear.
5. Check the same URL on a phone viewport for readability.
6. Record the live link for `README.md` (Stage 12) and submission.
