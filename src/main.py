"""Command-line entry point (FR-006):
MONITOR -> BRIEF -> human approval -> PUBLISH -> HYPE CHECK (one automatic retry).

Examples:
    python -m src.main --topic "Etsy ads took time to work" --platform both --template claim_vs_reality
    python -m src.main --no-collect --platform both   # suggests 3 topics, you pick 1-3
    python -m src.main --collect                      # first look for new cases (saved as drafts)
    python -m src.main --brief outputs/<run>/brief.md # publish an already approved brief
"""

import argparse
import os
import subprocess
import sys
from functools import partial
from pathlib import Path

from . import hype_check
from .content_pipeline import (
    FAILED_STATUS,
    PLATFORMS,
    READY_STATUS,
    TEMPLATES,
    Generator,
    approve_brief,
    banned_in_brief,
    brief_is_approved,
    create_brief,
    load_approved_items,
    mark_post,
    platforms_for,
    publish_post,
    run_case_collector,
    save_brief,
    save_post,
    suggest_topics,
    topic_title,
    version_label,
)
from .knowledge_base import KnowledgeBase
from .llm_integration import generate_text
from .prompt_templates import MissingDisclaimerError, brand_disclaimer


def build_parser() -> argparse.ArgumentParser:
    """CLI arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m src.main",
        description="Suggest topics from the approved knowledge base, write a brief, approve it.",
    )
    parser.add_argument("--topic", help="topic to brief; if missing, 3 topics are suggested")
    parser.add_argument("--platform", choices=PLATFORMS, default="both", help="default: both")
    parser.add_argument("--template", choices=TEMPLATES, help="default: the suggested template, else claim_vs_reality")
    parser.add_argument("--collect", action=argparse.BooleanOptionalAction, default=False,
                        help="run the case collector first (new cases stay drafts); default: --no-collect")
    parser.add_argument("--brief", type=Path, help="skip MONITOR/BRIEF and publish this approved brief")
    parser.add_argument("--provider", default="openai", choices=("openai", "anthropic"), help="LLM provider")
    parser.add_argument("--model", default="gpt-4o-mini", help="LLM model name")
    return parser


def parse_selection(answer: str, count: int, limit: int = 3) -> list[int]:
    """Turn '1,3' or '1 3' into zero-based indexes; ignores invalid and duplicate picks."""
    picks: list[int] = []
    for token in answer.replace(",", " ").split():
        if token.isdigit() and 1 <= int(token) <= count and int(token) - 1 not in picks:
            picks.append(int(token) - 1)
    return picks[:limit]


def show_topics(topics: list[dict]) -> None:
    """Print the suggested topics."""
    for number, topic in enumerate(topics, start=1):
        print(f"\n[{number}] {topic['title']}")
        print(f"    Angle:    {topic['angle']}")
        print(f"    Fact:     {topic['key_fact']}  ({topic['source']})")
        print(f"    Template: {topic['template']}")
        if topic.get("original_title"):
            print(f"    (title rewritten, was: {topic['original_title']})")
        if topic.get("warning"):
            print(f"    WARNING: {topic['warning']}")


def pick_topics(kb: KnowledgeBase, generate: Generator) -> list[dict]:
    """Suggest topics and let the user pick 1-3 of them."""
    topics = suggest_topics(kb, generate)
    if not topics:
        print("No topics could be suggested from the approved knowledge base.")
        return []
    show_topics(topics)
    while True:
        answer = input("\nPick 1-3 topics (e.g. 1,3) or q to quit: ").strip().lower()
        if answer == "q":
            return []
        picks = parse_selection(answer, len(topics))
        if picks:
            return [topics[i] for i in picks]
        print(f"Please type numbers between 1 and {len(topics)}.")


def open_file(path: Path) -> None:
    """Open a file in $EDITOR or the system's default app."""
    if editor := os.environ.get("EDITOR"):
        subprocess.run([editor, str(path)], check=False)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    elif sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


def review_brief(
    topic: str | dict, kb: KnowledgeBase, template: str, platform: str, generate: Generator
) -> Path | None:
    """Show the brief and loop on [a]pprove / [e]dit / [r]egenerate / [q]uit.
    Returns the approved brief's path, or None if left as draft."""
    path = save_brief(create_brief(topic, kb, template, platform, generate), topic_title(topic))
    while True:
        text = path.read_text(encoding="utf-8")
        print(f"\n{'=' * 60}\n{path}\n{'=' * 60}\n{text}")
        if hits := banned_in_brief(text, kb):
            print(f"WARNING: banned phrase(s) in this brief: {', '.join(hits)}. Edit or regenerate before approving.")
        choice = input("[a]pprove / [e]dit / [r]egenerate / [q]uit: ").strip().lower()
        if choice == "a":
            approve_brief(path)
            print(f"Approved: {path}")
            return path
        if choice == "e":
            open_file(path)
            input("Edit and save the file, then press Enter to reload...")
        elif choice == "r":
            save_brief(create_brief(topic, kb, template, platform, generate), topic_title(topic))
        elif choice == "q":
            print(f"Left as draft: {path}")
            return None


