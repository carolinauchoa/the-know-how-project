"""Tests for ITERATE (FR-006): feedback loop, revise_post, versioning, change summary. LLM mocked.

Run: pytest tests
"""

import unittest
from pathlib import Path
from unittest import mock

from src import change_summary as cs
from src import content_pipeline as cp
from src import fact_check as fc
from src import hype_check as hc
from src import main as cli
from tests.test_publish_hype_check import (
    BRIEF,
    DISCLAIMER,
    HypeTest,
    instagram_post,
    linkedin_post,
    scripted_llm,
)

V2_HOOK = "Ana sold up to 400 templates a month, one at a time."
V3_HOOK = "Ana sold up to 400 templates a month, slowly and steadily."
FEEDBACK = "less formal, stronger slide 1 headline"
BAD = linkedin_post(paragraphs=None).replace("We like this story", "We like this passive income story")

SIMI_CASE = """---
status: approved
name: Simi Awokoya
---

- **Sales:** 150 copies in 30 days.
"""


def run(brief: Path, kb, platform: str, llm, answers, images: bool = False,
        fact_check_posts: bool = False, check_generate=None) -> list[Path]:
    with mock.patch("builtins.input", side_effect=answers), mock.patch("builtins.print"):
        return cli.publish_and_check(brief, kb, platform, llm, images=images, iterate_posts=True,
                                     fact_check_posts=fact_check_posts, check_generate=check_generate)


class IterateTest(HypeTest):
    def setUp(self) -> None:
        super().setUp()
        self.run_dir = self.tmp / "out" / "2026-12-04_etsy-ads-take-time"
        self.brief = cp.save_output(BRIEF, self.run_dir / "brief.md")

    def read(self, name: str) -> str:
        return (self.run_dir / name).read_text(encoding="utf-8")


