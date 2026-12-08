# Demo rehearsal (FR-008)

One full run with real API keys before the presentation, once in the CLI and once in the Gradio app. It proves
the whole flow works on a clean machine: brief → posts → hype check → fact check → images → v2.

**Cost:** about 10–16 LLM calls per path (topics, brief, 2 posts, retries, 2 fact checks, 1 feedback round),
a few cents with `gpt-4o`. **Time:** about 15 minutes per path.

Tick each box as you go. Write what happened in the **Notes** column, especially anything that failed.

## 0. Set-up

| | Step | Notes |
|---|---|---|
| [ ] | `git pull`, then `pip install -r requirements.txt` in the project's virtual environment | |
| [ ] | `.env` has a valid `OPENAI_API_KEY` and `PUBLISH_MODEL=gpt-4o` (gpt-4o-mini writes LinkedIn posts that are too short) | |
| [ ] | `pytest tests` → all tests pass (no API calls) | |
| [ ] | `knowledge_base/primary/playbook.md` starts with `status: approved` | |

## 1. CLI path

```bash
python -m src.main --platform both
```

| | Step | What to check | Notes |
|---|---|---|---|
| [ ] | Topics | 3 topics, each with a pillar and a tip from the playbook; the least-used pillar is listed first | |
| [ ] | Brief | Pick one topic. The brief has a key fact + source (not "not stated"), Pillar, Tip and the tip steps | |
| [ ] | Approve | `[a]pprove`: the first line of `brief.md` becomes `status: approved` | |
| [ ] | Posts | `linkedin_v1.md` and `instagram_v1.md` are written; a failing post gets exactly one retry (`v1b`) | |
| [ ] | Hype check | `hype_report.md`: PASS on both, or `[a]ccept anyway` noted as "accepted anyway by a human" | |
| [ ] | Fact check | "Fact check (AI-assisted, needs human review)" in `hype_report.md`; read every flagged sentence | |
| [ ] | Images | `slides/slide_01.png` … `slide_07.png` and `linkedin_cover.png`; open them, the text is readable | |
| [ ] | Feedback | `[f]eedback`, e.g. "make slide 1 headline stronger": `feedback_v1.md` is saved | |
| [ ] | v2 | `linkedin_v2.md` / `instagram_v2.md`, `slides_v2/`, `changes_v1_to_v2.md`; **v1 is unchanged** | |
| [ ] | Done | `[d]one`: the summary names the ready version per platform | |

Run folder: `outputs/<date>_<topic-slug>/` → write it here: ______________________

## 2. Gradio path

```bash
python app.py        # open http://127.0.0.1:7860
```

| | Step | What to check | Notes |
|---|---|---|---|
| [ ] | ① Brief | Click a demo idea, Platform "Both", **Create draft brief**: brief and "why this brief" appear | |
| [ ] | Edit + approve | Change one word in the brief, **Approve brief**: the button shows "✓ Brief approved", ② Post unlocks | |
| [ ] | ② Post | **Create the post**: LinkedIn and Instagram side by side, word and slide stats | |
| [ ] | Badges | Hype check ✓ PASS (or Needs a fix with reasons, then Fix automatically / Accept anyway) | |
| [ ] | Fact check | A "✓ Facts" or "Check facts" badge per ready post (Advanced → "AI fact check" is on) | |
| [ ] | Images | 7 slides in the gallery and the LinkedIn cover; nothing empty | |
| [ ] | Sources | "Sources & citations": each number names one approved case study | |
| [ ] | ③ Feedback | Type feedback, **Write the next version**: "What changed" and v1 / v2 side by side | |
| [ ] | Downloads | "Download generated files" and **Export PDF** work | |
| [ ] | Error path | Stop the network (or set a wrong key and restart), click an action: a plain "Something went wrong" + **Try again**, the drafts stay | |

## 3. Afterwards

| | Step | Notes |
|---|---|---|
| [ ] | Read every post as a person: facts match the case file, the story is the person's, the tip is ours | |
| [ ] | If a run is a good demo example, copy it to `examples/` (see `examples/README.md`) | |
| [ ] | Restore `.env` if you changed the key for the error path | |
| [ ] | Add a change-log row in `PROJECT_REQUIREMENTS.md` (date, run folder, PASS/FAIL, problems) and tick the FR-008 rehearsal item | |

## Back-up plan for the live demo

If the API or the network fails during the presentation, show a finished run instead:

- `examples/01_clean-pass_ana/`: brief, both posts, hype report, slides (passed on the first try)
- `examples/02_fail-then-fix_ana-audience/`: v1 → feedback → v2 with `changes_v1_to_v2.md`
- `comparison/RESULTS.md`: our posts vs ChatGPT's, with the same checks
