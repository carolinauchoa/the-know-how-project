"""Acceptance tests for the FR-010 Gradio workflow.

These tests exercise the UI handlers without making LLM or image-rendering calls.
"""

import re
from pathlib import Path

import pytest

import app
from src.content_pipeline import publish_post
from src.knowledge_base import KnowledgeBase


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """No test may reach the real generate_text (an API call if .env holds a key): a test that needs the LLM
    gives a fake. The fact check catches errors, so a stray call is recorded and fails the test here."""
    calls = []

    def guard(prompt, **kwargs):
        calls.append(prompt)
        raise RuntimeError("real generate_text called in a test")

    monkeypatch.setattr(app, "generate_text", guard)
    yield
    assert not calls, f"{len(calls)} real LLM call(s) in this test"


def test_editable_brief_is_saved_before_approval(tmp_path: Path):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: draft\n\n# Original brief\n", encoding="utf-8")

    approved, saved_path, status, _ = app.approve_draft(
        "status: draft\n\n# Edited brief\n",
        str(brief_path),
    )

    assert saved_path == str(brief_path)
    assert "status: approved" in approved
    assert "Edited brief" in brief_path.read_text(encoding="utf-8")
    assert "approved" in status.lower()


def test_unapproved_brief_cannot_be_published(tmp_path: Path):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: draft\n", encoding="utf-8")

    def should_not_call(_: str) -> str:
        pytest.fail("The LLM must not be called for an unapproved brief")

    with pytest.raises(PermissionError):
        publish_post(brief_path, KnowledgeBase(), "linkedin", generate=should_not_call)


def test_generate_handler_keeps_platform_drafts_and_runs_checks(monkeypatch, tmp_path: Path):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")

    monkeypatch.setattr(app, "publish_post", lambda *args, **kwargs: "A generated draft")
    monkeypatch.setattr(
        app,
        "run_hype_check_and_images",
        lambda *args, **kwargs: ("# Hype check: PASS", ["slide.png"]),
    )

    result = app.generate_posts("status: approved\n\n# Brief\n", str(brief_path), "linkedin", "test-model")

    assert result[0] == "A generated draft"
    assert result[1] == ""
    assert "Hype check: PASS" in result[8]
    assert result[9] == "slide.png"
    assert result[-1]["current"]["linkedin"] == "A generated draft"


def test_revision_preserves_v1_and_builds_comparison(monkeypatch, tmp_path: Path):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")
    monkeypatch.setattr(app, "revise_post", lambda *args, **kwargs: "A revised draft")
    monkeypatch.setattr(
        app,
        "run_hype_check_and_images",
        lambda *args, **kwargs: ("# Hype check: PASS", []),
    )
    state = {
        "current": {"linkedin": "A first draft"},
        "paths": {"linkedin": str(brief_path)},
        "history": {"linkedin": ["A first draft"]},
    }

    result = app.revise_content("Make it clearer", str(brief_path), "linkedin", "test-model", state)

    assert result[0] == "A revised draft"
    assert "What changed" in result[11] and "LinkedIn: v1 → v2" in result[11]
    assert "<del class='diff-del'>first</del>" in result[11]  # v1 word removed
    assert "<ins class='diff-add'>revised</ins>" in result[11]  # v2 word added
    assert "@@" not in result[11] and "+++" not in result[11]  # no raw unified diff
    assert result[-1]["history"]["linkedin"] == ["A first draft", "A revised draft"]


# ------------------------------------------------------------- FR-010 usability: step flow, badges, sources


def _step_labels(updates):
    return [u["value"] for u in updates[:3]], [u.get("interactive") for u in updates[:3]]


def test_step_bar_locks_post_and_feedback_until_ready():
    labels, interactive = _step_labels(app.step_view(dict(app.NEW_PROGRESS), "brief"))
    assert labels == ["① Brief · now", "② Post · Approve a brief first", "③ Feedback · Create a post first"]
    assert interactive == [True, False, False]

    # Asking for a locked step falls back to the brief.
    assert app.step_view(dict(app.NEW_PROGRESS), "feedback")[3].selected == "brief"


def test_step_bar_marks_done_steps_and_unlocks_in_order():
    approved = {"brief_approved": True, "post_ready": False}
    labels, interactive = _step_labels(app.step_view(approved, "post"))
    assert labels == ["① Brief ✓", "② Post · now", "③ Feedback · Create a post first"]
    assert interactive == [True, True, False]

    ready = {"brief_approved": True, "post_ready": True}
    labels, _ = _step_labels(app.step_view(ready, "feedback"))
    assert labels == ["① Brief ✓", "② Post ✓", "③ Feedback · now"]
    assert app.step_view(ready, "feedback")[3].selected == "feedback"


def test_instructions_are_one_short_line_per_step():
    assert set(app.INSTRUCTIONS) == set(app.STEPS)
    for line in app.INSTRUCTIONS.values():
        assert len(line.split()) <= 12 and "\n" not in line


