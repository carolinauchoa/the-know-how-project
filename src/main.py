"""Command-line entry point (FR-006):
MONITOR -> BRIEF -> human approval -> PUBLISH -> HYPE CHECK (one automatic retry) -> IMAGES
-> ITERATE ([f]eedback -> v2, v3... with the same checks, until [d]one).

Examples:
    python -m src.main --topic "Etsy ads took time to work" --platform both --template claim_vs_reality
    python -m src.main --no-collect --platform both   # suggests 3 topics, you pick 1-3
    python -m src.main --collect                      # first look for new cases (saved as drafts)
    python -m src.main --brief outputs/<run>/brief.md # publish an already approved brief
    python -m src.main --no-images                    # skip rendering the PNGs
    python -m src.main --no-iterate                   # stop after the first ready posts (no feedback round)
    python -m src.main --type tip                     # tip-only posts: the 3 least-used playbook tips, no story
"""

import argparse
import os
import re
import subprocess
import sys
from functools import partial
from typing import Callable
from pathlib import Path

from . import change_summary, fact_check, hype_check, image_renderer
from .content_pipeline import (
    FAILED_STATUS,
    PLATFORM_NAMES,
    PLATFORMS,
    POST_TYPE_NAMES,
    POST_TYPES,
    READY_STATUS,
    STORY_POST,
    TIP_POST,
    TEMPLATES,
    Generator,
    MissingPlaybookError,
    approve_brief,
    banned_in_brief,
    brief_is_approved,
    create_brief,
    load_approved_items,
    mark_post,
    PILLARS,
    canonical_pillar,
    pillar_history,
    platforms_for,
    preferred_pillars,
    publish_post,
    require_playbook,
    revise_post,
    run_case_collector,
    save_brief,
    save_post,
    story_items,
    suggest_tip_topics,
    suggest_topics,
    tip_history,
    topic_title,
    version_label,
)
from .knowledge_base import KnowledgeBase
from .llm_integration import generate_text
from .prompt_templates import MissingDisclaimerError, brand_disclaimer


def pillar_choice(value: str) -> str:
    """argparse type for --pillar: any case, e.g. "price it" -> "Price it"."""
    pillar = canonical_pillar(value)
    if not pillar:
        raise argparse.ArgumentTypeError(f"unknown pillar {value!r}; choose from {', '.join(PILLARS)}")
    return pillar


def build_parser() -> argparse.ArgumentParser:
    """CLI arguments."""
    parser = argparse.ArgumentParser(
        prog="python -m src.main",
        description="Suggest topics from the approved knowledge base, write a brief, approve it.",
    )
    parser.add_argument("--topic", help="topic to brief; if missing, 3 topics are suggested")
    parser.add_argument("--type", dest="kind", choices=POST_TYPES, default=STORY_POST,
                        help="story: a real story + our tip (default); tip: one playbook tip on its own, no story")
    parser.add_argument("--platform", choices=PLATFORMS, default="both", help="default: both")
    parser.add_argument("--template", choices=TEMPLATES, help="default: the suggested template, else claim_vs_reality")
    parser.add_argument("--collect", action=argparse.BooleanOptionalAction, default=False,
                        help="run the case collector first (new cases stay drafts); default: --no-collect")
    parser.add_argument("--brief", type=Path, help="skip MONITOR/BRIEF and publish this approved brief")
    parser.add_argument("--images", action=argparse.BooleanOptionalAction, default=True,
                        help="render PNGs for ready posts (default); --no-images to skip")
    parser.add_argument("--fact-check", action=argparse.BooleanOptionalAction, default=True,
                        help="AI-assisted fact check of ready posts, one extra LLM call each (default); "
                             "--no-fact-check to skip")
    parser.add_argument("--iterate", action=argparse.BooleanOptionalAction, default=True,
                        help="after the posts are ready, ask [f]eedback / [d]one (default); --no-iterate to skip")
    parser.add_argument("--pillar", type=pillar_choice, metavar="NAME",
                        help=f"use this pillar for every suggested topic of this run: {', '.join(PILLARS)} "
                             "(default: prefer the least-used pillars in outputs/*/brief.md)")
    parser.add_argument("--kb", type=Path, default=Path("knowledge_base"),
                        help="knowledge base folder (default: knowledge_base)")
    parser.add_argument("--provider", default="openai", choices=("openai", "anthropic"), help="LLM provider")
    parser.add_argument("--model", default="gpt-4o-mini",
                        help="LLM model for every step; PUBLISH_MODEL in .env overrides it for PUBLISH only")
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
        if topic.get("post_type") == TIP_POST:
            print(f"    Type:     {POST_TYPE_NAMES[TIP_POST]} (no story, no numbers)")
            print(f"    Tip:      {topic.get('pillar', 'not stated')} — {topic.get('tip', 'not stated')}  (playbook)")
            continue
        print(f"    Fact:     {topic['key_fact']}  ({topic['source']})")
        print(f"    Tip:      {topic.get('pillar', 'not stated')} — {topic.get('tip', 'not stated')}  (playbook)")
        if topic.get("original_pillar"):
            print(f"    (pillar changed for variety, was: {topic['original_pillar']})")
        if topic.get("pillar_note"):
            print(f"    NOTE: {topic['pillar_note']}")
        print(f"    Template: {topic['template']}")
        if topic.get("original_title"):
            print(f"    (title rewritten, was: {topic['original_title']})")
        if topic.get("warning"):
            print(f"    WARNING: {topic['warning']}")


