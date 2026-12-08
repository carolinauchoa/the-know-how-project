"""HYPE CHECK (FR-006): rule-based checks on a generated post. No LLM.

Checks: banned phrases, exact disclaimer, length/format, numbers grounded in the
approved KB (or the brief), income promises to the reader, and "Visual:" lines
that point at a real person. A TIP-ONLY post (brief "Post type: tip") has no story: it may
not hold any number or name a real person, and its hook needs no number.

Standalone (e.g. for ChatGPT's Post B, card 7):
    python -m src.hype_check path/to/post.md --platform linkedin
    python -m src.hype_check path/to/post.md --platform instagram --brief outputs/.../brief.md
"""

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .content_pipeline import (
    NOT_STATED,
    STORY_POST,
    TIP_POST,
    all_banned_phrases,
    banned_phrases_from_kb,
    brief_field,
    find_banned,
    find_item,
    generic_headline_labels,
    is_fact_source,
    load_approved_items,
    post_type,
    vague_headline_words,
)
from .brand_config import icon_allowlist
from .knowledge_base import KnowledgeBase
from .prompt_templates import MissingDisclaimerError, brand_disclaimer

# Limits from the FR-006 publish spec.
LINKEDIN_WORDS = (120, 200)
LINKEDIN_MAX_HASHTAGS = 3
MAX_SENTENCES_PER_PARAGRAPH = 3
SLIDE_COUNT = 7
SLIDE_TITLE_MAX_WORDS = 6
SLIDE_TEXT_MAX_WORDS = 25
CAPTION_MAX_WORDS = 80
CAPTION_MAX_HASHTAGS = 5
NO_SLIDES = 'No "Slide N:" lines found'

ESTIMATE = "(estimate)"
# Spelled-out numbers in the KB also ground digits in the post ("two daughters" -> "2").
NUMBER_WORDS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen twenty".split())}
_NUMBER_WORD = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", re.IGNORECASE)
_STATUS_LINE = re.compile(r"^status:\s*\w+\s*\n+", re.IGNORECASE)
_URL = re.compile(r"https?://\S+")
_HASHTAG = re.compile(r"(?<![\w&])#\w+")
_KB_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_POST_NUMBER = re.compile(r"(?<![A-Za-z\d.,])[$€£]?\s?\d[\d,]*(?:\.\d+)?(?:\s?%|[kKmM]\b)?")
_LIST_MARKER = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)
# "Our tip, step 1:" / "Step 2:" — a tip step label, not a number to ground.
STEP_LABEL = re.compile(r"(?:\bour\s+tip\s*,?\s*)?\bstep\s+\d+\s*[:.]", re.IGNORECASE)
_SLIDE = re.compile(r"^[#*_ \t]*slide[ \t]+(\d+)[ \t]*[:.\-–][ \t]*[*_]*[ \t]*(.*?)[*_]*[ \t]*$",
                    re.IGNORECASE | re.MULTILINE)
_CAPTION = re.compile(r"^[#*_\s]*caption\s*:[*_]*\s*", re.IGNORECASE | re.MULTILINE)
_VISUAL = re.compile(r"^[*_\s-]*visual\s*:[*_]*\s*(.*)$", re.IGNORECASE)
_ICON = re.compile(r"^[*_\s-]*icon\s*:[*_]*\s*(.*)$", re.IGNORECASE)
_PROOF = re.compile(r"^[*_\s-]*proof\s*:[*_]*\s*(.*)$", re.IGNORECASE)
# A headline that starts with a number: "6,000 products sold", "$2,000 a month", "50+ countries".
_NUMBER_FIRST = re.compile(r"^[*_\s\"“']*[$€£]?\s*\d")
PROOF_MAX_WORDS = 8
_SECOND_PERSON = re.compile(r"\b(you|your|yours|you're|you'll|you’re|you’ll)\b", re.IGNORECASE)
_INCOME_WORD = re.compile(r"\b(earn\w*|mak(e|es|ing)|income\w*|revenue\w*)\b", re.IGNORECASE)
_MONEY = re.compile(r"[$€£]\s?\d|\b\d[\d,.]*\s?(k|dollars?|euros?|pounds?|usd|eur)\b", re.IGNORECASE)
# Promise wording without "you": "Templates can lead to earning $2,000 monthly".
_MODAL = r"\b(can|could|will|may|might|would)\b"
_PROMISE = re.compile(
    _MODAL + r"(?:\s+[\w'’-]+){0,3}?\s+(earn\w*|mak(?:e|es|ing)|generat\w*|bring(?:s|ing)?\s+in|income\w*|revenue\w*)\b",
    re.IGNORECASE,
)
_PER_MONTH = re.compile(r"\b(per|a|each|every)\s+month\b|\bmonthly\b", re.IGNORECASE)
_LIKENESS = re.compile(r"\b(portrait|headshot|likeness|selfie)s?\b", re.IGNORECASE)
_PHOTO_OF_PERSON = re.compile(
    r"\b(photo|picture|image|shot)s?\s+of\s+(her|him|them|the\s+(founder|creator|author|coach|recruiter))\b",
    re.IGNORECASE,
)


