"""IMAGES (FR-006): render a ready post as branded, text-only PNGs with Pillow. No LLM.

- Instagram post (status: ready) -> slides/slide_01.png … slide_07.png (1080x1350)
  + slides/visual_notes.md (the "Visual:" ideas, for later photos; never drawn).
- LinkedIn post (status: ready)  -> linkedin_cover.png (1200x1200) from the hook line.

Design v3 (words-first): slide themes (green cover and closing slide, terracotta
reality check on slide 6, cream content slides), ExtraBold word headlines, content
centred vertically. Numbers are never shown big: a number appears once, at normal
size, in the slide text, with at most one subtle accent per slide (terracotta text,
no box). An optional small "proof line" ("Proof:" in the post, numbers from the case
file) sits quietly at the bottom. Colours, themes and fonts come from config/brand.json;
every text colour is checked against its background (WCAG AA) when the file is loaded.

Words on the images are copied exactly from the approved post (only markdown
markers like ** are dropped), so the hype check still covers them.

Standalone:
    python -m src.image_renderer outputs/<run>/instagram_v1.md
    python -m src.image_renderer outputs/<run>/linkedin_v1b.md
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .content_pipeline import READY_STATUS, version_round
from .hype_check import STEP_LABEL, Rules, number_matches, split_cover, split_instagram

from .brand_config import BRAND_PATH, PROJECT_ROOT
SLIDE_SIZE = (1080, 1350)  # Instagram portrait
COVER_SIZE = (1200, 1200)  # LinkedIn
SLIDE_COUNT = 7
MARGIN = 96

# Font sizes in px: (largest tried, smallest allowed). Below the minimum we raise instead of shrinking.
COVER_TITLE_SIZES = (110, 80)
TITLE_SIZES = (80, 60)
ICON_SIZES = (96, 72)
BODY_SIZES = (44, 36)
DISCLAIMER_SIZES = (34, 30)
PROOF_SIZE = 30
HOOK_SIZES = (88, 60)
FOOTER_SIZE = 28
LABEL_SIZE = 30
HEADLINE_SPACING = 1.12
BODY_SPACING = 1.38

# WCAG: text of 24px or more counts as "large"; AA needs 3:1 for large text, 4.5:1 otherwise.
SMALLEST_TEXT_PX = min(FOOTER_SIZE, LABEL_SIZE, DISCLAIMER_SIZES[1], BODY_SIZES[1], PROOF_SIZE)
WCAG_AA = 3.0 if SMALLEST_TEXT_PX >= 24 else 4.5

CONTENT_TOP = MARGIN + 80                 # below the accent bar and slide number
FOOTER_SPACE = MARGIN + FOOTER_SIZE + 56  # reserved at the bottom


class PostNotReadyError(ValueError):
    """The post's first line is not `status: ready`: it is never rendered."""


class TextDoesNotFitError(ValueError):
    """The text cannot fit at a readable size: shorten the post instead of shrinking the font."""


@dataclass
class Theme:
    name: str
    background: str
    text: str
    number: str  # the one accented number per slide (same as text = no accent)
    accent: str
    icon: str


@dataclass
class Brand:
    themes: dict[str, Theme]
    slide_themes: dict[str, str]
    cover_theme: str
    fonts: dict[str, Path]
    logo_text: str
    tagline: str
    icon_font: Path | None = None
    icons: dict[str, str] | None = None  # allowed icon name -> glyph

    def theme_for(self, slide_number: int) -> Theme:
        return self.themes[self.slide_themes.get(str(slide_number), self.slide_themes["default"])]


# ----------------------------------------------------------------- brand + contrast


