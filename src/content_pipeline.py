"""Content pipeline (FR-006): document -> monitor -> brief -> publish -> iterate.

Implemented here: MONITOR (suggest_topics), BRIEF (create_brief + approval),
PUBLISH (publish_post) and ITERATE (revise_post). The hype check lives in src/hype_check.py,
images in src/image_renderer.py.

Content model: STORY + PRACTICAL TIP. Every post tells one real story from an approved case
(someone else's story, their facts only) and gives one practical tip from our playbook
(knowledge_base/primary/playbook.md, our advice): Hook -> Lesson -> Tip -> Reality check ->
Question + disclaimer.
"""

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Callable

from .brand_config import icon_allowlist
from .case_collector import slugify
from .knowledge_base import KnowledgeBase, is_approved
from .llm_integration import generate_text, save_output
from .prompt_templates import (
    ANTI_SLOP_PHRASES,
    BANNED_OPENERS,
    DEFAULT_TEMPLATE_MAP,
    brand_disclaimer,
    load_template,
)
from .prompt_templates import build_prompt as _build_kb_prompt

Generator = Callable[[str], str]

OUTPUT_ROOT = Path("outputs")
TEMPLATES = tuple(DEFAULT_TEMPLATE_MAP)  # claim_vs_reality, bias_breakdown, trade_off_card
PLATFORMS = ("linkedin", "instagram", "both")
NOT_STATED = "not stated"
DRAFT_STATUS = "status: draft"
APPROVED_STATUS = "status: approved"
_STATUS_LINE = re.compile(r"^status:\s*\w+\s*$", re.MULTILINE)
_NUMBER = re.compile(r"\d[\d,.]*\d|\d")
# Writing rules and advice, not facts: never the source of a key fact or a number.
RULES_FILES = ("brand_guidelines", "playbook")
# Past posts show our style only. They repeat case facts word for word, so they must never be a fact's source.
STYLE_ONLY = ("primary/past_content/",)
PLAYBOOK_FILE = "playbook.md"
PILLARS = ("Find it", "Package it", "Price it", "Reality check")
PLATFORM_NAMES = {"linkedin": "LinkedIn", "instagram": "Instagram", "both": "LinkedIn and Instagram"}


def build_prompt(topic: str, template_name: str = "trade_off_card") -> str:
    """Build a content-generation prompt for a topic from the KB and a template."""
    return _build_kb_prompt(topic, template_name=template_name)


# ---------------------------------------------------------------- knowledge base


def load_approved_items(kb: KnowledgeBase) -> list[dict]:
    """Primary docs + approved secondary docs; paths are prefixed with the collection."""
    items: list[dict] = []
    for collection in ("primary", "secondary"):
        try:
            payload = kb.load_collection(collection)
        except FileNotFoundError:
            continue
        for item in payload["items"]:
            items.append({**item, "path": f"{collection}/{item['path']}"})
    return items


def find_item(items: list[dict], source: str) -> dict | None:
    """Find a KB item by its path (tolerates a missing collection prefix)."""
    source = source.strip().removeprefix("knowledge_base/")
    for item in items:
        if item["path"] == source or item["path"].endswith("/" + source):
            return item
    return None


_DASHES = re.compile(r"[\u2010-\u2015\u2212]")  # ‐ ‑ ‒ – — ― − all count as "-"
_QUOTES = re.compile(r"[*\"“”‘’`]|(?<!\w)'|'(?!\w)")  # bold and quotes; keeps "Alex's"


def _normalise(text: str) -> str:
    """Lower-case; same hyphen for every dash; drop markdown bold, quotes and a leading
    "- "; non-breaking spaces count as spaces; trim end punctuation."""
    text = _QUOTES.sub("", _DASHES.sub("-", text)).replace("\u00a0", " ").lower()
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"^[-•]\s+", "", text).rstrip(".;:,").strip()


def numbers_in_source(text: str, source_text: str) -> bool:
    """True if every number in `text` also appears in the source."""
    return all(num in source_text for num in _NUMBER.findall(text))


def is_grounded(fact: str, source_text: str) -> bool:
    """True if the fact is copied word for word (ignoring case/spacing) from the source."""
    fact_norm = _normalise(fact)
    if not fact_norm or fact_norm == NOT_STATED:
        return False
    return fact_norm in _normalise(source_text)


_STOPWORDS = {"about", "after", "before", "their", "there", "these", "those", "which", "while",
              "with", "from", "that", "this", "they", "them", "were", "have", "into", "than",
              "then", "until", "only", "also", "very", "much", "more", "most", "some", "over"}
CLOSE_MATCH = 0.6  # share of the fact's content words that must be in the source line


def _content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z]+", _normalise(text))
    return {w for w in words if len(w) >= 4 and w not in _STOPWORDS}


def source_lines(source_text: str) -> list[str]:
    """Bullet lines of a case file as plain text ("Label: value"), without front matter,
    comments, headings or "not stated" values."""
    text = re.sub(r"\A---\n.*?\n---\n", "", source_text, flags=re.DOTALL)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith(("- ", "* ")):
            continue
        plain = re.sub(r"\s+", " ", line[2:].replace("**", "")).strip()
        value = plain.split(":", 1)[1].strip() if ":" in plain else plain
        if value and value.lower().rstrip(".") != NOT_STATED:
            lines.append(plain)
    return lines


def closest_source_line(fact: str, source_text: str) -> str | None:
    """The source line a slightly reworded key fact comes from, copied from the file.

    Used when the LLM did not copy the fact word for word. The line must hold every
    number of the fact and at least CLOSE_MATCH of its content words; the best one wins.
    """
    wanted = _content_words(fact)
    numbers = [n.replace(",", "") for n in _NUMBER.findall(fact)]
    if not wanted or _normalise(fact) == NOT_STATED:
        return None
    best, best_score = None, 0.0
    for line in source_lines(source_text):
        line_numbers = [n.replace(",", "") for n in _NUMBER.findall(line)]
        if any(n not in line_numbers for n in numbers):
            continue
        score = len(wanted & _content_words(line)) / len(wanted)
        if score >= CLOSE_MATCH and score > best_score:
            best, best_score = line, score
    return best


def is_fact_source(item: dict) -> bool:
    """False for writing-rules files (brand guidelines, playbook) and style samples (past posts):
    they hold rules or copies, not story facts."""
    return not any(name in item["path"] for name in (*RULES_FILES, *STYLE_ONLY))


def find_item_with_fact(items: list[dict], fact: str) -> dict | None:
    """The first fact-source file that contains the fact word for word."""
    return next((i for i in items if is_fact_source(i) and is_grounded(fact, i["text"])), None)


