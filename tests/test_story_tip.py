"""Tests for the STORY + PRACTICAL TIP content model (FR-006): playbook approval filter,
pillar + tip in MONITOR and the brief, the post structure in the prompt, and the has_tip check.
LLM mocked, no API calls.

Run: pytest tests
"""

import json
from pathlib import Path
from unittest import mock

from src import content_pipeline as cp
from src import fact_check as fc
from src import hype_check as hc
from src import main as cli
from src.knowledge_base import KnowledgeBase
from src.prompt_templates import load_template
from tests.test_publish_hype_check import (
    BRIEF,
    DISCLAIMER,
    PLAYBOOK,
    QUESTION,
    HypeTest,
    instagram_post,
    linkedin_post,
    scripted_llm,
)

ANA = "secondary/case_studies/ana.md"
STORY_ONLY_LINKEDIN = linkedin_post(paragraphs=[
    "Ana Colak Fustin sold resume templates on Etsy next to her day job. Sales grew slowly over time.",
    "We like this story because it shows the slow part. Nothing about it happened quickly or without effort.",
    "1. Ana had to learn SEO before the first sales came in. It took many evenings.",
    "2. She sold up to 400 templates a month. Competition on Etsy was fierce.",
    "3. Her shop grew slowly. Some months were quiet, and that is normal.",
    "We think the useful lesson is patience with a small, clear product. Testing early saves time later.",
])


def topics_answer(pillar: str = "Find it", tip: str = "Collect the questions people already ask you") -> str:
    return json.dumps([{"title": "Ads took time", "angle": "Ana sold up to 400 templates a month, but had to learn SEO.",
                        "key_fact": "Up to 400 templates a month.", "file": ANA, "pillar": pillar, "tip": tip,
                        "template": "trade_off_card"}])


