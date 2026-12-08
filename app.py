"""Gradio interface for The Know-How content workflow.

Run with:
    python app.py
"""

from datetime import datetime
import difflib
import inspect
from functools import partial
from html import escape
from pathlib import Path
import re
import traceback

import gradio as gr

from src.content_pipeline import (
    approve_brief,
    brief_field,
    create_brief,
    find_item,
    is_fact_source,
    PLATFORM_NAMES,
    STORY_POST,
    TIP_POST,
    load_approved_items,
    pillar_history,
    post_type,
    suggest_tip_topics,
    tip_history,
    platforms_for,
    publish_post,
    revise_post,
    save_brief,
    mark_post,
    READY_STATUS,
)
from src.brand_config import load_brand_data
from src.change_summary import what_changed
from src.fact_check import HEADING as FACT_HEADING, render_section, run_fact_check
from src.hype_check import (LINKEDIN_WORDS, check_post, fix_instructions, length_message, load_rules,
                            normalise_number, number_body, number_matches, numbers_in, passed, remove_disclaimer,
                            render_report, split_cover, split_instagram, strip_status, word_count_text, words)
from src.image_renderer import render_post
from src.knowledge_base import KnowledgeBase
from src.main import length_fix_instruction, length_problem, publish_model
from src.prompt_templates import brand_disclaimer
from src.llm_integration import generate_text


KB = KnowledgeBase()

# Brand colours come from config/brand.json (the one source). DEEP_FOREST and PLACEHOLDER are UI-only shades.
# One contrast rule everywhere (WCAG AA, ratios checked with src/image_renderer.contrast):
# - on dark green (page #2F4A3A, cards #233A2D): text is cream          8.36:1 / 10.55:1
# - on cream: text is near-black                                         14.35:1 (placeholder #66615A 5.28:1)
# - terracotta only for actions, chips and badges: cream on terracotta_dark 4.62:1
_BRAND = {name: colour["hex"] for name, colour in load_brand_data()["colours"].items()}
FOREST = _BRAND["green"]
CREAM = _BRAND["cream"]
NEAR_BLACK = _BRAND["near_black"]
TERRACOTTA_DARK = _BRAND["terracotta_dark"]
DEEP_FOREST = "#233A2D"
DIFF_RED = "#F6CFC9"  # removed text in the v1 / v2 comparison (near-black on it: 11.7:1)
DIFF_GREEN = "#CDEBD3"  # added text (near-black on it: 13.0:1)
PLACEHOLDER = "#66615A"


def build_theme() -> gr.themes.Base:
    """Gradio theme variables, so every built-in component follows the contrast rule above."""
    colours = dict(
        body_background_fill=FOREST,
        body_text_color=CREAM,
        body_text_color_subdued=CREAM,
        background_fill_primary=DEEP_FOREST,
        background_fill_secondary=DEEP_FOREST,
        border_color_primary="rgba(244, 237, 228, 0.28)",
        block_background_fill="transparent",
        block_border_color="transparent",
        block_label_background_fill="transparent",
        block_label_text_color=CREAM,
        block_title_text_color=CREAM,
        block_info_text_color=CREAM,
        input_background_fill=CREAM,
        input_border_color=CREAM,
        input_placeholder_color=PLACEHOLDER,
        checkbox_label_background_fill="transparent",
        checkbox_label_background_fill_hover="rgba(244, 237, 228, 0.08)",
        checkbox_label_background_fill_selected=CREAM,
        checkbox_label_border_color="rgba(244, 237, 228, 0.45)",
        checkbox_label_border_color_selected=CREAM,
        checkbox_label_text_color=CREAM,
        checkbox_label_text_color_selected=NEAR_BLACK,
        button_primary_background_fill=TERRACOTTA_DARK,
        button_primary_background_fill_hover=TERRACOTTA_DARK,
        button_primary_border_color=TERRACOTTA_DARK,
        button_primary_text_color=CREAM,
        button_secondary_background_fill="transparent",
        button_secondary_background_fill_hover="rgba(244, 237, 228, 0.10)",
        button_secondary_border_color="rgba(244, 237, 228, 0.6)",
        button_secondary_text_color=CREAM,
        button_border_width="1px",
        accordion_text_color=CREAM,
        link_text_color=CREAM,
        link_text_color_hover=CREAM,
        link_text_color_active=CREAM,
        link_text_color_visited=CREAM,
        code_background_fill="rgba(244, 237, 228, 0.12)",
        table_text_color=CREAM,
        table_border_color="rgba(244, 237, 228, 0.28)",
        table_even_background_fill=DEEP_FOREST,
        table_odd_background_fill=FOREST,
        color_accent=TERRACOTTA_DARK,
        color_accent_soft="rgba(244, 237, 228, 0.12)",
    )
    # Same colours in light and dark mode (Gradio switches to *_dark when the system prefers dark).
    accepted = inspect.signature(gr.themes.Base.set).parameters
    dark = {f"{name}_dark": value for name, value in colours.items() if f"{name}_dark" in accepted}
    return _KnowHowTheme().set(**colours, **dark)


class _KnowHowTheme(gr.themes.Base):
    """Adds dark text in inputs to the theme's stylesheet. The login screen loads the theme but not
    CUSTOM_CSS, so without this the username and password are typed cream on cream."""

    def _get_theme_css(self):
        return super()._get_theme_css() + "\ninput, textarea { color: " + NEAR_BLACK + " !important; }\n"


