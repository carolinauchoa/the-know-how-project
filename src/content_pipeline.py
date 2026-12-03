"""High-level orchestration for generating content."""

from .document_processor import chunk_text
from .prompt_templates import CONTENT_PROMPT


def build_prompt(topic: str, source_material: str, content_type: str = "article") -> str:
    """Build a content-generation prompt from source material."""
    chunks = chunk_text(source_material)
    return CONTENT_PROMPT.format(
        content_type=content_type,
        topic=topic,
        source_material="\n\n".join(chunks),
    )

