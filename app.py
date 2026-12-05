"""Gradio interface for The Know-How content workflow.

Run with:
    python app.py
"""

from datetime import datetime
import difflib
from functools import partial
from html import escape
from pathlib import Path
import re

import gradio as gr

from src.content_pipeline import (
    PLATFORMS,
    TEMPLATES,
    approve_brief,
    brief_field,
    create_brief,
    load_approved_items,
    platforms_for,
    publish_post,
    revise_post,
    save_brief,
    mark_post,
    READY_STATUS,
)
from src.hype_check import check_post, load_rules, passed, render_report
from src.image_renderer import render_post
from src.knowledge_base import KnowledgeBase
from src.llm_integration import generate_text


KB = KnowledgeBase()

CUSTOM_CSS = """
:root {
    --forest: #2F4A3A;
    --terracotta: #C4673F;
    --cream: #F4EDE4;
    --muted-cream: #D8D0C5;
    --deep-forest: #233A2D;
}

body, .gradio-container {
    background: var(--forest) !important;
    color: var(--cream) !important;
}

.gradio-container {
    max-width: 1180px !important;
    margin: 0 auto !important;
    padding: 28px 24px 42px !important;
}

#app-shell {
    background: var(--forest);
}

#hero {
    padding: 12px 0 30px;
    border-bottom: 1px solid rgba(244, 237, 228, 0.18);
    margin-bottom: 28px;
}

#hero .eyebrow {
    color: var(--terracotta);
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.16em;
    text-transform: uppercase;
}

#hero h1 {
    color: var(--cream);
    font-size: clamp(2.2rem, 5vw, 4.5rem);
    line-height: 0.98;
    margin: 12px 0;
    max-width: 780px;
}

#hero p {
    color: var(--muted-cream);
    font-size: 1.05rem;
    max-width: 650px;
    margin: 0;
}

.section-card {
    background: var(--deep-forest) !important;
    border: 1px solid rgba(244, 237, 228, 0.14) !important;
    border-radius: 18px !important;
    padding: 22px !important;
    box-shadow: 0 16px 34px rgba(20, 34, 26, 0.18);
}

.section-heading {
    color: var(--cream) !important;
    margin: 0 0 16px !important;
}

.section-heading h2 {
    font-size: 1.15rem !important;
    letter-spacing: 0.01em;
}

label, .gr-form label span {
    color: var(--muted-cream) !important;
    font-weight: 700 !important;
}

input, textarea, .wrap, .input-container, .select-wrap {
    background: var(--cream) !important;
    border-color: transparent !important;
    color: var(--forest) !important;
    border-radius: 10px !important;
}

input::placeholder, textarea::placeholder {
    color: rgba(47, 74, 58, 0.62) !important;
}

.primary-button {
    background: var(--terracotta) !important;
    border: 1px solid var(--terracotta) !important;
    color: var(--cream) !important;
    font-weight: 800 !important;
}

.primary-button:hover {
    background: #D4774D !important;
}

.secondary-button {
    background: transparent !important;
    border: 1px solid rgba(244, 237, 228, 0.38) !important;
    color: var(--cream) !important;
    font-weight: 800 !important;
}

#demo-examples {
    background: transparent !important;
    color: var(--muted-cream) !important;
}

#demo-examples button,
#demo-examples .example {
    background: var(--forest) !important;
    color: var(--cream) !important;
    border: 1px solid rgba(244, 237, 228, 0.28) !important;
}

#demo-examples button span,
#demo-examples .example span,
#demo-examples .label {
    color: var(--cream) !important;
}

#demo-examples button:hover,
#demo-examples .example:hover {
    background: var(--terracotta) !important;
    color: var(--cream) !important;
}

.workflow-note {
    color: var(--muted-cream) !important;
    font-size: 0.9rem !important;
    margin-top: 12px !important;
}

#status-panel {
    background: rgba(196, 103, 63, 0.16) !important;
    border: 1px solid rgba(196, 103, 63, 0.45) !important;
    border-radius: 12px !important;
    color: var(--cream) !important;
    padding: 4px 14px !important;
}

.output-panel {
    background: var(--cream) !important;
    border-radius: 16px !important;
    color: var(--forest) !important;
    min-height: 250px;
}

.output-panel .prose, .output-panel h1, .output-panel h2,
.output-panel h3, .output-panel p, .output-panel li {
    color: var(--forest) !important;
}

.social-preview, .carousel-preview {
    background: var(--cream);
    border-radius: 16px;
    color: var(--forest);
    padding: 18px;
    min-height: 220px;
}

.social-profile {
    align-items: center;
    display: flex;
    gap: 10px;
    margin-bottom: 16px;
}

.social-profile small {
    color: #68776D;
    display: block;
    font-size: 0.78rem;
    margin-top: 2px;
}

.avatar {
    align-items: center;
    background: var(--terracotta);
    border-radius: 50%;
    color: var(--cream);
    display: inline-flex;
    font-weight: 800;
    height: 38px;
    justify-content: center;
    width: 38px;
}

.social-copy p {
    color: var(--forest);
    line-height: 1.5;
    margin: 0 0 10px;
    white-space: pre-wrap;
}

.social-actions {
    border-top: 1px solid rgba(47, 74, 58, 0.15);
    color: #68776D;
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
    background: var(--forest);
    border-radius: 12px;
    color: var(--cream);
    flex: 0 0 190px;
    min-height: 220px;
    padding: 16px;
}

.carousel-slide h3 {
    color: var(--cream);
    font-size: 1rem;
    line-height: 1.15;
    margin: 28px 0 14px;
}

.carousel-slide p {
    color: var(--cream);
    font-size: 0.84rem;
    line-height: 1.45;
}

.slide-number {
    color: var(--terracotta);
    font-size: 0.72rem;
    font-weight: 800;
    text-transform: uppercase;
}

#footer {
    color: var(--muted-cream);
    font-size: 0.85rem;
    padding-top: 24px;
    text-align: center;
}
"""