@dataclass
class CheckResult:
    check: str
    passed: bool
    details: str = ""


@dataclass
class Rules:
    """Everything the checks need, read from the knowledge base (and brief)."""

    banned: list[str]
    disclaimer: str
    people: list[str]
    known_numbers: set[str] = field(default_factory=set)
    vague_title_words: list[str] = field(default_factory=list)
    generic_title_labels: list[str] = field(default_factory=list)
    allowed_icons: list[str] = field(default_factory=list)  # from config/brand.json; empty = no icon check
    case_numbers: set[str] = field(default_factory=set)  # numbers of the brief's source case (proof lines)
    post_type: str = STORY_POST  # "tip": a tip-only post (no story, no numbers, no real people)


# --------------------------------------------------------------------- loading


def _frontmatter_name(text: str) -> str:
    match = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def case_study_people(kb: KnowledgeBase) -> list[str]:
    """Names of real people in the case studies (all of them, approved or not):
    the full name plus each capitalised part, e.g. 'Tori Dunlap', 'Tori', 'Dunlap'."""
    names: list[str] = []
    for path in kb.documents("secondary"):
        full = re.sub(r"\(.*?\)", "", _frontmatter_name(path.read_text(encoding="utf-8"))).strip()
        if not full:
            continue
        parts = [w for w in full.split() if w[:1].isupper() and len(w) >= 3]
        for name in [" ".join(parts), *parts]:
            if name and name not in names:
                names.append(name)
    return names


def numbers_in(text: str) -> set[str]:
    """Normalised numbers in a text ('22,000' -> '22000', 'two' -> '2'), URLs ignored."""
    text = _URL.sub(" ", text)
    found = {_normalise_number(n) for n in _KB_NUMBER.findall(text)}
    return found | {NUMBER_WORDS[w.lower()] for w in _NUMBER_WORD.findall(text)}


def _normalise_number(raw: str) -> str:
    digits = re.sub(r"[^\d.]", "", raw.replace(",", "")).rstrip(".")
    return digits[:-2] if digits.endswith(".0") else digits


def number_matches(text: str) -> list[re.Match]:
    """Every number / % / $ / € amount in a text, found the same way as the numbers check."""
    return [m for m in _POST_NUMBER.finditer(text) if _normalise_number(m.group(0))]


def normalise_number(raw: str) -> str:
    """'$22,000' -> '22000' (public alias, used by the image renderer)."""
    return _normalise_number(raw)


def load_rules(kb: KnowledgeBase, brief_text: str = "") -> Rules:
    """Banned phrases (brand guidelines + prompt_templates anti-slop list), the exact
    disclaimer, case-study people and the numbers allowed (fact files + brief)."""
    items = load_approved_items(kb)
    if not banned_phrases_from_kb(items):
        raise ValueError("No banned phrases found in brand_guidelines.md ('Banned words and phrases').")
    banned = all_banned_phrases(items)
    disclaimer = brand_disclaimer(items)  # raises MissingDisclaimerError if missing
    kind = post_type(brief_text) if brief_text else STORY_POST
    known: set[str] = set()
    if kind != TIP_POST:  # a tip-only post has no source for any number
        known = numbers_in(brief_text)
        for item in items:
            if is_fact_source(item):
                known |= numbers_in(item["text"])
    source = brief_field(brief_text, "Source") if brief_text else ""
    case = find_item(items, source) if source and source != NOT_STATED else None
    case_numbers = numbers_in(case["text"]) if case else set()
    return Rules(banned=banned, disclaimer=disclaimer, people=case_study_people(kb), known_numbers=known,
                 case_numbers=case_numbers, post_type=kind,
                 vague_title_words=vague_headline_words(items), generic_title_labels=generic_headline_labels(items),
                 allowed_icons=list(icon_allowlist()))


# ---------------------------------------------------------------------- helpers


def strip_status(text: str) -> str:
    """Drop a leading 'status: ...' line (added by the pipeline, not part of the post)."""
    return _STATUS_LINE.sub("", text.lstrip(), count=1)


def _flat(text: str) -> str:
    """Collapse whitespace and drop markdown emphasis, for exact-sentence matching."""
    return re.sub(r"\s+", " ", re.sub(r"[*_]", "", text)).strip()


def remove_disclaimer(text: str, disclaimer: str) -> str:
    """The text with the disclaimer removed (whitespace-tolerant)."""
    pattern = r"\s+".join(re.escape(word) for word in disclaimer.split())
    return re.sub(pattern, " ", text)


def words(text: str) -> list[str]:
    """Words, ignoring hashtags and markdown symbols."""
    return [w for w in _HASHTAG.sub(" ", text).split() if re.search(r"[\w$€%]", w)]


