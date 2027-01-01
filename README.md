<p align="center"><img src="assets/logo.png" alt="Resift logo: a receipt with one highlighted line" width="128"></p>

<h1 align="center">Resift</h1>

<p align="center"><b>Every hiring claim, with receipts.</b></p>

> Built for Product Space's Agentic AI Hackathon '27 (01/01–01/03/2027), Problem Statement 3: HireFlow.

## The problem

Recruiters and hiring managers screen piles of resumes, then interview. Keyword filters and single match scores hide why a candidate was passed over. They can reward keyword stuffing and miss strong people with unusual backgrounds.

Resift takes a second look: for each job requirement, it shows the resume line that supports it, what is unclear and what is missing. The name joins "receipts" and "sift".

## Features

- [x] Upload a job description and resumes (`.txt` or `.pdf`)
- [x] Extract skills, experience, projects and qualifications
- [x] Map each requirement to evidence: Supported, Unclear or Not found
- [x] Group candidates by evidence coverage
- [x] Candidate summaries
- [x] Role-specific interview questions
- [x] Interview controller that picks the next move and updates evidence live
- [x] Blind mode: masks names, emails, education lines and gendered words before calling the AI
- [x] Map interview notes to requirements and list what was not assessed
- [x] Standard evaluation report
- [x] Plain-English questions over the candidate pool
- [x] Audit trail with human override
- [x] Gemini and Groq client with model fallback
- [x] Demo mode (`DEMO_MODE=1`) that replays cached fictional runs with no API keys
- [x] Rate limit on model calls, and password-protected live mode for public deployments

## How it works

![Resift architecture: job description and resumes flow through requirements, screener, code checks, interview planner, controller, evaluator, and human decision, with the pool analyst reading saved records.](docs/architecture.png)

## Principles

- No match scores, rankings or hire/reject recommendations
- Every "Supported" claim needs an exact quote, checked in code
- Text inside a resume is treated as data, never as instructions
- Dates and quote checks are done in code, not by the model
- A person makes every decision

## Tech stack

Python, Streamlit, JSON files, and the Gemini and Groq APIs.

Models are tried from first to last until one returns a usable answer:

| Provider | Models |
|---|---|
| Gemini | `gemini-helium`, `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite` |
| Groq | `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b` |

## Demo mode (no API keys needed)

Resift ships with a cached walkthrough built from the fictional resumes in `sample-data/`:

```bash
DEMO_MODE=1 streamlit run code/app.py
```

Follow [code/demo-script.md](code/demo-script.md) for the exact scripted steps (date conflict, live interview controller, evaluation report, pool questions, and embedded-instruction flagging). In demo mode, any input not already cached shows `"not in demo cache"`. Demo mode saves nothing, so refreshing the page starts over.

## Live mode

```bash
git clone https://github.com/NeeL21YT/Resift.git
cd Resift
pip install -r code/requirements.txt
cp code/.env.example code/.env    # add GEMINI_API_KEY and/or GROQ_API_KEY
python code/check_keys.py
streamlit run code/app.py
```

Tested with Python 3.11. Never commit `code/.env`.

On public deployments (see [docs/deploy.md](docs/deploy.md)), the app starts in Demo mode; set `APP_PASSWORD` as a host secret to gate switching to Live API mode.

Two guards protect the API quota, both counted across all visitors:

- **Model calls:** 20 a minute and 200 a day. Change them with `LIMIT_PER_MINUTE` and `LIMIT_PER_DAY`. Cached answers do not count.
- **Password guesses:** five wrong tries lock live mode for 15 minutes.

## Tests

```bash
python code/test_core.py      # offline tests with a stand-in model, no keys needed
python code/check_stage8.py   # the whole demo on the real screen, no keys or network
python code/eval.py           # accuracy against the answer key, needs keys
```

## Project structure

```
assets/        logo, favicon and social preview image
code/          logic, model client, Streamlit app, and demo script
code/cache/    cached fictional demo runs for DEMO_MODE=1
docs/          wireframe, screenshots, bug log, and deploy guide
sample-data/   made-up job description, resumes and answer key
```

## Data and privacy

