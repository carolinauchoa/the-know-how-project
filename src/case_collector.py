"""Case study collector - The Know How (FR-009: Monitor / research).

Searches the web for real stories of professionals who turned their know-how
into a product, extracts the facts into our template and saves each case as a
DRAFT markdown file. A human reviews each draft and changes
`status: draft` to `status: approved`. Only approved cases are used for content.

Usage:
    python src/case_collector.py                     # runs the default queries
    python src/case_collector.py --query "recruiter sells interview guide side income"
    python src/case_collector.py --max 2             # max cases per query
"""
import argparse
import json
import os
import re
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

OUT_DIR = Path("knowledge_base/secondary/case_studies")
MODEL = os.getenv("SEARCH_MODEL", "gpt-4.1")

DEFAULT_QUERIES = [
    "HR professional created templates or guides as a side income, with numbers",
    "recruiter or career coach sold a digital product, first sales and earnings",
    "people manager turned workplace experience into a workshop or online course",
]

FIELDS = [
    "who",                 # who was involved, role, experience
    "what_created",        # the product
    "for_whom",            # the buyer
    "hours_spent",
    "price",
    "sales",
    "money_earned",
    "time_to_first_sale",
    "difficulties",        # list of strings: what was hard or did not work
    "still_has_day_job",
]

PROMPT = """Search the web for {max_cases} REAL, publicly documented stories that match:
"{query}"

Each story must be about a professional who turned their work know-how into a
product (template, guide, e-book, workshop, course) while keeping a job or as a
side income. Prefer interviews or case studies with concrete numbers.
Avoid stories that only promise "passive income" with no details.

STRICT RULES
- Use ONLY facts stated on the source page. If a fact is not stated, write "not stated".
- Never estimate or invent numbers.
- One source URL per story: the page where the facts come from.

Answer with ONLY a JSON list, no other text. Each item:
{{
  "name": "person's name as written in the source",
  "title": "short title, e.g. 'Resume templates from recruitment know-how'",
  "source_title": "...",
  "source_url": "https://...",
  "who": "...", "what_created": "...", "for_whom": "...",
  "hours_spent": "...", "price": "...", "sales": "...", "money_earned": "...",
  "time_to_first_sale": "...", "difficulties": ["...", "..."],
  "still_has_day_job": "yes / no / not stated"
}}
"""


def search_cases(client: OpenAI, query: str, max_cases: int) -> tuple[list[dict], set[str]]:
    """Ask the model to search the web and return cases + the URLs it actually cited."""
    response = client.responses.create(
        model=MODEL,
        tools=[{"type": "web_search"}],
        input=PROMPT.format(query=query, max_cases=max_cases),
    )
    cited = cited_urls(response)
    return parse_cases(response.output_text), cited


def cited_urls(response) -> set[str]:
    """Collect URLs from the web search citations in the response."""
    urls = set()
    for item in getattr(response, "output", []) or []:
        for part in getattr(item, "content", []) or []:
            for ann in getattr(part, "annotations", []) or []:
                url = getattr(ann, "url", None)
                if url:
                    urls.add(url.split("?utm")[0])
    return urls


def parse_cases(text: str) -> list[dict]:
    """Turn the model's answer into a list of dicts (handles ```json fences)."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        print("  ! Could not find a JSON list in the answer. Skipping.")
        return []
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as err:
        print(f"  ! Invalid JSON ({err}). Skipping.")
        return []
    return [c for c in data if isinstance(c, dict) and c.get("source_url")]


def slugify(text: str) -> str:
    text = text.lower().encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:60] or "case"


def known_urls() -> set[str]:
    """Source URLs already saved, to avoid duplicates."""
    urls = set()
    for f in OUT_DIR.glob("*.md"):
        m = re.search(r"^source_url:\s*(\S+)", f.read_text(encoding="utf-8"), re.MULTILINE)
        if m:
            urls.add(m.group(1))
    return urls


def to_markdown(case: dict, query: str, verified: bool) -> str:
    """Render one case in the same format as our hand-written case studies."""
    def val(key: str) -> str:
        return str(case.get(key) or "not stated").strip()

    difficulties = case.get("difficulties") or ["not stated"]
    if isinstance(difficulties, str):
        difficulties = [difficulties]
    diff_lines = "\n".join(f"  - {d}" for d in difficulties)

    return f"""---
status: draft
name: {val("name")}
source_url: {val("source_url")}
source_cited_by_search: {"yes" if verified else "NO - check carefully"}
collected: {date.today().isoformat()}
query: "{query}"
---

# {val("name")} - {val("title")}

Source: {val("source_title")} - {val("source_url")}

- **Who was involved:** {val("who")}
- **What they created:** {val("what_created")}
- **Who it was for:** {val("for_whom")}
- **Hours spent:** {val("hours_spent")}
- **Price:** {val("price")}
- **Sales:** {val("sales")}
- **Money earned:** {val("money_earned")}
- **Time to first sale:** {val("time_to_first_sale")}
- **What was difficult or did not work:**
{diff_lines}
- **Still has a day job:** {val("still_has_day_job")}

<!-- REVIEW CHECKLIST: open the source, check every fact and number,
     fix or delete anything not on the page, then set status: approved -->
"""


def save_cases(cases: list[dict], cited: set[str], query: str, seen: set[str]) -> int:
    saved = 0
    for case in cases:
        url = case["source_url"].split("?utm")[0]
        if url in seen:
            print(f"  - already have {url}, skipped")
            continue
        verified = url in cited
        path = OUT_DIR / f"{slugify(case.get('name', ''))}.md"
        if path.exists():
            path = OUT_DIR / f"{slugify(case.get('name', ''))}-{slugify(case.get('title', ''))[:20]}.md"
        path.write_text(to_markdown(case, query, verified), encoding="utf-8")
        seen.add(url)
        saved += 1
        flag = "" if verified else "  (source not in search citations - check!)"
        print(f"  + saved draft: {path}{flag}")
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect case studies as draft markdown files.")
    parser.add_argument("--query", action="append", help="search query (can repeat)")
    parser.add_argument("--max", type=int, default=3, help="max cases per query")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    seen = known_urls()
    total = 0
    for query in args.query or DEFAULT_QUERIES:
        print(f"\nSearching: {query}")
        cases, cited = search_cases(client, query, args.max)
        total += save_cases(cases, cited, query, seen)

    print(f"\nDone. {total} new draft(s) in {OUT_DIR}/")
    print("Next: open each draft, check it against the source, set status: approved.")


if __name__ == "__main__":
    main()