def test_human_labels_for_templates_and_platforms():
    assert [value for _, value in app.TEMPLATE_CHOICES] == ["trade_off_card", "claim_vs_reality", "bias_breakdown"]
    assert [label.split(" — ")[0] for label, _ in app.TEMPLATE_CHOICES] == [
        "Trade-off card", "Claim vs reality", "Bias breakdown"]
    assert all(" — " in label for label, _ in app.TEMPLATE_CHOICES)  # one-line description each
    assert app.PLATFORM_CHOICES == [("LinkedIn", "linkedin"), ("Instagram", "instagram"), ("Both", "both")]


def test_hype_badges_show_pass_and_needs_a_fix_in_plain_words():
    from src.hype_check import CheckResult, render_report

    report = render_report([
        ("linkedin_v1.md", [CheckResult("Banned phrases", True)], ""),
        ("instagram_v1.md", [CheckResult("Exactly 7 slides", False, "found 6"),
                             CheckResult("Caption present", True)], ""),
    ])
    html = app.hype_badges(report)

    assert "✓ PASS" in html and "<strong>LinkedIn</strong> passed every check" in html
    assert "Needs a fix" in html and "<strong>Instagram</strong>" in html
    assert "The carousel needs exactly 7 slides" in html and "found 6" in html
    assert "Caption" not in html  # passed checks are not listed


def test_empty_states():
    assert app.hype_badges("") == app.EMPTY_HYPE
    assert "will appear here" in app.EMPTY_HYPE
    assert "will appear here" in app.linkedin_preview("")
    assert "will appear here" in app.instagram_preview("")


def test_sources_overview_groups_brand_and_real_stories_by_name():
    label, text = app.sources_overview()
    count = len(app.load_approved_items(app.KB))

    assert label == f"Sources the AI can use ({count} approved)"
    assert text.index("**Our brand**") < text.index("**Real stories**")
    assert "Brand guidelines" in text and "Playbook" in text
    stories = text.split("**Real stories**")[1]
    assert ".md" not in stories and "secondary/" not in stories  # people, not file names


def test_approve_unlocks_post_and_shows_next(tmp_path: Path):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: draft\n\n# Brief\n", encoding="utf-8")

    result = app.ui_approve("status: draft\n\n# Brief\n", str(brief_path), dict(app.NEW_PROGRESS))

    assert result[2] == "✓ Brief approved"
    assert result[4]["visible"] is True  # "Next: create the post →"
    assert result[6]["interactive"] is True  # Post step unlocked
    assert result[-1] == {"brief_approved": True, "post_ready": False}


def test_generate_unlocks_feedback_only_when_a_post_exists(monkeypatch, tmp_path: Path):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")
    monkeypatch.setattr(app, "publish_post", lambda *args, **kwargs: "A generated draft")
    monkeypatch.setattr(app, "run_hype_check_and_images", lambda *args, **kwargs: ("# Hype check: PASS", []))
    progress = {"brief_approved": True, "post_ready": False}

    result = app.ui_generate("status: approved\n", str(brief_path), "linkedin", "test-model", progress)

    assert result[6].startswith("✓ Post created")
    assert result[14]["visible"] is True  # "Next: give feedback →"
    assert result[15]["visible"] is False and result[16]["visible"] is False  # no Fix / Accept when it passes
    assert result[-1]["post_ready"] is True
    assert result[21]["value"] == "③ Feedback" and result[21]["interactive"] is True  # Feedback step unlocked


def test_real_hype_check_report_renders_as_badge(tmp_path: Path):
    # No monkeypatch: the real rule-based check runs (a too-short post fails, so no images are rendered).
    post_path = tmp_path / "linkedin_v1_120000.md"
    post_path.write_text("Too short.", encoding="utf-8")

    report, images = app.run_hype_check_and_images("Too short.", "", str(post_path), "linkedin")

    assert report.startswith("# Hype check: FAIL") and images == []
    assert "Needs a fix" in app.hype_badges(report)


def test_status_explains_missing_image_when_a_post_needs_a_fix(monkeypatch, tmp_path: Path):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")
    monkeypatch.setattr(app, "publish_post", lambda *args, **kwargs: "A generated draft")
    monkeypatch.setattr(app, "run_hype_check_and_images",
                        lambda *args, **kwargs: ("# Hype check: FAIL\n\n## linkedin_v1.md — FAIL\n", []))

    result = app.ui_generate("status: approved\n", str(brief_path), "linkedin", "m", {"brief_approved": True})

    assert result[9] == {"__type__": "update", "value": None, "visible": False}  # no empty cover box
    assert "Images are drawn only for posts that pass" in result[6]


# ------------------------------------------------------------- FR-010 citations: real facts, one case-study source


def test_citations_skip_slide_numbers_list_numbers_and_small_counts():
    post = ("Slide 1: Three ideas\nStep 2: list 3 ideas.\n1. Write it down.\n2. Test it.\n"
            "Alex earned $2,000 a month after 5 weeks.\n#HR")
    text = app.citation_summary("", post)
    facts = text.split("**Facts and their source:**")[1]

    assert "`$2,000 a month`" in facts and "`5 weeks`" in facts
    for noise in ("`1", "`2`", "`3", "Slide"):
        assert noise not in facts


