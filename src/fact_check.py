"""FACT CHECK (FR-006): AI-assisted, needs human review. One LLM call per post.

The rule-based hype check confirms that every number exists in the KB, but not that a
sentence uses it in its original context. E.g. "Alex earned $2,000 a month in just
five weeks" merges "$2,000 revenue per month" with "about five weeks until first client".
This step asks the LLM to compare each sentence that contains a number with the source
case and to list the claims that are NOT supported as written.

It only flags. It never approves anything and never changes a post's status; the
result goes into hype_report.md as "Fact check (AI-assisted, needs human review)".
"""

import json
import re
from dataclasses import dataclass, field
from typing import Callable

from .content_pipeline import TIP_POST, is_fact_source, load_approved_items, post_type, story_items
from .hype_check import (NUMBER_WORDS, STEP_LABEL, number_matches, remove_disclaimer, sentences,
                         split_instagram, strip_status, tip_steps)
from .knowledge_base import KnowledgeBase

Generator = Callable[[str], str]
HEADING = "Fact check (AI-assisted, needs human review)"
_NUMBER_WORD = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", re.IGNORECASE)
_LABEL = re.compile(r"^(slide\s+\d+\s*:|caption\s*:|icon\s*:|visual\s*:)\s*", re.IGNORECASE)
_LIST_MARKER = re.compile(r"^(\d+[.)]|[-*•])\s+")  # "1. ", "2) ", "- ": not part of the sentence


@dataclass
class FactCheck:
    """Result for one post. `checked` is False when the LLM answer could not be read."""

    post: str
    sentences: list[str]
    flagged: list[dict] = field(default_factory=list)  # {"sentence", "reason"}
    checked: bool = True

    @property
    def summary(self) -> str:
        if not self.checked:
            return f"{self.post}: fact check could not be read — review every number by hand"
        if not self.sentences:
            return f"{self.post}: fact check — no sentences with numbers"
        if self.flagged:
            return (f"{self.post}: fact check flagged {len(self.flagged)} of {len(self.sentences)} "
                    "sentence(s) with numbers — review before publishing")
        return f"{self.post}: fact check found no unsupported claims in {len(self.sentences)} sentence(s)"


def sentences_with_numbers(post_text: str, disclaimer: str = "") -> list[str]:
    """Sentences of the post that contain a digit amount or a spelled-out number."""
    text = strip_status(post_text)
    if disclaimer:
        text = remove_disclaimer(text, disclaimer)
    # The tip steps are our advice from the playbook, not claims about the case: not fact-checked.
    tips = " ".join(" ".join(s.split()) for platform in ("linkedin", "instagram") for s in tip_steps(text, platform))
    # ...and neither are the headlines of the tip slides ("Slide 5: Solve One Problem First").
    tips += " " + " ".join(" ".join(slide["title"].split()) for slide in split_instagram(text)[0]
                           if STEP_LABEL.match(slide["body"].strip()) or STEP_LABEL.match(slide["title"].strip()))
    found = []
    for line in text.splitlines():
        line = STEP_LABEL.sub("", _LIST_MARKER.sub("", _LABEL.sub("", line.strip()))).strip()
        if not line or line.lower().startswith(("icon:", "visual:")):
            continue
        for sentence in sentences(line):
            if " ".join(sentence.split()) in tips:
                continue
            if (number_matches(sentence) or _NUMBER_WORD.search(sentence)) and sentence not in found:
                found.append(sentence)
    return found


def source_text(brief_text: str, kb: KnowledgeBase, post_text: str = "") -> str:
    """The case file the post is about (the brief's source, or the person a revised post
    switched to); all approved fact files if unknown."""
    items = load_approved_items(kb)
    chosen = story_items(brief_text, items, post_text) or [i for i in items if is_fact_source(i)]
    return "\n\n".join(f"=== FILE: {i['path']} ===\n{i['text']}" for i in chosen)


def fact_check_prompt(numbered: list[str], source: str) -> str:
    lines = "\n".join(f"{n}. {s}" for n, s in enumerate(numbered, 1))
    return f"""You are a strict fact checker. Compare each sentence below with the SOURCE.

## SOURCE (the only facts that count)
{source}

## Sentences from a social media post
{lines}

For each sentence decide: is every claim with a number supported AS WRITTEN by the source?
Mark it NOT supported if it:
- joins two separate facts into one claim about time or cause
  (e.g. "earned $2,000 a month in five weeks" when the source gives "$2,000 per month" and,
  separately, "five weeks until first client"),
- changes a number, a unit, a timeframe or who it is about,
- turns a past result into a promise or a general rule.
Rounding the same fact ("about five weeks" -> "five weeks") is supported.

Answer with ONLY a JSON list, one object per sentence:
[{{"n": 1, "supported": true, "reason": "short reason, quoting the source"}}]"""


def parse_answer(text: str) -> list[dict] | None:
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        return None
    try:
        data = json.loads(text[start: end + 1])
    except json.JSONDecodeError:
        return None
    return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else None


def run_fact_check(post_name: str, post_text: str, brief_text: str, kb: KnowledgeBase,
                   generate: Generator, disclaimer: str = "") -> FactCheck:
    """One LLM call; lists the sentences with numbers that are NOT supported as written.
    A tip-only post has no case to check against (the hype check already refuses any number): no call."""
    if post_type(brief_text) == TIP_POST:
        return FactCheck(post_name, [])
    numbered = sentences_with_numbers(post_text, disclaimer)
    result = FactCheck(post_name, numbered)
    if not numbered:
        return result
    answer = parse_answer(generate(fact_check_prompt(numbered, source_text(brief_text, kb, post_text))))
    if answer is None:
        result.checked = False
        return result
    by_number = {int(a["n"]): a for a in answer if str(a.get("n", "")).isdigit()}
    for n, sentence in enumerate(numbered, 1):
        verdict = by_number.get(n)
        if verdict is None:  # the LLM skipped it: never treat that as supported
            result.flagged.append({"sentence": sentence, "reason": "not checked by the fact checker"})
        elif verdict.get("supported") is not True:
            result.flagged.append({"sentence": sentence, "reason": str(verdict.get("reason", "")).strip()})
    return result


def render_section(checks: list[FactCheck]) -> str:
    """Markdown for hype_report.md."""
    lines = [f"## {HEADING}", "",
             "An extra LLM call compared each sentence that has a number with the source case. "
             "It only flags; it never approves. A human must still check every number.", ""]
    for check in checks:
        lines.append(f"### {check.post}")
        lines.append("")
        lines.append(check.summary.split(": ", 1)[1].capitalize() + ".")
        if check.flagged:
            lines += ["", "| Sentence | Why it is flagged |", "|---|---|"]
            lines += [f"| {f['sentence'].replace('|', '/')} | {f['reason'].replace('|', '/') or 'no reason given'} |"
                      for f in check.flagged]
        lines.append("")
    return "\n".join(lines)