def _generator(model: str):
    return partial(generate_text, model=model.strip() or "gpt-4o-mini")


def source_summary() -> str:
    """Show the approved documents currently used by the content pipeline."""
    try:
        items = load_approved_items(KB)
        if not items:
            return "No approved knowledge-base documents found."
        lines = ["### Approved knowledge-base sources"]
        for item in items:
            lines.append(f"- `{item['path']}`")
        return "\n".join(lines)
    except Exception as exc:
        return f"Unable to load knowledge-base sources: `{exc}`"


def save_generated(text: str, brief_path: str, platform: str, label: str) -> str:
    """Save a generated draft beside its approved brief for download."""
    folder = Path(brief_path).parent
    stamp = datetime.now().strftime("%H%M%S")
    path = folder / f"{platform}_{label}_{stamp}.md"
    path.write_text(text, encoding="utf-8")
    return str(path)


def run_hype_check_and_images(text: str, brief: str, path: str, platform: str) -> tuple[str, list[str]]:
    """Run the real rule-based hype check and render images only for ready posts."""
    post_path = Path(path)
    rules = load_rules(KB, brief)
    results = check_post(text, platform, rules)
    report = render_report([(post_path.name, results)])
    report_path = post_path.with_name(f"{post_path.stem}_hype_report.md")
    report_path.write_text(report, encoding="utf-8")
    if not passed(results):
        return report, []
    mark_post(post_path, READY_STATUS)
    return report, [str(image) for image in render_post(post_path, rules)]


def comparison_view(history: dict) -> str:
    """Render a compact v1/v2 diff for the latest revision."""
    if not history or not any(len(items) > 1 for items in history.values()):
        return "No revision comparison yet. Generate content, then request a revision."
    blocks = ["### Draft comparison"]
    for platform, versions in history.items():
        if len(versions) < 2:
            continue
        diff = "\n".join(
            difflib.unified_diff(
                versions[-2].splitlines(),
                versions[-1].splitlines(),
                fromfile=f"{platform} v1",
                tofile=f"{platform} v2",
                lineterm="",
            )
        )
        blocks.append(f"#### {platform.title()}\n```diff\n{diff or 'No text changes'}\n```")
    return "\n\n".join(blocks)