def test_each_fact_points_to_one_approved_case_study():
    text = app.citation_summary("", "Ana sold over 6,000 products in 50+ countries, with a 116% ROI.")
    fact_lines = [line for line in text.splitlines() if line.startswith("- `")]

    assert [line.split("`")[1] for line in fact_lines] == ["6,000 products", "50+ countries", "116% ROI"]
    for line in fact_lines:
        assert line.count("secondary/") == 1  # exactly one source
        assert "Ana Colak Fustin" in line


def test_citations_never_name_past_posts_or_brand_guidelines():
    # The past-post samples repeat case facts word for word (e.g. "6,000 products").
    past = [item for item in app.load_approved_items(app.KB) if item["path"].startswith("primary/past_content/")]
    assert any("6,000" in item["text"] for item in past)

    text = app.citation_summary("Source: primary/past_content/sample_01.md\n", "Ana sold over 6,000 products.")

    assert "past_content" not in text and "brand_guidelines" not in text
    assert "**Brief source:** not stated" in text  # a style sample is never a brief's source


def test_unknown_number_is_flagged_not_cited():
    text = app.citation_summary("", "She sold 987,654 copies.")
    assert "`987,654 copies` — **not found in an approved case study: check it**" in text


def test_citations_sit_in_a_closed_accordion_and_links_are_cream():
    accordions = {block.label: block for block in app.demo.blocks.values() if isinstance(block, app.gr.Accordion)}
    assert "Sources & citations" in accordions and accordions["Sources & citations"].open is False
    assert app.build_theme().link_text_color == app.CREAM
    assert "a, a:visited" in app.CUSTOM_CSS and app.CREAM in app.CUSTOM_CSS



# ------------------------------------------------------------- FR-006/FR-010 Feedback step: retry, fix, accept, compare

FAIL_REPORT = "# Hype check: FAIL\n\n## linkedin_v2.md — FAIL\n\n| Check | Result | Details |\n|---|---|---|\n" \
              "| Word count 120–200 | FAIL | Too short: 119 words, needs at least 120 (disclaimer and hashtags not counted) |\n"
PASS_REPORT = "# Hype check: PASS\n\n## linkedin_v2.md — PASS\n"


def _revision_setup(monkeypatch, tmp_path: Path, reports: list[str], texts: list[str]):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")
    calls = []

    def fake_revise(base, feedback, path, kb, platform, generate=None, fix_instructions="", previous_draft=""):
        calls.append({"base": base, "fixes": fix_instructions, "previous": previous_draft})
        return texts[len(calls) - 1]

    queue = list(reports)
    monkeypatch.setattr(app, "revise_post", fake_revise)
    monkeypatch.setattr(app, "run_hype_check_and_images", lambda *a, **k: (queue.pop(0), []))
    monkeypatch.setattr(app, "retry_fixes", lambda text, brief, platform: "- LENGTH: add one paragraph")
    state = {"current": {"linkedin": "A first draft"}, "paths": {"linkedin": str(brief_path)},
             "history": {"linkedin": ["A first draft"]}}
    return brief_path, calls, state


def test_failing_v2_gets_one_automatic_retry_with_fix_instructions(monkeypatch, tmp_path: Path):
    brief_path, calls, state = _revision_setup(monkeypatch, tmp_path, [FAIL_REPORT, PASS_REPORT],
                                               ["Too short v2", "Fixed v2"])

    result = app.revise_content("Warmer tone", str(brief_path), "linkedin", "m", state)

    assert len(calls) == 2
    assert calls[1]["fixes"] == "- LENGTH: add one paragraph" and calls[1]["previous"] == "Too short v2"
    assert calls[1]["base"] == "A first draft"  # the retry still revises v1 with the same feedback
    assert result[0] == "Fixed v2" and result[-1]["pending"] == []
    assert result[-1]["history"]["linkedin"] == ["A first draft", "Fixed v2"]
    assert [Path(f).name.split("_")[1] for f in result[7]] == ["v2", "v2b"]


def test_still_failing_shows_fix_and_accept_never_a_dead_end(monkeypatch, tmp_path: Path):
    brief_path, calls, state = _revision_setup(monkeypatch, tmp_path, [FAIL_REPORT, FAIL_REPORT],
                                               ["Too short v2", "Still short v2"])

    view = app.ui_revise("Warmer tone", str(brief_path), "linkedin", "m", state, {"brief_approved": True,
                                                                                    "post_ready": True})

    assert view[-1] == {"brief_approved": True, "post_ready": True}
    assert view[13 + 3]["visible"] is True and view[13 + 4]["visible"] is True  # Fix automatically, Accept anyway
    assert "LinkedIn still needs a fix" in view[14] and "Accept anyway" in view[14]
    assert "Too short: 119 words, needs at least 120" in view[13]  # badge, plain length message
    assert view[12]["pending"] == ["linkedin"]


