"""Content pipeline (FR-006): document -> monitor -> brief -> publish -> iterate.

Implemented here: MONITOR (suggest_topics) and BRIEF (create_brief + approval).
Publish, hype check, images and iterate are not built yet.
"""

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Callable

from .case_collector import slugify
from .knowledge_base import KnowledgeBase, is_approved
from .llm_integration import generate_text, save_output
from .prompt_templates import DEFAULT_TEMPLATE_MAP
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
# Writing rules, not facts: never used as the source of a topic's key fact.
RULES_FILES = ("brand_guidelines",)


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


def _normalise(text: str) -> str:
    """Lower-case, drop markdown bold/quotes, collapse spaces, trim end punctuation."""
    text = re.sub(r"[*\"“”]", "", text).lower()
    return re.sub(r"\s+", " ", text).strip().rstrip(".;:,").strip()


def numbers_in_source(text: str, source_text: str) -> bool:
    """True if every number in `text` also appears in the source."""
    return all(num in source_text for num in _NUMBER.findall(text))


def is_grounded(fact: str, source_text: str) -> bool:
    """True if the fact is copied word for word (ignoring case/spacing) from the source."""
    fact_norm = _normalise(fact)
    if not fact_norm or fact_norm == NOT_STATED:
        return False
    return fact_norm in _normalise(source_text)


def is_fact_source(item: dict) -> bool:
    """False for writing-rules files (brand guidelines): they hold rules, not story facts."""
    return not any(name in item["path"] for name in RULES_FILES)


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
- No generic advice ("it can be hard", "success takes time")."""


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


def _topics_prompt(items: list[dict], count: int) -> str:
    """Prompt asking for topic ideas built only from the approved KB."""
    return f"""You plan content for The Know How, a personal brand.

## Approved Knowledge Base (the ONLY allowed source of facts)
{format_kb_for_llm(items)}

## Task
Suggest {count} different post topics, each built on a DIFFERENT key fact.

{_fact_rules(items)}

Shape of a good angle (fill it only with facts from the files):
"<person> <key fact>, but <something from the same file that was hard or did not work>."

Answer with ONLY a JSON list, no other text. Each item:
{{"title": "short topic title",
  "angle": "...",
  "key_fact": "...",
  "file": "...",
  "template": one of {list(TEMPLATES)}}}
"""


def clean_topic(raw: dict, items: list[dict]) -> dict:
    """Normalise one suggested topic and blank any fact we cannot find in the KB."""
    topic = {key: str(raw.get(key) or "").strip() for key in ("title", "angle", "key_fact", "template")}
    path = str(raw.get("file") or raw.get("source") or "").strip()
    item = find_item(items, path) if path else None
    if not item or not is_fact_source(item) or not is_grounded(topic["key_fact"], item["text"]):
        item = find_item_with_fact(items, topic["key_fact"])  # LLM named the wrong file
    topic["source"] = item["path"] if item else NOT_STATED
    if not item:
        topic["key_fact"] = NOT_STATED
    if not topic["angle"] or (item and not numbers_in_source(topic["angle"], item["text"])):
        topic["angle"] = NOT_STATED  # empty, or uses a number that is not in the source
    if topic["template"] not in TEMPLATES:
        topic["template"] = TEMPLATES[0]
    return topic


def suggest_topics(kb: KnowledgeBase, generate: Generator = generate_text, count: int = 3) -> list[dict]:
    """MONITOR: one LLM call -> `count` topic ideas from the approved KB only."""
    items = load_approved_items(kb)
    if not items:
        raise FileNotFoundError("No approved knowledge-base documents to build topics from.")
    raw = parse_json_list(generate(_topics_prompt(items, count)))
    topics = [clean_topic(entry, items) for entry in raw if entry.get("title")]
    return topics[:count]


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


def banned_phrases_from_kb(items: list[dict]) -> list[str]:
    """Bullet list under the brand guidelines' 'Banned words and phrases' heading."""
    for item in items:
        body = item.get("sections", {}).get("Banned words and phrases", "")
        phrases = re.findall(r"^\s*-\s+(.+)$", body, re.MULTILINE)
        if phrases:
            return [p.strip() for p in phrases]
    return []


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

Pick the key fact that best fits the topic.

{_fact_rules(items)}

Answer with ONLY a JSON list holding one object:
[{{"angle": "...", "key_fact": "...", "file": "..."}}]
"""


def resolve_topic(topic: str | dict, items: list[dict], generate: Generator) -> dict:
    """Turn a topic (free text or a suggestion) into a cleaned topic dict."""
    if isinstance(topic, dict):
        return clean_topic(topic, items)
    raw = parse_json_list(generate(_angle_prompt(topic, items)))
    return clean_topic({**(raw[0] if raw else {}), "title": topic}, items)


def render_brief(topic: dict, items: list[dict], template_name: str, platform: str) -> str:
    """Render the brief markdown (no LLM: every line comes from the KB or the topic)."""
    item = find_item(items, topic["source"]) if topic["source"] != NOT_STATED else None
    failures = what_did_not_work(item) or [NOT_STATED]
    banned = banned_phrases_from_kb(items) or [NOT_STATED]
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
        f"- **Template:** {template_name}",
        f"- **Platform:** {platform}",
        "",
        "## What didn't work (from the case)",
        *[f"- {f}" for f in failures],
        "",
        "## Banned phrases (do not use)",
        *[f"- {b}" for b in banned],
        "",
        "## Rules",
        "- Use only facts from the knowledge base. If a fact is missing, write \"not stated\".",
        "- Never invent numbers.",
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
    return render_brief(resolve_topic(topic, items, generate), items, template_name, platform)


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
