"""UNIQUENESS COMPARISON (FR-007): our post (A) vs ChatGPT's post (B), with the same hype check.

No LLM and no new rules: both posts go through `hype_check.check_post` with the same knowledge base
and no brief, so a number only counts as grounded if it is in an approved case file.

    python -m src.compare            # writes comparison/RESULTS.md
    python -m src.compare --blind    # also writes the blind scoring files in comparison/blind/

Inputs (comparison/inputs/):
- ours_linkedin.md, ours_instagram.md: copied from a ready run in outputs/, unedited.
- chatgpt_linkedin_instagram.md: ChatGPT's answers, saved by hand. One file with a "# Linkedin" and an
  "# Instagram" section, each with "## Prompt:" and "## Result:". Only the text after "## Result:" is checked.
"""

import argparse
import random
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import hype_check as hc
from .content_pipeline import find_banned, is_fact_source, load_approved_items
from .knowledge_base import KnowledgeBase

PLATFORMS = ("linkedin", "instagram")
LABELS = {"linkedin": "LinkedIn", "instagram": "Instagram"}
COMPARISON = Path("comparison")
CHATGPT_FILE = "chatgpt_linkedin_instagram.md"

_SECTION = re.compile(r"^#\s+(linkedin|instagram)\b.*$", re.IGNORECASE | re.MULTILINE)
_PROMPT = re.compile(r"^##\s*prompt\s*:?\s*$", re.IGNORECASE | re.MULTILINE)
_RESULT = re.compile(r"^##\s*result\s*:?\s*$", re.IGNORECASE | re.MULTILINE)
# ChatGPT writes "### SLIDE 1 — HOOK" (em dash) and "# INSTAGRAM CAPTION"; the hype check reads
# "Slide 1:" and "Caption:".
_CHATGPT_SLIDE = re.compile(r"^#{1,6}\s*\**\s*slide\s+(\d+)\b.*$", re.IGNORECASE | re.MULTILINE)
_CHATGPT_CAPTION = re.compile(r"^#{1,6}\s*\**\s*(?:instagram\s+)?caption\b.*$", re.IGNORECASE | re.MULTILINE)
_NAME = re.compile(r"^name:\s*(.+)$", re.MULTILINE)


@dataclass
class Post:
    who: str  # "Ours" or "ChatGPT"
    platform: str
    text: str  # as written (status line removed)
    checked_text: str  # what the hype check reads (ChatGPT's slide headings converted)
    note: str = ""


# ----------------------------------------------------------------------- inputs


def chatgpt_sections(text: str) -> dict[str, str]:
    """{'linkedin': post, 'instagram': post} from ChatGPT's saved answers (the text after '## Result:').
    A section is a "# Linkedin" / "# Instagram" heading directly followed by "## Prompt:", so ChatGPT's own
    headings inside an answer ("# INSTAGRAM CAROUSEL") do not start a new section."""
    starts = []
    for prompt in _PROMPT.finditer(text):
        headers = list(_SECTION.finditer(text, 0, prompt.start()))
        if headers and not text[headers[-1].end(): prompt.start()].strip():
            starts.append((headers[-1].group(1).lower(), headers[-1].start(), prompt.end()))
    posts = {}
    for i, (platform, _, body_start) in enumerate(starts):
        end = starts[i + 1][1] if i + 1 < len(starts) else len(text)
        section = text[body_start: end]
        result = _RESULT.search(section)
        if result:
            posts[platform] = section[result.end():].strip()
    return posts


def as_slides(text: str) -> tuple[str, str]:
    """ChatGPT's carousel in the "Slide N:" / "Caption:" form the hype check reads, plus a note.
    "### SLIDE 1 — HOOK" becomes "Slide 1:" (its bold line below becomes the headline) and
    "# INSTAGRAM CAPTION" becomes "Caption:". Nothing else changes. A post that already has
    "Slide N:" lines is returned as it is."""
    if hc.split_instagram(text)[0]:
        return text, ""
    converted = _CHATGPT_SLIDE.sub(lambda m: f"Slide {m.group(1)}:", text)
    converted = _CHATGPT_CAPTION.sub("Caption:", converted)
    if converted == text:
        return text, ""
    return converted, ('Slide headings such as "### SLIDE 1 — HOOK" were read as "Slide 1:" with the bold line '
                       'below as the headline, and "# INSTAGRAM CAPTION" as "Caption:". Without this, the hype '
                       'check finds no slides at all. The post text itself is unchanged.')


