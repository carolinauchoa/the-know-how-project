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


## FR-006 — Content pipeline (document → monitor → brief → publish → iterate)

Status: DOCUMENT done (FR-004). MONITOR and BRIEF built (2026-12-04).
Publish, hype check, images and iterate are not built yet.

### Acceptance criteria — MONITOR

- [x] `suggest_topics(kb)` returns up to 3 topic ideas from **one** LLM call.
- [x] Only primary documents and `status: approved` secondary documents are sent to the LLM; drafts never are.
- [x] Each idea has: title, angle, key fact, source file, suggested template
      (`claim_vs_reality` / `bias_breakdown` / `trade_off_card`).
- [x] Each document is labelled `=== FILE: <path> ===` in the prompt, so the LLM returns the file path,
      not the citation line inside a case file.
- [x] The key fact must be copied word for word (ignoring case, spacing, `**`) from an approved file.
      If the LLM names the wrong file, the file that contains the fact is used. If no approved file
      contains it, fact and source become "not stated". Brand guidelines are rules, never a fact source.
- [x] Angles name the person and build on the key fact. An angle with a number that is not in the source
      file is replaced with "not stated". An unknown template falls back to `claim_vs_reality`.
- [x] `--collect` runs `src/case_collector.py` first; new cases are saved as drafts and are not used until approved.

### Acceptance criteria — BRIEF

- [x] `create_brief(topic, kb, template_name, platform)` returns a Markdown brief with:
      persona/audience, angle, key fact + source, what didn't work (from the case),
      template, platform (`linkedin` / `instagram` / `both`), banned-phrases reminder.
- [x] Audience, what didn't work and banned phrases are copied from the KB files, not written by the LLM.
- [x] Missing facts are written as "not stated"; numbers are never invented.
- [x] The brief is saved to `outputs/<YYYY-MM-DD>_<topic-slug>/brief.md` and starts with `status: draft`.

### Acceptance criteria — Human approval (CLI)

- [x] `python -m src.main --topic "..." --platform both --template claim_vs_reality`.
- [x] Without `--topic`, the 3 suggested topics are shown and the user picks 1–3.
- [x] The brief is shown with `[a]pprove / [e]dit / [r]egenerate / [q]uit`.
      Edit opens the file, waits for Enter and re-reads it.
- [x] Approve sets `status: approved` as the first line. Only a brief whose first line is
      `status: approved` can move to the next step (`brief_is_approved`).
- [x] The LLM provider stays swappable (`--provider`, `--model`, via `generate_text`).
- [x] Tests in `tests/` cover slug, folder name, saved brief file and approval status, with `generate_text` mocked
      (`pytest tests`).

## Prompt tracking log

| Date | Goal | What changed |
|------|------|--------------|
| 2026-12-04 | Card 6 (FR-006): build MONITOR and BRIEF of the content pipeline, with human approval in the CLI. Do not build publish, hype check, images or iterate. | `src/content_pipeline.py`: `suggest_topics`, `create_brief`, `save_brief`, `approve_brief`, `brief_is_approved`, `run_case_collector`, plus KB grounding checks. `src/main.py`: new CLI (`--topic`, `--platform`, `--template`, `--collect`, `--provider`, `--model`) with topic picking and the a/e/r/q approval loop. `tests/test_content_pipeline.py`: 16 tests, LLM mocked. This file: FR-006 acceptance criteria and this log. README: usage. |
| 2026-12-04 | Fix MONITOR bug: every suggested topic showed "Fact: not stated (not stated)" and generic angles. Find the cause, keep real facts + source files, make angles specific, add tests. | Cause: the prompt asked for the path "after 'Source:'", and the case file has its own `Source: Side Hustle School…` line, so the LLM returned that citation; no file matched, so the (real) fact was blanked too. Fix in `src/content_pipeline.py`: `=== FILE: path ===` labels, a `file` field with the allowed paths listed, fallback to the file containing the fact, word-for-word fact check, brand guidelines excluded as a fact source, angle rules (name the person, no stats not in the files) and an angle number check. Tests: prompt contains the approved case text; expected LLM format keeps fact + source; citation-instead-of-path regression; invented angle number dropped (20 tests). |
