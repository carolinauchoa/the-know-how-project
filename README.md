# The Know-How Project - AI Content Creator
## delivered by Carolina and Tamara, December 2026

## 1. What it is

The Know How is a personal brand that helps professionals grow with what they already know. This project is an
AI content creator for its MVP topic: turning your know-how into a small product that earns extra money.

There are two post types:

- **Story + tip** (default): one real, sourced story from an approved case study, credited to that person,
  then one practical tip from our own playbook.
- **Tip only:** one tip from our playbook on its own: hook → problem → why it matters → steps → reality check →
  question. No story, no numbers, no real or invented people. The code picks the least-used tip, so every tip in
  the playbook gets its turn.

Each run writes a **LinkedIn post** and a **7-slide Instagram carousel** (with rendered images). Every post is
checked against our brand rules and needs a person's approval before it is used.

## 2. How it works

```
 DOCUMENT            MONITOR              BRIEF               PUBLISH                         ITERATE
 knowledge_base/ ──► 3 topic ideas    ──► brief.md        ──► LinkedIn + Instagram        ──► your feedback
 (approved only)     story + pillar       fact + source       (PUBLISH_MODEL)                 → v2, v3 …
       ▲             (rotates pillars)    pillar + tip             │                              │
       │                   │                   │                   ▼                              ▼
 [H] case files &    [H] you pick       [H] you approve      HYPE CHECK (rules, no LLM)    same hype check
     playbook need       1-3 topics         the brief        ├ fail → 1 automatic retry    + fact check;
     status: approved                       (edit / quit)    ├ still fails → [H] accept /  v1 never
       ▲                                                     │   regenerate / quit         overwritten;
 case collector                                              ▼                             changes_v1_to_v2.md
 (web search → drafts)                                  FACT CHECK (AI, flags only)
                                                        → hype_report.md, images
                                                        [H] you review before publishing
```

**[H]** marks a human approval gate. Nothing is published automatically.

- **Hype check** (`src/hype_check.py`): rule-based, no LLM. It checks:
  - banned phrases, including inside hashtags
  - the exact disclaimer
  - length and format
  - that every number is in an approved case file
  - income promises
  - a practical tip
  - generic visuals
- **Fact check** (`src/fact_check.py`): one LLM call per ready post. It compares each sentence with a number
  against the source case and **only flags**, for example two true facts merged into a false claim.

