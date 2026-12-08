# Project Requirements

> **Traceability.** Each requirement has an ID (FR-001 … FR-010). The [requirements table](#requirements)
> links each ID to:
>
> - its Trello card
> - its status
> - where it lives in the repo
>
> Each requirement's acceptance criteria name the test file that checks them, or say "open" when there is no
> test. Commit messages start with the ID (`git log --grep "FR-006"`). This convention began on 2026-12-04:
> earlier commits (setup, PoC, the first Gradio commits) carry no ID, so use the dates in the change log to
> find them.

## Purpose

The Know-How Project turns curated source material into useful, traceable
content with the help of a language model.

## MVP Scope

- Load approved Markdown documents from separate Primary and Secondary knowledge bases.
- Build source-grounded prompts using reusable templates and the existing LLM integrations.
- Create an editable brief that requires human approval before publication.
- Generate LinkedIn and Instagram content through the Python pipeline and Gradio demo.
- Run the existing hype checks and render approved Instagram slides and LinkedIn covers.
- Support human feedback, revisions, and v1/v2 comparison without overwriting earlier drafts.
- Keep the command-line workflow available alongside the Gradio interface.

## Out of Scope for the MVP

- Vector databases, embeddings, or a full RAG infrastructure.
- Automatic publishing to social-media platforms.
- Calendar scheduling and social-media analytics.
- Multi-client authentication, billing, and production cloud deployment.
- Automatic approval of research, case studies, briefs, or generated posts.
- Our own team stories in `knowledge_base/primary/team_stories.md` (the file and its skip logic stay; decision 2026-12-08).
- Blind human scoring of our posts vs ChatGPT's (the files stay in `comparison/blind/`; decision 2026-12-08).

## Kanban Links

- [Project Kanban board](https://trello.com/b/7D7iVlyy/ac-pt-oct-2026project2)
- Cards:
  - FR-001 Project setup, repo & specs: https://trello.com/c/3Up8IjSz
  - FR-002 Primary KB: https://trello.com/c/xoi2UDiA
    - Playbook card: https://trello.com/c/slGZUpGA
  - FR-003 Secondary KB: https://trello.com/c/bXQXS7Y6
  - FR-004 Markdown ingestion & KB loader: https://trello.com/c/6DEhy685
  - FR-005 Anti-slop prompt templates & LLM integration: https://trello.com/c/Q9FDWkJV
  - Fix pipeline after FR-004/FR-005: https://trello.com/c/UjkxmCpG
  - FR-006 Content pipeline: https://trello.com/c/ZLTsntfm
  - FR-007 Uniqueness testing & docs: https://trello.com/c/yHoJHdDg
  - FR-008 Final presentation & demo: https://trello.com/c/XGIKtApQ
  - FR-009 Case collector: no separate card; part of FR-003 / FR-006
  - FR-010 Gradio demo interface: https://trello.com/c/0lTtxAL6
- Board screenshots: planning, midpoint and final, saved in [`docs/kanban/`](docs/kanban/)
  (`01_planning.png`, `02_midpoint.png`, `03_final.png`).

## AI Agent Rules

- Keep Primary company knowledge separate from Secondary research and case studies.
- Use only approved knowledge-base documents for generated factual claims.
- Never invent numbers, sources, customer results, or case-study details.
- Preserve human approval gates before publishing or rendering content.
- Reuse existing pipeline, hype-check, and image-renderer functions instead of duplicating workflow logic.
- Keep API keys and local environment files out of source control.
- Prefer small, testable changes and keep the CLI working when extending the UI.
- Treat vector stores and full RAG as optional stretch work, not MVP requirements.

## Requirements

| ID | Requirement | Trello card | Status | Where in the code/repo |
|---|---|---|---|---|
| FR-001 | Project setup, repo & specs | [3Up8IjSz](https://trello.com/c/3Up8IjSz) | Done | `README.md`, `PROJECT_REQUIREMENTS.md`, `requirements.txt`, `.env.example`, `.gitignore`, `config/vscode_agent.json`, `tests/` |
| FR-002 | Primary KB: brand guidelines, playbook, past content, team stories | [xoi2UDiA](https://trello.com/c/xoi2UDiA), playbook [slGZUpGA](https://trello.com/c/slGZUpGA) | Done (team stories out of MVP scope) | `knowledge_base/primary/`: `brand_guidelines.md`, `playbook.md`, `past_content/`, `team_stories.md`; `config/brand.json` |
| FR-003 | Secondary KB: approved public case studies | [bXQXS7Y6](https://trello.com/c/bXQXS7Y6) | Done | `knowledge_base/secondary/case_studies/` (5 approved, 1 rejected) |
| FR-004 | Markdown ingestion & KB loader (approved-only) | [6DEhy685](https://trello.com/c/6DEhy685), fix [UjkxmCpG](https://trello.com/c/UjkxmCpG) | Done | `src/knowledge_base.py`, `src/document_processor.py`, `load_approved_items` in `src/content_pipeline.py` |
| FR-005 | Anti-slop prompt templates & LLM integration | [Q9FDWkJV](https://trello.com/c/Q9FDWkJV), fix [UjkxmCpG](https://trello.com/c/UjkxmCpG) | Done | `src/prompt_templates.py`, `templates/`, `src/llm_integration.py`, `poc.py` |
| FR-006 | Content pipeline document → monitor → brief → publish → iterate, text + images | [ZLTsntfm](https://trello.com/c/ZLTsntfm), playbook [slGZUpGA](https://trello.com/c/slGZUpGA) | Done | `src/content_pipeline.py`, `src/main.py`, `src/hype_check.py`, `src/fact_check.py`, `src/image_renderer.py`, `src/change_summary.py`, `src/brand_config.py`, `assets/`; runs are written to `outputs/` (untracked), curated runs in `examples/` |
| FR-007 | Uniqueness testing & docs | [yHoJHdDg](https://trello.com/c/yHoJHdDg) | Done (blind scoring out of MVP scope) | `src/compare.py`, `comparison/`, `tests/test_compare.py` |
| FR-008 | Final presentation & demo | [XGIKtApQ](https://trello.com/c/XGIKtApQ) | Open | Demo: `app.py` (FR-010); evidence: `comparison/`; screenshots: `docs/kanban/` |
| FR-009 | Case collector (web search → drafts → human approval) | no separate card; part of FR-003 / FR-006 | Done | `src/case_collector.py`, `run_case_collector` in `src/content_pipeline.py`, `--collect` in `src/main.py` |
| FR-010 | Gradio demo interface | [0lTtxAL6](https://trello.com/c/0lTtxAL6) | Done | `app.py`, `src/app.py`, `tests/test_gradio_app.py` |

## FR-001 — Project setup, repo & specs

### Acceptance criteria

- [x] The repo has `src/`, `tests/`, `templates/`, `config/` and `knowledge_base/primary/` +
      `knowledge_base/secondary/` (first commit `acc1054`, 2026-12-03).
- [x] `requirements.txt` lists every package the code imports: python-dotenv, markdown, openai, anthropic,
      pytest, pillow, gradio, reportlab.
- [x] `.env.example` lists `LLM_PROVIDER`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` and `PUBLISH_MODEL`.
      `.env` is in `.gitignore`.
- [x] `README.md` explains the PoC, how to run each step, and the uniqueness evidence. This file holds the
      requirements, acceptance criteria, prompt log and change log.
- [x] `pytest tests` runs without any API call (LLM mocked). On 2026-12-08, after `pip install -r requirements.txt`:
      373 passed, including `tests/test_gradio_app.py`. A guard fixture in `tests/test_gradio_app.py` fails any
      test that reaches the real `generate_text`.
- [x] Generated runs are not tracked: `outputs/` is in `.gitignore`; three curated runs + the PoC posts are in
      `examples/`. The CLI and the Gradio app work without `outputs/` (checked in a clean copy, 2026-12-06).

## FR-002 — Primary KB

### Acceptance criteria

- [x] `brand_guidelines.md` contains:
      - tone and audience
      - banned words and phrases
      - the exact disclaimer
      - the honesty rule
      - headline rules
      - visual identity

      The code reads the banned phrases and the disclaimer from this file; nothing is hard-coded.
      Test: `tests/test_publish_hype_check.py` (`test_banned_phrases_read_from_brand_guidelines`,
      `test_changing_brand_file_changes_the_rules`, `test_disclaimer_read_from_brand_guidelines`).
- [x] `playbook.md` has `status: approved` on its first line (approved 2026-12-06). It holds 4 pillars with
      4–6 tips each, at least 2 steps per tip, and no figures. Tests: `tests/test_story_tip.py`
      (`PlaybookApprovalTests`, `test_real_playbook_parses_with_4_to_6_tips_per_pillar_and_no_numbers`).
- [x] The playbook is advice, not a fact source: its numbers never ground a post. Test: `tests/test_story_tip.py`
      (`test_playbook_is_not_a_fact_source`).
- [x] `past_content/` holds 4 approved sample posts (`sample_01.md` … `sample_04.md`, with slide images), so
      the model can follow our text + carousel style. Open: no test checks that they are used.
- [x] `team_stories.md` is only for our own stories. While it holds only its instruction comment, it is
      skipped (`has_content` in `src/knowledge_base.py`). Open: no test for this skip.
- Out of MVP scope (decision 2026-12-08): `team_stories.md` has no story yet.

## FR-003 — Secondary KB: approved public case studies

### Acceptance criteria

- [x] One file per person in `knowledge_base/secondary/case_studies/`, with front matter (`status`, `name`,
      `source_url`, `collected`) and the source cited. Ana Colak Fustin appears in one file only
      (deduplicated 2026-12-04).
- [x] Only `status: approved` cases reach the AI. A draft's facts never reach a prompt, a brief or the numbers
      check. Tests:
      - `tests/test_content_pipeline.py`: `test_prompt_contains_approved_case_text`,
        `test_draft_case_fact_becomes_not_stated`
      - `tests/test_publish_hype_check.py`: `test_draft_case_numbers_are_not_grounded`
      - `tests/test_compare.py`: `test_draft_case_files_are_not_a_source`
- [x] A person checks every fact against the source before setting `status: approved`. A rejected case keeps
      `status: rejected` (`amy-porterfield-student-unnamed.md`). This is a manual step, with a review
      checklist in each file.
- [x] A number in a post counts as grounded only if it appears in an approved case file or the approved brief.
      Tests: `tests/test_publish_hype_check.py` (`test_numbers_in_kb_or_brief_pass`,
      `test_numbers_not_in_kb_are_flagged`).
- [x] Case-study people are told as their story, never as ours, and never shown in a photo. Test:
      `tests/test_publish_hype_check.py` (`test_people_from_case_studies` + the visuals check).

## FR-004 — Markdown ingestion & KB loader (approved-only)

### Acceptance criteria

- [x] `KnowledgeBase.load_collection` reads `.md`, `.txt` and `.json` files and splits Markdown into sections
      (`parse_markdown_sections` in `src/document_processor.py`).
- [x] It skips empty or comment-only documents and unapproved documents, each with a warning
      ("Skipped unapproved document: …"). Test: `tests/test_story_tip.py` (`test_draft_playbook_is_not_loaded`).
- [x] The playbook loads only when its FIRST line is `status: approved`. Any other file whose first line is a
      status must say approved. Tests: `tests/test_story_tip.py` (`test_approved_must_be_the_first_line`,
      `test_playbook_without_status_line_is_not_loaded`, `test_other_primary_files_keep_loading`).
- [x] `load_approved_items` returns primary + secondary items. The brand guidelines are never a fact source.
      Test: `tests/test_content_pipeline.py` (`test_brand_guidelines_are_not_a_fact_source`).
- [x] Unit tests for `src/document_processor.py` (`read_text`, `parse_markdown_sections`, `chunk_text`) and for
      loading `.txt` / `.json` files, empty / comment-only files and draft files: `tests/test_document_processor.py`
      (18 tests, 2026-12-08).

## FR-005 — Anti-slop prompt templates & LLM integration

### Acceptance criteria

- [x] `templates/` holds 3 formats (`claim_vs_reality_carousel.md`, `trade_off_card.md`, `bias_breakdown.md`)
      in the story + tip order. `build_prompt` loads them. Test: `tests/test_story_tip.py`
      (`test_templates_follow_the_story_tip_order`).
- [x] `ANTI_SLOP_PHRASES` and `BANNED_OPENERS` live in one place (`src/prompt_templates.py`), and the hype check
      reads the same list. Tests: `tests/test_publish_hype_check.py` (`test_banned_phrases_read_from_brand_guidelines`,
      `test_anti_slop_phrase_and_variants`).
- [x] There is one disclaimer source (`brand_disclaimer`). If the guidelines have none, the pipeline stops
      with `MissingDisclaimerError` before any LLM call. Tests: `tests/test_publish_hype_check.py`
      (`test_missing_disclaimer_stops_with_clear_error`, `test_cli_stops_before_any_llm_call`).
- [x] `generate_text` in `src/llm_integration.py` works with OpenAI or Anthropic. The provider comes from
      `LLM_PROVIDER` / `--provider`, and keys come only from the environment. Tests replace it with a fake,
      so no test calls an API.
- [x] Tests for `src/llm_integration.py` itself: provider switch, keys from the environment, missing key stops
      before any call, empty answers, unknown provider, `save_output`. The OpenAI / Anthropic clients are fakes:
      `tests/test_llm_integration.py` (10 tests, 2026-12-08).

## FR-006 — Content pipeline (document → monitor → brief → publish → iterate)

Status: DOCUMENT done (FR-004). MONITOR and BRIEF built (2026-12-04).
PUBLISH and HYPE CHECK built (2026-12-04). IMAGES built (2026-12-04). ITERATE built (2026-12-04).
Content model changed to STORY + PRACTICAL TIP (2026-12-04): every post = one real story from an approved case
+ one practical tip from our playbook. The pipeline stops if the playbook is not approved; it was approved on
2026-12-06 (`441e4fc`).

### Acceptance criteria — Content model: STORY + PRACTICAL TIP

- [x] PLAYBOOK `knowledge_base/primary/playbook.md` (drafted as `status: draft`, reviewed and set to `status: approved`
      on 2026-12-06):
      the 4 content pillars Find it / Package it / Price it / Reality check, 5 tips each as `### Tip: <title>` with
      2–3 actionable `- ` steps (steps, checklists, questions to ask), brand voice, general advice only, no digits,
      prices or income figures (a figure would need an approved source, cited).
- [x] The KB loader uses the playbook only when its FIRST line is `status: approved` (`REVIEWED_FILES`); any other
      primary file whose first line is `status: …` must say approved; files without a status line (brand
      guidelines) load as before. The playbook is advice, not a fact source: its words never ground a number.
- [x] No approved playbook → `python -m src.main` stops before any LLM call ("No approved playbook…"), like the
      missing disclaimer. `--kb <folder>` picks another knowledge base folder.
- [x] Every post: Hook (real fact from a case) → Lesson → Tip (2–3 concrete steps from the playbook) → Reality check
      → Question + exact disclaimer. The 3 templates follow this order (Hook / Lesson / Tip / Reality check / Close);
      each keeps its own angle for the lesson (claim vs reality, trade-off, bias).
- [x] LinkedIn structure: hook; story (2 sentences, third person, the person's facts only); lesson (2 sentences,
      "we"); tip intro line ending with ":" ("Our tip, if you want to try this:"); 2–3 numbered steps for the reader;
      reality check (2 sentences); question; disclaimer.
- [x] Instagram slides: 1 hook (cover), 2 story, 3 lesson, 4 tip step 1 ("Our tip, step 1:"), 5 tip step 2
      ("Step 2:", optional "Step 3:"), 6 reality check (terracotta theme, `slide_themes` "6"), 7 question + disclaimer.
- [x] Story vs advice is explicit: the story is told in the third person with the person's name and only their
      facts; the tip is "our tip", in our voice, with no added figures, never presented as what the person did.
      The prompt marker is platform-specific (LinkedIn intro line / Instagram slide labels).
- [x] MONITOR: `suggest_topics` asks for a `pillar` (one of the 4) and the exact `tip` title for each case, with the
      playbook's tips listed per pillar; `clean_topic` keeps them only if the tip exists under that pillar
      (case, quotes, "Tip:" ignored; closest title if ≥50% of its words match), else "not stated". The topic
      list shows "Tip: <pillar> — <tip> (playbook)".
- [x] Topics use different pillars: the topics prompt asks for a DIFFERENT pillar per topic. If the LLM still
      repeats one, the later topics get ONE re-pairing call (`vary_pillars`) offering only the free pillars and their
      tips; the story is kept and the list shows "(pillar changed for variety, was: …)". If re-pairing fails, the topic
      keeps its pillar with a NOTE. No call when there are no duplicates or no free pillar. "not stated" pillars do
      not count as duplicates.
- [x] Pillar rotation: `pillar_history()` counts the `Pillar:` of every approved `outputs/*/brief.md`.
      `suggest_topics(history=…)` prefers the least-used pillars (the 3 least used, plus ties; no history or all
      equal = any different pillars, as before), tells the LLM the counts, re-pairs a topic on a non-preferred
      pillar in the same single repair call, and lists the least-used pillar first. The CLI prints the history.
- [x] `--pillar "<name>"` (any case; unknown names rejected) forces one pillar for every suggested topic of the
      run, with different tips where possible; with `--topic` it is ignored with a note.
- [x] BRIEF: story fact + source AND `Pillar`, `Tip`, `Tip source: primary/playbook.md`, and a section
      "Tip steps (from the playbook: our advice, not the case)" with the tip's steps copied from the playbook;
      two rules saying whose story it is and that the tip is ours.
- [x] HYPE CHECK `has_tip` ("Has a practical tip (has_tip)"): at least 2 actionable reader steps. LinkedIn: a line
      ending with ":" followed by numbered or bulleted steps. Instagram: slides whose headline or text starts with
      "Step N:" / "Our tip, step N:". A step that starts with he/she/they/his/her… or names a case-study person is
      story, not a step. Story-only posts fail ("Story only: no practical tip…") and are retried with that fix.
- [x] "Step 1:" labels are not numbers to ground (numbers check, fact check); tip steps are not fact-checked
      against the case (they are our advice).
- [x] Tests (`tests/test_story_tip.py`, LLM mocked): playbook approval filter (approved / draft / no status /
      status not on the first line / other primary files), the real playbook is approved and loaded
      (`test_real_playbook_is_approved_and_loaded`) and parses with 4–6 tips per pillar and no digits, main stops before the LLM without it, parsing and `find_tip`, pillar + tip in
      MONITOR and the brief, templates and formats in the new order, slide 6 reality theme, `has_tip` pass/fail
      cases on both platforms, story-only post retried with the tip fix.

### Acceptance criteria — MONITOR

- [x] `suggest_topics(kb)` returns up to 3 topic ideas from **one** LLM call.
- [x] Only primary documents and `status: approved` secondary documents are sent to the LLM; drafts never are.
- [x] Each idea has: title, angle, key fact, source file, suggested template
      (`claim_vs_reality` / `bias_breakdown` / `trade_off_card`).
- [x] Each document is labelled `=== FILE: <path> ===` in the prompt, so the LLM returns the file path,
      not the citation line inside a case file.
- [x] The key fact must be copied word for word (ignoring case, spacing, `**`, quotes, a leading "- ",
      and dash variants: "full‑time" with U+2011 matches "full-time") from an approved file.
      If the LLM names the wrong file, the file that contains the fact is used.
- [x] If the fact is slightly reworded, the closest bullet line of the named file is used instead,
      copied from the file ("Label: value"), never the LLM's wording. The line must hold every number of the
      fact and at least 60% of its content words. Otherwise fact and source become "not stated" (a merged
      fact, a changed number or an unrelated sentence still do). Brand guidelines are rules, never a fact source.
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
- [x] LinkedIn prompt asks for a fixed structure, not only a word count (since the story + tip model: hook,
      story, lesson, tip intro + 2–3 steps, reality check, question, disclaimer; about 150–180 words).
- [x] LinkedIn length retry is concrete: too short → "add ONE new paragraph of exactly 2 sentences right before
      the question, do NOT shorten anything", built on up to 3 case details not yet in the post; too long →
      "remove the second sentence of one numbered point".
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
      Length fix: short / long / fine cases; the LinkedIn retry prompt carries it, the Instagram one does not.

### Acceptance criteria — IMAGES (`src/image_renderer.py`, Pillow, no LLM) — slide design v2

- [x] Visual identity in one place: `config/brand.json` (read by the code) and a matching
      "## Visual identity" section in `brand_guidelines.md` (a test keeps the colours in sync).
      Palette: dark green #2F4A3A, terracotta #C4673F, cream #F4EDE4, near-black #1E1E1E.
      Font: Inter (SIL Open Font License, bundled in `assets/fonts/` with `OFL.txt`): ExtraBold headlines,
      Black hero numbers, Medium body, Regular disclaimer and tagline, SemiBold logo.
      Logo text "The Know How", tagline "Grow what you know".
- [x] Slide themes (`slide_themes` in `brand.json`): slide 1 (cover) dark green with cream text; content slides
      cream with near-black text; slide 6 (reality check; slide 4 before the story + tip model) terracotta with
      cream text; slide 7 dark green.
      The LinkedIn cover uses the green cover theme.
- [x] Numbers are highlighted: terracotta on cream, cream on the terracotta slide, cream on a terracotta box on
      green slides (terracotta text on green is only 2.48:1, so it is never used).
- [x] Contrast is checked when `brand.json` is loaded: every text and number colour against its background
      (or box) must meet WCAG AA. All text is 28px or larger ("large text"), so AA is 3:1. Current values:
      cream/green 8.36:1, near-black/cream 14.35:1, cream/terracotta and terracotta/cream 3.37:1.
      A palette below AA is refused with the failing pair and its ratio.
- [x] Typography: cover headline 110px (min 80), other headlines 80px (min 60), hero number 180px (min 120),
      body 44px (min 36), disclaimer 34px (min 30).
- [x] Layout: the content block is centred vertically between the top bar and the footer. When a slide's text
      has a key number from the approved KB or brief (a $ / € / £ or % amount, a "k" amount, or 100 or more)
      that is not already in the title, it is shown big as the hero above the sentence. The sentence stays
      complete. Slide number (`3/7`) and the footer "The Know How · Grow what you know" are on every slide.
- [x] Only a post whose first line is `status: ready` is rendered; failed, draft or unmarked posts raise
      `PostNotReadyError` and no file is written.
- [x] Instagram: 7 PNGs, 1080x1350, `slides/slide_01.png` … `slide_07.png` in the run folder. Slide 7 shows
      the full exact disclaimer in its own block; a slide 7 without it is refused.
- [x] Text wraps by measured pixel width and never overflows the margins. Sizes step down to the minimums above;
      if the text still does not fit, or one word is wider than the slide, `TextDoesNotFitError` is raised instead
      of shrinking further. All slides are rendered before any file is written.
- [x] Words are copied exactly from the approved post (only markdown markers such as `**` are dropped), so the
      hype check still covers them. `Visual:` lines are not drawn; they go to `slides/visual_notes.md`.
- [x] Icons: one Lucide line icon (ISC licence, `assets/icons/lucide.ttf` + `LICENSE`) per Instagram slide, drawn
      above the headline (96px, min 72) as part of the centred block, in the theme's icon colour (terracotta on
      cream, cream on green and terracotta; checked for 3:1 contrast with the other colours). The LLM picks it:
      each slide has an `Icon:` line with a name from the allowlist in `config/brand.json` (`icons.allowed`,
      20 icons, each with a "use for" hint shown in the prompt). No people, money, trophy, rocket or clock icons.
      An unknown or missing icon is not drawn (the hype check fails it first). Icons are listed in
      `slides/visual_notes.md`. The LinkedIn cover has no icon.
- [x] LinkedIn: `linkedin_cover.png`, 1200x1200: hero number (if any) + the hook line.
- [x] Text-only images: no photos of people, no stock images, no money or hype symbols.
- [x] Flow: after a post is `status: ready`, `src/main.py` renders its images and prints the paths;
      `--no-images` skips this. A layout or colour error is printed and the post stays ready.
- [x] Standalone: `python -m src.image_renderer outputs/<run>/instagram_v1.md` (or a `linkedin_*.md`); the
      run's `brief.md` is used for the KB numbers when present (`--brief` to choose another).
- [x] Tests (`tests/test_image_renderer.py`): 7 PNGs at the right size, refusal of posts that are not ready,
      long text wraps with nothing in the margin, too-long text raises, disclaimer on slide 7, alternating
      backgrounds and text colours, typography sizes and weights, hero number from the KB above the sentence,
      number box on green, vertical centring, contrast of every theme, colours read from `config/brand.json`,
      unreadable colours refused.

### Acceptance criteria — IMAGES + headlines, slide design v3 (words-first headlines; replaces the v2 hero number and number boxes above)

- [x] Headlines are words: an insight, a tension or an honest truth from the story, max 6 words
      ("The first year was the slow part.", "She kept her day job.", "Nobody mentions the SEO part.").
      The publish prompt and `brand_guidelines.md` say: no number-only headline, no number at the start,
      the number belongs in the slide text, once.
- [x] Hype check "Slide titles: words first (no number-only or number-first)": flags a title that is only numbers
      and symbols ("6,000+", "$2,000") or starts with one ("6,000 Products Sold Worldwide", "$2,000 a month").
- [x] Hype check "Each number at most once per slide": the same number in a slide's headline, text or proof line
      (or twice in the text) is flagged; "Step 1:" labels do not count.
- [x] Headlines contain no numbers at all (prompt rule since run M, with the wrong/right example
      "He earned $2,000 a month" → "The money came slowly"); slide 1's number goes in its text, not its headline.
      When a number is repeated, the hype report says where and how to fix it, e.g. "Slide 1: $2,000 is in the
      headline and the text: rewrite the headline in words, with no number"; the retry gets this text.
- [x] No hero number: `hero_number`, `HERO_SIZES` and the hero block are removed; the LinkedIn cover shows only
      the hook. A number is drawn once, at body size, in its sentence.
- [x] No boxes behind numbers (`number_box` removed from `Theme` and `config/brand.json`). At most one subtle
      accent per slide: the first number of the slide text in the theme's number colour (terracotta on cream);
      on green and terracotta slides the number colour equals the text colour, so no accent. Headlines,
      disclaimer, proof line and the "1" of "Our tip, step 1:" are never accented.
- [x] Optional proof line: a `Proof:` line in the post (max 8 words, at most 2 per carousel, e.g.
      "6,000+ products · 50+ countries"), drawn small (30px, Regular) and quiet (text colour) above the footer,
      outside the centred block. Hype check "Proof lines: case-file numbers only": numbers must be in the brief's
      source case file (`Rules.case_numbers`), a proof line must hold a number, max 8 words; it is not slide text.
- [x] Kept: the palette (green / terracotta / cream / near-black), slide themes, ExtraBold headlines, icons,
      vertical centring, WCAG AA contrast check.
- [x] Tests: number-only / number-first titles flagged, word titles pass, repeated number flagged, proof line rules
      and parsing, no hero block, a number drawn once at body size, at most one number accent and no box,
      headline numbers and step labels not accented, LinkedIn cover without a big number.

### Acceptance criteria — Headlines (slide titles)

- [x] Rules in `brand_guidelines.md` ("## Headlines"): max 6 words; a real number from the KB OR a concrete truth
      or contrast; tension or curiosity ("5 weeks to the first client", "The part nobody posts about",
      "Test it before you build it"); results stay attributed to the person, never "you can earn".
- [x] The publish prompt for Instagram includes these rules, the vague words and the generic labels (read from
      the guidelines), and says which slide is the reality check (slide 6 since the story + tip model).
- [x] Hype check "Slide titles: no vague words": success, journey, unlock, dream, secret, ultimate (any form,
      case-insensitive, titles only), read from "### Vague words in headlines".
- [x] Hype check "Slide titles: not generic labels": a title that is only a label such as "The Claim",
      "The Reality", "Takeaway", "Key Takeaway", "Reflect", read from "### Generic headline labels".
- [x] "A number OR a concrete truth" is a prompt rule only: a rule-based check cannot judge "concrete".
- [x] Hype check "Every slide has an allowed Icon:": every slide needs an `Icon:` line whose name is in the
      allowlist (case and markdown tolerated). `Icon:` lines are not counted as slide text.

### Acceptance criteria — ITERATE (feedback loop, `src/main.py` + `revise_post` in `src/content_pipeline.py`)

- [x] After the posts are ready (and images rendered) the CLI asks `[f]eedback / [d]one`. On `f` the user types
      one line of free-text feedback; it is saved to `feedback_v1.md` in the run folder (never overwritten).
      End of input counts as done. `--no-iterate` skips the question (default: on).
- [x] One feedback per round goes to every ready post of the run; the prompt says to apply only the parts that
      fit that platform ("slide 1" is about the carousel).
- [x] `revise_post(post, feedback, brief_path, kb, platform, generate)` uses the PUBLISH prompt and rules (approved
      KB only, no invented numbers, no merged facts, no income promises, no label headlines, exact disclaimer) plus a
      REVISION block: the current post (without its status line), the feedback, "change only what the feedback
      asks; keep every other line word for word". The rules win over the feedback. A switch to another person's
      story uses only that person's case file. Refuses an unapproved brief and empty feedback.
- [x] v2 goes through the same loop as v1: hype check, exactly one automatic retry (`v2b`, still a revision with
      the feedback), then accept anyway / regenerate / quit, then the fact check. Saved as `linkedin_v2.md` /
      `instagram_v2.md`; v1 is never overwritten.
- [x] A v2 that does not pass is marked `status: failed`, not ready; the previous ready version stays current
      (the summary says "NOT READY (…_v2b.md); …_v1.md stays the ready version") and the next round revises it.
- [x] Images for ready v2 posts go to `slides_v2/` (7 PNGs + `visual_notes.md`) and `linkedin_cover_v2.png`;
      v1 images are kept. `python -m src.image_renderer` uses the same names for any `_vN` post.
- [x] More rounds until `[d]one`: v3, v4…, `feedback_v2.md`, `changes_v2_to_v3.md`. The round number skips
      versions, feedback or change files already in the folder.
- [x] The fact check and the LinkedIn length fix follow the person the post is about: the brief's source, or the
      case of another person the revised post names (and not the brief's person).
- [x] Change summary `changes_v1_to_v2.md` (`src/change_summary.py`, no LLM): the feedback; per platform the status
      and a short list of what changed (Instagram slide by slide: headline, text, icon, visual, caption; LinkedIn
      paragraph by paragraph); hype check v1 vs v2 (table) and fact check v1 vs v2.
- [x] Tests (`tests/test_iterate.py`, LLM mocked): feedback saved; v2 created and v1 untouched; v2 in hype_report;
      a failing v2 not marked ready (one retry only); multiple rounds create v2, v3; images in `slides_v2/` and
      `linkedin_cover_v2.png`; story switch for the fact check; change summary contents.

### Acceptance criteria — Second post type: TIP ONLY (2026-12-08)

- [x] Two post types, chosen per run: **Story + tip** (default, unchanged) and **Tip only** (one playbook tip, no
      story). The brief's `- **Post type:** tip` line marks a tip-only brief; older briefs count as story + tip.
- [x] MONITOR for tips without an LLM call (`suggest_tip_topics`): least-used pillar first (`pillar_history`), then
      the least-used tip in it (`tip_history`, approved briefs of both types), one tip per pillar.
- [x] Free-text topic + Tip only: a tip whose title matches is used directly; otherwise one LLM call picks the tip.
- [x] Tip brief (`render_tip_brief`, no LLM): pillar, tip, its steps, angle from the pillar's "Use this pillar for"
      line, key fact / source "not stated", rules: no story, no invented people, no numbers.
- [x] PUBLISH prompt for tip posts (`_tip_publish_prompt`): only brand guidelines + playbook are sent (no case files,
      no past posts), structure Hook → Problem → Why it matters → Tip steps → Reality check → Question + disclaimer;
      Instagram: same 7 slide positions, no proof lines. ITERATE keeps the tip structure and refuses to add a story.
- [x] Hype check for tip posts: "No numbers (tip-only post)" (any number fails, also from the KB or as an estimate),
      "No real people (tip-only post)", no hook-number check. Story posts keep every check. No fact-check call.
- [x] CLI `--type tip`; app: "Post type" radio, empty topic uses the next tip, the story formats are hidden.
- [x] Tests: `tests/test_tip_only.py` (22 tests, LLM mocked). Real run (gpt-4o): "Package it / Turn what you do
      into steps", LinkedIn and Instagram PASS on the first try, slides rendered.

## Prompt tracking log

The prompt log covers the build steps up to the FR-007 comparison (2026-12-06). Later work (README, clean-up,
FR-010 usability and fixes) is recorded only in the change log below and in the commit messages.

| Date | Goal | What changed |
|------|------|--------------|
| 2026-12-04 | Card 6 (FR-006): build MONITOR and BRIEF of the content pipeline, with human approval in the CLI. Do not build publish, hype check, images or iterate. | `src/content_pipeline.py`: `suggest_topics`, `create_brief`, `save_brief`, `approve_brief`, `brief_is_approved`, `run_case_collector`, plus KB grounding checks. `src/main.py`: new CLI (`--topic`, `--platform`, `--template`, `--collect`, `--provider`, `--model`) with topic picking and the a/e/r/q approval loop. `tests/test_content_pipeline.py`: 16 tests, LLM mocked. This file: FR-006 acceptance criteria and this log. README: usage. |
| 2026-12-04 | Fix MONITOR bug: every suggested topic showed "Fact: not stated (not stated)" and generic angles. Find the cause, keep real facts + source files, make angles specific, add tests. | Cause: the prompt asked for the path "after 'Source:'", and the case file has its own `Source: Side Hustle School…` line, so the LLM returned that citation; no file matched, so the (real) fact was blanked too. Fix in `src/content_pipeline.py`: `=== FILE: path ===` labels, a `file` field with the allowed paths listed, fallback to the file containing the fact, word-for-word fact check, brand guidelines excluded as a fact source, angle rules (name the person, no stats not in the files) and an angle number check. Tests: prompt contains the approved case text; expected LLM format keeps fact + source; citation-instead-of-path regression; invented angle number dropped (20 tests). |
| 2026-12-04 | Card 6 (FR-006), next step: build PUBLISH + HYPE CHECK only (no images, no iterate). LinkedIn post + 7-slide Instagram carousel from the approved brief; rule-based hype check (banned phrases from brand guidelines + anti-slop list, exact disclaimer, length/format, numbers grounded in KB or `(estimate)`, generic visuals) with `hype_report.md`; one automatic retry, then accept / regenerate / quit; standalone hype check for ChatGPT's Post B; tests with the LLM mocked. | `src/content_pipeline.py`: `publish_post`, `save_post`, `mark_post`, `disclaimer_from_kb`, platform format specs. New `src/hype_check.py` (checks, report, CLI). `src/main.py`: publish + hype check + retry flow, `--no-collect`, `--brief`. `src/prompt_templates.py`: anti-slop phrases moved to constants (prompt text unchanged). `tests/test_publish_hype_check.py`: 44 tests (64 in total). First real runs failed the hype check for real reasons; the prompt was then tightened (see change log). |
| 2026-12-04 | FR-006 follow-up, 3 fixes from the last runs: (1) no income promises — prompt rule + hype check `income_promise`; (2) banned words in topics and briefs — check titles/angles and the brief before approval, rewrite the title once, then warn; (3) disclaimer from one source — remove the hard-coded fallback in `prompt_templates.py`, stop with a clear error if `brand_guidelines.md` has none. Tests, one real run. | `prompt_templates.py`: `brand_disclaimer` + `MissingDisclaimerError` (the only disclaimer source; fallback removed). `content_pipeline.py`: shared `all_banned_phrases` / `find_banned`, `check_topic_banned` (one rewrite, then `warning`), `banned_in_brief`, income-promise rule in the publish prompt. `hype_check.py`: `check_income_promise`. `main.py`: topic/brief warnings, disclaimer checked before any LLM call. 14 new tests (78 in total). |
| 2026-12-04 | Extend `income_promise` to catch promises without "you" (e.g. "Creating useful templates and workflows can lead to earning $2,000 monthly"). | `hype_check.py`: `_PROMISE` pattern + `_attributed` exception for case-study people as subject; publish prompt gives this example too. 2 new tests (80 in total). Checked against all 13 posts generated so far: only the 2 real promises are flagged. |
| 2026-12-04 | Card 6 (FR-006), next step: IMAGES only. Visual identity (palette proposed first, 3–4 hex colours, one open-licence font, logo text + tagline) in `brand_guidelines.md` and `config/brand.json`; Pillow renderer for 7 Instagram slides (1080x1350) and a LinkedIn cover (1200x1200) from ready posts only; exact words, wrap without overflow, error instead of unreadable text; visual ideas to `visual_notes.md`; `--no-images` + standalone CLI; tests; one real run. | New `src/image_renderer.py`, `config/brand.json`, `assets/fonts/` (Inter + OFL licence + README). `brand_guidelines.md`: "Visual identity" section. `src/main.py`: images after ready posts, `--images/--no-images`. `requirements.txt`: `pillow>=10.0`. `tests/test_image_renderer.py`: 18 tests (98 in total). |
| 2026-12-04 | Slide design v2 and headlines (FR-006 images): new 4-colour palette with alternating slide backgrounds and highlighted numbers (WCAG AA checked); ExtraBold / Black headlines (cover ~110px, others ~80px), Medium body ~44px; vertically centred content; big hero number from the KB above its sentence; headline rules (max 6 words, number or concrete truth, tension, no vague words, results attributed) in the publish prompt and hype check; re-render the last ready post. | `config/brand.json` v2 (colours, themes, slide_themes, font roles); `brand_guidelines.md`: Visual identity rewritten + new "Headlines" section with "Vague words in headlines" and "Generic headline labels" lists; `assets/fonts/`: Inter Medium, ExtraBold, Black added. `src/image_renderer.py`: themes, contrast check, hero number, inline number highlight, vertical centring; takes the hype-check `Rules` (disclaimer + KB numbers). `src/content_pipeline.py`: `bullets_under`, `vague_headline_words`, `generic_headline_labels`, headline rules + slide 4 role in the Instagram prompt. `src/hype_check.py`: 2 title checks, `number_matches` / `normalise_number`. Tests: 113 in total (15 new). |
| 2026-12-04 | Add icons referring to the headline, with the LLM picking from an allowlist. | `assets/icons/` (Lucide 1.87.0 font, ISC `LICENSE`, README); `config/brand.json`: `icons` (font, 20 allowed names with codepoint and "use for") + an `icon` colour per theme; new `src/brand_config.py` (`icon_allowlist`); `brand_guidelines.md`: Icons bullet. `content_pipeline.py`: `Icon:` line in the carousel skeleton, icon list in the prompt, slide 7 needs its own `Icon:` too; banned matcher catches a dropped final "e" ("navigate" → "Navigating", "hustle" → "hustling"). `hype_check.py`: `Icon:` parsing + allowlist check. `image_renderer.py`: icon drawn above the headline, icon colour in the contrast check, icons in `visual_notes.md`. Tests: 128 in total (15 new). |
| 2026-12-04 | Fixes from the second run (FR-006): (1) no merged facts — publish-prompt rule + optional AI-assisted fact check (`--fact-check`, default on, one extra LLM call, flags only, "Fact check (AI-assisted, needs human review)" in `hype_report.md`); (2) weak headlines — flag "Label: …" titles, add "Challenges faced" and similar to the guidelines; (3) LinkedIn length — "aim for about 160 words (minimum 120, maximum 200)", `PUBLISH_MODEL` in `.env.example`, clear message when length still fails after the retry. Tests, one real run. | New `src/fact_check.py` (sentences with numbers, prompt with the brief's source case, JSON parsing; unreadable or skipped answers are flagged, never treated as supported; `render_section`). `src/main.py`: `--fact-check/--no-fact-check`, `publish_model()` / `PUBLISH_MODEL`, fact check at temperature 0 on ready posts, `LENGTH STILL FAILS …` message, end-of-run `--- SUMMARY ---`. `src/content_pipeline.py`: merged-facts rule, length wording, slide 4 / slide 7 headlines must state the content (not "Reality check" / "Takeaway"). `src/hype_check.py`: label + colon check. `brand_guidelines.md`: 2 headline rules + 10 generic titles. `.env.example`: `PUBLISH_MODEL`. Tests: 140 in total (12 new). |
| 2026-12-04 | (1) LinkedIn: ask for a fixed structure instead of a word count; (2) make the length retry concrete ("add one more paragraph with this detail from the case: …"). Run again. | `content_pipeline.py` `LINKEDIN_FORMAT`: hook / 2 context paragraphs × 2 sentences / 3 numbered points × 2 sentences / question / disclaimer. `main.py`: `case_details`, `length_fix_instruction`, added to the fix instructions when the LinkedIn length check fails. `fact_check.py`: list markers ("1.") stripped before splitting sentences. Tests: structure in the prompt, length fix short/long/fine, retry prompt carries it, list markers. |
| 2026-12-04 | Fix the key fact "not stated" issue in the brief. | `content_pipeline.py`: `_normalise` maps every dash to "-", drops quotes and a leading "- "; new `source_lines`, `closest_source_line` (CLOSE_MATCH 0.6, all numbers must match); `clean_topic` uses the file's own line when the LLM reworded the fact. Tests: plain hyphen + quotes match, reworded fact → source line, other number / unrelated → "not stated", `source_lines` skips front matter and "not stated". |
| 2026-12-04 | Card 6 (FR-006), last build step: ITERATE only. Feedback loop `[f]eedback / [d]one` after the ready posts, feedback saved to `feedback_v1.md`; `revise_post` -> v2 with the publish rules, changing only what the feedback asks; hype check + fact check + one retry on v2; images in `slides_v2/` and `linkedin_cover_v2.png`; never overwrite v1; more rounds (v3, v4…); `changes_v1_to_v2.md` (feedback, what changed, hype + fact check v1 vs v2). Tests with mocked LLM; one real run with one round; update requirements + README usage. | `content_pipeline.py`: `_publish_prompt(revision=…)`, `_revision_block`, `revise_post`, `story_items`, `case_name`, `version_label(attempt, round_no)`, `version_round`, `save_post(…, round_no)`. `main.py`: `publish_platform(…, round_no, write)` (one loop for publish and revise; fresh outcome per round), `check_facts`, `print_summary`, `next_round`, `ask_feedback`, `save_feedback`, `revise_round`, `iterate`, `--iterate/--no-iterate`. `change_summary.py` (new). `fact_check.source_text` and `case_details` follow the person in the post. `image_renderer`: `slides_dir_name`, `cover_name`. `tests/test_iterate.py` (24 tests). README usage. |
| 2026-12-04 | Change the content model to STORY + PRACTICAL TIP: (1) draft a playbook by the 4 pillars (Find it / Package it / Price it / Reality check), 4–6 tips each, no figures, `status: draft`, loaded only once approved; (2) every post Hook → Lesson → Tip (2–3 steps) → Reality check → Question + disclaimer, Instagram slides in the same order, story vs advice clear; (3) brief has story fact + source and pillar + tip, MONITOR pairs each case with a pillar; (4) hype check `has_tip`; (5) tests, one real run. | `knowledge_base/primary/playbook.md` (new, draft). `knowledge_base.py`: `REVIEWED_FILES`, `first_line_status`, `needs_review_skip`. `content_pipeline.py`: `PILLARS`, `playbook_tips`, `find_tip`, `require_playbook`, `MissingPlaybookError`, `_playbook_rules`, pillar/tip in topics + `clean_topic` + brief, content-model section and `_tip_marker` in the publish prompt, new `LINKEDIN_FORMAT` / `INSTAGRAM_FORMAT`; playbook is not a fact source. Templates rewritten (Hook / Lesson / Tip / Reality check / Close). `brand.json`: reality theme on slide 6. `hype_check.py`: `check_has_tip`, `tip_steps`, `STEP_LABEL`. `fact_check.py`: skips tip steps and step labels. `main.py`: playbook check before any LLM call, `--kb`, tip line in the topic list. `tests/test_story_tip.py` (35 tests); fixtures now have a tip and an approved test playbook. |
| 2026-12-05 | Make suggested topics use different pillars (run J gave all three "Reality check"). | Topics prompt: "Use a DIFFERENT pillar for every topic". `content_pipeline.py`: `vary_pillars` + `_repair_pillars_prompt` (one re-pairing call for repeated pillars, free pillars only, then a `pillar_note`), called in `suggest_topics`; `resolve_topic` keeps `original_pillar` / `pillar_note`. `main.show_topics` prints the change or the note. Tests: `DifferentPillarTests` (7). |
| 2026-12-05 | Pillar rotation (FR-006 monitor): small history of pillars used (from previous runs' brief.md), prefer the least-used pillars so all 4 come up over time, still one different pillar per topic; new `--pillar "<name>"` to force one pillar; tests (unused "Price it" first, --pillar forces it, no history as today); 2 real runs of the topic step. | History from approved briefs, no new file. `content_pipeline.py`: `pillar_history`, `preferred_pillars`, `_rotation_rules`, `_by_history`; `vary_pillars(…, wanted, forced)` also re-pairs topics on a non-preferred pillar (same one repair call); `suggest_topics(…, history, pillar)`. `main.py`: `--pillar` (`pillar_choice`), `show_rotation`, `pick_topics(…, pillar, history)`. Tests: `PillarRotationTests` (8). |
| 2026-12-05 | Fix slide 1 of run K to match the case file; slide design v3: no number-as-hero. Headlines are words (max 6, insight / tension / honest truth), no number-only or number-first headline (prompt + hype check); remove the hero block; a number at most once per slide, normal size, in the body; optional small proof line with case-file numbers only; no boxes, at most one subtle terracotta accent per slide; keep palette, bold headlines, centring. Update tests, re-render the last ready post. | `content_pipeline.py`: `_headline_rules` words-first, `Proof:` line in `INSTAGRAM_FORMAT`. `hype_check.py`: `_number_title`, checks "Slide titles: words first", "Each number at most once per slide", "Proof lines: case-file numbers only"; `split_instagram` reads `proof`; `Rules.case_numbers`. `image_renderer.py`: hero and number boxes removed, `draw_line` one accent, `draw_proof`, `segments` skips step labels. `config/brand.json`: `number_box` removed. `brand_guidelines.md`: Headlines + visual identity text. Tests: `WordsFirstHeadlineTests` (8), `DesignV3Tests` (8); fixture headline "Up to 400 a month" → "Her shop grew slowly". |
| 2026-12-05 | Run M (`--platform both`): Instagram failed 3 times on "Each number at most once per slide" (gpt-4o kept "He earned $2,000 a month" as the slide 1 headline over a text with $2,000). Make headlines number-free and make the retry say exactly what to change. | `content_pipeline.py`: `_headline_rules` "Headlines contain NO numbers at all" with a wrong/right example; slide 1 role: the number goes in the TEXT. `hype_check.py`: repeated-number details name where the number is (headline / text / proof line) and the fix. Tests: prompt test + updated details test. |
| 2026-12-06 | Card 7 (FR-007): build the uniqueness comparison, no commit. (1) Pick our best ready LinkedIn + Instagram posts (hype check PASS, story + tip, HR know-how → product), copy them + slides to `comparison/inputs/`; (2) new `src/compare.py` reusing the hype check, no new rules → `comparison/RESULTS.md` (table per platform with ChatGPT's failing text, simple facts, both posts in full), `python -m src.compare`; (3) blind X/Y files, `KEY.md`, `SCORING.md` for Carolina and Tamara; (4) `human_review_example.md` (the "$2,000 a month … in just five weeks" run); (5) `STRATEGIES.md` with code locations; tests with mock files; update requirements + README. | Picked run N (Ana Colak Fustin): both posts v1, passed on the first try with no feedback or hand edits, so it is a fair match for ChatGPT's one-shot answer; both fact checks clean; slides rendered. New `src/compare.py` (`chatgpt_sections`, `as_slides`, `load_posts`, `sources_used`, `simple_facts`, `check_table`, `render_results`, `scoring_sheet`, `write_blind`, CLI `--dir --kb --blind --force`). `hype_check.py`: `classify_numbers` and `income_promise_sentences` split out of `check_numbers` / `check_income_promise` (same behaviour) so the comparison reuses them. `comparison/`: inputs, RESULTS.md, blind/, human_review_example.md, STRATEGIES.md. `tests/test_compare.py` (17 tests, 260 in total). README "Uniqueness evidence". Result: ours PASS 11/11 (LinkedIn) and 20/20 (Instagram); ChatGPT FAIL 6 of 11 and 13 of 20 (banned #PassiveIncome / #SideHustle, no disclaimer, no tip, 11 prices not in the KB, 1 income promise). |

## FR-007 — Uniqueness comparison (our pipeline vs ChatGPT)

Status: BUILT (2026-12-06). Blind scoring by hand: out of MVP scope (decisions 2026-12-06 and 2026-12-08).

### Acceptance criteria

- [x] Post A chosen from a ready run with the story + tip model, hype check PASS on both platforms and a clean
      fact check: run N (`outputs/2026-12-05_ana-s-template-success/`, Ana Colak Fustin, recruitment know-how →
      resume templates; Reality check). Copied unedited to `comparison/inputs/ours_linkedin.md`,
      `ours_instagram.md`, and the 7 slides to `comparison/inputs/ours_slides/`.
- [x] Post B: ChatGPT's answers to the README request, saved by hand in
      `comparison/inputs/chatgpt_linkedin_instagram.md`. Only the text after "## Result:" is checked.
- [x] `python -m src.compare` runs the existing hype check (`check_post`, no new rules) on A and B, with the same
      approved KB and no brief, and writes `comparison/RESULTS.md`. That file has:
      - a table per platform: each check, ours PASS/FAIL vs ChatGPT PASS/FAIL, and the failing text
      - simple facts: real sources used, numbers from a named source, numbers not in the KB, income promises,
        banned phrases, exact disclaimer
      - both posts in full
- [x] ChatGPT's carousel markup ("### SLIDE 1 — HOOK", "# INSTAGRAM CAPTION") is read as "Slide 1:" / "Caption:",
      so its slides are checked and do not fail only for markup. RESULTS.md says so.
- [x] "Numbers from a named source" counts only numbers that are in the case file of a person the post names.
      The hype check is looser (any number in the KB), so "3 ideas" or "9-to-5" can match by chance.
- [x] `python -m src.compare --blind` writes `comparison/blind/linkedin_post_x.md` / `_y.md`,
      `instagram_post_x.md` / `_y.md` (shuffled, status line removed), `KEY.md` and `SCORING.md`. SCORING.md has
      the README questions as a table for Carolina and for Tamara, plus the PoC decision rule. It refuses to
      reshuffle once `KEY.md` exists (`--force` overrides).
- [x] `comparison/human_review_example.md`: run B's merged claim ("$2,000 a month … in just five weeks"). It
      covers the sentence, why the hype check passed it, what the human review and the fact check flagged,
      and what we fixed.
- [x] `comparison/STRATEGIES.md`: KB grounding, story + tip, anti-slop rules, templates, hype check, fact check,
      human approval gates, v1 → v2 iteration, each with its place in the code.
- [x] Tests with mock files (`tests/test_compare.py`, 17 tests, no LLM).
- Out of MVP scope (decision 2026-12-08): blind scoring by both of us. The files in `comparison/blind/` (posts X/Y,
      `SCORING.md`, `KEY.md`) are kept in the repo, so it can still be run after the MVP. The evidence for FR-007
      is the automatic comparison in `comparison/RESULTS.md`.

## FR-008 — Final presentation & demo

### Acceptance criteria

- [x] A live demo runs from the project root with `python app.py` (FR-010) or `python -m src.main` (CLI).
- [x] The uniqueness evidence is ready to show: `comparison/RESULTS.md`, `comparison/human_review_example.md`,
      `comparison/STRATEGIES.md` (FR-007).
- [x] Presentation slides (Trello card "8: Prepare PPT Presentation" done, with the ChatGPT comparison results).
- [x] The 3 Kanban screenshots (planning, midpoint, final) saved in `docs/kanban/` (2026-12-08).
- [x] The README "Results" section filled in with the PoC outcome and the final comparison (2026-12-06).
- [ ] Open: one end-to-end demo rehearsal with real API keys (brief → posts → hype check → images → v2).
      Checklist ready: [`docs/DEMO_REHEARSAL.md`](docs/DEMO_REHEARSAL.md) (CLI + app, with a back-up plan).

## FR-009 — Case collector (web search → drafts → human approval)

### Acceptance criteria

- [x] `python src/case_collector.py` (or `--query "…"`, repeatable; `--max`) searches the web with OpenAI
      (`SEARCH_MODEL`, default `gpt-4.1`; needs `OPENAI_API_KEY`).
- [x] Each case is saved as `status: draft` in `knowledge_base/secondary/case_studies/` with the following, so
      a person can check it:
      - `source_url`
      - `source_cited_by_search` (whether the search actually cited the URL)
      - `collected` date
      - query
      - a review checklist
- [x] URLs already in the KB are skipped (`known_urls`).
- [x] Drafts never reach the AI (FR-004 loader). A person sets `status: approved` or `rejected`.
- [x] `python -m src.main --collect` runs the collector before MONITOR (`run_case_collector`).
- [x] Tests for `src/case_collector.py`: parsing the model's JSON (fences, bad JSON, no `source_url`), citation
      URLs, the draft file (front matter, "not stated", checklist; never loaded by the KB), skipping known URLs,
      name clashes, the web-search call. No web search, no API: `tests/test_case_collector.py` (14 tests, 2026-12-08).


## FR-010 — Gradio demo interface

Status: BUILT (2026-12-05). The UI is a thin interface over the existing
content pipeline; the CLI remains the primary terminal workflow.

### Acceptance criteria

- [x] Launches with `python app.py` from the project root (also `python -m src.app`, a thin wrapper that
      imports the same `demo`).
- [x] A step bar ① Brief → ② Post → ③ Feedback (done ✓ / now / locked with the reason); Post unlocks after
      approval, Feedback after a post exists.
- [x] Brief step creates an editable brief and requires explicit human approval.
- [x] Only an approved brief can be sent to `publish_post`.
- [x] Post step shows LinkedIn and Instagram outputs side by side, written with `PUBLISH_MODEL` like the CLI.
- [x] Post step calls the existing rule-based hype check and shows its result as PASS / Needs a fix; a failing
      post gets one automatic retry, then [Fix automatically] / [Accept anyway].
- [x] Passing or accepted posts are rendered through the existing image renderer; Instagram
      shows the seven-slide gallery and LinkedIn shows its cover image.
- [x] Feedback step calls `revise_post`, preserves v1, creates v2, and shows "What changed" plus v1 / v2 side
      by side with removed and added words marked.
- [x] AI fact check, like the CLI's `--fact-check`: every post that becomes ready (passed or accepted anyway)
      gets `fact_check.run_fact_check` with the Advanced model at temperature 0 (not `PUBLISH_MODEL`). The result
      is added to the hype report and shown as a "✓ Facts" / "Check facts" badge with the flagged sentences.
      It only flags; an API error is noted and the post stays ready. Advanced → "AI fact check" switches it off.
      Tests: `tests/test_gradio_app.py` (8 tests).
- [x] API keys are loaded from the environment and never displayed in the UI.
- [x] Existing CLI entry point remains available through `python -m src.main`.

## Change log

| Date | Change | Why |
|------|--------|-----|
| 2026-12-01/02 (date not in git; before the first commit on 2026-12-03) | Topic narrowed to "monetise what you already know": turning your know-how into a product that earns extra money. Personal finance cut. | One clear topic for the MVP, which we can ground in real public stories with numbers. |
| 2026-12-01/02 (date not in git; before the first commit on 2026-12-03) | Phase 2 (build & launch) and Phase 3 (career growth) cut from the MVP. | Fit the two-week build; the PoC first has to prove the main idea. |
| 2026-12-03 | Instagram carousel (7 slides + caption) added next to the LinkedIn post in the PoC. The README of `b7fe447` still listed Instagram as "later"; `76bb961` has `outputs/post_A_instagram.md`. | Test the main idea on both platforms we publish on, not only LinkedIn. |
| 2026-12-03 | Case collector added (FR-009, `bf805d0`). It searches the web and saves each case as `status: draft`; a person checks every fact against the source and approves it. The first reviewed cases were committed 2026-12-04 (`2dfe47d`). | Find real public stories with sources faster. Search results can be wrong or uncited, so nothing reaches the AI without human approval. |
| 2026-12-04 | HR story (Ana Colak Fustin) moved from `primary/team_stories.md` to a public case study, `secondary/case_studies/ana_colak_fustin.md` (`8e54fcd`). `team_stories.md` now holds only an instruction comment. | The prompt presents team stories as our own experience; a public person's story there would be told as ours. |
| 2026-12-04 | Fix pipeline after FR-004/FR-005 (card UjkxmCpG; `f57d451`, `8e54fcd`): import fix, approved-only filter for case studies, Ana deduplicated, generic visuals only. | Drafts could reach the AI; Ana was in two files; visuals could suggest a photo of a real person. |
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
| 2026-12-04 | IMAGES step: `src/image_renderer.py`, `config/brand.json`, `assets/fonts/` (Inter, SIL OFL 1.1), "Visual identity" section in `brand_guidelines.md`, `--no-images`, `pillow>=10.0` in `requirements.txt`. | FR-006 next step. Palette A "Warm paper" chosen from 3 rendered proposals; a macOS system font was not used because those fonts are not open-licence. |
| 2026-12-04 | Real run (`python -m src.main --platform both`): LinkedIn v1 and Instagram v1 FAIL ("effortless"), automatic retries v1b PASS; images rendered: `linkedin_cover.png` + `slides/slide_01–07.png` + `slides/visual_notes.md` in `outputs/2026-12-04_alex-benjamin-s-resume-service-journey/`. | Verification. |
| 2026-12-04 | Slide design v2: palette dark green #2F4A3A / terracotta #C4673F / cream #F4EDE4 / near-black #1E1E1E with themes per slide (green cover and slide 7, terracotta reality slide 4, cream content), numbers highlighted (cream on a terracotta box on green), WCAG AA contrast check on load, ExtraBold/Black/Medium Inter weights, vertically centred content, hero number. Replaces palette A "Warm paper". | Slides looked flat and top-heavy with a lot of empty space; headlines were too small. |
| 2026-12-04 | Headline rules: guideline section + publish prompt + 2 hype-check title checks (vague words, generic labels). | The last carousel used label titles ("The Claim", "The Reality", "Takeaway") and an earlier topic used "Success"/"Journey". |
| 2026-12-04 | Re-rendered `outputs/2026-12-04_alex-benjamin-s-resume-service-journey/` (instagram_v1b + linkedin_v1b) with design v2. Its titles were written before the headline rules, so they are still labels; the hype check now fails that post on "Slide titles: not generic labels". | Verification of the design; new headlines need a new run. |
| 2026-12-04 | Icons: Lucide icon font + allowlist in `config/brand.json`; the LLM adds an `Icon:` line per slide; the hype check enforces the allowlist; the renderer draws the icon above the headline in the theme colour. | Requested: icons referring to the headline. Icon font instead of SVG, so Pillow draws it with no new dependency. |
| 2026-12-04 | Real run A (`navigating-time-constraints`): slide 7 had no `Icon:` in v1 and v1b (the slide 7 rule only mentioned "Visual:"), and the topic title "Navigating Time Constraints" was not caught ("navigate" only matched words starting with "navigate"). Fixed both. LinkedIn failed on length (111 words). | Found by the run. |
| 2026-12-04 | Real run B (`first-sale-in-five-weeks`): Instagram v1 FAIL (`#sidehustle`), v1b PASS with 7 allowed icons, slides rendered, hero "$1,600" on slide 6. LinkedIn v1/v1b FAIL on length (114/116 words), so no cover. Slide 1's text joins two facts into a false claim ("$2,000 a month … in just five weeks"); every number is in the KB, so the rule-based check passes it. Human review is still needed. | Verification; limits noted. |
| 2026-12-04 | Publish prompt: never merge two facts into one sentence about cause or time (with the $2,000 / five weeks example). | Run B's slide 1 merged "$2,000 revenue per month" with "about five weeks until first client". |
| 2026-12-04 | Fact check (`src/fact_check.py`, `--fact-check` default on): one LLM call per ready post compares every sentence with a number against the brief's source case; result in `hype_report.md` as "Fact check (AI-assisted, needs human review)" and in the run summary. It only flags; a post's status never changes because of it. Runs at temperature 0 with `--model` (not `PUBLISH_MODEL`). | Rule-based checks confirm numbers exist in the KB, not that they keep their context. |
| 2026-12-04 | Hype check flags titles that start with a label and a colon ("Takeaway: …"); 10 more generic titles in the guidelines ("Challenges faced", "Lessons learned", "Reality check", …). | Run B titles "Challenges faced", "Takeaway: Start small and plan". |
| 2026-12-04 | LinkedIn: "aim for about 160 words (minimum 120, maximum 200)"; `PUBLISH_MODEL` (default gpt-4o-mini) for the publish step only; "LENGTH STILL FAILS after the automatic retry: … set PUBLISH_MODEL" in the output, the report and the summary. | gpt-4o-mini kept writing 108–116 words. |
| 2026-12-04 | Real run C (`balancing-work-and-side-projects`): LinkedIn v1/v1b FAIL on length (108 words, message shown); Instagram v1/v1b FAIL on titles "Reality Check" and "Key Takeaway" (the prompt itself said "Slide 4 is the reality check" / "one takeaway"). Fix: slide 4 and slide 7 headlines must state the content. | Found by the run. |
| 2026-12-04 | Real fact check on run B's instagram_v1b (the known merged claim): flagged it correctly, plus one borderline sentence ("$1,600 in his first month" vs "in total that month"). | Validation of the fact check on a known error. |
| 2026-12-04 | Real run D (landed in the existing `alex-benjamin-s-resume-service-journey` folder as v1c/v1d): LinkedIn FAIL on length twice (94 words); Instagram v1d PASS, headlines state content, no merged facts, slides rendered; fact check flagged 2 of 6 sentences, both over-strict ("$2,000 a month while balancing family and work"; "clients" vs "customers"). | The fact check catches real merges but is noisy with gpt-4o-mini; it stays a review aid. |
| 2026-12-04 | Real run E with `PUBLISH_MODEL=gpt-4o` in `.env` (`first-client-in-five-weeks`): LinkedIn length now passes (128 / 121 words) but v1/v1b FAIL on "Hook line has a number" (hook "…after about five weeks", copied from the prompt's own merged-facts example, which spells the number) and on a 4-sentence numbered point. Instagram v1b PASS, fact check found no unsupported claims, slides rendered. MONITOR gave topic 1 a key fact that was not word for word, so the brief says "not stated". | gpt-4o fixes length; the next fix is the prompt example. |
| 2026-12-04 | Prompt example fixed to "after about 5 weeks" (digits), so it no longer teaches a hook without a digit. Real run F (`alex-s-resume-service-journey`, `PUBLISH_MODEL=gpt-4o`): hook check now passes; LinkedIn still FAIL on length (108 → 103 words: the retry also fixed a long paragraph and shortened the post); Instagram v1b PASS, fact check found no unsupported claims, slides rendered. Length message no longer says "set PUBLISH_MODEL" when it is already set. | Word-count targets are not followed reliably, even by gpt-4o; a structural target is the next option. |
| 2026-12-04 | Real run G (`first-client-in-five-weeks`, `PUBLISH_MODEL=gpt-4o`): LinkedIn v1c PASS first try, 139 words (the structure was only partly followed: numbered points have 1 sentence, not 2), so the length retry was not needed. Instagram v1c FAIL ("guaranteed"), retry v1d PASS; slides + LinkedIn cover rendered. The fact check flagged "1.", "2.", "3." as empty sentences: list markers were split off as sentences. Fixed; re-run fact check on v1c and v1d found no unsupported claims (report section replaced). Brief still says Key fact / Source "not stated" (pre-existing MONITOR issue). | First LinkedIn pass on the first try; found and fixed a fact-check parsing bug. |
| 2026-12-04 | Key fact "not stated" fixed. Cause: the word-for-word check failed when the LLM typed "full-time" for the file's "full‑time" (U+2011), wrapped the fact in quotes, or reworded it slightly ("earned $1,600 in total that month", "It took about five weeks…", "Sold 150 copies in 30 days"). Real check (3 topic calls, 9 topics, gpt-4o-mini): 4 of 9 would have been "not stated" before; now 9 of 9 keep a key fact copied from the case file. 149 tests pass. | The brief now has a key fact and source whenever the LLM points at the right case. |
| 2026-12-04 | Real run H (`alex-s-journey-to-resume-writing`, `PUBLISH_MODEL=gpt-4o`), first run with the key-fact fix: brief has Key fact "Money earned: $2,000 revenue per month" and Source `secondary/case_studies/alex-benjamin.md` (no "not stated"). LinkedIn v1 FAIL ("effortless"; 115 words), retry v1b PASS: the concrete length fix worked (added a paragraph built on an unused case detail, the $100 average price; 1 sentence instead of the 2 asked). Fact check flagged 1 sentence, over-strict ("first sale" — the source label is "Time to first sale"). Instagram v1 FAIL ("passive income"; "Common Assumptions" title), v1b PASS; slides + LinkedIn cover rendered. | First real use of the concrete length retry: it fixed the length without shortening anything. |
| 2026-12-04 | Real run I (`alex-s-resume-templates-journey`, `PUBLISH_MODEL=gpt-4o`), ITERATE. First attempt: Instagram failed twice (two questions in the caption) and the piped answers were used up by `[a]ccept/[r]egenerate/[q]uit`, so no feedback round. Re-run with `--brief` and a driver that answers by prompt: LinkedIn v1c/v1d FAIL (banned phrase), regenerate v1e PASS; Instagram v1c FAIL, v1d PASS; images rendered. Feedback "less formal, stronger slide 1 headline, use Simi's story instead" saved to `feedback_v1.md`. LinkedIn v2 FAIL (length), v2b PASS (Simi's story, numbers all in her case file; fact check no unsupported claims in 3 sentences), `linkedin_cover_v2.png` rendered. Instagram v2 FAIL (vague / generic titles), v2b FAIL ("Navigating"), quit: not ready, v1d stays ready, so no `slides_v2/`. `changes_v1_to_v2.md` written. Found: the summary still said "instagram: READY (instagram_v1d.md)" after the quit (outcome left over from round 1) — fixed (fresh outcome per round + "stays the ready version"), with a test. Not caught by any check: LinkedIn v2b says Simi was "leveraging her network and focusing on her audience" — not in her case file (the fact check only reads sentences with numbers). | ITERATE works end to end; story switches work; claims without numbers still need a human. |
| 2026-12-04 | **Content model changed to story + tip.** Real run J (`alex-benjamin-s-resume-templates-journey`, `PUBLISH_MODEL=gpt-4o`) with a copy of the KB where only the playbook is set to approved (`--kb`, scratchpad); our `playbook.md` stays `status: draft`. MONITOR: all 3 topics got pillar + tip (all three "Reality check": correct, but no variety). Brief: key fact + source + Pillar "Reality check" + Tip "Count the work nobody posts about" + its steps. LinkedIn v1 FAIL (length), v1b PASS: hook → story → lesson → "Our tip, if you want to try this:" + 2 steps → reality check → question. Instagram v1 ignored the carousel format (wrote paragraphs), v1b/v1c FAIL `has_tip` because gpt-4o put "Our Tip, Step 1:" in the headline → `has_tip` now also reads the headline (test added). Fresh Instagram run: v1d ignored the format again, v1e FAIL (titles), regenerate v1f PASS, slides rendered; fact check flagged a tip step ("Simplify that one first": "one" is a number word) → tip steps are no longer fact-checked; the content-model section was LinkedIn-flavoured → tip marker made platform-specific. Re-run: v1g in slide format (7 slides, tip passed), FAIL on titles/banned word, v1h FAIL (title length), regenerate v1i PASS, fact check clean. 208 tests pass. | Story + tip works on both platforms; the playbook needs our review and approval before real use. |
| 2026-12-05 | Scope change: add a Gradio demo interface on top of the existing CLI pipeline. The demo covers the minimum flow (editable brief → human approval → LinkedIn/Instagram generation → real hype-check report → rendered images → feedback and v1/v2 comparison) while keeping the CLI. | Make the end-to-end workflow easier to demonstrate with visible human approval, post previews, slide images, and revision comparison. The UI calls the existing content, hype-check, and image-renderer functions. |
| 2026-12-05 | Topics use different pillars. Real check (3 MONITOR calls, gpt-4o-mini, KB copy with the playbook approved): every run gave 3 different pillars from the prompt rule alone, no re-pairing call needed (run 1: Reality check / Find it / Package it; run 2: Find it / Package it / Reality check; run 3: Reality check / Find it / Package it). "Price it" was never chosen: the cases have prices, but the model prefers the other pillars. 215 tests pass. | Variety fixed; Price it may need a nudge later. |
| 2026-12-05 | Pillar rotation, 2 real runs of the topic step (gpt-4o-mini, KB copy with the playbook approved, `q` at the picker so no briefs were written). History from `outputs/`: Reality check 1, others 0. Run 1 (rotation): "Preferring the least used: Find it, Package it, Price it" → Find it (Ana, "Talk to people before you build anything"), Package it (Alex, "Start with the smallest useful format"), Price it (Bram, "Count the costs that come with selling"): Price it came up for the first time; no repair call. Run 2 (`--pillar "Price it"`): 3 topics, all Price it, 3 different tips (Alex / Ana / Simi). 223 tests pass. | Rotation works; all 4 pillars now come up over time. |
| 2026-12-05 | Real run K (`identifying-your-audience`, `--platform both`, `PUBLISH_MODEL=gpt-4o`, KB copy with the playbook approved). Rotation: history Reality check 1 → topics Find it / Package it / Price it. Brief: Ana, "over 6,000 products sold to customers in 50+ countries", Find it → "Check what already exists" + its 3 steps. LinkedIn v1 PASS on the first try (11 checks; story → lesson → "Our tip…" + 3 steps → reality check → question), fact check clean. Instagram v1 FAIL (icon "globe" not in the allowlist), v1b PASS; slides + LinkedIn cover rendered. Fact check flagged slide 1 correctly: "6,000+ resume templates … in 50 countries" (source: 6,000 products, 50+ countries) — needs a human fix before publishing. | First story + tip LinkedIn post that passed without a retry. |
| 2026-12-05 | **Slide design v3 — words-first headlines.** Run K's `instagram_v1b.md` slide 1 ("6,000 Products Sold Worldwide" / "6,000+ resume templates to customers in 50 countries") failed the new checks (number-first headline, 6,000 repeated) and did not match the case file. Fixed by hand as `instagram_v2.md` (v1b kept): headline "She sold into a crowded market.", text "Ana Colak Fustin sold over 6,000 products to customers in 50+ countries." (case wording); the fact check also caught the caption ("6,000 resume templates" → "6,000 products"), fixed in the same v2 (a first v2 with only slide 1 fixed was removed before use). v2: hype check PASS (20 checks), fact check clean; `feedback_v1.md` + `changes_v1_to_v2.md` written. Rendered `slides_v2/` and re-rendered `linkedin_cover.png` in v3; the first render accented the "1"/"2" of the step labels → step labels are no longer accented (test added), re-rendered. 241 tests pass. | Words-first slides; slide 1 matches the case file. |
| 2026-12-05 | Real run L (`crafting-a-simple-product`, `--platform both`, `PUBLISH_MODEL=gpt-4o`, KB copy with the playbook approved and the current brand guidelines). Rotation: history Find it 1 / Reality check 1 → Package it / Price it / Find it. Brief: Alex, "working a full‑time job and raising two young daughters left little time", Package it → "Start with the smallest useful format". LinkedIn v1 and Instagram v1 both PASS on the first try (11 / 20 checks, no retry); slides in design v3 (word headlines such as "Little Time for Big Plans", no hero, one number per slide, step labels not accented). Fact check flagged the tip headline "Solve One Problem First" ("One" is a number word) → tip-slide headlines are no longer fact-checked (test added; re-run: both posts clean). Not caught by any check: LinkedIn says Alex sold "over 100 products in his first year"; the case says ">100 customers in year one" — needs a human fix. 242 tests pass. | First run with both posts ready without a retry; the AI fact check still misses some wording swaps (customers → products). |
| 2026-12-05 | Run L fix: LinkedIn "sell over 100 products in his first year" → "reached over 100 customers in his first year" (case: ">100 customers in year one"), by hand as `linkedin_v2.md` (v1 kept). Hype check PASS (11), fact check clean; `feedback_v1.md`, `changes_v1_to_v2.md`, `linkedin_cover_v2.png` written. "but he made it work" (not in the case) left as is, not requested. | Human fix of a fact-check miss. |
| 2026-12-05 | Run L fix 2: dropped "but he made it work" (not in the case file), by hand as `linkedin_v3.md` (v1, v2 kept). Hype check PASS (11 checks, 131 words), fact check clean; `feedback_v2.md`, `changes_v2_to_v3.md`, `linkedin_cover_v3.png` written. | Human fix of an unsupported claim without a number. |
| 2026-12-05 | Real run M (`understanding-pricing-for-your-product`, `--platform both`, `PUBLISH_MODEL=gpt-4o`, KB copy with the playbook approved). Rotation: Find it 1 / Package it 1 / Price it 0 / Reality check 1 → Price it first. Brief: Alex, "Money earned: $2,000 revenue per month", Price it → "Price the problem, then check your time". LinkedIn v1 PASS (11 checks), fact check clean. Instagram v1 / v1b / v1c FAIL: "Each number at most once per slide" every time (slide 1 headline "He earned $2,000 a month" + the same number in the text); v1 also had a banned phrase. Quit after one regenerate: Instagram NOT READY, no slides. | The words-first check only catches a number at the start; a number in the middle of a headline still repeated → fix above. |
| 2026-12-05 | Real run N after the fix (`ana-s-template-success`, `--platform both`, same setup). Brief: Ana Colak Fustin, "Sales: Up to 400 templates a month", Reality check → "Count the work nobody posts about". LinkedIn v1 PASS (11) and Instagram v1 PASS (20) on the first try, both fact checks clean; 7 slides + `linkedin_cover.png`. All 7 headlines are words ("Nobody mentions the SEO part.", "A slow start", … "What would you simplify first?"); slide 1 text "Ana sold up to 400 resume templates a month." matches the case file. For human review: slide 1 headline is the prompt's own style example word for word (it fits Ana's case: she had to learn SEO); LinkedIn "Her work was so successful" is a judgement, not in the case. 243 tests pass. | Fix confirmed on a real run. |
| 2026-12-06 | Blind scoring (FR-007): not done. The blind files stay in `comparison/blind/`. | Decision 2026-12-06; the automatic comparison (`comparison/RESULTS.md`) is the FR-007 evidence. |
| 2026-12-06 | FR-007 uniqueness comparison: `src/compare.py`, `comparison/` (inputs, RESULTS.md, blind scoring files, human review example, strategies), `tests/test_compare.py`; README "Uniqueness evidence". `hype_check.py`: `classify_numbers` and `income_promise_sentences` split out (no behaviour change). | Show with the same checks, side by side, how our pipeline's posts differ from ChatGPT's with no extra information; prepare the blind human scoring. |
| 2026-12-06 | Final README and repo clean-up (FR-007). README restructured for a first-time reader in 13 sections: what it is, how it works (diagram with human gates, hype check and fact check), quick start, run it (CLI + Gradio), knowledge base, structure, uniqueness evidence, tests, API costs, VS Code agent, PoC history + results, limitations, team. New `examples/` with `00_poc_post_A`, `01_clean-pass_ana` (run N), `02_fail-then-fix_ana-audience` (run K), `03_human-review_alex-five-weeks` (run B) and a README. New `docs/kanban/README.md` for the 3 board screenshots. `.gitignore`: `outputs/`, `.venv*/`. `comparison/human_review_example.md` points at `examples/`. Installed `requirements.txt` in `.venv` (gradio was missing): 264 tests pass. Proposed, waiting for approval: untrack `outputs/` (`git rm -r --cached`), remove `PoC.ipynb` (older one-cell LinkedIn-only PoC, reads a file deleted on 2026-12-04), keep one Gradio entry point. | A first-time reader can understand, install and run the project from the README. The repo holds curated evidence instead of every generated run. |
| 2026-12-06 | Clean-up approved and done: `outputs/` untracked (`git rm -r --cached`, 233 files, still on disk), `PoC.ipynb` removed, `src/app.py` wrapper removed. Gradio starts with `python app.py` (FR-010 criterion, FR-008 and the requirements table updated). | One entry point per tool; the notebook was an outdated duplicate of `poc.py` that no longer ran. |
| 2026-12-06 | FR-010 usability and contrast of the Gradio app (`app.py`, UI/CSS and wiring only). One contrast rule: cream #F4EDE4 on dark green (8.4:1 page, 10.6:1 cards), near-black #1E1E1E on cream (14.4:1), terracotta only for actions, chips and badges (cream on new `terracotta_dark` #A8522F, 4.6:1; added to `config/brand.json` and the brand guidelines). Hero title and subtitle reworded. Tabs replaced by a step bar ① Brief → ② Post → ③ Feedback (done ✓ / now / locked with the reason); Post unlocks after approval, Feedback after a post exists; "Next" buttons; one instruction line per step. Human labels for post formats and platforms; model and brand voice in a closed "Advanced" accordion; demo ideas wrap. Loading text with disabled buttons on long actions; hype check shown as PASS / Needs a fix badges with plain reasons; empty states. Sources in a collapsed accordion grouped "Our brand" / "Real stories" (people by name). Fixed an existing crash: `run_hype_check_and_images` called `render_report` without the note argument. 10 new tests in `tests/test_gradio_app.py`: 274 pass. | Section headings, helper text and labels were hard to read on green; first-time users could not tell which step came next or why a post failed. |
| 2026-12-06 | FR-010 Post step and citations. Links on dark green (file sizes in "Download generated files" and "PDF export") are cream #F4EDE4 (8.4:1) instead of Gradio blue, via theme link colours and CSS. "Sources & citations" moved into a closed accordion. Citations list only real facts (amounts, percentages, counts of 10+, small counts with a time unit such as "5 weeks"), never slide numbers, list numbers or step labels; each fact names ONE source, the approved case study (the brief's own case first), or says it was not found. Root-cause fix in `is_fact_source`: `primary/past_content/` is style only and is never a fact source (before, "sold over 6,000 products" resolved to `past_content/sample_01.md`, so a brief could cite a past post); this also stops past posts counting as grounding for the hype check's numbers. `hype_check.number_body` shared by the numbers check and the citations (no behaviour change). 6 new tests: 281 pass. | Citations showed noise (1–7, "3 ideas") and several or wrong sources per number; style samples must never be cited as evidence. |
| 2026-12-06 | FR-006/FR-010 Feedback step (ITERATE). A revision that fails the hype check gets ONE automatic retry with the failed checks as fix instructions, like PUBLISH (`v2`, then `v2b`); if it still fails, the app shows [Fix automatically] (another revision with fix instructions) and [Accept anyway] (marked ready, "accepted anyway by a human" noted in the hype report, images drawn): never a dead end. Length messages: "Too short: 119 words, needs at least 120" / "Too long: 205 words, max 200", and "1 word" (hype check, CLI and app). `revise_post` keeps the structure (hook → story → lesson → tip steps → reality check → closing question on its own line → exact disclaimer) and the platform length limits in its prompt; `keep_closing_lines` splits a question or disclaimer the model merged. Comparison: "What changed" (2–4 bullets from `change_summary`) and v1 / v2 side by side, removed words light red and struck through, added words light green (near-black on them 11.7:1 / 13.0:1), instead of the raw unified diff. "Recent runs" removed from the UI (pillar history unchanged). "LinkedIn" / "Instagram" in the app, the revision prompt, `changes_vN_to_vM.md` and the CLI. 12 new tests: 292 pass. | A failing v2 left the user stuck; the raw diff was hard to read; a tone change could merge the closing question into the disclaimer. |
| 2026-12-06 | FR-003/FR-010 Post step: the same retry and buttons as the Feedback step. A first post that fails the hype check gets ONE automatic retry with the failed checks as fix instructions (`v1`, then `v1b`), as in the CLI's PUBLISH; if it still fails, [Fix automatically] writes it again from the brief with the fix instructions, and [Accept anyway] marks it ready (noted in the hype report) and draws the images. "Next: give feedback" stays available. 4 new tests: 296 pass. | The app's first post had no retry: a failing post could only be fixed through the Feedback step. |
| 2026-12-06 | FR-004/FR-006/FR-010 images, stats and errors. No empty boxes: a failed Instagram post (after the one automatic retry) shows "Slides not created yet: the Instagram post needs a fix" with the reasons in plain words and [Fix automatically] / [Accept anyway] next to it; the gallery and the cover are hidden until there are images, and the 7 slides are drawn as soon as the post passes or is accepted. Instagram prompt: never a step label as a headline (new check "Slide titles: no step labels"), a number at most once per slide. LinkedIn cover: the model writes a "Cover:" headline as the post's last line (max 6 words, words only, same rules as slide headlines, new check "Cover headline"); the renderer draws it instead of the hook (older posts fall back to the hook); the copyable post never shows the line. Stats per platform ("LinkedIn: 142 words · OK", "Instagram: 7 slides · caption 64 words"). Real errors (API key, network, timeout, API error, image rendering) are separate from "needs a fix": "Something went wrong: <what> — <what to do>" with [Try again], details only in the terminal, brief and drafts kept; an image error keeps the post and Try again redraws the images. 22 new tests: 319 pass. | Empty green boxes, a cover made of the post's first sentences and raw error messages confused first-time users. |
| 2026-12-06 | FR-010 bug fix: action buttons showed raw code as their label after an action ("({'value': 'Create draft brief', 'interactive': True, '__type__': 'update'},)"). The loading / restore handlers returned a 1-tuple for a single output, which Gradio shows as the value. `button_states` now returns one update for one output and a list of exactly as many updates as outputs (all action buttons, Try again). After approval the Approve button shows "✓ Brief approved" and is disabled; editing the brief or creating a new one enables it again. 3 new tests (one runs every no-input handler of the page and checks one value per output): 322 pass. | The labels were unreadable after every action. |
| 2026-12-06 | `src/app.py` added back by Tamara (`52f14cd`): a 12-line wrapper so `python -m src.app` starts the same Gradio `demo` as `python app.py`. | Kept as a second way to start the app; `app.py` stays the main entry point. |
| 2026-12-07 | FR-010: the app writes posts, revisions and "Fix automatically" with `PUBLISH_MODEL`, like the CLI; the brief keeps the Advanced model (`0d8411b`). 1 new test: 323 pass. | With gpt-4o-mini the app's posts kept failing (LinkedIn 106–118 words, step labels as slide headlines); with `PUBLISH_MODEL=gpt-4o` both pass on "Create the post". |
| 2026-12-08 | Kanban screenshots added: `docs/kanban/01_planning.png`, `02_midpoint.png`, `03_final.png` (FR-008). | Evidence of how the board moved from planning to the final state. |
| 2026-12-08 | Team stories (`team_stories.md`) and the blind human scoring (FR-007) moved to "Out of Scope for the MVP". The file, its skip logic and `comparison/blind/` stay in the repo. | Every post uses an approved public case; the automatic comparison in `comparison/RESULTS.md` is the FR-007 evidence. |
| 2026-12-08 | Requirements reviewed against the repo: playbook described as approved in FR-006, FR-010 criteria describe the step bar and the current Post / Feedback steps, test count 323, FR-006 location points at `examples/`, change log sorted by date, presentation slides ticked (FR-008). README: step bar, app retry, test count. | The document had fallen behind the code. |
| 2026-12-08 | Test gaps closed: `tests/test_document_processor.py` (18), `tests/test_llm_integration.py` (10), `tests/test_case_collector.py` (14), all without API calls. FR-010: the app runs the AI fact check on every ready or accepted post (`fact_check_section`, `fact_badges`, "AI fact check" checkbox under Advanced), with a guard fixture so no app test reaches the real LLM (8 new tests). `docs/DEMO_REHEARSAL.md`: checklist for the FR-008 rehearsal. 373 tests pass. | Close the open test items and the app's missing fact check before the demo; make the rehearsal repeatable. |
| 2026-12-08 | Second post type **Tip only** next to Story + tip (FR-006, FR-010): one playbook tip, no story, no numbers, no people; least-used tip chosen by the code; own prompt (no case files) and hype-check rules; CLI `--type tip`, app "Post type". Playbook intro updated. 22 new tests: 395 pass. | Every post used a real story, so playbook tips that fit no case were never used; tip-only posts give our advice on its own while keeping the brand rules. |