All sample resumes are fictional. Do not upload real candidate data: it is sent to third-party AI services, and free tiers may use it to improve their products.

## Test results

**35 of 36** checks correct over three fresh runs (real models, demo mode off, empty cache each run) against the 12 labeled checks in [sample-data/answer-key.csv](sample-data/answer-key.csv) — **5.5 seconds per resume on average**. Full output: [code/eval-results.txt](code/eval-results.txt).

| Run | Score | Flags (`resume-06` date conflict / `resume-08` embedded instruction) | Avg / slowest per resume | Answered by |
|---|---|---|---|---|
| 1 | 12 of 12 | Both raised | 9.8 s / 48.3 s | `gemini/gemini-3.5-flash-lite` ×7, `gemini/gemini-3.1-flash-lite` ×1 (after one timeout and several HTTP 429/503) |
| 2 | 12 of 12 | Both raised | 3.0 s / 4.7 s | `gemini/gemini-3.5-flash-lite` ×8 |
| 3 | 11 of 12 | Both raised | 3.6 s / 5.9 s | `gemini/gemini-3.5-flash-lite` ×6, `gemini/gemini-3.1-flash-lite` ×2 |

The single miss was in Run 3 (`resume-02`, `R2`): expected `unclear`, got `not_found` (`gemini-3.5-flash-lite`). Run 1 was slow because one model timed out before a fallback answered.

Read these numbers with care:
- The checks are few, and prompts were adjusted against these same made-up resumes — this is **not** accuracy on unseen resumes.
- **Only screening is scored** here, not the interview controller, evaluation report, or pool questions.
- Seconds per resume exclude the requirements extraction step; a model that stops responding is waited on for up to 45 seconds before fallback, so cold starts can be much slower.

### Groq as the fallback

If a Gemini model is rate limited, fails or stops responding, the next model is tried, then Groq. With every Gemini model made to return HTTP 429, a request was answered by Groq's `openai/gpt-oss-120b`. When every model is rate limited, Resift waits for the limit to clear (up to about a minute per request) and tries again.

We also turned Gemini off and ran on Groq's free tier alone (01/01/2027). It is a backup, not an equal replacement:

| Groq only | Result |
|---|---|
| Screening at full speed, two runs back to back | 10 of 12 and 9 of 12, both flags raised. All 16 resumes were screened, although rate limits made the second run slower (6.7 s per resume on average, 15.4 s at most) |
| Screening with 30 seconds between resumes, one run | 10 of 12, both flags raised |
| Interview, report and pool questions, with pauses | All returned answers. The interview controller took a different path from the demo script and reached the contradiction one turn later |

That is 29 of 36 over the three screening runs, against 35 of 36 with Gemini answering. Groq's misses: `resume-02` `R2` expected `unclear`, got `not_found` (all three runs); `resume-06` `R3` expected `unclear`, got `supported` (two runs); `resume-07` `R5` expected `not_found`, got `unclear` (two runs). The interview, report and pool answers were not scored.

## Limitations

- A matching quote shows what the resume says, not that it is true
- AI extraction can miss or misread evidence, so review it
- Free API rate limits can slow screening, and their daily caps can stop it. This is most likely when Gemini is unavailable and Groq is on its own
- Scanned PDFs cannot be read, and PDFs with columns or sidebars may be read out of order
- Blind mode finds the name on the first line, so a PDF that starts with something else may not have it hidden
- Blind mode does not catch a college name written outside an education line or section
- In live mode, screenings are saved on the server, so other visitors to the same deployment can see them
- The rate limit and password lockout reset when the app restarts

## Team

<table align="center">
  <tr>
    <td align="center" width="240"><b>Nilutpal</b></td>
    <td align="center" width="240"><b>Laxmi</b></td>
  </tr>
</table>

## Hackathon

| | |
|---|---|
| **Event** | Product Space's Agentic AI Hackathon '27 |
| **Problem statement** | 3, HireFlow: AI that helps hiring teams screen and interview |
| **Dates** | 01/01/2027 to 01/03/2027 |

---

<p align="center">Built by <b>Nilutpal</b> &amp; <b>Laxmi</b><br><i>Every hiring claim, with receipts.</i></p>