CUSTOM_CSS = """
.gradio-container {
    max-width: 1180px !important;
    margin: 0 auto !important;
    padding: 28px 24px 42px !important;
}

/* Gradio draws field borders with a background colour behind .form: keep fields on the dark card. */
.form, .block.form {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    gap: 14px !important;
}

/* On cream: near-black text (inputs, dropdowns, previews). */
input, textarea, .wrap input, .secondary-wrap input {
    color: __NEAR_BLACK__ !important;
}

#hero {
    padding: 12px 0 26px;
    border-bottom: 1px solid rgba(244, 237, 228, 0.18);
    margin-bottom: 22px;
}

#hero .eyebrow {
    background: __CREAM__;
    border-radius: 999px;
    color: __NEAR_BLACK__;
    display: inline-block;
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.16em;
    padding: 6px 14px;
    text-transform: uppercase;
}

#hero h1 {
    color: __CREAM__;
    font-size: clamp(2.2rem, 5vw, 4.5rem);
    line-height: 0.98;
    margin: 14px 0 12px;
    max-width: 780px;
}

#hero p {
    color: __CREAM__;
    font-size: 1.05rem;
    max-width: 650px;
    margin: 0;
}

/* Step bar: ① Brief → ② Post → ③ Feedback. Current = terracotta action; done = cream outline;
   locked = dashed outline (still cream text, so the "why" stays readable). */
#step-bar {
    align-items: center;
    gap: 8px !important;
    margin-bottom: 18px;
}

#step-bar .step-arrow {
    color: __CREAM__;
    font-size: 1.4rem;
    font-weight: 800;
    text-align: center;
}

.step-button {
    border-radius: 999px !important;
    font-size: 1.05rem !important;
    font-weight: 800 !important;
    min-height: 48px !important;
}

.step-button:disabled, .step-button[disabled] {
    background: transparent !important;
    border: 1px dashed rgba(244, 237, 228, 0.6) !important;
    color: __CREAM__ !important;
    cursor: not-allowed !important;
    opacity: 1 !important;
}

/* The real tabs only hold the steps; the step bar replaces their buttons. */
#step-tabs > .tab-wrapper, #step-tabs > div > .tab-wrapper, #step-tabs .tab-container[role="tablist"] {
    display: none !important;
}

#step-tabs {
    border: none !important;
}

.step-instruction p {
    color: __CREAM__ !important;
    font-size: 1.05rem !important;
    font-weight: 700 !important;
    margin: 0 0 14px !important;
}

.section-card {
    background: __DEEP_FOREST__ !important;
    border: 1px solid rgba(244, 237, 228, 0.14) !important;
    border-radius: 18px !important;
    padding: 22px !important;
    box-shadow: 0 16px 34px rgba(20, 34, 26, 0.18);
}

/* Section headings: cream chip with near-black text. */
.section-heading h2, .section-heading h3 {
    background: __CREAM__ !important;
    border-radius: 999px !important;
    color: __NEAR_BLACK__ !important;
    display: inline-block !important;
    font-weight: 800 !important;
    margin: 0 0 10px !important;
    padding: 8px 18px !important;
}

.section-heading h2 {
    font-size: 1.15rem !important;
}

.section-heading h3 {
    font-size: 1rem !important;
}

.workflow-note, .workflow-note p, .workflow-note li, .workflow-note h3, .workflow-note h4,
.workflow-note strong, #sources-panel, #sources-panel p, #sources-panel li, #sources-panel strong {
    color: __CREAM__ !important;
}

.workflow-note {
    font-size: 0.95rem !important;
}

/* Demo ideas: chips that wrap the full text. */
.idea-chip {
    border: 1px solid rgba(244, 237, 228, 0.6) !important;
    font-size: 0.95rem !important;
    border-radius: 14px !important;
    height: auto !important;
    line-height: 1.35 !important;
    min-height: 44px !important;
    padding: 10px 14px !important;
    text-align: left !important;
    white-space: normal !important;
}

.status-line p {
    color: __CREAM__ !important;
    font-weight: 700 !important;
    margin: 6px 0 !important;
}

.next-button {
    font-size: 1.05rem !important;
}

/* Hype check badges. */
.hype-badges {
    display: grid;
    gap: 12px;
}

.hype-card {
    border: 1px solid rgba(244, 237, 228, 0.28);
    border-radius: 14px;
    color: __CREAM__;
    padding: 12px 16px;
}

.hype-card ul {
    margin: 8px 0 0 18px;
    padding: 0;
}

.hype-card li {
    color: __CREAM__;
    margin: 4px 0;
}

.badge {
    border-radius: 999px;
    display: inline-block;
    font-size: 0.85rem;
    font-weight: 800;
    margin-right: 8px;
    padding: 3px 12px;
}

.badge-pass {
    background: __CREAM__;
    color: __NEAR_BLACK__;
}

.badge-fix {
    background: __TERRACOTTA_DARK__;
    color: __CREAM__;
}

.empty-state {
    border: 1px dashed rgba(244, 237, 228, 0.45);
    border-radius: 14px;
    color: __CREAM__;
    padding: 18px;
}

.social-preview, .carousel-preview {
    background: __CREAM__;
    border-radius: 16px;
    color: __NEAR_BLACK__;
    padding: 18px;
    min-height: 220px;
}

.social-profile {
    align-items: center;
    display: flex;
    gap: 10px;
    margin-bottom: 16px;
}

.social-profile strong, .social-profile small {
    color: __NEAR_BLACK__;
}

.social-profile small {
    display: block;
    font-size: 0.78rem;
    margin-top: 2px;
}

.avatar {
    align-items: center;
    background: __TERRACOTTA_DARK__;
    border-radius: 50%;
    color: __CREAM__;
    display: inline-flex;
    font-weight: 800;
    height: 38px;
    justify-content: center;
    width: 38px;
}

.social-copy p {
    color: __NEAR_BLACK__;
    line-height: 1.5;
    margin: 0 0 10px;
    white-space: pre-wrap;
}

.social-actions {
    border-top: 1px solid rgba(30, 30, 30, 0.15);
    color: __NEAR_BLACK__;
    font-size: 0.82rem;
    margin-top: 16px;
    padding-top: 12px;
}

.carousel-preview {
    display: flex;
    gap: 12px;
    overflow-x: auto;
}

.carousel-slide {
    background: __FOREST__;
    border-radius: 12px;
    color: __CREAM__;
    flex: 0 0 190px;
    min-height: 220px;
    padding: 16px;
}

.carousel-slide h3, .carousel-slide p, .slide-number {
    color: __CREAM__;
}

.carousel-slide h3 {
    font-size: 1rem;
    line-height: 1.15;
    margin: 28px 0 14px;
}

.carousel-slide p {
    font-size: 0.84rem;
    line-height: 1.45;
}

.slide-number {
    font-size: 0.72rem;
    font-weight: 800;
    text-transform: uppercase;
}

/* Links on dark green (file sizes in the download lists, markdown links): cream, never Gradio's blue. */
a, a:visited, .file-preview a, .file-preview td, .download a, .prose a {
    color: __CREAM__ !important;
    text-decoration-color: rgba(244, 237, 228, 0.6) !important;
}

.social-preview a, .carousel-preview a {
    color: __NEAR_BLACK__ !important;
}

/* A real error (API key, network, images): cream panel, near-black text, terracotta edge as the signal. */
.error-panel {
    background: __CREAM__;
    border-left: 6px solid __TERRACOTTA_DARK__;
    border-radius: 12px;
    color: __NEAR_BLACK__;
    font-size: 1rem;
    padding: 14px 18px;
}

.error-panel strong {
    color: __NEAR_BLACK__;
}

/* Instagram slides not drawn yet: a message instead of empty boxes. */
.slides-pending {
    border: 1px dashed rgba(244, 237, 228, 0.6);
    border-radius: 14px;
    color: __CREAM__;
    padding: 16px 18px;
}

.slides-pending p, .slides-pending li, .slides-pending strong {
    color: __CREAM__;
}

.slides-pending-title {
    font-size: 1.05rem;
    font-weight: 800;
    margin: 0 0 8px;
}

.slides-pending ul {
    margin: 0 0 10px 18px;
    padding: 0;
}

/* v1 / v2 comparison: cream columns with near-black text; removed = light red (struck through),
   added = light green. Never colour alone: struck through vs plain, and the column labels say it. */
.compare-platform {
    margin-bottom: 18px;
}

.compare-platform h4, .what-changed, .what-changed li, .what-changed strong {
    color: __CREAM__ !important;
}

.what-changed ul {
    margin: 6px 0 12px 18px;
}

.compare-grid {
    display: grid;
    gap: 12px;
    grid-template-columns: 1fr 1fr;
}

.compare-col {
    background: __CREAM__;
    border-radius: 14px;
    color: __NEAR_BLACK__;
    padding: 14px 16px;
}

.compare-label {
    color: __NEAR_BLACK__;
    font-size: 0.82rem;
    font-weight: 800;
    margin-bottom: 8px;
    text-transform: uppercase;
}

.compare-text {
    color: __NEAR_BLACK__;
    line-height: 1.5;
    white-space: pre-wrap;
}

.diff-del, .compare-label .diff-del {
    background: __DIFF_RED__;
    color: __NEAR_BLACK__;
    text-decoration: line-through;
    border-radius: 4px;
    padding: 0 2px;
}

.diff-add, .compare-label .diff-add {
    background: __DIFF_GREEN__;
    color: __NEAR_BLACK__;
    text-decoration: none;
    border-radius: 4px;
    padding: 0 2px;
}

@media (max-width: 760px) {
    .compare-grid {
        grid-template-columns: 1fr;
    }
}

#footer {
    color: __CREAM__;
    font-size: 0.85rem;
    padding-top: 24px;
    text-align: center;
}
"""
for _token, _value in {"__CREAM__": CREAM, "__NEAR_BLACK__": NEAR_BLACK, "__FOREST__": FOREST,
                       "__TERRACOTTA_DARK__": TERRACOTTA_DARK, "__DEEP_FOREST__": DEEP_FOREST,
                       "__DIFF_RED__": DIFF_RED, "__DIFF_GREEN__": DIFF_GREEN}.items():
    CUSTOM_CSS = CUSTOM_CSS.replace(_token, _value)


def _generator(model: str):
    return partial(generate_text, model=model.strip() or "gpt-4o-mini")


def _post_generator(model: str):
    """The model that writes the posts: PUBLISH_MODEL from .env (like the CLI), else the Advanced model.
    gpt-4o-mini alone keeps writing LinkedIn posts under 120 words and step labels as slide headlines."""
    return _generator(publish_model(model))


def _fact_generator(model: str, enabled: bool = True):
    """The AI fact check: the Advanced model at temperature 0, like the CLI's --fact-check (not PUBLISH_MODEL).
    None when the fact check is switched off under Advanced."""
    return partial(generate_text, model=model.strip() or "gpt-4o-mini", temperature=0) if enabled else None


FACT_FAILED = "Fact check could not run:"


def fact_check_section(post_path: Path, text: str, brief: str, rules, generator) -> str:
    """The fact check of one ready post as a hype-report section. It only flags, never blocks:
    an API error is noted here and the post stays ready."""
    try:
        check = run_fact_check(post_path.name, text, brief, KB, generator, rules.disclaimer)
    except Exception as exc:
        traceback.print_exc()  # details for the terminal only
        return f"## {FACT_HEADING}\n\n{FACT_FAILED} {type(exc).__name__}: {exc}. Check every number by hand.\n"
    return render_section([check])


def save_generated(text: str, brief_path: str, platform: str, label: str) -> str:
    """Save a generated draft beside its approved brief for download."""
    folder = Path(brief_path).parent
    stamp = datetime.now().strftime("%H%M%S")
    path = folder / f"{platform}_{label}_{stamp}.md"
    path.write_text(text, encoding="utf-8")
    return str(path)


def run_hype_check_and_images(text: str, brief: str, path: str, platform: str,
                              fact_generator=None) -> tuple[str, list[str]]:
    """Run the real rule-based hype check and render images only for ready posts.
    A ready post also gets the AI fact check when `fact_generator` is given (one extra LLM call)."""
    post_path = Path(path)
    rules = load_rules(KB, brief)
    results = check_post(text, platform, rules)
    report = render_report([(post_path.name, results, "")])
    report_path = post_path.with_name(f"{post_path.stem}_hype_report.md")
    report_path.write_text(report, encoding="utf-8")
    if not passed(results):
        return report, []
    mark_post(post_path, READY_STATUS)
    if fact_generator is not None:
        report = report.rstrip() + "\n\n" + fact_check_section(post_path, text, brief, rules, fact_generator)
        report_path.write_text(report, encoding="utf-8")
    images, error = _draw_images(post_path, rules)
    return (report + f"\n\n{IMAGES_FAILED} {error}\n" if error else report), images


IMAGES_FAILED = "Images not drawn:"


def _draw_images(post_path: Path, rules) -> tuple[list[str], str]:
    """(image paths, '') or ([], what went wrong): a rendering error must not lose the post."""
    try:
        return [str(image) for image in render_post(post_path, rules)], ""
    except Exception as exc:
        traceback.print_exc()  # details for the terminal only
        return [], f"{type(exc).__name__}: {exc}"


def _image_error(report: str) -> str:
    line = next((line for line in report.splitlines() if line.startswith(IMAGES_FAILED)), "")
    return line.removeprefix(IMAGES_FAILED).strip()


