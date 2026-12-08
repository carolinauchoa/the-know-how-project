"""Tests for the case collector (FR-009, src/case_collector.py).

No web search and no API call: model answers and responses are fakes, files go to a temp folder.
Run: pytest tests
"""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from src import case_collector as cc
from src.knowledge_base import KnowledgeBase

CASE = {
    "name": "Jo Example",
    "title": "Interview guide from recruiting know-how",
    "source_title": "Side income interview",
    "source_url": "https://example.com/jo",
    "who": "Recruiter, 10 years",
    "what_created": "Interview guide",
    "price": "$29",
    "difficulties": ["Marketing", "Time"],
    "still_has_day_job": "yes",
}


class ParseCasesTests(unittest.TestCase):
    def test_plain_json_list(self) -> None:
        self.assertEqual(cc.parse_cases(json.dumps([CASE])), [CASE])

    def test_json_in_code_fence_with_text_around(self) -> None:
        text = "Here you go:\n```json\n" + json.dumps([CASE]) + "\n```"
        self.assertEqual(cc.parse_cases(text), [CASE])

    def test_items_without_source_url_are_dropped(self) -> None:
        text = json.dumps([CASE, {"name": "No source"}, "not a dict"])
        self.assertEqual(cc.parse_cases(text), [CASE])

    def test_no_list_or_bad_json_gives_nothing(self) -> None:
        with mock.patch("builtins.print"):
            self.assertEqual(cc.parse_cases("Sorry, I found nothing."), [])
            self.assertEqual(cc.parse_cases('[{"name": "x",}]'), [])


class CitedUrlsTests(unittest.TestCase):
    def test_collects_citation_urls_without_utm(self) -> None:
        ann = [SimpleNamespace(url="https://example.com/jo?utm_source=openai"),
               SimpleNamespace(url=None), SimpleNamespace(url="https://other.org/a")]
        response = SimpleNamespace(output=[
            SimpleNamespace(content=[SimpleNamespace(annotations=ann)]),
            SimpleNamespace(type="web_search_call"),  # no content
        ])
        self.assertEqual(cc.cited_urls(response), {"https://example.com/jo", "https://other.org/a"})

    def test_response_without_output(self) -> None:
        self.assertEqual(cc.cited_urls(SimpleNamespace()), set())


class ToMarkdownTests(unittest.TestCase):
    def test_draft_with_front_matter_and_review_checklist(self) -> None:
        text = cc.to_markdown(CASE, "recruiter guide", verified=True)
        self.assertTrue(text.startswith("---\nstatus: draft\n"))
        for line in ("name: Jo Example", "source_url: https://example.com/jo", "source_cited_by_search: yes",
                     'query: "recruiter guide"', "- **Price:** $29", "  - Marketing", "REVIEW CHECKLIST"):
            self.assertIn(line, text)
        self.assertRegex(text, r"collected: \d{4}-\d{2}-\d{2}")

    def test_missing_facts_are_not_stated_and_unverified_is_flagged(self) -> None:
        text = cc.to_markdown({"name": "A", "source_url": "u", "difficulties": "One thing"}, "q", verified=False)
        self.assertIn("source_cited_by_search: NO - check carefully", text)
        self.assertIn("- **Money earned:** not stated", text)
        self.assertIn("  - One thing", text)

    def test_a_draft_is_never_loaded_by_the_kb(self) -> None:
        root = Path(tempfile.mkdtemp())
        (root / "secondary").mkdir()
        (root / "secondary" / "jo.md").write_text(cc.to_markdown(CASE, "q", True), encoding="utf-8")
        loaded = KnowledgeBase(root).load_collection("secondary")
        self.assertEqual(loaded["items"], [])


class SaveCasesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.out = Path(tempfile.mkdtemp())
        patcher = mock.patch.object(cc, "OUT_DIR", self.out)
        patcher.start()
        self.addCleanup(patcher.stop)
        printer = mock.patch("builtins.print")
        printer.start()
        self.addCleanup(printer.stop)

    def test_saves_new_cases_and_skips_known_urls(self) -> None:
        (self.out / "old.md").write_text("---\nsource_url: https://example.com/old\n---", encoding="utf-8")
        seen = cc.known_urls()
        self.assertEqual(seen, {"https://example.com/old"})
        old = dict(CASE, name="Old", source_url="https://example.com/old?utm_source=x")
        saved = cc.save_cases([CASE, old], {"https://example.com/jo"}, "q", seen)
        self.assertEqual(saved, 1)
        self.assertIn("source_cited_by_search: yes", (self.out / "jo-example.md").read_text(encoding="utf-8"))
        self.assertIn("https://example.com/jo", seen)

    def test_same_url_twice_in_one_run_is_saved_once(self) -> None:
        self.assertEqual(cc.save_cases([CASE, dict(CASE)], set(), "q", set()), 1)

    def test_name_clash_gets_a_longer_file_name(self) -> None:
        (self.out / "jo-example.md").write_text("existing", encoding="utf-8")
        cc.save_cases([CASE], set(), "q", set())
        self.assertEqual((self.out / "jo-example.md").read_text(encoding="utf-8"), "existing")
        self.assertTrue((self.out / "jo-example-interview-guide-from.md").exists())

    def test_slugify(self) -> None:
        self.assertEqual(cc.slugify("Ana Čolak Fustin!"), "ana-olak-fustin")
        self.assertEqual(cc.slugify("???"), "case")


class SearchCasesTests(unittest.TestCase):
    def test_search_uses_web_search_tool_and_returns_cases_and_citations(self) -> None:
        client = mock.MagicMock()
        client.responses.create.return_value = SimpleNamespace(
            output_text=json.dumps([CASE]),
            output=[SimpleNamespace(content=[SimpleNamespace(annotations=[
                SimpleNamespace(url="https://example.com/jo")])])])
        cases, cited = cc.search_cases(client, "recruiter guide", 2)
        self.assertEqual(cases, [CASE])
        self.assertEqual(cited, {"https://example.com/jo"})
        kwargs = client.responses.create.call_args.kwargs
        self.assertEqual(kwargs["tools"], [{"type": "web_search"}])
        self.assertIn('"recruiter guide"', kwargs["input"])


if __name__ == "__main__":
    unittest.main()