## 3. Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill it in; .env is never committed
```

Settings in `.env`:

| Setting | Used by | What it does |
|---|---|---|
| `OPENAI_API_KEY` | pipeline (default provider), Gradio, case collector | Needed for every LLM step with `--provider openai` (the default) and always for the case collector |
| `ANTHROPIC_API_KEY` | `--provider anthropic`, `poc.py` | Only if you use Anthropic |
| `PUBLISH_MODEL` | PUBLISH step only (`src.main` and the app: posts, revisions, Fix automatically) | Model that writes the posts (we used `gpt-4o`; the example file says `gpt-4o-mini`). Other steps use `--model` |
| `SEARCH_MODEL` | case collector | Web-search model (default `gpt-4.1`); not in `.env.example`, add it to change the default |
| `LLM_PROVIDER`, `LLM_MODEL` | `poc.py` only | Provider and model for the original PoC script |

## 4. Run it

**CLI** (the full workflow, from the project root):

```bash
python -m src.main                                  # suggests 3 topics → pick → approve brief → posts → checks → feedback
python -m src.main --topic "..." --platform both    # skip the suggestions, brief this topic
python -m src.main --brief outputs/<run>/brief.md   # publish an already approved brief
```

| Flag | Meaning |
|---|---|
| `--platform linkedin\|instagram\|both` | default `both` |
| `--template NAME` | `claim_vs_reality`, `trade_off_card` or `bias_breakdown` (default: the suggested one) |
| `--pillar "Price it"` | force one playbook pillar (default: prefer the least-used pillars in past runs) |
| `--type tip` | tip-only posts: suggests the 3 least-used playbook tips (no AI call), no story (default `story`) |
| `--collect` | look for new case studies first (saved as drafts) |
| `--no-images`, `--no-fact-check`, `--no-iterate` | skip images, the AI fact check, or the feedback question |
| `--provider openai\|anthropic`, `--model NAME` | LLM for every step (default `openai` / `gpt-4o-mini`); `PUBLISH_MODEL` overrides PUBLISH |
| `--kb PATH` | another knowledge base folder (default `knowledge_base`) |

Each run writes to `outputs/<YYYY-MM-DD>_<topic-slug>/`:

- `brief.md`
- `linkedin_v1.md`, `instagram_v1.md`, plus `v1b` for the retry
- `hype_report.md`
- `slides/` (7 PNGs, 1080x1350) and `linkedin_cover.png`
- for a feedback round: `feedback_v1.md`, `*_v2.md` and `changes_v1_to_v2.md`

Only posts with `status: ready` get images. `outputs/` is not tracked in git; see [examples/](examples/) for
three real runs.

Other commands:

```bash
python -m src.hype_check path/to/post.md --platform linkedin     # check any post, e.g. one from ChatGPT
python -m src.image_renderer outputs/<run>/instagram_v1.md      # render a ready post as PNGs
python -m src.compare                                           # rebuild comparison/RESULTS.md
python src/case_collector.py --query "recruiter sells interview guide side income"
```

**Gradio demo** (the same pipeline in a browser):

```bash
python app.py                      # then open the URL it prints, usually http://127.0.0.1:7860
```

It has a step bar with three steps:

1. **Brief:** choose the post type (Story + tip, or Tip only), enter a topic (optional for Tip only: empty
   uses the next playbook tip), edit the brief, approve it.
2. **Post:** generate LinkedIn and Instagram posts (with `PUBLISH_MODEL`), see the hype-check result, the cover
   and the 7 slides. A failing post gets one automatic retry, then [Fix automatically] / [Accept anyway].
3. **Feedback:** write feedback, get v2 and a v1/v2 comparison.

Ready posts also get the AI fact check, shown as a "✓ Facts" / "Check facts" badge (switch it off under
Advanced). `python -m src.app` also starts the app.

## 5. Knowledge base

| Folder | What it holds | Rule |
|---|---|---|
| `knowledge_base/primary/` | **Our** voice and advice: `brand_guidelines.md` (tone, banned phrases, exact disclaimer, headlines, visual identity), `playbook.md` (tips in 4 pillars: Find it / Package it / Price it / Reality check), `past_content/` (4 sample posts), `team_stories.md` (only our own stories; empty for now) | The playbook is used only when its first line is `status: approved` |
| `knowledge_base/secondary/case_studies/` | **Other people's** public stories, one file per person, with the source URL | Only files with `status: approved` reach the AI; drafts and `rejected` files never do |

The AI tells team stories as our experience, so a public story never goes in `team_stories.md`. Numbers in a post
must come from an approved case file. The playbook is advice, never a source of facts.

**Add a case study:**

- **With the collector:** run `python src/case_collector.py` (or `python -m src.main --collect`). It saves each
  case as `status: draft`, with `source_url` and whether the search actually cited it.
- **By hand:** copy an existing file in `case_studies/` and keep the same fields. Write "Not stated" for
  anything the source doesn't say.
- **Then, either way:** open the source, check every fact and number, fix or delete what isn't there, and
  change the line to `status: approved` (or `rejected`).

## 6. Project structure

```
.
├── app.py                      Gradio demo (python app.py)
├── poc.py                      the original PoC script (PoC history)
├── POC_TEST_STEPS.md           the original PoC checklist
├── PROJECT_REQUIREMENTS.md     requirements FR-001…FR-010, acceptance criteria, prompt log, change log
├── requirements.txt            Python packages
├── .env.example                settings to copy into .env
├── src/
│   ├── main.py                 CLI: monitor → brief → publish → iterate
│   ├── content_pipeline.py     prompts, topics, briefs, playbook, publish/revise
│   ├── knowledge_base.py       loads the KB, skips anything not approved
│   ├── document_processor.py   reads and splits Markdown
│   ├── prompt_templates.py     templates, anti-slop phrases, the disclaimer
│   ├── llm_integration.py      OpenAI / Anthropic calls
│   ├── hype_check.py           rule-based checks + hype_report.md
│   ├── fact_check.py           AI fact check (flags only)
│   ├── image_renderer.py       slides and LinkedIn cover (Pillow)
│   ├── change_summary.py       changes_v1_to_v2.md
│   ├── brand_config.py         reads config/brand.json (icons)
│   ├── case_collector.py       web search → draft case studies
│   └── compare.py              our posts vs ChatGPT → comparison/RESULTS.md
├── knowledge_base/             primary/ (ours) and secondary/case_studies/ (public stories)
├── templates/                  3 post formats
├── config/                     brand.json (colours, fonts, icons), vscode_agent.json
├── assets/                     Inter font (OFL) and Lucide icons (ISC)
├── tests/                      pytest, no API calls
├── comparison/                 uniqueness evidence vs ChatGPT
├── examples/                   3 real runs + the PoC posts
├── docs/                       kanban/ (board screenshots), DEMO_REHEARSAL.md (demo checklist)
└── outputs/                    every run (not tracked in git)
```

## 7. Uniqueness evidence

We gave ChatGPT the same request with no extra information, then ran both its posts and ours through the same
hype check. Our posts are from run N, also in [examples/01_clean-pass_ana](examples/01_clean-pass_ana/).

| Platform | Our pipeline | ChatGPT |
|---|---|---|
| LinkedIn | PASS, 11 of 11 checks | FAIL, 5 of 11 |
| Instagram | PASS, 20 of 20 checks | FAIL, 7 of 20 |

ChatGPT's posts had:

- banned hashtags (`#PassiveIncome`, `#SideHustle`)
- no disclaimer
- no practical tip
- 11 prices with no source (€9 to €199+)
- one income promise
- no real source

