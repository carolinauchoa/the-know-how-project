"""CHANGE SUMMARY (FR-006 ITERATE): changes_vN_to_vM.md after a round of human feedback.

No LLM: what changed is found by comparing the two posts slide by slide (Instagram) or
paragraph by paragraph (LinkedIn). Hype check and fact check results are shown side by side.
"""

import difflib
from dataclasses import dataclass
from pathlib import Path

from .content_pipeline import PLATFORM_NAMES
from .fact_check import FactCheck
from .hype_check import CheckResult, remove_disclaimer, split_instagram, strip_status

SHORT = 90  # characters of a quoted paragraph or slide text


@dataclass
class Revision:
    """One platform in one feedback round: the post that was revised and the new version."""

    platform: str
    old_path: Path
    old_results: list[CheckResult]
    old_fact: FactCheck | None
    new_path: Path | None  # the last version written in this round (ready or not)
    new_results: list[CheckResult]
    new_fact: FactCheck | None
    ready: bool


def short(text: str, limit: int = SHORT) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _paragraphs(text: str, disclaimer: str) -> list[str]:
    body = remove_disclaimer(strip_status(text), disclaimer) if disclaimer else strip_status(text)
    return [" ".join(p.split()) for p in body.split("\n\n") if p.strip()]


def _linkedin_changes(old: str, new: str, disclaimer: str) -> list[str]:
    a, b = _paragraphs(old, disclaimer), _paragraphs(new, disclaimer)
    changes = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "replace":
            for k in range(max(i2 - i1, j2 - j1)):
                before = a[i1 + k] if i1 + k < i2 else ""
                after = b[j1 + k] if j1 + k < j2 else ""
                if before and after:
                    changes.append(f'Paragraph {j1 + k + 1} changed: "{short(before)}" → "{short(after)}"')
                elif after:
                    changes.append(f'Added paragraph {j1 + k + 1}: "{short(after)}"')
                else:
                    changes.append(f'Removed: "{short(before)}"')
        elif tag == "insert":
            changes += [f'Added paragraph {j + 1}: "{short(b[j])}"' for j in range(j1, j2)]
        elif tag == "delete":
            changes += [f'Removed: "{short(a[i])}"' for i in range(i1, i2)]
    return changes


def _instagram_changes(old: str, new: str) -> list[str]:
    (a, cap_a), (b, cap_b) = split_instagram(strip_status(old)), split_instagram(strip_status(new))
    old_slides, new_slides = {s["number"]: s for s in a}, {s["number"]: s for s in b}
    changes = []
    for n in sorted(old_slides.keys() | new_slides.keys()):
        before, after = old_slides.get(n), new_slides.get(n)
        if not after:
            changes.append(f"Slide {n} removed")
            continue
        if not before:
            changes.append(f'Slide {n} added: "{short(after["title"])}"')
            continue
        if before["title"] != after["title"]:
            changes.append(f'Slide {n} headline: "{before["title"]}" → "{after["title"]}"')
        if " ".join(before["body"].split()) != " ".join(after["body"].split()):
            changes.append(f'Slide {n} text: "{short(after["body"])}"')
        if before["icon"] != after["icon"]:
            changes.append(f"Slide {n} icon: {before['icon'] or '-'} → {after['icon'] or '-'}")
        if before["visual"] != after["visual"]:
            changes.append(f"Slide {n} visual idea changed")
    if " ".join(cap_a.split()) != " ".join(cap_b.split()):
        changes.append(f'Caption: "{short(cap_b)}"')
    return changes


def what_changed(old: str, new: str, platform: str, disclaimer: str = "") -> list[str]:
    """Short list of differences between two versions of a post."""
    changes = (_instagram_changes(old, new) if platform == "instagram"
               else _linkedin_changes(old, new, disclaimer))
    return changes or ["No changes: the text is the same."]


def _verdict(results: list[CheckResult], name: str) -> str:
    result = next((r for r in results if r.check == name), None)
    if result is None:
        return "-"
    return "PASS" if result.passed else f"FAIL: {result.details}"


def _fact_line(check: FactCheck | None, ready: bool = True) -> str:
    if check:
        return check.summary.split(": ", 1)[1]
    return "not run" if ready else "not run (the post did not pass the hype check)"


def render_changes(round_from: int, round_to: int, feedback: str, revisions: list[Revision],
                   disclaimer: str = "") -> str:
    """Markdown for changes_v<from>_to_v<to>.md."""
    lines = [f"# Changes v{round_from} → v{round_to}", "", "## Feedback", ""]
    lines += [f"> {line}" if line else ">" for line in feedback.strip().splitlines()]
    for rev in revisions:
        new_name = rev.new_path.name if rev.new_path else "(no new version)"
        status = "READY" if rev.ready else "NOT READY (stays failed; the previous version is still the ready one)"
        lines += ["", f"## {PLATFORM_NAMES.get(rev.platform, rev.platform)}: {rev.old_path.name} → {new_name}", "", f"Status: {status}", "",
                  "### What changed", ""]
        if rev.new_path:
            old = rev.old_path.read_text(encoding="utf-8")
            new = rev.new_path.read_text(encoding="utf-8")
            lines += [f"- {c}" for c in what_changed(old, new, rev.platform, disclaimer)]
        else:
            lines.append("- Nothing: no new version was written.")
        names = [r.check for r in rev.old_results]
        names += [r.check for r in rev.new_results if r.check not in names]
        lines += ["", "### Hype check", "",
                  f"| Check | v{round_from} ({rev.old_path.name}) | v{round_to} ({new_name}) |", "|---|---|---|"]
        lines += [f"| {n} | {_verdict(rev.old_results, n)} | {_verdict(rev.new_results, n)} |".replace("\n", " ")
                  for n in names]
        lines += ["", "### Fact check (AI-assisted, needs human review)", "",
                  f"- v{round_from}: {_fact_line(rev.old_fact)}", f"- v{round_to}: {_fact_line(rev.new_fact, rev.ready)}"]
        if rev.new_fact and rev.new_fact.flagged:
            lines += [f'  - flagged: "{short(f["sentence"])}" — {f["reason"] or "no reason given"}'
                      for f in rev.new_fact.flagged]
    return "\n".join(lines) + "\n"
