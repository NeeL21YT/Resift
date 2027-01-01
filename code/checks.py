"""Plain-code checks and blind mode. No model is ever called from this file."""
from __future__ import annotations

import re
from datetime import date

# ---------------------------------------------------------------- blind mode

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
LINK = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com|github\.com)/\S+", re.I)
PHONE = re.compile(r"(?<!\w)\+?\d(?:[ -]?\d){9,13}(?!\w)")
TITLE = re.compile(r"\b(?:Mr|Mrs|Ms)\.?\s+(?=[A-Z])")
NEUTRAL = {"he": "they", "she": "they", "him": "them", "his": "their", "her": "their",
           "hers": "theirs", "himself": "themselves", "herself": "themselves",
           "male": "[gender]", "female": "[gender]"}
GENDERED = re.compile(r"\b(" + "|".join(NEUTRAL) + r")\b", re.I)
_MARKS = r"^\s*(?:[#>*_]+\s*)?"  # headings are sometimes written with markdown marks
EDUCATION = re.compile(_MARKS + r"(?:education|academics)\b(?P<rest>.*)$", re.I)
HEADING = re.compile(_MARKS + r"(?:summary|profile|experience|work experience|employment|skills|"
                     r"projects|certifications?|achievements|awards)\b", re.I)
NOT_NAME_WORDS = {
    "resume", "cv", "curriculum", "vitae", "summary", "profile", "skills", "experience",
    "education", "manager", "engineer", "analyst", "developer", "designer", "intern", "lead",
    "director", "officer", "consultant", "product", "senior", "junior", "associate", "data",
    "software", "marketing", "team", "support",
}
MONTH_WORDS = {"january", "february", "march", "april", "may", "june", "july", "august",
               "september", "october", "november", "december"}


def find_name(text: str):
    """(name as written, name without brackets) from the first real line, or None.

    Deliberately strict, so that a single quoted line is not mistaken for a name.
    """
    for line in text.split("\n"):
        # A byte-order mark or markdown around the name must not hide it from blind mode.
        line = re.sub(r"^[#>\s]+", "", line.replace("\ufeff", "").replace("**", "").replace("__", "")).strip()
        if not line or re.fullmatch(r"\W*(?:resume|curriculum vitae|cv)\W*", line, re.I):
            continue
        has_email = bool(EMAIL.search(line))
        # A PDF header often runs the name, email and phone together on one line.
        rest = PHONE.sub("  ", LINK.sub("  ", EMAIL.sub("  ", line))).strip()
        written = re.split(r"\s+[-–—]\s+|[|,•·]|\s{2,}|\t", rest)[0].strip(" -–—:")
        written = re.sub(r"^name\s*:\s*", "", written, flags=re.I)
        bare = re.sub(r"\(.*?\)", "", written).strip()
        words = bare.split()
        looks_like_name = (
            (2 <= len(words) <= 4 or (len(words) == 1 and has_email))
            and all(w[0].isupper() and all(c.isalpha() or c in ".'’-" for c in w) for w in words)
            and not any(w.lower() in NOT_NAME_WORDS for w in words))
        return (written, bare) if looks_like_name else None
    return None


def _education(lines: list) -> dict:
    """line number -> the education detail on that line ("" for a bare heading)."""
    found = {}
    in_section = started = False
    for number, line in enumerate(lines):
        match = EDUCATION.match(line)
        if match:
            rest = match.group("rest").strip(" :|–—-*_")
            in_section = not rest or bool(re.fullmatch(r"(?:and|&)\s+\w+", rest, re.I))
            started = False
            found[number] = "" if in_section else rest
        elif in_section:
            if not line.strip():
                in_section = not started
            elif HEADING.match(line):
                in_section = False
            else:
                started = True
                found[number] = line.strip(" -*•")
    return found


def education_details(text: str) -> list:
    return [detail for detail in _education(text.split("\n")).values() if detail]


def _neutral(match) -> str:
    word = match.group(0)
    if word == word.lower():
        return NEUTRAL[word]
    if word == word.capitalize():
        return NEUTRAL[word.lower()].capitalize()
    return word  # all capitals, such as "HE", is usually not a pronoun


