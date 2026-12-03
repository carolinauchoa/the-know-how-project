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
Only three things:

1. **Two small text files** with our information:
   - `brand_guidelines.md`: how we write, banned words, the disclaimer we always add
   - `team_stories.md`: one real story from us, with real numbers
2. **One Python script** (`poc.py`) that:
   - reads the two files
   - adds them to a request to the AI
   - sends the request to the AI (LLM API)
   - prints **one LinkedIn post**
3. **One comparison:** we send the same request to ChatGPT, without our files, and compare the two posts.

### The request we use
> "Write a LinkedIn post with 3 product ideas an HR professional could create from their experience to earn extra money."

### How it works

```
WITH our files:     our 2 files + request  →  AI (our script)  →  Post A
WITHOUT our files:  request only           →  ChatGPT          →  Post B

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

**The PoC works if:** Post A passes all 5 questions **and** Post B (ChatGPT) fails at least 2.

### What we leave for later (the MVP)
The PoC does **not** include: the full knowledge bases, Instagram carousels, the other prompt templates, the automatic hype check or the feedback round. These come after the PoC.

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
pip install openai anthropic markdown python-dotenv
cp .env.example .env            # add your API key here (never commit .env)
python poc.py
```

**Trello card:** `[PoC] Our files + 1 request → 1 LinkedIn post vs ChatGPT` (FR-002, FR-004, FR-008)