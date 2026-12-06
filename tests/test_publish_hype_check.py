"""Tests for PUBLISH + HYPE CHECK (FR-006). No API calls: the LLM is a fake function.

Run: pytest tests
"""

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import content_pipeline as cp
from src import fact_check as fc
from src import hype_check as hc
from src import main as cli
from src.knowledge_base import KnowledgeBase
from src.prompt_templates import ANTI_SLOP_PHRASES, MissingDisclaimerError, build_prompt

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
- hustle

## Our disclaimer

> {DISCLAIMER}

## Headlines

### Vague words in headlines

- success
- journey

### Generic headline labels

- The Claim
- Takeaway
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

TIP_INTRO = "Our tip, if you want to try this:"
BODY_PARAGRAPHS = [
    "She had to learn SEO before the first sales came in. The work took many evenings after her day job.",
    "We like this story because it shows the slow part. Nothing about it happened quickly or without effort.",
    TIP_INTRO,
    "1. Start with one template that solves a problem you already know well from work.",
    "2. Share it with a few colleagues first and ask what is missing or confusing.",
    "3. Write down how many hours each version takes, so the trade-off stays honest.",
    "Her shop grew slowly, and competition on Etsy was fierce. Some months were quiet, and that is normal.",
    "We think the useful lesson is patience with a small, clear product. Testing early saves time later.",
]
QUESTION = "What is one small template from your job that you could test first?"


COVER = "She kept her day job"


def linkedin_post(hook: str = "Ana sold up to 400 templates a month on Etsy.", paragraphs=None,
                  question: str = QUESTION, disclaimer: str = DISCLAIMER, tags: str = "#HR #Templates",
                  cover: str | None = COVER) -> str:
    parts = [hook, *(BODY_PARAGRAPHS if paragraphs is None else paragraphs), question + "\n" + disclaimer]
    return ("\n\n".join(parts) + (f"\n{tags}" if tags else "") + (f"\n\nCover: {cover}" if cover else "")
            + "\n")


ICONS = ["calendar", "search", "hourglass", "layers", "pencil", "scale", "footprints"]


def instagram_post(slides: list[tuple[str, str, str]] | None = None, caption: str | None = None,
                   icons: list[str] | None = None) -> str:
    if slides is None:
        slides = [("Her shop grew slowly", "Ana sold up to 400 templates a month on Etsy.", "A desk with notes")]
        slides += [(f"Lesson number {w}", "She had to learn SEO, and it took many evenings.", "Anonymous hands typing")
                   for w in ("two", "three")]
        slides += [("List the questions you get", "Our tip, step 1: Write down the work questions colleagues ask you.",
                    "A notebook on a desk"),
                   ("Test one small template", "Step 2: Share one simple template with a few colleagues first.",
                    "Anonymous hands holding a printed page")]
        slides += [("Lesson number six", "She had to learn SEO, and it took many evenings.", "Anonymous hands typing")]
        slides += [("One small next step", "Test one small template first. " + DISCLAIMER, "A simple product mock-up")]
    icons = ICONS if icons is None else icons
    blocks = [f"Slide {i}: {title}\n{text}\n" + (f"Icon: {icons[i - 1]}\n" if i <= len(icons) and icons[i - 1] else "")
              + f"Visual: {visual}" for i, (title, text, visual) in enumerate(slides, 1)]
    caption = caption if caption is not None else (
        "Ana's shop grew slowly. Which template from your job could you test first? #HR #Templates")
    return "\n\n".join(blocks) + f"\n\nCaption: {caption}\n"


PLAYBOOK = """status: approved

# Playbook

## Find it

### Tip: Collect the questions people already ask you
- Keep a note of every work question colleagues ask you.
- Mark the questions that keep coming back.

## Package it

### Tip: Start with the smallest useful format
- Choose a format you can finish in a few evenings.
- Solve one problem completely.

## Price it

### Tip: Test the price with real buyers
- Ask for a real purchase, not an opinion.
- Change one thing at a time.

## Reality check

### Tip: Protect the time before you start
- Choose the hours you can protect next to your job.
- Plan the first version to fit those hours.
"""