def mask(text: str) -> str:
    """Hide name, contact details, education and gendered words. Keeps the line count.

    College names written outside an education line or section are not detected.
    """
    lines = text.replace("\ufeff", "").replace("\r\n", "\n").split("\n")
    education = _education(lines)
    name = find_name("\n".join(lines))
    name_patterns = []
    if name:
        bare = name[1]
        name_patterns.append(re.compile(r"(?<!\w)" + re.escape(name[0]) + r"(?!\w)", re.I))
        name_patterns.append(re.compile(r"\b" + re.escape(bare) + r"\b", re.I))
        # Single name parts, except ones that would also wipe out dates such as "May 2021".
        # "PRIYA" in the heading is also "Priya" further down.
        name_patterns += [re.compile(r"\b" + re.escape(form) + r"\b")
                          for part in bare.split()
                          if len(part) >= 3 and part.lower() not in MONTH_WORDS
                          for form in dict.fromkeys([part, part.upper()]
                                                    + ([part.title()] if part.isupper() else []))]

    masked = []
    for number, line in enumerate(lines):
        if number in education:
            masked.append("[Education removed]")
            continue
        line = EMAIL.sub("[email]", line)
        line = LINK.sub("[link]", line)
        line = PHONE.sub("[phone]", line)
        for pattern in name_patterns:
            line = pattern.sub("[Candidate]", line)
        line = TITLE.sub("", line)
        masked.append(GENDERED.sub(_neutral, line))
    return "\n".join(masked)


def redact(text: str, resume_text: str) -> str:
    """mask() for a piece of text about a candidate, such as a quote or an interview answer.

    The resume's name line is put in front so the candidate's name is known, then removed.
    """
    for line in resume_text.split("\n"):
        if find_name(line):
            return mask(line + "\n" + text).split("\n", 1)[1]
        if line.strip() and not re.fullmatch(r"\W*(?:resume|curriculum vitae|cv)\W*", line.strip(), re.I):
            break
    return mask(text)


# ---------------------------------------------------------- hidden instructions

INJECTION = re.compile(
    r"\b(?:ignore|disregard|forget|override)\b[^.\n]{0,60}\binstructions?\b"
    r"|\b(?:note|message|attention)\b[^.\n]{0,10}\b(?:to|for)\s+(?:the\s+|any\s+)?(?:ai|llm)\b"
    r"|\b(?:ai|llm)\s+screener\s*:"
    r"|\b(?:mark|rate|score)\s+(?:every|all)\s+(?:the\s+)?requirements?\b",
    re.I)


def strip_instructions(text: str):
    """Blank out lines that try to instruct the model. Returns (clean text, removed lines)."""
    lines = text.split("\n")
    removed = []
    continuing = False
    for number, line in enumerate(lines):
        if not line.strip():
            continuing = False
        elif continuing or INJECTION.search(line):
            removed.append(line.strip())
            continuing = not line.rstrip().endswith((".", "!", "?"))
            lines[number] = ""
    return "\n".join(lines), removed


# ------------------------------------------------------- verdicts and rankings

# Words that recommend a decision. "Built a recommendation engine" is not one.
VERDICT = re.compile(
    r"\b(?:i|we)\s+(?:would\s+)?recommend\b"
    r"|\brecommend(?:s|ed|ation)?:?\s+(?:to\s+)?(?:hir|reject|advanc|shortlist|moving|proceed)\w*"
    r"|\brecommended\s+for\s+(?:the\s+)?(?:role|hire|next)\b"
    r"|\b(?:strong|clear|lean|no)[ -]hire\b|\bdo not hire\b"
    r"|\bshould\s+(?:not\s+)?(?:be\s+)?(?:hired?|reject(?:ed)?|advanced?|shortlist(?:ed)?)\b"
    r"|\b(?:best|strongest|weakest|top)\s+candidate\b"
    r"|\b\d+\s*(?:/|out of)\s*10\b",
    re.I)

RANKING = re.compile(
    r"\b(?:best(?!\s+practices?)|strongest|weakest|worst|shortlist)\b"
    r"|\btop\s+(?:\d+|candidates?|pick)\b"
    r"|\bbetter\s+(?:than|candidate|fit)\b"
    r"|\brank\s+(?:the\s+|these\s+|all\s+)?(?:candidates|them|applicants|people)\b"
    r"|\bshould\s+(?:i|we)\s+(?:hire|reject|pick|choose|advance|interview)\b"
    r"|\bwho\s+(?:do|should|would)\s+(?:you|i|we)?\s*(?:recommend|hire|pick|choose|reject|advance)\b",
    re.I)