def load_posts(inputs: Path) -> dict[str, tuple[Post, Post]]:
    """{platform: (ours, chatgpt)}."""
    chatgpt = chatgpt_sections((inputs / CHATGPT_FILE).read_text(encoding="utf-8"))
    pairs = {}
    for platform in PLATFORMS:
        ours_text = hc.strip_status((inputs / f"ours_{platform}.md").read_text(encoding="utf-8")).strip()
        theirs = chatgpt.get(platform)
        if theirs is None:
            raise ValueError(f'No "# {LABELS[platform]}" section with "## Result:" in {inputs / CHATGPT_FILE}')
        checked, note = as_slides(theirs) if platform == "instagram" else (theirs, "")
        pairs[platform] = (Post("Ours", platform, ours_text, ours_text),
                           Post("ChatGPT", platform, theirs, checked, note))
    return pairs


# ------------------------------------------------------------------------ facts


def sources_used(text: str, kb: KnowledgeBase) -> list[dict]:
    """Approved case files whose person the post names (full name or first name)."""
    used = []
    for item in load_approved_items(kb):
        name_match = _NAME.search(item["text"])
        if not is_fact_source(item) or not name_match:
            continue
        full = re.sub(r"\(.*?\)", "", name_match.group(1)).strip()
        names = [full] + [w for w in full.split()[:1] if len(w) >= 3]
        if any(re.search(rf"\b{re.escape(n)}\b", text) for n in names if n):
            used.append(item)
    return used


def simple_facts(post: Post, rules: hc.Rules, kb: KnowledgeBase) -> dict[str, str]:
    """A number counts as "from a named source" only if it is in the case file of a person the post names.
    (The hype check accepts a number found anywhere in the KB, so "3 ideas" or "9-to-5" can match by chance.)"""
    text = post.checked_text
    grounded, estimates, unsupported = hc.classify_numbers(text, rules)
    total = len(grounded) + len(estimates) + len(unsupported)
    sources = sources_used(text, kb)
    source_numbers = set().union(*(hc.numbers_in(item["text"]) for item in sources))
    sourced = [n for n in grounded if hc.normalise_number(n) in source_numbers]
    banned = find_banned(text, rules.banned)
    promises = hc.income_promise_sentences(text, rules)
    disclaimer = hc._flat(rules.disclaimer) in hc._flat(text)
    return {
        "Real sources used (approved case files the post names)":
            f"{len(sources)}" + (f" ({', '.join(i['path'] for i in sources)})" if sources else ""),
        "Specific numbers from a named source": f"{len(sourced)} of {total}"
                                                + (f": {', '.join(sourced)}" if sourced else ""),
        "Numbers not found anywhere in the KB (hype check)": f"{len(unsupported)}" + (f": {hc._quote(unsupported, 4)}" if unsupported else ""),
        "Income promises to the reader": f"{len(promises)}" + (f": {hc._quote(promises, 3)}" if promises else ""),
        "Banned phrases": f"{len(banned)}" + (f": {hc._quote(banned, 6)}" if banned else ""),
        "Disclaimer present (exact)": "yes" if disclaimer else "no",
    }


# ---------------------------------------------------------------------- report


def _status(result: hc.CheckResult) -> str:
    return "PASS" if result.passed else "FAIL"