def make_kb(root: Path) -> KnowledgeBase:
    (root / "primary").mkdir(parents=True)
    (root / "primary" / "playbook.md").write_text(PLAYBOOK, encoding="utf-8")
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

    def test_banned_phrase_with_dropped_final_e(self) -> None:
        self.assertEqual(cp.find_banned("Navigating Time Constraints", self.rules.banned), ["Navigating"])
        self.assertEqual(cp.find_banned("She was hustling at night", self.rules.banned), ["hustling"])
        self.assertEqual(cp.find_banned("A navigation menu", self.rules.banned), ["navigation"])
        self.assertEqual(cp.find_banned("Templates take time", self.rules.banned), [])

    def test_navigating_topic_title_is_rewritten(self) -> None:
        llm = topic_llm(topics_title="Navigating Time Constraints", rewrite="Time Was the Hard Part")
        [topic] = cp.suggest_topics(self.kb, llm)
        self.assertEqual(topic["title"], "Time Was the Hard Part")
        self.assertEqual(topic["original_title"], "Navigating Time Constraints")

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
        self.assertRegex(result.details, r"^Too short: \d+ words, needs at least 120 ")
        result = self.assertCheck(linkedin_post(paragraphs=BODY_PARAGRAPHS * 3), "linkedin", "Word count", False)
        self.assertRegex(result.details, r"^Too long: \d+ words, max 200 ")

    def test_length_message_wording(self) -> None:
        self.assertEqual(hc.length_message(119, 120, 200), "Too short: 119 words, needs at least 120")
        self.assertEqual(hc.length_message(205, 120, 200), "Too long: 205 words, max 200")
        self.assertEqual(hc.length_message(1, 2, 200), "Too short: 1 word, needs at least 2")
        self.assertEqual(hc.word_count_text(1), "1 word")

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
                         '"zebra money"', '"game-changer"', "aim for about 160 words, minimum 120, maximum 200",
                         "<STORY: exactly 2 sentences", "<LESSON: exactly 2 sentences", "<TIP INTRO:",
                         "<REALITY CHECK: exactly 2 sentences", "## Content model: STORY + PRACTICAL TIP",
                         "Hook (a real fact from the case) -> Lesson -> Tip (2-3 concrete steps)",
                         "-> Reality check -> Question + the exact disclaimer", "never say the person followed our tip",
                         "=== FILE: primary/playbook.md ===",
                         "Never merge two facts into one sentence about cause or time",
                         'Right: "Alex found his first client after about 5 weeks."', "first sale after 14 months"):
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


# ------------------------------------------------------------ follow-up fixes


class IncomePromiseTests(HypeTest):
    def test_attributed_result_passes(self) -> None:
        for sentence in ("Alex earned $2,000 a month.", "Ana made $2,500 a month from templates.",
                         "What could you make from your own experience?"):
            result = hc.check_income_promise(sentence, self.rules)
            self.assertTrue(result.passed, sentence)

    def test_promise_to_reader_fails_and_shows_sentence(self) -> None:
        for sentence in ("Creating templates, you can earn $2,000 monthly.",
                         "Your income could reach $2,500.",
                         "This is how you make revenue every month."):
            result = hc.check_income_promise(sentence, self.rules)
            self.assertFalse(result.passed, sentence)
            self.assertIn(sentence, result.details)

    def test_promise_without_you_fails(self) -> None:
        for sentence in ("Creating useful templates and workflows can lead to earning $2,000 monthly "
                         "from over 100 customers.",
                         "Templates can bring in $2,500 a month.",
                         "A small course could generate income every month.",
                         "This side project will make $2,000 per month.",
                         "Like Ana, templates can earn $2,500 a month."):
            result = hc.check_income_promise(sentence, self.rules)
            self.assertFalse(result.passed, sentence)
            self.assertIn(sentence, result.details)

    def test_attributed_or_non_income_sentences_pass(self) -> None:
        for sentence in ("Ana could earn $2,500 a month only after more than a year.",
                         "Ana's shop would make up to 400 sales a month.",
                         "Alex earned $2,000 a month.",
                         "Templates can take a month to design.",
                         "This can make the first month feel slow.",
                         "Templates can help you earn trust."):
            result = hc.check_income_promise(sentence, self.rules)
            self.assertTrue(result.passed, f"{sentence} -> {result.details}")

    def test_rule_runs_in_full_check_and_report(self) -> None:
        paragraphs = [*BODY_PARAGRAPHS[:-1], "With 400 templates a month, you can earn $2,500 too."]
        results = hc.check_post(linkedin_post(paragraphs=paragraphs), "linkedin", self.rules)
        failed = [r.check for r in hc.failed_checks(results)]
        self.assertEqual(failed, ["Income promise (income_promise)"])
        self.assertIn("you can earn $2,500 too", hc.render_report([("p.md", results, "")]))

    def test_publish_prompt_forbids_income_promises(self) -> None:
        brief = cp.save_output(BRIEF, self.tmp / "run" / "brief.md")
        llm = scripted_llm(linkedin_post())
        cp.publish_post(brief, self.kb, "linkedin", llm)
        self.assertIn('never "you can earn $2,000"', llm.calls[0])


def topic_llm(topics_title: str = "Side Hustle Journey", rewrite: str = "Ana's Side Project Journey"):
    """Fake LLM for MONITOR/BRIEF: topics JSON, angle JSON, or a title rewrite."""
    calls: list[str] = []
    fact = {"angle": "Ana sold up to 400 templates a month.", "key_fact": "Up to 400 templates a month.",
            "file": "secondary/case_studies/ana.md", "template": "trade_off_card"}

    def generate(prompt: str) -> str:
        calls.append(prompt)
        if prompt.startswith("Rewrite this post topic title"):
            return rewrite
        if "Suggest" in prompt:
            return json.dumps([{**fact, "title": topics_title}])
        return json.dumps([fact])

    generate.calls = calls  # type: ignore[attr-defined]
    return generate


