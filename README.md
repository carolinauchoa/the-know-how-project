# The Know-How Project

A small, source-grounded content creation project.

## Project layout

- `knowledge_base/primary/` — authoritative project sources
- `knowledge_base/secondary/` — supporting or contextual sources
- `templates/` — reusable content templates
- `src/` — processing, prompting, pipeline, and model integration code
- `config/vscode_agent.json` — workspace agent configuration

## Getting started

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m src.main
```

Add source documents to the appropriate knowledge-base directory, then replace
the placeholder implementation in `src/llm_integration.py` with the provider
workflow you want to use.

