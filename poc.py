"""PoC - The Know How AI Content Creator.

Reads the knowledge base (brand guidelines + approved case studies) and asks
the LLM for the same content in two formats:
  - a LinkedIn post        -> outputs/post_A_linkedin.md
  - an Instagram carousel  -> outputs/post_A_instagram.md

Usage:
    python poc.py                 # both platforms
    python poc.py linkedin        # only LinkedIn
    python poc.py instagram       # only Instagram
"""
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

ENV_FILE = Path(__file__).with_name(".env")
load_dotenv(dotenv_path=ENV_FILE, override=True)  # reads the API keys from this project's .env

KB = Path("knowledge_base")

# Which AI to use: LLM_PROVIDER=anthropic or openai (default: openai)
PROVIDER = os.getenv("LLM_PROVIDER", "openai").strip().lower()
DEFAULT_MODELS = {"anthropic": "claude-opus-5-5", "openai": "gpt-4o-mini"}
KEY_NAMES = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
MODEL = os.getenv("LLM_MODEL") or os.getenv("WRITER_MODEL") or DEFAULT_MODELS.get(PROVIDER, "")

# The topic is the same for both platforms; only the format changes.
TOPIC = (
    "3 product ideas an HR professional could create from their experience "
    "to earn extra money."
)

# Rules that apply to both platforms
COMMON_RULES = """- Write as The Know How, in a warm first-person voice ("we").
- The case studies are about other people: name the person, never present it as
  our own story, and mention the source in one short line.
- Include what was difficult or did not work in the story (e.g. more than a year
  to reach her first $1,000 months).
- For each of the 3 ideas give: the product, who it is for, rough effort in hours,
  a realistic price range, and one way to test demand BEFORE building it.
- Use ONLY numbers that appear in the case studies. If you need a number that is
  not there, write "estimate" next to it. Never invent sales or income.
- Never use the banned phrases.
- Visuals must be generic: anonymous people, hands, desks, notes, simple product
  mock-ups. Never suggest a photo, portrait or likeness of a real, named person
  (including anyone from the case studies)."""

# Format rules per platform
PLATFORMS = {
    "linkedin": {
        "task": f"Write a LinkedIn post with {TOPIC}",
        "format": """- Line 1 is a hook: one short, surprising sentence using a real number.
- Tell the story in 3-4 short lines, then the 3 ideas.
- Maximum 220 words. Short paragraphs. Maximum 3 hashtags, at the end.
- End with one question to the reader, then the mandatory disclaimer, word for word.""",
        "output": "outputs/post_A_linkedin.md",
    },
    "instagram": {
        "task": f"Write an Instagram carousel with {TOPIC}",
        "format": """- Exactly 7 slides, written as "Slide 1:", "Slide 2:" ... "Slide 7:".
- Each slide: a short title (max 6 words) + max 25 words of text.
  The text must be readable on a phone: simple words, no long sentences.
- Slide 1: the hook, a surprising real number that makes people swipe.
- Slide 2: the real story in short (who, what, the honest difficulty).
- Slides 3-5: one product idea per slide (product, for whom, effort, price, how to test).
- Slide 6: the honest reality check (what it really takes).
- Slide 7: a call to action (save / share / comment) + the mandatory disclaimer, word for word.
- For each slide, add one line "Visual:" with a simple, generic idea for the image
  (no real or named person, never "a photo of <name>").
- After the slides, write "Caption:" with a caption of max 80 words, ending with
  one question and max 5 hashtags.""",
        "output": "outputs/post_A_instagram.md",
    },
}


def read_file(name: str) -> str:
    """Return the text of one knowledge base file."""
    return (KB / name).read_text(encoding="utf-8")


def approved_cases() -> str:
    """Join all case studies marked `status: approved` (drafts are ignored)."""
    texts = [
        f.read_text(encoding="utf-8")
        for f in sorted((KB / "secondary/case_studies").glob("*.md"))
        if re.search(r"^status:\s*approved\s*$", f.read_text(encoding="utf-8"), re.MULTILINE)
    ]
    if not texts:
        raise SystemExit("No approved case studies yet. Review a draft and set status: approved.")
    return "\n\n".join(texts)


def build_prompt(platform: str) -> str:
    """Put the knowledge base context and the platform rules into one prompt."""
    p = PLATFORMS[platform]
    return f"""You write content for The Know How, a personal brand.

## Brand guidelines (follow them strictly)
{read_file("primary/brand_guidelines.md")}

## Real stories - public case studies (use at least one real number from here)
{approved_cases()}

## Task
{p["task"]}

## Rules for all content
{COMMON_RULES}

## Format for {platform.capitalize()}
{p["format"]}
"""


def make_client():
    """Create the client for the chosen provider, checking its API key first."""
    if PROVIDER not in KEY_NAMES:
        raise SystemExit(f"Unknown LLM_PROVIDER: {PROVIDER!r}. Use: anthropic or openai")
    key_name = KEY_NAMES[PROVIDER]
    api_key = os.getenv(key_name)
    if not api_key:
        raise SystemExit(f"{key_name} was not found. Add it to {ENV_FILE} or export it in the shell.")
    if PROVIDER == "anthropic":
        from anthropic import Anthropic
        return Anthropic(api_key=api_key)
    from openai import OpenAI
    return OpenAI(api_key=api_key)


def ask(client, prompt: str) -> str:
    """Send one prompt to the chosen provider and return the text answer."""
    if PROVIDER == "anthropic":
        response = client.messages.create(
            model=MODEL,
            max_tokens=4000,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(b.text for b in response.content if b.type == "text")
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content


def generate(client, platform: str) -> None:
    """Generate the content for one platform, print it and save it."""
    text = ask(client, build_prompt(platform))
    out = Path(PLATFORMS[platform]["output"])
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"\n===== {platform.upper()} =====\n{text}\n\nSaved to {out}")


def main() -> None:
    # Ignore flags like the "--f=...json" that Jupyter adds when run in a notebook
    chosen = [a for a in sys.argv[1:] if not a.startswith("-")] or list(PLATFORMS)
    unknown = [c for c in chosen if c not in PLATFORMS]
    if unknown:
        raise SystemExit(f"Unknown platform: {unknown}. Use: {', '.join(PLATFORMS)}")
    client = make_client()
    print(f"Using {PROVIDER} / {MODEL}")
    for platform in chosen:
        generate(client, platform)


if __name__ == "__main__":
    main()