Ours name Ana Colak Fustin, and every number comes from her case file.

- [comparison/RESULTS.md](comparison/RESULTS.md): every check side by side, simple facts, both posts in full
  (`python -m src.compare`)
- [comparison/STRATEGIES.md](comparison/STRATEGIES.md): what makes our output different, and where it lives in
  the code
- [comparison/human_review_example.md](comparison/human_review_example.md): a false claim built from two true
  facts, which the hype check passed and a person caught

## 8. Tests

```bash
pytest tests          # or: python -m pytest -q
```

373 tests on 8 December 2026, all passing. The LLM is always replaced by a fake, so tests make no API calls and
cost nothing. `tests/test_gradio_app.py` needs `gradio` (in `requirements.txt`).

## 9. API costs

We list no prices because they change, and they depend on the model you choose. See the
[OpenAI pricing](https://openai.com/api/pricing/) and [Anthropic pricing](https://www.anthropic.com/pricing#api)
pages.

| Step | Model | LLM calls |
|---|---|---|
| MONITOR (topic ideas) | `--model` (default `gpt-4o-mini`) | 1, plus 1 if pillars must be re-paired, plus 1 per title with a banned word |
| BRIEF | `--model` | 0 for a suggested topic; 1 for a free-text `--topic` |
| PUBLISH | `PUBLISH_MODEL` (else `--model`) | 1 per platform, plus 1 automatic retry per failed post, plus 1 per "regenerate" |
| FACT CHECK | `--model`, temperature 0 | 1 per ready post |
| ITERATE (each feedback round) | `PUBLISH_MODEL` (else `--model`) + `--model` | 1 per platform + retries + 1 fact check per ready post |
| Case collector | `SEARCH_MODEL` (default `gpt-4.1`, web search) | 1 per query (3 default queries) |
| Hype check, images, compare | none | 0 |

**One full CLI run** with both platforms, one topic and no `--collect` makes at least 5 LLM calls:

- 1 for the topics
- 2 to publish (one per platform)
- 2 for the fact check (one per ready post)

With an automatic retry on each platform, it makes 7. Each feedback round adds about 4 more.

**The Gradio app** makes:

- 1 call for the brief
- 1 per platform to generate the posts
- 1 per platform for each revision

## 10. VS Code agent configuration

[`config/vscode_agent.json`](config/vscode_agent.json) tells the coding agent in VS Code about the workspace:

- the Python interpreter (`.venv/bin/python`)
- the module path (the project root)
- where the primary and secondary knowledge bases are
- where the templates are

No project code reads it.

How we worked with the coding agent:

- **Specs first.** Each step started from a requirement and its acceptance criteria in
  `PROJECT_REQUIREMENTS.md`, plus the agent rules there (approved KB only, never invent numbers, keep the human
  gates, reuse existing functions).
- **Small steps.** One card or step per prompt, for example "build PUBLISH + HYPE CHECK only, no images".
- **Tests every time.** Every step added tests with the LLM mocked, plus one real run, before the next step.
- **Prompt log.** Every prompt and what it changed is in the "Prompt tracking log" of `PROJECT_REQUIREMENTS.md`.
  Decisions and real-run results are in its "Change log". Since 4 December 2026, commit messages start with
  the requirement ID (FR-xxx).

## 11. PoC history

Before building the pipeline we ran a proof of concept. `poc.py` sends the brand guidelines and the approved
case studies, with one request, to the LLM:

> "Write a LinkedIn post / an Instagram carousel with 3 product ideas an HR professional could create from
> their experience to earn extra money."

We planned to compare the result (Post A) with ChatGPT's answer to the same request without our files (Post B).
To pass, Post A had to answer yes to all 6 questions below, and Post B had to fail at least 2:

1. Is it specific?
2. Does it avoid hype?
3. Is it responsible (disclaimer)?
4. Does it sound like us?
5. Is it honest about the effort?
6. Does it respect real people?

The checklist is in [POC_TEST_STEPS.md](POC_TEST_STEPS.md).

### Results

**PoC Post A (3 December 2026).** The posts are in [examples/00_poc_post_A/](examples/00_poc_post_A/). Our files
helped: both posts told Ana Colak Fustin's real story with numbers from her case file (400 templates a month,
$2,500 a month on average), and both included the disclaimer. But the model also did the following:

