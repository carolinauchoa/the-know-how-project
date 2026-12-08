"""Tests for src/llm_integration.py (FR-005): provider switch, keys from the environment, errors.

The OpenAI and Anthropic clients are replaced by fakes: no test calls an API.
Run: pytest tests
"""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from src import llm_integration as llm


def openai_reply(text):
    client = mock.MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))])
    return client


def anthropic_reply(*texts):
    client = mock.MagicMock()
    client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(text=t) for t in texts])
    return client


KEYS = {"OPENAI_API_KEY": "sk-test-openai", "ANTHROPIC_API_KEY": "sk-test-anthropic"}


class OpenAITests(unittest.TestCase):
    def test_default_provider_is_openai_with_key_from_env(self) -> None:
        client = openai_reply("  Hello  ")
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(llm, "OpenAI", return_value=client) as cls:
            self.assertEqual(llm.generate_text("prompt"), "Hello")
        cls.assert_called_once_with(api_key="sk-test-openai")
        kwargs = client.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "gpt-4o-mini")
        self.assertEqual(kwargs["temperature"], 0.7)
        self.assertEqual(kwargs["messages"], [{"role": "user", "content": "prompt"}])

    def test_model_and_temperature_are_passed(self) -> None:
        client = openai_reply("ok")
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(llm, "OpenAI", return_value=client):
            llm.generate_text("p", model="gpt-4o", temperature=0)
        kwargs = client.chat.completions.create.call_args.kwargs
        self.assertEqual((kwargs["model"], kwargs["temperature"]), ("gpt-4o", 0))

    def test_missing_openai_key_stops_before_any_call(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(llm, "OpenAI") as cls:
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                llm.generate_text("p")
        cls.assert_not_called()

    def test_empty_openai_answer_raises(self) -> None:
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(llm, "OpenAI", return_value=openai_reply("")):
            with self.assertRaisesRegex(ValueError, "empty"):
                llm.generate_text("p")


class AnthropicTests(unittest.TestCase):
    def test_anthropic_provider_uses_its_own_key_and_joins_text_blocks(self) -> None:
        client = anthropic_reply(" Part one", "Part two ")
        with mock.patch.dict(os.environ, KEYS), mock.patch("anthropic.Anthropic", return_value=client) as cls, \
                mock.patch.object(llm, "OpenAI") as openai_cls:
            self.assertEqual(llm.generate_text("p", provider="anthropic", model="claude-x"), "Part one\nPart two")
        cls.assert_called_once_with(api_key="sk-test-anthropic")
        openai_cls.assert_not_called()
        self.assertEqual(client.messages.create.call_args.kwargs["model"], "claude-x")

    def test_openai_default_model_is_swapped_for_a_claude_model(self) -> None:
        client = anthropic_reply("ok")
        with mock.patch.dict(os.environ, KEYS), mock.patch("anthropic.Anthropic", return_value=client):
            llm.generate_text("p", provider="anthropic")
        self.assertTrue(client.messages.create.call_args.kwargs["model"].startswith("claude"))

    def test_missing_anthropic_key_stops_before_any_call(self) -> None:
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-x"}, clear=True), \
                mock.patch("anthropic.Anthropic") as cls:
            with self.assertRaisesRegex(ValueError, "ANTHROPIC_API_KEY"):
                llm.generate_text("p", provider="anthropic")
        cls.assert_not_called()

    def test_empty_anthropic_answer_raises(self) -> None:
        with mock.patch.dict(os.environ, KEYS), mock.patch("anthropic.Anthropic", return_value=anthropic_reply()):
            with self.assertRaisesRegex(ValueError, "empty"):
                llm.generate_text("p", provider="anthropic")


class OtherTests(unittest.TestCase):
    def test_unknown_provider_is_refused(self) -> None:
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(llm, "OpenAI") as cls:
            with self.assertRaisesRegex(ValueError, "Unsupported provider: gemini"):
                llm.generate_text("p", provider="gemini")
        cls.assert_not_called()

    def test_save_output_creates_folders_and_writes_utf8(self) -> None:
        target = Path(tempfile.mkdtemp()) / "a" / "b" / "post.md"
        self.assertEqual(llm.save_output("€500 · café", target), target)
        self.assertEqual(target.read_text(encoding="utf-8"), "€500 · café")


if __name__ == "__main__":
    unittest.main()
