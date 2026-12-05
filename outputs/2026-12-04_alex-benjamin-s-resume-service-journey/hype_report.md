# Hype check: FAIL

## linkedin_v1c.md — FAIL

| Check | Result | Details |
|---|---|---|
| Banned phrases | PASS | None of 25 banned phrases used |
| Disclaimer | PASS | Exact disclaimer present |
| Hook line has a number | PASS | Hook: "Alex earned $2,000 revenue per month from his resume writing service." |
| Word count 120–200 | FAIL | 95 words (disclaimer and hashtags not counted); add at least 25 words |
| Short paragraphs (max 3 sentences) | PASS | 6 paragraphs |
| Hashtags (max 3) | PASS | 0 |
| Ends with question + disclaimer | PASS | Last lines: "What small step could you take to explore a side project?" / "This is educational content, not financial advice. Results vary, and you are responsible for deciding what is right for you." |
| Numbers grounded in KB | PASS | 2 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | No visual lines |

## linkedin_v1d.md — FAIL

LENGTH STILL FAILS after the automatic retry: 94 words (disclaimer and hashtags not counted); add at least 26 words. Try a stronger model for publishing: set PUBLISH_MODEL in .env.

| Check | Result | Details |
|---|---|---|
| Banned phrases | PASS | None of 25 banned phrases used |
| Disclaimer | PASS | Exact disclaimer present |
| Hook line has a number | PASS | Hook: "Alex earned $2,000 revenue per month from his resume writing service." |
| Word count 120–200 | FAIL | 94 words (disclaimer and hashtags not counted); add at least 26 words |
| Short paragraphs (max 3 sentences) | PASS | 6 paragraphs |
| Hashtags (max 3) | PASS | 0 |
| Ends with question + disclaimer | PASS | Last lines: "What small step could you take to explore a side project?" / "This is educational content, not financial advice. Results vary, and you are responsible for deciding what is right for you." |
| Numbers grounded in KB | PASS | 2 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | No visual lines |

## instagram_v1c.md — FAIL

| Check | Result | Details |
|---|---|---|
| Banned phrases | FAIL | Found: "#sidehustle" |
| Exactly 7 slides | PASS | 7 slides |
| Slide titles (1–6 words) | PASS | All titles OK |
| Slide titles: no vague words | PASS | None of 6 vague words used |
| Slide titles: not generic labels | PASS | All titles are specific |
| Every slide has an allowed Icon: | PASS | All icons from the allowlist |
| Slide text (max 25 words) | PASS | All slides OK (disclaimer not counted) |
| Every slide has a Visual: line | PASS | All slides |
| Disclaimer | PASS | Exact disclaimer present in Slide 7 |
| Caption present | PASS | Caption found |
| Caption length (max 80 words) | PASS | 17 words (hashtags not counted) |
| Caption has exactly one question | PASS | 1 question mark(s) |
| Caption hashtags (max 5) | PASS | 5: #SideHustle #TimeManagement #WorkLifeBalance #CareerDevelopment #Entrepreneurship |
| Numbers grounded in KB | PASS | 4 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | 7 visual line(s), none name a real person |

## instagram_v1d.md — PASS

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
| Caption length (max 80 words) | PASS | 18 words (hashtags not counted) |
| Caption has exactly one question | PASS | 1 question mark(s) |
| Caption hashtags (max 5) | PASS | 0 |
| Numbers grounded in KB | PASS | 4 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | 7 visual line(s), none name a real person |

## Fact check (AI-assisted, needs human review)

An extra LLM call compared each sentence that has a number with the source case. It only flags; it never approves. A human must still check every number.

### instagram_v1d.md

Fact check flagged 2 of 6 sentence(s) with numbers — review before publishing.

| Sentence | Why it is flagged |
|---|---|
| Alex earned $2,000 a month while balancing family and work. | The sentence combines two facts; the source states $2,000 revenue per month and separately mentions balancing family and work. |
| He reached over 100 clients in his first year. | The sentence changes 'customers' to 'clients', which is not supported by the source. |