def brief_rationale(brief: str) -> str:
    """Explain the strategic choices made in the brief."""
    if not brief.strip():
        return ""
    return (
        "### Why this brief was created\n\n"
        f"- **Audience:** {brief_field(brief, 'Persona / audience') or 'Not stated'}\n"
        f"- **Angle:** {brief_field(brief, 'Angle') or 'Not stated'}\n"
        f"- **Key fact:** {brief_field(brief, 'Key fact') or 'Not stated'}\n"
        f"- **Source:** `{brief_field(brief, 'Source') or 'Not stated'}`\n"
        f"- **Content structure:** {brief_field(brief, 'Template') or 'Not stated'}"
    )


def history_summary() -> str:
    """Show a compact list of recent generated runs."""
    paths = sorted(Path("outputs").glob("*/brief.md"), reverse=True)[:8]
    if not paths:
        return "No generated content history yet."
    lines = ["### Recent content history"]
    for path in paths:
        lines.append(f"- `{path.parent.name}`")
    return "\n".join(lines)


def content_metrics(text: str) -> str:
    """Return simple, explainable length and readability indicators."""
    words = re.findall(r"\b[\w'-]+\b", text)
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
    word_count = len(words)
    sentence_count = max(len(sentences), 1)
    average = word_count / sentence_count
    length_label = "Short" if word_count < 120 else "Medium" if word_count < 220 else "Long"
    readability = "Easy to scan" if average <= 18 else "Moderate density" if average <= 25 else "Dense"
    return (
        f"**{word_count} words** · **{sentence_count} sentences** · **{length_label}**\n\n"
        f"Average sentence length: **{average:.1f} words** · Readability: **{readability}**"
    )


def citation_summary(brief: str, text: str) -> str:
    """Show the source file and source-backed numbers used for a generated draft."""
    try:
        items = load_approved_items(KB)
        source = brief_field(brief, "Source") or "Not stated"
        numbers = re.findall(r"\d[\d,.]*\d|\d", text)
        if not numbers:
            number_line = "No numerical claims detected."
        else:
            matches = []
            for number in dict.fromkeys(numbers):
                files = [item["path"] for item in items if number in item["text"]]
                matches.append(f"- `{number}` → {', '.join(files[:3]) or 'not found'}")
            number_line = "\n".join(matches)
        return (
            "### Sources & citations\n\n"
            f"Brief source: `{source}`\n\n"
            "Numbers found in the approved knowledge base:\n"
            f"{number_line}"
        )
    except Exception as exc:
        return f"### Sources & citations\n\nUnable to build citations: `{exc}`"


def linkedin_preview(text: str) -> str:
    """Render a lightweight LinkedIn-style preview."""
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


def make_brief(topic: str, tone: str, audience: str, goal: str, platform: str, template: str, model: str):
    """Create and save a draft brief, returning its text and path."""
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