class FeedbackLoopTests(IterateTest):
    def test_feedback_is_saved(self) -> None:
        llm = scripted_llm(linkedin_post(), linkedin_post(hook=V2_HOOK))
        run(self.brief, self.kb, "linkedin", llm, ["f", FEEDBACK, "d"])
        feedback = self.read("feedback_v1.md")
        self.assertIn(FEEDBACK, feedback)
        self.assertIn("linkedin_v1.md", feedback)

    def test_done_right_away_makes_no_v2(self) -> None:
        llm = scripted_llm(linkedin_post())
        ready = run(self.brief, self.kb, "linkedin", llm, ["d"])
        self.assertEqual([p.name for p in ready], ["linkedin_v1.md"])
        self.assertFalse(list(self.run_dir.glob("*_v2*")))
        self.assertFalse((self.run_dir / "feedback_v1.md").exists())
        self.assertEqual(len(llm.calls), 1)

    def test_end_of_input_counts_as_done(self) -> None:
        ready = run(self.brief, self.kb, "linkedin", scripted_llm(linkedin_post()), EOFError)
        self.assertEqual([p.name for p in ready], ["linkedin_v1.md"])

    def test_no_iterate_never_asks(self) -> None:
        with mock.patch("builtins.input", side_effect=AssertionError("asked")), mock.patch("builtins.print"):
            cli.publish_and_check(self.brief, self.kb, "linkedin", scripted_llm(linkedin_post()), images=False)
        self.assertTrue(cli.build_parser().parse_args([]).iterate)
        self.assertFalse(cli.build_parser().parse_args(["--no-iterate"]).iterate)

    def test_v2_created_and_v1_untouched(self) -> None:
        llm = scripted_llm(linkedin_post(), linkedin_post(hook=V2_HOOK))
        with mock.patch("builtins.input", side_effect=["d"]), mock.patch("builtins.print"):
            cli.publish_and_check(self.brief, self.kb, "linkedin", llm, images=False, iterate_posts=True)
        v1_before = self.read("linkedin_v1.md")
        with mock.patch("builtins.print"), mock.patch("builtins.input", side_effect=["f", FEEDBACK, "d"]):
            rules = hc.load_rules(self.kb, BRIEF)
            report = cli.HypeReport(self.run_dir / "hype_report.md")
            ready = cli.iterate(self.brief, self.kb, [self.run_dir / "linkedin_v1.md"], llm, rules, report,
                                images=False)
        self.assertEqual(self.read("linkedin_v1.md"), v1_before)
        self.assertEqual([p.name for p in ready], ["linkedin_v2.md"])
        v2 = self.read("linkedin_v2.md")
        self.assertTrue(v2.startswith("status: ready"))
        self.assertIn(V2_HOOK, v2)

    def test_revision_prompt_has_post_feedback_and_publish_rules(self) -> None:
        llm = scripted_llm(linkedin_post(), linkedin_post(hook=V2_HOOK))
        run(self.brief, self.kb, "linkedin", llm, ["f", FEEDBACK, "d"])
        prompt = llm.calls[1]
        self.assertIn("## REVISION", prompt)
        self.assertIn("Change ONLY what the feedback asks", prompt)
        self.assertIn(FEEDBACK, prompt)
        self.assertIn("Ana sold up to 400 templates a month on Etsy.", prompt)  # the current post
        self.assertNotIn("status: ready", prompt.split("### Current post")[1])
        for rule in (DISCLAIMER, "Never merge two facts", "Never invent numbers", "Never turn a case's result",
                     '"passive income"', "Approved Knowledge Base"):
            self.assertIn(rule, prompt)
        self.assertNotIn("9999 courses", prompt)  # draft cases never reach the LLM

    def test_v2_goes_through_the_hype_check(self) -> None:
        llm = scripted_llm(linkedin_post(), linkedin_post(hook=V2_HOOK))
        run(self.brief, self.kb, "linkedin", llm, ["f", FEEDBACK, "d"])
        report = self.read("hype_report.md")
        self.assertIn("## linkedin_v1.md — PASS", report)
        self.assertIn("## linkedin_v2.md — PASS", report)

    def test_failing_v2_is_not_marked_ready(self) -> None:
        llm = scripted_llm(linkedin_post(), BAD, BAD)  # revision fails, the automatic retry fails too
        ready = run(self.brief, self.kb, "linkedin", llm, ["f", FEEDBACK, "q", "d"])
        self.assertEqual(len(llm.calls), 3)  # publish + revision + exactly one automatic retry
        self.assertTrue(self.read("linkedin_v2.md").startswith("status: failed"))
        self.assertTrue(self.read("linkedin_v2b.md").startswith("status: failed"))
        self.assertEqual([p.name for p in ready], ["linkedin_v1.md"])  # v1 stays the ready one
        self.assertIn("NOT READY", self.read("changes_v1_to_v2.md"))
        self.assertIn('FAIL: Found: "passive income"', self.read("changes_v1_to_v2.md"))

    def test_summary_after_a_failed_v2_says_not_ready(self) -> None:
        llm = scripted_llm(linkedin_post(), BAD, BAD)
        with mock.patch("builtins.input", side_effect=["f", FEEDBACK, "q", "d"]), \
                mock.patch("builtins.print") as printed:
            cli.publish_and_check(self.brief, self.kb, "linkedin", llm, images=False, iterate_posts=True)
        lines = [" ".join(str(a) for a in c.args) for c in printed.call_args_list]
        summaries = [line for line in lines if line.startswith("linkedin: ")]
        self.assertEqual(summaries[0], "linkedin: READY (linkedin_v1.md)")
        self.assertTrue(summaries[1].startswith("linkedin: NOT READY (linkedin_v2b.md)"), summaries[1])
        self.assertIn("linkedin_v1.md stays the ready version", summaries[1])
        self.assertIn("not run (the post did not pass the hype check)", self.read("changes_v1_to_v2.md"))

    def test_failing_v2_retry_fixes_it(self) -> None:
        llm = scripted_llm(linkedin_post(), BAD, linkedin_post(hook=V2_HOOK))
        ready = run(self.brief, self.kb, "linkedin", llm, ["f", FEEDBACK, "d"])
        self.assertEqual([p.name for p in ready], ["linkedin_v2b.md"])
        self.assertIn("FAILED the hype check", llm.calls[2])
        self.assertIn(FEEDBACK, llm.calls[2])  # the retry is still a revision, not a new post

    def test_multiple_rounds_create_v2_and_v3(self) -> None:
        llm = scripted_llm(linkedin_post(), linkedin_post(hook=V2_HOOK), linkedin_post(hook=V3_HOOK))
        ready = run(self.brief, self.kb, "linkedin", llm, ["f", FEEDBACK, "f", "shorter hook", "d"])
        self.assertEqual([p.name for p in ready], ["linkedin_v3.md"])
        for name in ("linkedin_v1.md", "linkedin_v2.md", "linkedin_v3.md", "feedback_v1.md", "feedback_v2.md",
                     "changes_v1_to_v2.md", "changes_v2_to_v3.md"):
            self.assertTrue((self.run_dir / name).exists(), name)
        self.assertIn(V2_HOOK, llm.calls[2].split("### Current post")[1])  # round 3 revises v2, not v1
        self.assertIn("shorter hook", self.read("feedback_v2.md"))

    def test_rounds_continue_after_existing_files(self) -> None:
        cp.save_output("status: ready\n\nold", self.run_dir / "linkedin_v2.md")
        self.assertEqual(cli.next_round(self.run_dir), 3)
        cp.save_output("x", self.run_dir / "feedback_v3.md")
        self.assertEqual(cli.next_round(self.run_dir), 5)

    def test_both_platforms_revised_with_one_feedback(self) -> None:
        v2_insta = instagram_post().replace("Slide 1: Her shop grew slowly", "Slide 1: She kept her day job")
        answers = {"linkedin": [linkedin_post(), linkedin_post(hook=V2_HOOK)], "instagram": [instagram_post(), v2_insta]}

        def llm(prompt: str) -> str:
            llm.calls.append(prompt)
            platform = "instagram" if "Slide 1:" in prompt and "carousel" in prompt.lower() else "linkedin"
            return answers[platform].pop(0)
        llm.calls = []
        ready = run(self.brief, self.kb, "both", llm, ["f", FEEDBACK, "d"])
        self.assertEqual(sorted(p.name for p in ready), ["instagram_v2.md", "linkedin_v2.md"])
        changes = self.read("changes_v1_to_v2.md")
        self.assertIn('Slide 1 headline: "Her shop grew slowly" → "She kept her day job"', changes)
        self.assertIn("## LinkedIn: linkedin_v1.md → linkedin_v2.md", changes)
        self.assertIn("This is the Instagram post", llm.calls[3])