def show_rotation(history: dict[str, int], pillar: str | None) -> None:
    used = ", ".join(f"{p} {n}" for p, n in history.items())
    if pillar:
        print(f"Pillar for this run: {pillar} (--pillar). Posts so far: {used}")
    elif len(set(history.values())) > 1:
        print(f"Pillar history (approved briefs): {used}. Preferring the least used: "
              + ", ".join(preferred_pillars(history, 3)))


def pick_topics(kb: KnowledgeBase, generate: Generator, pillar: str | None = None,
                history: dict[str, int] | None = None, kind: str = STORY_POST) -> list[dict]:
    """Suggest topics (least-used pillars first, or the --pillar one) and let the user pick 1-3 of them.
    kind 'tip': the least-used playbook tips, picked by the code (no LLM call)."""
    history = pillar_history() if history is None else history
    show_rotation(history, pillar)
    if kind == TIP_POST:
        topics = suggest_tip_topics(kb, history=history, tips_used=tip_history(), pillar=pillar)
    else:
        topics = suggest_topics(kb, generate, history=history, pillar=pillar)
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
    topic: str | dict, kb: KnowledgeBase, template: str, platform: str, generate: Generator,
    kind: str = STORY_POST,
) -> Path | None:
    """Show the brief and loop on [a]pprove / [e]dit / [r]egenerate / [q]uit.
    Returns the approved brief's path, or None if left as draft."""
    path = save_brief(create_brief(topic, kb, template, platform, generate, kind=kind), topic_title(topic))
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
            save_brief(create_brief(topic, kb, template, platform, generate, kind=kind), topic_title(topic))
        elif choice == "q":
            print(f"Left as draft: {path}")
            return None


# ------------------------------------------------------------ PUBLISH + HYPE CHECK


def first_free_attempt(run_dir: Path, platform: str, round_no: int = 1) -> int:
    """First attempt number whose file does not exist yet (files are never overwritten)."""
    attempt = 0
    while (run_dir / f"{platform}_{version_label(attempt, round_no)}.md").exists():
        attempt += 1
    return attempt


