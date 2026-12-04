"""High-level orchestration for generating content."""

from .prompt_templates import build_prompt as _build_kb_prompt


def build_prompt(topic: str, template_name: str = "trade_off_card") -> str:
    """Build a content-generation prompt for a topic.

    Source material now comes from the Primary and Secondary knowledge bases,
    injected by prompt_templates.build_prompt together with the chosen template.
    """
    return _build_kb_prompt(topic, template_name=template_name)