def test_fix_automatically_revises_the_pending_post_again(monkeypatch, tmp_path: Path):
    brief_path, calls, state = _revision_setup(monkeypatch, tmp_path, [FAIL_REPORT, FAIL_REPORT, PASS_REPORT],
                                               ["Too short v2", "Still short v2", "Good v2"])
    failed = app.revise_content("Warmer tone", str(brief_path), "linkedin", "m", state)[-1]

    result = app.fix_automatically(str(brief_path), "m", failed)

    assert calls[2]["base"] == "A first draft" and calls[2]["previous"] == "Still short v2"
    assert result[0] == "Good v2" and result[-1]["pending"] == []
    assert result[-1]["history"]["linkedin"] == ["A first draft", "Good v2"]  # same version, now fixed
    assert result[6].startswith("✓ Fixed")


def test_accept_anyway_marks_ready_and_notes_it(monkeypatch, tmp_path: Path):
    brief_path, _, state = _revision_setup(monkeypatch, tmp_path, [FAIL_REPORT, FAIL_REPORT],
                                           ["Too short v2", "Still short v2"])
    failed = app.revise_content("Warmer tone", str(brief_path), "linkedin", "m", state)[-1]
    post = Path(failed["paths"]["linkedin"])
    post.with_name(f"{post.stem}_hype_report.md").write_text(FAIL_REPORT, encoding="utf-8")
    monkeypatch.setattr(app, "load_rules", lambda kb, brief: None)
    monkeypatch.setattr(app, "render_post", lambda path, rules: [tmp_path / "linkedin_cover.png"])

    view = app.ui_accept(str(brief_path), failed, {"brief_approved": True, "post_ready": True})

    assert post.read_text(encoding="utf-8").startswith("status: ready")
    assert app.ACCEPTED_NOTE in post.with_name(f"{post.stem}_hype_report.md").read_text(encoding="utf-8")
    assert view[9]["value"] == str(tmp_path / "linkedin_cover.png") and view[9]["visible"]  # the cover is drawn
    assert view[13 + 3]["visible"] is False and view[13 + 4]["visible"] is False
    assert "accepted anyway" in view[14]


def test_comparison_shows_what_changed_and_marks_removed_and_added_words():
    v1 = "status: ready\n\nAna sold 400 templates a month.\n\nWe think patience matters."
    v2 = "Ana sold 400 templates a month.\n\nHonestly, we think patience matters most."
    html = app.comparison_view({"linkedin": [v1, v2]})

    assert "<strong>What changed</strong>" in html and "Paragraph 2 changed" in html
    assert "<del class='diff-del'>We</del>" in html
    assert "<ins class='diff-add'>Honestly, we</ins>" in html and "<ins class='diff-add'>most.</ins>" not in html
    assert "status: ready" not in html  # the status line is not part of the post
    assert "LinkedIn: v1 → v2" in html and "Linkedin" not in html


def test_comparison_limits_bullets_to_four():
    old = "\n\n".join(f"Paragraph {i} old." for i in range(6))
    new = "\n\n".join(f"Paragraph {i} new." for i in range(6))
    bullets = app.change_bullets(old, new, "linkedin")
    assert len(bullets) == 4 and bullets[-1].startswith("…and 3 more changes")


def test_comparison_colours_meet_wcag_aa():
    from src.image_renderer import contrast

    for background in (app.DIFF_RED, app.DIFF_GREEN, app.CREAM):
        assert contrast(app.NEAR_BLACK, background) >= 4.5


def test_recent_runs_section_is_gone():
    labels = [getattr(block, "label", None) for block in app.demo.blocks.values()]
    assert "Recent runs" not in labels and not hasattr(app, "history_summary")



# ------------------------------------------------------------- Post step: same retry and buttons as Feedback


def _publish_setup(monkeypatch, tmp_path: Path, reports: list[str], texts: list[str]):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")
    calls = []

    def fake_publish(path, kb, platform, generate=None, fix_instructions="", previous_draft=""):
        calls.append({"fixes": fix_instructions, "previous": previous_draft})
        return texts[len(calls) - 1]

    queue = list(reports)
    monkeypatch.setattr(app, "publish_post", fake_publish)
    monkeypatch.setattr(app, "run_hype_check_and_images", lambda *a, **k: (queue.pop(0), []))
    monkeypatch.setattr(app, "retry_fixes", lambda text, brief, platform: "- LENGTH: add one paragraph")
    return brief_path, calls


def test_failing_first_post_gets_one_automatic_retry(monkeypatch, tmp_path: Path):
    brief_path, calls = _publish_setup(monkeypatch, tmp_path, [FAIL_REPORT, PASS_REPORT], ["Short v1", "Good v1"])

    result = app.generate_posts("status: approved\n", str(brief_path), "linkedin", "m")

    assert len(calls) == 2 and calls[1] == {"fixes": "- LENGTH: add one paragraph", "previous": "Short v1"}
    assert result[0] == "Good v1" and result[-1]["pending"] == []
    assert result[-1]["history"]["linkedin"] == ["Good v1"]
    assert [Path(f).name.split("_")[1] for f in result[7]] == ["v1", "v1b"]


def test_post_step_shows_fix_and_accept_when_the_retry_still_fails(monkeypatch, tmp_path: Path):
    brief_path, _ = _publish_setup(monkeypatch, tmp_path, [FAIL_REPORT, FAIL_REPORT], ["Short v1", "Still short"])

    view = app.ui_generate("status: approved\n", str(brief_path), "linkedin", "m", {"brief_approved": True})

    assert view[15]["visible"] is True and view[16]["visible"] is True  # Fix automatically, Accept anyway
    assert "LinkedIn still needs a fix" in view[6] and "Images are drawn only for posts that pass" in view[6]
    assert "Too short: 119 words, needs at least 120" in view[13]
    assert view[14]["visible"] is True  # feedback stays possible: never a dead end