# ------------------------------------------------------------ PUBLISH + HYPE CHECK


def first_free_attempt(run_dir: Path, platform: str) -> int:
    """First attempt number whose file does not exist yet (files are never overwritten)."""
    attempt = 0
    while (run_dir / f"{platform}_{version_label(attempt)}.md").exists():
        attempt += 1
    return attempt


class HypeReport:
    """Collects every checked version and rewrites <run>/hype_report.md after each check."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.sections: list[tuple[str, list, str]] = []
        self.final: dict[str, bool] = {}  # platform -> ready?

    def add(self, name: str, results: list, note: str = "") -> None:
        self.sections.append((name, results, note))
        self.write()

    def note(self, name: str, note: str) -> None:
        self.sections = [(n, r, note if n == name else old) for n, r, old in self.sections]
        self.write()

    def write(self) -> None:
        overall = all(self.final.values()) if self.final else None
        self.path.write_text(hype_check.render_report(self.sections, overall), encoding="utf-8")


def publish_platform(
    brief_path: Path,
    kb: KnowledgeBase,
    platform: str,
    generate: Generator,
    rules: hype_check.Rules,
    report: HypeReport,
) -> Path | None:
    """PUBLISH one platform, hype-check it, retry once automatically, then ask.
    Returns the path marked `status: ready`, or None."""
    run_dir = brief_path.parent
    attempt = first_free_attempt(run_dir, platform)
    text = publish_post(brief_path, kb, platform, generate)
    auto_retry_done = False
    while True:
        path = save_post(text, run_dir, platform, attempt)
        results = hype_check.check_post(text, platform, rules)
        report.add(path.name, results)
        print(hype_check.summary(path.name, results))
        if hype_check.passed(results):
            mark_post(path, READY_STATUS)
            report.final[platform] = True
            report.note(path.name, "Status: ready (passed the hype check).")
            print(f"Ready: {path}")
            return path
        mark_post(path, FAILED_STATUS)
        fixes = hype_check.fix_instructions(results)
        if not auto_retry_done:
            auto_retry_done = True
            print("Regenerating once with the failed checks as fix instructions...")
        else:
            print(f"\n{hype_check.render_section(path.name, results)}")
            choice = ""
            while choice not in ("a", "r", "q"):
                choice = input("[a]ccept anyway / [r]egenerate / [q]uit: ").strip().lower()
            if choice == "a":
                mark_post(path, READY_STATUS)
                report.final[platform] = True
                report.note(path.name, "Status: ready (FAILED checks, accepted anyway by a human).")
                print(f"Accepted anyway, marked ready: {path}")
                return path
            if choice == "q":
                report.final[platform] = False
                report.write()
                print(f"Not ready: {path}")
                return None
        attempt += 1
        text = publish_post(brief_path, kb, platform, generate, fix_instructions=fixes, previous_draft=text)


def publish_and_check(brief_path: Path, kb: KnowledgeBase, platform: str, generate: Generator) -> list[Path]:
    """PUBLISH + HYPE CHECK for each platform of the brief's run folder."""
    if not brief_is_approved(brief_path):
        print(f"Brief is not approved, nothing published: {brief_path}")
        return []
    rules = hype_check.load_rules(kb, brief_path.read_text(encoding="utf-8"))
    report = HypeReport(brief_path.parent / "hype_report.md")
    ready = []
    for name in platforms_for(platform):
        print(f"\n--- PUBLISH: {name} ---")
        if path := publish_platform(brief_path, kb, name, generate, rules, report):
            ready.append(path)
    print(f"\nHype report: {report.path}")
    return ready


def main(argv: list[str] | None = None) -> None:
    """MONITOR (optional collect + topic suggestions) -> BRIEF with approval -> PUBLISH + HYPE CHECK."""
    args = build_parser().parse_args(argv)
    generate = partial(generate_text, provider=args.provider, model=args.model)
    kb = KnowledgeBase()
    try:
        brand_disclaimer(load_approved_items(kb))  # stop before any LLM call if it is missing
    except MissingDisclaimerError as err:
        raise SystemExit(f"Error: {err}") from None
    if args.brief:
        publish_and_check(args.brief, kb, args.platform, generate)
        return
    if args.collect:
        run_case_collector()
        print("New cases are drafts: approve them before they are used.")
    topics: list[str | dict] = [args.topic] if args.topic else list(pick_topics(kb, generate))
    for topic in topics:
        template = args.template or (topic.get("template") if isinstance(topic, dict) else None) or "claim_vs_reality"
        brief_path = review_brief(topic, kb, template, args.platform, generate)
        if not brief_path:
            break
        publish_and_check(brief_path, kb, args.platform, generate)


if __name__ == "__main__":
    main()
