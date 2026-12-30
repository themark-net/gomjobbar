"""Shared scan for restricted draft text.

Draft scans normalize before matching: NFKC, a confusable fold, format-character
stripping, and separator collapse. The repo guard stays the literal banned word
(separated and joined spellings) so docs that mention pay are unchanged.

The single banned word is built from fragments in this file only.
Do not copy the fragments. Do not record a person's status.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

BANNED = "clear" + "ance"

# Cyrillic and Greek letters that look like Latin. Both cases. NFKC already
# folds fullwidth. Digits and extra lookalikes that show up in pasted text
# are included so a swapped letter does not hide a word.
_CONFUSABLES = {
    "\u0430": "a",
    "\u0410": "a",
    "\u0435": "e",
    "\u0415": "e",
    "\u043e": "o",
    "\u041e": "o",
    "\u0440": "p",
    "\u0420": "p",
    "\u0441": "c",
    "\u0421": "c",
    "\u0443": "y",
    "\u0423": "y",
    "\u0445": "x",
    "\u0425": "x",
    "\u0456": "i",
    "\u0406": "i",
    "\u0458": "j",
    "\u0408": "j",
    "\u0455": "s",
    "\u0405": "s",
    "\u043a": "k",
    "\u041a": "k",
    "\u043c": "m",
    "\u041c": "m",
    "\u043d": "h",
    "\u041d": "h",
    "\u0442": "t",
    "\u0422": "t",
    "\u0432": "b",
    "\u0412": "b",
    "\u0437": "3",
    "\u0417": "3",
    "\u0501": "d",
    "\u04cf": "l",
    "\u04c0": "l",
    "\u04bb": "h",
    "\u03b1": "a",
    "\u0391": "a",
    "\u03b2": "b",
    "\u0392": "b",
    "\u03b5": "e",
    "\u0395": "e",
    "\u03b6": "z",
    "\u0396": "z",
    "\u03b7": "h",
    "\u0397": "h",
    "\u03b9": "i",
    "\u0399": "i",
    "\u03ba": "k",
    "\u039a": "k",
    "\u03bc": "m",
    "\u039c": "m",
    "\u03bd": "n",
    "\u039d": "n",
    "\u03bf": "o",
    "\u039f": "o",
    "\u03c1": "p",
    "\u03a1": "p",
    "\u03c4": "t",
    "\u03a3": "s",
    "\u03c3": "s",
    "\u03c2": "s",
    "\u03a4": "t",
    "\u03c5": "y",
    "\u03a5": "y",
    "\u03c7": "x",
    "\u03a7": "x",
}

_POSTING_FACT_SECTIONS = frozenset({"job", "requirements", "gaps"})
_RECOVERY_HINTS = {
    "targeted_resume_md": "Edit the journal role, skill, or saved answer copied into the resume.",
    "cover_letter_draft": "Edit the journal role copied into the cover letter.",
    "fact_sheet_draft": "Edit the journal fact under Matching facts.",
    "qa_answers": "Remove or edit the saved answer that was copied into the draft.",
    "outreach_variants": "Edit the outreach draft.",
    "tailored_summary": "Edit the synthesis summary.",
    "suggested_bullets": "Edit the synthesis bullets.",
    "key_themes": "Edit the synthesis themes.",
    "gaps_and_mitigation": "Edit the synthesis gaps.",
    "tracker_addition": "Edit the tracker field that is not the posting title or company.",
    "career_ops_report_seed": "Edit the journal or synthesis text in the report seed.",
    "ats_audit": "Edit the journal evidence quoted in the ATS audit.",
    "model_input": "Edit the journal role, project, skill, or saved answer that matches this posting. No model was called.",
    "research_note": "Edit the research note that was passed into review. No model was called.",
    "synthesis_extra": "Edit the journal text behind the assessment or send check in synthesis.json.",
}


def _separated_pattern() -> re.Pattern[str]:
    """Match the term, its reverse, and either form with up to two separators."""
    gap = r"[^A-Za-z0-9]{0,2}"
    forms = (BANNED, BANNED[::-1])
    bodies = [gap.join(re.escape(char) for char in form) for form in forms]
    return re.compile("|".join(bodies), re.IGNORECASE)


_JOIN_NOISE = re.compile(r"[\s'\"`+,()\[\]{}\\]+")
_LITERAL = _separated_pattern()


def _joined(text: str) -> str:
    """Text with fragment-join characters removed, so split literals read as one word."""
    return _JOIN_NOISE.sub("", text)


def _draft_text(text: str) -> str:
    """NFKD, drop marks and format characters, then fold confusable letters."""
    raw = unicodedata.normalize("NFKD", text or "")
    raw = "".join(ch for ch in raw if unicodedata.category(ch) not in {"Cf", "Mn", "Mc", "Me"})
    return "".join(_CONFUSABLES.get(ch, ch) for ch in raw)


def _compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def text_has_literal_banned_term(text: str, *, joins: bool = True) -> bool:
    """The single banned word, including separated and joined spellings.

    The repo guard uses this. Draft scans use :func:`text_has_banned_term`.
    This check does not fold confusable letters.
    """
    raw = text or ""
    if _LITERAL.search(raw):
        return True
    return joins and bool(_LITERAL.search(_joined(raw)))


def _draft_has_banned_word(text: str, *, joins: bool = True) -> bool:
    if text_has_literal_banned_term(text, joins=joins):
        return True
    compact = _compact(_draft_text(text))
    return BANNED in compact or BANNED[::-1] in compact


# ---- rc-4 structural scan (Decision 0030) ----------------------------------
# Pay needs context: a pay word, a currency, or a pay unit next to a number.
# Bare counts (12,000 nodes, 50k users) are never pay on their own.
# Level wording needs level context. A bare TS or SCI is not a hit.

_YEAR_SPAN = re.compile(r"(?:19|20)\d{2}\s*[-/\u2010-\u2015]\s*(?:19|20)\d{2}")

# Small caps and leetspeak are folded only for level matching.
_SMALL_CAPS = dict(
    zip(
        "\u1d00\u0299\u1d04\u1d05\u1d07\ua730\u0262\u029c\u026a\u1d0a\u1d0b\u029f\u1d0d\u0274\u1d0f\u1d18\u01eb\u0280\ua731\u1d1b\u1d1c\u1d20\u1d21\u028f\u1d22",
        "abcdefghijklmnopqrstuvwyz",
    )
)
_LEET = {"0": "o", "1": "i", "3": "e", "5": "s", "7": "t", "@": "a", "$": "s"}
_MIXED_TOKEN = re.compile(r"[A-Za-z0-9@$]*[A-Za-z][A-Za-z0-9@$]*")

_CUR_SYM = r"[$\u20ac\u00a3\u00a5\u20b9\u5186\u5143]"
_CUR_CODE = r"(?:usd|eur|gbp|chf|cad|aud|nzd|sgd|inr|jpy|sek|nok|dkk|pln|brl|mxn|rs\.?)"
_CUR_WORD = r"(?:dollars?|bucks|euros?|pounds?|rupees?|yen|francs?|grand)"
_NUM = (
    r"\d{1,3}(?:(?:[,'\u2019]|\.(?=\d{3}(?!\d))| (?=\d{3}(?![\d.,])))\d{2,3})+(?:\.\d+)?"
    r"|\d+(?:\.\d+)?"
)
_SCALE = r"(?:kk|k|mm|mn|m|bn|million|thousand|lakhs?|lacs?|crores?|cr|\u4e07)"
_AMOUNT = re.compile(
    rf"(?i)(?<![A-Za-z0-9.,])"
    rf"(?P<pre>{_CUR_SYM}\s*|{_CUR_CODE}\s*{_CUR_SYM}?\s*)?"
    rf"(?P<num>{_NUM})"
    rf"(?:\s*(?P<scale>{_SCALE})(?!(?!{_CUR_CODE})[a-z]))?"
    rf"(?:\s*(?P<post>{_CUR_SYM}|{_CUR_CODE}(?![a-z])|{_CUR_WORD}\b))?"
)
_NUMBER_WORD = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|and|a)"
)
_SPELLED_AMOUNT = re.compile(
    rf"(?i)\b(?:{_NUMBER_WORD}[\s-]+){{0,10}}(?!and\b|a\b){_NUMBER_WORD}[\s-]+"
    r"(?:thousand|million|grand|lakhs?|crores?)\b"
)
# A number counts as pay inside the same clause as one of these.
_PAY_STRONG = re.compile(
    r"(?i)\b(?:salar(?:y|ies|ied)|compensation|remuneration|pay|paid(?!\s+(?:down|off|for)\b)|payed|wages?|tc|ote|"
    r"earn(?:s|ed|ing|ings)?|income|stipend|lpa|ctc|per\s+annum)\b"
)
# These count only right next to the number ("base: 185", "185k base").
_PAY_ADJACENT_BEFORE = re.compile(
    r"(?i)\b(?:base|rate|rewards?|comp|target|desired|expected|expecting|expectations?|asking|"
    r"annual|band|package|bonus|offer(?:ed)?|made|make|makes|making|hourly)\s*$"
)
_PAY_ADJACENT_AFTER = re.compile(r"(?i)^\s*(?:base|tc|ote|comp|package|salary|total\s+comp)\b")
_HOURLY_BEFORE = re.compile(r"(?i)\bhourly\s*$")
_HOURLY_NOT_PAY_AFTER = re.compile(
    r"(?i)^\s*(?:[kmgtp]i?b(?:ytes?)?|[kmgt]bps|kbps|backups?|jobs?|tasks?)\b"
)
_MAKE_WORD = re.compile(r"(?i)\b(?:made|make|makes|making)\s*$")
_GAP_FILLER = re.compile(
    r"(?i)^[\s:=~\-(]*(?:(?:of|is|was|at|about|around|approx\.?|approximately|roughly|nearly|"
    r"over|under|up\s+to|between|in\s+the|the)\s+)*[\s:=~\-(]*$"
)
_PAY_UNIT = re.compile(
    r"(?i)^\s*(?:/\s*(?:yr|year|annum|hr|hour|h|mo|month|day|wk|week)\b"
    r"|(?:per|a|an|each)\s+(?:year|yr|annum|hour|hr|month|day|week)\b"
    r"|annually\b|yearly\b|hourly\b|monthly\b|p\.\s?a\.|pa\b|lpa\b|ctc\b|"
    r"(?:in\s+)?(?:base|total)\s+(?:pay|comp|salary)\b)"
)
_NONPAY = re.compile(
    r"(?i)\b(?:budgets?|costs?|savings?|saved|spend(?:ing)?|revenues?|raised|seed|"
    r"round|funding|arr|mrr|contracts?|deals?|cloud|aws|gcp|azure)\b"
)
_APPROX_MAG = re.compile(
    r"(?i)\b(?:low|mid(?:dle)?|high|upper|lower)\s*-?\s*\d{2,3}\s*s\b"
)
_FIGURES = re.compile(
    r"(?i)\b(?:(?:low|mid(?:dle)?|high|upper|lower|a|an|the)\s+)*(?:six|seven|eight|nine)[\s-]+figures?\b"
)
# One general range detector (Tester rc-7 / rc-8): two numbers joined by
# "to", "-", or "and" after "between", where at least one bound has k,
# thousand, or a 6+ digit magnitude. Throughput and latency units are out.
_BOUND = (
    r"(?P<{n}>\d{{1,3}}(?:,\d{{3}})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s*(?P<{s}>k|mm|mn|m|bn|thousands?|millions?))?"
)
_RANGE_TO = re.compile(
    r"(?i)\b"
    + _BOUND.format(n="n1", s="s1")
    + r"\s*(?:to|through|thru|-|~)\s*"
    + _BOUND.format(n="n2", s="s2")
    + r"\b"
)
_RANGE_BETWEEN = re.compile(
    r"(?i)\bbetween\s+"
    + _BOUND.format(n="n1", s="s1")
    + r"\s*(?:and|-)\s*"
    + _BOUND.format(n="n2", s="s2")
    + r"\b"
)
# Kept as an alias so older importers and tests can still name the shape.
_TO_THOUSAND = re.compile(
    r"(?i)\b(\d{1,3})\s+to\s+(\d{1,3})\s+thousands?\b"
)
_RATE_AFTER = re.compile(
    r"(?i)^\s*(?:/\s*s(?:ec(?:ond)?s?)?\b"
    r"|(?:req(?:uest)?s?|rps|qps|iops|ops|queries|packets|events|transactions?|"
    r"latency|latencies|bandwidth|storage|capacity|"
    r"users?|nodes?|pods?|cores?|vcpus?)"
    r"(?:\s*/\s*s(?:ec(?:ond)?s?)?|\s+per\s+s(?:ec(?:ond)?s?)?)?\b"
    r"|(?:[kmgtp]i?b(?:ytes?)?|[kmgt]bps|kbps|"
    r"ms|msec|millisec(?:ond)?s?|us|\u03bcs|ns|nsec|nanosec(?:ond)?s?|"
    r"sec(?:ond)?s?|minutes?|mins?|hours?|hrs?)\b)"
)
_INSTANCE_FAMILY = re.compile(
    r"(?i)\bt[\W_]*[3-5](?:[\W_.]|\s)+(?:nano|micro|small|medium|large|x?large|metal)\b"
    r"|\bt[\W_]*[3-5]\.\w+"
)
_SUPPORT_TIER = re.compile(r"(?i)\btier[\W_]*[1-5]\b")
_CLEARED_TOKEN = re.compile(r"(?i)\bcleared\b")
# Status or level qualifier required before a warning (Tester rc-7). "being"
# and "having" alone are not qualifiers; work nouns win over "prior".
_LEVEL_QUALIFIER = re.compile(
    r"(?i)\b(?:role|position|level|investigation|background|\bbi\b|"
    + re.escape(BANNED)
    + r"|"
    r"classified|poly(?:graph)?|secret|status|personnel)\b"
)
_STATUS_QUALIFIER = re.compile(
    r"(?i)\b(?:prior|previously|formerly|already|once|agency|classified|"
    r"poly(?:graph)?|investigation|secret|status|personnel|dcsa|dod|doe)\b"
)
_TIER_SUPPORT_NEAR = re.compile(
    r"(?i)\b(?:support|on[_\W]*call|ops|helpdesk|engineer\w*)\b"
)
_CLEARED_WORK_NOUN = re.compile(
    r"(?i)\b(?:tickets?|alerts?|backlogs?|blockers?|bugs?|items?|customs?|"
    r"caches?|queues?|commits?|incidents?|tasks?|checks?|warnings?)\b"
)
_INSTANCE_INFRA = re.compile(
    r"(?i)\b(?:nano|micro|small|medium|large|x?large|metal|instances?)\b|\.\w+"
)
_INSTANCE_STATUS_QUALIFIER = re.compile(
    r"(?i)\b(?:investigation|background|\bbi\b|"
    + re.escape(BANNED)
    + r"|classified|poly(?:graph)?|secret|status|personnel)\b"
)
_COMP_HINT = re.compile(
    r"(?i)\b(?:salar(?:y|ies)|compensation|comp|pay|paid|wages?|tc|ote|income|base|band|package)\b"
)
_AMOUNT_LETTER = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1"})
_CLAUSE = re.compile(r"(?<=[.!?;])\s+|\n+|(?<=[.!?;])$|\s+[|\u2022]\s+")
_WINDOW = 60


def _fold_amount_letters(text: str) -> str:
    """Map O/I/l to digits only when they sit inside an amount token."""
    chars = list(text)
    for i, ch in enumerate(chars):
        if ch not in "OoIl":
            continue
        prev = chars[i - 1] if i else ""
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if not (prev.isdigit() or nxt.isdigit() or prev in ",." or nxt in ",."):
            continue
        if prev.isalpha() and prev not in "OoIl":
            continue
        if nxt.isalpha() and nxt not in "OoIlkKmM":
            continue
        chars[i] = ch.translate(_AMOUNT_LETTER)
    return "".join(chars)


def _pay_text(text: str) -> str:
    folded = _draft_text(text).replace("_", " ")
    folded = re.sub("[\x22\x27\x60\u2018\u2019\u201c\u201d]", " ", folded)
    folded = re.sub("[\u2010-\u2015\u2212]", "-", folded)
    folded = re.sub("[\u223c\u301c\uff5e\u2053]", "~", folded)
    folded = _fold_amount_letters(folded)
    return _YEAR_SPAN.sub(" ", folded)


def _amount_value(match: re.Match[str]) -> float:
    body = match.group("num")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", body):
        body = body.replace(".", "")
    body = re.sub(r"[,'\u2019 ]", "", body)
    try:
        value = float(body)
    except ValueError:
        return 0.0
    scale = (match.group("scale") or "").lower()
    if scale in {"k"}:
        value *= 1_000
    elif scale in {"m", "mm", "mn", "kk", "million"}:
        value *= 1_000_000
    elif scale == "thousand":
        value *= 1_000
    elif scale.startswith(("lakh", "lac")):
        value *= 100_000
    elif scale.startswith("cr"):
        value *= 10_000_000
    return value


def _amount_skipped(clause: str, match: re.Match[str]) -> bool:
    """Percents, versions, addresses, years, and 401k are not amounts."""
    after = clause[match.end() :]
    has_currency = bool(match.group("pre") or match.group("post"))
    if re.match(r"\s*(?:%|percent\b)", after, re.I):
        return True
    if re.match(r"\s*(?:slo|sla|nines|uptime|availability)\b", after, re.I):
        return True
    if re.match(r"\.\d", after) or re.match(r"[.:]\d", after):
        return True
    num = match.group("num")
    scale = (match.group("scale") or "").lower()
    if num == "401" and scale == "k":
        return True
    if not has_currency and not scale and re.fullmatch(r"(?:19|20)\d{2}", num):
        return True
    return False


_THROUGHPUT = re.compile(
    r"(?i)\b(?:services?|handling|throughput|transactions?|volume|processed|traffic|requests?|packets?|events?)\b"
)
_ABBR_COMP = re.compile(r"(?i)\b(?:tc|ote|lpa|ctc)\b")
_FULL_PAY = re.compile(
    r"(?i)\b(?:salar(?:y|ies|ied)|compensation|remuneration|pay|paid|wages?|income)\b"
)


def _throughput_metric(before: str, after: str) -> bool:
    """A currency flow rate such as $10M/day on a payment service is not pay."""
    if not re.match(r"(?i)^\s*(?:/\s*day\b|(?:per|a|an|each)\s+day\b)", after):
        return False
    window = before + " " + after
    if _FULL_PAY.search(window):
        return False
    return bool(_THROUGHPUT.search(window))


def _abbr_comp_without_salary_shape(before: str, after: str, *, value: float, scale: str, near_currency: bool) -> bool:
    """CTC/TC/OTE/LPA of a small count (50 pods) is not pay."""
    if value >= 10_000 or scale or near_currency:
        return False
    window = before + " " + after
    if _FULL_PAY.search(window):
        return False
    strong = list(_PAY_STRONG.finditer(window))
    return bool(strong) and all(_ABBR_COMP.fullmatch(m.group(0)) for m in strong)


def _clause_pay(clause: str) -> bool:
    for match in _AMOUNT.finditer(clause):
        if _amount_skipped(clause, match):
            continue
        value = _amount_value(match)
        scale = (match.group("scale") or "").lower()
        before = clause[max(0, match.start() - _WINDOW) : match.start()]
        after = clause[match.end() : match.end() + _WINDOW]
        near_currency = bool(match.group("pre") or match.group("post")) or bool(
            re.search(rf"(?i){_CUR_SYM}\s*$|\b{_CUR_CODE}\s*$", clause[max(0, match.start() - 6) : match.start()])
        )
        if _throughput_metric(before, after):
            continue
        if scale.startswith(("lakh", "lac", "cr")):
            return True
        if _PAY_UNIT.match(after):
            return True
        if near_currency and not _NONPAY.search(before + " " + after):
            return True
        if value < 10:
            continue
        if _PAY_STRONG.search(before) or _PAY_STRONG.search(after):
            if _abbr_comp_without_salary_shape(
                before, after, value=value, scale=scale, near_currency=near_currency
            ):
                continue
            return True
        if _PAY_ADJACENT_AFTER.match(after):
            return True
        lead = before
        gap_start = len(lead)
        while gap_start > 0 and _GAP_FILLER.match(lead[gap_start - 1 :]):
            gap_start -= 1
        head = lead[:gap_start] if _GAP_FILLER.match(lead[gap_start:]) else lead
        if _PAY_ADJACENT_BEFORE.search(head):
            if _MAKE_WORD.search(head) and value < 10_000 and not scale:
                continue
            # "hourly 120" is pay; "hourly 100 GB backups" / "hourly 12 jobs" are not.
            if _HOURLY_BEFORE.search(head) and _HOURLY_NOT_PAY_AFTER.match(after):
                continue
            return True
    for match in _SPELLED_AMOUNT.finditer(clause):
        # Spelled-out money scale ("one hundred eighty-five thousand").
        if re.search(r"(?i)[a-z]", match.group(0).split()[0]):
            return True
    if _FIGURES.search(clause):
        return True
    for match in _APPROX_MAG.finditer(clause):
        window = clause[max(0, match.start() - _WINDOW) : match.end() + _WINDOW]
        if _COMP_HINT.search(window) or _PAY_STRONG.search(window):
            return True
    if iter_magnitude_ranges(clause) and (
        _COMP_HINT.search(clause) or _PAY_STRONG.search(clause)
    ):
        return True
    return False


def _bound_has_magnitude(num: str, scale: str) -> bool:
    """True when a range bound is k/thousand-scaled or at least 6 digits."""
    if (scale or "").lower().startswith(
        ("k", "m", "thousand", "million", "bn")
    ):
        return True
    digits = re.sub(r"\D", "", num or "")
    return len(digits) >= 6


def _range_is_rate(text: str, end: int) -> bool:
    return bool(_RATE_AFTER.match(text[end : end + _WINDOW]))


def iter_magnitude_ranges(text: str) -> list[str]:
    """Spans of magnitude ranges with no throughput or latency unit after them."""
    spans: list[str] = []
    seen: set[str] = set()
    folded = _pay_text(text)
    for pattern in (_RANGE_BETWEEN, _RANGE_TO):
        for match in pattern.finditer(folded):
            if not (
                _bound_has_magnitude(match.group("n1"), match.group("s1") or "")
                or _bound_has_magnitude(match.group("n2"), match.group("s2") or "")
            ):
                continue
            if _range_is_rate(folded, match.end()):
                continue
            span = " ".join(match.group(0).split())
            key = re.sub(r"[\W_]+", " ", span).lower().strip()
            if key and key not in seen:
                seen.add(key)
                spans.append(span)
    return spans


def text_has_compensation_amount(text: str) -> bool:
    """A number with pay context. Bare counts and metrics are not pay."""
    folded = _pay_text(text)
    return any(_clause_pay(clause) for clause in _CLAUSE.split(folded) if clause and clause.strip())


def pay_range_review_warnings(text: str) -> list[str]:
    """Non-blocking REVIEW warnings (Lead, rc-5 and rc-7).

    Bare pay-range shapes with no pay word, and ambiguous level vocabulary,
    warn, exit 0, and still write. Exact pay or exact level terms stay a FAIL
    and are not also warned. A clean throughput unit such as req/s is not a
    warning. The warning names the span.
    """
    return review_warnings(text)


def review_warnings(text: str) -> list[str]:
    """Pay-range and ambiguous-level REVIEW warnings. Empty when the text is a FAIL."""
    if text_has_banned_term(text):
        return []
    warnings: list[str] = []
    seen: set[str] = set()

    def add(kind: str, span: str) -> None:
        key = re.sub(r"[\W_]+", " ", span).lower().strip()
        if not span or not key or key in seen:
            return
        seen.add(key)
        if kind == "pay":
            warnings.append(
                f"REVIEW: bare pay-range shape {span!r} has no pay word or unit. "
                "The package was written. Nothing was submitted."
            )
        else:
            warnings.append(
                f"REVIEW: ambiguous level wording {span!r} is not an exact level term. "
                "The package was written. Nothing was submitted."
            )

    folded_pay = _pay_text(text)
    for span in iter_magnitude_ranges(folded_pay):
        add("pay", span)
    for match in _APPROX_MAG.finditer(folded_pay):
        after = folded_pay[match.end() : match.end() + _WINDOW]
        if _RATE_AFTER.match(after):
            continue
        add("pay", " ".join(match.group(0).split()))

    folded_lvl = _level_text(text)
    raw = text or ""

    def window_of(src: str, match: re.Match[str], radius: int = _WINDOW) -> str:
        return src[max(0, match.start() - radius) : min(len(src), match.end() + radius)]

    # Instance-family names are infra unless a status/level term (not a generic
    # role/position/level word) sits in the window. Ordinary engineering "role"
    # next to t3.medium is not a warning (Tester rc-8 must-pass FP).
    for src in (raw, folded_lvl):
        for match in _INSTANCE_FAMILY.finditer(src):
            window = window_of(src, match)
            if _INSTANCE_INFRA.search(match.group(0)) and not _INSTANCE_STATUS_QUALIFIER.search(window):
                continue
            if _INSTANCE_STATUS_QUALIFIER.search(window):
                add("level", " ".join(match.group(0).split()))

    for match in _SUPPORT_TIER.finditer(folded_lvl):
        window = window_of(folded_lvl, match)
        if _TIER_SUPPORT_NEAR.search(window):
            continue
        if _LEVEL_QUALIFIER.search(window):
            add("level", " ".join(window.split()))

    for match in _CLEARED_TOKEN.finditer(folded_lvl):
        window = window_of(folded_lvl, match)
        if _CLEARED_WORK_NOUN.search(window):
            continue
        if _STATUS_QUALIFIER.search(window):
            add("level", " ".join(window.split()))

    return warnings


def _level_text(text: str) -> str:
    folded = _draft_text(text).replace("_", " ").replace("/", " ").replace("-", " ")
    folded = re.sub(r"(?i)\bs(?:[\s.]+c[\s.]+[il])\b", " sci ", folded)
    folded = re.sub(r"(?i)\bt(?:[\s.]+s)\b", " ts ", folded)
    folded = "".join(_SMALL_CAPS.get(ch, ch) for ch in folded)

    def leet(match: re.Match[str]) -> str:
        token = match.group(0)
        if not re.search(r"[0-9@$]", token) or not re.search(r"[A-Za-z]", token):
            return token
        # Keep level tokens like T5 and Q1 readable as written.
        if re.fullmatch(r"(?i)[a-z]{1,2}\d{1,2}", token):
            return token
        return "".join(_LEET.get(ch, ch) for ch in token)

    folded = _MIXED_TOKEN.sub(leet, folded)
    folded = _fold_dotted_acronyms(folded)
    folded = _fold_tier_ordinals(folded)
    return folded


_TIER_ORDINAL_MAP = {
    "iii": "3",
    "iv": "4",
    "v": "5",
    "three": "3",
    "four": "4",
    "five": "5",
}
_TIER_ORDINAL = re.compile(
    r"(?i)\b(?P<prefix>(?:tier|t)[\W_]*)(?P<ord>iii|iv|v|three|four|five)\b"
)
_DOTTED_ACRONYM = re.compile(r"\b(?:[A-Za-z]\.){2,}[A-Za-z]\.?\b")


def _fold_tier_ordinals(text: str) -> str:
    """Map Tier III/IV/V and tier three/four/five to digits. One pattern can then match."""
    def repl(match: re.Match[str]) -> str:
        return match.group("prefix") + _TIER_ORDINAL_MAP[match.group("ord").lower()]

    return _TIER_ORDINAL.sub(repl, text)


def _fold_dotted_acronyms(text: str) -> str:
    """Fold D.O.E. / D.C.S.A. / D.O.D. to DOE / DCSA / DOD before the agency match."""
    return _DOTTED_ACRONYM.sub(lambda m: m.group(0).replace(".", ""), text)


_SEP = r"[\W_]*"
# Tooling nouns after "secret" are infra (Secret Manager, secret scanning, ...).
_SECRET_TOOLING = (
    r"managers?|rotation|scanning|keys?|values?|stores?|management|sharing|"
    r"detection|engines?|files?|env|vars?|tokens?|sprawl|names?|ids?|"
    r"providers?|configs?|objects?|strings?|data|services?"
)
_SECRET_NOT_TOOLING = rf"(?![\s_-]+(?:{_SECRET_TOOLING})\b)"
# Q/L as a level token: not Q&A / Q/A, and the letter ends the phrase or a level word follows.
_QL_NOT_QA = r"(?![ql][\W_]*[&/][\W_]*a\b)"
_QL_TAIL = r"(?=\s*(?:(?:" + re.escape(BANNED) + r"|access|level|cleared)\b|[.,;:!?)]|$))"
_LEVEL_PHRASES = re.compile(
    r"(?i)(?:"
    rf"\btop{_SEP}secret\b"
    rf"|\b(?:active|interim|nato|dod|doe|cosmic|final|current|full|"
    rf"eligible{_SEP}for{_SEP}an?)(?:{_SEP}an?)?{_SEP}secret{_SECRET_NOT_TOOLING}\b"
    rf"|\b(?:have|has|with|obtained){_SEP}an?{_SEP}secret{_SECRET_NOT_TOOLING}\b"
    rf"|\b(?:holds?|held)(?:{_SEP}an?)?{_SEP}secret{_SECRET_NOT_TOOLING}\b"
    rf"|\bsecret{_SEP}(?:level|eligib\w*|active|interim|investigation)\b"
    rf"|\b(?:secret|confidential|security){_SEP}" + re.escape(BANNED) + r"\b"
    rf"|\bt{_SEP}s{_SEP}/*{_SEP}s{_SEP}c{_SEP}[il]\b"
    rf"|\bs{_SEP}/{_SEP}ts\b"
    r"|\bssbi\b"
    rf"|\bsingle{_SEP}scope{_SEP}background{_SEP}investigation\b"
    rf"|\b(?:holds?|held|completed|assigned|has){_SEP}(?:a{_SEP}|an{_SEP})?tier{_SEP}[3-5]\b"
    rf"|\btier{_SEP}5\b(?!\s+(?:support|on[_\W]*call|ops|helpdesk|engineer\w*)\b)"
    rf"|\btier{_SEP}[3-5]{_SEP}(?:background|investigation|bi)\b"
    rf"|\bt{_SEP}5{_SEP}(?:background|investigation|bi)\b"
    rf"|\bfull{_SEP}scope{_SEP}(?:poly(?:graph)?)?\b"
    rf"|\b(?:ci|fs|lifestyle){_SEP}poly\b"
    r"|\bpolygraph\w*\b"
    rf"|\bq{_SEP}cleared\b"
    rf"|\bl{_SEP}cleared\b"
    rf"|\b(?:holds?|held|has|have|active|interim|current){_SEP}(?:an?{_SEP})?{_QL_NOT_QA}[ql]{_QL_TAIL}"
    rf"|\bcleared{_SEP}(?:for{_SEP}(?:an?{_SEP})?)?{_QL_NOT_QA}[ql]{_QL_TAIL}"
    rf"|\b[ql]{_SEP}(?:cleared|level)\b"
    rf"|\bdoe{_SEP}[\"'(]?[ql]\b"
    rf"|\b[ql]\s*[\"')]?{_SEP}access\b"
    rf"|\byankee{_SEP}white\b"
    rf"|\bsap{_SEP}read{_SEP}in\b"
    rf"|\bpublic{_SEP}trust\b"
    rf"|\bsecurity{_SEP}vetting\b"
    rf"|\b(?:dv|sc){_SEP}vetted\b"
    rf"|\baccess{_SEP}to{_SEP}classified\b"
    rf"|\bclassified{_SEP}(?:information|data|material|programs?)\b"
    r"|\bclearable\b"
    rf"|\bpre{_SEP}cleared\b"
    rf"|\b(?:prior|previously|formerly|once|ex){_SEP}cleared\b"
    rf"|\bcleared{_SEP}(?:previously|priorly|formerly|once|before|earlier)\b"
    rf"|\b(?:previously|prior(?:ly)?|formerly|once|was|were|had{_SEP}been){_SEP}cleared\b"
    rf"|\b(?:sf|standard{_SEP}form)[\W_]*86\b"
    r"|\be[\W_]*qip\b"
    r"|\bnbis\b"
    rf"|\bt{_SEP}[3-5]{_SEP}(?:background|investigation|bi)\b"
    rf"|\bt{_SEP}[3-5]\b(?!\.\w)(?!\s+(?:nano|micro|small|medium|large|x?large|metal)\b)"
    rf"|\b(?:currently|actively|fully|security|dod|doe|dcsa|ts|sci){_SEP}cleared\b"
    rf"|\b(?:prior|previous(?:ly)?){_SEP}t{_SEP}s(?:{_SEP}/*{_SEP}s{_SEP}c{_SEP}[il])?\b"
    rf"|\bcleared{_SEP}(?:by{_SEP})?(?:dcsa|dod|doe)\b"
    rf"|\bcleared{_SEP}(?:for{_SEP}(?:classified|secret|ts|sci)|to{_SEP}(?:ts|secret)|personnel|professional|candidate|"
    r"engineer|individual|status|staff|position)\b"
    r")"
)
_TS_OR_SCI = re.compile(r"(?i)(?<![A-Za-z0-9])(?:ts|sci|scl)(?![A-Za-z0-9])")
_LEVEL_CONTEXT = re.compile(
    r"(?i)\b(?:sci|ts|secret|poly\w*|cleared|eligib\w*|active|interim|adjudicated|full[\W_]*scope|"
    r"ci|ssbi|doe|dod|dcsa|level|holds?|held|access|investigation|w/)\b|" + re.escape(BANNED)
)


def _ts_has_level_context(text: str, match: re.Match[str]) -> bool:
    before = text[max(0, match.start() - 24) : match.start()]
    after = text[match.end() : match.end() + 24]
    for ctx in _LEVEL_CONTEXT.finditer(before + " \u0000 " + after):
        word = ctx.group(0).lower()
        if word in {"ts", "sci", "scl"} and match.group(0).lower() == word:
            continue
        return True
    return False


def text_has_level_wording(text: str, *, joins: bool = True) -> bool:
    """Level and access wording after normalization. Needs level context."""
    if _draft_has_banned_word(text, joins=joins):
        return True
    folded = _level_text(text)
    if _LEVEL_PHRASES.search(folded):
        return True
    return any(_ts_has_level_context(folded, match) for match in _TS_OR_SCI.finditer(folded))


def text_has_banned_term(text: str, *, joins: bool = True) -> bool:
    """Banned word, level wording, or a compensation amount."""
    if text_has_level_wording(text, joins=joins):
        return True
    return text_has_compensation_amount(text)


# Saved answers are default-deny (Decision 0030). Only these question
# categories may be sourced into drafts or model context. Labels are folded
# (snake_case and case) first. A label in any other language never matches.
_PLACE = r"(?:\s+in\s+the\s+(?:us|usa|united\s+states))?"
_ANSWER_ALLOWLIST = re.compile(
    r"^(?:"
    r"(?:are\s+you\s+)?(?:legally\s+)?"
    r"(?:work\s+authori[sz]ation|authori[sz]ed\s+to\s+work" + _PLACE + r"|right\s+to\s+work" + _PLACE + r"|"
    r"(?:do\s+you\s+)?(?:require|need)\s+(?:a\s+)?(?:visa\s+)?sponsorship|visa\s+sponsorship|visa\s+status|sponsorship)"
    r"|(?:current\s+)?(?:location|city|country|time\s*zone|where\s+are\s+you\s+(?:located|based))"
    r"|(?:are\s+you\s+)?(?:willing\s+to\s+)?relocate|relocation|open\s+to\s+relocation|willing\s+to\s+relocate"
    r"|(?:earliest\s+)?start\s+date|when\s+can\s+you\s+start|availability|notice\s+period"
    r"|(?:linkedin|github|gitlab|portfolio|website|personal\s+(?:site|website))(?:\s+(?:url|profile|link))?"
    r"|school|university|school\s+or\s+university|college|degree|field\s+of\s+study|major|"
    r"graduation\s+(?:date|year)|education|"
    r"years\s+of\s+experience|years\s+experience|yoe"
    r"|links?|work\s+(?:setup|arrangement|preference)|remote(?:\s+preference)?|hybrid|on\s*site"
    r")\s*[?:*.]*$",
    re.IGNORECASE,
)
# Deny wins over allow. These words never belong on a sourced label, even if
# the allowlist is later widened or a trailing .* is restored.
_ANSWER_LABEL_DENY = re.compile(
    r"(?i)\b(?:salar(?:y|ies)|compensation|comp|pay|wages?|rate|income|rewards?|range|base|ote|tc|"
    r"levels?|investigations?|polygraphs?|vetting|classified|expectations?|anything|else|notes?|comments?|"
    r"expected|desired|target|minimum|amount|total|package|bonus|earn(?:s|ed|ing|ings)?)\b"
)


def _answer_label_key(label: str) -> str:
    folded = _draft_text(label or "").replace("_", " ").replace("-", " ")
    return " ".join(folded.split()).strip().lower()


def answer_category_allowed(label: str) -> bool:
    """True only for an allowlisted question category."""
    key = _answer_label_key(label)
    if not key or not key.isascii():
        return False
    if _ANSWER_LABEL_DENY.search(key):
        return False
    return bool(_ANSWER_ALLOWLIST.match(key))


_ZIP_LABEL = re.compile(
    r"(?i)\b(?:location|address|city|zip|postal|post\s*code|postcode|"
    r"where\s+are\s+you\s+(?:located|based))\b"
)


def _value_is_bare_amount(value: str, label: str = "") -> bool:
    """True when a saved-answer value is a number-shaped amount on its own.

    Shape rules, not a 100k threshold (Lead rc-7 / Reviewer and Tester rc-8):
    a thousands-grouped number (1,000 or more with separators), a k/K/m suffix,
    a currency marker, or a bare integer of 5 or more digits is an amount.
    Years (1900-2100), 5-digit zips in a location label, short counts, and
    401k are not.
    """
    folded = _pay_text(value)
    zip_context = bool(_ZIP_LABEL.search(label or ""))
    for match in _AMOUNT.finditer(folded):
        if _amount_skipped(folded, match):
            continue
        scale = (match.group("scale") or "").lower()
        if match.group("pre") or match.group("post") or scale:
            return True
        num = match.group("num") or ""
        if re.search(r"[,.'\u2019 ]", num):
            return True
        digits = re.sub(r"\D", "", num)
        if len(digits) >= 5:
            if re.fullmatch(r"(?:19|20)\d{2}", digits):
                continue
            if zip_context and re.fullmatch(r"\d{5}", digits):
                continue
            return True
    if _SPELLED_AMOUNT.search(folded) or _TO_THOUSAND.search(folded):
        return True
    return False


def answer_is_restricted(label: str, value: str) -> bool:
    """Saved answers that must not enter a resume, letter, fact sheet, or model context.

    Default deny: an answer is restricted unless its label is an allowlisted
    category. A bare number-shaped amount in a non-numeric category (Degree:
    185k or 99,500) is rejected even when the label is allowlisted (Lead,
    rc-7 / rc-8). The text scan stays as a backstop on allowed answers.
    """
    if not answer_category_allowed(label):
        return True
    if _value_is_bare_amount(value or "", label or ""):
        return True
    return text_has_banned_term(label or "") or text_has_banned_term(value or "")


def fact_sheet_scan_text(sheet: str) -> str:
    """Fact sheet text with posting sections removed.

    Job, Requirements, and Gaps are copied from the posting. Matching facts
    and any other section stay.
    """
    kept: list[str] = []
    drop = False
    for line in (sheet or "").splitlines():
        if line.startswith("## "):
            drop = line[3:].strip().lower() in _POSTING_FACT_SECTIONS
            if drop:
                continue
        if drop:
            continue
        kept.append(line)
    return "\n".join(kept)


def fact_sheet_has_restricted_term(sheet: str) -> bool:
    """True when a journal fact on the sheet is restricted. Posting sections are ignored."""
    return text_has_banned_term(fact_sheet_scan_text(sheet))


def _blank_header_identity(text: str, job: dict[str, Any] | None) -> str:
    """Drop the posting title and company from the opening lines of a draft."""
    if not isinstance(job, dict):
        return text or ""
    lines = (text or "").splitlines()
    if not lines:
        return text or ""
    title = " ".join(str(job.get("title") or "").split())
    company = " ".join(str(job.get("company") or "").split())
    head_count = min(8, len(lines))
    cleaned: list[str] = []
    for line in lines[:head_count]:
        stripped = line.strip()
        if stripped.startswith("### ") or stripped.startswith("In "):
            cleaned.append(line)
            continue
        if title and len(title) >= 2:
            line = line.replace(title, " ")
        if company and len(company) >= 2:
            line = line.replace(company, " ")
        cleaned.append(line)
    return "\n".join(cleaned + lines[head_count:])


def _posting_text(job: dict[str, Any] | None) -> str:
    if not isinstance(job, dict):
        return ""
    parts = [
        job.get("title"),
        job.get("company"),
        job.get("description"),
        job.get("requirements"),
        job.get("qualifications"),
    ]
    return "\n".join(str(part) for part in parts if part)


def _blob(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(_blob(item) for item in value)
    if isinstance(value, dict):
        return "\n".join(_blob(item) for item in value.values())
    return str(value)


def report_seed_scan_text(seed: str) -> str:
    """Report seed without the posting title, missing-term lines, and ATS echo."""
    drop = False
    kept: list[str] = []
    for line in (seed or "").splitlines():
        if line.startswith("# "):
            continue
        if (
            "Missing Skills" in line
            or line.startswith("**ATS keyword")
            or line.startswith("- Matched:")
            or line.startswith("- Missing")
            or "Keywords Extracted" in line
        ):
            drop = True
            continue
        if drop and (line.startswith("**") or line.startswith("## ") or line.startswith("---") or line.startswith("#")):
            drop = False
        if drop:
            continue
        kept.append(line)
    return "\n".join(kept)


def _tracker_scan_text(addition: Any, job: dict[str, Any] | None) -> str:
    if not isinstance(addition, dict):
        return _blob(addition)
    echoes = set()
    if isinstance(job, dict):
        for key in ("title", "company", "url", "source_url", "id"):
            token = " ".join(str(job.get(key) or "").split())
            if token:
                echoes.add(token)
    parts: list[str] = []
    for key, value in addition.items():
        text = " ".join(str(value or "").split())
        if not text or text in echoes:
            continue
        if key in {"role", "company", "date", "status", "score"} and text in echoes:
            continue
        parts.append(str(value))
    return "\n".join(parts)


def _mask_posting_displays(text: str, displays: list[str], posting: str) -> str:
    posting_l = posting.lower()
    masked = text
    for display in displays:
        token = display.strip()
        if len(token) < 2 or token.lower() not in posting_l:
            continue
        masked = re.sub(re.escape(token), " ", masked, flags=re.IGNORECASE)
    return masked


def _ats_md_scan_text(md: str, displays: list[str], posting: str, context: str = "") -> str:
    drop = False
    kept: list[str] = []
    for line in (md or "").splitlines():
        if line.startswith("# "):
            continue
        if line.startswith("## Missing"):
            drop = True
            continue
        if drop and line.startswith("## "):
            drop = False
        if drop:
            continue
        if context and _snippet_covered_by_clean_context(line, context):
            continue
        kept.append(line)
    return _mask_posting_displays("\n".join(kept), displays, posting)


def _snippet_covered_by_clean_context(snippet: str, context: str) -> bool:
    """True when the snippet, or every currency amount in it, is quoted from a clean sentence."""
    if _clean_context_covers(snippet, context):
        return True
    if not text_has_banned_term(snippet):
        return False
    tokens = re.findall(r"\$[0-9][\d,]*\s*[kKmMbB]?", snippet)
    return bool(tokens) and all(_clean_context_covers(token, context) for token in tokens)


def _clean_context_covers(snippet: str, context: str) -> bool:
    """True when snippet is quoted from a longer sentence that is not restricted."""
    snip = (snippet or "").strip()
    if not snip or not context:
        return False
    for block in context.splitlines():
        if snip not in block:
            continue
        if not text_has_banned_term(block):
            return True
    for sentence in re.split(r"(?<=[.!?])\s+", context):
        if snip in sentence and not text_has_banned_term(sentence):
            return True
    return False


def _ats_scan_text(
    audit: Any, md: str, job: dict[str, Any] | None, context: str = ""
) -> str:
    posting = _posting_text(job)
    if not isinstance(audit, dict):
        return _ats_md_scan_text(md, [], posting, context)
    rows = list(audit.get("matched") or []) + list(audit.get("missing") or [])
    displays = [str(row.get("display") or row.get("term") or "") for row in rows if isinstance(row, dict)]
    parts: list[str] = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("evidence"):
            continue
        evidence = str(row.get("evidence") or "")
        if _snippet_covered_by_clean_context(evidence, context):
            continue
        parts.append(evidence)
    recs = "\n".join(str(item) for item in (audit.get("recommendations") or []))
    if not _snippet_covered_by_clean_context(recs, context):
        parts.append(_mask_posting_displays(recs, displays, posting))
    parts.append(_ats_md_scan_text(md, displays, posting, context))
    return "\n".join(parts)


def _mask_posting_restricted(text: str, posting: str) -> str:
    """Blank restricted spans that are copied from the posting. Journal spans stay."""
    folded = _draft_text(text)
    post = " ".join(_draft_text(posting).lower().split())
    if not post:
        return folded
    for pattern in (_LEVEL_PHRASES, _TS_OR_SCI, _AMOUNT):
        def blank(match: re.Match[str]) -> str:
            span = " ".join(match.group(0).lower().split())
            return " " if span.strip() and span in post else match.group(0)

        folded = pattern.sub(blank, folded)
    return folded


def _synthesis_extra_scan_text(package: dict[str, Any], job: dict[str, Any] | None) -> str:
    """synthesis.json fields outside the drafts (rc-3 Reviewer S2).

    Assessment text and the send check may quote the posting, so posting spans
    are blanked. A missing skill copied from the posting is not a hit.
    Draft role and answer labels come from the journal and are scanned as is.
    """
    posting = _posting_text(job)
    posting_l = " ".join(_draft_text(posting).lower().split())
    raw_assessment = package.get("assessment")
    assessment: dict[str, Any] = raw_assessment if isinstance(raw_assessment, dict) else {}
    parts: list[str] = []
    for item in assessment.get("missing_skills") or []:
        text = " ".join(_draft_text(str(item)).lower().split())
        if text and text not in posting_l:
            parts.append(str(item))
    for key, value in assessment.items():
        # Warnings quote a span and mention "pay"; they are metadata, not source text.
        if key in {"job_id", "missing_skills", "ats_audit", "warnings", "recovery", "status"}:
            continue
        parts.append(_mask_posting_restricted(_blob(value), posting))
    parts.append(_mask_posting_restricted(_blob(package.get("send_check")), posting))
    parts.append(_blob(package.get("draft_roles")))
    parts.append(_blob(package.get("draft_answers")))
    return "\n".join(part for part in parts if part)


def package_restricted_source(package: dict[str, Any] | None, job: dict[str, Any] | None = None) -> str:
    """First user or model field that is restricted. Posting echoes are not a hit.

    Returns a source name, or an empty string when the package may be written.
    """
    package = package or {}
    checks: list[tuple[str, str]] = [
        ("targeted_resume_md", _blank_header_identity(str(package.get("targeted_resume_md") or ""), job)),
        ("cover_letter_draft", _blank_header_identity(str(package.get("cover_letter_draft") or ""), job)),
        ("fact_sheet_draft", fact_sheet_scan_text(str(package.get("fact_sheet_draft") or ""))),
        ("qa_answers", _blob(package.get("qa_answers"))),
        ("outreach_variants", _blob(package.get("outreach_variants"))),
        ("tailored_summary", _blob(package.get("tailored_summary"))),
        ("suggested_bullets", _blob(package.get("suggested_bullets"))),
        ("key_themes", _blob(package.get("key_themes"))),
        ("gaps_and_mitigation", _blob(package.get("gaps_and_mitigation"))),
        ("tracker_addition", _tracker_scan_text(package.get("tracker_addition"), job)),
        ("career_ops_report_seed", report_seed_scan_text(str(package.get("career_ops_report_seed") or ""))),
        ("ats_audit", _ats_scan_text(
            package.get("ats_audit"),
            str(package.get("ats_audit_md") or ""),
            job,
            context="\n".join(
                [
                    str(package.get("targeted_resume_md") or ""),
                    str(package.get("cover_letter_draft") or ""),
                    fact_sheet_scan_text(str(package.get("fact_sheet_draft") or "")),
                ]
            ),
        )),
        ("synthesis_extra", _synthesis_extra_scan_text(package, job)),
    ]
    for source, blob in checks:
        if blob and text_has_banned_term(blob):
            return source
    return ""


def restricted_recovery(source: str) -> str:
    """Operator recovery. Names the artifact. Does not ask to satisfy the posting."""
    hint = _RECOVERY_HINTS.get(source, "Edit the journal text that was copied into the draft.")
    return (
        f"FAIL: {source} contains a restricted term. "
        f"Recovery: {hint} Then run the command again. "
        "A posting requirement is not a reason to change the journal. "
        "Nothing was submitted."
    )
