"""Gradio interface for The Know-How content workflow.

Run with:
    python app.py
"""

from datetime import datetime
from functools import partial
from pathlib import Path
import re

import gradio as gr

from src.content_pipeline import (
    PLATFORMS,
    TEMPLATES,
    all_banned_phrases,
    approve_brief,
    create_brief,
    find_banned,
    format_kb_for_llm,
    load_approved_items,
    platforms_for,
    publish_post,
    revise_post,
    save_brief,
)
from src.knowledge_base import KnowledgeBase
from src.llm_integration import generate_text
from src.prompt_templates import brand_disclaimer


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


def validate_content(text: str) -> str:
    """Run lightweight trust and format checks on generated content."""
    try:
        items = load_approved_items(KB)
        source_text = format_kb_for_llm(items)
        banned = find_banned(text, all_banned_phrases(items))
        disclaimer = brand_disclaimer(items)
        numbers_ok = all(number in source_text for number in re.findall(r"\d[\d,.]*\d|\d", text))
        checks = [
            f"{'✅' if not banned else '⚠️'} Banned-phrase check",
            f"{'✅' if disclaimer in text else '⚠️'} Required disclaimer",
            f"{'✅' if numbers_ok else '⚠️'} Numbers appear in approved sources",
        ]
        if banned:
            checks[0] += f" — found: {', '.join(banned)}"
        return "### Content checks\n\n" + "\n\n".join(checks)
    except Exception as exc:
        return f"### Content checks\n\nUnable to validate: `{exc}`"


def save_generated(text: str, brief_path: str, platform: str, label: str) -> str:
    """Save a generated draft beside its approved brief for download."""
    folder = Path(brief_path).parent
    stamp = datetime.now().strftime("%H%M%S")
    path = folder / f"{platform}_{label}_{stamp}.md"
    path.write_text(text, encoding="utf-8")
    return str(path)


def make_brief(topic: str, platform: str, template: str, model: str):
    """Create and save a draft brief, returning its text and path."""
    if not topic.strip():
        raise gr.Error("Enter a content topic first.")

    try:
        brief = create_brief(
            topic.strip(),
            KB,
            template,
            platform,
            generate=_generator(model),
        )
        path = save_brief(brief, topic.strip())
        return brief, str(path), "Draft created. Review it, then click Approve brief."
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def approve_draft(brief: str, path: str):
    """Approve the current draft so it can be published."""
    if not brief.strip() or not path.strip():
        raise gr.Error("Create a brief before approving it.")

    try:
        approved_path = approve_brief(Path(path))
        approved = approved_path.read_text(encoding="utf-8")
        return approved, str(approved_path), "Brief approved. You can now generate the post."
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def generate_posts(brief: str, path: str, platform: str, model: str):
    """Generate one or both platform posts from an approved brief."""
    if not brief.strip() or not path.strip():
        raise gr.Error("Create and approve a brief before generating content.")

    try:
        outputs = []
        downloads = []
        drafts = {}
        generator = _generator(model)
        for selected_platform in platforms_for(platform):
            post = publish_post(
                Path(path),
                KB,
                selected_platform,
                generate=generator,
            )
            drafts[selected_platform] = post
            downloads.append(save_generated(post, path, selected_platform, "draft"))
            outputs.append(f"## {selected_platform.title()}\n\n{post.strip()}")
        combined = "\n\n---\n\n".join(outputs)
        return (
            combined,
            "Content generated successfully.",
            downloads,
            validate_content(combined),
            drafts,
        )
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def revise_content(feedback: str, path: str, platform: str, model: str, drafts: dict):
    """Revise the latest generated content using human feedback."""
    if not feedback.strip():
        raise gr.Error("Add feedback before requesting a revision.")
    if not path.strip() or not drafts:
        raise gr.Error("Generate content before requesting a revision.")

    try:
        outputs = []
        downloads = []
        updated = dict(drafts)
        generator = _generator(model)
        selected = [item for item in platforms_for(platform) if item in drafts]
        for selected_platform in selected:
            revised = revise_post(
                drafts[selected_platform],
                feedback,
                Path(path),
                KB,
                selected_platform,
                generate=generator,
            )
            updated[selected_platform] = revised
            downloads.append(save_generated(revised, path, selected_platform, "revision"))
            outputs.append(f"## {selected_platform.title()}\n\n{revised.strip()}")
        combined = "\n\n---\n\n".join(outputs)
        return (
            combined,
            "Revision generated successfully.",
            downloads,
            validate_content(combined),
            updated,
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

        with gr.Column(elem_classes="section-card"):
            gr.Markdown("## 01 · Shape the idea", elem_classes="section-heading")
            topic = gr.Textbox(
                label="What do you want to say?",
                placeholder="Example: What HR professionals can package from their experience",
                lines=3,
            )
            with gr.Row():
                platform = gr.Dropdown(
                    choices=list(PLATFORMS),
                    value="linkedin",
                    label="Platform",
                )
                template = gr.Dropdown(
                    choices=list(TEMPLATES),
                    value="trade_off_card",
                    label="Content template",
                )
                model = gr.Textbox(value="gpt-4o-mini", label="LLM model")
            create_button = gr.Button("Create draft brief", elem_classes="primary-button")
            sources = gr.Markdown(source_summary())
            refresh_sources = gr.Button("Refresh approved sources", elem_classes="secondary-button")

        with gr.Column(elem_classes="section-card"):
            gr.Markdown("## 02 · Review before publishing", elem_classes="section-heading")
            gr.Markdown(
                "The brief is grounded in the knowledge base first. Review it carefully before generating a post.",
                elem_classes="workflow-note",
            )
            brief_path = gr.Textbox(visible=False)
            brief = gr.Markdown(elem_classes="output-panel")
            with gr.Row():
                approve_button = gr.Button("Approve brief", elem_classes="secondary-button")
                generate_button = gr.Button("Generate content", elem_classes="primary-button")

        status = gr.Markdown("Ready when you are.", elem_id="status-panel")

        with gr.Column(elem_classes="section-card"):
            gr.Markdown("## 03 · Your content", elem_classes="section-heading")
            generated = gr.Markdown(elem_classes="output-panel")
            downloads = gr.File(label="Download generated files", file_count="multiple")
            validation = gr.Markdown(elem_classes="workflow-note")
            feedback = gr.Textbox(
                label="Revision feedback",
                placeholder="Example: Make the hook more direct and shorten the final paragraph.",
                lines=3,
            )
            revise_button = gr.Button("Generate revision", elem_classes="secondary-button")
            generated_state = gr.State({})

        gr.HTML("<div id='footer'>The Know How · Grow what you know</div>")

    create_button.click(
        make_brief,
        inputs=[topic, platform, template, model],
        outputs=[brief, brief_path, status],
    )
    refresh_sources.click(source_summary, outputs=sources)
    approve_button.click(
        approve_draft,
        inputs=[brief, brief_path],
        outputs=[brief, brief_path, status],
    )
    generate_button.click(
        generate_posts,
        inputs=[brief, brief_path, platform, model],
        outputs=[generated, status, downloads, validation, generated_state],
    )
    revise_button.click(
        revise_content,
        inputs=[feedback, brief_path, platform, model, generated_state],
        outputs=[generated, status, downloads, validation, generated_state],
    )


if __name__ == "__main__":
    demo.launch()

