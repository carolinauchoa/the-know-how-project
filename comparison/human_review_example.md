# "Human caught it": two true facts, one false claim

**Run:** real run B, 4 December 2026 (copy in [`examples/03_human-review_alex-five-weeks/`](../examples/03_human-review_alex-five-weeks/))
**Post:** `instagram_v1b.md`, slide 1 (Instagram carousel about Alex Benjamin)
**Source case:** `knowledge_base/secondary/case_studies/alex-benjamin.md`

## The sentence

> Alex earned $2,000 a month from his side project in just five weeks.

Slide 1 also had the headline "$2,000 monthly revenue".

## What the source says

The case file has two facts, on two separate lines:

- **Money earned:** $2,000 revenue per month
- **Time to first sale:** about five weeks until first client, $1,600 in total that month

Each number is true. Joined in one sentence, they say something false: Alex was **not** earning $2,000
a month after five weeks. In his first month he earned $1,600. "In just five weeks" also adds speed
the source does not claim.

## Why the hype check passed it

The rule-based hype check (`src/hype_check.py`) passed all 16 checks on this post (see the run's
`hype_report.md`):

- **Numbers grounded in KB: PASS.** The check asks one question: is each number somewhere in an approved
  case file? "$2,000" is, and "five" (weeks) is. It does not check which fact a number belongs to.
- **Income promise: PASS.** The result is attributed to Alex in the past tense ("Alex earned"). That is
  allowed by design. The rule catches promises to the reader ("you can earn"), not merged facts.
- **Banned phrases: PASS.** "In just five weeks" is hype in tone, but none of its words are on the
  banned list.

Re-checked with today's rules (6 December 2026), the post fails on its **headline** ("$2,000 monthly
revenue" starts with a number and repeats the slide text). That rule was added after this run, on
5 December. The sentence itself still passes "Numbers grounded in KB" and "Income promise".
Rules alone cannot see a merged claim.

## Who flagged it

1. **A person, first.** Our review of the post found the problem and wrote it into the run's
   `hype_report.md` ("Human review notes (2026-12-04)"). We set the post to `status: failed`, even
   though the automatic checks passed. The same review flagged three weaker headlines:
   - "First sale came quickly": frames five weeks as fast
   - "Challenges faced": a generic label
   - "Takeaway: Start small and plan": starts with a label
2. **The AI fact check, afterwards.** We built `src/fact_check.py` because of this post. Its prompt uses
   this exact case as the example of a merged claim. Run on this post, it **flagged the sentence
   correctly**. It also flagged one borderline sentence: "$1,600 in his first month" where the source
   says "in total that month". (`PROJECT_REQUIREMENTS.md`, change log, 4 December 2026. That fact-check
   run is not saved in this run's `hype_report.md`.) The fact check only flags; a person decides.

## What we fixed

- **The post:** it was never published or marked ready. The review suggested this fix for slide 1:
  "Alex earned $1,600 in his first month, about five weeks in." Both facts come from the same source line.
- **The publish prompt:** we added a rule never to merge two facts into one sentence about cause or time,
  with this example (`src/content_pipeline.py`).
- **The fact check:** `src/fact_check.py`, on by default (`--fact-check`). It compares every sentence
  with a number against the source case. It runs on every ready post and writes
  "Fact check (AI-assisted, needs human review)" into `hype_report.md`.
- **The headlines:** no number-first headlines, at most one number per slide, and "Label: …" headlines
  are flagged (`src/hype_check.py`, `brand_guidelines.md`).
- **The brand guidelines:** "Never merge two facts into one claim about cause or time. Each number
  keeps its own context from the case file."

## Why this matters for the comparison

The hype check proves a post uses **real** numbers. It cannot prove the numbers are used **truthfully**.
That still takes the fact check plus a person. Later runs show the same thing:

- Run K: "6,000+ resume templates … in 50 countries". The source says 6,000 products and 50+ countries.
  Flagged by the fact check.
- Run L: "over 100 products". The source says >100 customers. Missed by the fact check, fixed by hand.

This is why our pipeline keeps a human approval gate before anything is published.
