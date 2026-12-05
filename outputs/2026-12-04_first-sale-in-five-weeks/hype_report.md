# Hype check: FAIL

## linkedin_v1.md — FAIL

| Check | Result | Details |
|---|---|---|
| Banned phrases | FAIL | Found: "effortlessly" |
| Disclaimer | PASS | Exact disclaimer present |
| Hook line has a number | PASS | Hook: "Alex earned $2,000 a month in his side project." |
| Word count 120–200 | FAIL | 114 words (disclaimer and hashtags not counted); add at least 6 words |
| Short paragraphs (max 3 sentences) | PASS | 7 paragraphs |
| Hashtags (max 3) | PASS | 0 |
| Ends with question + disclaimer | PASS | Last lines: "What could you realistically achieve with a few focused hours each week?" / "This is educational content, not financial advice. Results vary, and you are responsible for deciding what is right for you." |
| Numbers grounded in KB | PASS | 2 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | No visual lines |

## linkedin_v1b.md — FAIL

| Check | Result | Details |
|---|---|---|
| Banned phrases | PASS | None of 25 banned phrases used |
| Disclaimer | PASS | Exact disclaimer present |
| Hook line has a number | PASS | Hook: "Alex earned $2,000 a month in his side project." |
| Word count 120–200 | FAIL | 116 words (disclaimer and hashtags not counted); add at least 4 words |
| Short paragraphs (max 3 sentences) | PASS | 7 paragraphs |
| Hashtags (max 3) | PASS | 0 |
| Ends with question + disclaimer | PASS | Last lines: "What part of your experience could you turn into a valuable offering?" / "This is educational content, not financial advice. Results vary, and you are responsible for deciding what is right for you." |
| Numbers grounded in KB | PASS | 2 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | No visual lines |

## instagram_v1.md — FAIL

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
| Caption length (max 80 words) | PASS | 16 words (hashtags not counted) |
| Caption has exactly one question | PASS | 1 question mark(s) |
| Caption hashtags (max 5) | PASS | 5: #sidehustle #career #productivity #worklifebalance #entrepreneurship |
| Numbers grounded in KB | PASS | 3 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | 7 visual line(s), none name a real person |

## instagram_v1b.md — PASS

Status: failed (passed the automatic checks, then set to failed after human review: false claim on slide 1, see "Human review notes" below).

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
| Caption length (max 80 words) | PASS | 16 words (hashtags not counted) |
| Caption has exactly one question | PASS | 1 question mark(s) |
| Caption hashtags (max 5) | PASS | 0 |
| Numbers grounded in KB | PASS | 3 number(s) found in KB/brief |
| Income promise (income_promise) | PASS | No sentence promises the reader income |
| Visuals generic (no real person) | PASS | 7 visual line(s), none name a real person |

## Human review notes (2026-12-04) — instagram_v1b.md

The automatic checks above passed, but a review found problems the rules cannot see.
**Do not publish instagram_v1b.md (or its slides) until slide 1 is fixed.**

| Slide | Issue | Exact text | What the source says |
|---|---|---|---|
| 1 | FALSE CLAIM: two separate facts joined into one. Each number is in the KB, so "Numbers grounded in KB" passed. | "Alex earned $2,000 a month from his side project in just five weeks." | `alex-benjamin.md`: "Money earned: $2,000 revenue per month" and, separately, "Time to first sale: about five weeks until first client, $1,600 in total that month". |
| 6 | Hype-leaning headline: "quickly" frames five weeks as fast. | "First sale came quickly" | "about five weeks until first client" |
| 5 | Weak headline: a generic label, but not on the label list. | "Challenges faced" | — |
| 7 | Weak headline: starts with a label; only exact labels are caught. | "Takeaway: Start small and plan" | — |

Suggested fix for slide 1: "Alex earned $1,600 in his first month, about five weeks in." (both facts from the same source line).