def format_kb_for_llm(items: list[dict]) -> str:
    """KB text with an unambiguous FILE label per document (not 'Source:', which
    case files use for their own citation line)."""
    blocks = [f"=== FILE: {item['path']} ===\n{item['text']}\n=== END FILE ===" for item in items]
    return "\n\n".join(blocks)


def _fact_rules(items: list[dict]) -> str:
    """Shared prompt rules for picking a key fact and its file."""
    fact_files = [i["path"] for i in items if is_fact_source(i)]
    return f"""Rules for "key_fact" and "file":
- "key_fact" must be ONE sentence or clause copied word for word from a file above.
  Prefer facts with concrete numbers, timeframes or things that did not work.
- "file" must be exactly one of these paths: {fact_files}
  (the path on the "=== FILE: ... ===" line, NOT the citation or URL inside the document).
- Brand guidelines are writing rules, never a key fact.
- If no fact fits, write "not stated". Never invent, round or estimate numbers.

Rules for "angle":
- One sentence that names the person and builds on the key fact.
- Use only facts written in the files. Do not add statistics, percentages or
  claims about "most people" that are not in the files.
- No generic advice ("it can be hard", "success takes time").
{_playbook_rules(items)}"""


# ---------------------------------------------------------------------- PLAYBOOK


class MissingPlaybookError(ValueError):
    """No approved playbook: a post's tip would have no source."""


_PILLAR_HEADING = re.compile(r"^##\s+(.+?)\s*$")
_TIP_HEADING = re.compile(r"^###\s+(?:tip\s*:\s*)?(.+?)\s*$", re.IGNORECASE)
_BULLET = re.compile(r"^\s*[-*]\s+(.+?)\s*$")


def playbook_item(items: list[dict]) -> dict | None:
    """The approved playbook among the loaded items (the loader skips it while it is a draft)."""
    return next((i for i in items if Path(i["path"]).name == PLAYBOOK_FILE), None)


def playbook_tips(items: list[dict]) -> dict[str, list[dict]]:
    """{pillar: [{"title", "steps"}]} from the approved playbook; {} if there is none.
    Only the 4 pillars count; a tip needs at least one "- " step."""
    item = playbook_item(items)
    if not item:
        return {}
    text = re.sub(r"<!--.*?-->", "", item["text"], flags=re.DOTALL)
    tips: dict[str, list[dict]] = {}
    pillar, tip = None, None
    for line in text.splitlines():
        if (heading := _PILLAR_HEADING.match(line)) and not line.startswith("###"):
            pillar = canonical_pillar(heading.group(1))
            tip = None
            if pillar:
                tips.setdefault(pillar, [])
        elif pillar and (heading := _TIP_HEADING.match(line)):
            tip = {"title": heading.group(1).strip(), "steps": []}
            tips[pillar].append(tip)
        elif tip is not None and (bullet := _BULLET.match(line)):
            tip["steps"].append(bullet.group(1))
    return {p: [t for t in ts if t["steps"]] for p, ts in tips.items() if any(t["steps"] for t in ts)}


def canonical_pillar(name: str) -> str | None:
    """'find it', 'Find It' -> 'Find it'; None if it is not one of the 4 pillars."""
    wanted = _normalise(name)
    return next((p for p in PILLARS if _normalise(p) == wanted), None)


def find_tip(tips: dict[str, list[dict]], pillar: str, title: str) -> dict | None:
    """The playbook tip with this title (case/quotes/'Tip:' ignored), or the closest one in the
    pillar if at least half of the title's content words match; None otherwise."""
    candidates = tips.get(pillar or "", [])
    wanted = _normalise(re.sub(r"^\s*tip\s*:\s*", "", title or "", flags=re.IGNORECASE))
    for tip in candidates:
        if _normalise(tip["title"]) == wanted:
            return tip
    words = _content_words(wanted)
    best, best_score = None, 0.0
    for tip in candidates:
        score = len(words & _content_words(tip["title"])) / len(words) if words else 0.0
        if score >= 0.5 and score > best_score:
            best, best_score = tip, score
    return best


def require_playbook(items: list[dict]) -> dict[str, list[dict]]:
    """The playbook tips, or MissingPlaybookError (raised before any LLM call)."""
    tips = playbook_tips(items)
    if not tips:
        raise MissingPlaybookError(
            "No approved playbook. Every post needs a practical tip from knowledge_base/primary/playbook.md: "
            "review it, then change its first line to 'status: approved'.")
    return tips


def _playbook_rules(items: list[dict]) -> str:
    tips = playbook_tips(items)
    if not tips:
        return ""
    listed = "\n".join(f'  - {pillar}: ' + "; ".join(f'"{t["title"]}"' for t in ts) for pillar, ts in tips.items())
    return f"""
Rules for "pillar" and "tip" (our advice from the playbook, paired with the case):
- "pillar" is the content pillar that best matches what this case teaches:
  Find it = finding the idea and who needs it; Package it = turning know-how into a product;
  Price it = pricing, costs and selling; Reality check = time, effort, limits, what did not work.
- "tip" is the exact title of ONE tip under that pillar in the playbook file. Choose the tip
  that best helps a reader who heard this story. Tips per pillar:
{listed}"""


# ----------------------------------------------------------------------- MONITOR


def parse_json_list(text: str) -> list[dict]:
    """Parse a JSON list of objects from an LLM answer (tolerates ``` fences)."""
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        return []
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return []
    return [entry for entry in data if isinstance(entry, dict)]


def _topics_prompt(items: list[dict], count: int, rotation: str = "") -> str:
    """Prompt asking for topic ideas built only from the approved KB."""
    return f"""You plan content for The Know How, a personal brand.

## Approved Knowledge Base (the ONLY allowed source of facts)
{format_kb_for_llm(items)}

## Task
Suggest {count} different post topics, each built on a DIFFERENT key fact.

{_fact_rules(items)}

Shape of a good angle (fill it only with facts from the files):
"<person> <key fact>, but <something from the same file that was hard or did not work>."

Pair each case with the best-matching playbook pillar and tip (rules above).
Use a DIFFERENT pillar for every topic (no two topics share a pillar), so the posts cover
different parts of the playbook: choose the case facts that fit each pillar best.
{rotation}
Answer with ONLY a JSON list, no other text. Each item:
{{"title": "short topic title",
  "angle": "...",
  "key_fact": "...",
  "file": "...",
  "pillar": one of {list(PILLARS)},
  "tip": "exact tip title from the playbook",
  "template": one of {list(TEMPLATES)}}}
"""