class BannedTopicAndBriefTests(HypeTest):
    def rewrites(self, llm) -> int:
        return sum(c.startswith("Rewrite this post topic title") for c in llm.calls)

    def test_suggested_title_is_rewritten_once(self) -> None:
        llm = topic_llm()
        [topic] = cp.suggest_topics(self.kb, llm)
        self.assertEqual(topic["title"], "Ana's Side Project Journey")
        self.assertEqual(topic["original_title"], "Side Hustle Journey")
        self.assertNotIn("warning", topic)
        self.assertEqual(self.rewrites(llm), 1)
        self.assertIn('"Hustle"', llm.calls[1])  # the rewrite prompt names what was found

    def test_title_still_banned_after_rewrite_gives_warning(self) -> None:
        llm = topic_llm(rewrite="Side Hustles That Work")
        [topic] = cp.suggest_topics(self.kb, llm)
        self.assertEqual(self.rewrites(llm), 1)  # once, never twice
        self.assertIn("title: Hustles", topic["warning"])

    def test_clean_title_is_not_rewritten(self) -> None:
        llm = topic_llm(topics_title="Templates take time")
        cp.suggest_topics(self.kb, llm)
        self.assertEqual(self.rewrites(llm), 0)

    def test_free_text_topic_brief_is_rewritten(self) -> None:
        llm = topic_llm()
        brief = cp.create_brief("Side Hustle Journey", self.kb, "trade_off_card", "both", llm)
        self.assertIn("# Brief: Ana's Side Project Journey", brief)
        self.assertEqual(cp.banned_in_brief(brief, self.kb), [])
        self.assertEqual(self.rewrites(llm), 1)

    def test_checked_suggestion_is_not_rewritten_again_in_brief(self) -> None:
        llm = topic_llm(rewrite="Side Hustles That Work")
        [topic] = cp.suggest_topics(self.kb, llm)
        brief = cp.create_brief(topic, self.kb, "trade_off_card", "both", llm)
        self.assertEqual(self.rewrites(llm), 1)
        self.assertEqual(cp.banned_in_brief(brief, self.kb), ["Hustles"])

    def test_brief_check_skips_its_own_do_not_use_list(self) -> None:
        brief = cp.create_brief("Templates take time", self.kb, "trade_off_card", "both", topic_llm())
        self.assertIn("- hustle", brief)  # the reminder list is in the brief...
        self.assertEqual(cp.banned_in_brief(brief, self.kb), [])  # ...but is not a hit

    def test_review_warns_when_brief_still_has_banned_phrase(self) -> None:
        llm = topic_llm(rewrite="Still a side hustle")
        printed: list[str] = []
        with mock.patch.object(cp, "OUTPUT_ROOT", self.tmp / "out"), \
             mock.patch("builtins.input", side_effect=["q"]), \
             mock.patch("builtins.print", side_effect=lambda *a, **k: printed.append(" ".join(map(str, a)))):
            cli.review_brief("Side Hustle Journey", self.kb, "trade_off_card", "both", llm)
        self.assertTrue(any(line.startswith("WARNING: banned phrase(s) in this brief: hustle") for line in printed))


class DisclaimerSourceTests(HypeTest):
    def remove_disclaimer(self) -> None:
        brand = self.tmp / "kb" / "primary" / "brand_guidelines.md"
        brand.write_text(BRAND.split("## Our disclaimer")[0], encoding="utf-8")

    def test_prompt_contains_exact_brand_disclaimer(self) -> None:
        prompt = build_prompt("Write a post", kb=self.kb)
        self.assertIn(DISCLAIMER, prompt)
        self.assertNotIn("informational purposes", prompt)  # old hard-coded fallback is gone

    def test_missing_disclaimer_stops_with_clear_error(self) -> None:
        self.remove_disclaimer()
        brief = cp.save_output(BRIEF, self.tmp / "run" / "brief.md")
        llm = scripted_llm(linkedin_post())
        for call in (lambda: build_prompt("Write a post", kb=self.kb),
                     lambda: cp.publish_post(brief, self.kb, "linkedin", llm),
                     lambda: hc.load_rules(self.kb)):
            with self.assertRaises(MissingDisclaimerError) as ctx:
                call()
            self.assertIn("brand_guidelines.md", str(ctx.exception))
        self.assertEqual(llm.calls, [])

    def test_cli_stops_before_any_llm_call(self) -> None:
        self.remove_disclaimer()
        with mock.patch.object(cli, "KnowledgeBase", return_value=self.kb), \
             mock.patch.object(cli, "generate_text", side_effect=AssertionError("LLM called")):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--topic", "x"])
        self.assertIn("No disclaimer found", str(ctx.exception))