def hashtags(text: str) -> list[str]:
    return _HASHTAG.findall(text)


def _quote(items: list[str], limit: int = 5) -> str:
    shown = "; ".join(f'"{" ".join(i.split())}"' for i in items[:limit])
    return shown + (f" (+{len(items) - limit} more)" if len(items) > limit else "")


# ------------------------------------------------------------------- the checks


def check_banned(text: str, rules: Rules) -> CheckResult:
    hits = find_banned(text, rules.banned)
    if hits:
        return CheckResult("Banned phrases", False, f"Found: {_quote(hits)}")
    return CheckResult("Banned phrases", True, f"None of {len(rules.banned)} banned phrases used")


def check_disclaimer(text: str, rules: Rules, where: str = "") -> CheckResult:
    if _flat(rules.disclaimer) in _flat(text):
        return CheckResult("Disclaimer", True, "Exact disclaimer present" + (f" in {where}" if where else ""))
    return CheckResult("Disclaimer", False, f"Missing or changed{(' in ' + where) if where else ''}. "
                                            f'Expected exactly: "{rules.disclaimer}"')


def number_body(text: str) -> str:
    """The post without slide labels, list markers, "Step 2:" labels, hashtags and URLs:
    what is left are the numbers that make a claim."""
    body = _HASHTAG.sub(" ", _LIST_MARKER.sub("", _SLIDE.sub(lambda m: m.group(2), text)))
    return STEP_LABEL.sub(" ", _URL.sub(" ", body))


def classify_numbers(text: str, rules: Rules) -> tuple[list[str], list[str], list[str]]:
    """(grounded, estimates, unsupported) numbers of a post, the way the numbers check sees them.
    Unsupported entries read "<number> — in: <line>"."""
    body = number_body(text)
    unsupported, estimates, grounded = [], [], []
    for match in _POST_NUMBER.finditer(body):
        raw = match.group(0).strip()
        value = _normalise_number(raw)
        if not value:
            continue
        after = body[match.end(): match.end() + 30]
        before = body[max(0, match.start() - 15): match.start()]
        if re.match(r"^[^.!?\n]*?\(estimate\)", after, re.IGNORECASE) or before.rstrip().lower().endswith(ESTIMATE):
            estimates.append(raw)
        elif value in rules.known_numbers:
            grounded.append(raw)
        else:
            line = body[body.rfind("\n", 0, match.start()) + 1:].split("\n", 1)[0]
            unsupported.append(f"{raw} — in: {line.strip()}")
    return grounded, estimates, unsupported


TIP_NO_NUMBERS = "No numbers (tip-only post)"
TIP_NO_PEOPLE = "No real people (tip-only post)"


def check_numbers(text: str, rules: Rules) -> CheckResult:
    """Every number / % / $ / € amount must be in the KB or brief, or carry '(estimate)'.
    A tip-only post may not hold any number at all (not even an estimate)."""
    grounded, estimates, unsupported = classify_numbers(text, rules)
    if rules.post_type == TIP_POST:
        found = [n.split(" — in: ")[0] for n in unsupported] + estimates + grounded
        if found:
            return CheckResult(TIP_NO_NUMBERS, False, "A tip-only post has no story, so no numbers: "
                               + _quote(found) + '. Say it in words ("a few weeks", "a small price")')
        return CheckResult(TIP_NO_NUMBERS, True, "No numbers")
    if unsupported:
        return CheckResult("Numbers grounded in KB", False,
                           "Not in the approved KB or brief, and no \"(estimate)\": " + _quote(unsupported))
    detail = f"{len(grounded)} number(s) found in KB/brief"
    if estimates:
        detail += f"; marked (estimate): {_quote(estimates)}"
    return CheckResult("Numbers grounded in KB", True, detail)