class PlaybookApprovalTests(HypeTest):
    def set_playbook(self, text: str) -> None:
        (self.tmp / "kb" / "primary" / "playbook.md").write_text(text, encoding="utf-8")

    def paths(self) -> list[str]:
        return [i["path"] for i in cp.load_approved_items(self.kb)]

    def test_approved_playbook_is_loaded(self) -> None:
        self.assertIn("primary/playbook.md", self.paths())
        self.assertEqual(list(cp.playbook_tips(cp.load_approved_items(self.kb))), list(cp.PILLARS))

    def test_draft_playbook_is_not_loaded(self) -> None:
        self.set_playbook(PLAYBOOK.replace("status: approved", "status: draft"))
        self.assertNotIn("primary/playbook.md", self.paths())
        warnings = self.kb.load_collection("primary")["warnings"]
        self.assertIn("Skipped unapproved document: playbook.md", warnings)
        self.assertEqual(cp.playbook_tips(cp.load_approved_items(self.kb)), {})

    def test_playbook_without_status_line_is_not_loaded(self) -> None:
        self.set_playbook(PLAYBOOK.replace("status: approved\n", ""))
        self.assertNotIn("primary/playbook.md", self.paths())

    def test_approved_must_be_the_first_line(self) -> None:
        self.set_playbook("status: draft\n\n<!-- set status: approved when reviewed -->\n" + PLAYBOOK)
        self.assertNotIn("primary/playbook.md", self.paths())

    def test_other_primary_files_keep_loading(self) -> None:
        self.assertIn("primary/brand_guidelines.md", self.paths())  # no status line: always used
        (self.tmp / "kb" / "primary" / "notes.md").write_text("status: draft\n\nidea", encoding="utf-8")
        self.assertNotIn("primary/notes.md", self.paths())  # a status line must say approved

    def test_real_playbook_is_a_draft_until_we_approve_it(self) -> None:
        real = Path(__file__).resolve().parents[1] / "knowledge_base"
        text = (real / "primary" / "playbook.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("status: draft"))
        self.assertNotIn("primary/playbook.md", [i["path"] for i in cp.load_approved_items(KnowledgeBase(real))])

    def test_real_playbook_parses_with_4_to_6_tips_per_pillar_and_no_numbers(self) -> None:
        real = Path(__file__).resolve().parents[1] / "knowledge_base" / "primary" / "playbook.md"
        text = real.read_text(encoding="utf-8").replace("status: draft", "status: approved", 1)
        tips = cp.playbook_tips([{"path": "primary/playbook.md", "text": text}])
        self.assertEqual(list(tips), list(cp.PILLARS))
        for pillar, pillar_tips in tips.items():
            self.assertTrue(4 <= len(pillar_tips) <= 6, pillar)
            self.assertTrue(all(len(t["steps"]) >= 2 for t in pillar_tips), pillar)
        steps = "\n".join(s for ts in tips.values() for t in ts for s in t["steps"])
        self.assertEqual(hc.number_matches(steps), [])  # no figures ("one product" is a word, not a figure)

    def test_playbook_is_not_a_fact_source(self) -> None:
        self.set_playbook(PLAYBOOK + "\n### Tip: Count\n- Try 777 times.\n")
        self.assertNotIn("777", hc.load_rules(self.kb, BRIEF).known_numbers)

    def test_main_stops_before_any_llm_call_without_an_approved_playbook(self) -> None:
        self.set_playbook(PLAYBOOK.replace("status: approved", "status: draft"))
        with mock.patch.object(cli, "generate_text") as llm, mock.patch("builtins.print"):
            with self.assertRaises(SystemExit) as stop:
                cli.main(["--kb", str(self.tmp / "kb"), "--topic", "x"])
        self.assertIn("No approved playbook", str(stop.exception))
        llm.assert_not_called()


class PlaybookParsingTests(HypeTest):
    def test_tips_and_steps(self) -> None:
        tips = cp.playbook_tips(cp.load_approved_items(self.kb))
        self.assertEqual(tips["Find it"][0], {"title": "Collect the questions people already ask you",
                                             "steps": ["Keep a note of every work question colleagues ask you.",
                                                       "Mark the questions that keep coming back."]})

    def test_comments_unknown_pillars_and_empty_tips_are_ignored(self) -> None:
        text = PLAYBOOK + "<!--\n## Find it\n### Tip: hidden\n- no\n-->\n## Other pillar\n### Tip: Not a pillar\n- x\n"
        text += "## Price it\n### Tip: No steps here\n"
        tips = cp.playbook_tips([{"path": "primary/playbook.md", "text": text}])
        titles = [t["title"] for ts in tips.values() for t in ts]
        self.assertNotIn("hidden", titles)
        self.assertNotIn("Not a pillar", titles)
        self.assertNotIn("No steps here", titles)

    def test_find_tip(self) -> None:
        tips = cp.playbook_tips(cp.load_approved_items(self.kb))
        title = "Collect the questions people already ask you"
        for asked in (title, "Tip: " + title, title.upper() + ".", "collect the questions people ask"):
            self.assertEqual(cp.find_tip(tips, "Find it", asked)["title"], title, asked)
        self.assertIsNone(cp.find_tip(tips, "Price it", title))  # right tip, wrong pillar
        self.assertIsNone(cp.find_tip(tips, "Find it", "Build a course"))


class MonitorPillarTests(HypeTest):
    def test_topics_prompt_asks_for_pillar_and_tip(self) -> None:
        llm = scripted_llm(topics_answer())
        cp.suggest_topics(self.kb, llm)
        prompt = llm.calls[0]
        self.assertIn('"pillar": one of [\'Find it\', \'Package it\', \'Price it\', \'Reality check\']', prompt)
        self.assertIn("Pair each case with the best-matching playbook pillar and tip", prompt)
        self.assertIn('Find it: "Collect the questions people already ask you"', prompt)
        self.assertIn("Price it = pricing, costs and selling", prompt)

    def test_suggested_topic_keeps_pillar_and_tip(self) -> None:
        topic = cp.suggest_topics(self.kb, scripted_llm(topics_answer("price IT", "Tip: test the price with real buyers")))[0]
        self.assertEqual(topic["pillar"], "Price it")
        self.assertEqual(topic["tip"], "Test the price with real buyers")

    def test_unknown_pillar_or_tip_becomes_not_stated(self) -> None:
        for pillar, tip in (("Grow it", "Collect the questions people already ask you"), ("Find it", "Hire a coach")):
            topic = cp.suggest_topics(self.kb, scripted_llm(topics_answer(pillar, tip)))[0]
            self.assertEqual((topic["pillar"], topic["tip"]), ("not stated", "not stated"), pillar)
            self.assertEqual(topic["key_fact"], "Up to 400 templates a month.")  # the story is kept


def three_topics(*pillars_tips: tuple[str, str]) -> str:
    facts = ["Up to 400 templates a month.", "She had to learn SEO.", "about $2,500 a month, 116% return on ads."]
    return json.dumps([{"title": f"Topic {n}", "angle": "Ana sold up to 400 templates a month.", "key_fact": fact,
                        "file": ANA, "pillar": pillar, "tip": tip, "template": "trade_off_card"}
                       for n, (fact, (pillar, tip)) in enumerate(zip(facts, pillars_tips), 1)])


FIND = ("Find it", "Collect the questions people already ask you")
PACKAGE = ("Package it", "Start with the smallest useful format")
PRICE = ("Price it", "Test the price with real buyers")
REALITY = ("Reality check", "Protect the time before you start")


class DifferentPillarTests(HypeTest):
    def test_prompt_asks_for_a_different_pillar_per_topic(self) -> None:
        llm = scripted_llm(three_topics(FIND, PACKAGE, PRICE))
        cp.suggest_topics(self.kb, llm)
        self.assertIn("Use a DIFFERENT pillar for every topic", llm.calls[0])

    def test_different_pillars_need_no_extra_call(self) -> None:
        llm = scripted_llm(three_topics(FIND, PACKAGE, PRICE))
        topics = cp.suggest_topics(self.kb, llm)
        self.assertEqual(len(llm.calls), 1)
        self.assertEqual([t["pillar"] for t in topics], ["Find it", "Package it", "Price it"])

    def test_repeated_pillars_are_re_paired_once(self) -> None:
        """Real run J: all three topics got "Reality check"."""
        repair = json.dumps([{"n": 1, "pillar": "Find it", "tip": FIND[1]}, {"n": 2, "pillar": "Price it", "tip": PRICE[1]}])
        llm = scripted_llm(three_topics(REALITY, REALITY, REALITY), repair)
        topics = cp.suggest_topics(self.kb, llm)
        self.assertEqual(len(llm.calls), 2)  # topics + one re-pairing call
        self.assertEqual([t["pillar"] for t in topics], ["Reality check", "Find it", "Price it"])
        self.assertEqual(topics[2]["tip"], PRICE[1])
        self.assertEqual(topics[1]["original_pillar"], "Reality check")
        self.assertEqual([t["key_fact"] for t in topics][1], "She had to learn SEO.")  # story kept
        repair_prompt = llm.calls[1]
        self.assertIn('"Topic 2"', repair_prompt)
        self.assertNotIn('"Topic 1"', repair_prompt)  # the first topic keeps its pillar
        self.assertNotIn("- Reality check:", repair_prompt)  # only free pillars are offered

    def test_failed_re_pairing_keeps_the_pillar_with_a_note(self) -> None:
        bad = json.dumps([{"n": 1, "pillar": "Package it", "tip": PACKAGE[1]}])  # taken by topic 3, not free
        topics = cp.suggest_topics(self.kb, scripted_llm(three_topics(FIND, FIND, PACKAGE), bad))
        self.assertEqual(topics[1]["pillar"], "Find it")
        self.assertIn("same pillar as another topic", topics[1]["pillar_note"])

    def test_two_repairs_cannot_take_the_same_free_pillar(self) -> None:
        both_price = json.dumps([{"n": 1, "pillar": "Price it", "tip": PRICE[1]},
                                 {"n": 2, "pillar": "Price it", "tip": PRICE[1]}])
        topics = cp.suggest_topics(self.kb, scripted_llm(three_topics(FIND, FIND, FIND), both_price))
        self.assertEqual([t["pillar"] for t in topics], ["Find it", "Price it", "Find it"])
        self.assertIn("pillar_note", topics[2])

    def test_not_stated_pillars_are_not_duplicates(self) -> None:
        llm = scripted_llm(three_topics(("Grow it", "x"), ("Grow it", "x"), FIND))
        cp.suggest_topics(self.kb, llm)
        self.assertEqual(len(llm.calls), 1)

    def test_topic_list_shows_the_change(self) -> None:
        topic = {"title": "T", "angle": "a", "key_fact": "k", "source": ANA, "template": "trade_off_card",
                 "pillar": "Find it", "tip": FIND[1], "original_pillar": "Reality check"}
        with mock.patch("builtins.print") as printed:
            cli.show_topics([topic])
        shown = "\n".join(str(c.args[0]) for c in printed.call_args_list)
        self.assertIn("Tip:      Find it — Collect the questions people already ask you  (playbook)", shown)
        self.assertIn("(pillar changed for variety, was: Reality check)", shown)


def write_brief(root: Path, name: str, pillar: str, status: str = "approved") -> None:
    cp.save_output(f"status: {status}\n\n# Brief: {name}\n\n- **Pillar:** {pillar}\n", root / name / "brief.md")


class PillarRotationTests(HypeTest):
    HISTORY = {"Find it": 2, "Package it": 1, "Price it": 0, "Reality check": 3}

    def test_history_from_approved_briefs(self) -> None:
        out = self.tmp / "out"
        write_brief(out, "a", "Reality check")
        write_brief(out, "b", "reality CHECK")
        write_brief(out, "c", "Find it")
        write_brief(out, "d", "Price it", status="draft")  # never approved: not counted
        write_brief(out, "e", "not stated")
        self.assertEqual(cp.pillar_history(out), {"Find it": 1, "Package it": 0, "Price it": 0, "Reality check": 2})
        self.assertEqual(cp.pillar_history(self.tmp / "nothing"), dict.fromkeys(cp.PILLARS, 0))

    def test_preferred_pillars(self) -> None:
        self.assertEqual(cp.preferred_pillars(self.HISTORY, 3), ["Price it", "Package it", "Find it"])
        self.assertEqual(cp.preferred_pillars(None, 3), list(cp.PILLARS))  # no history: as before
        self.assertEqual(cp.preferred_pillars({"Find it": 1, "Package it": 1, "Price it": 0, "Reality check": 1}, 3),
                         ["Price it", "Find it", "Package it", "Reality check"])  # ties are all allowed
        self.assertEqual(cp.preferred_pillars(self.HISTORY, 3, "Find it"), ["Find it"])

    def test_history_makes_the_unused_pillar_come_first(self) -> None:
        llm = scripted_llm(three_topics(FIND, PACKAGE, PRICE))
        topics = cp.suggest_topics(self.kb, llm, history=self.HISTORY)
        self.assertEqual([t["pillar"] for t in topics], ["Price it", "Package it", "Find it"])
        self.assertIn("Pillar rotation: posts so far per pillar (Find it: 2, Package it: 1, Price it: 0, "
                      "Reality check: 3)", llm.calls[0])
        self.assertIn("the least\nused first: Price it, Package it, Find it", llm.calls[0])
        self.assertEqual(len(llm.calls), 1)

    def test_most_used_pillar_is_re_paired_to_the_unused_one(self) -> None:
        repair = json.dumps([{"n": 1, "pillar": "Price it", "tip": PRICE[1]}])
        llm = scripted_llm(three_topics(REALITY, FIND, PACKAGE), repair)
        topics = cp.suggest_topics(self.kb, llm, history=self.HISTORY)
        self.assertEqual([t["pillar"] for t in topics], ["Price it", "Package it", "Find it"])
        self.assertEqual(topics[0]["original_pillar"], "Reality check")
        self.assertIn("- Price it:", llm.calls[1])
        self.assertNotIn("- Reality check:", llm.calls[1])

    def test_pillar_flag_forces_one_pillar(self) -> None:
        repair = json.dumps([{"n": 1, "pillar": "Price it", "tip": PRICE[1]}, {"n": 2, "pillar": "Price it", "tip": PRICE[1]}])
        llm = scripted_llm(three_topics(PRICE, FIND, REALITY), repair)
        topics = cp.suggest_topics(self.kb, llm, history=self.HISTORY, pillar="price it")
        self.assertEqual([t["pillar"] for t in topics], ["Price it"] * 3)
        self.assertIn('every topic uses the pillar "Price it"', llm.calls[0])
        self.assertNotIn("Pillar rotation", llm.calls[0])
        self.assertIn('Give each one the pillar "Price it"', llm.calls[1])

    def test_pillar_flag_on_the_command_line(self) -> None:
        self.assertEqual(cli.build_parser().parse_args(["--pillar", "PRICE IT"]).pillar, "Price it")
        self.assertIsNone(cli.build_parser().parse_args([]).pillar)
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            cli.build_parser().parse_args(["--pillar", "Grow it"])
        with self.assertRaises(ValueError):
            cp.suggest_topics(self.kb, scripted_llm("[]"), pillar="Grow it")

    def test_pick_topics_reads_the_history_and_passes_the_pillar(self) -> None:
        out = self.tmp / "out"
        write_brief(out, "a", "Reality check")
        llm = scripted_llm(three_topics(FIND, PACKAGE, PRICE))
        with mock.patch.object(cp, "OUTPUT_ROOT", out), mock.patch("builtins.input", return_value="q"), \
                mock.patch("builtins.print") as printed:
            cli.pick_topics(self.kb, llm)
        self.assertIn("Use ONLY these pillars this run", llm.calls[0])
        shown = " ".join(str(c.args[0]) for c in printed.call_args_list if c.args)
        self.assertIn("Preferring the least used: Find it, Package it, Price it", shown)
        llm = scripted_llm(three_topics(PRICE, PRICE, PRICE))
        with mock.patch.object(cp, "OUTPUT_ROOT", out), mock.patch("builtins.input", return_value="q"), \
                mock.patch("builtins.print"):
            cli.pick_topics(self.kb, llm, "Price it")
        self.assertIn('every topic uses the pillar "Price it"', llm.calls[0])

    def test_no_history_works_as_today(self) -> None:
        llm = scripted_llm(three_topics(REALITY, FIND, PACKAGE))
        topics = cp.suggest_topics(self.kb, llm, history=dict.fromkeys(cp.PILLARS, 0))
        self.assertEqual([t["pillar"] for t in topics], ["Reality check", "Find it", "Package it"])  # order kept
        self.assertNotIn("Pillar rotation", llm.calls[0])
        self.assertEqual(len(llm.calls), 1)
        self.assertEqual(cp.suggest_topics(self.kb, scripted_llm(three_topics(REALITY, FIND, PACKAGE))),
                         topics)  # no history argument at all: the same


class BriefTipTests(HypeTest):
    def brief(self) -> str:
        return cp.create_brief("Ads took time", self.kb, "trade_off_card", "both", scripted_llm(topics_answer()))

    def test_brief_has_story_fact_source_pillar_tip_and_steps(self) -> None:
        brief = self.brief()
        for expected in ("- **Key fact:** Up to 400 templates a month.", f"- **Source:** {ANA}",
                         "- **Pillar:** Find it", "- **Tip:** Collect the questions people already ask you",
                         "- **Tip source:** primary/playbook.md",
                         "## Tip steps (from the playbook: our advice, not the case)",
                         "- Keep a note of every work question colleagues ask you.",
                         "- The story and its numbers belong to Ana Colak Fustin",
                         'never as something Ana Colak Fustin did'):
            self.assertIn(expected, brief)
        self.assertLess(brief.index("## What didn't work"), brief.index("## Tip steps"))

    def test_brief_without_a_matching_tip_says_not_stated(self) -> None:
        brief = cp.create_brief("Ads took time", self.kb, "trade_off_card", "both",
                                scripted_llm(topics_answer("Find it", "Hire a coach")))
        self.assertIn("- **Pillar:** not stated", brief)
        self.assertIn("- **Tip:** not stated", brief)


class StructureTests(HypeTest):
    def test_templates_follow_the_story_tip_order(self) -> None:
        for name in cp.TEMPLATES:
            text = load_template(name)
            positions = [text.index(f"- {part}:") for part in ("Hook", "Lesson", "Tip", "Reality check", "Close")]
            self.assertEqual(positions, sorted(positions), name)
            self.assertIn("playbook tip", text, name)

    def test_linkedin_format_order(self) -> None:
        fmt = cp.LINKEDIN_FORMAT
        parts = ["<HOOK", "<STORY", "<LESSON", "<TIP INTRO", "1. <STEP", "2. <STEP", "<REALITY CHECK",
                 "<one question", "<the disclaimer>"]
        self.assertEqual([fmt.index(p) for p in parts], sorted(fmt.index(p) for p in parts))

    def test_instagram_slide_roles_in_order(self) -> None:
        fmt = cp.INSTAGRAM_FORMAT
        roles = ["Slide 1 HOOK", "Slide 2 STORY", "Slide 3 LESSON", "Slide 4 TIP", "Slide 5 TIP",
                 "Slide 6 REALITY CHECK", "Slide 7 QUESTION"]
        self.assertEqual([fmt.index(r) for r in roles], sorted(fmt.index(r) for r in roles))

    def test_reality_check_slide_is_6_in_brand_config(self) -> None:
        from src import image_renderer as ir
        brand = ir.load_brand()
        self.assertEqual(brand.theme_for(6), brand.themes["reality"])
        self.assertEqual(brand.theme_for(4), brand.themes["content"])


class HasTipTests(HypeTest):
    def test_linkedin_with_tip_passes(self) -> None:
        result = self.assertCheck(linkedin_post(), "linkedin", "Has a practical tip", True)
        self.assertIn("3 step(s)", result.details)

    def test_story_only_linkedin_fails(self) -> None:
        result = self.assertCheck(STORY_ONLY_LINKEDIN, "linkedin", "Has a practical tip", False)
        self.assertIn("Story only", result.details)

    def test_numbered_story_points_after_a_colon_do_not_count(self) -> None:
        post = STORY_ONLY_LINKEDIN.replace("1. Ana had to learn", "What happened next:\n\n1. Ana had to learn")
        self.assertCheck(post, "linkedin", "Has a practical tip", False)  # steps 2/3 start with She / Her...
        self.assertEqual(hc.tip_steps(post, "linkedin", self.rules.people), [])

    def test_one_step_is_not_enough(self) -> None:
        post = linkedin_post(paragraphs=["Some context here.", "Our tip:", "1. Write down the questions you get.",
                                         "That is all for today."])
        result = self.assertCheck(post, "linkedin", "Has a practical tip", False)
        self.assertIn("found 1 reader step(s)", result.details)

    def test_bullets_and_other_intros_count(self) -> None:
        post = linkedin_post(paragraphs=["Some context.", "Here is how we would start:",
                                         "- Write down the questions you get.\n- Pick the one you answer best."])
        self.assertCheck(post, "linkedin", "Has a practical tip", True)

    def test_instagram_with_tip_slides_passes(self) -> None:
        self.assertCheck(instagram_post(), "instagram", "Has a practical tip", True)

    def test_story_only_instagram_fails(self) -> None:
        post = instagram_post().replace("Our tip, step 1: ", "").replace("Step 2: ", "")
        self.assertCheck(post, "instagram", "Has a practical tip", False)

    def test_instagram_step_naming_the_person_does_not_count(self) -> None:
        post = instagram_post().replace("Step 2: Share one simple template", "Step 2: Ana shared one simple template")
        result = self.assertCheck(post, "instagram", "Has a practical tip", False)
        self.assertIn("found 1 reader step(s)", result.details)

    def test_step_label_in_the_headline_counts(self) -> None:
        """Real run: gpt-4o wrote "Slide 4: Our Tip, Step 1: Plan Time" with the action in the text."""
        post = instagram_post().replace("Slide 4: List the questions you get", "Slide 4: Our Tip, Step 1: Plan Time")
        post = post.replace("Our tip, step 1: Write down", "Write down").replace(
            "Slide 5: Test one small template", "Slide 5: Step 2: Simplify Tasks").replace("Step 2: Share", "Share")
        self.assertEqual(hc.tip_steps(post, "instagram", self.rules.people),
                         ["Plan Time Write down the work questions colleagues ask you.",
                          "Simplify Tasks Share one simple template with a few colleagues first."])
        self.assertCheck(post, "instagram", "Has a practical tip", True)

    def test_two_steps_in_one_slide_count(self) -> None:
        post = instagram_post().replace("Our tip, step 1: Write down the work questions colleagues ask you.",
                                        "Ana kept notes.").replace(
            "Step 2: Share one simple template with a few colleagues first.",
            "Step 1: Write down the questions. Step 2: Share one template.")
        self.assertEqual(hc.tip_steps(post, "instagram"), ["Write down the questions.", "Share one template."])

    def test_step_labels_are_not_numbers_to_ground(self) -> None:
        post = instagram_post().replace("Step 2:", "Step 9:")
        self.assertCheck(post, "instagram", "Numbers grounded in KB", True)
        self.assertNotIn("Our tip, step 1: Write down the work questions colleagues ask you.",
                         fc.sentences_with_numbers(instagram_post(), DISCLAIMER))

    def test_tip_steps_are_not_fact_checked(self) -> None:
        """Real run: "Step 2: ... Simplify that one first." was flagged against the case ("one" is a number word)."""
        post = instagram_post().replace("Share one simple template with a few colleagues first.",
                                        "Find the slowest task. Simplify that one first.")
        checked = fc.sentences_with_numbers(post, DISCLAIMER)
        self.assertNotIn("Simplify that one first.", checked)
        self.assertIn("Ana sold up to 400 templates a month on Etsy.", checked)  # the story still is
        linkedin = linkedin_post().replace("1. Start with one template", "1. Start with one template")
        self.assertFalse(any(s.startswith("Start with one template") for s in fc.sentences_with_numbers(linkedin)))

    def test_tip_slide_headlines_are_not_fact_checked(self) -> None:
        """Real run L: the tip headline "Solve One Problem First" was flagged ("One" is a number word)."""
        post = instagram_post().replace("Slide 5: Test one small template", "Slide 5: Solve One Problem First")
        checked = fc.sentences_with_numbers(post, DISCLAIMER)
        self.assertNotIn("Solve One Problem First", checked)
        story = instagram_post().replace("Slide 2: Lesson number two", "Slide 2: One shop, many evenings")
        self.assertIn("One shop, many evenings", fc.sentences_with_numbers(story, DISCLAIMER))  # story titles still are

    def test_tip_marker_is_platform_specific(self) -> None:
        brief = cp.save_output(BRIEF, self.tmp / "run" / "brief.md")
        insta, linked = scripted_llm(instagram_post()), scripted_llm(linkedin_post())
        cp.publish_post(brief, self.kb, "instagram", insta)
        cp.publish_post(brief, self.kb, "linkedin", linked)
        self.assertIn("map onto the 7 slides", insta.calls[0])
        self.assertNotIn('"Our tip, if you want to try this:"', insta.calls[0])
        self.assertIn('"Our tip, if you want to try this:"', linked.calls[0])
        self.assertNotIn("map onto the 7 slides", linked.calls[0])

    def test_story_only_post_is_retried_with_the_tip_fix(self) -> None:
        run_dir = self.tmp / "out" / "run"
        brief = cp.save_output(BRIEF, run_dir / "brief.md")
        llm = scripted_llm(STORY_ONLY_LINKEDIN, linkedin_post())
        with mock.patch("builtins.print"):
            ready = cli.publish_and_check(brief, self.kb, "linkedin", llm, images=False)
        self.assertEqual([p.name for p in ready], ["linkedin_v1b.md"])
        self.assertIn("Has a practical tip (has_tip)", llm.calls[1])
        self.assertIn("Story only", llm.calls[1])
        self.assertIn("Has a practical tip (has_tip) | FAIL", (run_dir / "hype_report.md").read_text())
        self.assertIn(QUESTION, linkedin_post())
