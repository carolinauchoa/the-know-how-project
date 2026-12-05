# Hype check: FAIL

## linkedin_v1.md — FAIL

| Check | Result | Details |
|---|---|---|
| Banned phrases | PASS | None of 25 banned phrases used |
| Disclaimer | PASS | Exact disclaimer present |
| Hook line has a number | PASS | Hook: "Alex Benjamin earned $2,000 revenue per month from selling resume templates." |
| Word count 120–200 | FAIL | 108 words (disclaimer and hashtags not counted); add at least 12 words |
| Short paragraphs (max 3 sentences) | FAIL | Too long: "2. However, the reality involves balancing a full-time job and personal responsibilities. Alex found this particularly c" |
| Hashtags (max 3) | PASS | 0 |
| Ends with question + disclaimer | PASS | Last lines: "Which skills from your day job could be the foundation of a side project?" / "This is educational content, not financial advice. Results vary, and you are responsible for deciding what is right for you." |
| Numbers grounded in KB | PASS | 3 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | No visual lines |

## linkedin_v1b.md — FAIL

LENGTH STILL FAILS after the automatic retry: 103 words (disclaimer and hashtags not counted); add at least 17 words. Try a stronger model for publishing: set PUBLISH_MODEL in .env.

| Check | Result | Details |
|---|---|---|
| Banned phrases | PASS | None of 25 banned phrases used |
| Disclaimer | PASS | Exact disclaimer present |
| Hook line has a number | PASS | Hook: "Alex Benjamin earned $2,000 revenue per month from selling resume templates." |
| Word count 120–200 | FAIL | 103 words (disclaimer and hashtags not counted); add at least 17 words |
| Short paragraphs (max 3 sentences) | PASS | 5 paragraphs |
| Hashtags (max 3) | PASS | 0 |
| Ends with question + disclaimer | PASS | Last lines: "Which skills from your day job could be the foundation of a side project?" / "This is educational content, not financial advice. Results vary, and you are responsible for deciding what is right for you." |
| Numbers grounded in KB | PASS | 3 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | No visual lines |

## instagram_v1.md — FAIL

| Check | Result | Details |
|---|---|---|
| Banned phrases | FAIL | Found: "effortless"; "effortless" |
| Exactly 7 slides | PASS | 7 slides |
| Slide titles (1–6 words) | PASS | All titles OK |
| Slide titles: no vague words | PASS | None of 6 vague words used |
| Slide titles: not generic labels | PASS | All titles are specific |
| Every slide has an allowed Icon: | PASS | All icons from the allowlist |
| Slide text (max 25 words) | PASS | All slides OK (disclaimer not counted) |
| Every slide has a Visual: line | PASS | All slides |
| Disclaimer | PASS | Exact disclaimer present in Slide 7 |
| Caption present | PASS | Caption found |
| Caption length (max 80 words) | PASS | 33 words (hashtags not counted) |
| Caption has exactly one question | PASS | 1 question mark(s) |
| Caption hashtags (max 5) | PASS | 5: #resume #sideproject #entrepreneur #growth #dedication |
| Numbers grounded in KB | PASS | 4 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | 7 visual line(s), none name a real person |

## instagram_v1b.md — PASS

Status: ready (passed the hype check).

| Check | Result | Details |
|---|---|---|
| Banned phrases | PASS | None of 25 banned phrases used |
| Exactly 7 slides | PASS | 7 slides |
| Slide titles (1–6 words) | PASS | All titles OK |
| Slide titles: no vague words | PASS | None of 6 vague words used |
| Slide titles: not generic labels | PASS | All titles are specific |
| Every slide has an allowed Icon: | PASS | All icons from the allowlist |
| Slide text (max 25 words) | PASS | All slides OK (disclaimer not counted) |
| Every slide has a Visual: line | PASS | All slides |
| Disclaimer | PASS | Exact disclaimer present in Slide 7 |
| Caption present | PASS | Caption found |
| Caption length (max 80 words) | PASS | 33 words (hashtags not counted) |
| Caption has exactly one question | PASS | 1 question mark(s) |
| Caption hashtags (max 5) | PASS | 5: #resume #sideproject #entrepreneur #growth #dedication |
| Numbers grounded in KB | PASS | 4 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | 7 visual line(s), none name a real person |

## Fact check (AI-assisted, needs human review)

An extra LLM call compared each sentence that has a number with the source case. It only flags; it never approves. A human must still check every number.

### instagram_v1b.md

Fact check found no unsupported claims in 4 sentence(s).