class ReviseImagesTests(IterateTest):
    def test_images_rerendered_into_slides_v2(self) -> None:
        v2 = instagram_post().replace("Slide 1: Her shop grew slowly", "Slide 1: She kept her day job")
        llm = scripted_llm(instagram_post(), v2)
        run(self.brief, self.kb, "instagram", llm, ["f", FEEDBACK, "d"], images=True)
        v1_slides = sorted((self.run_dir / "slides").glob("slide_*.png"))
        v2_slides = sorted((self.run_dir / "slides_v2").glob("slide_*.png"))
        self.assertEqual(len(v1_slides), 7)
        self.assertEqual(len(v2_slides), 7)
        self.assertNotEqual(v1_slides[0].read_bytes(), v2_slides[0].read_bytes())  # new headline
        self.assertIn("instagram_v2.md", (self.run_dir / "slides_v2" / "visual_notes.md").read_text())

    def test_linkedin_cover_v2(self) -> None:
        llm = scripted_llm(linkedin_post(), linkedin_post(hook=V2_HOOK))
        run(self.brief, self.kb, "linkedin", llm, ["f", FEEDBACK, "d"], images=True)
        self.assertTrue((self.run_dir / "linkedin_cover.png").exists())
        self.assertTrue((self.run_dir / "linkedin_cover_v2.png").exists())

    def test_image_names_by_version(self) -> None:
        from src import image_renderer as ir
        self.assertEqual(ir.slides_dir_name(Path("instagram_v1b.md")), "slides")
        self.assertEqual(ir.slides_dir_name(Path("instagram_v2b.md")), "slides_v2")
        self.assertEqual(ir.cover_name(Path("linkedin_v3.md")), "linkedin_cover_v3.png")


class RevisePostTests(IterateTest):
    def test_refuses_unapproved_brief_and_empty_feedback(self) -> None:
        llm = scripted_llm(linkedin_post())
        with self.assertRaises(ValueError):
            cp.revise_post(linkedin_post(), "  ", self.brief, self.kb, "linkedin", llm)
        self.brief.write_text(BRIEF.replace("status: approved", "status: draft"), encoding="utf-8")
        with self.assertRaises(PermissionError):
            cp.revise_post(linkedin_post(), FEEDBACK, self.brief, self.kb, "linkedin", llm)
        self.assertEqual(llm.calls, [])

    def test_tone_feedback_keeps_the_structure_and_the_question_on_its_own_line(self) -> None:
        from tests.test_publish_hype_check import BODY_PARAGRAPHS, QUESTION

        # The model rewrites the tone but glues the question to the last paragraph and the disclaimer to the question.
        warmer = [p.replace("We think", "Honestly, we think") for p in BODY_PARAGRAPHS]
        merged = "\n\n".join(["Ana sold up to 400 templates a month on Etsy.", *warmer[:-1],
                               f"{warmer[-1]} {QUESTION} {DISCLAIMER}"]) + "\n#HR #Templates\n\nCover: She kept her day job\n"
        llm = scripted_llm(merged)

        revised = cp.revise_post(linkedin_post(), "Make the tone warmer and more personal.", self.brief, self.kb,
                                 "linkedin", llm)

        paragraphs = revised.strip().split("\n\n")
        self.assertEqual(paragraphs[-1], "Cover: She kept her day job")  # the cover line stays last
        paragraphs = paragraphs[:-1]
        self.assertEqual(paragraphs[-3], QUESTION)  # the question is its own line
        self.assertEqual(paragraphs[-2], DISCLAIMER)  # then the exact disclaimer
        self.assertEqual(paragraphs[-1], "#HR #Templates")
        self.assertEqual(paragraphs[-4], warmer[-1])  # the reality check is untouched
        self.assertTrue(hc.passed(hc.check_post(revised, "linkedin", self.rules)), hc.check_post(revised, "linkedin", self.rules))
        prompt = llm.calls[0]
        self.assertIn("the closing question ON ITS OWN LINE", prompt)
        self.assertIn("Keep the length between 120 and 200 words", prompt)
        self.assertIn("hook → story → lesson → tip intro and numbered", prompt)

    def test_closing_lines_guard_leaves_a_good_post_alone(self) -> None:
        good = "Hook 1.\n\nStory.\n\nWhat would you try?\n\n" + DISCLAIMER + "\n"
        self.assertEqual(cp.keep_closing_lines(good, DISCLAIMER), good)
        no_disclaimer = "Hook 1.\n\nWhat would you try?\n"
        self.assertEqual(cp.keep_closing_lines(no_disclaimer, DISCLAIMER), no_disclaimer)

    def test_version_labels(self) -> None:
        self.assertEqual(cp.version_label(0), "v1")
        self.assertEqual(cp.version_label(1, 2), "v2b")
        self.assertEqual(cp.version_round("linkedin_v12c.md"), 12)
        self.assertEqual(cp.save_post("x", self.run_dir, "linkedin", 0, 2).name, "linkedin_v2.md")
        with self.assertRaises(FileExistsError):
            cp.save_post("y", self.run_dir, "linkedin", 0, 2)


