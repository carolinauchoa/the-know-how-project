"""Tests for the TIP-ONLY post type: one playbook tip on its own, no story.
Topic rotation (no LLM), the tip brief, the publish prompt without case files, the hype check
(no numbers, no real people, no hook number), no fact check, the CLI --type flag and the app.
LLM mocked, no API calls.

Run: pytest tests
"""

import json
from unittest import mock

from src import content_pipeline as cp
from src import fact_check as fc
from src import hype_check as hc
from src import main as cli
from tests.test_publish_hype_check import DISCLAIMER, HypeTest, instagram_post, linkedin_post, scripted_llm

TIP_PARAGRAPHS = [
    "Colleagues keep asking you the same work questions, and you answer them again every week.",
    "We think those repeated questions show what people would use. They are the start of a product.",
    "Our tip:",
    "1. Keep a note on your phone and add every work question someone asks you.",
    "2. Mark the questions that keep coming back after a few weeks of notes.",
    "3. Pick the one you can answer best from your own experience, not from theory.",
    "This takes patience, and a note alone does not sell anything yet. It only shows you where to look next.",
    "We would rather start small and honest than promise a quick result to anyone reading this.",
]
TIP_QUESTION = "Which question do people ask you most often at work?"


def tip_linkedin(hook: str = "Do colleagues keep asking you the same question?", paragraphs=None) -> str:
    return linkedin_post(hook=hook, paragraphs=TIP_PARAGRAPHS if paragraphs is None else paragraphs,
                         question=TIP_QUESTION, cover="The questions are already there")


def tip_instagram(slide_two: str = "You answer the same work questions every week.") -> str:
    slides = [("The questions are already there", "Colleagues keep asking you the same things.", "A desk with notes"),
              ("You already answer them", slide_two, "Anonymous hands typing"),
              ("Repeats show real need", "We see repeated questions as the start of a product.", "A notebook"),
              ("List the questions you get", "Our tip, step 1: Note every work question someone asks you.",
               "A notebook on a desk"),
              ("Mark what comes back", "Step 2: Mark the questions that keep coming back.", "Anonymous hands"),
              ("A note sells nothing yet", "It only shows you where to look next.", "A calm desk"),
              ("Which question comes back?", "Start your list this week. " + DISCLAIMER, "A simple mock-up")]
    return instagram_post(slides=slides, caption="Which question do you answer most? #HR")


class TipTest(HypeTest):
    def tip_brief(self, topic=None, platform: str = "both", llm=None) -> str:
        topic = topic or cp.suggest_tip_topics(self.kb, count=1)[0]
        return cp.create_brief(topic, self.kb, "trade_off_card", platform, llm or scripted_llm("[]"), kind=cp.TIP_POST)

    def tip_rules(self) -> hc.Rules:
        return hc.load_rules(self.kb, "status: approved\n" + self.tip_brief())


class TipTopicTests(TipTest):
    def test_one_tip_per_pillar_least_used_first_without_llm(self) -> None:
        history = {"Find it": 3, "Package it": 0, "Price it": 1, "Reality check": 2}
        topics = cp.suggest_tip_topics(self.kb, count=3, history=history)
        self.assertEqual([t["pillar"] for t in topics], ["Package it", "Price it", "Reality check"])
        for topic in topics:
            self.assertEqual(topic["post_type"], cp.TIP_POST)
            self.assertEqual((topic["key_fact"], topic["source"]), (cp.NOT_STATED, cp.NOT_STATED))

    def test_least_used_tip_comes_first_inside_a_pillar(self) -> None:
        playbook = self.tmp / "kb" / "primary" / "playbook.md"
        playbook.write_text(playbook.read_text(encoding="utf-8").replace(
            "## Package it\n", "## Package it\n\n### Tip: Turn what you do into steps\n- Write down how you do it.\n"),
            encoding="utf-8")
        used = {cp._normalise("Turn what you do into steps"): 2}
        topic = cp.suggest_tip_topics(self.kb, count=1, tips_used=used, pillar="package it")[0]
        self.assertEqual(topic["tip"], "Start with the smallest useful format")

    def test_tip_history_counts_approved_briefs_only(self) -> None:
        out = self.tmp / "out"
        for name, status in (("a", "approved"), ("b", "approved"), ("c", "draft")):
            cp.save_output(f"status: {status}\n\n- **Tip:** Collect the questions people already ask you\n",
                           out / name / "brief.md")
        self.assertEqual(cp.tip_history(out), {cp._normalise("Collect the questions people already ask you"): 2})

    def test_unknown_pillar_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            cp.suggest_tip_topics(self.kb, pillar="Sell it")