def clean_topic(raw: dict, items: list[dict]) -> dict:
    """Normalise one suggested topic and blank any fact we cannot find in the KB."""
    topic = {key: str(raw.get(key) or "").strip() for key in ("title", "angle", "key_fact", "template")}
    pillar = canonical_pillar(str(raw.get("pillar") or ""))
    tip = find_tip(playbook_tips(items), pillar or "", str(raw.get("tip") or "")) if pillar else None
    topic["pillar"] = pillar if tip else NOT_STATED
    topic["tip"] = tip["title"] if tip else NOT_STATED
    path = str(raw.get("file") or raw.get("source") or "").strip()
    item = find_item(items, path) if path else None
    named = item if item and is_fact_source(item) else None
    if not named or not is_grounded(topic["key_fact"], named["text"]):
        item = find_item_with_fact(items, topic["key_fact"])  # LLM named the wrong file
        if not item and named:  # reworded: use the file's own line, never the LLM's wording
            line = closest_source_line(topic["key_fact"], named["text"])
            if line:
                item, topic["key_fact"] = named, line
    topic["source"] = item["path"] if item else NOT_STATED
    if not item:
        topic["key_fact"] = NOT_STATED
    if not topic["angle"] or (item and not numbers_in_source(topic["angle"], item["text"])):
        topic["angle"] = NOT_STATED  # empty, or uses a number that is not in the source
    if topic["template"] not in TEMPLATES:
        topic["template"] = TEMPLATES[0]
    return topic


def _retitle_prompt(title: str, hits: list[str], phrases: list[str]) -> str:
    return f"""Rewrite this post topic title for The Know How so it uses none of these
words or phrases (any case, any form): {", ".join(f'"{p}"' for p in phrases)}.
It currently uses: {", ".join(f'"{h}"' for h in hits)}.
Keep the meaning and the person's name. Max 8 words. Plain, calm, no hype.

Title: {title}

Answer with ONLY the new title, no quotes."""


def check_topic_banned(topic: dict, phrases: list[str], generate: Generator) -> dict:
    """Banned-phrase check on a topic's title and angle.

    A banned title is rewritten ONCE by the LLM. Anything still banned after that
    (title, or the angle, which is not rewritten) is put in topic['warning'].
    A topic that was already checked is returned unchanged (never rewritten twice).
    """
    if "banned_checked" in topic:
        return topic
    topic = {**topic, "banned_checked": True}
    title_hits = find_banned(topic["title"], phrases)
    if title_hits:
        new_title = strip_fences(generate(_retitle_prompt(topic["title"], title_hits, phrases)))
        new_title = new_title.splitlines()[0].strip().strip('"“”') if new_title.strip() else ""
        if new_title:
            topic["original_title"], topic["title"] = topic["title"], new_title
    still = [f"title: {h}" for h in find_banned(topic["title"], phrases)]
    still += [f"angle: {h}" for h in find_banned(topic.get("angle", ""), phrases)]
    if still:
        topic["warning"] = "Banned phrase(s) still present: " + ", ".join(still)
    else:
        topic.pop("warning", None)
    return topic


# ---------------------------------------------------------------- pillar rotation


def pillar_history(root: Path | None = None) -> dict[str, int]:
    """How often each pillar was used: the `- **Pillar:**` line of every APPROVED brief.md in the
    run folders under `root` (default: outputs/). Every pillar is listed, unused ones with 0."""
    counts = {p: 0 for p in PILLARS}
    for brief in sorted(Path(root or OUTPUT_ROOT).glob("*/brief.md")):
        text = brief.read_text(encoding="utf-8")
        if text.lstrip().startswith(APPROVED_STATUS) and (pillar := canonical_pillar(brief_field(text, "Pillar"))):
            counts[pillar] += 1
    return counts


def preferred_pillars(history: dict[str, int] | None, count: int, forced: str | None = None) -> list[str]:
    """The pillars this run's topics should use, least used first.
    - forced (--pillar): only that pillar;
    - no history, or all pillars used equally: all 4 (any different pillars, as before);
    - otherwise the `count` least-used pillars, plus any pillar tied with the last of them."""
    if forced:
        return [forced]
    counts = {p: (history or {}).get(p, 0) for p in PILLARS}
    order = sorted(PILLARS, key=lambda p: counts[p])  # stable: ties keep the PILLARS order
    if count >= len(order):
        return order
    limit = counts[order[count - 1]]
    return [p for p in order if counts[p] <= limit]


def _rotation_rules(history: dict[str, int] | None, wanted: list[str], forced: str | None) -> str:
    if forced:
        return (f'\nThis run is about ONE pillar: every topic uses the pillar "{forced}". Use a DIFFERENT tip\n'
                "for each topic where the playbook has enough tips, and pick the cases that fit this pillar best.\n")
    if len(wanted) == len(PILLARS) and len(set((history or {}).values())) <= 1:
        return ""
    used = ", ".join(f"{p}: {(history or {}).get(p, 0)}" for p in PILLARS)
    return (f"\nPillar rotation: posts so far per pillar ({used}). Use ONLY these pillars this run, the least\n"
            f"used first: {', '.join(wanted)}. Choose the case facts that fit each of them.\n")


def _repair_pillars_prompt(fix: list[dict], free: list[str], items: list[dict], forced: str | None = None) -> str:
    tips = playbook_tips(items)
    listed = "\n".join(f'- {p}: ' + "; ".join(f'"{t["title"]}"' for t in tips.get(p, [])) for p in free)
    topics = "\n".join(f'{n}. "{t["title"]}" (key fact: {t["key_fact"]}; file: {t["source"]}; angle: {t["angle"]})'
                       for n, t in enumerate(fix, 1))
    rule = (f'Give each one the pillar "{forced}" and the exact title of one tip under it (different tips if you can).'
            if forced else
            "Give each one a DIFFERENT pillar from the pillars below (no two topics the same), the one that fits\n"
            "its story best, and the exact title of one tip under that pillar.")
    return f"""These post topics need another content pillar (it repeats another topic's pillar, or it is not
one of the pillars wanted for this run). {rule} Do not change the topics themselves.

## Topics to re-pair
{topics}

## Pillars to choose from and their tips (playbook)
{listed}

Answer with ONLY a JSON list, one object per topic:
[{{"n": 1, "pillar": "...", "tip": "exact tip title"}}]"""