def generate_posts(brief: str, path: str, platform: str, model: str):
    """Generate one or both platform posts from an approved brief."""
    if not brief.strip() or not path.strip():
        raise gr.Error("Create and approve a brief before generating content.")

    try:
        downloads = []
        drafts = {}
        paths = {}
        history = {}
        reports = []
        images = {"linkedin": [], "instagram": []}
        generator = _generator(model)
        for selected_platform in platforms_for(platform):
            post = publish_post(
                Path(path),
                KB,
                selected_platform,
                generate=generator,
            )
            drafts[selected_platform] = post
            output_path = save_generated(post, path, selected_platform, "v1")
            paths[selected_platform] = output_path
            downloads.append(output_path)
            report, rendered = run_hype_check_and_images(post, brief, output_path, selected_platform)
            reports.append(report)
            images[selected_platform] = rendered
            history[selected_platform] = [post]
        linkedin = drafts.get("linkedin", "")
        instagram = drafts.get("instagram", "")
        combined = "\n\n".join(drafts.values())
        return (
            linkedin,
            instagram,
            linkedin_preview(linkedin),
            instagram_preview(instagram),
            content_metrics(combined),
            citation_summary(brief, combined),
            "Content generated successfully.",
            downloads,
            "\n\n---\n\n".join(reports),
            images["linkedin"][0] if images["linkedin"] else None,
            images["instagram"],
            comparison_view(history),
            {"current": drafts, "paths": paths, "history": history},
        )
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def revise_content(feedback: str, path: str, platform: str, model: str, drafts: dict):
    """Revise the latest generated content using human feedback."""
    if not feedback.strip():
        raise gr.Error("Add feedback before requesting a revision.")
    state = drafts or {}
    current = state.get("current", {})
    if not path.strip() or not current:
        raise gr.Error("Generate content before requesting a revision.")

    try:
        downloads = []
        updated = dict(current)
        paths = dict(state.get("paths", {}))
        history = {key: list(value) for key, value in state.get("history", {}).items()}
        reports = []
        images = {"linkedin": [], "instagram": []}
        generator = _generator(model)
        selected = [item for item in platforms_for(platform) if item in current]
        for selected_platform in selected:
            revised = revise_post(
                current[selected_platform],
                feedback,
                Path(path),
                KB,
                selected_platform,
                generate=generator,
            )
            updated[selected_platform] = revised
            version = len(history.get(selected_platform, [current[selected_platform]])) + 1
            output_path = save_generated(revised, path, selected_platform, f"v{version}")
            paths[selected_platform] = output_path
            downloads.append(output_path)
            report, rendered = run_hype_check_and_images(revised, Path(path).read_text(encoding="utf-8"), output_path, selected_platform)
            reports.append(report)
            images[selected_platform] = rendered
            history.setdefault(selected_platform, []).append(revised)
        linkedin = updated.get("linkedin", "")
        instagram = updated.get("instagram", "")
        combined = "\n\n".join(updated.values())
        return (
            linkedin,
            instagram,
            linkedin_preview(linkedin),
            instagram_preview(instagram),
            content_metrics(combined),
            citation_summary(Path(path).read_text(encoding="utf-8"), combined),
            "Revision generated successfully.",
            downloads,
            "\n\n---\n\n".join(reports),
            images["linkedin"][0] if images["linkedin"] else None,
            images["instagram"],
            comparison_view(history),
            {"current": updated, "paths": paths, "history": history},
        )
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