class HeadlineTests(HypeTest):
    def titles(self, *titles: str) -> str:
        slides = [(t, s[1], s[2]) for t, s in zip(titles, self._slides())]
        return instagram_post(slides)

    def _slides(self):
        parsed, _ = hc.split_instagram(instagram_post())
        return [(s["title"], s["body"], s["visual"]) for s in parsed]

    def test_lists_read_from_brand_guidelines(self) -> None:
        self.assertEqual(self.rules.vague_title_words, ["success", "journey"])
        self.assertEqual(self.rules.generic_title_labels, ["The Claim", "Takeaway"])

    def test_good_headlines_pass(self) -> None:
        post = self.titles("Up to 400 a month", "The part nobody posts about", "Test it before you build it",
                           "She had to learn SEO", "Competition on Etsy is fierce", "Still at her day job",
                           "One small next step")
        for check in ("Slide titles: no vague words", "Slide titles: not generic labels"):
            self.assertCheck(post, "instagram", check, True)

    def test_vague_word_in_title_fails(self) -> None:
        result = self.assertCheck(self.titles("Ana's Template Success", *[t for t, _, _ in self._slides()][1:]),
                                  "instagram", "Slide titles: no vague words", False)
        self.assertIn("Slide 1: Ana's Template Success (Success)", result.details)
        post = self.titles(*[t for t, _, _ in self._slides()][:3], "A long journeys end",
                           *[t for t, _, _ in self._slides()][4:])
        self.assertCheck(post, "instagram", "Slide titles: no vague words", False)

    def test_vague_word_only_checked_in_titles(self) -> None:
        slides = self._slides()
        slides[1] = (slides[1][0], "Her journey took more than a year.", slides[1][2])
        self.assertCheck(instagram_post(slides), "instagram", "Slide titles: no vague words", True)

    def test_generic_label_fails(self) -> None:
        titles = [t for t, _, _ in self._slides()]
        titles[1], titles[5] = "The Claim", "**Takeaway:**"
        result = self.assertCheck(self.titles(*titles), "instagram", "Slide titles: not generic labels", False)
        self.assertIn("Slide 2: The Claim", result.details)
        self.assertIn("Slide 6", result.details)
        titles[1], titles[5] = "The claim nobody checks", "What Ana would do again"
        self.assertCheck(self.titles(*titles), "instagram", "Slide titles: not generic labels", True)

    def test_publish_prompt_has_headline_rules_from_guidelines(self) -> None:
        brief = cp.save_output(BRIEF, self.tmp / "run" / "brief.md")
        llm = scripted_llm(instagram_post())
        cp.publish_post(brief, self.kb, "instagram", llm)
        prompt = llm.calls[0]
        for expected in ('"success", "journey"', '"The Claim", "Takeaway"', '"She kept her day job."',
                         "Headlines contain NO numbers at all", "The number belongs in the slide text, once", "Proof:",
                         "Slide 6 REALITY CHECK", "Slide 4 TIP, first step", 'starts with "Our tip, step 1:"',
                         "Slide 2 STORY", "Slide 3 LESSON", "Slide 7 QUESTION", 'never "you can earn"'):
            self.assertIn(expected, prompt)
        linkedin = scripted_llm(linkedin_post())
        cp.publish_post(brief, self.kb, "linkedin", linkedin)
        self.assertNotIn("Headlines (the text after", linkedin.calls[0])


class IconCheckTests(HypeTest):
    CHECK = "Every slide has an allowed Icon:"

    def test_allowlist_read_from_brand_json(self) -> None:
        from src.brand_config import icon_allowlist
        self.assertEqual(self.rules.allowed_icons, list(icon_allowlist()))
        self.assertIn("calendar", self.rules.allowed_icons)

    def test_allowed_icons_pass(self) -> None:
        self.assertCheck(instagram_post(), "instagram", self.CHECK, True)

    def test_unknown_icon_fails(self) -> None:
        icons = list(ICONS)
        icons[2] = "rocket"
        result = self.assertCheck(instagram_post(icons=icons), "instagram", self.CHECK, False)
        self.assertIn('Slide 3: "rocket" is not in the allowlist', result.details)

    def test_missing_icon_fails(self) -> None:
        icons = list(ICONS)
        icons[6] = ""
        result = self.assertCheck(instagram_post(icons=icons), "instagram", self.CHECK, False)
        self.assertIn("Slide 7: no Icon: line", result.details)

    def test_icon_line_is_not_slide_text(self) -> None:
        slides, _ = hc.split_instagram(instagram_post())
        self.assertEqual(slides[0]["icon"], "calendar")
        self.assertNotIn("Icon", slides[0]["body"])
        self.assertNotIn("calendar", slides[0]["body"])

    def test_icon_name_tolerates_markdown_and_case(self) -> None:
        post = instagram_post().replace("Icon: search", "**Icon:** `Search`")
        slides, _ = hc.split_instagram(post)
        self.assertEqual(slides[1]["icon"], "search")
        self.assertCheck(post, "instagram", self.CHECK, True)

    def test_publish_prompt_lists_allowed_icons(self) -> None:
        brief = cp.save_output(BRIEF, self.tmp / "run" / "brief.md")
        llm = scripted_llm(instagram_post())
        cp.publish_post(brief, self.kb, "instagram", llm)
        prompt = llm.calls[0]
        self.assertIn("Icon: <one icon name from the icon list below>", prompt)
        self.assertIn("  - calendar: dates, weeks, months, a deadline", prompt)
        self.assertIn("best matches the slide's headline", prompt)
        self.assertIn('its own "Icon:" and "Visual:" lines', prompt)  # slide 7 too
        self.assertIn('never "Reality check"', prompt)  # the slide's role is not its headline
        self.assertIn('never "Takeaway" or "Key takeaway"', prompt)
        self.assertNotIn("rocket", prompt)