def test_post_step_fix_writes_the_post_again_from_the_brief(monkeypatch, tmp_path: Path):
    brief_path, calls = _publish_setup(monkeypatch, tmp_path, [FAIL_REPORT, FAIL_REPORT, PASS_REPORT],
                                       ["Short v1", "Still short", "Good v1"])
    monkeypatch.setattr(app, "revise_post", lambda *a, **k: pytest.fail("a first post is not revised"))
    failed = app.generate_posts("status: approved\n", str(brief_path), "linkedin", "m")[-1]

    view = app.ui_post_fix(str(brief_path), "m", failed, {"brief_approved": True})

    assert calls[2] == {"fixes": "- LENGTH: add one paragraph", "previous": "Still short"}
    assert view[0] == "Good v1" and view[12]["history"]["linkedin"] == ["Good v1"]
    assert view[15]["visible"] is False and view[16]["visible"] is False
    assert view[6].startswith("✓ Fixed")


def test_post_step_accept_marks_ready_and_keeps_downloads(monkeypatch, tmp_path: Path):
    brief_path, _ = _publish_setup(monkeypatch, tmp_path, [FAIL_REPORT, FAIL_REPORT], ["Short v1", "Still short"])
    failed = app.generate_posts("status: approved\n", str(brief_path), "linkedin", "m")[-1]
    monkeypatch.setattr(app, "load_rules", lambda kb, brief: None)
    monkeypatch.setattr(app, "render_post", lambda path, rules: [tmp_path / "linkedin_cover.png"])

    view = app.ui_post_accept(str(brief_path), failed, {"brief_approved": True})

    post = Path(failed["paths"]["linkedin"])
    assert post.read_text(encoding="utf-8").startswith("status: ready")
    assert view[7] == [str(post)] and view[9]["value"] == str(tmp_path / "linkedin_cover.png")
    assert view[15]["visible"] is False and "accepted anyway" in view[6]


# ------------------------------------------------------------- FR-006/FR-010 no empty boxes, cover, stats, real errors

IG_FAIL_REPORT = ("# Hype check: FAIL\n\n## instagram_v1.md — FAIL\n\n| Check | Result | Details |\n|---|---|---|\n"
                  "| Exactly 7 slides | FAIL | Found slides: [1, 2, 3, 4, 5, 6] |\n"
                  "| Slide titles: no step labels | FAIL | A step label is the headline: \"Slide 4: Our tip, step 1:\" |\n")
IG_PASS_REPORT = "# Hype check: PASS\n\n## instagram_v1.md — PASS\n"


def test_failed_instagram_post_shows_a_message_instead_of_an_empty_gallery(monkeypatch, tmp_path: Path):
    from tests.test_publish_hype_check import instagram_post

    brief_path, calls = _publish_setup(monkeypatch, tmp_path, [IG_FAIL_REPORT, IG_FAIL_REPORT],
                                       [instagram_post(), instagram_post()])

    view = app.ui_generate("status: approved\n", str(brief_path), "instagram", "m", {"brief_approved": True})

    assert len(calls) == 2  # one automatic retry first
    assert "Slides not created yet: the Instagram post needs a fix" in view[3]
    assert "The carousel needs exactly 7 slides" in view[3] and "A headline is a step label" in view[3]
    assert "carousel-slide" not in view[3]  # no empty green slide boxes
    assert view[10]["visible"] is False  # no empty gallery
    assert view[17]["visible"] is True and view[18]["visible"] is True  # Fix / Accept next to the slides


def test_slides_render_as_soon_as_the_instagram_post_is_accepted(monkeypatch, tmp_path: Path):
    from tests.test_publish_hype_check import instagram_post

    brief_path, _ = _publish_setup(monkeypatch, tmp_path, [IG_FAIL_REPORT, IG_FAIL_REPORT],
                                   [instagram_post(), instagram_post()])
    failed = app.generate_posts("status: approved\n", str(brief_path), "instagram", "m")[-1]
    slides = [str(tmp_path / f"slide_0{i}.png") for i in range(1, 8)]
    monkeypatch.setattr(app, "load_rules", lambda kb, brief: None)
    monkeypatch.setattr(app, "render_post", lambda path, rules: slides)

    view = app.ui_post_accept(str(brief_path), failed, {"brief_approved": True})

    assert view[10] == {"__type__": "update", "value": slides, "visible": True}
    assert "carousel-slide" in view[3] and "Slides not created yet" not in view[3]
    assert view[17]["visible"] is False and view[18]["visible"] is False


