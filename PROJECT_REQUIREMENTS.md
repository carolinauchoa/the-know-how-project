# Project Requirements

## Purpose

The Know-How Project turns curated source material into useful, traceable
content with the help of a language model.

## Requirements

- Keep primary and secondary knowledge sources separate.
- Process plain-text, Markdown, and JSON source documents.
- Build prompts from source material and reusable templates.
- Keep provider credentials outside version control.
- Make model integration replaceable and easy to test.
- Prefer transparent, reviewable generated output over unsupported claims.

## Initial implementation

The `src/` package contains the document processor, knowledge-base access,
prompt templates, content pipeline, LLM integration boundary, and CLI entry
point. Provider-specific implementation can be added to `llm_integration.py`.