def _luminance(hex_colour: str) -> float:
    channels = [int(hex_colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two hex colours (1.0 to 21.0)."""
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def check_contrast(theme: Theme) -> list[str]:
    """Pairs in a theme below WCAG AA (3:1 for large text, which is all our text)."""
    pairs = [("text", theme.text, "background", theme.background)]
    pairs.append(("number", theme.number, "background", theme.background))
    pairs.append(("icon", theme.icon, "background", theme.background))  # graphics: WCAG 1.4.11, 3:1
    return [f"{theme.name}: {fg} {fg_hex} on {bg} {bg_hex} is {contrast(fg_hex, bg_hex):.2f}:1 "
            f"(WCAG AA needs {WCAG_AA}:1)"
            for fg, fg_hex, bg, bg_hex in pairs if contrast(fg_hex, bg_hex) < WCAG_AA]


def load_brand(path: Path = BRAND_PATH) -> Brand:
    """Read colours, slide themes, fonts, logo text and tagline from config/brand.json (the one source).
    Raises ValueError if a theme's text is below WCAG AA, FileNotFoundError if a font is missing."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    hexes = {name: colour["hex"] for name, colour in data["colours"].items()}

    def colour(name: str | None) -> str | None:
        if name is None:
            return None
        if name not in hexes:
            raise ValueError(f"Unknown colour '{name}' in {path}; known: {sorted(hexes)}")
        return hexes[name]

    themes = {name: Theme(name, colour(t["background"]), colour(t["text"]), colour(t["number"]),
                          colour(t["accent"]), colour(t.get("icon", t["accent"])))
              for name, t in data["themes"].items()}
    problems = [p for theme in themes.values() for p in check_contrast(theme)]
    if problems:
        raise ValueError("Colours not readable enough: " + "; ".join(problems))
    slide_themes = {str(k): v for k, v in data["slide_themes"].items()}
    for name in [*slide_themes.values(), data["linkedin_cover_theme"]]:
        if name not in themes:
            raise ValueError(f"Unknown theme '{name}' in {path}; known: {sorted(themes)}")
    fonts = {role: PROJECT_ROOT / data["font"][role] for role in ("headline", "number", "body", "small", "logo")}
    for font_path in fonts.values():
        if not font_path.exists():
            raise FileNotFoundError(f"Brand font not found: {font_path} (see config/brand.json)")
    icon_font, icons = None, {}
    if "icons" in data:
        icon_font = PROJECT_ROOT / data["icons"]["font"]
        if not icon_font.exists():
            raise FileNotFoundError(f"Icon font not found: {icon_font} (see config/brand.json)")
        icons = {name: chr(int(info["codepoint"], 16)) for name, info in data["icons"]["allowed"].items()}
    return Brand(themes, slide_themes, data["linkedin_cover_theme"], fonts, data["logo_text"], data["tagline"],
                 icon_font, icons)


# ----------------------------------------------------------------- post parsing


def require_ready(text: str, source: str = "post") -> str:
    """Return the post without its status line; raise unless it is `status: ready`."""
    first, _, rest = text.lstrip().partition("\n")
    if first.strip().lower() != READY_STATUS:
        raise PostNotReadyError(f"{source} is not '{READY_STATUS}' (first line: '{first.strip()}'). "
                                "Only posts that passed the hype check or were accepted are rendered.")
    return rest.strip()


def clean(text: str) -> str:
    """Drop markdown markers and trailing spaces; the words themselves are unchanged."""
    text = re.sub(r"\*\*|__|(?<!\w)[*_]|[*_](?!\w)", "", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def _without_disclaimer(text: str, disclaimer: str) -> tuple[str, bool]:
    pattern = r"\s+".join(re.escape(w) for w in disclaimer.split())
    new, count = re.subn(pattern, "", text)
    return clean(new), bool(count)


def instagram_slides(post_text: str, disclaimer: str) -> list[dict]:
    """[{number, title, body, disclaimer, visual}] for the 7 slides, words exactly as in the post."""
    slides, _caption = split_instagram(post_text)
    if [s["number"] for s in slides] != list(range(1, SLIDE_COUNT + 1)):
        raise ValueError(f"Expected slides 1-{SLIDE_COUNT}, found {[s['number'] for s in slides]}")
    result = []
    for s in slides:
        body, has_disclaimer = _without_disclaimer(s["body"], disclaimer)
        result.append({"number": s["number"], "title": clean(s["title"]), "body": body,
                       "disclaimer": disclaimer if has_disclaimer else "", "visual": clean(s["visual"]),
                       "icon": s.get("icon", ""), "proof": clean(s.get("proof", ""))})
    if not result[-1]["disclaimer"]:
        raise ValueError(f"Slide {SLIDE_COUNT} has no exact disclaimer; it must be shown on the image.")
    return result


def linkedin_hook(post_text: str) -> str:
    """The first non-empty line of the post (the hook)."""
    return clean(next(line for line in post_text.splitlines() if line.strip()))


def linkedin_cover_text(post_text: str) -> str:
    """The cover headline: the post's "Cover:" line (max 6 words, checked by the hype check).
    Older posts without one fall back to the hook."""
    body, cover = split_cover(post_text)
    return clean(cover) if cover else linkedin_hook(body)


# ----------------------------------------------------------------------- layout


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """Word-wrap by measured pixel width. Paragraph breaks are kept as empty lines.
    Raises TextDoesNotFitError if a single word is wider than the line."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            if lines and lines[-1]:
                lines.append("")
            continue
        current = ""
        for word in paragraph.split():
            if font.getlength(word) > width:
                raise TextDoesNotFitError(f'The word "{word}" is wider than the slide at {font.size}px.')
            candidate = f"{current} {word}".strip()
            if font.getlength(candidate) <= width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


@dataclass
class Spec:
    """One block of text to place: what, in which font, at which sizes."""

    text: str
    font: Path
    sizes: tuple[int, int]
    spacing: float
    gap_after: int
    accent: bool = False  # may colour its first number (the slide text only)
    icon: bool = False  # one glyph from the icon font


@dataclass
class Block:
    spec: Spec
    font: ImageFont.FreeTypeFont
    lines: list[str]

    def line_height(self) -> int:
        return round(self.font.size * self.spec.spacing)

    def height(self) -> int:
        if self.spec.icon:
            _, top, _, bottom = self.font.getbbox(self.lines[0])
            return bottom - top
        return len(self.lines) * self.line_height()


def fit_blocks(specs: list[Spec], width: int, height: int) -> list[Block]:
    """Find the largest font sizes (stepping down together, never below each minimum)
    at which all blocks fit in width x height. Raises TextDoesNotFitError otherwise."""
    specs = [s for s in specs if s.text]
    steps = max(s.sizes[0] - s.sizes[1] for s in specs) // 2 + 1
    last_error = ""
    for step in range(steps):
        blocks: list[Block] = []
        try:
            for spec in specs:
                font = _font(spec.font, max(spec.sizes[1], spec.sizes[0] - 2 * step))
                if spec.icon:
                    blocks.append(Block(spec, font, [spec.text]))
                else:
                    blocks.append(Block(spec, font, wrap(spec.text, font, width)))
        except TextDoesNotFitError as err:
            last_error = str(err)
            continue
        total = sum(b.height() + b.spec.gap_after for b in blocks) - blocks[-1].spec.gap_after
        if total <= height:
            return blocks
        last_error = f"needs {total}px of height, only {height}px available"
    smallest = ", ".join(f"{s.sizes[1]}px" for s in specs)
    raise TextDoesNotFitError(f"Text does not fit at the minimum readable sizes ({smallest}): {last_error}. "
                              "Shorten the post; the font is not shrunk further.")


def segments(line: str) -> list[tuple[str, bool]]:
    """Split a line into (text, is_number) pieces; joined, they give the line back exactly.
    The digit of a tip label ("Our tip, step 1:", "Step 2:") is not a number to accent."""
    labels = [m.span() for m in STEP_LABEL.finditer(line)]
    pieces, pos = [], 0
    for match in number_matches(line):
        if any(start <= match.start() < end for start, end in labels):
            continue
        start, end = match.start() + (len(match.group(0)) - len(match.group(0).lstrip())), match.end()
        if start > pos:
            pieces.append((line[pos:start], False))
        pieces.append((line[start:end], True))
        pos = end
    if pos < len(line):
        pieces.append((line[pos:], False))
    return pieces


def draw_line(draw: ImageDraw.ImageDraw, x: int, y: int, line: str, font: ImageFont.FreeTypeFont,
              colour: str, theme: Theme, accent: bool) -> bool:
    """Draw one line. With `accent`, its first number gets the theme's number colour (text only,
    no box). Returns True if the accent was used, so a slide accents at most one number."""
    used = False
    for text, is_number in segments(line) if accent else [(line, False)]:
        fill = colour
        if is_number and not used and theme.number != colour:
            fill, used = theme.number, True
        draw.text((x, y), text, font=font, fill=fill)
        x += font.getlength(text)
    return used


def draw_blocks(draw: ImageDraw.ImageDraw, blocks: list[Block], theme: Theme, top: int, height: int,
                separator_before: int | None = None) -> None:
    """Draw the blocks centred vertically in [top, top + height]; at most one accented number."""
    total = sum(b.height() + b.spec.gap_after for b in blocks) - blocks[-1].spec.gap_after
    y = top + max(0, (height - total) // 2)
    accent_left = True
    for index, block in enumerate(blocks):
        if index == separator_before:
            draw.line([MARGIN, y - block.spec.gap_after // 2 - 24, MARGIN + 96,
                       y - block.spec.gap_after // 2 - 24], fill=theme.accent, width=4)
        if block.spec.icon:
            left, top_offset, _, _ = block.font.getbbox(block.lines[0])
            draw.text((MARGIN - left, y - top_offset), block.lines[0], font=block.font, fill=theme.icon)
        else:
            for i, line in enumerate(block.lines):
                if line and draw_line(draw, MARGIN, y + i * block.line_height(), line, block.font, theme.text,
                                      theme, accent=block.spec.accent and accent_left):
                    accent_left = False
        y += block.height() + block.spec.gap_after


def draw_proof(draw: ImageDraw.ImageDraw, proof: str, brand: Brand, theme: Theme, size: tuple[int, int]) -> None:
    """The optional small, quiet proof line, just above the footer (outside the centred block)."""
    if not proof:
        return
    font = _font(brand.fonts["small"], PROOF_SIZE)
    if font.getlength(proof) > size[0] - 2 * MARGIN:
        raise TextDoesNotFitError(f'The proof line "{proof}" is wider than the slide; keep it under 8 words.')
    draw.text((MARGIN, size[1] - MARGIN - FOOTER_SIZE - 40), proof, font=font, fill=theme.text, anchor="ls")


def draw_frame(img: Image.Image, brand: Brand, theme: Theme, label: str = "") -> ImageDraw.ImageDraw:
    """Background, accent bar, optional 'n/7' label, and the small logo + tagline footer."""
    draw = ImageDraw.Draw(img)
    w, h = img.size
    draw.rectangle([0, 0, w, h], fill=theme.background)
    draw.rectangle([MARGIN, MARGIN, MARGIN + 96, MARGIN + 10], fill=theme.accent)
    if label:
        draw.text((w - MARGIN, MARGIN - 8), label, font=_font(brand.fonts["logo"], LABEL_SIZE),
                  fill=theme.text, anchor="ra")
    logo_font, tag_font = _font(brand.fonts["logo"], FOOTER_SIZE), _font(brand.fonts["small"], FOOTER_SIZE)
    y = h - MARGIN
    draw.text((MARGIN, y), brand.logo_text, font=logo_font, fill=theme.text, anchor="ls")
    x = MARGIN + logo_font.getlength(brand.logo_text) + 18
    draw.text((x, y), f"·  {brand.tagline}", font=tag_font, fill=theme.text, anchor="ls")
    return draw


def render_slide(slide: dict, brand: Brand, known_numbers: set[str] = frozenset(),
                 total: int = SLIDE_COUNT) -> Image.Image:
    theme = brand.theme_for(slide["number"])
    img = Image.new("RGB", SLIDE_SIZE)
    draw = draw_frame(img, brand, theme, f"{slide['number']}/{total}")
    glyph = (brand.icons or {}).get(slide.get("icon", ""), "")  # unknown or missing icon: none drawn
    specs = [
        Spec(glyph, brand.icon_font, ICON_SIZES, 1.0, 36, icon=True),
        Spec(slide["title"], brand.fonts["headline"], COVER_TITLE_SIZES if slide["number"] == 1 else TITLE_SIZES,
             HEADLINE_SPACING, 44),
        Spec(slide["body"], brand.fonts["body"], BODY_SIZES, BODY_SPACING, 72, accent=True),
        Spec(slide.get("disclaimer", ""), brand.fonts["small"], DISCLAIMER_SIZES, BODY_SPACING, 0),
    ]
    width, height = SLIDE_SIZE[0] - 2 * MARGIN, SLIDE_SIZE[1] - CONTENT_TOP - FOOTER_SPACE
    blocks = fit_blocks(specs, width, height)
    separator = len(blocks) - 1 if slide.get("disclaimer") else None
    draw_blocks(draw, blocks, theme, CONTENT_TOP, height, separator_before=separator)
    draw_proof(draw, slide.get("proof", ""), brand, theme, SLIDE_SIZE)
    return img


def render_cover(hook: str, brand: Brand, known_numbers: set[str] = frozenset()) -> Image.Image:
    theme = brand.themes[brand.cover_theme]
    img = Image.new("RGB", COVER_SIZE)
    draw = draw_frame(img, brand, theme)
    specs = [Spec(hook, brand.fonts["headline"], HOOK_SIZES, HEADLINE_SPACING, 0)]  # words only, no hero number
    width, height = COVER_SIZE[0] - 2 * MARGIN, COVER_SIZE[1] - CONTENT_TOP - FOOTER_SPACE
    draw_blocks(draw, fit_blocks(specs, width, height), theme, CONTENT_TOP, height)
    return img


# ------------------------------------------------------------------------ output


def visual_notes(slides: list[dict], source: Path) -> str:
    lines = [f"# Visual notes: {source.name}", "",
             "Ideas for later photos; they are not drawn on the slides. Keep them generic:",
             "no real or case-study people, no stock poses, no money or hype symbols.", ""]
    lines += [f"- **Slide {s['number']} — {s['title']}:** {s['visual'] or 'not stated'}"
              f" (icon: {s.get('icon') or 'none'})" for s in slides]
    return "\n".join(lines) + "\n"


def slides_dir_name(post_path: Path) -> str:
    """'slides' for round 1 (v1, v1b...); 'slides_v2' for v2, v2b...: earlier images are kept."""
    round_no = version_round(post_path)
    return "slides" if round_no == 1 else f"slides_v{round_no}"


def cover_name(post_path: Path) -> str:
    """'linkedin_cover.png' for round 1; 'linkedin_cover_v2.png' for v2, v2b..."""
    round_no = version_round(post_path)
    return "linkedin_cover.png" if round_no == 1 else f"linkedin_cover_v{round_no}.png"


def render_instagram(post_path: Path, rules: Rules, brand: Brand | None = None) -> list[Path]:
    """7 PNGs + visual_notes.md in <run>/slides/ (slides_v2/ for v2...). Refuses a post that is not ready."""
    brand = brand or load_brand()
    post_path = Path(post_path)
    text = require_ready(post_path.read_text(encoding="utf-8"), post_path.name)
    slides = instagram_slides(text, rules.disclaimer)
    images = [render_slide(s, brand, rules.known_numbers) for s in slides]  # all before writing any file
    out = post_path.parent / slides_dir_name(post_path)
    out.mkdir(exist_ok=True)
    paths = []
    for slide, img in zip(slides, images):
        path = out / f"slide_{slide['number']:02d}.png"
        img.save(path)
        paths.append(path)
    (out / "visual_notes.md").write_text(visual_notes(slides, post_path), encoding="utf-8")
    return paths


def render_linkedin(post_path: Path, rules: Rules, brand: Brand | None = None) -> Path:
    """linkedin_cover.png from the post's "Cover:" headline. Refuses a post that is not ready."""
    brand = brand or load_brand()
    post_path = Path(post_path)
    headline = linkedin_cover_text(require_ready(post_path.read_text(encoding="utf-8"), post_path.name))
    path = post_path.parent / cover_name(post_path)
    render_cover(headline, brand, rules.known_numbers).save(path)
    return path


def render_post(post_path: Path, rules: Rules, brand: Brand | None = None) -> list[Path]:
    """Render by file name: instagram_*.md -> slides, linkedin_*.md -> cover."""
    name = Path(post_path).name
    if name.startswith("instagram"):
        return render_instagram(post_path, rules, brand)
    if name.startswith("linkedin"):
        return [render_linkedin(post_path, rules, brand)]
    raise ValueError(f"Cannot tell the platform from the file name: {name} (expected instagram_* or linkedin_*)")


def main(argv: list[str] | None = None) -> int:
    from .hype_check import load_rules
    from .knowledge_base import KnowledgeBase

    parser = argparse.ArgumentParser(prog="python -m src.image_renderer", description=__doc__.split("\n")[0])
    parser.add_argument("post", type=Path, help="a ready instagram_*.md or linkedin_*.md")
    parser.add_argument("--brief", type=Path, help="default: brief.md next to the post, if there is one")
    parser.add_argument("--brand", type=Path, default=BRAND_PATH, help="default: config/brand.json")
    parser.add_argument("--kb", type=Path, default=Path("knowledge_base"), help="default: knowledge_base")
    args = parser.parse_args(argv)
    brief = args.brief or args.post.parent / "brief.md"
    try:
        rules = load_rules(KnowledgeBase(args.kb), brief.read_text(encoding="utf-8") if brief.exists() else "")
        paths = render_post(args.post, rules, load_brand(args.brand))
    except (PostNotReadyError, TextDoesNotFitError, ValueError, FileNotFoundError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