def test_slides_render_as_soon_as_the_post_passes(monkeypatch, tmp_path: Path):
    from tests.test_publish_hype_check import instagram_post

    brief_path, _ = _publish_setup(monkeypatch, tmp_path, [IG_PASS_REPORT], [instagram_post()])
    monkeypatch.setattr(app, "run_hype_check_and_images", lambda *a, **k: (IG_PASS_REPORT, ["slide_01.png"]))

    view = app.ui_generate("status: approved\n", str(brief_path), "instagram", "m", {"brief_approved": True})

    assert view[10] == {"__type__": "update", "value": ["slide_01.png"], "visible": True}


def test_copyable_linkedin_text_has_no_cover_line(monkeypatch, tmp_path: Path):
    from tests.test_publish_hype_check import linkedin_post

    brief_path, _ = _publish_setup(monkeypatch, tmp_path, [PASS_REPORT], [linkedin_post(cover="She kept her day job")])

    result = app.generate_posts("status: approved\n", str(brief_path), "linkedin", "m")

    assert "Cover:" not in result[0] and "Cover:" not in result[2]
    assert "Cover: She kept her day job" in result[-1]["current"]["linkedin"]  # kept for the image and revisions


def test_stats_per_platform():
    from tests.test_publish_hype_check import instagram_post, linkedin_post

    stats = app.platform_stats({"linkedin": linkedin_post(), "instagram": instagram_post()})

    li_count = len(app.words(app.remove_disclaimer(app.split_cover(linkedin_post())[0], app.brand_disclaimer(
        app.load_approved_items(app.KB)))))
    assert f"**LinkedIn:** {li_count} words · OK" in stats
    assert "**Instagram:** 7 slides · caption 13 words" in stats  # hashtags not counted, like the hype check
    short = app.platform_stats({"linkedin": "Ana sold 400 templates.\n\nWhat would you try?"})
    assert "**LinkedIn:** Too short: 8 words, needs at least 120" in short
    assert "Instagram" not in short


def _run_with_publish(monkeypatch, tmp_path: Path, error: Exception) -> dict:
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")

    def broken_llm(*args, **kwargs):
        raise error

    monkeypatch.setattr(app, "publish_post", broken_llm)
    return app.run_action("post", "status: approved\n\n# Brief\n", str(brief_path), "linkedin", "m",
                          {"brief_approved": True, "post_ready": False})


def test_llm_failure_shows_a_plain_error_and_try_again_and_keeps_the_drafts(monkeypatch, tmp_path: Path):
    result = _run_with_publish(monkeypatch, tmp_path, ConnectionError("[Errno 61] Connection refused"))

    panel = result[app.error_box]
    text = re.sub(r"<[^>]+>", "", panel["value"])
    assert panel["visible"] is True
    assert "Something went wrong: could not reach the AI service — check your internet connection" in text
    assert "Traceback" not in panel["value"] and "Errno" not in panel["value"]
    assert result[app.try_again_button]["visible"] is True and result[app.last_action] == "post"
    # Nothing else is touched: the brief, the drafts and the progress stay as they were.
    assert set(result) == {app.error_box, app.try_again_button, app.last_action}


def test_missing_api_key_and_timeout_say_what_to_do():
    what, todo = app.friendly_error(ValueError("Missing OPENAI_API_KEY in environment or .env"))
    assert "API key" in what and "OPENAI_API_KEY" in todo and "restart" in todo
    what, todo = app.friendly_error(TimeoutError("timed out"))
    assert "took too long" in what and "Try again" in todo


def test_needs_a_fix_is_not_an_error(monkeypatch, tmp_path: Path):
    brief_path, _ = _publish_setup(monkeypatch, tmp_path, [FAIL_REPORT, FAIL_REPORT], ["Short v1", "Still short"])

    result = app.run_action("post", "status: approved\n", str(brief_path), "linkedin", "m", {"brief_approved": True})

    assert result[app.error_box]["visible"] is False and result[app.try_again_button]["visible"] is False
    assert result[app.post_fix_button]["visible"] is True  # the hype check result has its own buttons


def test_image_rendering_error_keeps_the_post_and_offers_try_again(monkeypatch, tmp_path: Path):
    from tests.test_publish_hype_check import linkedin_post

    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")
    monkeypatch.setattr(app, "publish_post", lambda *a, **k: linkedin_post())
    monkeypatch.setattr(app, "check_post", lambda *a, **k: [])
    monkeypatch.setattr(app, "load_rules", lambda kb, brief: None)
    monkeypatch.setattr(app, "render_report", lambda sections: "# Hype check: PASS\n")
    monkeypatch.setattr(app, "passed", lambda results: True)

    def broken_render(path, rules):
        raise OSError("font file missing")

    monkeypatch.setattr(app, "render_post", broken_render)

    result = app.run_action("post", "status: approved\n", str(brief_path), "linkedin", "m", {"brief_approved": True})

    assert result[app.linkedin_output].startswith("Ana sold")  # the post is shown, not lost
    assert "the images could not be drawn" in result[app.error_box]["value"]
    assert result[app.last_action] == "redraw" and result[app.try_again_button]["visible"] is True

    monkeypatch.setattr(app, "render_post", lambda path, rules: [str(tmp_path / "linkedin_cover.png")])
    again = app.try_again({app.last_action: "redraw", app.brief_path: str(brief_path),
                           app.generated_state: result[app.generated_state], app.progress: {"brief_approved": True}})
    assert again[app.error_box]["visible"] is False
    assert again[app.linkedin_image]["value"] == str(tmp_path / "linkedin_cover.png")


