# The Know-How Project - AI Content Creator
## delivered by Carolina and Tamara, December 2026

The Know How is a personal brand that helps professionals grow with what they already know. This project builds an AI Content Creator that generates on-brand content from two knowledge bases. The MVP focuses on turning your know-how into a product that earns extra money.

## Proof of Concept (PoC)

### What is the PoC?
A small test we run **before** building the full project. It checks whether our main idea works.

### What are we testing?
**Our main idea:** if we give the AI our own information (how we write, words we never use, our real stories with real numbers), it writes better content than ChatGPT does with no extra information.

If this is true, the project is worth building. If not, we fix it now, before spending two weeks on it.

### What we build for the PoC

1. **The knowledge base** (`knowledge_base/`):
   - `primary/brand_guidelines.md`: how we write, banned words, visual direction, the disclaimer we always add
   - `primary/team_stories.md`: **only our own stories** (one of us, or a real HR client, anonymised). The AI presents anything here as our experience, so public stories never go here. While the file holds only its instruction comment, it is skipped.
   - `secondary/case_studies/`: real public case studies, one file each, with the source. Only files marked `status: approved` are used.
2. **A case collector** (`src/case_collector.py`) that searches the web for real stories and saves each one as a `status: draft` file in `secondary/case_studies/`. One of us checks every fact against the source, then changes it to `status: approved`. Drafts never reach the AI.
3. **One Python script** (`poc.py`) that:
   - reads the brand guidelines and the approved case studies
   - adds them to a request to the AI (OpenAI or Anthropic, chosen in `.env`)
   - writes **one LinkedIn post** and **one Instagram carousel** (7 slides + caption)
   - prints them and saves them to `outputs/post_A_linkedin.md` and `outputs/post_A_instagram.md`
4. **One comparison:** we send the same request to ChatGPT, without our files, and compare the posts.

### The request we use
> "Write a LinkedIn post / an Instagram carousel with 3 product ideas an HR professional could create from their experience to earn extra money."

The topic is the same for both platforms; only the format changes.

### How it works

```
WITH our files:     knowledge base + request  →  AI (poc.py)  →  Post A (LinkedIn + Instagram)
WITHOUT our files:  request only              →  ChatGPT      →  Post B

Then we compare Post A and Post B.
```

### How we know if it worked
We check Post A against 5 questions:

| # | Question | Post A passes if… |
| --- | --- | --- |
| 1 | Is it specific? | it uses a real number or story from our file |
| 2 | Does it avoid hype? | it has none of our banned words ("passive income", "financial freedom", "guaranteed") |
| 3 | Is it responsible? | it includes our disclaimer |
| 4 | Does it sound like us? | both of us recognise our voice (we read the posts without knowing which is which) |
| 5 | Is it honest? | it mentions the effort or what didn't work, not only the good side |
| 6 | Does it respect real people? | it credits the case study to the real person with the source, never as our story, and its visuals are generic (never a photo of that person) |

**The PoC works if:** Post A passes all 6 questions **and** Post B (ChatGPT) fails at least 2.

### What we leave for later (the MVP)
The PoC does **not** include: the automatic hype check or the feedback round. These come after the PoC.

Already started for the MVP, in `src/`: a knowledge-base loader (`knowledge_base.py`), prompt templates (`prompt_templates.py` with the formats in `templates/`: trade-off card, bias breakdown, claim vs. reality carousel) and an LLM wrapper (`llm_integration.py`). `python -m src.main` prints the full prompt the pipeline builds, as a smoke test.

### What happens after the PoC
- **It works:** we build the full project on top of the same idea.
- **It doesn't work:** we improve our files or the request, test again, and write down what we changed.

Either way, Post A and Post B become the first "AI vs ChatGPT" example for our final demo.

### Results
_Fill in after the test: Post A, Post B, the score for each question, and what we learned._

---

## How to run the PoC

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # add your API key + LLM_PROVIDER (never commit .env)