with gr.Blocks(title="The Know-How AI Content Creator", css=CUSTOM_CSS) as demo:
    with gr.Column(elem_id="app-shell"):
        gr.HTML(
            "<div id='hero'>"
            "<div class='eyebrow'>The Know How · Content studio</div>"
            "<h1>Turn what you know into content people can use.</h1>"
            "<p>Build grounded, brand-aware posts from your approved primary and secondary knowledge bases.</p>"
            "</div>"
        )

        with gr.Tabs():
            with gr.Tab("Brief"):
                with gr.Column(elem_classes="section-card"):
                    gr.Markdown("## 01 · Shape the idea", elem_classes="section-heading")
                    topic = gr.Textbox(
                        label="What do you want to say?",
                        placeholder="Example: What HR professionals can package from their experience",
                        lines=3,
                    )
                    gr.Examples(
                        examples=[
                            ["How HR professionals can turn repeated workplace questions into a useful product"],
                            ["What a slow first sale teaches us about creating a simple digital product"],
                        ],
                        inputs=topic,
                        label="Try a demo idea",
                        elem_id="demo-examples",
                    )
                    with gr.Accordion("Brand voice settings", open=False):
                        with gr.Row():
                            tone = gr.Textbox(value="Warm, practical, honest", label="Tone")
                            audience = gr.Textbox(value="HR professionals", label="Audience")
                            goal = gr.Textbox(value="Build trust and spark action", label="Content goal")
                    with gr.Row():
                        platform = gr.Dropdown(choices=list(PLATFORMS), value="linkedin", label="Platform")
                        template = gr.Dropdown(choices=list(TEMPLATES), value="trade_off_card", label="Content template")
                        model = gr.Textbox(value="gpt-4o-mini", label="LLM model")
                    create_button = gr.Button("Create draft brief", elem_classes="primary-button")
                    sources = gr.Markdown(source_summary())
                    refresh_sources = gr.Button("Refresh approved sources", elem_classes="secondary-button")

                with gr.Column(elem_classes="section-card"):
                    gr.Markdown("## 02 · Review before publishing", elem_classes="section-heading")
                    gr.Markdown(
                        "The brief is grounded in the knowledge base first. Edit it carefully before approving it.",
                        elem_classes="workflow-note",
                    )
                    brief_path = gr.Textbox(visible=False)
                    brief = gr.Textbox(label="Editable brief", lines=18, show_copy_button=True)
                    rationale = gr.Markdown(elem_classes="workflow-note")
                    approve_button = gr.Button("Approve brief", elem_classes="secondary-button")

            with gr.Tab("Post"):
                status = gr.Markdown("Ready when you are.", elem_id="status-panel")
                with gr.Column(elem_classes="section-card"):
                    gr.Markdown("## 03 · Your content", elem_classes="section-heading")
                    with gr.Row():
                        with gr.Column():
                            gr.Markdown("### LinkedIn", elem_classes="section-heading")
                            linkedin_output = gr.Textbox(label="Copyable LinkedIn draft", lines=12, show_copy_button=True)
                            linkedin_visual = gr.HTML(label="LinkedIn preview")
                            linkedin_image = gr.Image(label="LinkedIn cover", type="filepath")
                        with gr.Column():
                            gr.Markdown("### Instagram", elem_classes="section-heading")
                            instagram_output = gr.Textbox(label="Copyable Instagram draft", lines=12, show_copy_button=True)
                            instagram_visual = gr.HTML(label="Instagram preview")
                            instagram_images = gr.Gallery(label="Rendered 7-slide gallery", columns=4, height="auto")
                    with gr.Row():
                        metrics = gr.Markdown(elem_classes="workflow-note")
                        citations = gr.Markdown(elem_classes="workflow-note")
                    downloads = gr.File(label="Download generated files", file_count="multiple")
                    hype_report = gr.Markdown(elem_classes="workflow-note")
                    with gr.Row():
                        generate_button = gr.Button("Generate content", elem_classes="primary-button")
                        regenerate_button = gr.Button("Regenerate", elem_classes="secondary-button")
                        export_button = gr.Button("Export PDF", elem_classes="primary-button")
                    pdf_download = gr.File(label="PDF export", visible=False)

            with gr.Tab("Feedback"):
                with gr.Column(elem_classes="section-card"):
                    gr.Markdown("## 04 · Improve the draft", elem_classes="section-heading")
                    feedback = gr.Textbox(
                        label="Feedback for v2",
                        placeholder="Example: Make the hook more direct and shorten the final paragraph.",
                        lines=4,
                    )
                    revise_button = gr.Button("Generate v2", elem_classes="primary-button")
                    comparison = gr.Markdown(elem_classes="workflow-note")
                    history = gr.Markdown(history_summary())
                    refresh_history = gr.Button("Refresh content history", elem_classes="secondary-button")

            generated_state = gr.State({})

        gr.HTML("<div id='footer'>The Know How · Grow what you know</div>")

    create_button.click(
        make_brief,
        inputs=[topic, tone, audience, goal, platform, template, model],
        outputs=[brief, brief_path, status, rationale],
    )
    refresh_sources.click(source_summary, outputs=sources)
    approve_button.click(
        approve_draft,
        inputs=[brief, brief_path],
        outputs=[brief, brief_path, status, rationale],
    )
    generate_button.click(
        generate_posts,
        inputs=[brief, brief_path, platform, model],
        outputs=[linkedin_output, instagram_output, linkedin_visual, instagram_visual, metrics, citations, status, downloads, hype_report, linkedin_image, instagram_images, comparison, generated_state],
    )
    revise_button.click(
        revise_content,
        inputs=[feedback, brief_path, platform, model, generated_state],
        outputs=[linkedin_output, instagram_output, linkedin_visual, instagram_visual, metrics, citations, status, downloads, hype_report, linkedin_image, instagram_images, comparison, generated_state],
    )
    regenerate_button.click(
        generate_posts,
        inputs=[brief, brief_path, platform, model],
        outputs=[linkedin_output, instagram_output, linkedin_visual, instagram_visual, metrics, citations, status, downloads, hype_report, linkedin_image, instagram_images, comparison, generated_state],
    )
    export_button.click(
        export_pdf,
        inputs=[linkedin_output, instagram_output, brief_path, platform],
        outputs=pdf_download,
    ).then(lambda: gr.update(visible=True), outputs=pdf_download)
    refresh_history.click(history_summary, outputs=history)


if __name__ == "__main__":
    demo.launch()