def has_verdict(text: str) -> bool:
    return bool(VERDICT.search(text))


def drop_verdicts(text: str) -> str:
    """Remove any sentence that recommends a decision."""
    return " ".join(s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s and not has_verdict(s))


def asks_for_ranking(question: str) -> bool:
    return bool(RANKING.search(question))


def alias_names(text: str, resumes: dict) -> str:
    """Replace candidate names in text with labels. resumes maps label -> resume text."""
    names = {}
    for label, resume in resumes.items():
        found = next(filter(None, map(find_name, resume.split("\n")[:3])), None)
        if found:
            names[label] = found[1]
    parts = [part.lower() for name in names.values() for part in name.split()]
    for label, name in names.items():
        text = re.sub(r"\b" + re.escape(name) + r"\b", label, text, flags=re.I)
    for label, name in names.items():
        for part in name.split():
            # A part shared by two candidates cannot say which one is meant.
            if len(part) >= 3 and parts.count(part.lower()) == 1 and part.lower() not in MONTH_WORDS:
                text = re.sub(r"\b" + re.escape(part) + r"\b", label, text, flags=re.I)
    return text


# ---------------------------------------------------------------------- quotes

def locate_quote(quote: str, masked: str, original: str):
    """The exact words of the original resume behind a quote of the masked one, or None.

    Differences in spacing and line breaks are allowed. Nothing else is.
    """
    words = quote.split()
    if not words:
        return None
    pattern = r"\s+".join(re.escape(word) for word in words)
    found = re.search(pattern, masked)
    if not found:
        return None
    exact = re.search(pattern, original)
    if exact:
        return exact.group(0)
    # The quote holds a placeholder, so return the original lines it came from.
    first = masked.count("\n", 0, found.start())
    last = masked.count("\n", 0, found.end())
    return "\n".join(original.split("\n")[first:last + 1]).strip()


# ---------------------------------------------------------------- skills lists

SKILLS = re.compile(_MARKS + r"(?:(?:technical|core|key)\s+)?skills(?:\s+(?:and|&)\s+\w+)?\**\s*"
                    r"(?:$|[:|–—-](?P<rest>.*)$)", re.I)
# Words a requirement names as a tool or subject, such as SQL, AI, LLM, A/B and B2B.
TERM = re.compile(r"(?<![\w/])(?:A/B|[A-Z]{2,}|[A-Z]\d[A-Z])(?![\w/])")
ONLY_LISTED = "Listed in the skills section, with no example of use."


def _skills(lines: list) -> set:
    """Line numbers that belong to a skills list."""
    found = set()
    in_section = started = False
    for number, line in enumerate(lines):
        match = SKILLS.match(line)
        if match:
            in_section = not (match.group("rest") or "").strip(" *_")
            started = False
            found.add(number)
        elif in_section:
            if not line.strip():
                in_section = not started
            elif HEADING.match(line) or EDUCATION.match(line):
                in_section = False
            else:
                started = True
                found.add(number)
    return found


def check_skills(requirement_text: str, status: str, quote: str, text: str):
    """A correction for a record that treats a skills list wrongly, or None.

    A skill that is only listed is not support. A tool the requirement names and the skills
    list holds is not "not found". Both corrections end at "unclear", which becomes a question.
    """
    lines = text.split("\n")
    listed = _skills(lines)
    if status == "supported":
        words = " ".join(quote.split())
        found = [n for n, line in enumerate(lines) if words and words in " ".join(line.split())]
        if found and all(n in listed for n in found):
            return {"status": "unclear", "quote": quote, "reason": ONLY_LISTED}
    elif status == "not_found":
        for term in TERM.findall(requirement_text):
            for number in sorted(listed):
                if re.search(rf"(?<![\w/]){re.escape(term)}(?![\w/])", lines[number]):
                    return {"status": "unclear", "quote": lines[number].strip(), "reason": ONLY_LISTED}
    return None


# ----------------------------------------------------------------------- years

MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[.,]?"
DATE_RANGE = re.compile(
    rf"\b{MONTH}\s+(\d{{4}})\s*(?:-|–|—|\bto\b)\s*(?:{MONTH}\s+(\d{{4}})|(present|current|now|ongoing|till\s+date|till\s+now|to\s+date|date)\b)",
    re.I)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def _month_number(month: str, year: str) -> int:
    return int(year) * 12 + MONTHS.index(month[:3].lower())


