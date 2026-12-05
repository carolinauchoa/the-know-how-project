"""Acceptance tests for the FR-010 Gradio workflow.

These tests exercise the UI handlers without making LLM or image-rendering calls.
"""

from pathlib import Path

import pytest

import app
from src.content_pipeline import publish_post
from src.knowledge_base import KnowledgeBase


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
    assert result[11].startswith("### Draft comparison")
    assert "A first draft" in result[11]
    assert result[-1]["history"]["linkedin"] == ["A first draft", "A revised draft"]