# ------------------------------------------------------------- button labels: an update, never a stringified tuple


def _is_button_update(value) -> bool:
    return isinstance(value, dict) and value.get("__type__") == "update" and "__type__" not in str(value.get("value", ""))


def test_every_button_handler_returns_exactly_one_value_per_output():
    """The bug: a 1-tuple (update,) for a single output is shown as the label "({'value': ...},)"."""
    checked = 0
    for block_fn in app.demo.fns.values():
        if block_fn.inputs or block_fn.fn is None:
            continue
        try:
            result = block_fn.fn()
        except Exception:
            continue  # handlers that need the page's state are covered by the other tests
        outputs = block_fn.outputs
        if len(outputs) == 1:
            assert not isinstance(result, (tuple, list)), (block_fn.name, result)
            if isinstance(outputs[0], app.gr.Button):
                assert _is_button_update(result), (block_fn.name, result)
        else:
            assert isinstance(result, (tuple, list)) and len(result) == len(outputs), (block_fn.name, result)
            assert all(_is_button_update(r) for r, o in zip(result, outputs) if isinstance(o, app.gr.Button))
        checked += 1
    assert checked >= 20  # busy + restore handlers of every action button, Try again, Export PDF


def test_button_states_one_and_several_buttons():
    single = app.button_states("Create draft brief", True)()
    assert single == {"__type__": "update", "value": "Create draft brief", "interactive": True}
    both = app.button_states("Writing the posts…", False, others=1)()
    assert isinstance(both, list) and len(both) == 2
    assert both[0]["value"] == "Writing the posts…" and both[1] == {"__type__": "update", "interactive": False}


def test_create_then_approve_button_labels_and_state(monkeypatch, tmp_path: Path):
    brief_text = ("status: draft\n\n# Brief: Etsy ads take time\n\n- **Key fact:** Up to 400 templates a month.\n"
                  "- **Source:** secondary/case_studies/ana_colak_fustin.md\n")
    monkeypatch.setattr(app, "create_brief", lambda *args, **kwargs: brief_text)  # the LLM is not called
    monkeypatch.setattr(app, "save_brief", lambda text, title: tmp_path / "brief.md")
    (tmp_path / "brief.md").write_text(brief_text, encoding="utf-8")

    created = app.run_action("brief", "Etsy ads", "Warm", "HR", "Trust", "linkedin", "trade_off_card", "m")
    assert created[app.brief] == brief_text and created[app.error_box]["visible"] is False
    after_create = app.approve_button_state(created[app.progress])
    assert after_create == {"__type__": "update", "value": "Approve brief", "interactive": True}
    assert app.button_states("Create draft brief", True)()["value"] == "Create draft brief"

    approved = app.run_action("approve", created[app.brief], created[app.brief_path], created[app.progress])
    assert approved[app.brief_status] == "✓ Brief approved"
    after_approve = app.approve_button_state(approved[app.progress])
    assert after_approve == {"__type__": "update", "value": "✓ Brief approved", "interactive": False}

    # Editing the brief again re-enables the button.
    assert app.brief_edited() == {"__type__": "update", "value": "Approve brief", "interactive": True}


def test_posts_are_written_with_publish_model(monkeypatch):
    """Like the CLI, the app writes posts with PUBLISH_MODEL (gpt-4o-mini alone fails length and slide titles)."""
    monkeypatch.setenv("PUBLISH_MODEL", "gpt-4o")
    assert app._post_generator("gpt-4o-mini").keywords["model"] == "gpt-4o"
    assert app._generator("gpt-4o-mini").keywords["model"] == "gpt-4o-mini"  # the brief keeps the Advanced model
    monkeypatch.setenv("PUBLISH_MODEL", "")
    assert app._post_generator("gpt-4o-mini").keywords["model"] == "gpt-4o-mini"


# ------------------------------------------------------------- FR-010 AI fact check in the app (like the CLI)

FACT_POST = "status: draft\nAna sold up to 400 templates a month.\n\nWhat would you simplify first?"


class _Rules:
    disclaimer = ""


def _ready_post(monkeypatch, tmp_path: Path, passes: bool = True) -> Path:
    """A post the (faked) hype check passes or fails; images are faked too."""
    post_path = tmp_path / "linkedin_v1_120000.md"
    post_path.write_text(FACT_POST, encoding="utf-8")
    monkeypatch.setattr(app, "load_rules", lambda kb, brief: _Rules())
    monkeypatch.setattr(app, "check_post", lambda text, platform, rules: [])
    monkeypatch.setattr(app, "passed", lambda results: passes)
    monkeypatch.setattr(app, "render_report", lambda items: (
        f"# Hype check: {'PASS' if passes else 'FAIL'}\n\n## linkedin_v1_120000.md — {'PASS' if passes else 'FAIL'}\n"))
    monkeypatch.setattr(app, "render_post", lambda path, rules: [str(tmp_path / "linkedin_cover.png")])
    return post_path