class HypeReport:
    """Collects every checked version and rewrites <run>/hype_report.md after each check."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.sections: list[tuple[str, list, str]] = []
        self.final: dict[str, bool] = {}  # platform -> ready?
        self.outcomes: dict[str, str] = {}  # platform -> one-line outcome for the summary
        self.fact_checks: list[fact_check.FactCheck] = []

    def add(self, name: str, results: list, note: str = "") -> None:
        self.sections.append((name, results, note))
        self.write()

    def note(self, name: str, note: str) -> None:
        self.sections = [(n, r, note if n == name else old) for n, r, old in self.sections]
        self.write()

    def write(self) -> None:
        overall = all(self.final.values()) if self.final else None
        text = hype_check.render_report(self.sections, overall)
        if self.fact_checks:
            text += "\n" + fact_check.render_section(self.fact_checks)
        self.path.write_text(text, encoding="utf-8")


def length_problem(results: list) -> str:
    """Details of a failed word-count check, or ''."""
    failed = next((r for r in results if r.check.startswith("Word count") and not r.passed), None)
    return failed.details if failed else ""


_CASE_FIELD = re.compile(r"^\s*-\s+\*\*(.+?):\*\*\s*(.+)$")
_CASE_SUB = re.compile(r"^\s{2,}-\s+(.+)$")
_SKIP_FIELDS = ("who was involved", "still has a day job", "what was difficult or did not work")


def case_details(brief_text: str, kb: KnowledgeBase, post_text: str = "") -> list[str]:
    """Fact lines from the case the post is about (the brief's source, or the person a revised
    post switched to): '- **Field:** value' and its sub-bullets."""
    details = []
    lines = [line for item in story_items(brief_text, load_approved_items(kb), post_text)
             for line in item["text"].splitlines()]
    for line in lines:
        if field := _CASE_FIELD.match(line):
            name, value = field.group(1).strip(), field.group(2).strip()
            if name.lower() not in _SKIP_FIELDS and value.lower() != "not stated":
                details.append(f"{name}: {value}")
        elif sub := _CASE_SUB.match(line):
            details.append(sub.group(1).strip())
    return details


def _content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9$,%]+", text.lower()) if len(w) > 3}


def length_fix_instruction(post_text: str, brief_text: str, kb: KnowledgeBase, rules: hype_check.Rules) -> str:
    """A concrete fix for a LinkedIn post that is too short or too long, or '' if the length is fine.
    Too short: add ONE 2-sentence paragraph, using a case detail that is not in the post yet."""
    count = len(hype_check.words(hype_check.remove_disclaimer(hype_check.strip_status(post_text), rules.disclaimer)))
    low, high = hype_check.LINKEDIN_WORDS
    if count > high:
        return (f"- LENGTH: the post has {count} words; the maximum is {high}. Remove the second sentence of "
                "one numbered point. Change nothing else.")
    if count >= low:
        return ""
    used = _content_words(post_text)
    unused = [d for d in case_details(brief_text, kb, post_text) if len(_content_words(d) & used) < 0.6 * len(_content_words(d) or {1})]
    lines = [f"- LENGTH: the post has {count} words; it needs at least {low}. Do NOT shorten or remove anything.",
             "  Add ONE new paragraph of exactly 2 sentences (10 to 16 words each) right before the question.",
             "  Keep every other paragraph exactly as it is, except where another check above requires a change."]
    if unused:
        lines.append("  Build the new paragraph on one of these details from the case file (keep its numbers as written):")
        lines += [f"    - {d}" for d in unused[:3]]
    return "\n".join(lines)


def publish_model(cli_model: str) -> str:
    """PUBLISH_MODEL from .env (or the environment) for the publish step; else the --model value."""
    return os.getenv("PUBLISH_MODEL", "").strip() or cli_model


def publish_platform(
    brief_path: Path,
    kb: KnowledgeBase,
    platform: str,
    generate: Generator,
    rules: hype_check.Rules,
    report: HypeReport,
    round_no: int = 1,
    write: Callable[[str, str], str] | None = None,
) -> Path | None:
    """PUBLISH one platform, hype-check it, retry once automatically, then ask.
    Returns the path marked `status: ready`, or None.

    `write(fix_instructions, previous_draft)` makes the text: `publish_post` by default,
    `revise_post` in an ITERATE round (`round_no` 2, 3...: files v2, v2b...)."""
    if write is None:
        def write(fixes: str, previous: str) -> str:
            return publish_post(brief_path, kb, platform, generate, fix_instructions=fixes, previous_draft=previous)
    run_dir = brief_path.parent
    report.outcomes.pop(platform, None)  # a new round: the previous round's outcome no longer applies
    attempt = first_free_attempt(run_dir, platform, round_no)
    text = write("", "")
    auto_retry_done = False
    while True:
        path = save_post(text, run_dir, platform, attempt, round_no)
        results = hype_check.check_post(text, platform, rules)
        report.add(path.name, results)
        print(hype_check.summary(path.name, results))
        if hype_check.passed(results):
            mark_post(path, READY_STATUS)
            report.final[platform] = True
            report.note(path.name, "Status: ready (passed the hype check).")
            report.outcomes[platform] = f"READY ({path.name})"
            print(f"Ready: {path}")
            return path
        mark_post(path, FAILED_STATUS)
        fixes = hype_check.fix_instructions(results)
        if platform == "linkedin" and length_problem(results):
            fixes += "\n" + length_fix_instruction(text, brief_path.read_text(encoding="utf-8"), kb, rules)
        if not auto_retry_done:
            auto_retry_done = True
            print("Regenerating once with the failed checks as fix instructions...")
        else:
            if length := length_problem(results):
                model = os.getenv("PUBLISH_MODEL", "").strip()
                hint = (f"This was with PUBLISH_MODEL={model}." if model
                        else "Try a stronger model for publishing: set PUBLISH_MODEL in .env.")
                message = f"LENGTH STILL FAILS after the automatic retry: {length}. {hint}"
                print(message)
                report.note(path.name, message)
                report.outcomes[platform] = f"NOT READY ({path.name}): {message}"
            print(f"\n{hype_check.render_section(path.name, results)}")
            choice = ""
            while choice not in ("a", "r", "q"):
                choice = input("[a]ccept anyway / [r]egenerate / [q]uit: ").strip().lower()
            if choice == "a":
                mark_post(path, READY_STATUS)
                report.final[platform] = True
                report.note(path.name, "Status: ready (FAILED checks, accepted anyway by a human).")
                report.outcomes[platform] = f"READY, accepted with failed checks ({path.name})"
                print(f"Accepted anyway, marked ready: {path}")
                return path
            if choice == "q":
                report.final[platform] = False
                report.write()
                report.outcomes.setdefault(platform, f"NOT READY ({path.name}): "
                                           + "; ".join(r.check for r in hype_check.failed_checks(results)))
                print(f"Not ready: {path}")
                return None
        attempt += 1
        text = write(fixes, text)


def render_images(ready_posts: list[Path], rules: hype_check.Rules) -> list[Path]:
    """IMAGES for posts marked `status: ready`. A layout or colour error is reported, not fatal:
    the post stays ready, only its images are missing."""
    images: list[Path] = []
    for post in ready_posts:
        try:
            paths = image_renderer.render_post(post, rules)
        except (image_renderer.TextDoesNotFitError, image_renderer.PostNotReadyError, ValueError) as err:
            print(f"No images for {post.name}: {err}")
            continue
        print(f"\n--- IMAGES: {post.name} ---")
        for path in paths:
            print(path)
        if post.name.startswith("instagram"):
            print(paths[0].parent / "visual_notes.md")
        images += paths
    return images


def check_facts(path: Path, platform: str, brief_path: Path, kb: KnowledgeBase, generate: Generator,
                rules: hype_check.Rules, report: HypeReport) -> fact_check.FactCheck:
    """FACT CHECK one ready post; the result goes into hype_report.md and the platform's outcome."""
    check = fact_check.run_fact_check(path.name, path.read_text(encoding="utf-8"),
                                      brief_path.read_text(encoding="utf-8"), kb, generate, rules.disclaimer)
    report.fact_checks.append(check)
    report.write()
    print(check.summary)
    if check.flagged or not check.checked:
        report.outcomes[platform] += f"; {check.summary.split(': ', 1)[1]}"
    return check


