"""Tests for IMAGES (FR-006): src/image_renderer.py, slide design v2. No API calls, no LLM.

Run: pytest tests
"""

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

from src import hype_check as hc
from src import image_renderer as ir
from src import main as cli
from tests.test_publish_hype_check import (
    BRIEF,
    DISCLAIMER,
    instagram_post,
    linkedin_post,
    make_kb,
    scripted_llm,
)

HOOK = "Ana sold up to 400 templates a month on Etsy."
GREEN, TERRACOTTA, CREAM, NEAR_BLACK = "#2F4A3A", "#C4673F", "#F4EDE4", "#1E1E1E"


def rgb(hex_colour: str) -> tuple[int, int, int]:
    return tuple(int(hex_colour.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def ready(text: str) -> str:
    return "status: ready\n\n" + text


class DrawnText:
    """Records every string drawn with ImageDraw.text (with its y and fill) while active."""

    def __init__(self) -> None:
        self.calls: list[tuple[float, str, object]] = []
        self._original = ImageDraw.ImageDraw.text

    def __enter__(self) -> "DrawnText":
        original, calls = self._original, self.calls

        def spy(draw, xy, text, *args, **kwargs):
            calls.append((xy[1], text, kwargs.get("fill")))
            return original(draw, xy, text, *args, **kwargs)

        self._patch = mock.patch.object(ImageDraw.ImageDraw, "text", spy)
        self._patch.start()
        return self

    def __exit__(self, *exc) -> None:
        self._patch.stop()

    @property
    def lines(self) -> list[str]:
        """Pieces drawn at the same y (a line split into number / text segments) joined back."""
        lines: list[str] = []
        last_y = None
        for y, text, _ in self.calls:
            if y == last_y:
                lines[-1] += text
            else:
                lines.append(text)
            last_y = y
        return lines

    def joined(self) -> str:
        return " ".join(" ".join(self.lines).split())

    def fill_of(self, text: str) -> object:
        return next(fill for _, t, fill in self.calls if t == text)


class RendererTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.run = self.tmp / "run"
        self.run.mkdir()
        self.brand = ir.load_brand()
        self.kb = make_kb(self.tmp / "kb")
        self.rules = hc.load_rules(self.kb, BRIEF)  # known numbers: 400, 2500, 116, 14, ...

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, name: str, text: str) -> Path:
        path = self.run / name
        path.write_text(text, encoding="utf-8")
        return path

    def slides(self, **changes: tuple[str, str, str]) -> list[tuple[str, str, str]]:
        """The sample carousel's (title, text, visual) per slide, with some slides replaced."""
        parsed = ir.instagram_slides(instagram_post(), DISCLAIMER)
        base = [(s["title"], s["body"] + (" " + s["disclaimer"] if s["disclaimer"] else ""), s["visual"])
                for s in parsed]
        for key, value in changes.items():
            base[int(key.removeprefix("s")) - 1] = value
        return base

    def slide(self, number: int, title: str, body: str, disclaimer: str = "") -> dict:
        return {"number": number, "title": title, "body": body, "disclaimer": disclaimer, "visual": ""}


class InstagramTests(RendererTest):
    def test_seven_pngs_with_the_right_size(self) -> None:
        paths = ir.render_instagram(self.write("instagram_v1.md", ready(instagram_post())), self.rules, self.brand)
        self.assertEqual([p.name for p in paths], [f"slide_0{i}.png" for i in range(1, 8)])
        for path in paths:
            self.assertEqual(path.parent, self.run / "slides")
            with Image.open(path) as img:
                self.assertEqual(img.size, (1080, 1350))

    def test_refuses_a_post_that_is_not_ready(self) -> None:
        for name, text in (("instagram_v1.md", "status: failed\n\n" + instagram_post()),
                           ("instagram_v2.md", "status: draft\n\n" + instagram_post()),
                           ("instagram_v3.md", instagram_post()),  # no status line at all
                           ("instagram_v4.md", "# status: ready\n\n" + instagram_post())):
            with self.assertRaises(ir.PostNotReadyError, msg=name):
                ir.render_instagram(self.write(name, text), self.rules, self.brand)
        self.assertFalse((self.run / "slides").exists())

    def test_disclaimer_on_slide_7(self) -> None:
        slides = ir.instagram_slides(instagram_post(), DISCLAIMER)
        self.assertEqual(slides[6]["disclaimer"], DISCLAIMER)
        self.assertEqual([s["disclaimer"] for s in slides[:6]], [""] * 6)
        with DrawnText() as drawn:
            ir.render_slide(slides[6], self.brand)
        self.assertIn(DISCLAIMER, drawn.joined())
        self.assertIn("7/7", drawn.lines)

    def test_slide_7_without_disclaimer_is_refused(self) -> None:
        post = instagram_post(self.slides(s7=("One small next step", "Test one template first.", "A desk")))
        with self.assertRaises(ValueError):
            ir.instagram_slides(post, DISCLAIMER)

    def test_words_copied_exactly_and_visual_not_drawn(self) -> None:
        post = instagram_post(self.slides(s2=("**What it cost**", "She had to learn *SEO*, and it took evenings.",
                                              "Anonymous hands typing")))
        slide = ir.instagram_slides(post, DISCLAIMER)[1]
        with DrawnText() as drawn:
            ir.render_slide(slide, self.brand)
        text = drawn.joined()
        self.assertIn("What it cost She had to learn SEO, and it took evenings.", text)  # only ** and * dropped
        self.assertNotIn("Anonymous hands", text)
        self.assertNotIn("Visual", text)
        self.assertIn("The Know How", text)
        self.assertIn("Grow what you know", text)
        self.assertIn("2/7", drawn.lines)

    def test_visual_notes_saved(self) -> None:
        ir.render_instagram(self.write("instagram_v1.md", ready(instagram_post())), self.rules, self.brand)
        notes = (self.run / "slides" / "visual_notes.md").read_text(encoding="utf-8")
        for visual in ("A desk with notes", "Anonymous hands typing", "A simple product mock-up"):
            self.assertIn(visual, notes)
        self.assertEqual(len(re.findall(r"^- \*\*Slide \d", notes, re.MULTILINE)), 7)

    def test_long_text_wraps_without_overflow(self) -> None:
        long_body = ("Responsibilities interconnected organisational understanding notwithstanding "
                     "extraordinarily comprehensive documentation requirements, she kept going every evening "
                     "after work for months and months.")  # 25 words, long ones
        title = "Extraordinarily comprehensive documentation requirements"
        width = ir.SLIDE_SIZE[0] - 2 * ir.MARGIN
        blocks = ir.fit_blocks([ir.Spec(title, self.brand.fonts["headline"], ir.TITLE_SIZES, 1.12, 44),
                                ir.Spec(long_body, self.brand.fonts["body"], ir.BODY_SIZES, 1.38, 0)],
                               width, ir.SLIDE_SIZE[1] - ir.CONTENT_TOP - ir.FOOTER_SPACE)
        self.assertGreater(len(blocks[1].lines), 3)  # it wrapped
        for block in blocks:
            for line in block.lines:
                self.assertLessEqual(block.font.getlength(line), width, line)
        self.assertEqual(" ".join(blocks[1].lines).split(), long_body.split())  # no word lost or changed
        self.assertGreaterEqual(blocks[1].font.size, ir.BODY_SIZES[1])

        img = ir.render_slide(self.slide(3, title, long_body), self.brand)
        right_margin = img.crop((ir.SLIDE_SIZE[0] - ir.MARGIN + 4, ir.CONTENT_TOP, ir.SLIDE_SIZE[0],
                                 ir.SLIDE_SIZE[1] - ir.FOOTER_SPACE))
        colours = {c for _, c in right_margin.getcolors(maxcolors=1 << 16)}
        self.assertEqual(colours, {rgb(CREAM)})  # nothing drawn in the margin

    def test_too_long_text_raises_instead_of_shrinking(self) -> None:
        with self.assertRaises(ir.TextDoesNotFitError) as ctx:
            ir.render_slide(self.slide(5, "Too much", "word " * 220), self.brand)
        self.assertIn("36px", str(ctx.exception))

        post = instagram_post(self.slides(s5=("Too much", "word " * 220, "A desk")))
        with self.assertRaises(ir.TextDoesNotFitError):
            ir.render_instagram(self.write("instagram_v1.md", ready(post)), self.rules, self.brand)
        self.assertFalse(list(self.run.glob("slides/*.png")))  # nothing half-written

    def test_word_wider_than_slide_raises(self) -> None:
        with self.assertRaises(ir.TextDoesNotFitError):
            ir.render_slide(self.slide(2, "Link", "x" * 80), self.brand)


class DesignV2Tests(RendererTest):
    def test_slide_backgrounds_alternate(self) -> None:
        paths = ir.render_instagram(self.write("instagram_v1.md", ready(instagram_post())), self.rules, self.brand)
        expected = [GREEN, CREAM, CREAM, CREAM, CREAM, TERRACOTTA, GREEN]  # reality check: slide 6
        for path, colour in zip(paths, expected):
            with Image.open(path) as img:
                self.assertEqual(img.getpixel((5, 5)), rgb(colour), path.name)

    def test_text_colours_per_theme(self) -> None:
        cases = {1: CREAM, 2: NEAR_BLACK, 6: CREAM, 7: CREAM}
        for number, colour in cases.items():
            with DrawnText() as drawn:
                ir.render_slide(self.slide(number, "Her day job", "She had to learn SEO.",
                                           DISCLAIMER if number == 7 else ""), self.brand)
            self.assertEqual(drawn.fill_of("Her day job"), colour, f"slide {number}")

    def test_typography(self) -> None:
        self.assertEqual((ir.COVER_TITLE_SIZES[0], ir.TITLE_SIZES[0], ir.BODY_SIZES[0], ir.PROOF_SIZE), (110, 80, 44, 30))
        self.assertEqual(self.brand.fonts["headline"].name, "Inter-ExtraBold.ttf")
        self.assertEqual(self.brand.fonts["body"].name, "Inter-Medium.ttf")
        blocks = ir.fit_blocks([ir.Spec("Short title", self.brand.fonts["headline"], ir.COVER_TITLE_SIZES, 1.1, 0)],
                               888, 900)
        self.assertEqual(blocks[0].font.size, 110)  # full size when there is room


class DesignV3Tests(RendererTest):
    """Slide design v3: words-first headlines, no hero number, numbers once, at most one accent."""

    def test_no_hero_block(self) -> None:
        self.assertFalse(hasattr(ir, "hero_number"))
        self.assertFalse(hasattr(ir, "HERO_SIZES"))
        self.assertNotIn("hero", {f for f in ir.Spec.__dataclass_fields__})
        self.assertNotIn("number_box", {f for f in ir.Theme.__dataclass_fields__})

    def test_number_drawn_once_at_body_size(self) -> None:
        body = "She made about $2,500 a month after more than a year."
        with DrawnText() as drawn:
            ir.render_slide(self.slide(3, "The first year was slow", body), self.brand, self.rules.known_numbers)
        self.assertEqual([t for _, t, _ in drawn.calls].count("$2,500"), 1)  # in the sentence only
        self.assertIn(body, drawn.joined())  # the sentence is complete and unchanged
        y_number = next(y for y, t, _ in drawn.calls if t == "$2,500")
        self.assertTrue(any(y == y_number and t.startswith("She made") for y, t, _ in drawn.calls))  # same line

    def test_max_one_number_per_slide_in_the_sample_carousel(self) -> None:
        with DrawnText() as drawn:
            ir.render_instagram(self.write("instagram_v1.md", ready(instagram_post())), self.rules, self.brand)
        per_slide: dict[int, list[str]] = {}
        slide = 0
        for _, text, _ in drawn.calls:
            if text.endswith("/7"):  # the "n/7" label starts a new slide; it is not content
                slide = int(text.split("/")[0])
                continue
            per_slide.setdefault(slide, []).extend(m.group(0).strip() for m in hc.number_matches(text))
        for number, found in per_slide.items():
            self.assertEqual(len(found), len(set(found)), f"slide {number}: {found}")

    def test_one_subtle_accent_and_no_box(self) -> None:
        body = "She sold up to 400 templates a month and made about $2,500."
        with DrawnText() as drawn:
            img = ir.render_slide(self.slide(3, "Sales came slowly", body), self.brand)
        self.assertEqual(drawn.fill_of("400"), TERRACOTTA)  # the one accent: terracotta text on cream
        second = [fill for _, t, fill in drawn.calls if "$2,500" in t]
        self.assertEqual(second, [NEAR_BLACK])  # the second number: plain text, drawn once
        with DrawnText() as drawn:
            img = ir.render_slide(self.slide(1, "She kept her day job", "Ana sold up to 400 templates."), self.brand)
        self.assertEqual(drawn.fill_of("400"), CREAM)  # on green: no accent, no box
        accent_bar = img.getpixel((ir.MARGIN + 40, ir.MARGIN + 5))
        body_area = img.crop((0, ir.CONTENT_TOP, ir.SLIDE_SIZE[0], ir.SLIDE_SIZE[1] - ir.FOOTER_SPACE))
        self.assertEqual(accent_bar, rgb(TERRACOTTA))  # the palette bar stays
        self.assertNotIn(rgb(TERRACOTTA), {c for _, c in body_area.getcolors(maxcolors=1 << 20)})  # no box

    def test_step_label_is_not_the_accent(self) -> None:
        """Real run K v2: the accent landed on the "1" of "Our tip, step 1:"."""
        self.assertEqual(ir.segments("Our tip, step 1: Search where they buy."),
                         [("Our tip, step 1: Search where they buy.", False)])
        with DrawnText() as drawn:
            ir.render_slide(self.slide(4, "Check what exists", "Step 2: Compare 400 listings."), self.brand)
        self.assertEqual(drawn.fill_of("400"), TERRACOTTA)  # the real number gets the accent
        self.assertFalse(any(t == "2" for _, t, _ in drawn.calls))

    def test_headline_numbers_are_not_accented(self) -> None:
        with DrawnText() as drawn:
            ir.render_slide(self.slide(3, "Sales after 14 months", "She kept her day job."), self.brand)
        self.assertEqual(drawn.fill_of("Sales after 14 months"), NEAR_BLACK)

    def test_proof_line_small_and_quiet_at_the_bottom(self) -> None:
        slide = {**self.slide(2, "She kept her day job", "Ana sold templates on Etsy."),
                 "proof": "Up to 400 templates a month · 116% ROI"}
        with DrawnText() as drawn:
            ir.render_slide(slide, self.brand)
        y_proof = next(y for y, t, _ in drawn.calls if t == slide["proof"])
        y_body = next(y for y, t, _ in drawn.calls if t.startswith("Ana sold"))
        self.assertGreater(y_proof, y_body)
        self.assertEqual(drawn.fill_of(slide["proof"]), NEAR_BLACK)  # quiet: text colour, no accent
        too_long = {**slide, "proof": "x" * 70}
        with self.assertRaises(ir.TextDoesNotFitError):
            ir.render_slide(too_long, self.brand)

    def test_proof_line_read_from_the_post(self) -> None:
        post = instagram_post().replace("Visual: Anonymous hands typing", "Visual: Anonymous hands typing\nProof: 116% ROI", 1)
        slides = ir.instagram_slides(post, DISCLAIMER)
        self.assertEqual(slides[1]["proof"], "116% ROI")
        self.assertNotIn("Proof", slides[1]["body"])

    def test_content_is_vertically_centred(self) -> None:
        img = ir.render_slide(self.slide(2, "Still at her day job", "She had to learn SEO."), self.brand)
        top, bottom = ir.CONTENT_TOP, ir.SLIDE_SIZE[1] - ir.FOOTER_SPACE
        area = img.crop((0, top, ir.SLIDE_SIZE[0], bottom))
        background = Image.new("RGB", area.size, rgb(CREAM))
        from PIL import ImageChops
        box = ImageChops.difference(area, background).getbbox()
        gap_above, gap_below = box[1], area.height - box[3]
        self.assertLess(abs(gap_above - gap_below), 60, (gap_above, gap_below))

    def test_contrast_of_project_palette(self) -> None:
        self.assertGreater(ir.contrast(CREAM, GREEN), 8)
        self.assertGreater(ir.contrast(NEAR_BLACK, CREAM), 14)
        self.assertGreaterEqual(ir.contrast(CREAM, TERRACOTTA), ir.WCAG_AA)
        self.assertLess(ir.contrast(TERRACOTTA, GREEN), ir.WCAG_AA)  # why green slides have no number accent
        self.assertEqual(ir.WCAG_AA, 3.0)  # all text is 24px or larger (WCAG "large text")
        for theme in self.brand.themes.values():
            self.assertEqual(ir.check_contrast(theme), [], theme.name)


class IconTests(RendererTest):
    def slide_with_icon(self, number: int, icon: str) -> dict:
        return {**self.slide(number, "Her day job", "She had to learn SEO.",
                             DISCLAIMER if number == 7 else ""), "icon": icon}

    def test_icon_drawn_above_headline_in_theme_colour(self) -> None:
        glyph = self.brand.icons["calendar"]
        for number, colour in {1: CREAM, 2: TERRACOTTA, 6: CREAM, 7: CREAM}.items():
            with DrawnText() as drawn:
                ir.render_slide(self.slide_with_icon(number, "calendar"), self.brand)
            self.assertEqual(drawn.fill_of(glyph), colour, f"slide {number}")
            y_icon = next(y for y, t, _ in drawn.calls if t == glyph)
            y_title = next(y for y, t, _ in drawn.calls if t == "Her day job")
            self.assertLess(y_icon, y_title)

    def test_unknown_or_missing_icon_is_not_drawn(self) -> None:
        for icon in ("rocket", ""):
            with DrawnText() as drawn:
                ir.render_slide(self.slide_with_icon(2, icon), self.brand)
            self.assertFalse(any(t in self.brand.icons.values() for _, t, _ in drawn.calls), icon)

    def test_icons_from_post_rendered_and_noted(self) -> None:
        ir.render_instagram(self.write("instagram_v1.md", ready(instagram_post())), self.rules, self.brand)
        notes = (self.run / "slides" / "visual_notes.md").read_text(encoding="utf-8")
        self.assertIn("(icon: calendar)", notes)
        self.assertIn("(icon: footprints)", notes)

    def test_every_allowed_icon_has_a_distinct_glyph(self) -> None:
        from PIL import ImageFont
        font = ImageFont.truetype(str(self.brand.icon_font), 96)
        shapes = set()
        for name, glyph in self.brand.icons.items():
            mask = font.getmask(glyph)
            self.assertIsNotNone(mask.getbbox(), name)  # not an empty glyph
            shapes.add(bytes(mask))
        self.assertEqual(len(shapes), len(self.brand.icons))  # no two names share a glyph (or .notdef)

    def test_allowlist_is_brand_safe_and_matches_guidelines(self) -> None:
        names = set(self.brand.icons)
        self.assertEqual(len(names), 20)
        for banned in ("user", "person", "trophy", "rocket", "clock", "banknote", "dollar", "coin", "euro"):
            self.assertFalse([n for n in names if banned in n], banned)
        guidelines = (ir.PROJECT_ROOT / "knowledge_base/primary/brand_guidelines.md").read_text(encoding="utf-8")
        line = next(line for line in guidelines.splitlines() if line.startswith("- **Icons:**"))
        listed = set(re.search(r"only these: (.+?)\.", line).group(1).split(", "))
        self.assertEqual(listed, names)
        self.assertTrue((ir.PROJECT_ROOT / "assets/icons/LICENSE").exists())

    def test_unreadable_icon_colour_is_refused(self) -> None:
        data = json.loads(ir.BRAND_PATH.read_text(encoding="utf-8"))
        data["themes"]["content"]["icon"] = "cream"  # cream on cream
        path = self.tmp / "brand.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError) as ctx:
            ir.load_brand(path)
        self.assertIn("content: icon #F4EDE4 on background #F4EDE4", str(ctx.exception))


class LinkedinTests(RendererTest):
    def test_cover_from_the_cover_headline(self) -> None:
        post = self.write("linkedin_v1b.md", ready(linkedin_post(hook=HOOK, cover="She kept her day job")))
        with DrawnText() as drawn:
            path = ir.render_linkedin(post, self.rules, self.brand)
        self.assertEqual(path, self.run / "linkedin_cover.png")
        with Image.open(path) as img:
            self.assertEqual(img.size, (1200, 1200))
            self.assertEqual(img.getpixel((5, 5)), rgb(GREEN))
        lines = drawn.lines[1:]  # after the footer line (logo + tagline), drawn first
        self.assertEqual(" ".join(lines), "She kept her day job")  # the short headline only
        self.assertNotIn(HOOK, drawn.joined())  # not the first sentences of the post
        self.assertNotIn("SEO", drawn.joined())

    def test_cover_falls_back_to_the_hook_for_older_posts(self) -> None:
        post = self.write("linkedin_v1b.md", ready(linkedin_post(hook=HOOK, cover=None)))
        with DrawnText() as drawn:
            ir.render_linkedin(post, self.rules, self.brand)
        self.assertIn(HOOK, drawn.joined())
        self.assertEqual(len([t for _, t, _ in drawn.calls if "400" in t]), 1)  # the number once

    def test_cover_refuses_post_that_is_not_ready(self) -> None:
        post = self.write("linkedin_v1.md", "status: failed\n\n" + linkedin_post())
        with self.assertRaises(ir.PostNotReadyError):
            ir.render_linkedin(post, self.rules, self.brand)
        self.assertFalse((self.run / "linkedin_cover.png").exists())


class BrandConfigTests(RendererTest):
    def custom_brand(self, change) -> Path:
        data = json.loads(ir.BRAND_PATH.read_text(encoding="utf-8"))
        change(data)
        path = self.tmp / "brand.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_colours_read_from_brand_json(self) -> None:
        def change(data):
            data["colours"]["green"]["hex"] = "#123456"
            data["colours"]["terracotta"]["hex"] = "#8B2E0F"
        brand = ir.load_brand(self.custom_brand(change))
        img = ir.render_cover(HOOK, brand)
        self.assertEqual(img.getpixel((5, 5)), (0x12, 0x34, 0x56))
        self.assertEqual(img.getpixel((ir.MARGIN + 40, ir.MARGIN + 5)), (0x8B, 0x2E, 0x0F))  # accent bar
        slide6 = ir.render_slide(self.slide(6, "Still at her day job", "She had to learn SEO."), brand)
        self.assertEqual(slide6.getpixel((5, 5)), (0x8B, 0x2E, 0x0F))

    def test_unreadable_colours_are_refused(self) -> None:
        def change(data):  # terracotta numbers straight on green: 2.48:1
            data["themes"]["cover"]["number"] = "terracotta"
        with self.assertRaises(ValueError) as ctx:
            ir.load_brand(self.custom_brand(change))
        self.assertIn("cover: number #C4673F on background #2F4A3A is 2.48:1", str(ctx.exception))

    def test_project_brand_json_matches_brand_guidelines(self) -> None:
        data = json.loads(ir.BRAND_PATH.read_text(encoding="utf-8"))
        guidelines = (ir.PROJECT_ROOT / "knowledge_base/primary/brand_guidelines.md").read_text(encoding="utf-8")
        section = guidelines.split("## Visual identity", 1)[1].split("\n## ", 1)[0]
        for colour in data["colours"].values():
            self.assertIn(f"{colour['hex']}", section)
        self.assertIn(data["logo_text"], section)
        self.assertIn(data["tagline"], section)
        self.assertTrue(all(path.exists() for path in self.brand.fonts.values()))
        self.assertTrue((ir.PROJECT_ROOT / "assets/fonts/OFL.txt").exists())

    def test_missing_font_is_a_clear_error(self) -> None:
        def change(data):
            data["font"]["body"] = "assets/fonts/Nope.ttf"
        with self.assertRaises(FileNotFoundError):
            ir.load_brand(self.custom_brand(change))


class CliAndFlowTests(RendererTest):
    def test_standalone_cli(self) -> None:
        post = self.write("instagram_v1.md", ready(instagram_post()))
        with mock.patch("builtins.print") as printed:
            self.assertEqual(ir.main([str(post), "--kb", str(self.kb.root)]), 0)
        self.assertEqual(printed.call_count, 7)
        failed = self.write("linkedin_v1.md", "status: failed\n\n" + linkedin_post())
        with mock.patch("builtins.print"):
            self.assertEqual(ir.main([str(failed), "--kb", str(self.kb.root)]), 1)

    def test_flow_renders_after_ready_and_no_images_skips(self) -> None:
        llm = mock.Mock(side_effect=lambda p: instagram_post() if "Instagram carousel" in p else linkedin_post())
        brief = self.run / "brief.md"
        brief.write_text(BRIEF, encoding="utf-8")
        with mock.patch("builtins.print"):
            cli.publish_and_check(brief, self.kb, "both", llm, images=False)
        self.assertFalse((self.run / "slides").exists())
        self.assertFalse((self.run / "linkedin_cover.png").exists())

        run2 = self.tmp / "run2"
        run2.mkdir()
        (run2 / "brief.md").write_text(BRIEF, encoding="utf-8")
        with mock.patch("builtins.print"):
            cli.publish_and_check(run2 / "brief.md", self.kb, "both", llm)
        self.assertEqual(len(list((run2 / "slides").glob("slide_*.png"))), 7)
        self.assertTrue((run2 / "linkedin_cover.png").exists())

    def test_failed_post_gets_no_images(self) -> None:
        (self.run / "brief.md").write_text(BRIEF, encoding="utf-8")
        llm = scripted_llm(linkedin_post(hook="She sold 5,000 templates."))
        with mock.patch("builtins.input", side_effect=["q"]), mock.patch("builtins.print"):
            cli.publish_and_check(self.run / "brief.md", self.kb, "linkedin", llm)
        self.assertFalse((self.run / "linkedin_cover.png").exists())

    def test_images_flag(self) -> None:
        self.assertFalse(cli.build_parser().parse_args(["--no-images"]).images)
        self.assertTrue(cli.build_parser().parse_args([]).images)


if __name__ == "__main__":
    unittest.main()
