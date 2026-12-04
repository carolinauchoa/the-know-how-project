from pathlib import Path
from src.document_processor import read_text
from src.knowledge_base import KnowledgeBase

TEMPLATES_DIR = Path("templates")

# Anti-slop rules: used in the prompt below and checked by src/hype_check.py.
BANNED_OPENERS = ("Did you know", "In today's fast-paced world", "Picture this")
ANTI_SLOP_PHRASES = (
    "highlights a significant opportunity",
    "at an all-time high",
    "Before diving in",
    "leverage their skills",
    "game-changer",
    "unlock",
    "navigate",
    "tailored solutions",
    "ongoing revenue",
)


DISCLAIMER_SECTION = "Our disclaimer"


class MissingDisclaimerError(ValueError):
    """brand_guidelines.md has no disclaimer: we stop instead of using other wording."""


def brand_disclaimer(items: list[dict]) -> str:
    """The exact disclaimer: the '>' quote under '## Our disclaimer' in brand_guidelines.md.

    This is the ONLY source of the disclaimer. Raises MissingDisclaimerError if it is missing.
    """
    for item in items:
        body = item.get("sections", {}).get(DISCLAIMER_SECTION, "")
        quote = " ".join(line.lstrip("> ").strip() for line in body.splitlines() if line.startswith(">"))
        if quote.strip():
            return quote.strip()
    raise MissingDisclaimerError(
        "No disclaimer found. Add it to knowledge_base/primary/brand_guidelines.md under "
        f"'## {DISCLAIMER_SECTION}' as a quoted line ('> ...'). Nothing was generated."
    )


def _quoted(phrases: tuple[str, ...]) -> str:
    return ", ".join(f'"{p}"' for p in phrases)


DEFAULT_TEMPLATE_MAP = {
    "claim_vs_reality": "claim_vs_reality_carousel.md",
    "bias_breakdown": "bias_breakdown.md",
    "trade_off_card": "trade_off_card.md",
}


def _format_collection_items(collection_payload: dict) -> str:
    """Turn loaded KB collection items into readable Markdown blocks."""
    items = collection_payload.get("items", [])
    if not items:
        return "(No documents found in this collection.)"

    blocks: list[str] = []
    for item in items:
        path = item.get("path", "unknown")
        content = item.get("text", "")
        blocks.append(f"### Source: {path}\n{content}")
    return "\n\n".join(blocks)


def load_template(template_name: str, templates_dir: Path = TEMPLATES_DIR) -> str:
    """Load a template by key (e.g. 'trade_off_card') or filename."""
    filename = DEFAULT_TEMPLATE_MAP.get(template_name, template_name)
    return read_text(templates_dir / filename)


def build_prompt(
    request: str,
    *,
    template_name: str = "trade_off_card",
    kb: KnowledgeBase | None = None,
    templates_dir: Path = TEMPLATES_DIR,
) -> str:
    """Inject Primary + Secondary KB context, template, and anti-slop voice rules."""
    knowledge_base = kb or KnowledgeBase()
    primary = knowledge_base.load_collection("primary")
    secondary = knowledge_base.load_collection("secondary")
    template_text = load_template(template_name, templates_dir=templates_dir)

    disclaimer = brand_disclaimer(primary["items"])
    primary_text = _format_collection_items(primary)
    secondary_text = _format_collection_items(secondary)

    return f"""You write content for The Know How, a personal brand.

## Primary Knowledge Base (Brand Guidelines & Internal Stories - follow strictly)
{primary_text}

## Secondary Knowledge Base (External Case Studies & Reference Material)
{secondary_text}

## Selected Template Structure
{template_text}

## Task
{request}

## Brand Voice & Anti-Slop Rules (STRICT)
- Write as The Know How in a warm first-person voice ("we", "our"). Never lecture the reader as "you" throughout the post.
- Ground the post in at least one real detail or case study from the Primary or Secondary Knowledge Base above. Name the person or source in one short line—never invent statistics or claim someone else's story as our own.
- NEVER open with {_quoted(BANNED_OPENERS)}, or a generic question. Start with one concrete, surprising observation or real number from the Knowledge Base.
- NEVER use unverified percentages or dollar ranges unless they appear verbatim in the Knowledge Base above. If mentioning a rough figure, write "(estimate)" right next to it.
- BANNED AI SLOP PHRASES: {_quoted(ANTI_SLOP_PHRASES)}.
- Show real friction or trade-offs (time lost, slow traction, what fails first) instead of hype.
- If you suggest visuals, keep them generic (anonymous people, desks, notes, product mock-ups). Never suggest a photo or likeness of a real, named person, including anyone from the case studies.
- Keep the entire post under 200 words, with short 1–2 sentence paragraphs.
- End with one specific question to the reader, followed on a new line by this exact disclaimer, word for word:
{disclaimer}
"""