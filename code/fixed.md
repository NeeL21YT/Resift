# Fixes for docs/bugs.md (Stage 7)

1. **Joining another team's interviews counted as user research (resume-07 R6).** The screener is now told that only joining, attending or helping with work others ran is "unclear".
2. **No quote on an "unclear" skill (resume-06 R3).** The screener is now told to quote the line that mentions it, including a skills list.
3. **"1 months" in the date check.** Singular and plural are now handled.
4. **Summary stated a contradicted claim (resume-06).** Found in the Stage 4 screenshot. The screener is told not to total years, and code removes such sentences when there is a date conflict.

Screenings saved before this fix keep the old text until the resumes are screened again.

## Found while building demo mode (Stage 8)

- The controller could move on after one follow-up. Code now allows it only after two.
- "Candidates 1, 3 and 4" in a pool answer was not turned back into candidate IDs. It is now.
- A small model marked a skills-list keyword "not found" and missed a candidate in "who lacks
  SQL evidence?". The screener and pool prompts now say what "not found" and "lacks" mean.
- Year counts use today's date, so a later rescreen would miss the demo cache. Demo mode now
  uses the date the cache was built (`code/cache/demo-date.txt`).
- Error messages saved with a screening could name the provider account. The ID is now hidden.
- Demo mode was one setting for the whole server, so one visitor switching to live mode switched
  everyone. Each visitor's thread now has its own.
