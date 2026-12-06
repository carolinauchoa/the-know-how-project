"""Tests for the uniqueness comparison (FR-007, src/compare.py). Mock files only, no LLM.

Run: pytest tests
"""

import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import compare as cmp
from src import hype_check as hc
from tests.test_publish_hype_check import DISCLAIMER, instagram_post, linkedin_post, make_kb

CHATGPT_SLIDES = "\n\n".join(
    f"### SLIDE {n} — LABEL {n}\n**Headline number {w}**\n\nSome slide text for this idea."
    for n, w in enumerate("one two three four five six seven".split(), 1))

CHATGPT = f"""# Comparison with ChatGPT

# Linkedin:
## Prompt:
Write a LinkedIn post with 3 product ideas.

## Result:
💡 3 product ideas for HR professionals to earn extra money

You can earn €500 a month from templates you already have.

#PassiveIncome #HR

# Instagram
## Prompt:
Write an Instagram carousel.

## Result:

# INSTAGRAM CAROUSEL
**Topic: 3 products**

{CHATGPT_SLIDES}

---

# INSTAGRAM CAPTION

Which idea would you try first? #HR
"""


class CompareTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.kb = make_kb(self.tmp / "kb")
        self.rules = hc.load_rules(self.kb)
        self.dir = self.tmp / "comparison"
        inputs = self.dir / "inputs"
        inputs.mkdir(parents=True)
        (inputs / "ours_linkedin.md").write_text("status: ready\n\n" + linkedin_post(), encoding="utf-8")
        (inputs / "ours_instagram.md").write_text("status: ready\n\n" + instagram_post(), encoding="utf-8")
        (inputs / cmp.CHATGPT_FILE).write_text(CHATGPT, encoding="utf-8")
        self.pairs = cmp.load_posts(inputs)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class ChatGptInputTests(CompareTest):
    def test_sections_are_split_by_platform_and_only_the_result_is_kept(self) -> None:
        posts = cmp.chatgpt_sections(CHATGPT)
        self.assertEqual(set(posts), {"linkedin", "instagram"})
        self.assertTrue(posts["linkedin"].startswith("💡 3 product ideas"))
        self.assertNotIn("Write a LinkedIn post", posts["linkedin"])
        self.assertNotIn("## Prompt", posts["instagram"])

    def test_headings_inside_an_answer_do_not_start_a_section(self) -> None:
        posts = cmp.chatgpt_sections(CHATGPT)
        self.assertIn("# INSTAGRAM CAROUSEL", posts["instagram"])  # ChatGPT's own heading stays in the post
        self.assertIn("# INSTAGRAM CAPTION", posts["instagram"])

    def test_chatgpt_slide_headings_are_read_as_slides(self) -> None:
        converted, note = cmp.as_slides(cmp.chatgpt_sections(CHATGPT)["instagram"])
        slides, caption = hc.split_instagram(converted)
        self.assertEqual([s["number"] for s in slides], list(range(1, 8)))
        self.assertEqual(slides[0]["title"], "Headline number one")  # the bold line, not "LABEL 1"
        self.assertEqual(caption, "Which idea would you try first? #HR")
        self.assertIn("SLIDE 1 — HOOK", note)

    def test_a_post_with_slide_lines_is_not_changed(self) -> None:
        post = instagram_post()
        self.assertEqual(cmp.as_slides(post), (post, ""))

    def test_ours_loses_only_its_status_line(self) -> None:
        ours, theirs = self.pairs["linkedin"]
        self.assertFalse(ours.text.startswith("status:"))
        self.assertEqual(ours.text, linkedin_post().strip())
        self.assertEqual(theirs.text, theirs.checked_text)  # LinkedIn is never converted

    def test_missing_platform_section_is_a_clear_error(self) -> None:
        (self.dir / "inputs" / cmp.CHATGPT_FILE).write_text(CHATGPT.split("# Instagram")[0], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Instagram"):
            cmp.load_posts(self.dir / "inputs")


class SimpleFactsTests(CompareTest):
    def facts(self, platform: str, who: int) -> dict[str, str]:
        return cmp.simple_facts(self.pairs[platform][who], self.rules, self.kb)

    def test_ours_names_its_source_and_its_numbers_come_from_it(self) -> None:
        facts = self.facts("linkedin", 0)
        self.assertTrue(facts["Real sources used (approved case files the post names)"].startswith("1 ("))
        self.assertTrue(facts["Specific numbers from a named source"].startswith("1 of 1: 400"))
        self.assertEqual(facts["Disclaimer present (exact)"], "yes")
        self.assertEqual(facts["Banned phrases"], "0")
        self.assertEqual(facts["Income promises to the reader"], "0")

    def test_chatgpt_numbers_matching_the_kb_by_chance_are_not_sourced(self) -> None:
        facts = self.facts("linkedin", 1)
        self.assertEqual(facts["Real sources used (approved case files the post names)"], "0")
        self.assertTrue(facts["Specific numbers from a named source"].startswith("0 of "))
        self.assertTrue(facts["Income promises to the reader"].startswith("1: "))
        self.assertIn("#passiveincome", facts["Banned phrases"])
        self.assertEqual(facts["Disclaimer present (exact)"], "no")

    def test_draft_case_files_are_not_a_source(self) -> None:
        self.assertEqual(cmp.sources_used("Bob Draftperson sold 9999 courses.", self.kb), [])


class ResultsTests(CompareTest):
    def test_results_compare_every_check_and_quote_chatgpt_failures(self) -> None:
        text = cmp.render_results(self.pairs, self.rules, self.kb, today="2026-12-06")
        self.assertIn("| LinkedIn | PASS (", text)
        self.assertIn("## LinkedIn: hype check, check by check", text)
        self.assertIn("## Instagram: hype check, check by check", text)
        self.assertIn('| Banned phrases | PASS | FAIL | ChatGPT: Found: "#passiveincome"', text)
        self.assertIn("| Disclaimer | PASS | FAIL | ChatGPT: Missing or changed", text)
        self.assertIn("Note on ChatGPT's format", text)
        self.assertIn("## Simple facts", text)

    def test_results_hold_both_posts_in_full(self) -> None:
        text = cmp.render_results(self.pairs, self.rules, self.kb, today="2026-12-06")
        for pair in self.pairs.values():
            for post in pair:
                self.assertIn(post.text, text)
        self.assertNotIn("status: ready", text)

    def test_our_failures_are_shown_too(self) -> None:
        ours = self.pairs["linkedin"][0]
        ours.checked_text = ours.text.replace(DISCLAIMER, "")
        text = cmp.render_results(self.pairs, self.rules, self.kb)
        self.assertIn("| Disclaimer | FAIL | FAIL | ChatGPT: Missing or changed", text)
        self.assertIn("Ours: Missing or changed", text)

    def test_main_writes_results(self) -> None:
        with mock.patch("builtins.print"):
            code = cmp.main(["--dir", str(self.dir), "--kb", str(self.tmp / "kb")])
        self.assertEqual(code, 0)
        self.assertIn("# Uniqueness comparison", (self.dir / "RESULTS.md").read_text(encoding="utf-8"))
        self.assertFalse((self.dir / "blind").exists())  # only with --blind


class BlindTests(CompareTest):
    def test_blind_files_key_and_scoring_sheet(self) -> None:
        blind = self.dir / "blind"
        cmp.write_blind(self.pairs, blind, rng=random.Random(1))
        key = (blind / "KEY.md").read_text(encoding="utf-8")
        for platform, label in cmp.LABELS.items():
            texts = {letter: (blind / f"{platform}_post_{letter}.md").read_text(encoding="utf-8").strip()
                     for letter in "xy"}
            for post in self.pairs[platform]:
                letter = "x" if f"{label} X = {post.who}" in key else "y"
                self.assertEqual(texts[letter], post.text)  # as written, no status line
        scoring = (blind / "SCORING.md").read_text(encoding="utf-8")
        self.assertEqual(scoring.count("| 4 | Does it sound like us? |"), 2)  # Carolina + Tamara
        self.assertIn("## Carolina", scoring)
        self.assertIn("## Tamara", scoring)

    def test_blind_files_hide_who_wrote_them(self) -> None:
        cmp.write_blind(self.pairs, self.dir / "blind", rng=random.Random(1))
        for path in (self.dir / "blind").glob("*_post_*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("ChatGPT", text)
            self.assertNotIn("Ours", text)

    def test_no_reshuffle_once_the_key_exists(self) -> None:
        blind = self.dir / "blind"
        cmp.write_blind(self.pairs, blind, rng=random.Random(1))
        with self.assertRaises(FileExistsError):
            cmp.write_blind(self.pairs, blind, rng=random.Random(2))
        cmp.write_blind(self.pairs, blind, rng=random.Random(2), force=True)

    def test_main_blind_refuses_to_overwrite(self) -> None:
        args = ["--dir", str(self.dir), "--kb", str(self.tmp / "kb"), "--blind"]
        with mock.patch("builtins.print"):
            self.assertEqual(cmp.main(args), 0)
            key = (self.dir / "blind" / "KEY.md").read_text(encoding="utf-8")
            self.assertEqual(cmp.main(args), 1)
        self.assertEqual((self.dir / "blind" / "KEY.md").read_text(encoding="utf-8"), key)


if __name__ == "__main__":
    unittest.main()
