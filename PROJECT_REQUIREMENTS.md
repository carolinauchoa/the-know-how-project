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
- [x] Suggested titles and angles get the banned-phrase check (brand guidelines + anti-slop list, same matcher
      as the hype check). A banned title is rewritten **once** by the LLM; if a banned phrase is still in the
      title or angle, the topic is shown with a `WARNING`. A topic is never rewritten twice.

### Acceptance criteria — BRIEF

- [x] `create_brief(topic, kb, template_name, platform)` returns a Markdown brief with:
      persona/audience, angle, key fact + source, what didn't work (from the case),
      template, platform (`linkedin` / `instagram` / `both`), banned-phrases reminder.
- [x] Audience, what didn't work and banned phrases are copied from the KB files, not written by the LLM.
- [x] Missing facts are written as "not stated"; numbers are never invented.
- [x] The brief is saved to `outputs/<YYYY-MM-DD>_<topic-slug>/brief.md` and starts with `status: draft`.
- [x] Before approval the brief gets the banned-phrase check (its own "do not use" list is skipped). A free-text
      `--topic` title with a banned phrase is rewritten once (e.g. "Side Hustle Journey"); anything still banned
      is printed as a `WARNING` above the approve prompt.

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
- [x] The prompt forbids income promises: a case's result stays attributed to the person
      ("Alex earned $2,000 a month"), never "you can earn $2,000".
- [x] The disclaimer has ONE source: the `> ` quote under `## Our disclaimer` in `brand_guidelines.md`
      (`prompt_templates.brand_disclaimer`). No hard-coded fallback anywhere. If it is missing,
      `MissingDisclaimerError` is raised; `python -m src.main` stops with a clear error before any LLM call,
      `python -m src.hype_check` exits with code 2.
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
- [x] Income promise (`income_promise`): a sentence that combines second person (you / your / you're / you'll)
      with earn / make / income / revenue AND a money amount ($ € £, "k", "dollars", "euros") or
      "per month" / "a month" / "monthly" is flagged, and the sentence is quoted in the report.
      "Alex earned $2,000 a month" passes; "you can earn $2,000 monthly" fails.
      It also flags promise wording without "you": can / could / will / may / might / would followed within
      a few words by earn / make / generate / bring in / income / revenue, plus a money amount or "per month"
      ("templates can lead to earning $2,000 monthly"). Not flagged when the subject is a case-study person
      ("Alex could earn …", "Ana's shop would make …"); a comma breaks that ("Like Ana, templates can earn …" is flagged).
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
| 2026-12-04 | FR-006 follow-up, 3 fixes from the last runs: (1) no income promises — prompt rule + hype check `income_promise`; (2) banned words in topics and briefs — check titles/angles and the brief before approval, rewrite the title once, then warn; (3) disclaimer from one source — remove the hard-coded fallback in `prompt_templates.py`, stop with a clear error if `brand_guidelines.md` has none. Tests, one real run. | `prompt_templates.py`: `brand_disclaimer` + `MissingDisclaimerError` (the only disclaimer source; fallback removed). `content_pipeline.py`: shared `all_banned_phrases` / `find_banned`, `check_topic_banned` (one rewrite, then `warning`), `banned_in_brief`, income-promise rule in the publish prompt. `hype_check.py`: `check_income_promise`. `main.py`: topic/brief warnings, disclaimer checked before any LLM call. 14 new tests (78 in total). |
| 2026-12-04 | Extend `income_promise` to catch promises without "you" (e.g. "Creating useful templates and workflows can lead to earning $2,000 monthly"). | `hype_check.py`: `_PROMISE` pattern + `_attributed` exception for case-study people as subject; publish prompt gives this example too. 2 new tests (80 in total). Checked against all 13 posts generated so far: only the 2 real promises are flagged. |

## Change log

| Date | Change | Why |
|------|--------|-----|
| 2026-12-04 | Added PUBLISH (`publish_post`) and HYPE CHECK (`src/hype_check.py`), wired into `src/main.py`. | FR-006 next step. |
| 2026-12-04 | `prompt_templates.py`: `ANTI_SLOP_PHRASES` and `BANNED_OPENERS` constants; the rendered prompt is byte-for-byte the same. | The hype check reads the same list instead of copying it. |
| 2026-12-04 | `main.py`: `--collect` became `--collect/--no-collect` (default: no collect); `review_brief` returns the approved brief's path (or `None`). | Needed for `python -m src.main --no-collect` and to hand the brief to PUBLISH. |
| 2026-12-04 | Real run 1 failed: the Instagram post ignored the carousel format (followed the template's layout), the LinkedIn post was 86 words, and the retry turned "two young daughters" into a hook "2 young daughters." Fix: carousel skeleton moved to the end of the prompt and declared to override the template; hook number taken from the source file (not only the key fact); length target added; spelled-out KB numbers now ground digits; slide checks fail when no slides are found. | The hype check caught real problems; the causes were in the publish prompt. |
| 2026-12-04 | Real run 2 failed: "hustle" (MONITOR titled the topic "...Side Hustle Journey" and the post copied it), 106 words, no `Visual:` on Slide 7. Fix: banned phrases also checked inside hashtags (`#SideHustle`); prompt says banned phrases apply to titles and hashtags even if the brief title uses one; word-count fix hint says how many words to add or cut; Slide 7 explicitly needs its own `Visual:` line. Real run 3: LinkedIn and Instagram both PASS on v1. | Same. |
| 2026-12-04 | Hype check rule `income_promise`; publish prompt keeps results attributed to the person. | Run 3's carousel turned Alex's $2,000 a month into "can earn you $2,000 monthly" and still passed. |
| 2026-12-04 | Banned-phrase check on suggested titles/angles and on the brief before approval; one automatic title rewrite, then a `WARNING`. Matcher moved to `content_pipeline.find_banned` (hype check uses the same one). | Run 2: MONITOR titled a topic "…Side Hustle Journey" and the post copied it. |
| 2026-12-04 | Removed the hard-coded fallback disclaimer ("Disclaimer: This post is for informational purposes only…") from `build_prompt`; it now inserts the exact sentence from `brand_guidelines.md` or raises `MissingDisclaimerError`. `content_pipeline.disclaimer_from_kb` replaced by `prompt_templates.brand_disclaimer`. | The fallback wording differed from the brand disclaimer, so a post using it would always fail the hype check. |
| 2026-12-04 | Real run (`python -m src.main --platform both`): LinkedIn v1 FAIL ("before diving in"), automatic retry v1b PASS; Instagram v1 PASS. | Verification. |
| 2026-12-04 | `income_promise` also flags promise wording without "you" (modal + earn/make/generate/bring in/income/revenue + amount or per month), unless the subject is a case-study person. | Run 4's carousel Slide 3 ("…can lead to earning $2,000 monthly…") passed the you-only rule. Re-checking all earlier posts flags exactly 2: that slide and run 3's "can earn you $2,000 monthly"; both were marked `status: ready` under the old rule and were left unchanged. |