class LabelPrefixTitleTests(HypeTest):
    CHECK = "Slide titles: not generic labels"

    def with_title(self, number: int, title: str) -> str:
        parsed, _ = hc.split_instagram(instagram_post())
        slides = [(s["title"], s["body"], s["visual"]) for s in parsed]
        slides[number - 1] = (title, *slides[number - 1][1:])
        return instagram_post(slides)

    def test_label_followed_by_colon_is_flagged(self) -> None:
        for title in ("Takeaway: x", "Takeaway: Start small and plan", "Challenge: time", "Key lesson: test first",
                      "**Reality check:** it took a year"):
            result = self.assertCheck(self.with_title(7, title), "instagram", self.CHECK, False)
            self.assertIn("(label + colon)", result.details)

    def test_titles_without_label_prefix_pass(self) -> None:
        for title in ("Test it before you build it", "5 weeks to the first client", "$1,600: the first month",
                      "Week 5: first client", "The part nobody posts about"):
            self.assertCheck(self.with_title(3, title), "instagram", self.CHECK, True)

    def test_new_generic_titles_from_guidelines(self) -> None:
        (self.tmp / "kb" / "primary" / "brand_guidelines.md").write_text(
            BRAND + "- Challenges faced\n", encoding="utf-8")
        rules = hc.load_rules(self.kb)
        results = hc.check_post(self.with_title(5, "Challenges faced"), "instagram", rules)
        self.assertFalse(next(r for r in results if r.check == self.CHECK).passed)

    def test_project_guidelines_list_the_new_generic_titles(self) -> None:
        from src.knowledge_base import KnowledgeBase
        labels = cp.generic_headline_labels(cp.load_approved_items(KnowledgeBase()))
        for label in ("Challenges faced", "Lessons learned", "Reality check", "Final thoughts"):
            self.assertIn(label, labels)


MERGED = "Alex earned $2,000 a month from his side project in just five weeks."
ALEX_CASE = """---
status: approved
name: Alex Benjamin
---

- **Money earned:** $2,000 revenue per month
- **Time to first sale:** about five weeks until first client, $1,600 in total that month
"""
ALEX_BRIEF = BRIEF.replace("secondary/case_studies/ana.md", "secondary/case_studies/alex.md")


class FactCheckTests(HypeTest):
    def test_list_markers_are_not_sentences(self) -> None:
        post = "Hook.\n\n1. Alex spent five weeks before his first client.\n\n2. He earned $2,000 a month.\n"
        self.assertEqual(fc.sentences_with_numbers(post),
                         ["Alex spent five weeks before his first client.", "He earned $2,000 a month."])

    def setUp(self) -> None:
        super().setUp()
        (self.tmp / "kb" / "secondary" / "case_studies" / "alex.md").write_text(ALEX_CASE, encoding="utf-8")

    def post(self) -> str:
        slides = [(t, b, v) for t, b, v in
                  [(s["title"], s["body"], s["visual"]) for s in hc.split_instagram(instagram_post())[0]]]
        slides[0] = ("$2,000 monthly revenue", MERGED, slides[0][2])
        return "status: ready\n\n" + instagram_post(slides)

    def test_sentences_with_numbers(self) -> None:
        found = fc.sentences_with_numbers(self.post(), DISCLAIMER)
        self.assertIn(MERGED, found)
        self.assertIn("$2,000 monthly revenue", found)  # titles count too
        self.assertFalse(any("calendar" in s or "Visual" in s for s in found))
        self.assertFalse(any(DISCLAIMER[:30] in s for s in found))

    def test_merged_fact_is_flagged(self) -> None:
        def llm(prompt: str) -> str:  # a fact checker that rejects the merged sentence
            numbered = re.findall(r"^(\d+)\. (.+)$", prompt.split("## Sentences")[1], re.MULTILINE)
            return json.dumps([{"n": int(n), "supported": text != MERGED,
                                "reason": "joins '$2,000 revenue per month' with 'about five weeks until first "
                                          "client'" if text == MERGED else "matches the source"}
                               for n, text in numbered])

        prompts: list[str] = []
        result = fc.run_fact_check("instagram_v1.md", self.post(), ALEX_BRIEF, self.kb,
                                   lambda p: prompts.append(p) or llm(p), DISCLAIMER)
        self.assertEqual(len(prompts), 1)  # one extra LLM call
        self.assertIn("about five weeks until first client, $1,600 in total that month", prompts[0])
        self.assertNotIn("Up to 400 templates", prompts[0])  # only the brief's source case
        self.assertEqual([f["sentence"] for f in result.flagged], [MERGED])
        self.assertIn("flagged 1 of", result.summary)
        section = fc.render_section([result])
        self.assertIn("## Fact check (AI-assisted, needs human review)", section)
        self.assertIn(MERGED, section)
        self.assertIn("never approves", section)

    def test_unreadable_or_skipped_answers_are_not_treated_as_supported(self) -> None:
        result = fc.run_fact_check("p.md", self.post(), ALEX_BRIEF, self.kb, lambda p: "sorry", DISCLAIMER)
        self.assertFalse(result.checked)
        self.assertIn("could not be read", result.summary)
        result = fc.run_fact_check("p.md", self.post(), ALEX_BRIEF, self.kb,
                                   lambda p: '[{"n": 1, "supported": true, "reason": "ok"}]', DISCLAIMER)
        self.assertTrue(result.flagged)  # sentences the checker skipped are flagged
        self.assertTrue(all(f["reason"] == "not checked by the fact checker" for f in result.flagged))