def vary_pillars(topics: list[dict], items: list[dict], generate: Generator,
                 wanted: list[str] | None = None, forced: str | None = None) -> list[dict]:
    """Give every topic a pillar from `wanted` (default: all 4), a different one per topic
    (unless `forced`: then all topics use that pillar). A topic that repeats an earlier topic's
    pillar, or whose pillar is not wanted, is re-paired ONCE (one LLM call for all of them) with
    a free wanted pillar and its tip; the story is kept. If that fails, the topic keeps its pillar
    with a 'pillar_note'. No call when nothing needs fixing or no pillar is free."""
    wanted = wanted or list(PILLARS)
    tips = playbook_tips(items)
    used: list[str] = []  # pillars taken by earlier topics
    fix: list[dict] = []  # topics that need another pillar
    for topic in topics:
        pillar = topic.get("pillar", NOT_STATED)
        if pillar == NOT_STATED:
            continue
        if pillar not in wanted or (pillar in used and not forced):
            fix.append(topic)
        else:
            used.append(pillar)
    free = [p for p in wanted if p in tips and (forced or p not in used)]
    if not fix or not free:
        return topics
    answer = parse_json_list(generate(_repair_pillars_prompt(fix, free, items, forced)))
    by_number = {int(a["n"]): a for a in answer if str(a.get("n", "")).isdigit()}
    for n, topic in enumerate(fix, 1):
        choice = by_number.get(n, {})
        pillar = canonical_pillar(str(choice.get("pillar") or ""))
        tip = find_tip(tips, pillar, str(choice.get("tip") or "")) if pillar in free else None
        if tip:
            if not forced:
                free.remove(pillar)
            topic["original_pillar"] = topic["pillar"]
            topic["pillar"], topic["tip"] = pillar, tip["title"]
        else:
            reason = "not the forced pillar" if forced else (
                "same pillar as another topic" if topic["pillar"] in wanted else "not a preferred pillar this run")
            topic["pillar_note"] = f'{reason} ("{topic["pillar"]}"); re-pairing failed'
    return topics


def _by_history(topics: list[dict], history: dict[str, int] | None) -> list[dict]:
    """Least-used pillar first (stable, so without history the order is unchanged)."""
    if not history:
        return topics
    return sorted(topics, key=lambda t: history.get(t.get("pillar", ""), float("inf")))


def suggest_topics(kb: KnowledgeBase, generate: Generator = generate_text, count: int = 3,
                   history: dict[str, int] | None = None, pillar: str | None = None) -> list[dict]:
    """MONITOR: one LLM call -> `count` topic ideas from the approved KB only, each with a different
    playbook pillar (repeated pillars get one re-pairing call). Titles with a banned phrase get one
    automatic rewrite (one extra LLM call each).

    Pillar rotation: with a `history` (posts per pillar, see `pillar_history`) the least-used pillars
    are preferred and the least-used one comes first; `pillar` forces one pillar for every topic."""
    items = load_approved_items(kb)
    if not items:
        raise FileNotFoundError("No approved knowledge-base documents to build topics from.")
    forced = canonical_pillar(pillar) if pillar else None
    if pillar and not forced:
        raise ValueError(f"Unknown pillar: {pillar}. Choose from {list(PILLARS)}.")
    wanted = preferred_pillars(history, count, forced)
    raw = parse_json_list(generate(_topics_prompt(items, count, _rotation_rules(history, wanted, forced))))
    topics = [clean_topic(entry, items) for entry in raw if entry.get("title")][:count]
    topics = _by_history(vary_pillars(topics, items, generate, wanted, forced), history)
    phrases = all_banned_phrases(items)
    return [check_topic_banned(topic, phrases, generate) for topic in topics]


def run_case_collector() -> int:
    """Run src/case_collector.py; new cases are saved as drafts (unused until approved)."""
    return subprocess.run([sys.executable, "-m", "src.case_collector"], check=False).returncode


# ------------------------------------------------------------------------- BRIEF


def audience_from_kb(items: list[dict]) -> str:
    """The brand's audience line from the brand guidelines, or 'not stated'."""
    for item in items:
        match = re.search(r"\*\*Audience:\*\*\s*(.+)", item["text"])
        if match:
            return match.group(1).strip()
    return NOT_STATED


def bullets_under(items: list[dict], heading: str) -> list[str]:
    """The '- ' bullet list directly under a heading in the KB (e.g. the brand guidelines)."""
    for item in items:
        body = item.get("sections", {}).get(heading, "")
        bullets = re.findall(r"^\s*-\s+(.+)$", body, re.MULTILINE)
        if bullets:
            return [b.strip() for b in bullets]
    return []


def banned_phrases_from_kb(items: list[dict]) -> list[str]:
    """Bullet list under the brand guidelines' 'Banned words and phrases' heading."""
    return bullets_under(items, "Banned words and phrases")


def vague_headline_words(items: list[dict]) -> list[str]:
    """Words never allowed in slide titles ('### Vague words in headlines' in the brand guidelines)."""
    return bullets_under(items, "Vague words in headlines")


def generic_headline_labels(items: list[dict]) -> list[str]:
    """Label-only titles such as 'The Claim' ('### Generic headline labels' in the brand guidelines)."""
    return bullets_under(items, "Generic headline labels")


def all_banned_phrases(items: list[dict]) -> list[str]:
    """Brand-guideline banned phrases + the anti-slop phrases and openers in prompt_templates.py."""
    banned = banned_phrases_from_kb(items)
    for phrase in (*ANTI_SLOP_PHRASES, *BANNED_OPENERS):
        if phrase.lower() not in (b.lower() for b in banned):
            banned.append(phrase)
    return banned


def banned_pattern(phrase: str) -> re.Pattern:
    """Case-insensitive, whole-word start, '-' or space interchangeable, any ending
    ('hustle' also catches 'hustler' and 'hustling'; 'navigate' catches 'navigating';
    'six-figure' also catches 'six figures')."""
    parts = re.split(r"[\s\-]+", phrase.strip())
    if len(parts[-1]) > 3 and parts[-1].lower().endswith("e"):  # a dropped final 'e': navigate -> navigating
        parts[-1] = parts[-1][:-1]
    return re.compile(r"\b" + r"[\s\-]+".join(re.escape(p) for p in parts) + r"\w*", re.IGNORECASE)


def find_banned(text: str, phrases: list[str]) -> list[str]:
    """Banned phrases found in `text`, as written there (also inside hashtags: '#SideHustle')."""
    hits: list[str] = []
    tags = [t.lower() for t in re.findall(r"(?<![\w&])#\w+", text)]
    for phrase in phrases:
        hits += [m.group(0) for m in banned_pattern(phrase).finditer(text)]
        squashed = re.sub(r"[\s\-]+", "", phrase.lower())
        hits += [t for t in tags if squashed in t and not banned_pattern(phrase).search(t)]
    return hits


