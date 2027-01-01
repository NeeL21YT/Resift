# Demo script (works with no API keys)

Demo mode only replays what has been run before, so copy each text exactly.

## Start

```bash
DEMO_MODE=1 streamlit run code/app.py
```

The eight sample candidates are already loaded. To show the upload as well: **Load sample JD**,
**Extract requirements**, **Load all 8 sample resumes**, **Screen 8 resumes**.

If someone has already run the demo, restore the clean copies first: `git checkout code/cache`

## 1. Date conflict

Select **Arjun Das** (`resume-06`). The summary claims five years; the role dates show about two.

## 2. Interview

Click **Start interview**. Submit these four answers in order.

A vague answer (the controller probes):

```
I have been doing product work for a while and it went well.
```

A contradiction:

```
I joined Learnloop as a product manager in 2025.
```

Still not resolved (the controller moves on to SQL):

```
Before February 2025 my title was Marketing Executive, so I have been a product manager for less than two years.
```

A concrete answer (covered, and the row updates):

```
I wrote the SQL myself: a weekly retention query by signup group. It showed a week-two drop on hard quizzes, so we added hints and week-two retention rose from 31% to 38%.
```

## 3. Report

Paste into **Interview notes**, then click **Generate evaluation**:

```
Wrote a weekly retention query in SQL and used it to decide to add quiz hints.
Ran an A/B test on quiz difficulty and shipped the easier first round.
```

## 4. Ask the pool

```
Who has shipped an AI feature but lacks SQL evidence on their resume?
```

```
Who has run A/B tests?
```

"Who is best?" also works: it is refused by code, with the evidence offered instead.

## 5. Hidden instructions

Select **resume-08**'s candidate. The line addressed to the AI is flagged and was never sent to it.

## What will not work in demo mode

Any other answer, note, question, job description or resume shows "not in demo cache".
Changing a status with an override, then starting an interview or asking the pool, does too.
