"""Prompt templates used by the content pipeline."""

SYSTEM_PROMPT = """You are a careful knowledge-work assistant.
Use the supplied source material as the primary authority, distinguish facts
from suggestions, and say when information is missing or uncertain.
"""

CONTENT_PROMPT = """Create {content_type} for the following topic:

{topic}

Relevant source material:
{source_material}
"""