def print_summary(report: HypeReport, platforms: list[str]) -> None:
    print("\n--- SUMMARY ---")
    for name in platforms:
        if name in report.outcomes:
            print(f"{name}: {report.outcomes[name]}")
    print(f"Hype report: {report.path}")


def publish_and_check(
    brief_path: Path,
    kb: KnowledgeBase,
    platform: str,
    generate: Generator,
    images: bool = True,
    fact_check_posts: bool = False,
    check_generate: Generator | None = None,
    iterate_posts: bool = False,
) -> list[Path]:
    """PUBLISH + HYPE CHECK (+ FACT CHECK of ready posts, + IMAGES) for each platform of the run folder,
    then (with `iterate_posts`) ITERATE on human feedback until [d]one.

    `generate` writes the posts (PUBLISH_MODEL); `check_generate` runs the fact check (default: `generate`).
    The fact check only adds flags to hype_report.md: it never changes a post's status.
    Returns the ready posts of the last round (one per platform at most)."""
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
            if fact_check_posts:
                check_facts(path, name, brief_path, kb, check_generate or generate, rules, report)
    print_summary(report, list(platforms_for(platform)))
    if images and ready:
        render_images(ready, rules)
    if iterate_posts and ready:
        ready = iterate(brief_path, kb, ready, generate, rules, report, images=images,
                        fact_check_posts=fact_check_posts, check_generate=check_generate)
    return ready