def test_ready_post_gets_the_fact_check_in_its_report_and_badge(monkeypatch, tmp_path: Path):
    post_path = _ready_post(monkeypatch, tmp_path)
    prompts = []

    def fake(prompt):
        prompts.append(prompt)
        return '[{"n": 1, "supported": true, "reason": "Sales: Up to 400 templates a month"}]'

    report, images = app.run_hype_check_and_images(FACT_POST, "", str(post_path), "linkedin", fact_generator=fake)

    assert len(prompts) == 1 and "Ana sold up to 400 templates a month." in prompts[0]
    assert "## Fact check (AI-assisted, needs human review)" in report
    assert "Fact check" in post_path.with_name("linkedin_v1_120000_hype_report.md").read_text(encoding="utf-8")
    assert images == [str(tmp_path / "linkedin_cover.png")]
    badges = app.hype_badges(report)
    assert "✓ PASS" in badges and "✓ Facts" in badges and "no unsupported claims" in badges


def test_flagged_sentence_shows_check_facts_with_the_sentence(monkeypatch, tmp_path: Path):
    post_path = _ready_post(monkeypatch, tmp_path)
    fake = lambda prompt: '[{"n": 1, "supported": false, "reason": "the case says products, not templates"}]'

    report, _ = app.run_hype_check_and_images(FACT_POST, "", str(post_path), "linkedin", fact_generator=fake)

    badges = app.hype_badges(report)
    assert "Check facts" in badges
    assert "Ana sold up to 400 templates a month." in badges and "products, not templates" in badges
    assert post_path.read_text(encoding="utf-8").startswith("status: ready")  # it only flags


def test_fact_check_error_keeps_the_post_ready_and_says_so(monkeypatch, tmp_path: Path):
    post_path = _ready_post(monkeypatch, tmp_path)

    def broken(prompt):
        raise TimeoutError("timed out")

    report, images = app.run_hype_check_and_images(FACT_POST, "", str(post_path), "linkedin", fact_generator=broken)

    assert post_path.read_text(encoding="utf-8").startswith("status: ready") and images
    assert f"{app.FACT_FAILED} TimeoutError: timed out" in report
    assert "Check facts" in app.hype_badges(report)


def test_failing_post_is_not_fact_checked(monkeypatch, tmp_path: Path):
    post_path = _ready_post(monkeypatch, tmp_path, passes=False)

    report, _ = app.run_hype_check_and_images(
        FACT_POST, "", str(post_path), "linkedin", fact_generator=lambda p: pytest.fail("no fact check"))

    assert "Fact check" not in report and "Facts" not in app.hype_badges(report)


def test_no_fact_generator_means_no_fact_check(monkeypatch, tmp_path: Path):
    post_path = _ready_post(monkeypatch, tmp_path)

    report, _ = app.run_hype_check_and_images(FACT_POST, "", str(post_path), "linkedin")

    assert "Fact check" not in report


def test_fact_check_uses_the_advanced_model_at_temperature_0_and_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("PUBLISH_MODEL", "gpt-4o")
    facts = app._fact_generator("gpt-4o-mini")
    assert facts.keywords == {"model": "gpt-4o-mini", "temperature": 0}  # not PUBLISH_MODEL, like the CLI
    assert app._fact_generator("", True).keywords["model"] == "gpt-4o-mini"
    assert app._fact_generator("gpt-4o-mini", False) is None


def test_generate_posts_passes_the_fact_check_switch(monkeypatch, tmp_path: Path):
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n\n# Brief\n", encoding="utf-8")
    seen = []
    monkeypatch.setattr(app, "publish_post", lambda *a, **k: "A draft")
    monkeypatch.setattr(app, "run_hype_check_and_images",
                        lambda *a, fact_generator=None, **k: (seen.append(fact_generator) or "# Hype check: PASS", []))

    app.generate_posts("status: approved\n", str(brief_path), "linkedin", "m")
    app.generate_posts("status: approved\n", str(brief_path), "linkedin", "m", fact_check=False)

    assert seen[0] is not None and seen[0].keywords["temperature"] == 0
    assert seen[1] is None


def test_accepted_post_is_fact_checked_too(monkeypatch, tmp_path: Path):
    post_path = _ready_post(monkeypatch, tmp_path)
    report_path = post_path.with_name("linkedin_v1_120000_hype_report.md")
    report_path.write_text(FAIL_REPORT, encoding="utf-8")
    brief_path = tmp_path / "brief.md"
    brief_path.write_text("status: approved\n", encoding="utf-8")
    state = {"current": {"linkedin": FACT_POST}, "paths": {"linkedin": str(post_path)},
             "history": {"linkedin": [FACT_POST]}, "reports": {"linkedin": FAIL_REPORT}, "pending": ["linkedin"]}
    monkeypatch.setattr(app, "generate_text",
                        lambda prompt, **k: '[{"n": 1, "supported": true, "reason": "in the case"}]')

    result = app.accept_anyway(str(brief_path), state, "gpt-4o-mini", True)

    saved = report_path.read_text(encoding="utf-8")
    assert app.ACCEPTED_NOTE in saved and "Fact check (AI-assisted" in saved
    assert "✓ Facts" in app.hype_badges(result[8])