class StoryAndFactCheckTests(IterateTest):
    def setUp(self) -> None:
        super().setUp()
        (self.tmp / "kb" / "secondary" / "case_studies" / "simi.md").write_text(SIMI_CASE, encoding="utf-8")
        self.items = cp.load_approved_items(self.kb)

    def test_story_follows_the_person_in_the_post(self) -> None:
        def names(post: str) -> list[str]:
            return [i["path"] for i in cp.story_items(BRIEF, self.items, post)]
        self.assertEqual(names("Ana sold 400 templates."), ["secondary/case_studies/ana.md"])
        self.assertEqual(names("Simi sold 150 copies in 30 days."), ["secondary/case_studies/simi.md"])
        self.assertEqual(names("No name here."), ["secondary/case_studies/ana.md"])
        self.assertEqual(names("Simi and Ana both started small."), ["secondary/case_studies/ana.md"])

    def test_fact_check_uses_the_switched_story(self) -> None:
        source = fc.source_text(BRIEF, self.kb, "Simi sold 150 copies in 30 days.")
        self.assertIn("150 copies in 30 days", source)
        self.assertNotIn("400 templates", source)

    def test_fact_checks_of_v1_and_v2_in_the_change_summary(self) -> None:
        llm = scripted_llm(linkedin_post(), linkedin_post(hook=V2_HOOK))
        checker = scripted_llm('[{"n": 1, "supported": true, "reason": "ok"}]',
                               '[{"n": 1, "supported": false, "reason": "merged facts"}]')
        run(self.brief, self.kb, "linkedin", llm, ["f", FEEDBACK, "d"], fact_check_posts=True,
            check_generate=checker)
        changes = self.read("changes_v1_to_v2.md")
        self.assertIn("- v1: fact check", changes)
        self.assertIn("- v2: fact check flagged", changes)
        self.assertIn("merged facts", changes)


class ChangeSummaryTests(unittest.TestCase):
    def test_linkedin_paragraph_changes(self) -> None:
        old = "status: ready\n\n" + linkedin_post()
        new = linkedin_post(hook=V2_HOOK, paragraphs=[p for p in __import__(
            "tests.test_publish_hype_check", fromlist=["BODY_PARAGRAPHS"]).BODY_PARAGRAPHS[:-1]])
        changes = cs.what_changed(old, new, "linkedin", DISCLAIMER)
        self.assertTrue(any(c.startswith("Paragraph 1 changed") and V2_HOOK[:30] in c for c in changes))
        self.assertTrue(any(c.startswith("Removed:") for c in changes))
        self.assertEqual(len(changes), 2)

    def test_same_text_says_no_changes(self) -> None:
        self.assertEqual(cs.what_changed(linkedin_post(), "status: ready\n\n" + linkedin_post(), "linkedin",
                                         DISCLAIMER), ["No changes: the text is the same."])

    def test_instagram_icon_and_text_changes(self) -> None:
        new = instagram_post().replace("Icon: calendar", "Icon: sprout").replace(
            "Ana sold up to 400 templates a month on Etsy.", "Ana sold 400 templates a month.")
        changes = cs.what_changed(instagram_post(), new, "instagram")
        self.assertIn("Slide 1 icon: calendar → sprout", changes)
        self.assertIn('Slide 1 text: "Ana sold 400 templates a month."', changes)


if __name__ == "__main__":
    unittest.main()
