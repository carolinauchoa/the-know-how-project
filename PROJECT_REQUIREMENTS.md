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
PUBLISH and HYPE CHECK built (2026-12-04). Images and iterate are not built yet.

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

### Acceptance criteria — PUBLISH

- [x] `publish_post(brief_path, kb, platform)` only runs on a brief whose first line is `status: approved`;
      otherwise it raises `PermissionError` and the LLM is not called.
- [x] One LLM call per platform, built from the approved brief + the brief's template + the approved KB
      (drafts never reach the LLM) + banned phrases + the exact disclaimer from `brand_guidelines.md`.
- [x] LinkedIn: hook line with a real number, 120–200 words (disclaimer and hashtags not counted),
      paragraphs of max 3 sentences, max 3 hashtags, ends with a question + the exact disclaimer
      (an optional hashtag line may follow the disclaimer).
- [x] Instagram: exactly 7 slides (`Slide 1:` … `Slide 7:`), each with a title (max 6 words), max 25 words
      of text and a `Visual:` line (generic, never a real person); then `Caption:` (max 80 words, exactly one
      question, max 5 hashtags). Slide 7 holds the exact disclaimer (not counted in its 25 words).
- [x] `--platform linkedin / instagram / both`. Posts are saved in the brief's run folder as
      `linkedin_v1.md`, `instagram_v1.md`; files are never overwritten (`save_post` raises `FileExistsError`).

### Acceptance criteria — HYPE CHECK (`src/hype_check.py`, rule-based, no LLM)

- [x] Banned phrases are read from `brand_guidelines.md` ("Banned words and phrases"), plus the anti-slop
      phrases and banned openers in `prompt_templates.py` (`ANTI_SLOP_PHRASES`, `BANNED_OPENERS`).
      Case-insensitive; `-`/space interchangeable; word endings caught (`six figures`, `hustler`);
      also caught inside hashtags (`#SideHustle`).
- [x] Disclaimer: the exact sentence from `brand_guidelines.md` ("Our disclaimer") must appear
      (whitespace-tolerant, word-for-word).
- [x] Length/format: every limit listed under PUBLISH is checked. With no slides found, every slide check fails.
- [x] Numbers: every number, %, $ or € amount must appear in an approved fact file or the brief
      (brand guidelines are not a fact source; draft cases do not count; spelled-out KB numbers such as
      "two" ground the digit "2"). Otherwise it needs `(estimate)` right next to it, or it is flagged.
      List markers (`1.`) and slide labels (`Slide 3:`) are not counted as numbers.
- [x] Visuals: a `Visual:` line is flagged if it names a person from the case studies (full name or any part,
      approved or not) or asks for a portrait / headshot / likeness / selfie / photo of her, him or the founder.
- [x] Output: `hype_report.md` in the run folder: overall PASS/FAIL, then per file a table
      (check, result, details) quoting the exact text that failed.
- [x] Standalone for card 7: `python -m src.hype_check path/to/post.md --platform linkedin [--brief brief.md]`
      writes `<post>_hype_report.md` next to the post; exit code 0 = PASS, 1 = FAIL.

### Acceptance criteria — Flow (`src/main.py`)

- [x] After the brief is approved, PUBLISH runs, then the hype check, and the summary is printed.
- [x] On FAIL: exactly one automatic regeneration, with the failed checks (and the failed draft) passed to the
      LLM as fix instructions. Saved as `v1` (marked `status: failed`) and `v1b`; nothing is overwritten.
- [x] If it still fails: the report is shown and the user picks `[a]ccept anyway / [r]egenerate / [q]uit`
      (regenerate → `v1c`, …).
- [x] A post is marked `status: ready` (first line) only if it passes or the user accepts it; an accepted
      post is noted in `hype_report.md` as "FAILED checks, accepted anyway by a human".
- [x] `--no-collect` / `--collect`; `--brief <path>` publishes an already approved brief.
- [x] Tests (`tests/test_publish_hype_check.py`, LLM mocked): a passing and a failing example per rule,
      banned phrases read from `brand_guidelines.md`, numbers not in KB flagged and `(estimate)` allowed,
      real-person visuals flagged, unapproved brief refused, exactly one automatic retry.

## Prompt tracking log

