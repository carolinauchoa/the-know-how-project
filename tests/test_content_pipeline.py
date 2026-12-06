"""Tests for MONITOR + BRIEF (FR-006). No API calls: the LLM is a fake function.

Run: pytest tests   (or: python -m unittest discover tests)
"""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from src import content_pipeline as cp
from src import main as cli
from src.knowledge_base import KnowledgeBase

BRAND = """# Brand Guidelines

## How we write

- **Audience:** Professionals who want to turn experience into a small product.

## Banned words and phrases

- passive income
- easy money
"""

CASE_APPROVED = """---
status: approved
name: Ana
---

# Ana - resume templates

- **Sales:** Up to 400 templates a month.
- **Time to first sale:** about five weeks until first client, while working a full‑time job.
- **Hours spent:** not stated
- **What was difficult or did not work:**
  - She had to learn SEO.
  - Competition on Etsy is fierce.
- **Still has her day job:** Yes.
"""

CASE_DRAFT = """---
status: draft
name: Bob
---

# Bob - secret case

- **Sales:** 9999 courses.
"""


def make_kb(root: Path) -> KnowledgeBase:
    """A tiny KB: brand guidelines, one approved case and one draft case."""
    (root / "primary").mkdir(parents=True)
    (root / "secondary" / "case_studies").mkdir(parents=True)
    (root / "primary" / "brand_guidelines.md").write_text(BRAND, encoding="utf-8")
    (root / "secondary" / "case_studies" / "ana.md").write_text(CASE_APPROVED, encoding="utf-8")
    (root / "secondary" / "case_studies" / "bob.md").write_text(CASE_DRAFT, encoding="utf-8")
    return KnowledgeBase(root)


def fake_llm(payload: list[dict]):
    """A stand-in for generate_text that records prompts and returns fixed JSON."""
    calls: list[str] = []

    def generate(prompt: str) -> str:
        calls.append(prompt)
        return "```json\n" + json.dumps(payload) + "\n```"

    generate.calls = calls  # type: ignore[attr-defined]
    return generate


class TempDirTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.kb = make_kb(self.tmp / "kb")

    def tearDown(self) -> None:
        self._tmp.cleanup()


class SlugAndFolderTests(unittest.TestCase):
    def test_slug(self) -> None:
        self.assertEqual(cp.slugify("Etsy Ads: 116% ROI, after a year!"), "etsy-ads-116-roi-after-a-year")

    def test_brief_folder_name(self) -> None:
        folder = cp.brief_dir("Why Etsy ads take time", date(2026, 12, 4), root=Path("outputs"))
        self.assertEqual(folder, Path("outputs/2026-12-04_why-etsy-ads-take-time"))