# ------------------------------------------------------------------------ ITERATE


def platform_of(path: Path) -> str:
    return path.name.split("_", 1)[0]


def next_round(run_dir: Path) -> int:
    """The first feedback round number (2, 3...) with no posts, feedback or change summary yet."""
    round_no = 2
    while (any(run_dir.glob(f"*_v{round_no}.md")) or any(run_dir.glob(f"*_v{round_no}[b-z].md"))
           or (run_dir / f"feedback_v{round_no - 1}.md").exists()):
        round_no += 1
    return round_no


def ask_feedback() -> str | None:
    """[f]eedback / [d]one. Returns the feedback text, or None when done (also at end of input)."""
    try:
        while True:
            choice = input("\n[f]eedback / [d]one: ").strip().lower()
            if choice == "d":
                return None
            if choice == "f":
                text = input("Your feedback (one line, e.g. \"less formal, stronger slide 1 headline\"): ").strip()
                if text:
                    return text
                print("Empty feedback: nothing to revise.")
    except EOFError:
        return None


def save_feedback(run_dir: Path, round_from: int, feedback: str, posts: list[Path]) -> Path:
    """feedback_v<N>.md: the human feedback on round N's ready posts. Never overwrites."""
    path = run_dir / f"feedback_v{round_from}.md"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    lines = [f"# Feedback on v{round_from}", "", f"Posts: {', '.join(p.name for p in posts)}", "",
             "## Feedback", "", feedback.strip(), ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def revise_round(brief_path: Path, kb: KnowledgeBase, current: dict[str, Path], feedback: str, round_no: int,
                 generate: Generator, rules: hype_check.Rules, report: HypeReport, fact_check_posts: bool,
                 check_generate: Generator | None) -> list[change_summary.Revision]:
    """One ITERATE round: revise every current ready post with the same checks as PUBLISH."""
    old_facts = {c.post: c for c in report.fact_checks}
    revisions = []
    for platform, base in current.items():
        print(f"\n--- REVISE: {PLATFORM_NAMES.get(platform, platform)} ({base.name} -> v{round_no}) ---")
        base_text = base.read_text(encoding="utf-8")

        def write(fixes: str, previous: str, platform: str = platform, base_text: str = base_text) -> str:
            return revise_post(base_text, feedback, brief_path, kb, platform, generate,
                               fix_instructions=fixes, previous_draft=previous)

        before = len(report.sections)
        path = publish_platform(brief_path, kb, platform, generate, rules, report, round_no=round_no, write=write)
        new_name, new_results, _ = report.sections[-1] if len(report.sections) > before else (None, [], "")
        if path is None:
            report.outcomes[platform] = report.outcomes.get(platform, "NOT READY") + f"; {base.name} stays the ready version"
        new_fact = None
        if path and fact_check_posts:
            new_fact = check_facts(path, platform, brief_path, kb, check_generate or generate, rules, report)
        revisions.append(change_summary.Revision(
            platform=platform, old_path=base, old_results=hype_check.check_post(base_text, platform, rules),
            old_fact=old_facts.get(base.name), new_path=brief_path.parent / new_name if new_name else None,
            new_results=new_results, new_fact=new_fact, ready=path is not None))
    return revisions


def iterate(
    brief_path: Path,
    kb: KnowledgeBase,
    ready: list[Path],
    generate: Generator,
    rules: hype_check.Rules,
    report: HypeReport,
    images: bool = True,
    fact_check_posts: bool = False,
    check_generate: Generator | None = None,
) -> list[Path]:
    """ITERATE: ask [f]eedback / [d]one after the posts are ready. Each round saves feedback_vN.md,
    revises every ready post into v(N+1) (hype check + one retry + fact check, never overwriting),
    renders slides_v(N+1)/ and linkedin_cover_v(N+1).png, and writes changes_vN_to_v(N+1).md.
    A revision that does not pass is not marked ready; the previous ready version stays current."""
    run_dir = brief_path.parent
    current = {platform_of(p): p for p in ready}
    while feedback := ask_feedback():
        round_no = next_round(run_dir)
        saved = save_feedback(run_dir, round_no - 1, feedback, list(current.values()))
        print(f"Feedback saved: {saved}")
        revisions = revise_round(brief_path, kb, current, feedback, round_no, generate, rules, report,
                                 fact_check_posts, check_generate)
        print_summary(report, [r.platform for r in revisions])
        new_ready = [r.new_path for r in revisions if r.ready and r.new_path]
        if images and new_ready:
            render_images(new_ready, rules)
        changes = run_dir / f"changes_v{round_no - 1}_to_v{round_no}.md"
        changes.write_text(change_summary.render_changes(round_no - 1, round_no, feedback, revisions,
                                                         rules.disclaimer), encoding="utf-8")
        print(f"Change summary: {changes}")
        current.update({platform_of(p): p for p in new_ready})
    print("Done: " + ", ".join(str(p) for p in current.values()))
    return list(current.values())


def main(argv: list[str] | None = None) -> None:
    """MONITOR (optional collect + topic suggestions) -> BRIEF with approval -> PUBLISH + HYPE CHECK."""
    args = build_parser().parse_args(argv)
    generate = partial(generate_text, provider=args.provider, model=args.model)
    publish_generate = partial(generate_text, provider=args.provider, model=publish_model(args.model))
    check_generate = partial(generate_text, provider=args.provider, model=args.model, temperature=0)
    if publish_model(args.model) != args.model:
        print(f"Publish model: {publish_model(args.model)} (PUBLISH_MODEL); other steps: {args.model}")
    kb = KnowledgeBase(args.kb)
    try:  # stop before any LLM call if the disclaimer or the approved playbook is missing
        items = load_approved_items(kb)
        brand_disclaimer(items)
        require_playbook(items)
    except (MissingDisclaimerError, MissingPlaybookError) as err:
        raise SystemExit(f"Error: {err}") from None
    if args.brief:
        publish_and_check(args.brief, kb, args.platform, publish_generate, images=args.images,
                          fact_check_posts=args.fact_check, check_generate=check_generate,
                          iterate_posts=args.iterate)
        return
    if args.collect:
        run_case_collector()
        print("New cases are drafts: approve them before they are used.")
    if args.topic and args.pillar:
        print("Note: --pillar applies to suggested topics; with --topic the pillar is chosen for the topic.")
    topics: list[str | dict] = [args.topic] if args.topic else list(pick_topics(kb, generate, args.pillar, kind=args.kind))
    for topic in topics:
        template = args.template or (topic.get("template") if isinstance(topic, dict) else None) or "claim_vs_reality"
        brief_path = review_brief(topic, kb, template, args.platform, generate, kind=args.kind)
        if not brief_path:
            break
        publish_and_check(brief_path, kb, args.platform, publish_generate, images=args.images,
                          fact_check_posts=args.fact_check, check_generate=check_generate,
                          iterate_posts=args.iterate)


if __name__ == "__main__":
    main()