def sentences(text: str) -> list[str]:
    """Sentences, split at . ! ? and at line breaks (slides and captions are line-based)."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if re.search(r"\w", p)]


def _attributed(promise: re.Match, sentence: str, people: list[str]) -> bool:
    """True if the modal's subject is a case-study person: 'Alex could earn', 'Ana's shop would make'.
    A comma breaks it, so 'Like Alex, templates can earn ...' is still a promise."""
    before = sentence[: promise.start()].rstrip()
    return any(re.search(rf"\b{re.escape(name)}(?:['’]s)?(?:\s+\w+)?$", before, re.IGNORECASE)
               for name in people)


def income_promise_sentences(text: str, rules: Rules | None = None) -> list[str]:
    """Every sentence that promises the reader income (see check_income_promise)."""
    people = rules.people if rules else []
    bad = []
    for sentence in sentences(remove_disclaimer(text, rules.disclaimer) if rules else text):
        if not (_MONEY.search(sentence) or _PER_MONTH.search(sentence)):
            continue
        to_reader = _SECOND_PERSON.search(sentence) and _INCOME_WORD.search(sentence)
        promises = [m for m in _PROMISE.finditer(sentence) if not _attributed(m, sentence, people)]
        if to_reader or promises:
            bad.append(sentence)
    return bad


def check_income_promise(text: str, rules: Rules | None = None) -> CheckResult:
    """income_promise: a sentence with a money amount or 'per month' / 'a month' / 'monthly' AND either
    - you/your + earn/make/income/revenue ("you can earn $2,000 monthly"), or
    - promise wording: can/could/will/may/might/would + earn/make/generate/bring in/income/revenue
      ("templates can lead to earning $2,000 monthly"), unless the modal's subject is a case-study
      person ("Alex could earn ...", "Ana's shop would make ...")."""
    bad = income_promise_sentences(text, rules)
    if bad:
        return CheckResult("Income promise (income_promise)", False,
                           "Promises income; keep the result attributed to the person (past tense): "
                           + _quote(bad))
    return CheckResult("Income promise (income_promise)", True, "No sentence promises the reader income")


def check_no_people(text: str, rules: Rules) -> CheckResult:
    """Tip-only post: no case-study person is named anywhere (the story belongs in a story post)."""
    named = [p for p in rules.people if re.search(rf"\b{re.escape(p)}\b", text)]
    if named:
        return CheckResult(TIP_NO_PEOPLE, False, "Names a real person from the case studies: " + _quote(named)
                           + ". A tip-only post talks to the reader; use a story post for their case")
    return CheckResult(TIP_NO_PEOPLE, True, "No case-study person named")


def visual_lines(text: str) -> list[str]:
    return [m.group(1).strip() for line in text.splitlines() if (m := _VISUAL.match(line))]


def check_visuals(text: str, rules: Rules) -> CheckResult:
    """Flag 'Visual:' lines that name a case-study person or ask for a portrait/photo of someone."""
    bad = []
    for visual in visual_lines(text):
        named = [p for p in rules.people if re.search(rf"\b{re.escape(p)}\b", visual, re.IGNORECASE)]
        if named or _LIKENESS.search(visual) or _PHOTO_OF_PERSON.search(visual):
            reason = f"names {', '.join(named)}" if named else "photo/portrait of a person"
            bad.append(f"{visual} ({reason})")
    if bad:
        return CheckResult("Visuals generic (no real person)", False, "Flagged: " + _quote(bad))
    count = len(visual_lines(text))
    return CheckResult("Visuals generic (no real person)", True,
                       f"{count} visual line(s), none name a real person" if count else "No visual lines")


def paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def sentence_count(paragraph: str) -> int:
    return len([s for s in re.split(r"(?<=[.!?])\s+", paragraph.strip()) if re.search(r"\w", s)])


def word_count_text(count: int) -> str:
    """'1 word', '119 words'."""
    return f"{count} word" if count == 1 else f"{count} words"


def length_message(count: int, low: int, high: int) -> str:
    """'Too short: 119 words, needs at least 120' / 'Too long: 205 words, max 200' / '150 words'."""
    if count < low:
        return f"Too short: {word_count_text(count)}, needs at least {low}"
    if count > high:
        return f"Too long: {word_count_text(count)}, max {high}"
    return word_count_text(count)


def check_linkedin_format(text: str, rules: Rules) -> list[CheckResult]:
    results = []
    no_disclaimer = remove_disclaimer(text, rules.disclaimer)
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    hook = lines[0] if lines else ""
    if rules.post_type != TIP_POST:  # a tip-only hook has no number (no story to take it from)
        results.append(CheckResult("Hook line has a number", bool(re.search(r"\d", hook)), f'Hook: "{hook}"'))

    count = len(words(no_disclaimer))
    low, high = LINKEDIN_WORDS
    results.append(CheckResult(f"Word count {low}–{high}", low <= count <= high,
                               f"{length_message(count, low, high)} (disclaimer and hashtags not counted)"))

    long_paras = [p for p in paragraphs(no_disclaimer) if sentence_count(p) > MAX_SENTENCES_PER_PARAGRAPH]
    results.append(CheckResult(f"Short paragraphs (max {MAX_SENTENCES_PER_PARAGRAPH} sentences)", not long_paras,
                               "Too long: " + _quote([p[:120] for p in long_paras]) if long_paras
                               else f"{len(paragraphs(no_disclaimer))} paragraphs"))

    tags = hashtags(text)
    results.append(CheckResult(f"Hashtags (max {LINKEDIN_MAX_HASHTAGS})", len(tags) <= LINKEDIN_MAX_HASHTAGS,
                               f"{len(tags)}: {' '.join(tags)}" if tags else "0"))

    # Ending: ... question line, disclaimer line, optional hashtag-only line.
    tail = [line for line in lines if not re.fullmatch(r"(#\w+\s*)+", line)]
    ends_ok = len(tail) >= 2 and _flat(tail[-1]) == _flat(rules.disclaimer) and tail[-2].endswith("?")
    detail = f'Last lines: "{tail[-2] if len(tail) > 1 else ""}" / "{tail[-1] if tail else ""}"'
    results.append(CheckResult("Ends with question + disclaimer", ends_ok, detail))
    return results


def split_instagram(text: str) -> tuple[list[dict], str]:
    """-> ([{'number', 'title', 'body', 'visual', 'icon', 'proof'}], caption). 'Visual:', 'Icon:' and
    'Proof:' lines are not part of the slide text."""
    caption = ""
    caption_match = _CAPTION.search(text)
    if caption_match:
        caption = text[caption_match.end():].strip()
        text = text[: caption_match.start()]
    slides = []
    marks = list(_SLIDE.finditer(text))
    for i, mark in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        lines = text[mark.end(): end].splitlines()
        visuals = [m.group(1).strip() for line in lines if (m := _VISUAL.match(line))]
        icons = [m.group(1).strip().strip("*_`\"'").lower() for line in lines if (m := _ICON.match(line))]
        proofs = [m.group(1).strip() for line in lines if (m := _PROOF.match(line))]
        rest = [line.strip() for line in lines if line.strip() and not _VISUAL.match(line) and not _ICON.match(line)
                and not _PROOF.match(line) and line.strip() != "---"]
        title = mark.group(2).strip()
        if not title and rest:  # title written on the line below "Slide N:"
            title = rest.pop(0).strip("*_ ")
        slides.append({"number": int(mark.group(1)), "title": title,
                       "body": "\n".join(rest), "visual": visuals[0] if visuals else "",
                       "icon": icons[0] if icons else "", "proof": proofs[0] if proofs else ""})
    return slides, caption


# "Takeaway: start small", "Challenge: time" — one to three words, then a colon.
_LABEL_PREFIX = re.compile(r"^[*_\s]*[A-Za-z][A-Za-z'’]*(?:\s+[A-Za-z][A-Za-z'’]*){0,2}\s*:\s*\S")


def _label_key(title: str) -> str:
    """'**The Claim:**' -> 'the claim' (for comparing a title with the generic labels)."""
    return re.sub(r"[^\w\s]", "", title).strip().lower()


def _number_title(title: str) -> bool:
    """True if a headline starts with a number, or is only numbers and symbols ("6,000+", "$2,000")."""
    cleaned = re.sub(r"[*_\"“”']", "", title).strip()
    if not cleaned:
        return False
    return bool(_NUMBER_FIRST.match(cleaned)) or not re.search(r"[A-Za-z]{2,}", cleaned)


# LinkedIn: the cover image's headline, written by the model as the post's last line ("Cover: ...").
_COVER_LINE = re.compile(r"^[ \t]*[*_]*cover(?:\s+headline)?[*_]*[ \t]*:[*_]*[ \t]*(.*?)[*_]*[ \t]*$",
                         re.IGNORECASE | re.MULTILINE)
COVER_CHECK = f"Cover headline (1–{SLIDE_TITLE_MAX_WORDS} words, words only)"


def split_cover(text: str) -> tuple[str, str]:
    """(post without its "Cover:" line, the cover headline or '')."""
    found = list(_COVER_LINE.finditer(text))
    if not found:
        return text, ""
    line = found[-1]
    rest = (text[: line.start()] + text[line.end():]).strip()
    return re.sub(r"\n{3,}", "\n\n", rest) + "\n", line.group(1).strip()


def headline_problems(title: str, rules: Rules) -> list[str]:
    """What is wrong with a headline (slide title or LinkedIn cover), in plain words; [] if it is fine."""
    if not title.strip():
        return ["empty"]
    problems = []
    count = len(words(title))
    if count > SLIDE_TITLE_MAX_WORDS:
        problems.append(f"{word_count_text(count)}, max {SLIDE_TITLE_MAX_WORDS}")
    if re.search(r"[\d$€£%]", title):
        problems.append("has a number: headlines are words only")
    if hits := find_banned(title, rules.vague_title_words):
        problems.append("vague word: " + ", ".join(hits))
    if STEP_LABEL.search(title):
        problems.append('a step label ("Our tip, step 1:") belongs in the text, not the headline')
    elif _label_key(title) in {_label_key(label) for label in rules.generic_title_labels} or _LABEL_PREFIX.match(title):
        problems.append("a generic label, not a headline")
    return problems


def check_cover(cover: str, rules: Rules) -> CheckResult:
    problems = headline_problems(cover, rules) if cover else ['no "Cover:" line after the post']
    detail = f'Cover: "{cover}"' if cover else ""
    return CheckResult(COVER_CHECK, not problems, "; ".join(filter(None, [detail, *problems])))


def check_instagram_format(text: str, rules: Rules) -> list[CheckResult]:
    results = []
    slides, caption = split_instagram(text)
    numbers = [s["number"] for s in slides]
    expected = list(range(1, SLIDE_COUNT + 1))
    results.append(CheckResult(f"Exactly {SLIDE_COUNT} slides", numbers == expected,
                               f"Found slides: {numbers}" if numbers != expected else f"{SLIDE_COUNT} slides"))

    long_titles = [f"Slide {s['number']}: {s['title']} ({word_count_text(len(words(s['title'])))})"
                   for s in slides if not s["title"] or len(words(s["title"])) > SLIDE_TITLE_MAX_WORDS]
    results.append(CheckResult(f"Slide titles (1–{SLIDE_TITLE_MAX_WORDS} words)", bool(slides) and not long_titles,
                               "Failed: " + _quote(long_titles) if long_titles
                               else "All titles OK" if slides else NO_SLIDES))

    vague = [f"Slide {s['number']}: {s['title']} ({', '.join(hits)})" for s in slides
             if (hits := find_banned(s["title"], rules.vague_title_words))]
    results.append(CheckResult("Slide titles: no vague words", not vague,
                               "Vague: " + _quote(vague) if vague
                               else f"None of {len(rules.vague_title_words)} vague words used"))

    labels = {_label_key(label) for label in rules.generic_title_labels}
    generic = [f"Slide {s['number']}: {s['title']}" + (" (label + colon)" if _LABEL_PREFIX.match(s["title"]) else "")
               for s in slides if _label_key(s["title"]) in labels or _LABEL_PREFIX.match(s["title"])]
    results.append(CheckResult("Slide titles: not generic labels", not generic,
                               "Label only: " + _quote(generic) if generic else "All titles are specific"))

    step_titles = [f"Slide {s['number']}: {s['title']}" for s in slides if STEP_LABEL.search(s["title"])]
    results.append(CheckResult("Slide titles: no step labels", not step_titles,
                               "A step label is the headline: " + _quote(step_titles) + '. The headline states the '
                               'action; "Our tip, step 1:" / "Step 2:" start the slide text' if step_titles
                               else "No headline is a step label"))

    number_titles = [f"Slide {s['number']}: {s['title']}" for s in slides if _number_title(s["title"])]
    results.append(CheckResult("Slide titles: words first (no number-only or number-first)", not number_titles,
                               "Starts with a number or is only a number: " + _quote(number_titles)
                               + ". Headlines are words (an insight, tension or honest truth); the number "
                               "belongs in the slide text" if number_titles else "All titles start with words"))

    repeated = []
    for s in slides:
        seen: dict[str, str] = {}  # number -> where it was first seen
        for where, part in (("headline", s["title"]), ("text", remove_disclaimer(s["body"], rules.disclaimer)),
                            ("proof line", s.get("proof", ""))):
            for match in number_matches(STEP_LABEL.sub(" ", part)):
                raw, value = match.group(0).strip(), normalise_number(match.group(0).strip())
                if value in seen:
                    fix = ("rewrite the headline in words, with no number" if "headline" in (seen[value], where)
                           else "keep it once, in the text" if where != "proof line"
                           else "remove it from the proof line")
                    repeated.append(f"Slide {s['number']}: {raw} is in the {seen[value]} and the {where}: {fix}")
                else:
                    seen[value] = where
    results.append(CheckResult("Each number at most once per slide", not repeated,
                               "Repeated on the same slide: " + _quote(repeated)
                               if repeated else "No number repeated on a slide"))

    proof_problems = []
    allowed = rules.case_numbers or rules.known_numbers
    for s in slides:
        if not s.get("proof"):
            continue
        if len(words(s["proof"])) > PROOF_MAX_WORDS:
            proof_problems.append(f"Slide {s['number']}: {s['proof']} (more than {PROOF_MAX_WORDS} words)")
        outside = [m.group(0).strip() for m in number_matches(s["proof"])
                   if normalise_number(m.group(0).strip()) not in allowed]
        if outside:
            proof_problems.append(f"Slide {s['number']}: {', '.join(outside)} not in the case file")
        if not number_matches(s["proof"]):
            proof_problems.append(f"Slide {s['number']}: {s['proof']} (a proof line holds numbers from the case)")
    proofs = [s for s in slides if s.get("proof")]
    results.append(CheckResult("Proof lines: case-file numbers only", not proof_problems,
                               "Failed: " + _quote(proof_problems) if proof_problems
                               else f"{len(proofs)} proof line(s) OK" if proofs else "No proof lines (optional)"))

    if rules.allowed_icons:
        bad_icons = [f"Slide {s['number']}: " + (f'"{s["icon"]}" is not in the allowlist' if s["icon"]
                                                  else "no Icon: line")
                     for s in slides if s["icon"] not in rules.allowed_icons]
        results.append(CheckResult("Every slide has an allowed Icon:", bool(slides) and not bad_icons,
                                   "Failed: " + _quote(bad_icons) + f". Allowed: {', '.join(rules.allowed_icons)}"
                                   if bad_icons else "All icons from the allowlist" if slides else NO_SLIDES))

    long_bodies = []
    for s in slides:
        count = len(words(remove_disclaimer(s["body"], rules.disclaimer)))
        if count > SLIDE_TEXT_MAX_WORDS:
            long_bodies.append(f"Slide {s['number']} ({length_message(count, 0, SLIDE_TEXT_MAX_WORDS)}): {s['body'][:120]}")
    results.append(CheckResult(f"Slide text (max {SLIDE_TEXT_MAX_WORDS} words)", bool(slides) and not long_bodies,
                               "Too long: " + _quote(long_bodies) if long_bodies
                               else "All slides OK (disclaimer not counted)" if slides else NO_SLIDES))

    no_visual = [f"Slide {s['number']}" for s in slides if not s["visual"]]
    results.append(CheckResult("Every slide has a Visual: line", bool(slides) and not no_visual,
                               "Missing on: " + ", ".join(no_visual) if no_visual
                               else "All slides" if slides else NO_SLIDES))

    last = next((s for s in slides if s["number"] == SLIDE_COUNT), None)
    results.append(check_disclaimer(last["body"] if last else "", rules, where=f"Slide {SLIDE_COUNT}"))

    cap_words = len(words(caption))
    results.append(CheckResult("Caption present", bool(caption), "Caption found" if caption
                               else 'No "Caption:" line after the slides'))
    results.append(CheckResult(f"Caption length (max {CAPTION_MAX_WORDS} words)", 0 < cap_words <= CAPTION_MAX_WORDS,
                               f"{length_message(cap_words, 1, CAPTION_MAX_WORDS)} (hashtags not counted)"))
    questions = caption.count("?")
    results.append(CheckResult("Caption has exactly one question", questions == 1, f"{questions} question mark(s)"))
    tags = hashtags(caption)
    results.append(CheckResult(f"Caption hashtags (max {CAPTION_MAX_HASHTAGS})", len(tags) <= CAPTION_MAX_HASHTAGS,
                               f"{len(tags)}: {' '.join(tags)}" if tags else "0"))
    return results


def check_post(text: str, platform: str, rules: Rules) -> list[CheckResult]:
    """Run every rule for one post. platform: 'linkedin' or 'instagram'."""
    text = strip_status(text)
    results = [check_banned(text, rules)]
    if platform == "linkedin":
        text, cover = split_cover(text)  # the cover headline is checked on its own, not as part of the post
        results.append(check_disclaimer(text, rules))
        results += check_linkedin_format(text, rules)
        results.append(check_cover(cover, rules))
    elif platform == "instagram":
        results += check_instagram_format(text, rules)
    else:
        raise ValueError(f"Unknown platform: {platform}. Use 'linkedin' or 'instagram'.")
    results.append(check_has_tip(text, platform, rules))
    results.append(check_numbers(text, rules))
    if rules.post_type == TIP_POST:
        results.append(check_no_people(text, rules))
    results.append(check_income_promise(text, rules))
    results.append(check_visuals(text, rules))
    return results


# ---------------------------------------------------------------------- has_tip

MIN_TIP_STEPS = 2
HAS_TIP = "Has a practical tip (has_tip)"
_STEP_LINE = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+(.+)$")
_STORY_START = re.compile(r"^(he|she|they|his|her|their|it|this|that)\b", re.IGNORECASE)
_INSTAGRAM_STEP = re.compile(r"^\s*(?:our\s+tip\s*,?\s*)?step\s+\d+\s*[:.]\s*(.*)", re.IGNORECASE)


def _is_reader_step(step: str, people: list[str]) -> bool:
    """A step for the reader, not a line of the story: it does not start with he/she/they...
    and does not name a person from the case studies."""
    step = step.strip()
    if not step or _STORY_START.match(step):
        return False
    return not any(re.search(rf"\b{re.escape(p)}\b", step) for p in people)


def tip_steps(text: str, platform: str, people: list[str] | None = None) -> list[str]:
    """The reader steps of the post's tip section.
    LinkedIn: a line ending with ':' (the tip intro, e.g. "Our tip, if you want to try this:")
    followed by numbered or bulleted lines (blank lines allowed between them).
    Instagram: slides whose headline or text starts with "Step N:" (or "Our tip, step N:"); a second
    "Step N:" in the same slide text counts as another step."""
    people = people or []
    text = strip_status(text)
    if platform == "instagram":
        slides, _ = split_instagram(text)
        steps = []
        for slide in slides:
            body = " ".join(slide["body"].split())
            if _INSTAGRAM_STEP.match(slide["title"]):  # "Slide 4: Our tip, step 1: Plan your time"
                body = f'{slide["title"]} {body}'
            if _INSTAGRAM_STEP.match(body):
                parts = [m.strip() for m in re.split(r"(?:our\s+tip\s*,?\s*)?\bstep\s+\d+\s*[:.]", body,
                                                      flags=re.IGNORECASE) if m.strip()]
                steps += [p for p in parts if _is_reader_step(p, people)]
        return steps
    best: list[str] = []
    lines = [line.strip() for line in text.splitlines()]
    for i, line in enumerate(lines):
        if not line.endswith(":") or _STEP_LINE.match(line):
            continue
        steps = []
        for following in lines[i + 1:]:
            if not following:
                continue
            match = _STEP_LINE.match(following)
            if not match:
                break
            steps.append(match.group(1))
        steps = [s for s in steps if _is_reader_step(s, people)]
        if len(steps) > len(best):
            best = steps
    return best


def check_has_tip(text: str, platform: str, rules: Rules | None = None) -> CheckResult:
    """has_tip: the post must give the reader an actionable tip of at least 2 steps, not only a story."""
    steps = tip_steps(text, platform, rules.people if rules else [])
    if len(steps) >= MIN_TIP_STEPS:
        return CheckResult(HAS_TIP, True, f"{len(steps)} step(s) for the reader: " + _quote(steps, 3))
    where = ('a line ending with ":" (e.g. "Our tip, if you want to try this:") followed by at least '
             f'{MIN_TIP_STEPS} numbered steps' if platform == "linkedin"
             else f'at least {MIN_TIP_STEPS} slides whose text (or headline) starts with "Our tip, step 1:" / "Step 2:"')
    found = f"found {len(steps)} reader step(s)" + (f": {_quote(steps, 3)}" if steps else "")
    return CheckResult(HAS_TIP, False,
                       f"Story only: no practical tip ({found}). Add the tip from the brief's playbook: {where}, "
                       "written to the reader, never naming the person in the case")


# ------------------------------------------------------------------- reporting


def passed(results: list[CheckResult]) -> bool:
    return all(r.passed for r in results)


def failed_checks(results: list[CheckResult]) -> list[CheckResult]:
    return [r for r in results if not r.passed]


def fix_instructions(results: list[CheckResult]) -> str:
    """Failed checks as a bullet list, for the regenerate prompt."""
    return "\n".join(f"- {r.check}: {r.details}" for r in failed_checks(results))


def summary(name: str, results: list[CheckResult]) -> str:
    """One-line summary, e.g. 'linkedin_v1.md: FAIL (2 of 9 checks failed: ...)'."""
    fails = failed_checks(results)
    if not fails:
        return f"{name}: PASS ({len(results)} checks)"
    return f"{name}: FAIL ({len(fails)} of {len(results)} checks failed: {', '.join(r.check for r in fails)})"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_section(name: str, results: list[CheckResult], note: str = "") -> str:
    lines = [f"## {name} — {'PASS' if passed(results) else 'FAIL'}", ""]
    if note:
        lines += [note, ""]
    lines += ["| Check | Result | Details |", "|---|---|---|"]
    lines += [f"| {_cell(r.check)} | {'PASS' if r.passed else 'FAIL'} | {_cell(r.details)} |" for r in results]
    return "\n".join(lines) + "\n"


def render_report(sections: list[tuple[str, list[CheckResult], str]], overall: bool | None = None) -> str:
    """sections: (file name, results, note). Overall defaults to: every section passed."""
    ok = all(passed(r) for _, r, _ in sections) if overall is None else overall
    head = [f"# Hype check: {'PASS' if ok else 'FAIL'}", ""]
    return "\n".join(head) + "\n" + "\n".join(render_section(*s) for s in sections)


# ------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.hype_check", description=__doc__.split("\n")[0])
    parser.add_argument("post", type=Path, help="the post file (.md or .txt)")
    parser.add_argument("--platform", required=True, choices=("linkedin", "instagram"))
    parser.add_argument("--brief", type=Path, help="approved brief: its numbers also count as grounded")
    parser.add_argument("--kb", type=Path, default=Path("knowledge_base"), help="default: knowledge_base")
    parser.add_argument("--report", type=Path, help="default: <post>_hype_report.md next to the post")
    args = parser.parse_args(argv)

    brief_text = args.brief.read_text(encoding="utf-8") if args.brief else ""
    try:
        rules = load_rules(KnowledgeBase(args.kb), brief_text)
    except MissingDisclaimerError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 2
    results = check_post(args.post.read_text(encoding="utf-8"), args.platform, rules)
    report_path = args.report or args.post.with_name(f"{args.post.stem}_hype_report.md")
    report_path.write_text(render_report([(args.post.name, results, "")]), encoding="utf-8")
    print(summary(args.post.name, results))
    print(render_section(args.post.name, results))
    print(f"Report saved: {report_path}")
    return 0 if passed(results) else 1


if __name__ == "__main__":
    sys.exit(main())