class MonitorTests(TempDirTest):
    ANA = "secondary/case_studies/ana.md"

    def test_prompt_contains_approved_case_text(self) -> None:
        llm = fake_llm([])
        cp.suggest_topics(self.kb, llm)
        prompt = llm.calls[0]
        self.assertEqual(len(llm.calls), 1)  # one LLM call
        self.assertIn(f"=== FILE: {self.ANA} ===", prompt)
        self.assertIn("Up to 400 templates a month.", prompt)
        self.assertIn("Competition on Etsy is fierce.", prompt)
        self.assertNotIn("9999 courses", prompt)  # draft case never reaches the LLM
        self.assertNotIn("bob.md", prompt)

    def test_expected_format_keeps_fact_and_source(self) -> None:
        llm = fake_llm([
            {"title": "Ads took time", "angle": "Ana sold up to 400 templates a month, but had to learn SEO.",
             "key_fact": "Up to 400 templates a month.", "file": self.ANA, "template": "bias_breakdown"},
            {"title": "Crowded shop", "angle": "Ana faced fierce competition on Etsy.",
             "key_fact": "Competition on Etsy is fierce.", "file": self.ANA, "template": "trade_off_card"},
            {"title": "Learning", "angle": "Ana had to learn SEO.",
             "key_fact": "She had to learn SEO", "file": self.ANA, "template": "nope"},
            {"title": "Extra", "angle": "x", "key_fact": "She had to learn SEO.", "file": self.ANA},
        ])
        topics = cp.suggest_topics(self.kb, llm)
        self.assertEqual(len(topics), 3)
        self.assertEqual(topics[0]["key_fact"], "Up to 400 templates a month.")
        self.assertEqual(topics[0]["source"], self.ANA)
        self.assertEqual(topics[0]["angle"], "Ana sold up to 400 templates a month, but had to learn SEO.")
        self.assertEqual(topics[0]["template"], "bias_breakdown")
        self.assertEqual(topics[1]["key_fact"], "Competition on Etsy is fierce.")
        self.assertEqual(topics[2]["source"], self.ANA)
        self.assertEqual(topics[2]["template"], "claim_vs_reality")  # invalid -> default

    def test_citation_instead_of_path_still_finds_file(self) -> None:
        """Regression: the LLM returned the case's own 'Source:' citation, not the file path."""
        items = cp.load_approved_items(self.kb)
        topic = cp.clean_topic({"title": "T", "angle": "a", "key_fact": "Up to 400 templates a month.",
                                "source": "Side Hustle School, episode 1858 - https://example.com/1858/"}, items)
        self.assertEqual(topic["source"], self.ANA)
        self.assertEqual(topic["key_fact"], "Up to 400 templates a month.")

    def test_invented_fact_becomes_not_stated(self) -> None:
        items = cp.load_approved_items(self.kb)
        topic = cp.clean_topic({"title": "T", "key_fact": "She sold 5000 templates", "file": self.ANA}, items)
        self.assertEqual(topic["key_fact"], "not stated")
        self.assertEqual(topic["source"], "not stated")

    def test_draft_case_fact_becomes_not_stated(self) -> None:
        items = cp.load_approved_items(self.kb)
        topic = cp.clean_topic({"title": "T", "key_fact": "9999 courses.", "file": "bob.md"}, items)
        self.assertEqual(topic["source"], "not stated")
        self.assertEqual(topic["key_fact"], "not stated")

    def test_brand_guidelines_are_not_a_fact_source(self) -> None:
        items = cp.load_approved_items(self.kb)
        topic = cp.clean_topic({"title": "T", "key_fact": "easy money",
                                "file": "primary/brand_guidelines.md"}, items)
        self.assertEqual(topic["key_fact"], "not stated")

    def test_angle_with_invented_number_is_dropped(self) -> None:
        items = cp.load_approved_items(self.kb)
        topic = cp.clean_topic({"title": "T", "key_fact": "Up to 400 templates a month.", "file": self.ANA,
                                "angle": "Ana sold 400 a month; most people quit before month 3."}, items)
        self.assertEqual(topic["key_fact"], "Up to 400 templates a month.")
        self.assertEqual(topic["angle"], "not stated")

    FIRST_SALE = "Time to first sale: about five weeks until first client, while working a full\u2011time job."

    def test_plain_hyphen_and_quotes_still_match(self) -> None:
        """Regression: the case file has "full\u2011time" (U+2011); the LLM typed "full-time"."""
        items = cp.load_approved_items(self.kb)
        topic = cp.clean_topic({"title": "T", "file": self.ANA,
                                "key_fact": "'while working a full-time job'"}, items)
        self.assertEqual(topic["source"], self.ANA)
        self.assertNotEqual(topic["key_fact"], "not stated")

    def test_reworded_fact_uses_the_source_line(self) -> None:
        """Regression: "Key fact: not stated" in the brief when the LLM reworded the fact."""
        items = cp.load_approved_items(self.kb)
        topic = cp.clean_topic({"title": "First client in five weeks", "file": self.ANA, "angle": "a",
                                "key_fact": "Ana found her first client after about five weeks"}, items)
        self.assertEqual(topic["source"], self.ANA)
        self.assertEqual(topic["key_fact"], self.FIRST_SALE)  # the file's words, not the LLM's

    def test_reworded_fact_with_other_number_is_not_matched(self) -> None:
        items = cp.load_approved_items(self.kb)
        for fact in ("Ana found her first client after 3 weeks", "Ana sold 500 templates a month",
                     "Ana enjoyed cooking pasta"):
            topic = cp.clean_topic({"title": "T", "file": self.ANA, "key_fact": fact}, items)
            self.assertEqual(topic["key_fact"], "not stated", fact)

    def test_source_lines_skip_front_matter_and_not_stated(self) -> None:
        lines = cp.source_lines(CASE_APPROVED)
        self.assertIn("Sales: Up to 400 templates a month.", lines)
        self.assertIn("Competition on Etsy is fierce.", lines)
        self.assertFalse(any("not stated" in line or "approved" in line for line in lines))

    def test_bad_llm_answer_gives_no_topics(self) -> None:
        self.assertEqual(cp.suggest_topics(self.kb, lambda _p: "sorry, no JSON"), [])


