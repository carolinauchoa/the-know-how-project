"""Tests for PUBLISH + HYPE CHECK (FR-006). No API calls: the LLM is a fake function.

Run: pytest tests
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import content_pipeline as cp
from src import hype_check as hc
from src import main as cli
from src.knowledge_base import KnowledgeBase
from src.prompt_templates import ANTI_SLOP_PHRASES

DISCLAIMER = (
    "This is educational content, not financial advice. "
    "Results vary, and you are responsible for deciding what is right for you."
)

BRAND = f"""# Brand Guidelines

## How we write

- **Audience:** Professionals who want to turn experience into a small product.

## Banned words and phrases

- passive income
- zebra money
- six-figure

## Our disclaimer

> {DISCLAIMER}
"""

CASE_APPROVED = """---
status: approved
name: Ana Colak Fustin
---

# Ana - resume templates

- **Sales:** Up to 400 templates a month.
- **Money earned:** about $2,500 a month, 116% return on ads.
- **What was difficult or did not work:**
  - She had to learn SEO.
"""

CASE_DRAFT = """---
status: draft
name: Bob Draftperson
---

- **Sales:** 9999 courses.
"""

BRIEF = """status: approved

# Brief: Etsy ads take time

- **Key fact:** Up to 400 templates a month.
- **Source:** secondary/case_studies/ana.md
- **Template:** trade_off_card
- **Platform:** both
- **Note:** first sale after 14 months.
"""

# ------------------------------------------------------------------ sample posts

BODY_PARAGRAPHS = [
    "She had to learn SEO before the first sales came in. The work took many evenings after her day job.",
    "We like this story because it shows the slow part. Nothing about it happened quickly or without effort.",
    "1. Start with one template that solves a problem you already know well from work.",
    "2. Share it with a few colleagues first and ask what is missing or confusing.",
    "3. Write down how many hours each version takes, so the trade-off stays honest.",
    "Her shop grew slowly, and competition on Etsy was fierce. Some months were quiet, and that is normal.",
    "We think the useful lesson is patience with a small, clear product. Testing early saves time later.",
]
QUESTION = "What is one small template from your job that you could test first?"


def linkedin_post(hook: str = "Ana sold up to 400 templates a month on Etsy.", paragraphs=None,
                  question: str = QUESTION, disclaimer: str = DISCLAIMER, tags: str = "#HR #Templates") -> str:
    parts = [hook, *(BODY_PARAGRAPHS if paragraphs is None else paragraphs), question + "\n" + disclaimer]
    return "\n\n".join(parts) + (f"\n{tags}" if tags else "") + "\n"


def instagram_post(slides: list[tuple[str, str, str]] | None = None, caption: str | None = None) -> str:
    if slides is None:
        slides = [("Up to 400 a month", "Ana sold up to 400 templates a month on Etsy.", "A desk with notes")]
        slides += [(f"Lesson number {w}", "She had to learn SEO, and it took many evenings.", "Anonymous hands typing")
                   for w in ("two", "three", "four", "five", "six")]
        slides += [("One small next step", "Test one small template first. " + DISCLAIMER, "A simple product mock-up")]
    blocks = [f"Slide {i}: {title}\n{text}\nVisual: {visual}" for i, (title, text, visual) in enumerate(slides, 1)]
    caption = caption if caption is not None else (
        "Ana's shop grew slowly. Which template from your job could you test first? #HR #Templates")
    return "\n\n".join(blocks) + f"\n\nCaption: {caption}\n"


def make_kb(root: Path) -> KnowledgeBase:
    (root / "primary").mkdir(parents=True)
    (root / "secondary" / "case_studies").mkdir(parents=True)
    (root / "primary" / "brand_guidelines.md").write_text(BRAND, encoding="utf-8")
    (root / "secondary" / "case_studies" / "ana.md").write_text(CASE_APPROVED, encoding="utf-8")
    (root / "secondary" / "case_studies" / "bob.md").write_text(CASE_DRAFT, encoding="utf-8")
    return KnowledgeBase(root)


class HypeTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.kb = make_kb(self.tmp / "kb")
        self.rules = hc.load_rules(self.kb, BRIEF)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def result(self, text: str, platform: str, check: str) -> hc.CheckResult:
        results = hc.check_post(text, platform, self.rules)
        return next(r for r in results if r.check.startswith(check))

    def assertCheck(self, text: str, platform: str, check: str, expected: bool) -> hc.CheckResult:
        result = self.result(text, platform, check)
        self.assertEqual(result.passed, expected, f"{check}: {result.details}")
        return result


class RulesFromKbTests(HypeTest):
    def test_banned_phrases_read_from_brand_guidelines(self) -> None:
        self.assertIn("zebra money", self.rules.banned)  # only exists in this test's brand file
        for phrase in ANTI_SLOP_PHRASES:
            self.assertIn(phrase, self.rules.banned)

    def test_changing_brand_file_changes_the_rules(self) -> None:
        (self.tmp / "kb" / "primary" / "brand_guidelines.md").write_text(
            BRAND.replace("- zebra money", "- purple lottery"), encoding="utf-8")
        rules = hc.load_rules(self.kb)
        self.assertIn("purple lottery", rules.banned)
        self.assertNotIn("zebra money", rules.banned)

    def test_disclaimer_read_from_brand_guidelines(self) -> None:
        self.assertEqual(self.rules.disclaimer, DISCLAIMER)

    def test_people_from_case_studies(self) -> None:
        for name in ("Ana Colak Fustin", "Ana", "Fustin", "Bob Draftperson"):
            self.assertIn(name, self.rules.people)


class ValidPostTests(HypeTest):
    def test_valid_linkedin_passes(self) -> None:
        results = hc.check_post(linkedin_post(), "linkedin", self.rules)
        self.assertTrue(hc.passed(results), hc.fix_instructions(results))

    def test_valid_instagram_passes(self) -> None:
        results = hc.check_post(instagram_post(), "instagram", self.rules)
        self.assertTrue(hc.passed(results), hc.fix_instructions(results))

    def test_status_line_is_ignored(self) -> None:
        self.assertTrue(hc.passed(hc.check_post("status: ready\n\n" + linkedin_post(), "linkedin", self.rules)))


class BannedAndDisclaimerTests(HypeTest):
    def test_banned_phrase_case_insensitive(self) -> None:
        self.assertCheck(linkedin_post(), "linkedin", "Banned phrases", True)
        post = linkedin_post(hook="Ana found Zebra Money with 400 templates a month.")
        result = self.assertCheck(post, "linkedin", "Banned phrases", False)
        self.assertIn("Zebra Money", result.details)

    def test_anti_slop_phrase_and_variants(self) -> None:
        self.assertCheck(linkedin_post(hook="This GAME-CHANGER sold 400 templates a month."),
                         "linkedin", "Banned phrases", False)
        self.assertCheck(linkedin_post(hook="Ana did not earn six figures from 400 templates."),
                         "linkedin", "Banned phrases", False)

    def test_banned_phrase_inside_hashtag(self) -> None:
        result = self.assertCheck(linkedin_post(tags="#HR #ZebraMoney"), "linkedin", "Banned phrases", False)
        self.assertIn("#zebramoney", result.details)
        self.assertCheck(linkedin_post(tags="#HR #Money"), "linkedin", "Banned phrases", True)

    def test_disclaimer(self) -> None:
        self.assertCheck(linkedin_post(), "linkedin", "Disclaimer", True)
        changed = DISCLAIMER.replace("Results vary", "Results may vary")
        self.assertCheck(linkedin_post(disclaimer=changed), "linkedin", "Disclaimer", False)


class LinkedinFormatTests(HypeTest):
    def test_hook_number(self) -> None:
        self.assertCheck(linkedin_post(), "linkedin", "Hook line has a number", True)
        self.assertCheck(linkedin_post(hook="Ana sold many templates on Etsy."), "linkedin",
                         "Hook line has a number", False)

    def test_word_count(self) -> None:
        self.assertCheck(linkedin_post(), "linkedin", "Word count", True)
        result = self.assertCheck(linkedin_post(paragraphs=BODY_PARAGRAPHS[:2]), "linkedin", "Word count", False)
        self.assertIn("add at least", result.details)
        self.assertCheck(linkedin_post(paragraphs=BODY_PARAGRAPHS * 3), "linkedin", "Word count", False)

    def test_short_paragraphs(self) -> None:
        self.assertCheck(linkedin_post(), "linkedin", "Short paragraphs", True)
        long = " ".join(BODY_PARAGRAPHS[0:2])  # 4 sentences
        self.assertCheck(linkedin_post(paragraphs=[long, *BODY_PARAGRAPHS[2:]]), "linkedin",
                         "Short paragraphs", False)

    def test_hashtags(self) -> None:
        self.assertCheck(linkedin_post(tags="#a #b #c"), "linkedin", "Hashtags", True)
        self.assertCheck(linkedin_post(tags="#a #b #c #d"), "linkedin", "Hashtags", False)

    def test_ends_with_question_and_disclaimer(self) -> None:
        self.assertCheck(linkedin_post(), "linkedin", "Ends with question", True)
        self.assertCheck(linkedin_post(question="Test one template first."), "linkedin",
                         "Ends with question", False)
        moved = linkedin_post().replace(DISCLAIMER, "") .rstrip() + "\n"
        moved = DISCLAIMER + "\n\n" + moved
        self.assertCheck(moved, "linkedin", "Ends with question", False)


class InstagramFormatTests(HypeTest):
    def slides(self) -> list[tuple[str, str, str]]:
        slides, _ = hc.split_instagram(instagram_post())
        return [(s["title"], s["body"], s["visual"]) for s in slides]

    def test_slide_count(self) -> None:
        self.assertCheck(instagram_post(), "instagram", "Exactly 7 slides", True)
        self.assertCheck(instagram_post(self.slides()[1:]), "instagram", "Exactly 7 slides", False)

    def test_no_slides_fails_every_slide_check(self) -> None:
        text = "## A post\n\nSome text without slides.\n"
        for check in ("Exactly 7 slides", "Slide titles", "Slide text", "Every slide has a Visual"):
            self.assertCheck(text, "instagram", check, False)

    def test_slide_title_length(self) -> None:
        slides = self.slides()
        slides[2] = ("This title has far too many words", *slides[2][1:])
        result = self.assertCheck(instagram_post(slides), "instagram", "Slide titles", False)
        self.assertIn("This title has far too many words", result.details)

    def test_slide_text_length(self) -> None:
        slides = self.slides()
        slides[3] = (slides[3][0], "word " * 26, slides[3][2])
        self.assertCheck(instagram_post(slides), "instagram", "Slide text", False)

    def test_every_slide_has_visual(self) -> None:
        text = instagram_post().replace("Visual: Anonymous hands typing", "", 1)
        self.assertCheck(text, "instagram", "Every slide has a Visual", False)

    def test_disclaimer_on_slide_7(self) -> None:
        self.assertCheck(instagram_post(), "instagram", "Disclaimer", True)
        slides = self.slides()
        slides[6] = (slides[6][0], "Test one small template first.", slides[6][2])
        slides[5] = (slides[5][0], DISCLAIMER, slides[5][2])  # on the wrong slide
        self.assertCheck(instagram_post(slides), "instagram", "Disclaimer", False)

    def test_caption_rules(self) -> None:
        self.assertCheck(instagram_post(caption=" ".join(["word"] * 81) + "?"), "instagram", "Caption length", False)
        self.assertCheck(instagram_post(caption="Is it slow? Is it worth it?"), "instagram",
                         "Caption has exactly one question", False)
        self.assertCheck(instagram_post(caption="Worth it? #a #b #c #d #e #f"), "instagram",
                         "Caption hashtags", False)
        self.assertCheck(instagram_post(caption="Worth it? #a #b #c #d #e"), "instagram",
                         "Caption hashtags", True)


class NumberTests(HypeTest):
    def check(self, sentence: str) -> hc.CheckResult:
        return hc.check_numbers(sentence, self.rules)

    def test_numbers_in_kb_or_brief_pass(self) -> None:
        self.assertTrue(self.check("Up to 400 templates, $2,500 a month and a 116% return.").passed)
        self.assertTrue(self.check("The first sale came after 14 months.").passed)  # number from the brief

    def test_numbers_not_in_kb_are_flagged(self) -> None:
        for sentence in ("She sold 5,000 templates.", "Ads returned 300%.", "She earned $9,000.",
                         "Each template cost €12."):
            result = self.check(sentence)
            self.assertFalse(result.passed, sentence)
            self.assertIn(sentence.rstrip("."), result.details)

    def test_spelled_out_kb_number_grounds_digits(self) -> None:
        self.assertFalse(self.check("She sold 400 templates in 2 years.").passed)  # "two" not in KB yet
        (self.tmp / "kb" / "secondary" / "case_studies" / "ana.md").write_text(
            CASE_APPROVED + "- **Family:** two young daughters\n", encoding="utf-8")
        rules = hc.load_rules(self.kb)
        self.assertTrue(hc.check_numbers("Ana has 2 young daughters.", rules).passed)

    def test_draft_case_numbers_are_not_grounded(self) -> None:
        self.assertFalse(self.check("Bob sold 9999 courses.").passed)

    def test_estimate_next_to_number_is_allowed(self) -> None:
        result = self.check("Each template takes 3 hours (estimate) to make, about $40 (estimate).")
        self.assertTrue(result.passed, result.details)
        self.assertIn("(estimate)", result.details)

    def test_estimate_far_away_does_not_count(self) -> None:
        result = self.check("She sold 5,000 templates in a year and had many quiet months before that (estimate).")
        self.assertFalse(result.passed)

    def test_list_markers_and_slide_labels_are_not_numbers(self) -> None:
        self.assertTrue(self.check("1. Start small.\n2. Ask colleagues.\nSlide 5: Lesson").passed)


class VisualTests(HypeTest):
    def test_generic_visual_passes(self) -> None:
        self.assertTrue(hc.check_visuals("Visual: anonymous hands typing next to a notebook", self.rules).passed)

    def test_real_person_visuals_are_flagged(self) -> None:
        for line in ("Visual: Ana at her desk with notes",
                     "*Visual:* a candid photo of Fustin working",
                     "Visual: a portrait of the founder in her office",
                     "Visual: a photo of her laptop and coffee"):
            result = hc.check_visuals(line, self.rules)
            self.assertFalse(result.passed, line)


class ReportTests(HypeTest):
    def test_report_shows_pass_fail_table_and_failed_text(self) -> None:
        results = hc.check_post(linkedin_post(hook="Zebra money: she sold 5,000 templates."), "linkedin", self.rules)
        report = hc.render_report([("linkedin_v1.md", results, "")])
        self.assertTrue(report.startswith("# Hype check: FAIL"))
        self.assertIn("| Check | Result | Details |", report)
        self.assertIn('"Zebra money"', report)
        self.assertIn("5,000", report)

    def test_standalone_cli(self) -> None:
        post = self.tmp / "post_b.md"
        post.write_text(linkedin_post(), encoding="utf-8")
        with mock.patch("builtins.print"):
            code = hc.main([str(post), "--platform", "linkedin", "--kb", str(self.tmp / "kb")])
        self.assertEqual(code, 0)
        report = (self.tmp / "post_b_hype_report.md").read_text(encoding="utf-8")
        self.assertTrue(report.startswith("# Hype check: PASS"))

        post.write_text(linkedin_post(hook="She sold 5,000 templates."), encoding="utf-8")
        with mock.patch("builtins.print"):
            code = hc.main([str(post), "--platform", "linkedin", "--kb", str(self.tmp / "kb")])
        self.assertEqual(code, 1)


# ------------------------------------------------------------- publish + flow


def scripted_llm(*answers: str):
    """Fake generate_text returning the answers in order (the last one repeats)."""
    calls: list[str] = []

    def generate(prompt: str) -> str:
        calls.append(prompt)
        return answers[min(len(calls), len(answers)) - 1]

    generate.calls = calls  # type: ignore[attr-defined]
    return generate


class PublishTests(HypeTest):
    def setUp(self) -> None:
        super().setUp()
        self.run_dir = self.tmp / "out" / "2026-12-04_etsy-ads-take-time"
        self.brief = cp.save_output(BRIEF, self.run_dir / "brief.md")

    def test_publish_refuses_unapproved_brief(self) -> None:
        self.brief.write_text(BRIEF.replace("status: approved", "status: draft"), encoding="utf-8")
        llm = scripted_llm(linkedin_post())
        with self.assertRaises(PermissionError):
            cp.publish_post(self.brief, self.kb, "linkedin", llm)
        self.assertEqual(llm.calls, [])
        with mock.patch("builtins.print"):
            self.assertEqual(cli.publish_and_check(self.brief, self.kb, "both", llm), [])
        self.assertEqual(llm.calls, [])

    def test_publish_prompt_uses_brief_template_kb_and_rules(self) -> None:
        llm = scripted_llm("```\n" + linkedin_post() + "```")
        text = cp.publish_post(self.brief, self.kb, "linkedin", llm)
        prompt = llm.calls[0]
        for expected in ("Up to 400 templates a month.", "Format: Trade-Off Card", DISCLAIMER,
                         '"zebra money"', '"game-changer"', "120 to 200 words", "first sale after 14 months"):
            self.assertIn(expected, prompt)
        self.assertNotIn("9999 courses", prompt)
        self.assertFalse(text.startswith("```"))

    def test_instagram_prompt(self) -> None:
        llm = scripted_llm(instagram_post())
        cp.publish_post(self.brief, self.kb, "instagram", llm)
        self.assertIn("Exactly 7 slides", llm.calls[0])
        self.assertIn("This layout overrides the template", llm.calls[0])
        self.assertGreater(llm.calls[0].index("Slide 7"), llm.calls[0].index("## Template structure"))
        self.assertIn("Caption:", llm.calls[0])

    def test_save_post_never_overwrites(self) -> None:
        path = cp.save_post("one", self.run_dir, "linkedin", 0)
        self.assertEqual(path.name, "linkedin_v1.md")
        self.assertEqual(cp.save_post("two", self.run_dir, "linkedin", 1).name, "linkedin_v1b.md")
        with self.assertRaises(FileExistsError):
            cp.save_post("three", self.run_dir, "linkedin", 0)
        self.assertEqual(path.read_text(encoding="utf-8"), "one")
        self.assertEqual(cli.first_free_attempt(self.run_dir, "linkedin"), 2)

    def run_flow(self, llm, platform: str = "linkedin", inputs=()):
        with mock.patch("builtins.input", side_effect=list(inputs)) as asked, mock.patch("builtins.print"):
            ready = cli.publish_and_check(self.brief, self.kb, platform, llm)
        return ready, asked

    def status(self, name: str) -> str:
        return (self.run_dir / name).read_text(encoding="utf-8").partition("\n")[0]

    def test_passing_post_is_marked_ready_without_retry(self) -> None:
        llm = scripted_llm(linkedin_post())
        ready, asked = self.run_flow(llm)
        self.assertEqual(len(llm.calls), 1)
        self.assertEqual(asked.call_count, 0)
        self.assertEqual(self.status("linkedin_v1.md"), "status: ready")
        self.assertTrue((self.run_dir / "hype_report.md").read_text(encoding="utf-8").startswith("# Hype check: PASS"))
        self.assertEqual(ready, [self.run_dir / "linkedin_v1.md"])

    def test_failed_post_triggers_exactly_one_automatic_retry(self) -> None:
        bad = linkedin_post(hook="Zebra money: she sold 5,000 templates.")
        llm = scripted_llm(bad)
        ready, asked = self.run_flow(llm, inputs=["q"])
        self.assertEqual(len(llm.calls), 2)  # v1 + exactly one automatic retry
        self.assertEqual(asked.call_count, 1)  # then the human is asked
        self.assertIn("FAILED the hype check", llm.calls[1])
        self.assertIn("Banned phrases", llm.calls[1])  # failed checks passed as fix instructions
        self.assertIn("5,000", llm.calls[1])
        self.assertEqual(self.status("linkedin_v1.md"), "status: failed")
        self.assertEqual(self.status("linkedin_v1b.md"), "status: failed")
        self.assertFalse((self.run_dir / "linkedin_v1c.md").exists())
        self.assertEqual(ready, [])
        report = (self.run_dir / "hype_report.md").read_text(encoding="utf-8")
        self.assertTrue(report.startswith("# Hype check: FAIL"))
        self.assertIn("linkedin_v1.md", report)
        self.assertIn("linkedin_v1b.md", report)

    def test_retry_that_passes_is_ready_and_v1_is_kept(self) -> None:
        llm = scripted_llm(linkedin_post(hook="She sold 5,000 templates."), linkedin_post())
        ready, asked = self.run_flow(llm)
        self.assertEqual(len(llm.calls), 2)
        self.assertEqual(asked.call_count, 0)
        self.assertEqual(self.status("linkedin_v1.md"), "status: failed")
        self.assertEqual(self.status("linkedin_v1b.md"), "status: ready")
        self.assertEqual(ready, [self.run_dir / "linkedin_v1b.md"])

    def test_accept_anyway_and_regenerate(self) -> None:
        bad = linkedin_post(hook="She sold 5,000 templates.")
        llm = scripted_llm(bad)
        ready, _ = self.run_flow(llm, inputs=["r", "a"])
        self.assertEqual(len(llm.calls), 3)  # v1, automatic v1b, requested v1c
        self.assertEqual(self.status("linkedin_v1c.md"), "status: ready")
        self.assertIn("accepted anyway", (self.run_dir / "hype_report.md").read_text(encoding="utf-8"))
        self.assertEqual(ready, [self.run_dir / "linkedin_v1c.md"])

    def test_both_platforms(self) -> None:
        llm = mock.Mock(side_effect=lambda prompt: instagram_post() if "Instagram carousel" in prompt
                        else linkedin_post())
        ready, _ = self.run_flow(llm, platform="both")
        self.assertEqual([p.name for p in ready], ["linkedin_v1.md", "instagram_v1.md"])


class CliArgsTests(unittest.TestCase):
    def test_no_collect_flag(self) -> None:
        self.assertFalse(cli.build_parser().parse_args(["--no-collect"]).collect)
        self.assertTrue(cli.build_parser().parse_args(["--collect"]).collect)


if __name__ == "__main__":
    unittest.main()