class FlowFixTests(HypeTest):
    def setUp(self) -> None:
        super().setUp()
        (self.tmp / "kb" / "secondary" / "case_studies" / "alex.md").write_text(ALEX_CASE, encoding="utf-8")
        self.run_dir = self.tmp / "out" / "run"
        self.brief = cp.save_output(ALEX_BRIEF, self.run_dir / "brief.md")

    def test_fact_check_flags_but_never_changes_status(self) -> None:
        publish = scripted_llm(linkedin_post())
        checker = scripted_llm('[{"n": 1, "supported": false, "reason": "not in the source"}]')
        printed: list[str] = []
        with mock.patch("builtins.print", side_effect=lambda *a, **k: printed.append(" ".join(map(str, a)))):
            ready = cli.publish_and_check(self.brief, self.kb, "linkedin", publish, images=False,
                                          fact_check_posts=True, check_generate=checker)
        self.assertEqual(len(publish.calls), 1)
        self.assertEqual(len(checker.calls), 1)  # the fact check uses its own generator
        post = self.run_dir / "linkedin_v1.md"
        self.assertEqual(ready, [post])
        self.assertTrue(post.read_text(encoding="utf-8").startswith("status: ready"))  # flags only
        report = (self.run_dir / "hype_report.md").read_text(encoding="utf-8")
        self.assertIn("## Fact check (AI-assisted, needs human review)", report)
        self.assertTrue(any("fact check flagged" in line for line in printed))
        self.assertTrue(any(line.startswith("linkedin: READY") and "fact check flagged" in line for line in printed))

    def test_no_fact_check_means_no_extra_call(self) -> None:
        publish = scripted_llm(linkedin_post())
        with mock.patch("builtins.print"):
            cli.publish_and_check(self.brief, self.kb, "linkedin", publish, images=False)
        self.assertEqual(len(publish.calls), 1)
        self.assertNotIn("Fact check", (self.run_dir / "hype_report.md").read_text(encoding="utf-8"))

    def test_length_still_failing_after_retry_is_said_clearly(self) -> None:
        short = linkedin_post(paragraphs=BODY_PARAGRAPHS[:3])
        llm = scripted_llm(short)
        printed: list[str] = []
        with mock.patch("builtins.input", side_effect=["q"]), mock.patch.dict("os.environ", {"PUBLISH_MODEL": ""}), \
             mock.patch("builtins.print", side_effect=lambda *a, **k: printed.append(" ".join(map(str, a)))):
            cli.publish_and_check(self.brief, self.kb, "linkedin", llm, images=False)
        self.assertEqual(len(llm.calls), 2)
        message = next(line for line in printed if line.startswith("LENGTH STILL FAILS after the automatic retry"))
        self.assertIn("Too short:", message)
        self.assertIn("needs at least 120", message)
        self.assertIn("PUBLISH_MODEL", message)
        summary = printed[printed.index("\n--- SUMMARY ---") + 1]
        self.assertTrue(summary.startswith("linkedin: NOT READY (linkedin_v1b.md): LENGTH STILL FAILS"))
        self.assertIn("LENGTH STILL FAILS", (self.run_dir / "hype_report.md").read_text(encoding="utf-8"))

    def test_length_message_when_publish_model_is_set(self) -> None:
        llm = scripted_llm(linkedin_post(paragraphs=BODY_PARAGRAPHS[:3]))
        printed: list[str] = []
        with mock.patch("builtins.input", side_effect=["q"]), mock.patch.dict("os.environ", {"PUBLISH_MODEL": "gpt-4o"}), \
             mock.patch("builtins.print", side_effect=lambda *a, **k: printed.append(" ".join(map(str, a)))):
            cli.publish_and_check(self.brief, self.kb, "linkedin", llm, images=False)
        message = next(line for line in printed if line.startswith("LENGTH STILL FAILS"))
        self.assertIn("This was with PUBLISH_MODEL=gpt-4o.", message)
        self.assertNotIn("set PUBLISH_MODEL", message)

    def test_length_fix_instruction(self) -> None:
        short = linkedin_post(hook="Alex earned $2,000 revenue per month.", paragraphs=BODY_PARAGRAPHS[:3])
        fix = cli.length_fix_instruction(short, ALEX_BRIEF, self.kb, self.rules)
        self.assertIn("it needs at least 120", fix)
        self.assertIn("Add ONE new paragraph of exactly 2 sentences", fix)
        self.assertIn("Do NOT shorten", fix)
        self.assertIn("Time to first sale: about five weeks until first client, $1,600 in total that month", fix)
        self.assertNotIn("Money earned: $2,000", fix)  # already in the post: not offered again
        self.assertEqual(cli.length_fix_instruction(linkedin_post(), ALEX_BRIEF, self.kb, self.rules), "")
        long = linkedin_post(paragraphs=BODY_PARAGRAPHS * 2)
        self.assertIn("Remove the second sentence of one numbered point",
                      cli.length_fix_instruction(long, ALEX_BRIEF, self.kb, self.rules))

    def test_retry_prompt_gets_the_concrete_length_fix(self) -> None:
        llm = scripted_llm(linkedin_post(paragraphs=BODY_PARAGRAPHS[:3]))
        with mock.patch("builtins.input", side_effect=["q"]), mock.patch("builtins.print"):
            cli.publish_and_check(self.brief, self.kb, "linkedin", llm, images=False)
        retry = llm.calls[1]
        self.assertIn("Add ONE new paragraph of exactly 2 sentences", retry)
        self.assertIn("about five weeks until first client", retry)

    def test_instagram_retry_gets_no_length_fix(self) -> None:
        icons = list(ICONS)
        icons[0] = "rocket"
        llm = scripted_llm(instagram_post(icons=icons), instagram_post())
        with mock.patch("builtins.print"):
            cli.publish_and_check(self.brief, self.kb, "instagram", llm, images=False)
        self.assertNotIn("LENGTH:", llm.calls[1])

    def test_publish_model_setting(self) -> None:
        with mock.patch.dict("os.environ", {"PUBLISH_MODEL": "gpt-4o"}):
            self.assertEqual(cli.publish_model("gpt-4o-mini"), "gpt-4o")
        with mock.patch.dict("os.environ", {"PUBLISH_MODEL": ""}):
            self.assertEqual(cli.publish_model("gpt-4o-mini"), "gpt-4o-mini")
        example = (Path(__file__).resolve().parents[1] / ".env.example").read_text(encoding="utf-8")
        self.assertIn("PUBLISH_MODEL=gpt-4o-mini", example)

    def test_fact_check_flag_default_on(self) -> None:
        self.assertTrue(cli.build_parser().parse_args([]).fact_check)
        self.assertFalse(cli.build_parser().parse_args(["--no-fact-check"]).fact_check)