- **Bent a fact:** LinkedIn says "over 6,000 resume templates"; the source says 6,000 products.
- **Invented numbers:** for example "Price range: $10 - $25", "Estimated 15 hours", "$15-$40", "about
  20 hours".
- **Used a banned phrase:** `#SideHustle`.
- **Asked for a photo of a real person:** "A candid photo of Ana working at her desk".
- **Used weak headlines:** "Meet Ana's Journey", "Hook: 400 templates monthly!"

Checked later with our hype check, Post A fails 4 of 11 checks on LinkedIn and 9 of 20 on Instagram.

**What we learned.** Our files alone were not enough. The model still invents and still hypes. So the MVP added:

- approved-only case studies
- the rule-based hype check with an automatic retry
- the AI fact check
- headline and visual rules
- human approval gates
- the story + tip model

**Final comparison (6 December 2026, FR-007).** Posts from the full pipeline pass every check: LinkedIn 11 of 11,
Instagram 20 of 20. ChatGPT's posts fail: LinkedIn 5 of 11, Instagram 7 of 20 (see section 7). Of the 6 PoC
questions, the checks can answer 1 (a real number from our files), 2 (banned words) and 3 (the disclaimer).
ChatGPT fails all three on both platforms; our posts pass all three. Questions 4 (our voice) and 5 (honesty)
need people; the blind scoring is out of MVP scope (see Limitations).

## 12. Limitations & next steps

- **Blind scoring out of MVP scope.** The posts X/Y and `SCORING.md` are ready in `comparison/blind/`, but we did
  not score them, so "sounds like us" (question 4) is not proven.
- **Rules check words, not meaning.** The hype check knows that a number exists in the KB, not that it is used in
  its context. The AI fact check misses some swaps (for example "customers" → "products") and can be
  over-strict. Claims without numbers ("her work was so successful") are not checked at all. A person must
  review every post.
- **Test gaps.** No test checks that the `past_content/` samples are used as style examples. See the "open"
  items in `PROJECT_REQUIREMENTS.md`.
- **`team_stories.md` is empty (out of MVP scope).** Every story is a public case study; none is our own yet.
- **Scope.** The MVP covers one topic, "monetise what you already know". Phase 2 (build & launch) and Phase 3
  (career growth) are not built. There is no automatic posting, scheduling or analytics.
- **Model drift.** Word-count and format targets are not always followed, even by `gpt-4o`. The automatic retry
  and the accept / regenerate / quit choice handle this, at the cost of extra calls.

## 13. Team

Carolina and Tamara, Ironhack 2026.