def what_did_not_work(item: dict | None) -> list[str]:
    """Sub-bullets under 'What was difficult or did not work' in a case file."""
    if not item:
        return []
    match = re.search(
        r"What was difficult or did not work:\*\*\s*\n((?:[ \t]+-.+\n?)+)", item["text"]
    )
    if not match:
        return []
    return [line.strip()[2:].strip() for line in match.group(1).splitlines() if line.strip()]


def _angle_prompt(title: str, items: list[dict]) -> str:
    """Prompt asking for angle + key fact + source for a free-text topic."""
    return f"""You plan content for The Know How.

## Approved Knowledge Base (the ONLY allowed source of facts)
{format_kb_for_llm(items)}

## Topic
{title}

Pick the key fact that best fits the topic, and the playbook pillar and tip that go with it.

{_fact_rules(items)}

Answer with ONLY a JSON list holding one object:
[{{"angle": "...", "key_fact": "...", "file": "...", "pillar": one of {list(PILLARS)}, "tip": "..."}}]
"""


def resolve_topic(topic: str | dict, items: list[dict], generate: Generator) -> dict:
    """Turn a topic (free text or a suggestion) into a cleaned topic dict."""
    if isinstance(topic, dict):
        kept = {k: topic[k] for k in ("banned_checked", "warning", "original_title",
                                       "original_pillar", "pillar_note") if k in topic}
        return {**clean_topic(topic, items), **kept}
    raw = parse_json_list(generate(_angle_prompt(topic, items)))
    return clean_topic({**(raw[0] if raw else {}), "title": topic}, items)


def render_brief(topic: dict, items: list[dict], template_name: str, platform: str) -> str:
    """Render the brief markdown (no LLM: every line comes from the KB or the topic)."""
    item = find_item(items, topic["source"]) if topic["source"] != NOT_STATED else None
    failures = what_did_not_work(item) or [NOT_STATED]
    banned = banned_phrases_from_kb(items) or [NOT_STATED]
    pillar, tip_title = topic.get("pillar", NOT_STATED), topic.get("tip", NOT_STATED)
    tip = find_tip(playbook_tips(items), pillar, tip_title) if pillar != NOT_STATED else None
    person = case_name(item) if item else ""
    who = person or "the person in the case"
    lines = [
        DRAFT_STATUS,
        "",
        f"# Brief: {topic['title']}",
        "",
        f"- **Date:** {date.today().isoformat()}",
        f"- **Persona / audience:** {audience_from_kb(items)}",
        f"- **Angle:** {topic['angle']}",
        f"- **Key fact:** {topic['key_fact']}",
        f"- **Source:** {topic['source']}",
        f"- **Pillar:** {pillar if tip else NOT_STATED}",
        f"- **Tip:** {tip['title'] if tip else NOT_STATED}",
        f"- **Tip source:** {'primary/' + PLAYBOOK_FILE if tip else NOT_STATED}",
        f"- **Template:** {template_name}",
        f"- **Platform:** {platform}",
        "",
        "## What didn't work (from the case)",
        *[f"- {f}" for f in failures],
        "",
        TIP_STEPS_HEADING,
        *([f"- {step}" for step in tip["steps"]] if tip else [f"- {NOT_STATED}"]),
        "",
        "## Banned phrases (do not use)",
        *[f"- {b}" for b in banned],
        "",
        "## Rules",
        "- Use only facts from the knowledge base. If a fact is missing, write \"not stated\".",
        "- Never invent numbers.",
        f"- The story and its numbers belong to {who} (the source file): tell it in the third person.",
        f"- The tip is our advice from the playbook: say it as \"we\" / \"our tip\", never as something {who} did.",
    ]
    return "\n".join(lines) + "\n"


def create_brief(
    topic: str | dict,
    kb: KnowledgeBase,
    template_name: str,
    platform: str,
    generate: Generator = generate_text,
) -> str:
    """BRIEF: build a markdown brief; facts not found in the KB become 'not stated'."""
    if template_name not in TEMPLATES:
        raise ValueError(f"Unknown template: {template_name}. Choose from {TEMPLATES}.")
    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform: {platform}. Choose from {PLATFORMS}.")
    items = load_approved_items(kb)
    resolved = check_topic_banned(resolve_topic(topic, items, generate), all_banned_phrases(items), generate)
    return render_brief(resolved, items, template_name, platform)


BANNED_LIST_HEADING = "## Banned phrases (do not use)"
TIP_STEPS_HEADING = "## Tip steps (from the playbook: our advice, not the case)"


def banned_in_brief(brief_text: str, kb: KnowledgeBase) -> list[str]:
    """Banned phrases used in a brief (its own 'do not use' list is skipped)."""
    head, _, rest = brief_text.partition(BANNED_LIST_HEADING)
    after_list = rest.split("\n## ", 1)[1] if "\n## " in rest else ""
    return find_banned(head + "\n" + after_list, all_banned_phrases(load_approved_items(kb)))


def topic_title(topic: str | dict) -> str:
    """Title of a topic given as text or as a suggestion dict."""
    return topic["title"] if isinstance(topic, dict) else topic


def brief_dir(title: str, day: date | None = None, root: Path | None = None) -> Path:
    """Folder for a topic's outputs: outputs/<YYYY-MM-DD>_<topic-slug>/."""
    return Path(root or OUTPUT_ROOT) / f"{(day or date.today()).isoformat()}_{slugify(title)}"


def save_brief(text: str, title: str, day: date | None = None, root: Path | None = None) -> Path:
    """Save the brief to outputs/<YYYY-MM-DD>_<topic-slug>/brief.md."""
    return save_output(text, brief_dir(title, day, root) / "brief.md")


# ---------------------------------------------------------------- HUMAN APPROVAL


def set_status(text: str, status_line: str) -> str:
    """Put `status_line` as the first line, replacing an existing first status line."""
    first, _, rest = text.partition("\n")
    if _STATUS_LINE.fullmatch(first.strip()):
        return f"{status_line}\n{rest}"
    return f"{status_line}\n\n{text}"


def approve_brief(path: Path) -> Path:
    """Mark a saved brief with `status: approved` at the top."""
    path.write_text(set_status(path.read_text(encoding="utf-8"), APPROVED_STATUS), encoding="utf-8")
    return path


def brief_is_approved(path: Path) -> bool:
    """True only if the brief's first line is `status: approved` (gate for next step)."""
    first_line = path.read_text(encoding="utf-8").partition("\n")[0]
    return is_approved(first_line)


# ----------------------------------------------------------------------- PUBLISH

POST_PLATFORMS = ("linkedin", "instagram")
FAILED_STATUS = "status: failed"
READY_STATUS = "status: ready"