class TipBriefTests(TipTest):
    def test_brief_has_tip_and_steps_and_no_case(self) -> None:
        brief = self.tip_brief()
        self.assertEqual(cp.post_type(brief), cp.TIP_POST)
        self.assertIn("- **Source:** not stated", brief)
        self.assertIn("- **Tip source:** primary/playbook.md", brief)
        self.assertIn(cp.TIP_STEPS_HEADING, brief)
        self.assertIn("No numbers at all", brief)
        self.assertNotIn("What didn't work", brief)

    def test_free_text_matching_a_tip_needs_no_llm(self) -> None:
        llm = scripted_llm("[]")
        brief = self.tip_brief("Collect the questions people ask you", llm=llm)
        self.assertIn("- **Tip:** Collect the questions people already ask you", brief)
        self.assertEqual(llm.calls, [])

    def test_free_text_asks_the_llm_for_the_tip_once(self) -> None:
        llm = scripted_llm(json.dumps([{"pillar": "Price it", "tip": "Test the price with real buyers"}]))
        brief = self.tip_brief("How do I know what to charge?", llm=llm)
        self.assertIn("- **Pillar:** Price it", brief)
        self.assertEqual(len(llm.calls), 1)

    def test_no_matching_tip_is_not_stated(self) -> None:
        brief = self.tip_brief("Something else", llm=scripted_llm("[]"))
        self.assertIn("- **Tip:** not stated", brief)

    def test_story_brief_is_still_the_default(self) -> None:
        self.assertEqual(cp.post_type("- **Key fact:** x\n"), cp.STORY_POST)


class TipPromptTests(TipTest):
    def test_prompt_has_no_case_files_and_the_tip_model(self) -> None:
        items = cp.load_approved_items(self.kb)
        for platform in cp.POST_PLATFORMS:
            prompt = cp._publish_prompt(self.tip_brief(), items, platform)
            self.assertIn("Content model: TIP ONLY", prompt)
            self.assertNotIn("=== FILE: secondary/", prompt)  # no story to borrow
            self.assertIn("=== FILE: primary/playbook.md", prompt)
            self.assertNotIn("STORY + PRACTICAL TIP", prompt)
        self.assertNotIn("Proof: <OPTIONAL", cp._publish_prompt(self.tip_brief(), items, "instagram"))

    def test_revision_keeps_the_tip_structure(self) -> None:
        block = cp._revision_block("post", "add a story about Ana", "linkedin", cp.TIP_POST)
        self.assertIn("tip-only post", block)
        self.assertIn("problem → why it matters", block)