class WordsFirstHeadlineTests(HeadlineTests):
    """Slide design v3: headlines are words; a number appears at most once per slide."""

    CHECK = "Slide titles: words first"

    def with_title(self, title: str, slide: int = 1) -> str:
        titles = [s[0] for s in self._slides()]
        titles[slide - 1] = title
        return self.titles(*titles)

    def test_number_only_or_number_first_titles_fail(self) -> None:
        for title in ("6,000+", "$2,000", "116%", "400 templates a month", "$2,000 revenue per month",
                      "50+ countries", "**6,000 Products Sold Worldwide**"):
            result = self.assertCheck(self.with_title(title), "instagram", self.CHECK, False)
            self.assertIn("Headlines are words", result.details)

    def test_word_titles_pass(self) -> None:
        for title in ("The first year was the slow part.", "She kept her day job.", "Nobody mentions the SEO part.",
                      "Sales after 14 months"):  # a number later in the headline is not this check's concern
            self.assertCheck(self.with_title(title, 2), "instagram", self.CHECK, True)

    def test_number_in_headline_and_text_is_repeated(self) -> None:
        post = self.with_title("Up to 400 a month")  # slide 1 text: "Ana sold up to 400 templates a month"
        result = self.assertCheck(post, "instagram", "Each number at most once per slide", False)
        self.assertIn('"Slide 1: 400 is in the headline and the text: rewrite the headline in words, with no number"',
                      result.details)
        self.assertCheck(instagram_post(), "instagram", "Each number at most once per slide", True)

    def test_prompt_says_no_numbers_anywhere_in_headlines(self) -> None:
        brief = cp.save_output(BRIEF, self.tmp / "run" / "brief.md")
        llm = scripted_llm(instagram_post())
        cp.publish_post(brief, self.kb, "instagram", llm)
        self.assertIn("Headlines contain NO numbers at all", llm.calls[0])
        self.assertIn('Wrong: "He earned $2,000 a month"', llm.calls[0])  # real run M
        self.assertIn("its TEXT (not its headline) uses a real number", llm.calls[0])

    def test_number_twice_in_the_text_is_repeated(self) -> None:
        post = instagram_post().replace("Ana sold up to 400 templates a month on Etsy.",
                                        "Ana sold up to 400 templates a month; 400 is her best month.")
        self.assertCheck(post, "instagram", "Each number at most once per slide", False)

    def test_proof_line_rules(self) -> None:
        def with_proof(proof: str, slide_visual: str = "Visual: Anonymous hands typing") -> str:
            return instagram_post().replace(slide_visual, f"{slide_visual}\nProof: {proof}", 1)
        check = "Proof lines: case-file numbers only"
        self.assertCheck(instagram_post(), "instagram", check, True)  # optional
        self.assertCheck(with_proof("$2,500 a month · 116% ROI"), "instagram", check, True)
        self.assertIn("not in the case file", self.result(with_proof("9,999 templates"), "instagram", check).details)
        self.assertIn("more than 8 words", self.result(
            with_proof("116% ROI and many other things that are very nice"), "instagram", check).details)
        self.assertIn("holds numbers", self.result(with_proof("a nice shop"), "instagram", check).details)
        repeated = with_proof("400 templates", "Visual: A desk with notes")  # slide 1 text already has 400
        self.assertCheck(repeated, "instagram", "Each number at most once per slide", False)

    def test_proof_numbers_must_come_from_the_source_case(self) -> None:
        rules = hc.load_rules(self.kb, BRIEF.replace("first sale after 14 months", "x"))
        self.assertIn("400", rules.case_numbers)
        self.assertNotIn("14", rules.case_numbers)  # in the brief note, not in the case file
        post = instagram_post().replace("Visual: Anonymous hands typing", "Visual: Anonymous hands typing\nProof: 14 months", 1)
        failed = [r for r in hc.check_post(post, "instagram", self.rules) if r.check.startswith("Proof")][0]
        self.assertFalse(failed.passed)

    def test_proof_and_icon_lines_are_not_slide_text(self) -> None:
        post = instagram_post().replace("Visual: A desk with notes", "Visual: A desk with notes\nProof: 116% ROI", 1)
        slide = hc.split_instagram(post)[0][0]
        self.assertEqual(slide["proof"], "116% ROI")
        self.assertNotIn("116", slide["body"])


