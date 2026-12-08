"""Tests for document ingestion (FR-004): src/document_processor.py and loading .txt / .json files.

No LLM. Run: pytest tests
"""

import tempfile
import unittest
from pathlib import Path

from src.document_processor import chunk_text, parse_markdown_sections, read_text
from src.knowledge_base import KnowledgeBase


class ReadTextTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def test_reads_and_strips_utf8_text(self) -> None:
        path = self.tmp / "doc.md"
        path.write_text("\n  Full‑time job, €500  \n\n", encoding="utf-8")
        self.assertEqual(read_text(path), "Full‑time job, €500")

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            read_text(self.tmp / "nope.md")

    def test_folder_is_not_a_file(self) -> None:
        with self.assertRaises(ValueError):
            read_text(self.tmp)

    def test_empty_file_raises(self) -> None:
        path = self.tmp / "empty.md"
        path.write_text("  \n\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "empty"):
            read_text(path)


class ParseMarkdownSectionsTests(unittest.TestCase):
    def test_headings_become_keys(self) -> None:
        text = "# Title\nIntro line\n\n## Tone\nWarm and honest.\n\n### Banned\n- hustle\n"
        self.assertEqual(parse_markdown_sections(text),
                         {"Title": "Intro line", "Tone": "Warm and honest.", "Banned": "- hustle"})

    def test_text_before_first_heading_is_overview(self) -> None:
        sections = parse_markdown_sections("status: approved\n\n# Playbook\nTips here.")
        self.assertEqual(sections["Overview"], "status: approved")
        self.assertEqual(sections["Playbook"], "Tips here.")

    def test_heading_without_body_is_dropped(self) -> None:
        sections = parse_markdown_sections("# Empty\n\n# Full\nBody")
        self.assertNotIn("Empty", sections)
        self.assertEqual(sections["Full"], "Body")

    def test_level_4_heading_stays_in_the_body(self) -> None:
        sections = parse_markdown_sections("## Tips\n#### Small heading\ntext")
        self.assertEqual(sections, {"Tips": "#### Small heading\ntext"})

    def test_no_headings(self) -> None:
        self.assertEqual(parse_markdown_sections("just text"), {"Overview": "just text"})
        self.assertEqual(parse_markdown_sections(""), {})


class ChunkTextTests(unittest.TestCase):
    def test_chunks_are_at_most_chunk_size_and_lose_nothing(self) -> None:
        text = "abcdefghij" * 25
        chunks = chunk_text(text, chunk_size=40)
        self.assertTrue(all(len(c) <= 40 for c in chunks))
        self.assertEqual("".join(chunks), text)
        self.assertEqual(len(chunks), 7)

    def test_default_size_and_short_text(self) -> None:
        self.assertEqual(chunk_text("short"), ["short"])
        self.assertEqual(len(chunk_text("x" * 2500)), 3)

    def test_empty_text_gives_no_chunks(self) -> None:
        self.assertEqual(chunk_text(""), [])

    def test_chunk_size_must_be_positive(self) -> None:
        for size in (0, -5):
            with self.assertRaises(ValueError):
                chunk_text("text", chunk_size=size)


class LoadTxtAndJsonTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.primary = self.tmp / "primary"
        self.primary.mkdir()

    def test_txt_and_json_load_as_one_content_section(self) -> None:
        (self.primary / "notes.txt").write_text("Plain notes.\n# not a heading section", encoding="utf-8")
        (self.primary / "facts.json").write_text('{"price": "$29"}', encoding="utf-8")
        (self.primary / "image.png").write_bytes(b"\x89PNG")
        items = {i["path"]: i for i in KnowledgeBase(self.tmp).load_collection("primary")["items"]}
        self.assertEqual(sorted(items), ["facts.json", "notes.txt"])
        self.assertEqual(items["notes.txt"]["sections"], {"Content": "Plain notes.\n# not a heading section"})
        self.assertEqual(items["facts.json"]["sections"], {"Content": '{"price": "$29"}'})

    def test_md_is_split_into_sections(self) -> None:
        (self.primary / "guide.md").write_text("# Tone\nWarm.", encoding="utf-8")
        item = KnowledgeBase(self.tmp).load_collection("primary")["items"][0]
        self.assertEqual(item["sections"], {"Tone": "Warm."})

    def test_empty_and_comment_only_files_are_skipped_with_a_warning(self) -> None:
        (self.primary / "blank.txt").write_text("   ", encoding="utf-8")
        (self.primary / "team_stories.md").write_text("<!-- instructions only -->", encoding="utf-8")
        (self.primary / "real.md").write_text("Real text", encoding="utf-8")
        loaded = KnowledgeBase(self.tmp).load_collection("primary")
        self.assertEqual([i["path"] for i in loaded["items"]], ["real.md"])
        self.assertTrue(any("empty" in w for w in loaded["warnings"]))
        self.assertIn("Skipped empty document: team_stories.md", loaded["warnings"])

    def test_draft_json_in_secondary_is_skipped(self) -> None:
        secondary = self.tmp / "secondary"
        secondary.mkdir()
        (secondary / "case.json").write_text('{"status": "draft"}\nstatus: draft', encoding="utf-8")
        (secondary / "ok.txt").write_text("status: approved\nfacts", encoding="utf-8")
        loaded = KnowledgeBase(self.tmp).load_collection("secondary")
        self.assertEqual([i["path"] for i in loaded["items"]], ["ok.txt"])
        self.assertIn("Skipped unapproved document: case.json", loaded["warnings"])

    def test_missing_or_empty_collection_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            KnowledgeBase(self.tmp).load_collection("secondary")
        with self.assertRaises(FileNotFoundError):
            KnowledgeBase(self.tmp).load_collection("primary")


if __name__ == "__main__":
    unittest.main()