LINKEDIN_FORMAT = """LinkedIn post format (all of these are checked automatically):
Write exactly this structure, each part separated by a blank line (it lands at about
150-180 words; aim for about 160 words, minimum 120, maximum 200, not counting the
disclaimer and hashtags):

<HOOK: one sentence, max 15 words, with a real number in digits from the brief's source file>

<STORY: exactly 2 sentences, 10 to 16 words each: what happened in the person's case, in the
third person, with their name; their facts only>

<LESSON: exactly 2 sentences, 10 to 16 words each: what we take from the story, in our voice ("we")>

<TIP INTRO: one short line that ends with a colon, e.g. "Our tip, if you want to try this:">

1. <STEP: 1 or 2 sentences an action the reader can take, from the brief's tip steps>

2. <STEP: same rules>

3. <STEP: optional third step, same rules>

<REALITY CHECK: exactly 2 sentences, 10 to 16 words each: the honest detail about effort, time
or what did not work, from the case (attributed to the person) or from the tip's limits>

<one question to the reader>

<the disclaimer>

Cover: <the headline of the cover image: max 6 words, see "Cover headline" below>

Rules:
- Every part above is required (the third step is optional); do not merge, drop or reorder parts.
- The steps talk to the reader ("Write down...", "Ask..."). They never name the person in the case.
- No paragraph has more than 3 sentences.
- At most 3 hashtags, all on one line after the disclaimer.
- The very last line is "Cover: " + the cover headline. It is not part of the post text.
- The last body line is ONE question to the reader (ending with "?").
- Then, on its own line, the disclaimer exactly as written below.
- No "Visual:" lines, no emojis, no headings, no markdown bold."""

INSTAGRAM_FORMAT = """Instagram carousel format (all of these are checked automatically):
This layout overrides the template: use the template only for the angle of the lesson.
Write exactly this skeleton, plain text, no markdown, no headings:

Slide 1: <headline, max 6 words>
<slide text, max 25 words>
Icon: <one icon name from the icon list below>
Visual: <a generic scene: anonymous hands, a desk with notes, a product mock-up>
Proof: <OPTIONAL, see below>

Slide 2: <headline>
<text>
Icon: <icon name>
Visual: <generic scene>

... and so on up to Slide 7 ...

Caption: <caption text>

Slide roles (same order as every post: hook, story, lesson, tip, reality check, question):
- Slide 1 HOOK (cover): its TEXT (not its headline) uses a real number written in digits, copied from the
  brief's source file; its headline is words only.
- Slide 2 STORY: what happened to the person, in the third person, with their name; their facts only.
- Slide 3 LESSON: what we take from the story, in our voice ("we").
- Slide 4 TIP, first step: the text starts with "Our tip, step 1:" and gives one action for the reader.
  The headline states the action (e.g. "List the questions you get"). Never write the step label as the
  headline: "Slide 4: Our tip, step 1:" is wrong; "Slide 4: List the questions you get" is right.
- Slide 5 TIP, next step: the text starts with "Step 2:" (add "Step 3:" in the same text if the tip has
  a third step). The headline states the action. Steps never name the person in the case.
- Slide 6 REALITY CHECK (shown on a terracotta background): the honest detail about effort, time or
  what did not work. Its headline states that detail itself (e.g. "Content took most of his time"),
  never "Reality check".
- Slide 7 QUESTION: the headline is a short question to the reader or states the lesson
  (e.g. "Which question do you answer most?"), never "Takeaway" or "Key takeaway"; the text is one
  sentence, then the disclaimer exactly as written below (it does not count towards the 25 words),
  and its own "Icon:" and "Visual:" lines like every other slide.

Rules:
- Exactly 7 slides, numbered "Slide 1:" to "Slide 7:", each with a title, text, an "Icon:" line
  and a "Visual:" line.
- "Visual:" lines never name a person and never ask for a photo, portrait or likeness of anyone.
- "Proof:" is an optional small line at the bottom of a story slide (at most 2 in the carousel), e.g.
  "Proof: 6,000+ products · 50+ countries": max 8 words, only numbers copied exactly from the brief's
  source case file, and never a number already in that slide's headline or text. Leave it out if unsure.
- After the slides:
    Caption: <max 80 words, exactly one question, at most 5 hashtags at the end>"""

PLATFORM_FORMATS = {"linkedin": LINKEDIN_FORMAT, "instagram": INSTAGRAM_FORMAT}


def brief_field(brief_text: str, name: str) -> str:
    """Value of a '- **Name:** value' line in a brief, or ''."""
    match = re.search(rf"\*\*{re.escape(name)}:\*\*\s*(.+)", brief_text)
    return match.group(1).strip() if match else ""


def platforms_for(platform: str) -> tuple[str, ...]:
    """'both' -> ('linkedin', 'instagram'); otherwise the platform itself."""
    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform: {platform}. Choose from {PLATFORMS}.")
    return POST_PLATFORMS if platform == "both" else (platform,)


def _publish_prompt(
    brief_text: str,
    items: list[dict],
    platform: str,
    fix_instructions: str = "",
    previous_draft: str = "",
    revision: str = "",
) -> str:
    """Prompt for one platform's post from the approved brief, template and approved KB.
    `revision` (from `_revision_block`) turns it into an ITERATE prompt: same rules, one post to change."""
    template_name = brief_field(brief_text, "Template")
    template = load_template(template_name if template_name in TEMPLATES else TEMPLATES[0])
    banned = all_banned_phrases(items)
    fix = ""
    if fix_instructions:
        fix = f"""
## Your previous draft FAILED the hype check. Rewrite it and fix every problem below.
{fix_instructions}

### Previous draft
{previous_draft}
"""
    return f"""You write content for The Know How, a personal brand.

## Approved Knowledge Base (the ONLY allowed source of facts)
{format_kb_for_llm(items)}

## Approved brief (follow it: angle, key fact, source, what didn't work)
{brief_text}

## Template structure (order of ideas)
{template}

## Content model: STORY + PRACTICAL TIP
Every post follows this order: Hook (a real fact from the case) -> Lesson -> Tip (2-3 concrete steps)
-> Reality check -> Question + the exact disclaimer.
- The STORY is someone else's: tell it in the third person with the person's name, using only the
  facts and numbers of the brief's source file. Never tell it as ours.
- The TIP is our advice: build it on the brief's "Tip steps (from the playbook)", in our voice
  ("our tip", "we would"). You may shorten or adapt the steps for this story, but add no numbers,
  prices, timeframes or income figures to them, and never say the person followed our tip.
{_tip_marker(platform)}

## Rules
- Build the post on the brief's key fact and source file. Name the person once, in words.
- Never merge two facts into one sentence about cause or time. Each number keeps its own context
  from the case file. Wrong: "Alex earned $2,000 a month in just five weeks" (the file says
  "$2,000 revenue per month" and, separately, "about five weeks until first client, $1,600 in
  total that month"). Right: "Alex found his first client after about 5 weeks." (numbers in digits)
- Every number (including %, $ and €) must be copied from the knowledge base or the brief.
  If you really need a rough figure, write "(estimate)" right after it. Never invent numbers.
- Include one honest detail about effort, time or what did not work (see the brief).
- Write as The Know How ("we"); do not tell someone else's story as ours.
- Never turn a case's result into a promise to the reader. Results stay attributed to the
  person ("Alex earned $2,000 a month"), never "you can earn $2,000", "your income could reach..."
  or "templates can lead to earning $2,000 monthly".
- Never start with: {", ".join(f'"{o}"' for o in BANNED_OPENERS)}.
- Never use these words or phrases (any case), also not in titles or hashtags,
  even if the brief's title uses one: {", ".join(f'"{b}"' for b in banned)}.
- Disclaimer, word for word:
{brand_disclaimer(items)}

## {PLATFORM_FORMATS[platform]}
{_headline_rules(items) if platform == "instagram" else _cover_rules(items)}
{revision}{fix}
Answer with ONLY the post text, nothing before or after it."""