class CliArgsTests(unittest.TestCase):
    def test_no_collect_flag(self) -> None:
        self.assertFalse(cli.build_parser().parse_args(["--no-collect"]).collect)
        self.assertTrue(cli.build_parser().parse_args(["--collect"]).collect)


if __name__ == "__main__":
    unittest.main()


class CoverHeadlineTests(HeadlineTests):
    """The LinkedIn cover headline: max 6 words, words first, same rules as slide headlines."""

    def test_short_cover_headline_passes(self) -> None:
        result = self.assertCheck(linkedin_post(cover="She kept her day job"), "linkedin", "Cover headline", True)
        self.assertIn('"She kept her day job"', result.details)

    def test_cover_headline_is_max_6_words(self) -> None:
        result = self.assertCheck(linkedin_post(cover="Ana sold her templates slowly on Etsy for years"),
                                  "linkedin", "Cover headline", False)
        self.assertIn("9 words, max 6", result.details)

    def test_cover_headline_follows_the_slide_headline_rules(self) -> None:
        for cover, problem in (("400 templates a month", "has a number"), ("Her success story", "vague word"),
                               ("Takeaway", "generic label"), ("Our tip, step 1:", "step label")):
            result = self.assertCheck(linkedin_post(cover=cover), "linkedin", "Cover headline", False)
            self.assertIn(problem, result.details)

    def test_missing_cover_line_fails(self) -> None:
        result = self.assertCheck(linkedin_post(cover=None), "linkedin", "Cover headline", False)
        self.assertIn('no "Cover:" line', result.details)

    def test_cover_line_is_not_part_of_the_post(self) -> None:
        body, cover = hc.split_cover(linkedin_post(cover="She kept her day job"))
        self.assertEqual(cover, "She kept her day job")
        self.assertNotIn("Cover:", body)
        self.assertTrue(body.rstrip().endswith("#HR #Templates"))
        # The ending and word-count checks see the post without the cover line.
        self.assertCheck(linkedin_post(), "linkedin", "Ends with question + disclaimer", True)

    def test_step_label_as_slide_headline_fails(self) -> None:
        slides = self._slides()
        slides[3] = ("Our tip, step 1:", "Write down the work questions colleagues ask you.", slides[3][2])
        result = self.assertCheck(instagram_post(slides), "instagram", "Slide titles: no step labels", False)
        self.assertIn("Slide 4", result.details)
        self.assertCheck(instagram_post(), "instagram", "Slide titles: no step labels", True)

    def test_prompts_ask_for_the_cover_and_the_headline_rules(self) -> None:
        brief = cp.save_output(BRIEF, self.tmp / "out" / "2026-12-06_cover" / "brief.md")
        li, ig = scripted_llm(linkedin_post()), scripted_llm(instagram_post())
        cp.publish_post(brief, self.kb, "linkedin", li)
        cp.publish_post(brief, self.kb, "instagram", ig)
        self.assertIn('Cover: <the headline of the cover image: max 6 words', li.calls[0])
        self.assertIn("A headline, not the first sentence of the post: max 6 words", li.calls[0])
        self.assertIn('"Slide 4: Our tip, step 1:" is wrong', ig.calls[0])
        self.assertIn("A number appears at most ONCE per slide", ig.calls[0])