def _diff_columns(old: str, new: str) -> tuple[str, str]:
    """Word-level diff as two HTML columns: removed words in v1, added words in v2."""
    a, b = re.split(r"(\s+)", old), re.split(r"(\s+)", new)
    left, right = [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        removed, added = escape("".join(a[i1:i2])), escape("".join(b[j1:j2]))
        if tag == "equal":
            left.append(removed)
            right.append(added)
            continue
        if removed.strip():
            left.append(f"<del class='diff-del'>{removed}</del>")
        if added.strip():
            right.append(f"<ins class='diff-add'>{added}</ins>")
    return "".join(left), "".join(right)


def change_bullets(old: str, new: str, platform: str, disclaimer: str = "") -> list[str]:
    """2–4 plain-language bullets from change_summary.what_changed."""
    changes = what_changed(old, new, platform, disclaimer)
    return changes if len(changes) <= 4 else [*changes[:3], f"…and {len(changes) - 3} more changes (see below)"]


def comparison_view(history: dict) -> str:
    """For each revised platform: "What changed" bullets, then the last two versions side by side."""
    if not history or not any(len(items) > 1 for items in history.values()):
        return EMPTY_COMPARISON
    try:
        disclaimer = brand_disclaimer(load_approved_items(KB))
    except Exception:
        disclaimer = ""
    blocks = []
    for platform, versions in history.items():
        if len(versions) < 2:
            continue
        old, new = strip_status(versions[-2]).strip(), strip_status(versions[-1]).strip()
        before, after = len(versions) - 1, len(versions)
        bullets = "".join(f"<li>{escape(c)}</li>" for c in change_bullets(old, new, platform, disclaimer))
        left, right = _diff_columns(old, new)
        blocks.append(
            f"<div class='compare-platform'><h4>{PLATFORM_NAMES.get(platform, platform)}: v{before} → v{after}</h4>"
            f"<div class='what-changed'><strong>What changed</strong><ul>{bullets}</ul></div>"
            "<div class='compare-grid'>"
            f"<div class='compare-col'><div class='compare-label'>v{before} · before "
            "<span class='diff-del'>removed</span></div>"
            f"<div class='compare-text'>{left}</div></div>"
            f"<div class='compare-col'><div class='compare-label'>v{after} · after "
            "<span class='diff-add'>added</span></div>"
            f"<div class='compare-text'>{right}</div></div>"
            "</div></div>"
        )
    return "<div class='compare'>" + "".join(blocks) + "</div>"


def brief_rationale(brief: str) -> str:
    """Explain the strategic choices made in the brief."""
    if not brief.strip():
        return ""
    if post_type(brief) == TIP_POST:
        return (
            "### Why this brief was created\n\n"
            "- **Post type:** Tip only: our advice from the playbook, no story and no numbers\n"
            f"- **Audience:** {brief_field(brief, 'Persona / audience') or 'Not stated'}\n"
            f"- **Angle:** {brief_field(brief, 'Angle') or 'Not stated'}\n"
            f"- **Pillar:** {brief_field(brief, 'Pillar') or 'Not stated'}\n"
            f"- **Tip:** {brief_field(brief, 'Tip') or 'Not stated'} (`primary/playbook.md`)"
        )
    return (
        "### Why this brief was created\n\n"
        "- **Post type:** Story + tip: a real story from an approved case, then our tip\n"
        f"- **Audience:** {brief_field(brief, 'Persona / audience') or 'Not stated'}\n"
        f"- **Angle:** {brief_field(brief, 'Angle') or 'Not stated'}\n"
        f"- **Key fact:** {brief_field(brief, 'Key fact') or 'Not stated'}\n"
        f"- **Source:** `{brief_field(brief, 'Source') or 'Not stated'}`\n"
        f"- **Content structure:** {brief_field(brief, 'Template') or 'Not stated'}"
    )


def platform_stats(current: dict) -> str:
    """Length per platform, counted like the hype check: "LinkedIn: 142 words · OK",
    "Instagram: 7 slides · caption 64 words"."""
    try:
        disclaimer = brand_disclaimer(load_approved_items(KB))
    except Exception:
        disclaimer = ""
    lines = []
    if text := current.get("linkedin", ""):
        body = split_cover(strip_status(text))[0]
        count = len(words(remove_disclaimer(body, disclaimer) if disclaimer else body))
        low, high = LINKEDIN_WORDS
        verdict = f"{word_count_text(count)} · OK" if low <= count <= high else length_message(count, low, high)
        lines.append(f"**LinkedIn:** {verdict}")
    if text := current.get("instagram", ""):
        slides, caption = split_instagram(strip_status(text))
        lines.append(f"**Instagram:** {len(slides)} slides · caption {word_count_text(len(words(caption)))}")
    return "\n\n".join(lines)


# A small count ("3 ideas", slide 1–7) is not a fact; a small number with a time unit ("5 weeks") is.
_TIME_UNIT = re.compile(r"^\s*(?:days?|weeks?|months?|years?|hours?|minutes?)\b", re.IGNORECASE)
_FACT_TAIL = re.compile(r"^[^\S\n]*((?:[A-Za-z][\w'’-]*[^\S\n]*){0,4})")
_TAIL_STOP = {"after", "before", "with", "and", "but", "in", "into", "to", "for", "from", "while", "on", "by", "of",
              "that", "which", "when", "who", "is", "was", "were", "are"}
_TAIL_TRIM = {"a", "an", "the"}


def fact_phrase(raw: str, after: str) -> str:
    """The number and the few words that say what it counts: "400 resume templates a month"."""
    if after.startswith("+"):  # "50+ countries"
        raw, after = raw + "+", after[1:]
    words = []
    for word in _FACT_TAIL.match(after).group(1).split():
        if word.lower() in _TAIL_STOP:
            break
        words.append(word)
    while words and words[-1].lower() in _TAIL_TRIM:
        words.pop()
    return " ".join([raw, *words])


def is_real_fact(raw: str, after: str) -> bool:
    """An amount, a percentage, a count of 10+, or a small count with a time unit."""
    value = normalise_number(raw)
    if not value or any(mark in raw for mark in "$€£%") or raw.strip()[-1:] in "kKmM":
        return bool(value)
    return float(value) >= 10 or bool(_TIME_UNIT.match(after))


def _case_label(item: dict) -> str:
    match = _NAME_LINE.search(item["text"])
    name = re.sub(r"\(.*?\)", "", match.group(1)).strip() if match else ""
    return f"{name} (`{item['path']}`)" if name else f"`{item['path']}`"


def fact_source(value: str, items: list[dict], brief_source: dict | None) -> dict | None:
    """ONE source for a number: the brief's case study first, then other approved case studies,
    then our own stories. Never brand guidelines, the playbook or past posts (style only)."""
    facts = [i for i in items if is_fact_source(i)]
    ordered = ([brief_source] if brief_source in facts else []) + \
        [i for i in facts if i["path"].startswith("secondary/")] + [i for i in facts if i["path"].startswith("primary/")]
    return next((item for item in ordered if value in numbers_in(item["text"])), None)


def citation_summary(brief: str, text: str) -> str:
    """The real facts in a draft (amounts, percentages, counts with a unit), each with its one source."""
    try:
        items = load_approved_items(KB)
        source_path = brief_field(brief, "Source") or ""
        brief_source = find_item(items, source_path) if source_path and source_path.lower() != "not stated" else None
        if brief_source and not is_fact_source(brief_source):
            brief_source = None
        lines = [f"**Brief source:** {_case_label(brief_source) if brief_source else 'not stated'}", ""]
        body = number_body(text)
        facts: dict[str, str] = {}
        for match in number_matches(body):
            raw, after = match.group(0).strip(), body[match.end(): match.end() + 40]
            if not is_real_fact(raw, after):
                continue
            phrase = fact_phrase(raw, after)
            if phrase in facts:
                continue
            item = fact_source(normalise_number(raw), items, brief_source)
            facts[phrase] = _case_label(item) if item else "**not found in an approved case study: check it**"
        if facts:
            lines += ["**Facts and their source:**", *[f"- `{fact}` — {src}" for fact, src in facts.items()]]
        else:
            lines.append("No facts with numbers in this draft.")
        return "\n".join(lines)
    except Exception as exc:
        return f"Unable to build citations: `{exc}`"


def linkedin_preview(text: str) -> str:
    """Render a lightweight LinkedIn-style preview."""
    if not text.strip():
        return "<div class='empty-state'>Your LinkedIn preview will appear here.</div>"
    paragraphs = "".join(
        f"<p>{escape(part.strip())}</p>"
        for part in text.split("\n\n")
        if part.strip()
    )
    return (
        '<div class="social-preview linkedin-preview">'
        '<div class="social-profile"><span class="avatar">TH</span>'
        '<span><strong>The Know How</strong><small>Content studio · Preview</small></span></div>'
        f'<div class="social-copy">{paragraphs}</div>'
        '<div class="social-actions">Like · Comment · Repost · Send</div>'
        '</div>'
    )


def instagram_preview(text: str) -> str:
    """Render Instagram carousel slides from the generated slide structure."""
    if not text.strip():
        return "<div class='empty-state'>Your Instagram slides will appear here.</div>"
    matches = re.split(r"(?=Slide\s+\d+:)", text, flags=re.IGNORECASE)
    slides = []
    for block in matches:
        if not re.match(r"Slide\s+\d+:", block.strip(), flags=re.IGNORECASE):
            continue
        lines = [line.strip() for line in block.strip().splitlines() if line.strip()]
        title = escape(lines[0].split(":", 1)[1].strip()) if lines else ""
        body = "<br>".join(escape(line) for line in lines[1:] if not line.startswith(("Icon:", "Visual:", "Proof:")))
        slides.append(
            f'<div class="carousel-slide"><span class="slide-number">{escape(lines[0].split(":", 1)[0])}</span>'
            f'<h3>{title}</h3><p>{body}</p></div>'
        )
    if not slides:
        slides.append('<div class="carousel-slide"><p>Generate an Instagram carousel to preview its slides.</p></div>')
    return '<div class="carousel-preview">' + "".join(slides) + "</div>"


def export_pdf(linkedin: str, instagram: str, path: str, platform: str):
    """Export the selected generated content as a simple PDF."""
    text_parts = []
    if platform in ("linkedin", "both") and linkedin.strip():
        text_parts.append("LINKEDIN\n\n" + linkedin.strip())
    if platform in ("instagram", "both") and instagram.strip():
        text_parts.append("INSTAGRAM\n\n" + instagram.strip())
    if not text_parts or not path.strip():
        raise gr.Error("Generate content before exporting a PDF.")
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

        pdf_path = Path(path).parent / f"content_export_{datetime.now().strftime('%H%M%S')}.pdf"
        styles = getSampleStyleSheet()
        story = []
        for part in text_parts:
            heading, body = part.split("\n\n", 1)
            story.extend([Paragraph(heading, styles["Title"]), Spacer(1, 6 * mm)])
            for paragraph in body.split("\n\n"):
                story.extend([Paragraph(escape(paragraph).replace("\n", "<br/>"), styles["BodyText"]), Spacer(1, 3 * mm)])
        SimpleDocTemplate(str(pdf_path), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm).build(story)
        return str(pdf_path)
    except ImportError as exc:
        raise gr.Error("PDF export needs reportlab. Run: pip install -r requirements.txt") from exc


def next_tip_topic() -> dict | None:
    """The least-used playbook tip (pillar rotation first), for a tip-only post with no topic typed."""
    topics = suggest_tip_topics(KB, count=1, history=pillar_history(), tips_used=tip_history())
    return topics[0] if topics else None


def make_brief(topic: str, tone: str, audience: str, goal: str, platform: str, template: str, model: str,
               kind: str = STORY_POST):
    """Create and save a draft brief, returning its text and path.
    kind 'tip': a tip-only brief; with no topic typed, the least-used playbook tip is used."""
    if kind == TIP_POST and not topic.strip():
        try:
            suggestion = next_tip_topic()
            if not suggestion:
                raise gr.Error("The playbook has no tips yet.")
            brief = create_brief(suggestion, KB, template, platform, generate=_generator(model), kind=TIP_POST)
            path = save_brief(brief, suggestion["title"])
            return brief, str(path), "Draft created. Review it, then click Approve brief.", brief_rationale(brief)
        except gr.Error:
            raise
        except Exception as exc:
            raise gr.Error(str(exc)) from exc
    if not topic.strip():
        raise gr.Error("Enter a content topic first.")

    try:
        request = (
            f"{topic.strip()}\n\n"
            f"Preferred tone: {tone.strip() or 'Use the brand guidelines.'}\n"
            f"Intended audience: {audience.strip() or 'Use the knowledge base audience.'}\n"
            f"Business goal: {goal.strip() or 'Create useful, trustworthy content.'}"
        )
        brief = create_brief(
            request,
            KB,
            template,
            platform,
            generate=_generator(model),
            kind=kind,
        )
        path = save_brief(brief, topic.strip())
        return brief, str(path), "Draft created. Review it, then click Approve brief.", brief_rationale(brief)
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def approve_draft(brief: str, path: str):
    """Approve the current draft so it can be published."""
    if not brief.strip() or not path.strip():
        raise gr.Error("Create a brief before approving it.")

    try:
        approved_path = Path(path)
        approved_path.write_text(brief.strip() + "\n", encoding="utf-8")
        approved_path = approve_brief(approved_path)
        approved = approved_path.read_text(encoding="utf-8")
        return approved, str(approved_path), "✅ Brief approved. You can now generate the post.", brief_rationale(approved)
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def generate_posts(brief: str, path: str, platform: str, model: str, fact_check: bool = True):
    """PUBLISH one or both platform posts from an approved brief. A post that fails the hype check gets ONE
    automatic retry with the failed checks as fix instructions (v1, then v1b); if it still fails it is left
    "pending" for the human: Fix automatically, or Accept anyway."""
    if not brief.strip() or not path.strip():
        raise gr.Error("Create and approve a brief before generating content.")

    try:
        generator, facts = _post_generator(model), _fact_generator(model, fact_check)
        state = _copy_state({})
        downloads, pending = [], []
        for selected in platforms_for(platform):
            result = publish_once(path, selected, generator, "v1", brief, facts=facts)
            downloads.append(result["path"])
            if not result["passed"]:  # one automatic retry
                result = publish_once(path, selected, generator, "v1b", brief, failed_text=result["text"],
                                      facts=facts)
                downloads.append(result["path"])
            _store(state, selected, result)
            state["history"][selected] = [result["text"]]
            if not result["passed"]:
                pending.append(selected)
        state["pending"] = pending
        status = (f"{_names(pending)} still needs a fix after the automatic retry. Choose Fix automatically or "
                  "Accept anyway. Images are drawn only for posts that pass (or that you accept)." if pending
                  else "✓ Post created. Check the badge below, then give feedback.")
        return _state_outputs(state, brief, status, downloads)
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def publish_once(path: str, platform: str, generator, label: str, brief: str, failed_text: str = "",
                 facts=None) -> dict:
    """One PUBLISH call (with fix instructions when `failed_text` is given), saved and hype-checked."""
    fixes = retry_fixes(failed_text, brief, platform) if failed_text else ""
    text = publish_post(Path(path), KB, platform, generate=generator, fix_instructions=fixes,
                        previous_draft=failed_text)
    out = save_generated(text, path, platform, label)
    report, images = run_hype_check_and_images(text, brief, out, platform, fact_generator=facts)
    return {"text": text, "path": out, "report": report, "images": images, "passed": report_passed(report),
            "image_error": _image_error(report)}


def report_passed(report: str) -> bool:
    return report.lstrip().startswith("# Hype check: PASS")


def retry_fixes(text: str, brief: str, platform: str) -> str:
    """The failed checks as fix instructions, the same way PUBLISH retries (plus the LinkedIn length fix)."""
    rules = load_rules(KB, brief)
    results = check_post(text, platform, rules)
    fixes = fix_instructions(results)
    if platform == "linkedin" and length_problem(results):
        fixes += "\n" + length_fix_instruction(text, brief, KB, rules)
    return fixes


def revise_once(base: str, feedback: str, path: str, platform: str, generator, label: str, brief: str,
                failed_text: str = "", facts=None) -> dict:
    """One revision (with fix instructions when `failed_text` is given), saved and hype-checked."""
    fixes = retry_fixes(failed_text, brief, platform) if failed_text else ""
    text = revise_post(base, feedback, Path(path), KB, platform, generate=generator,
                       fix_instructions=fixes, previous_draft=failed_text)
    out = save_generated(text, path, platform, label)
    report, images = run_hype_check_and_images(text, brief, out, platform, fact_generator=facts)
    return {"text": text, "path": out, "report": report, "images": images, "passed": report_passed(report),
            "image_error": _image_error(report)}


def _state_outputs(state: dict, brief: str, status: str, downloads: list[str]) -> tuple:
    """The 13 post outputs, built from the state (so one platform's fix keeps the other's images)."""
    current, reports, images = state["current"], state.get("reports", {}), state.get("images", {})
    linkedin = split_cover(current["linkedin"])[0] if current.get("linkedin") else ""  # the cover is drawn, not posted
    instagram = current.get("instagram", "")
    combined = "\n\n".join(filter(None, [linkedin, instagram]))
    li_images, ig_images = images.get("linkedin") or [], images.get("instagram") or []
    slides_pending = "instagram" in state.get("pending", [])
    return (
        linkedin,
        instagram,
        linkedin_preview(linkedin),
        slides_pending_html(reports.get("instagram", "")) if slides_pending else instagram_preview(instagram),
        platform_stats(current),
        citation_summary(brief, combined),
        status,
        downloads,
        "\n\n---\n\n".join(reports[p] for p in current if p in reports),
        li_images[0] if li_images else None,
        ig_images,
        comparison_view(state["history"]),
        state,
    )


def _store(state: dict, platform: str, result: dict) -> None:
    state["current"][platform] = result["text"]
    state["paths"][platform] = result["path"]
    state["reports"][platform] = result["report"]
    state["images"][platform] = result["images"]
    if result.get("image_error"):
        state["image_errors"][platform] = result["image_error"]
    else:
        state["image_errors"].pop(platform, None)


def _copy_state(drafts: dict) -> dict:
    state = drafts or {}
    return {
        "current": dict(state.get("current", {})),
        "paths": dict(state.get("paths", {})),
        "history": {key: list(value) for key, value in state.get("history", {}).items()},
        "reports": dict(state.get("reports", {})),
        "images": {key: list(value) for key, value in state.get("images", {}).items()},
        "pending": list(state.get("pending", [])),
        "feedback": state.get("feedback", ""),
        "image_errors": dict(state.get("image_errors", {})),
    }


def _names(platforms) -> str:
    return " and ".join(PLATFORM_NAMES.get(p, p) for p in platforms)


def revise_content(feedback: str, path: str, platform: str, model: str, drafts: dict, fact_check: bool = True):
    """ITERATE: revise with human feedback. Like PUBLISH, a version that fails the hype check gets ONE
    automatic retry with the failed checks as fix instructions; if it still fails it is left "pending"
    for the human: Fix automatically, or Accept anyway."""
    if not feedback.strip():
        raise gr.Error("Add feedback before requesting a revision.")
    state = _copy_state(drafts)
    if not path.strip() or not state["current"]:
        raise gr.Error("Generate content before requesting a revision.")

    try:
        brief = Path(path).read_text(encoding="utf-8")
        generator, facts = _post_generator(model), _fact_generator(model, fact_check)
        downloads, pending = [], []
        for selected in [item for item in platforms_for(platform) if item in state["current"]]:
            base = state["current"][selected]
            version = len(state["history"].get(selected, [base])) + 1
            result = revise_once(base, feedback, path, selected, generator, f"v{version}", brief, facts=facts)
            downloads.append(result["path"])
            if not result["passed"]:  # one automatic retry, like PUBLISH
                result = revise_once(base, feedback, path, selected, generator, f"v{version}b", brief,
                                     failed_text=result["text"], facts=facts)
                downloads.append(result["path"])
            _store(state, selected, result)
            state["history"].setdefault(selected, [base]).append(result["text"])
            if not result["passed"]:
                pending.append(selected)
        state["pending"], state["feedback"] = pending, feedback
        status = (f"{_names(pending)} still needs a fix after the automatic retry. "
                  "Choose Fix automatically or Accept anyway." if pending
                  else "✓ New version created. Compare the versions below.")
        return _state_outputs(state, brief, status, downloads)
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def fix_automatically(path: str, model: str, drafts: dict, fact_check: bool = True):
    """Another revision of each pending post, with its failed checks as fix instructions."""
    state = _copy_state(drafts)
    if not state["pending"]:
        raise gr.Error("Nothing to fix: every version passed the hype check.")
    try:
        brief = Path(path).read_text(encoding="utf-8")
        generator, facts = _post_generator(model), _fact_generator(model, fact_check)
        downloads, still = [], []
        for selected in state["pending"]:
            versions = state["history"][selected]
            label = f"v{len(versions)}fix"
            if len(versions) > 1:  # a revision (Feedback step): revise the previous version again
                result = revise_once(versions[-2], state["feedback"], path, selected, generator, label, brief,
                                     failed_text=versions[-1], facts=facts)
            else:  # a first post (Post step): write it again from the brief
                result = publish_once(path, selected, generator, label, brief, failed_text=versions[-1],
                                      facts=facts)
            downloads.append(result["path"])
            versions[-1] = result["text"]  # still the same version number, now fixed
            _store(state, selected, result)
            if not result["passed"]:
                still.append(selected)
        state["pending"] = still
        status = (f"{_names(still)} still needs a fix. Try Fix automatically again, edit your feedback, "
                  "or Accept anyway." if still else "✓ Fixed: every version now passes the hype check.")
        return _state_outputs(state, brief, status, downloads)
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


ACCEPTED_NOTE = "Status: ready (FAILED checks, accepted anyway by a human)."


def accept_anyway(path: str, drafts: dict, model: str = "", fact_check: bool = False):
    """The human accepts the pending posts with their failed checks: marked ready, noted in the
    hype report, images drawn. With `model` and `fact_check`, the accepted post also gets the AI fact check."""
    state = _copy_state(drafts)
    if not state["pending"]:
        raise gr.Error("Nothing to accept: every version passed the hype check.")
    brief = Path(path).read_text(encoding="utf-8")
    rules = load_rules(KB, brief)
    for selected in state["pending"]:
        post_path = Path(state["paths"][selected])
        mark_post(post_path, READY_STATUS)
        report = state["reports"].get(selected, "")
        facts = _fact_generator(model, fact_check and bool(model.strip()))
        extra = f"\n\n{ACCEPTED_NOTE}\n"
        if facts is not None:
            extra += "\n" + fact_check_section(post_path, state["current"][selected], brief, rules, facts)
        report = report.rstrip() + extra
        report_path = post_path.with_name(f"{post_path.stem}_hype_report.md")
        if report_path.exists():
            report_path.write_text(report_path.read_text(encoding="utf-8").rstrip() + extra, encoding="utf-8")
        images, error = _draw_images(post_path, rules)  # a layout error must not undo the human's decision
        _store(state, selected, {"text": state["current"][selected], "path": str(post_path),
                                 "report": report, "images": images, "image_error": error})
    accepted = _names(state["pending"])
    state["pending"] = []
    status = f"✓ {accepted} accepted anyway: marked ready, with the failed checks noted in the hype report."
    return _state_outputs(state, brief, status, list(state["paths"].values()))


def redraw_images(path: str, drafts: dict):
    """Try again after an image-rendering error: draw the images of the ready posts that have none."""
    state = _copy_state(drafts)
    brief = Path(path).read_text(encoding="utf-8")
    rules = load_rules(KB, brief)
    for selected in list(state["image_errors"]):
        images, error = _draw_images(Path(state["paths"][selected]), rules)
        _store(state, selected, {"text": state["current"][selected], "path": state["paths"][selected],
                                 "report": state["reports"].get(selected, ""), "images": images, "image_error": error})
    status = "✓ Images drawn." if not state["image_errors"] else "The images still could not be drawn."
    return _state_outputs(state, brief, status, list(state["paths"].values()))


# ----------------------------------------------------------------- UI words + step flow (no pipeline logic)

TEMPLATE_CHOICES = [
    ("Trade-off card — what the person gained, and what it cost them", "trade_off_card"),
    ("Claim vs reality — a common belief, and what the real story shows", "claim_vs_reality"),
    ("Bias breakdown — the blind spot in the story, and how to check it", "bias_breakdown"),
]
PLATFORM_CHOICES = [("LinkedIn", "linkedin"), ("Instagram", "instagram"), ("Both", "both")]
POST_TYPE_CHOICES = [
    ("Story + tip — a real story from an approved case, then our tip", STORY_POST),
    ("Tip only — one tip from our playbook, no story", TIP_POST),
]
TOPIC_PLACEHOLDERS = {
    STORY_POST: "Example: What HR professionals can package from their experience",
    TIP_POST: "Optional: leave empty to use the next playbook tip, or describe the tip you want",
}


def post_type_changed(kind: str):
    """Tip only: the topic is optional and the story formats do not apply."""
    return (gr.update(placeholder=TOPIC_PLACEHOLDERS.get(kind, TOPIC_PLACEHOLDERS[STORY_POST])),
            gr.update(visible=kind != TIP_POST))
DEMO_IDEAS = [
    "How HR professionals can turn repeated workplace questions into a useful product",
    "What a slow first sale teaches us about creating a simple digital product",
]

STEPS = ("brief", "post", "feedback")
STEP_LABELS = {"brief": "① Brief", "post": "② Post", "feedback": "③ Feedback"}
LOCKED_HINTS = {"post": "Approve a brief first", "feedback": "Create a post first"}
INSTRUCTIONS = {  # one line per step, max 12 words
    "brief": "Describe your idea, create the brief, then edit and approve it.",
    "post": "Create the post, check the badge, then review both drafts.",
    "feedback": "Say what to change, then compare v1 with v2.",
}
BUSY = {
    "brief": "Writing the brief…",
    "approve": "Approving…",
    "post": "Writing the posts… (about a minute, more if a retry is needed)",
    "revise": "Writing the next version… (with one automatic retry if it fails)",
    "fix": "Fixing…",
    "accept": "Accepting and drawing the images…",
    "pdf": "Building the PDF…",
}
EMPTY_BRIEF_NOTE = "Your brief will appear here, with the reasons behind it."
EMPTY_HYPE = "<div class='empty-state'>The hype check result will appear here.</div>"
EMPTY_COMPARISON = "<div class='empty-state'>Your v1 / v2 comparison will appear here after your first revision.</div>"
NEW_PROGRESS = {"brief_approved": False, "post_ready": False}

# Plain words for each hype-check check (matched on the start of the check name).
PLAIN_REASONS = [
    ("Banned phrases", "Uses a word or phrase we never use"),
    ("Disclaimer", "The disclaimer is missing or not word for word"),
    ("Hook line has a number", "The first line needs a real number from the story"),
    ("No numbers (tip-only post)", "A tip-only post has no story, so it cannot use numbers"),
    ("No real people (tip-only post)", "A tip-only post names a real person; use a story post for that"),
    ("Word count", "Length"),
    ("Short paragraphs", "A paragraph has more than 3 sentences"),
    ("Hashtags", "Too many hashtags"),
    ("Ends with question", "It must end with a question, then the disclaimer"),
    ("Exactly 7 slides", "The carousel needs exactly 7 slides"),
    ("Slide titles: no step labels", "A headline is a step label; put \"Our tip, step 1:\" in the slide text"),
    ("Cover headline", "The cover headline needs max 6 words, words only"),
    ("Slide titles (", "A slide headline is longer than 6 words"),
    ("Slide titles: no vague", "A headline uses a vague word"),
    ("Slide titles: not generic", "A headline is a generic label"),
    ("Slide titles: words first", "A headline starts with a number"),
    ("Each number at most once", "The same number appears twice on one slide"),
    ("Proof lines", "A proof line has a number that is not in the case"),
    ("Every slide has an allowed Icon", "A slide icon is missing or not allowed"),
    ("Slide text", "A slide has more than 25 words"),
    ("Every slide has a Visual", "A slide has no Visual line"),
    ("Caption present", "The caption is missing"),
    ("Caption length", "The caption is longer than 80 words"),
    ("Caption has exactly one question", "The caption needs exactly one question"),
    ("Caption hashtags", "Too many hashtags in the caption"),
    ("Has a practical tip", "It needs our practical tip, with at least 2 steps"),
    ("Numbers grounded in KB", "A number is not in our approved sources"),
    ("Income promise", "It promises the reader income"),
    ("Visuals generic", "A visual points at a real person"),
]
_REPORT_SECTION = re.compile(r"^## (.+?) — (PASS|FAIL)\s*$", re.MULTILINE)
_FACT_POST = re.compile(r"^### (.+?)\n\n(.+?)$", re.MULTILINE)
_FACT_ROW = re.compile(r"^\|\s*(?!Sentence\s*\|)(?!-)(.+?)\s*\|\s*(.*?)\s*\|\s*$", re.MULTILINE)
_FAILED_ROW = re.compile(r"^\|\s*(.+?)\s*\|\s*FAIL\s*\|\s*(.*?)\s*\|\s*$", re.MULTILINE)


def step_view(progress: dict | None, current: str) -> list:
    """Updates for the 3 step buttons and the hidden tabs: done ✓ / current / locked.
    Post unlocks once a brief is approved; Feedback once a post exists."""
    progress = progress or NEW_PROGRESS
    unlocked = {"brief": True, "post": progress.get("brief_approved", False),
                "feedback": progress.get("post_ready", False)}
    done = {"brief": progress.get("brief_approved", False), "post": progress.get("post_ready", False),
            "feedback": False}
    if not unlocked.get(current, False):
        current = "brief"
    updates = []
    for step in STEPS:
        if step == current:
            label, variant, interactive = f"{STEP_LABELS[step]} · now", "primary", True
        elif not unlocked[step]:
            label, variant, interactive = f"{STEP_LABELS[step]} · {LOCKED_HINTS[step]}", "secondary", False
        elif done[step]:
            label, variant, interactive = f"{STEP_LABELS[step]} ✓", "secondary", True
        else:
            label, variant, interactive = STEP_LABELS[step], "secondary", True
        updates.append(gr.update(value=label, variant=variant, interactive=interactive))
    return [*updates, gr.Tabs(selected=current)]


def go_to(step: str):
    """Event handler factory: open a step (if it is unlocked)."""
    return lambda progress: step_view(progress, step)


def _platform_label(file_name: str) -> str:
    lowered = file_name.lower()
    return "LinkedIn" if "linkedin" in lowered else "Instagram" if "instagram" in lowered else file_name


def plain_reason(check: str) -> str:
    return next((plain for key, plain in PLAIN_REASONS if check.startswith(key)), check)


def failed_reasons(report: str) -> list[tuple[str, str]]:
    """(plain words, details) for every failed check in a hype-check report."""
    reasons = []
    for row in _FAILED_ROW.finditer(report):
        detail = row.group(2).replace("\\|", "|")
        reasons.append((plain_reason(row.group(1)), detail if len(detail) <= 160 else detail[:157] + "…"))
    return reasons


def slides_pending_html(report: str) -> str:
    """In place of empty slides: why the Instagram slides are not drawn yet, in plain words."""
    items = "".join(f"<li><strong>{escape(plain)}</strong> — {escape(detail)}</li>"
                    for plain, detail in failed_reasons(report))
    return ("<div class='slides-pending'><p class='slides-pending-title'>Slides not created yet: "
            "the Instagram post needs a fix</p>"
            f"<ul>{items}</ul><p>Click <strong>Fix automatically</strong>, or <strong>Accept anyway</strong> to draw "
            "the 7 slides as they are.</p></div>")


def fact_badges(body: str) -> str:
    """The AI fact check part of one post's report as a badge: "Facts look right" or "Check these facts".
    Empty when the post has no fact check (switched off, or not ready yet)."""
    start = body.find(f"## {FACT_HEADING}")
    if start == -1:
        return ""
    section = body[start:]
    failed = next((line for line in section.splitlines() if line.startswith(FACT_FAILED)), "")
    if failed:
        return (f"<div class='hype-card'><span class='badge badge-fix'>Check facts</span>"
                f"<strong>AI fact check</strong> {escape(failed)}</div>")
    cards = []
    for post in _FACT_POST.finditer(section):
        summary = post.group(2).strip()
        end = section.find("\n### ", post.end())
        rows = [(s, r) for s, r in _FACT_ROW.findall(section[post.end(): end if end != -1 else len(section)])]
        if rows or "could not be read" in summary:
            items = "".join(f"<li><strong>{escape(s)}</strong> — {escape(r)}</li>" for s, r in rows)
            cards.append(f"<div class='hype-card'><span class='badge badge-fix'>Check facts</span>"
                         f"<strong>AI fact check</strong> {escape(summary)}<ul>{items}</ul></div>")
        else:
            cards.append(f"<div class='hype-card'><span class='badge badge-pass'>✓ Facts</span>"
                         f"<strong>AI fact check</strong> {escape(summary)} A person still checks every number.</div>")
    return "".join(cards)


def hype_badges(report: str) -> str:
    """The hype-check report as one badge per post (PASS / Needs a fix) with the reasons in plain words."""
    if not report or not report.strip():
        return EMPTY_HYPE
    sections = list(_REPORT_SECTION.finditer(report))
    if not sections:
        return EMPTY_HYPE
    cards = []
    for i, section in enumerate(sections):
        body = report[section.end(): sections[i + 1].start() if i + 1 < len(sections) else len(report)]
        name = escape(_platform_label(section.group(1)))
        if section.group(2) == "PASS":
            cards.append(f"<div class='hype-card'><span class='badge badge-pass'>✓ PASS</span>"
                         f"<strong>{name}</strong> passed every check.</div>")
            cards.append(fact_badges(body))
            continue
        reasons = [f"<li><strong>{escape(plain)}</strong> — {escape(detail)}</li>"
                   for plain, detail in failed_reasons(body)]
        cards.append(f"<div class='hype-card'><span class='badge badge-fix'>Needs a fix</span>"
                     f"<strong>{name}</strong><ul>{''.join(reasons)}</ul></div>")
        cards.append(fact_badges(body))  # an accepted post is fact-checked too
    return "<div class='hype-badges'>" + "".join(cards) + "</div>"


_NAME_LINE = re.compile(r"^name:\s*(.+)$", re.MULTILINE)
_BRAND_FILES = {
    "brand_guidelines.md": "Brand guidelines (voice, banned words, disclaimer)",
    "playbook.md": "Playbook (our practical tips)",
    "team_stories.md": "Our own stories",
}


def sources_overview() -> tuple[str, str]:
    """(accordion label, markdown): approved sources grouped as Our brand / Real stories, people by name."""
    try:
        items = load_approved_items(KB)
    except Exception as exc:
        return "Sources the AI can use", f"Unable to load the knowledge base: `{exc}`"
    brand, stories, past = [], [], 0
    for item in items:
        path = item["path"]
        if path.startswith("primary/past_content/"):
            past += 1
        elif path.startswith("primary/"):
            brand.append(_BRAND_FILES.get(Path(path).name, Path(path).stem.replace("_", " ").capitalize()))
        else:
            match = _NAME_LINE.search(item["text"])
            stories.append(re.sub(r"\(.*?\)", "", match.group(1)).strip() if match else Path(path).stem)
    if past:
        brand.append(f"Past posts ({past} samples of our style)")
    lines = ["**Our brand**", *[f"- {b}" for b in brand], "", "**Real stories** (approved public case studies)",
             *([f"- {s}" for s in sorted(stories)] or ["- none approved yet"])]
    return f"Sources the AI can use ({len(items)} approved)", "\n".join(lines)


def refresh_sources_panel():
    label, text = sources_overview()
    return gr.Accordion(label=label), text


def busy(text: str):
    """Event handler factory: show a loading label and disable the button while an action runs."""
    return lambda: gr.update(value=text, interactive=False)


def idle(text: str):
    return lambda: gr.update(value=text, interactive=True)


def button_states(label: str, interactive: bool, others: int = 0):
    """Event handler factory for one button (+ `others` buttons enabled/disabled with it).
    Gradio reads a returned tuple as ONE value when there is one output, and shows it as the label:
    so one output gets one update, and several outputs get a list of exactly that many updates."""
    def handler():
        first = gr.update(value=label, interactive=interactive)
        if not others:
            return first
        return [first, *[gr.update(interactive=interactive) for _ in range(others)]]
    return handler


APPROVED_LABEL = "✓ Brief approved"


def approve_button_state(progress: dict | None):
    """After approval: "✓ Brief approved", disabled. Otherwise (new brief, edited brief): "Approve brief"."""
    if (progress or {}).get("brief_approved"):
        return gr.update(value=APPROVED_LABEL, interactive=False)
    return gr.update(value="Approve brief", interactive=True)


def brief_edited():
    """The brief was edited after approval: it can (and must) be approved again."""
    return gr.update(value="Approve brief", interactive=True)


def ui_make_brief(topic, tone, audience, goal, platform, template, model, kind=STORY_POST):
    """Create the brief; a new brief locks Post and Feedback again."""
    brief, path, _, rationale = make_brief(topic, tone, audience, goal, platform, template, model, kind)
    progress = dict(NEW_PROGRESS)
    return (brief, path, "Draft brief ready. Read it, edit it if needed, then approve it.", rationale,
            gr.update(visible=False), *step_view(progress, "brief"), progress)


def ui_approve(brief, path, progress):
    """Approve the brief, unlock step 2 and show the Next button."""
    brief, path, _, rationale = approve_draft(brief, path)
    progress = {**(progress or NEW_PROGRESS), "brief_approved": True, "post_ready": False}
    return (brief, path, "✓ Brief approved", rationale, gr.update(visible=True),
            *step_view(progress, "brief"), progress)


def _media(results: list) -> tuple[list, bool]:
    """No empty boxes: the cover and the gallery are shown only when there are images.
    Returns (results, Instagram is waiting for Fix / Accept)."""
    results = list(results)
    results[9] = gr.update(value=results[9], visible=bool(results[9]))
    results[10] = gr.update(value=results[10], visible=bool(results[10]))
    return results, "instagram" in results[12].get("pending", [])


def _post_view(results: list, progress) -> tuple:
    """13 post outputs + badge, the Next button, the Fix / Accept buttons (shown only while a post is pending),
    the Instagram Fix / Accept buttons under the slides message."""
    ready = bool(results[-1].get("current"))
    pending = bool(results[-1].get("pending"))
    results, slides_pending = _media(results)
    progress = {**(progress or NEW_PROGRESS), "post_ready": ready}
    return (*results, hype_badges(results[8]), gr.update(visible=ready), gr.update(visible=pending),
            gr.update(visible=pending), gr.update(visible=slides_pending), gr.update(visible=slides_pending),
            *step_view(progress, "post"), progress)


def ui_generate(brief, path, platform, model, progress, fact_check=True):
    """Generate the posts, show the badge, unlock step 3 and show the Next button."""
    return _post_view(list(generate_posts(brief, path, platform, model, fact_check)), progress)


def ui_post_fix(path, model, drafts, progress, fact_check=True):
    return _post_view(list(fix_automatically(path, model, drafts, fact_check)), progress)


def ui_post_accept(path, drafts, progress, model="", fact_check=True):
    return _post_view(list(accept_anyway(path, drafts, model, fact_check)), progress)


def ui_redraw(path, drafts, progress):
    return _post_view(list(redraw_images(path, drafts)), progress)


# ----------------------------------------------------------------- real errors (not "needs a fix")


def friendly_error(exc: BaseException) -> tuple[str, str]:
    """(what went wrong, what to do), in plain words: never a traceback."""
    cause = exc.__cause__ if isinstance(exc, gr.Error) and exc.__cause__ is not None else exc
    name, text = type(cause).__name__, str(cause)
    low = text.lower()
    if "api_key" in low or "api key" in low or name in ("AuthenticationError", "PermissionDeniedError"):
        return ("the AI service did not accept the API key (missing or wrong)",
                "add a valid OPENAI_API_KEY to the .env file, restart python app.py, then click Try again")
    if name == "RateLimitError" or "rate limit" in low or "quota" in low:
        return ("the AI service is busy or your credit has run out",
                "wait a minute and click Try again; if it keeps happening, check your OpenAI plan and credit")
    if name == "APITimeoutError" or isinstance(cause, TimeoutError) or "timed out" in low:
        return "the AI service took too long to answer", "wait a minute, then click Try again"
    if name == "APIConnectionError" or isinstance(cause, ConnectionError):
        return "could not reach the AI service", "check your internet connection, then click Try again"
    if name in ("APIError", "APIStatusError", "InternalServerError", "BadRequestError", "NotFoundError"):
        return (f"the AI service returned an error ({name})",
                "click Try again; if it keeps happening, check the model name under Advanced")
    if name in ("TextDoesNotFitError", "PostNotReadyError"):
        return f"the images could not be drawn ({text})", "click Try again; the post itself is saved"
    if isinstance(cause, PermissionError):
        return text, "approve the brief in step 1, then click Try again"
    short = text if len(text) <= 160 else text[:157] + "…"
    return (f"an unexpected problem ({name}: {short})",
            "click Try again; if it keeps happening, look at the terminal where python app.py runs")


def error_html(what: str, todo: str) -> str:
    return (f"<div class='error-panel'><strong>Something went wrong:</strong> {escape(what)} — "
            f"{escape(todo)}</div>")


def _image_error_message(state: dict) -> str:
    problems = "; ".join(f"{PLATFORM_NAMES.get(p, p)}: {e}" for p, e in state.get("image_errors", {}).items())
    return error_html(f"the images could not be drawn ({problems})",
                      "the post is saved and ready; click Try again to draw them again")


ACTIONS: dict[str, tuple] = {}  # name -> (handler, input components, output components), filled below


def run_action(name: str, *args) -> dict:
    """Run one action. A real error (API key, network, timeout, image rendering...) shows the error panel and
    the Try again button and changes nothing else: the brief and the drafts stay as they were.
    A missing step ("Add feedback first") stays a short message."""
    handler, _, outputs = ACTIONS[name]
    try:
        values = handler(*args)
    except Exception as exc:
        if isinstance(exc, gr.Error) and exc.__cause__ is None:
            raise
        traceback.print_exc()  # the details go to the terminal, never to the page
        return {error_box: gr.update(value=error_html(*friendly_error(exc)), visible=True),
                try_again_button: gr.update(visible=True), last_action: name}
    values = values if isinstance(values, (tuple, list)) else (values,)
    result = dict(zip(outputs, values))
    state = result.get(generated_state)
    if isinstance(state, dict) and state.get("image_errors"):
        return {**result, error_box: gr.update(value=_image_error_message(state), visible=True),
                try_again_button: gr.update(visible=True), last_action: "redraw"}
    return {**result, error_box: gr.update(value="", visible=False), try_again_button: gr.update(visible=False),
            last_action: name}


def try_again(data: dict) -> dict:
    """Run the last action again with the current values of its inputs."""
    name = data.get(last_action) or ""
    if name not in ACTIONS:
        raise gr.Error("Nothing to try again.")
    _, inputs, _ = ACTIONS[name]
    return run_action(name, *[data[component] for component in inputs])


def _feedback_view(results: list, progress) -> tuple:
    """13 post outputs + badges, status, the Fix / Accept buttons (shown only while a post is pending)."""
    badge = hype_badges(results[8])
    pending = bool(results[-1].get("pending"))
    results, slides_pending = _media(results)
    return (*results, badge, results[6], badge, gr.update(visible=pending), gr.update(visible=pending),
            gr.update(visible=slides_pending), gr.update(visible=slides_pending),
            *step_view(progress, "feedback"), progress)


def ui_revise(feedback, path, platform, model, drafts, progress, fact_check=True):
    """Write the next version; the badge is shown on both the Post and the Feedback step."""
    return _feedback_view(list(revise_content(feedback, path, platform, model, drafts, fact_check)), progress)


def ui_fix(path, model, drafts, progress, fact_check=True):
    return _feedback_view(list(fix_automatically(path, model, drafts, fact_check)), progress)


def ui_accept(path, drafts, progress, model="", fact_check=True):
    return _feedback_view(list(accept_anyway(path, drafts, model, fact_check)), progress)


with gr.Blocks(title="The Know-How AI Content Creator", css=CUSTOM_CSS, theme=build_theme()) as demo:
    progress = gr.State(dict(NEW_PROGRESS))
    generated_state = gr.State({})

    with gr.Column(elem_id="app-shell"):
        gr.HTML(
            "<div id='hero'>"
            "<div class='eyebrow'>The Know How · Content studio</div>"
            "<h1>Helping professionals grow what they know.</h1>"
            "<p>Create LinkedIn posts and Instagram carousels from approved real stories and our playbook tips, with a human check at every step.</p>"
            "</div>"
        )

        with gr.Row(elem_id="step-bar", equal_height=True):
            step_brief = gr.Button("① Brief · now", variant="primary", elem_classes="step-button", scale=3)
            with gr.Column(scale=0, min_width=30):
                gr.HTML("<div class='step-arrow'>→</div>")
            step_post = gr.Button(f"② Post · {LOCKED_HINTS['post']}", interactive=False, elem_classes="step-button", scale=3)
            with gr.Column(scale=0, min_width=30):
                gr.HTML("<div class='step-arrow'>→</div>")
            step_feedback = gr.Button(f"③ Feedback · {LOCKED_HINTS['feedback']}", interactive=False,
                                      elem_classes="step-button", scale=3)

        # Real errors (API key, network, timeout, images): one message for every step, and Try again.
        last_action = gr.State("")
        error_box = gr.HTML(visible=False, elem_id="error-box")
        try_again_button = gr.Button("Try again", variant="primary", visible=False, elem_id="try-again")

        with gr.Tabs(selected="brief", elem_id="step-tabs") as steps:
            with gr.Tab("Brief", id="brief"):
                gr.Markdown(INSTRUCTIONS["brief"], elem_classes="step-instruction")
                with gr.Column(elem_classes="section-card"):
                    gr.Markdown("## 01 · Shape the idea", elem_classes="section-heading")
                    topic = gr.Textbox(
                        label="What do you want to say?",
                        placeholder="Example: What HR professionals can package from their experience",
                        lines=3,
                    )
                    gr.Markdown("**Try a demo idea**", elem_classes="workflow-note")
                    with gr.Row():
                        idea_buttons = [gr.Button(idea, elem_classes="idea-chip", size="sm") for idea in DEMO_IDEAS]
                    post_kind = gr.Radio(choices=POST_TYPE_CHOICES, value=STORY_POST, label="Post type")
                    with gr.Row():
                        platform = gr.Radio(choices=PLATFORM_CHOICES, value="linkedin", label="Platform")
                    template = gr.Radio(choices=TEMPLATE_CHOICES, value="trade_off_card", label="Post format")
                    with gr.Accordion("Advanced", open=False):
                        model = gr.Textbox(value="gpt-4o-mini", label="LLM model")
                        fact_check_box = gr.Checkbox(
                            value=True, label="AI fact check of ready posts (one extra AI call per post)",
                            info="Compares every sentence with a number with the case. It only flags; "
                                 "a person still checks every number.")
                        gr.Markdown("**Brand voice settings**", elem_classes="workflow-note")
                        with gr.Row():
                            tone = gr.Textbox(value="Warm, practical, honest", label="Tone")
                            audience = gr.Textbox(value="HR professionals", label="Audience")
                            goal = gr.Textbox(value="Build trust and spark action", label="Content goal")
                    create_button = gr.Button("Create draft brief", variant="primary")
                    _label, _sources = sources_overview()
                    with gr.Accordion(_label, open=False) as sources_accordion:
                        sources = gr.Markdown(_sources, elem_id="sources-panel")
                        refresh_sources = gr.Button("Refresh sources", size="sm")

                with gr.Column(elem_classes="section-card"):
                    gr.Markdown("## 02 · Review before publishing", elem_classes="section-heading")
                    gr.Markdown(
                        "The brief uses only approved sources. Edit it carefully before approving it.",
                        elem_classes="workflow-note",
                    )
                    brief_path = gr.Textbox(visible=False)
                    brief = gr.Textbox(label="Your brief (you can edit it)", lines=18, show_copy_button=True,
                                       placeholder="Your brief will appear here.")
                    rationale = gr.Markdown(EMPTY_BRIEF_NOTE, elem_classes="workflow-note")
                    approve_button = gr.Button("Approve brief", variant="secondary")
                    brief_status = gr.Markdown(elem_classes="status-line")
                    next_to_post = gr.Button("Next: create the post →", variant="primary", visible=False,
                                             elem_classes="next-button")

            with gr.Tab("Post", id="post"):
                gr.Markdown(INSTRUCTIONS["post"], elem_classes="step-instruction")
                with gr.Column(elem_classes="section-card"):
                    gr.Markdown("## 03 · Your content", elem_classes="section-heading")
                    with gr.Row():
                        generate_button = gr.Button("Create the post", variant="primary")
                        regenerate_button = gr.Button("Regenerate", variant="secondary")
                    status = gr.Markdown(elem_classes="status-line")
                    post_badge = gr.HTML(EMPTY_HYPE)
                    with gr.Row():
                        post_fix_button = gr.Button("Fix automatically", variant="primary", visible=False)
                        post_accept_button = gr.Button("Accept anyway", variant="secondary", visible=False)
                    next_to_feedback = gr.Button("Next: give feedback →", variant="primary", visible=False,
                                                 elem_classes="next-button")
                    with gr.Row():
                        with gr.Column():
                            gr.Markdown("### LinkedIn", elem_classes="section-heading")
                            linkedin_output = gr.Textbox(label="Copyable LinkedIn draft", lines=12, show_copy_button=True,
                                                         placeholder="Your LinkedIn post will appear here.")
                            linkedin_visual = gr.HTML(linkedin_preview(""))
                            linkedin_image = gr.Image(label="LinkedIn cover", type="filepath", visible=False)
                        with gr.Column():
                            gr.Markdown("### Instagram", elem_classes="section-heading")
                            instagram_output = gr.Textbox(label="Copyable Instagram draft", lines=12, show_copy_button=True,
                                                          placeholder="Your Instagram carousel will appear here.")
                            instagram_visual = gr.HTML(instagram_preview(""))
                            with gr.Row():
                                ig_fix_button = gr.Button("Fix automatically", variant="primary", visible=False)
                                ig_accept_button = gr.Button("Accept anyway", variant="secondary", visible=False)
                            instagram_images = gr.Gallery(label="Rendered 7-slide gallery", columns=4, height="auto",
                                                          visible=False)
                    metrics = gr.Markdown(elem_classes="workflow-note")
                    with gr.Accordion("Sources & citations", open=False):
                        citations = gr.Markdown(elem_classes="workflow-note")
                    with gr.Accordion("Full hype-check report", open=False):
                        hype_report = gr.Markdown(elem_classes="workflow-note")
                    downloads = gr.File(label="Download generated files", file_count="multiple")
                    export_button = gr.Button("Export PDF", variant="secondary")
                    pdf_download = gr.File(label="PDF export", visible=False)

            with gr.Tab("Feedback", id="feedback"):
                gr.Markdown(INSTRUCTIONS["feedback"], elem_classes="step-instruction")
                with gr.Column(elem_classes="section-card"):
                    gr.Markdown("## 04 · Improve the draft", elem_classes="section-heading")
                    feedback = gr.Textbox(
                        label="What should change?",
                        placeholder="Example: Make the hook more direct and shorten the final paragraph.",
                        lines=4,
                    )
                    revise_button = gr.Button("Write the next version", variant="primary")
                    revise_status = gr.Markdown(elem_classes="status-line")
                    revise_badge = gr.HTML(EMPTY_HYPE)
                    with gr.Row():
                        fix_button = gr.Button("Fix automatically", variant="primary", visible=False)
                        accept_button = gr.Button("Accept anyway", variant="secondary", visible=False)
                    comparison = gr.HTML(EMPTY_COMPARISON)

        gr.HTML("<div id='footer'>The Know How · Grow what you know</div>")

    step_outputs = [step_brief, step_post, step_feedback, steps]
    post_outputs = [linkedin_output, instagram_output, linkedin_visual, instagram_visual, metrics, citations, status,
                     downloads, hype_report, linkedin_image, instagram_images, comparison, generated_state]

    # Step bar and Next buttons.
    step_brief.click(go_to("brief"), inputs=progress, outputs=step_outputs)
    step_post.click(go_to("post"), inputs=progress, outputs=step_outputs)
    step_feedback.click(go_to("feedback"), inputs=progress, outputs=step_outputs)
    next_to_post.click(go_to("post"), inputs=progress, outputs=step_outputs)
    next_to_feedback.click(go_to("feedback"), inputs=progress, outputs=step_outputs)

    for idea_button, idea in zip(idea_buttons, DEMO_IDEAS):
        idea_button.click(lambda text=idea: text, outputs=topic)
    refresh_sources.click(refresh_sources_panel, outputs=[sources_accordion, sources])
    post_kind.change(post_type_changed, inputs=post_kind, outputs=[topic, template])

    # Long actions: loading label + disabled button while running, restored afterwards (also after an error).
    # Every action runs through run_action: a real error shows the error panel + Try again, never a traceback.
    brief_outputs = [brief, brief_path, brief_status, rationale, next_to_post, *step_outputs, progress]
    post_step_outputs = [*post_outputs, post_badge, next_to_feedback, post_fix_button, post_accept_button,
                         ig_fix_button, ig_accept_button, *step_outputs, progress]
    feedback_outputs = [*post_outputs, post_badge, revise_status, revise_badge, fix_button, accept_button,
                        ig_fix_button, ig_accept_button, *step_outputs, progress]
    ACTIONS.update({
        "brief": (ui_make_brief, [topic, tone, audience, goal, platform, template, model, post_kind], brief_outputs),
        "approve": (ui_approve, [brief, brief_path, progress], brief_outputs),
        "post": (ui_generate, [brief, brief_path, platform, model, progress, fact_check_box], post_step_outputs),
        "fix_post": (ui_post_fix, [brief_path, model, generated_state, progress, fact_check_box], post_step_outputs),
        "accept_post": (ui_post_accept, [brief_path, generated_state, progress, model, fact_check_box],
                        post_step_outputs),
        "redraw": (ui_redraw, [brief_path, generated_state, progress], post_step_outputs),
        "revise": (ui_revise, [feedback, brief_path, platform, model, generated_state, progress, fact_check_box],
                   feedback_outputs),
        "fix": (ui_fix, [brief_path, model, generated_state, progress, fact_check_box], feedback_outputs),
        "accept": (ui_accept, [brief_path, generated_state, progress, model, fact_check_box], feedback_outputs),
        "pdf": (export_pdf, [linkedin_output, instagram_output, brief_path, platform], [pdf_download]),
    })
    error_outputs = [error_box, try_again_button, last_action]

    def wire(button, name: str, busy_text: str, label: str, also_disable=()):
        """button: loading label (and other buttons disabled) -> the action -> button back to normal.
        Returns the last event, to chain more updates."""
        _, inputs, outputs = ACTIONS[name]
        others = list(also_disable)
        return button.click(button_states(busy_text, False, len(others)), outputs=[button, *others]).then(
            lambda *args: run_action(name, *args), inputs=inputs, outputs=[*outputs, *error_outputs],
        ).then(button_states(label, True, len(others)), outputs=[button, *others])

    # A new brief can be approved; an approved brief shows "✓ Brief approved" (disabled) until it is edited.
    wire(create_button, "brief", BUSY["brief"], "Create draft brief").then(
        approve_button_state, inputs=progress, outputs=approve_button)
    wire(approve_button, "approve", BUSY["approve"], "Approve brief").then(
        approve_button_state, inputs=progress, outputs=approve_button)
    brief.input(brief_edited, outputs=approve_button)
    wire(generate_button, "post", BUSY["post"], "Create the post", also_disable=[regenerate_button])
    wire(regenerate_button, "post", BUSY["post"], "Regenerate", also_disable=[generate_button])
    for fix_name, fix_target in (("fix_post", post_fix_button), ("fix_post", ig_fix_button), ("fix", fix_button)):
        wire(fix_target, fix_name, BUSY["fix"], "Fix automatically")
    for accept_name, accept_target in (("accept_post", post_accept_button), ("accept_post", ig_accept_button),
                                       ("accept", accept_button)):
        wire(accept_target, accept_name, BUSY["accept"], "Accept anyway")
    wire(revise_button, "revise", BUSY["revise"], "Write the next version")
    wire(export_button, "pdf", BUSY["pdf"], "Export PDF")
    export_button.click(lambda: gr.update(visible=True), outputs=pdf_download)

    all_inputs = {last_action}
    all_outputs = list(error_outputs)
    for _, inputs, outputs in ACTIONS.values():
        all_inputs.update(inputs)
        all_outputs += [component for component in outputs if component not in all_outputs]
    try_again_button.click(button_states("Trying again…", False), outputs=try_again_button).then(
        try_again, inputs=all_inputs, outputs=all_outputs,
    ).then(button_states("Try again", True), outputs=try_again_button).then(
        approve_button_state, inputs=progress, outputs=approve_button)

if __name__ == "__main__":
    import os

    # SHARE=1 makes a temporary public gradio.live link (the app still runs on this machine,
    # with this machine's API key). DEMO_PASSWORD, if set, asks visitors to log in as "class".
    share = os.getenv("SHARE") == "1"
    password = os.getenv("DEMO_PASSWORD")
    demo.launch(share=share, auth=("class", password) if password else None)