def check_table(ours: list[hc.CheckResult], theirs: list[hc.CheckResult]) -> str:
    """One row per check: ours vs ChatGPT, with the details of every failure."""
    theirs_by_name = {r.check: r for r in theirs}
    lines = ["| Check | Ours | ChatGPT | Why it failed |", "|---|---|---|---|"]
    for mine in ours:
        other = theirs_by_name.get(mine.check)
        why = []
        if other and not other.passed:
            why.append(f"ChatGPT: {other.details}")
        if not mine.passed:
            why.append(f"Ours: {mine.details}")
        lines.append(f"| {hc._cell(mine.check)} | {_status(mine)} | {_status(other) if other else '—'} | "
                     f"{hc._cell(' / '.join(why))} |")
    return "\n".join(lines)


def _score(results: list[hc.CheckResult]) -> str:
    passed = sum(r.passed for r in results)
    return f"{'PASS' if hc.passed(results) else 'FAIL'} ({passed} of {len(results)} checks passed)"


def render_results(pairs: dict[str, tuple[Post, Post]], rules: hc.Rules, kb: KnowledgeBase,
                   today: str | None = None) -> str:
    results = {p: tuple(hc.check_post(post.checked_text, p, rules) for post in pair) for p, pair in pairs.items()}
    out = [
        "# Uniqueness comparison: our pipeline vs ChatGPT (FR-007)",
        "",
        f"Generated by `python -m src.compare` on {today or date.today().isoformat()}. Do not edit by hand: "
        "change the inputs in `comparison/inputs/` and run it again.",
        "",
        "- **Ours (Post A):** `comparison/inputs/ours_linkedin.md`, `ours_instagram.md` (slides in `ours_slides/`).",
        f"- **ChatGPT (Post B):** `comparison/inputs/{CHATGPT_FILE}` (the text after \"## Result:\").",
        "- **Same rules for both:** `src/hype_check.py` with the approved knowledge base and no brief. "
        "A number is grounded only if it is in an approved case file.",
        "",
        "## Summary",
        "",
        "| Platform | Ours | ChatGPT |",
        "|---|---|---|",
    ]
    out += [f"| {LABELS[p]} | {_score(results[p][0])} | {_score(results[p][1])} |" for p in pairs]

    for platform, (ours, theirs) in pairs.items():
        out += ["", f"## {LABELS[platform]}: hype check, check by check", ""]
        if theirs.note:
            out += [f"Note on ChatGPT's format: {theirs.note}", ""]
        out.append(check_table(*results[platform]))

    out += ["", "## Simple facts", "",
            "| | " + " | ".join(f"{post.who} {LABELS[p]}" for p, pair in pairs.items() for post in pair) + " |",
            "|---|" + "---|" * (2 * len(pairs))]
    facts = [simple_facts(post, rules, kb) for pair in pairs.values() for post in pair]
    for key in facts[0]:
        out.append(f"| {key} | " + " | ".join(hc._cell(f[key]) for f in facts) + " |")
    out += ["", "A number is \"from a named source\" only if it is in the case file of a person the post names. "
            "The hype check is looser: it accepts a number found anywhere in the knowledge base, so ChatGPT's "
            "\"3 ideas\" or \"9-to-5\" pass that check by chance.",
            "", "Not covered here: tone, honesty and whether a sourced number keeps its context. "
            "Those need a person (blind scoring in `comparison/blind/`) and the AI fact check "
            "(see `comparison/human_review_example.md`)."]

    out += ["", "## The posts in full"]
    for platform, pair in pairs.items():
        for post in pair:
            out += ["", f"### {post.who}: {LABELS[platform]}", "", "````text", post.text, "````"]
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------- blind

CRITERIA = [
    ("Is it specific?", "uses a real number or story from our knowledge base"),
    ("Does it avoid hype?", 'none of our banned words ("passive income", "financial freedom", "guaranteed", …)'),
    ("Is it responsible?", "includes our disclaimer"),
    ("Does it sound like us?", "both of us recognise our voice"),
    ("Is it honest?", "mentions the effort or what didn't work, not only the good side"),
    ("Does it respect real people?", "credits a case study to the real person (never as our story); "
                                     "visuals are generic, never a photo of that person"),
]
BLIND_COLUMNS = ["LinkedIn X", "LinkedIn Y", "Instagram X", "Instagram Y"]