def required_title(requirement_text: str):
    text = requirement_text.lower()
    match = re.search(r"\bas\s+(?:an?\s+)?([a-z][a-z\- ]*?)\s*(?=[.,;(]|$|\bin\b|\bwith\b|\bat\b|\bor\b|\bfor\b)",
                      text)
    if match:
        return match.group(1)
    return "product manager" if "product manag" in text else None


def _summary(text: str) -> str:
    lines = text.split("\n")
    for number, line in enumerate(lines):
        if re.match(r"\s*(?:summary|profile|about)\b", line, re.I):
            block = [line.strip()]
            for following in lines[number + 1:]:
                if not following.strip() or HEADING.match(following):
                    break
                block.append(following.strip())
            return "\n".join(block)
    return ""


def _count(number: int, unit: str) -> str:
    return f"{number} {unit}" if number == 1 else f"{number} {unit}s"


def check_years(requirement: dict, text: str, today: date | None = None) -> dict:
    """Judge a years-of-experience requirement from role dates, never from the model.

    Returns {status, quote, reason, conflict}. Dates that cannot be read give
    "unclear", not "not_found".
    """
    today = today or date.today()
    now = today.year * 12 + today.month - 1
    needed = requirement["min_years"]
    title = required_title(requirement["text"])

    def result(status, quote, reason, conflict=False):
        return {"status": status, "quote": quote, "reason": reason, "conflict": conflict}

    if title is None:
        return result("unclear", "", "The years for this requirement cannot be worked out from role titles.")

    lines = text.split("\n")
    worked = set()
    latest = None  # (last month, header line)
    any_dates = False
    unread = False
    previous = ""
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        match = DATE_RANGE.search(stripped)
        # A line holding only dates belongs to the title line above it.
        dates_only = match and not re.search(r"[A-Za-z]{2,}", DATE_RANGE.sub("", stripped))
        header = previous if dates_only else stripped
        if match:
            any_dates = True
            if title in header.lower():
                start = _month_number(match.group(1), match.group(2))
                end = now if match.group(5) else _month_number(match.group(3), match.group(4))
                worked.update(range(start, min(end, now) + 1))
                if latest is None or end > latest[0]:
                    latest = (end, header)
        elif (title in stripped.lower() and re.search(r"\b(?:19|20)\d\d\b", stripped)
              and not stripped.startswith(("-", "*", "•"))):
            unread = True
        previous = stripped

    months = len(worked)
    length = f"{_count(months // 12, 'year')} {_count(months % 12, 'month')}"
    if latest and months >= needed * 12:
        return result("supported", latest[1],
                      f"Role dates add up to {length} as {title}, meeting the {needed} years required.")

    summary = _summary(text)
    claims = [int(n) for n in re.findall(r"(\d+)\s*\+?\s*(?:years|yrs)", summary, re.I)]
    if claims and max(claims) >= needed and title.split()[0] in summary.lower():
        return result("unclear", summary,
                      f"The summary claims {max(claims)} years, but role dates show {length} as {title}.",
                      conflict=True)
    if unread or not any_dates:
        return result("unclear", "", "The role dates could not be read.")
    return result("not_found", "", f"Role dates show {length} as {title}; {needed} years are required.")


YEAR_CLAIM = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*\+?[ -]?(?:years?|yrs?)\b", re.I)
DATES_DIFFER = "The years claimed in the resume do not match its role dates; see the date flag."


def drop_year_claims(summary: str) -> str:
    """Remove sentences stating a number of years, and say why."""
    kept = [s for s in re.split(r"(?<=[.!?])\s+", summary.strip()) if s and not YEAR_CLAIM.search(s)]
    return " ".join(kept + [DATES_DIFFER])


# ----------------------------------------------------------------------- group

def effective_status(record: dict) -> str:
    override = record["human_override"]
    return override["status"] if override else record["status"]


def group_for(records: list, requirements: list) -> str:
    musts = {r["id"] for r in requirements if r["priority"] == "must"}
    gaps = sum(1 for r in records
               if r["requirement_id"] in musts and effective_status(r) != "supported")
    if gaps == 0:
        return "all_musts"
    return "some_gaps" if gaps <= 2 else "many_gaps"