class BriefTests(TempDirTest):
    def _brief(self) -> str:
        llm = fake_llm([{"angle": "Ads took time.", "key_fact": "Up to 400 templates a month.",
                         "source": "secondary/case_studies/ana.md"}])
        return cp.create_brief("Etsy ads take time", self.kb, "claim_vs_reality", "both", llm)

    def test_brief_contents(self) -> None:
        brief = self._brief()
        self.assertTrue(brief.startswith("status: draft"))
        for expected in ("Professionals who want", "Ads took time.", "Up to 400 templates a month.",
                         "secondary/case_studies/ana.md", "claim_vs_reality", "**Platform:** both",
                         "She had to learn SEO.", "- passive income"):
            self.assertIn(expected, brief)

    def test_missing_fact_is_not_stated(self) -> None:
        brief = cp.create_brief("Unrelated", self.kb, "trade_off_card", "linkedin", lambda _p: "[]")
        self.assertIn("**Key fact:** not stated", brief)
        self.assertIn("**Source:** not stated", brief)

    def test_invalid_platform_or_template(self) -> None:
        with self.assertRaises(ValueError):
            cp.create_brief("x", self.kb, "trade_off_card", "tiktok", lambda _p: "[]")
        with self.assertRaises(ValueError):
            cp.create_brief("x", self.kb, "poster", "both", lambda _p: "[]")

    def test_brief_file_saved(self) -> None:
        path = cp.save_brief(self._brief(), "Etsy ads take time", date(2026, 12, 4), root=self.tmp / "out")
        self.assertEqual(path, self.tmp / "out" / "2026-12-04_etsy-ads-take-time" / "brief.md")
        self.assertTrue(path.read_text(encoding="utf-8").startswith("status: draft"))


class ApprovalTests(TempDirTest):
    def test_approve_marks_status_at_top(self) -> None:
        path = cp.save_output("status: draft\n\n# Brief\n", self.tmp / "brief.md")
        self.assertFalse(cp.brief_is_approved(path))
        cp.approve_brief(path)
        self.assertEqual(path.read_text(encoding="utf-8"), "status: approved\n\n# Brief\n")
        self.assertTrue(cp.brief_is_approved(path))

    def test_approve_adds_status_if_missing(self) -> None:
        path = cp.save_output("# Edited brief\n", self.tmp / "brief.md")
        cp.approve_brief(path)
        self.assertTrue(path.read_text(encoding="utf-8").startswith("status: approved\n"))

    def test_approved_line_lower_down_does_not_count(self) -> None:
        path = cp.save_output("status: draft\n\nstatus: approved\n", self.tmp / "brief.md")
        self.assertFalse(cp.brief_is_approved(path))


class CliTests(TempDirTest):
    def test_parse_selection(self) -> None:
        self.assertEqual(cli.parse_selection("1,3", 3), [0, 2])
        self.assertEqual(cli.parse_selection("3 3 9 x 1", 3), [2, 0])
        self.assertEqual(cli.parse_selection("", 3), [])

    def test_review_approve_and_quit(self) -> None:
        llm = fake_llm([{"angle": "a", "key_fact": "not stated", "source": "x"}])
        with mock.patch.object(cp, "OUTPUT_ROOT", self.tmp / "out"), \
             mock.patch("builtins.input", side_effect=["a"]), mock.patch("builtins.print"):
            self.assertTrue(cli.review_brief("My topic", self.kb, "trade_off_card", "both", llm))
        saved = next((self.tmp / "out").glob("*_my-topic/brief.md"))
        self.assertTrue(cp.brief_is_approved(saved))

        with mock.patch.object(cp, "OUTPUT_ROOT", self.tmp / "out2"), \
             mock.patch("builtins.input", side_effect=["r", "q"]), mock.patch("builtins.print"):
            self.assertFalse(cli.review_brief("My topic", self.kb, "trade_off_card", "both", llm))
        self.assertEqual(len(llm.calls), 3)  # first brief + regenerate + second run's brief
        saved = next((self.tmp / "out2").glob("*_my-topic/brief.md"))
        self.assertFalse(cp.brief_is_approved(saved))

    def test_help_runs(self) -> None:
        with self.assertRaises(SystemExit), mock.patch("sys.stdout"):
            cli.main(["--help"])


if __name__ == "__main__":
    unittest.main()


def test_past_posts_are_style_only_never_a_fact_source():
    items = cp.load_approved_items(KnowledgeBase())
    past = [item for item in items if item["path"].startswith("primary/past_content/")]
    assert past and not any(cp.is_fact_source(item) for item in past)
    # The case's own wording resolves to the case study, never to a past post that repeats it.
    assert cp.find_item_with_fact(items, "over 6,000 products sold")["path"].startswith("secondary/")
    # A past post's rewording ("sold over 6,000 products") used to resolve to that past post; now to nothing.
    assert cp.find_item_with_fact(items, "sold over 6,000 products") is None
