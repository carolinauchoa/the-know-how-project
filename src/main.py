"""Command-line entry point: MONITOR -> BRIEF -> human approval (FR-006).

Examples:
    python -m src.main --topic "Etsy ads took time to work" --platform both --template claim_vs_reality
    python -m src.main                 # suggests 3 topics, you pick 1-3
    python -m src.main --collect       # first look for new cases (saved as drafts)
"""

import argparse
import os
import subprocess
import sys
from functools import partial
from pathlib import Path

from .content_pipeline import (
    PLATFORMS,
    TEMPLATES,
    Generator,
    approve_brief,
    create_brief,
    run_case_collector,
    save_brief,
    suggest_topics,
    topic_title,
)
from .knowledge_base import KnowledgeBase
from .llm_integration import generate_text


def build_parser() -> argparse.ArgumentParser:
    """CLI arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m src.main",
        description="Suggest topics from the approved knowledge base, write a brief, approve it.",
    )
    parser.add_argument("--topic", help="topic to brief; if missing, 3 topics are suggested")
    parser.add_argument("--platform", choices=PLATFORMS, default="both", help="default: both")
    parser.add_argument("--template", choices=TEMPLATES, help="default: the suggested template, else claim_vs_reality")
    parser.add_argument("--collect", action="store_true", help="run the case collector first (new cases stay drafts)")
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


def review_brief(topic: str | dict, kb: KnowledgeBase, template: str, platform: str, generate: Generator) -> bool:
    """Show the brief and loop on [a]pprove / [e]dit / [r]egenerate / [q]uit."""
    path = save_brief(create_brief(topic, kb, template, platform, generate), topic_title(topic))
    while True:
        print(f"\n{'=' * 60}\n{path}\n{'=' * 60}\n{path.read_text(encoding='utf-8')}")
        choice = input("[a]pprove / [e]dit / [r]egenerate / [q]uit: ").strip().lower()
        if choice == "a":
            approve_brief(path)
            print(f"Approved: {path}")
            return True
        if choice == "e":
            open_file(path)
            input("Edit and save the file, then press Enter to reload...")
        elif choice == "r":
            save_brief(create_brief(topic, kb, template, platform, generate), topic_title(topic))
        elif choice == "q":
            print(f"Left as draft: {path}")
            return False


def main(argv: list[str] | None = None) -> None:
    """Run MONITOR (optional collect + topic suggestions) and BRIEF with approval."""
    args = build_parser().parse_args(argv)
    generate = partial(generate_text, provider=args.provider, model=args.model)
    if args.collect:
        run_case_collector()
        print("New cases are drafts: approve them before they are used.")
    kb = KnowledgeBase()
    topics: list[str | dict] = [args.topic] if args.topic else list(pick_topics(kb, generate))
    for topic in topics:
        template = args.template or (topic.get("template") if isinstance(topic, dict) else None) or "claim_vs_reality"
        if not review_brief(topic, kb, template, args.platform, generate):
            break


if __name__ == "__main__":
    main()