| Date | Goal | What changed |
|------|------|--------------|
| 2026-12-04 | Card 6 (FR-006): build MONITOR and BRIEF of the content pipeline, with human approval in the CLI. Do not build publish, hype check, images or iterate. | `src/content_pipeline.py`: `suggest_topics`, `create_brief`, `save_brief`, `approve_brief`, `brief_is_approved`, `run_case_collector`, plus KB grounding checks. `src/main.py`: new CLI (`--topic`, `--platform`, `--template`, `--collect`, `--provider`, `--model`) with topic picking and the a/e/r/q approval loop. `tests/test_content_pipeline.py`: 16 tests, LLM mocked. This file: FR-006 acceptance criteria and this log. README: usage. |
| 2026-12-04 | Fix MONITOR bug: every suggested topic showed "Fact: not stated (not stated)" and generic angles. Find the cause, keep real facts + source files, make angles specific, add tests. | Cause: the prompt asked for the path "after 'Source:'", and the case file has its own `Source: Side Hustle School…` line, so the LLM returned that citation; no file matched, so the (real) fact was blanked too. Fix in `src/content_pipeline.py`: `=== FILE: path ===` labels, a `file` field with the allowed paths listed, fallback to the file containing the fact, word-for-word fact check, brand guidelines excluded as a fact source, angle rules (name the person, no stats not in the files) and an angle number check. Tests: prompt contains the approved case text; expected LLM format keeps fact + source; citation-instead-of-path regression; invented angle number dropped (20 tests). |
| 2026-12-04 | Card 6 (FR-006), next step: build PUBLISH + HYPE CHECK only (no images, no iterate). LinkedIn post + 7-slide Instagram carousel from the approved brief; rule-based hype check (banned phrases from brand guidelines + anti-slop list, exact disclaimer, length/format, numbers grounded in KB or `(estimate)`, generic visuals) with `hype_report.md`; one automatic retry, then accept / regenerate / quit; standalone hype check for ChatGPT's Post B; tests with the LLM mocked. | `src/content_pipeline.py`: `publish_post`, `save_post`, `mark_post`, `disclaimer_from_kb`, platform format specs. New `src/hype_check.py` (checks, report, CLI). `src/main.py`: publish + hype check + retry flow, `--no-collect`, `--brief`. `src/prompt_templates.py`: anti-slop phrases moved to constants (prompt text unchanged). `tests/test_publish_hype_check.py`: 44 tests (64 in total). First real runs failed the hype check for real reasons; the prompt was then tightened (see change log). |

## Change log

| Date | Change | Why |
|------|--------|-----|
| 2026-12-04 | Added PUBLISH (`publish_post`) and HYPE CHECK (`src/hype_check.py`), wired into `src/main.py`. | FR-006 next step. |
| 2026-12-04 | `prompt_templates.py`: `ANTI_SLOP_PHRASES` and `BANNED_OPENERS` constants; the rendered prompt is byte-for-byte the same. | The hype check reads the same list instead of copying it. |
| 2026-12-04 | `main.py`: `--collect` became `--collect/--no-collect` (default: no collect); `review_brief` returns the approved brief's path (or `None`). | Needed for `python -m src.main --no-collect` and to hand the brief to PUBLISH. |
| 2026-12-04 | Real run 1 failed: the Instagram post ignored the carousel format (followed the template's layout), the LinkedIn post was 86 words, and the retry turned "two young daughters" into a hook "2 young daughters." Fix: carousel skeleton moved to the end of the prompt and declared to override the template; hook number taken from the source file (not only the key fact); length target added; spelled-out KB numbers now ground digits; slide checks fail when no slides are found. | The hype check caught real problems; the causes were in the publish prompt. |
| 2026-12-04 | Real run 2 failed: "hustle" (MONITOR titled the topic "...Side Hustle Journey" and the post copied it), 106 words, no `Visual:` on Slide 7. Fix: banned phrases also checked inside hashtags (`#SideHustle`); prompt says banned phrases apply to titles and hashtags even if the brief title uses one; word-count fix hint says how many words to add or cut; Slide 7 explicitly needs its own `Visual:` line. Real run 3: LinkedIn and Instagram both PASS on v1. | Same. |
