"""Provider-agnostic entry point for language-model integrations."""

import os


def configured_model() -> str:
    """Return the configured model name, or a safe local default."""
    return os.getenv("LLM_MODEL", "gpt-4o-mini")


def generate(prompt: str) -> str:
    """Placeholder for the project's LLM client implementation."""
    raise NotImplementedError(
        "Connect an LLM provider here before calling generate()."
    )

