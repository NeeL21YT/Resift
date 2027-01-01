# Resift

**Every hiring claim, with receipts.**

> **Status: in development** for Product Space's Agentic AI Hackathon '27 (01/01–01/03/2027), Problem Statement 3: HireFlow. Unticked features below are not built yet.

## The problem

Keyword filters and single match scores hide why a candidate was passed over. They can reward keyword stuffing and miss strong people with unusual backgrounds.

Resift takes a second look: for each job requirement, it shows the resume line that supports it, what is unclear and what is missing. The name joins "receipts" and "sift".

## Features

- [ ] Upload a job description and resumes
- [ ] Extract skills, experience, projects and qualifications
- [ ] Map each requirement to evidence: Supported, Unclear or Not found
- [ ] Group candidates by evidence coverage
- [ ] Candidate summaries
- [ ] Role-specific interview questions
- [ ] Interview controller that picks the next move and updates evidence live
- [ ] Blind mode: the AI never sees names, emails or colleges
- [ ] Map interview notes to requirements and list what was not assessed
- [ ] Standard evaluation report
- [ ] Plain-English questions over the candidate pool
- [ ] Audit trail with human override
- [x] Gemini and Groq client with model fallback

## How it works

```mermaid
flowchart LR
    JD[Job description] --> A[Requirements agent]
    R[Resumes] --> B[Screener agent]
    A --> B
    B --> C{Checks in code}
    C --> D[Interview planner]
    D --> E[Interview controller]
    E --> E
    E --> F[Evaluator]
    F --> H[Human decides]
    C --> G[Pool analyst]
```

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

## Getting started

```bash
git clone <your-repo-url>
cd <repo-folder>
pip install -r code/requirements.txt
cp code/.env.example code/.env    # add GEMINI_API_KEY and/or GROQ_API_KEY
python code/check_keys.py
```

Once the app is built:

```bash
streamlit run code/app.py
```

Never commit `code/.env`.

## Project structure

```
code/          logic and model client (screen to be added)
sample-data/   made-up job description, resumes and answer key
```

## Data and privacy

All sample resumes are fictional. Do not upload real candidate data: it is sent to third-party AI services, and free tiers may use it to improve their products.

## Test results

Not measured yet.

## Limitations

- A matching quote shows what the resume says, not that it is true
- AI extraction can miss or misread evidence, so review it
- Free API rate limits can slow or stop screening

## Links

- Live demo: _coming soon_
- Demo video: _coming soon_

## Team

- _Your name and LinkedIn_