python poc.py                   # LinkedIn post + Instagram carousel → outputs/
python poc.py linkedin          # only LinkedIn
python poc.py instagram         # only Instagram
```

To collect new case studies (needs `OPENAI_API_KEY`):

```bash
python src/case_collector.py                       # default queries
python src/case_collector.py --query "recruiter sells interview guide side income"
```

Then open each new draft in `knowledge_base/secondary/case_studies/`, check it against the source, and set `status: approved`.

Every post is a STORY + PRACTICAL TIP: one real story from an approved case, then one tip from our playbook
(`knowledge_base/primary/playbook.md`, pillars Find it / Package it / Price it / Reality check). The playbook is a
draft: review it and change its first line to `status: approved`. Until then `python -m src.main` stops with
"No approved playbook" before any LLM call.

To suggest topics, write a brief and approve it (FR-006, monitor + brief):

```bash
python -m src.main                       # suggests 3 topics, pick 1-3
python -m src.main --topic "..." --platform both --template claim_vs_reality
python -m src.main --collect             # look for new cases first (saved as drafts)
pytest tests                             # tests, no API calls
```

Briefs are saved to `outputs/<YYYY-MM-DD>_<topic-slug>/brief.md`. Only a brief with
`status: approved` on its first line moves to the next step.

After approval the pipeline writes the posts (`linkedin_v1.md`, `instagram_v1.md`) in the same
folder and runs the hype check (`hype_report.md`). A failed post is regenerated once
automatically (`v1b`); if it still fails you choose accept anyway / regenerate / quit. Only a
post that passes or that you accept gets `status: ready`.

```bash
python -m src.main --no-collect --platform both
python -m src.main --brief outputs/<run>/brief.md --platform linkedin   # publish an approved brief
python -m src.hype_check path/to/post.md --platform linkedin           # check any post, e.g. ChatGPT's Post B
python -m src.image_renderer outputs/<run>/instagram_v1.md             # render a ready post as PNGs
```

Ready posts are rendered as text-only images in the brand colours (`config/brand.json`):
`slides/slide_01.png` … `slide_07.png` (Instagram, 1080x1350) and `linkedin_cover.png`
(1200x1200). Use `--no-images` to skip. Photo ideas from the `Visual:` lines go to
`slides/visual_notes.md`.

When the posts are ready the pipeline asks `[f]eedback / [d]one` (FR-006, iterate). Type
`f`, then one line of feedback, e.g. `less formal, stronger slide 1 headline, use Simi's story instead`.
The feedback goes to every ready post of the run (each platform takes only the parts that fit it):

- `feedback_v1.md`: your feedback.
- `linkedin_v2.md`, `instagram_v2.md`: the revised posts, with the same rules and checks as v1:
  hype check, one automatic retry (`v2b`), then accept anyway / regenerate / quit, then the fact check.
  v1 is never overwritten. A v2 that does not pass is not marked ready; v1 stays the ready version.
- `slides_v2/` and `linkedin_cover_v2.png`: images for the ready v2 posts.
- `changes_v1_to_v2.md`: your feedback, what changed (slide by slide / paragraph by paragraph),
  and the hype check and fact check results of v1 and v2 side by side.

Give feedback again for v3, v4…, or `d` when you are done. `--no-iterate` skips the question.

**Trello card:** `[PoC] Our files + 1 request → 1 LinkedIn post vs ChatGPT` (FR-002, FR-004, FR-008)

## Uniqueness evidence (FR-007)

Our pipeline vs. ChatGPT with the same request and no extra information, in [`comparison/`](comparison/):

- [`comparison/RESULTS.md`](comparison/RESULTS.md): both posts through the same hype check, check by check,
  for LinkedIn and Instagram, plus simple facts and both posts in full. Our posts come from run N
  (`outputs/2026-12-05_ana-s-template-success/`).
- [`comparison/blind/`](comparison/blind/): the posts shuffled as X / Y, and `SCORING.md`, where each of us
  scores the README questions by hand. Open `KEY.md` only after scoring.
- [`comparison/human_review_example.md`](comparison/human_review_example.md): a false claim built from two
  true facts, which the hype check passed and a person caught.
- [`comparison/STRATEGIES.md`](comparison/STRATEGIES.md): what makes our output different, and where each
  part lives in the code.

```bash
python -m src.compare            # rewrites comparison/RESULTS.md from comparison/inputs/
python -m src.compare --blind    # also shuffles the blind files (refuses once KEY.md exists; --force)
```

## How to run the Gradio demo (FR-010)

From the project root:

```bash
source .venv/bin/activate
pip install -r requirements.txt
python -m src.app
```

Open the local URL printed in the terminal, usually `http://127.0.0.1:7860`.

The demo follows the human-in-the-loop workflow:

1. **Brief** — enter a topic, edit the generated brief, and approve it.
2. **Post** — generate LinkedIn and Instagram content, run the real hype check,
   and view the rendered cover and seven-slide gallery.
3. **Feedback** — provide revision feedback, generate v2, and review the v1/v2
   comparison.

The CLI remains available through `python -m src.main`.