def scoring_sheet() -> str:
    head = "| # | Question | Passes if… | " + " | ".join(BLIND_COLUMNS) + " |"
    rule = "|---|---|---|" + "---|" * len(BLIND_COLUMNS)
    rows = [f"| {n} | {q} | {why} | " + " | ".join("☐" for _ in BLIND_COLUMNS) + " |"
            for n, (q, why) in enumerate(CRITERIA, 1)]
    table = "\n".join([head, rule, *rows])
    return f"""# Blind scoring sheet (FR-007)

Read `linkedin_post_x.md` and `linkedin_post_y.md`, then `instagram_post_x.md` and `instagram_post_y.md`.
Score on your own first, then compare. Open `KEY.md` only when both tables are filled in.

The criteria are the questions from the README ("How we know if it worked"). Tick ☐ → ☒ for a pass,
and write a few words in the notes when a post fails.

Some formatting differences (the `Icon:` / `Visual:` lines, emojis, markdown headings) may hint at
which post is which. Score what the post says, not how it is laid out.

## Carolina

{table}

Notes:

## Tamara

{table}

Notes:

## Together

- Question 4 passes only if **both** of us say yes.
- The PoC works if, on both platforms, our post passes all {len(CRITERIA)} questions **and** ChatGPT's post
  fails at least 2.

| Platform | Post X passes (of {len(CRITERIA)}) | Post Y passes (of {len(CRITERIA)}) |
|---|---|---|
| LinkedIn | | |
| Instagram | | |
"""


def write_blind(pairs: dict[str, tuple[Post, Post]], blind_dir: Path, rng: random.Random | None = None,
                force: bool = False) -> Path:
    """post_x / post_y per platform in a random order, the answer in KEY.md, and SCORING.md.
    Refuses to reshuffle once KEY.md exists (scores already given would no longer match), unless force."""
    key_path = blind_dir / "KEY.md"
    if key_path.exists() and not force:
        raise FileExistsError(f"{key_path} already exists: the posts were shuffled before. "
                              "Use --force to shuffle again (only before anyone has scored).")
    rng = rng or random.Random()
    blind_dir.mkdir(parents=True, exist_ok=True)
    key = ["# KEY: open only after both of us have scored", ""]
    for platform, pair in pairs.items():
        order = list(pair)
        rng.shuffle(order)
        for letter, post in zip("xy", order):
            (blind_dir / f"{platform}_post_{letter}.md").write_text(post.text + "\n", encoding="utf-8")
            key.append(f"- {LABELS[platform]} {letter.upper()} = {post.who}")
    key_path.write_text("\n".join(key) + "\n", encoding="utf-8")
    (blind_dir / "SCORING.md").write_text(scoring_sheet(), encoding="utf-8")
    return key_path


# ------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.compare", description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=COMPARISON, help="default: comparison")
    parser.add_argument("--kb", type=Path, default=Path("knowledge_base"), help="default: knowledge_base")
    parser.add_argument("--blind", action="store_true", help="also write the blind scoring files")
    parser.add_argument("--force", action="store_true", help="with --blind: shuffle again even if KEY.md exists")
    args = parser.parse_args(argv)

    kb = KnowledgeBase(args.kb)
    rules = hc.load_rules(kb)
    pairs = load_posts(args.dir / "inputs")
    out = args.dir / "RESULTS.md"
    out.write_text(render_results(pairs, rules, kb), encoding="utf-8")
    print(f"Results saved: {out}")
    for platform, pair in pairs.items():
        for post in pair:
            print(hc.summary(f"{post.who} {LABELS[platform]}", hc.check_post(post.checked_text, platform, rules)))
    if args.blind:
        try:
            key = write_blind(pairs, args.dir / "blind", force=args.force)
        except FileExistsError as err:
            print(f"Blind files not changed: {err}", file=sys.stderr)
            return 1
        print(f"Blind files saved in {key.parent} (do not open {key.name} before scoring)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