class TipHypeCheckTests(TipTest):
    def test_tip_linkedin_passes_without_a_hook_number(self) -> None:
        results = hc.check_post(tip_linkedin(), "linkedin", self.tip_rules())
        self.assertTrue(hc.passed(results), hc.fix_instructions(results))
        self.assertFalse(any(r.check.startswith("Hook line has a number") for r in results))

    def test_tip_instagram_passes(self) -> None:
        results = hc.check_post(tip_instagram(), "instagram", self.tip_rules())
        self.assertTrue(hc.passed(results), hc.fix_instructions(results))

    def test_any_number_fails_even_from_the_kb_or_as_an_estimate(self) -> None:
        rules = self.tip_rules()
        for text in (tip_linkedin(hook="Ana sold up to 400 templates a month."),
                     tip_linkedin(hook="It takes about 5 hours (estimate) to start."),
                     tip_instagram("You answer 20 work questions every week.")):
            platform = "instagram" if "Slide 1" in text else "linkedin"
            result = next(r for r in hc.check_post(text, platform, rules) if r.check == hc.TIP_NO_NUMBERS)
            self.assertFalse(result.passed, text)

    def test_naming_a_case_study_person_fails(self) -> None:
        text = tip_linkedin(hook="Do you ask questions like Ana did at work?")
        result = next(r for r in hc.check_post(text, "linkedin", self.tip_rules()) if r.check == hc.TIP_NO_PEOPLE)
        self.assertFalse(result.passed)

    def test_story_posts_keep_their_checks(self) -> None:
        names = [r.check for r in hc.check_post(linkedin_post(), "linkedin", self.rules)]
        self.assertIn("Hook line has a number", names)
        self.assertNotIn(hc.TIP_NO_PEOPLE, names)
        self.assertNotIn(hc.TIP_NO_NUMBERS, names)

    def test_no_fact_check_call_for_a_tip_post(self) -> None:
        llm = scripted_llm("[]")
        check = fc.run_fact_check("linkedin_v1.md", tip_linkedin(), self.tip_brief(), self.kb, llm)
        self.assertEqual((check.flagged, llm.calls), ([], []))


class TipCliTests(TipTest):
    def test_type_flag(self) -> None:
        self.assertEqual(cli.build_parser().parse_args(["--type", "tip"]).kind, cp.TIP_POST)
        self.assertEqual(cli.build_parser().parse_args([]).kind, cp.STORY_POST)

    def test_pick_topics_for_tips_calls_no_llm(self) -> None:
        llm = scripted_llm("[]")
        with mock.patch("builtins.input", return_value="1"), mock.patch("builtins.print"), \
                mock.patch.object(cli, "tip_history", return_value={}):
            picked = cli.pick_topics(self.kb, llm, history=dict.fromkeys(cp.PILLARS, 0), kind=cp.TIP_POST)
        self.assertEqual(picked[0]["post_type"], cp.TIP_POST)
        self.assertEqual(llm.calls, [])

    def test_publish_uses_the_tip_prompt(self) -> None:
        run_dir = self.tmp / "out" / "tip"
        brief = cp.save_output(cp.set_status(self.tip_brief(platform="linkedin"), cp.APPROVED_STATUS),
                               run_dir / "brief.md")
        llm = scripted_llm(tip_linkedin())
        with mock.patch("builtins.print"):
            ready = cli.publish_and_check(brief, self.kb, "linkedin", llm, images=False)
        self.assertEqual(len(ready), 1)
        self.assertIn("Content model: TIP ONLY", llm.calls[0])


class TipAppTests(TipTest):
    def test_empty_topic_uses_the_next_tip(self) -> None:
        import app

        with mock.patch.object(app, "KB", self.kb), mock.patch.object(app, "pillar_history", return_value={}), \
                mock.patch.object(app, "tip_history", return_value={}), \
                mock.patch.object(app, "save_brief", side_effect=lambda text, title: self.tmp / "b.md"), \
                mock.patch.object(app, "_generator", return_value=scripted_llm("[]")):
            brief, _, _, rationale = app.make_brief("", "", "", "", "linkedin", "trade_off_card", "m", cp.TIP_POST)
        self.assertEqual(cp.post_type(brief), cp.TIP_POST)
        self.assertIn("Tip only", rationale)

    def test_post_type_toggle_hides_the_story_formats(self) -> None:
        import app

        self.assertFalse(app.post_type_changed(cp.TIP_POST)[1]["visible"])
        self.assertTrue(app.post_type_changed(cp.STORY_POST)[1]["visible"])
