"""PoC - The Know How AI Content Creator.

Reads two knowledge base files, adds them to a prompt and asks the LLM
for one LinkedIn post (Post A). Saves it to outputs/post_A_v2.md.
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # reads OPENAI_API_KEY from the .env file

KB = Path("knowledge_base")
# The request must match the story in team_stories.md (here: an HR professional)
REQUEST = (
    "Write a LinkedIn post with 3 product ideas an HR professional could "
    "create from their experience to earn extra money."
)


def read_file(name: str) -> str:
    """Return the text of one knowledge base file."""
    return (KB / name).read_text(encoding="utf-8")


def build_prompt() -> str:
    """Put the knowledge base context and the request into one prompt."""
    return f"""You write content for The Know How, a personal brand.

## Brand guidelines (follow them strictly)
{read_file("primary/brand_guidelines.md")}

## Real story - a public case study (use at least one real number from here)
{read_file("secondary/case_studies.md")}

## Task
{REQUEST}

## How to write the post
- Write as The Know How, in a warm first-person voice ("we").
- The case study is about someone else: name her, never present it as our own
  story, and mention the source in one short line.
- Line 1 is a hook: one short, surprising sentence using a real number from the case study.
- Tell the story in 3-4 short lines, including what was difficult or did not work
  (e.g. more than a year to reach her first $1,000 months).
- For each of the 3 ideas give: the product, who it is for, rough effort in hours,
  a realistic price range, and one way to test demand BEFORE building it.
- Use ONLY numbers that appear in the case study. If you need a number that is
  not there, say "estimate" next to it. Never invent sales or income.
- Never use the banned phrases.
- Maximum 220 words. Short paragraphs. No hashtag blocks (max 3 hashtags).
- End with one question to the reader, then the mandatory disclaimer, word for word.
"""


def main() -> None:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": build_prompt()}],
    )
    post = response.choices[0].message.content

    Path("outputs").mkdir(exist_ok=True)
    Path(os.getenv("OUTPUT", "outputs/post_A_v2.md")).write_text(post, encoding="utf-8")
    print(post)
    print("\nSaved to", os.getenv("OUTPUT", "outputs/post_A_v2.md"))


if __name__ == "__main__":
    main()