def _tip_marker(platform: str) -> str:
    if platform == "instagram":
        return ('- These parts map onto the 7 slides of the carousel format below (slide roles); never write\n'
                '  paragraphs or a numbered list. Make the switch visible: slide 4\'s text starts with\n'
                '  "Our tip, step 1:" and slide 5\'s with "Step 2:".')
    return ('- Make the switch visible: the tip starts with its own line, e.g. "Our tip, if you want to try this:",\n'
            '  followed by the numbered steps.')


def _icon_rules() -> str:
    """The icon allowlist from config/brand.json, for the 'Icon:' line of each slide."""
    icons = icon_allowlist()
    if not icons:
        return ""
    listed = "\n".join(f"  - {name}: {use}" for name, use in icons.items())
    return f"""
Icons (the "Icon:" line of each slide, checked automatically):
- Write exactly one name from this list, the one that best matches the slide's headline.
  Use the name as written; never invent another icon.
{listed}"""


def _cover_rules(items: list[dict]) -> str:
    """The LinkedIn cover headline: the same rules as a carousel slide headline."""
    vague = ", ".join(f'"{w}"' for w in vague_headline_words(items))
    labels = ", ".join(f'"{w}"' for w in generic_headline_labels(items))
    return f"""
Cover headline (the "Cover:" line, checked automatically; drawn big on the cover image):
- A headline, not the first sentence of the post: max 6 words, an insight, a tension or an honest truth
  from the story. Style: "She kept her day job.", "The first year was the slow part."
- Words only: no digits, no $, €, £ or %.
- Never these vague words: {vague}.
- Never a label on its own or a label with a colon: {labels}, "Our tip, step 1:".
- Results stay attributed to the person, never "you can earn".
"""


def _headline_rules(items: list[dict]) -> str:
    """Slide-title rules for the carousel; word lists come from the brand guidelines."""
    vague = ", ".join(f'"{w}"' for w in vague_headline_words(items))
    labels = ", ".join(f'"{w}"' for w in generic_headline_labels(items))
    return f"""
Headlines (the text after "Slide N:", checked automatically):
- Headlines are WORDS: an insight, a tension or an honest truth from the story. Max 6 words.
  Style: "The first year was the slow part.", "She kept her day job.", "Nobody mentions the SEO part."
- Headlines contain NO numbers at all (no digits, no $, €, £ or %): not alone, not at the start,
  not in the middle. Wrong: "He earned $2,000 a month" over a text with $2,000. Right: "The money came
  slowly" over "Alex earned $2,000 revenue per month." The number belongs in the slide text, once.
- Never these vague words: {vague}.
- Never a label on its own: {labels}.
- Never a step label as the headline ("Our tip, step 1:", "Step 2:"): the label starts the slide TEXT.
- A number appears at most ONCE per slide: never in both the headline and the text (or the proof line).
- Results stay attributed to the person ("Alex earned $2,000 a month"), never "you can earn".
{_icon_rules()}"""


def strip_fences(text: str) -> str:
    """Remove a surrounding ``` code fence from an LLM answer."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def publish_post(
    brief_path: Path,
    kb: KnowledgeBase,
    platform: str,
    generate: Generator = generate_text,
    fix_instructions: str = "",
    previous_draft: str = "",
) -> str:
    """PUBLISH: one LLM call -> one post for `platform` ('linkedin' or 'instagram').

    Refuses to run unless the brief's first line is `status: approved`.
    """
    if platform not in POST_PLATFORMS:
        raise ValueError(f"Unknown post platform: {platform}. Choose from {POST_PLATFORMS}.")
    if not brief_is_approved(brief_path):
        raise PermissionError(f"Brief is not approved (first line must be '{APPROVED_STATUS}'): {brief_path}")
    items = load_approved_items(kb)
    brief_text = brief_path.read_text(encoding="utf-8")
    prompt = _publish_prompt(brief_text, items, platform, fix_instructions, previous_draft)
    return strip_fences(generate(prompt)) + "\n"


# ----------------------------------------------------------------------- ITERATE


def _revision_structure(platform: str) -> str:
    """The structure a revision must keep, with the length limits of the hype check."""
    from .hype_check import CAPTION_MAX_WORDS, LINKEDIN_WORDS, SLIDE_COUNT, SLIDE_TEXT_MAX_WORDS

    if platform == "instagram":
        return (f"- Keep the structure: exactly {SLIDE_COUNT} slides in the same roles (hook → story → tip steps on\n"
                f"  slides 4 and 5 → reality check → closing question on slide {SLIDE_COUNT} with the exact disclaimer),\n"
                f"  then the caption. Keep each slide text at most {SLIDE_TEXT_MAX_WORDS} words and the caption at most "
                f"{CAPTION_MAX_WORDS} words.")
    low, high = LINKEDIN_WORDS
    return ("- Keep the structure, each part its own paragraph: hook → story → lesson → tip intro and numbered\n"
            "  steps → reality check → the closing question ON ITS OWN LINE → the exact disclaimer → hashtags →\n"
            "  the \"Cover:\" line last (keep it word for word unless the feedback is about the cover).\n"
            "  Never merge the question into the reality check or into the disclaimer.\n"
            f"- Keep the length between {low} and {high} words (disclaimer and hashtags not counted). A change of tone\n"
            "  rewords sentences; it does not add or remove parts.")


_QUESTION_SPLIT = re.compile(r"(?<=[.!])\s+(?=[^.!?]*\?\s*$)")


def keep_closing_lines(text: str, disclaimer: str) -> str:
    """LinkedIn: the closing question on its own paragraph and the exact disclaimer on its own last line
    (hashtags may follow). Fixes a revision that merged them; anything else is left as it is."""
    if not disclaimer.strip():
        return text
    lines = text.strip().splitlines()
    tags, cover = [], ""
    while lines and (not lines[-1].strip() or re.fullmatch(r"\s*(#\w+\s*)+", lines[-1])
                     or re.match(r"^\s*[*_]*cover\b[^:\n]*:", lines[-1], re.IGNORECASE)):
        line = lines.pop().strip()
        if line.lower().lstrip("*_").startswith("cover"):
            cover = line
        elif line:
            tags.insert(0, line)
    body = "\n".join(lines).rstrip()
    found = list(re.finditer(r"\s+".join(map(re.escape, disclaimer.split())), body))
    if not found or body[found[-1].end():].strip():
        return text  # no exact disclaimer, or text after it: the hype check reports it
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body[:found[-1].start()].strip()) if p.strip()]
    if paragraphs and paragraphs[-1].endswith("?"):
        parts = _QUESTION_SPLIT.split(" ".join(paragraphs[-1].split()), maxsplit=1)
        if len(parts) == 2:
            paragraphs[-1:] = parts
    end = ("\n\n" + " ".join(tags) if tags else "") + ("\n\n" + cover if cover else "")
    return "\n\n".join([*paragraphs, disclaimer.strip()]) + end + "\n"


def _revision_block(post_text: str, feedback: str, platform: str) -> str:
    name = PLATFORM_NAMES.get(platform, platform)
    return f"""
## REVISION: change the current post so it follows the human feedback
This is not a new post. Start from the current post below.
- Change ONLY what the feedback asks for; keep every other line word for word
  (same order, same slide numbers, same Icon: and Visual: lines unless the feedback is about them).
{_revision_structure(platform)}
- The feedback may cover several platforms. This is the {name} post: apply only the parts that
  fit it (e.g. "slide 1" is about the Instagram carousel) and ignore the rest.
- All the rules above still apply and win over the feedback. If the feedback asks for something
  they forbid (an invented number, a promise to the reader, a banned word, a label headline,
  a changed disclaimer), do not do that part.
- If the feedback asks for another person's story, use only that person's file from the knowledge
  base: their name, their numbers, their "what did not work". Do not mix in the first person's facts.
- Keep the {name} format above exactly (structure, slide count, disclaimer word for word).

### Current post (the version to revise)
{post_text.strip()}

### Human feedback
{feedback.strip()}
"""


def revise_post(
    post_text: str,
    feedback: str,
    brief_path: Path,
    kb: KnowledgeBase,
    platform: str,
    generate: Generator = generate_text,
    fix_instructions: str = "",
    previous_draft: str = "",
) -> str:
    """ITERATE: one LLM call -> the post revised to follow `feedback`, with the PUBLISH rules
    (approved KB only, no invented numbers, no merged facts, no income promises, no label
    headlines, exact disclaimer). Refuses an unapproved brief, like `publish_post`."""
    if platform not in POST_PLATFORMS:
        raise ValueError(f"Unknown post platform: {platform}. Choose from {POST_PLATFORMS}.")
    if not brief_is_approved(brief_path):
        raise PermissionError(f"Brief is not approved (first line must be '{APPROVED_STATUS}'): {brief_path}")
    if not feedback.strip():
        raise ValueError("Feedback is empty: nothing to revise.")
    items = load_approved_items(kb)
    brief_text = brief_path.read_text(encoding="utf-8")
    current = re.sub(r"\Astatus:[^\n]*\n+", "", post_text.lstrip())  # the status line is not part of the post
    prompt = _publish_prompt(brief_text, items, platform, fix_instructions, previous_draft,
                             revision=_revision_block(current, feedback, platform))
    revised = strip_fences(generate(prompt)) + "\n"
    return keep_closing_lines(revised, brand_disclaimer(items)) if platform == "linkedin" else revised


_FRONT_NAME = re.compile(r"^name:\s*(.+)$", re.MULTILINE)


def case_name(item: dict) -> str:
    """The `name:` of a case file's front matter, without "(...)" notes; '' if none."""
    match = _FRONT_NAME.search(item["text"])
    return re.sub(r"\(.*?\)", "", match.group(1)).strip() if match else ""


def _names_in(text: str, item: dict) -> bool:
    name = case_name(item)
    parts = [name] + [w for w in name.split() if w[:1].isupper() and len(w) >= 3] if name else []
    return any(re.search(rf"\b{re.escape(p)}\b", text) for p in parts)


def story_items(brief_text: str, items: list[dict], post_text: str = "") -> list[dict]:
    """The case file(s) a post is about: the brief's source, unless the post names another
    person and not the brief's one (feedback like "use Simi's story instead"). [] if unknown."""
    source = brief_field(brief_text, "Source")
    brief_item = find_item(items, source) if source and source != NOT_STATED else None
    if post_text:
        if brief_item and _names_in(post_text, brief_item):
            return [brief_item]
        named = [i for i in items if is_fact_source(i) and case_name(i) and _names_in(post_text, i)]
        if named:
            return named
    return [brief_item] if brief_item else []


def version_label(attempt: int, round_no: int = 1) -> str:
    """Round 1: 0 -> 'v1', 1 -> 'v1b', 2 -> 'v1c'. Round 2 (first feedback): 'v2', 'v2b', ..."""
    return f"v{round_no}" if attempt == 0 else f"v{round_no}{chr(ord('a') + attempt)}"


_VERSION = re.compile(r"_v(\d+)[a-z]?\.md$")


def version_round(path: Path | str) -> int:
    """'linkedin_v2b.md' -> 2; 1 if the name has no version."""
    match = _VERSION.search(Path(path).name)
    return int(match.group(1)) if match else 1


def save_post(text: str, run_dir: Path, platform: str, attempt: int, round_no: int = 1) -> Path:
    """Save to <run_dir>/<platform>_<version>.md. Never overwrites an existing file."""
    path = Path(run_dir) / f"{platform}_{version_label(attempt, round_no)}.md"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    return save_output(text, path)


def mark_post(path: Path, status_line: str) -> Path:
    """Set the post's first line to `status_line` (failed / ready); the text below is kept."""
    path.write_text(set_status(path.read_text(encoding="utf-8"), status_line), encoding="utf-8")
    return path
