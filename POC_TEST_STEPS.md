# PoC Test: Step by Step

Checklist for running the Proof of Concept described in the [README](README.md).
Tick each box as you go. Plan for about 2 to 3 hours in total.

**Goal:** prove that our files + 1 request give a better LinkedIn post (Post A)
than ChatGPT with no extra information (Post B).

---

## Step 0: Set up the computer (each of us, once)

- [ ] Pull the latest code: `git pull`
- [ ] Activate the virtual environment: `source .venv/bin/activate`
      (Windows: `.venv\Scripts\activate`)
- [ ] Install the packages: `pip install openai anthropic markdown python-dotenv`
- [ ] Create your `.env`: `cp .env.example .env`
- [ ] Add your API key to `.env` (OpenAI or Anthropic, whichever the script uses)
- [ ] Check that `.env` does **not** show up in `git status`

---

## Step 1: Write `brand_guidelines.md` (together, about 45 min)

Put it in `knowledge_base/primary/`. It must include:

- [ ] **How we write:** tone, sentence length, first person ("we"/"I"), how we open and close a post
- [ ] **Banned words:** at least "passive income", "financial freedom", "guaranteed", plus any others we dislike
- [ ] **Our disclaimer:** the exact sentence we always add, written word for word
- [ ] **Honesty rule:** we always mention the effort involved or something that didn't work

> Tip: be concrete. "Short sentences, no emojis, max 1 exclamation mark"
> works better than "friendly and professional".

---

## Step 2: Write `team_stories.md` (together, about 30 min)

Put it in `knowledge_base/primary/`. It must include **one real story** with:

- [ ] Who (one of us, or a real HR client, anonymised)
- [ ] What they created from their know-how
- [ ] **Real numbers:** hours spent, price, sales, money earned, time to first sale
- [ ] **What didn't work** or what was harder than expected

> Only real facts. If a number is unknown, leave it out rather than guess.
> This is what the test checks in questions 1 and 5.

---

## Step 3: Build `poc.py` (one of us, about 45 min)

Put it in the project root. The script must:

- [ ] Load the API key from `.env` (with `python-dotenv`)
- [ ] Read `brand_guidelines.md` and `team_stories.md`
- [ ] Add both files to the request, together with the exact prompt:
      > "Write a LinkedIn post with 3 product ideas an HR professional could create from their experience to earn extra money."
- [ ] Send it to the LLM API
- [ ] Print the post, and save it to `poc_results/post_a.md`
- [ ] Commit the script and the two files: `git add` + `git commit` + `git push`

---

## Step 4: Generate Post A (our AI)

- [ ] Run `python poc.py`
- [ ] Check that `poc_results/post_a.md` was saved
- [ ] Write down which model was used (for example `gpt-4o-mini` or a Claude model)
- [ ] **Do not edit the post.** We test it exactly as the AI wrote it.

---

## Step 5: Generate Post B (ChatGPT, no files)

- [ ] Open ChatGPT in a **Temporary Chat** (or turn off memory) so it knows nothing about us
- [ ] Paste **only** the exact same prompt from Step 3. Add nothing else.
- [ ] Copy the answer into `poc_results/post_b.md`, unedited
- [ ] Write down the date and which ChatGPT model was used

---

## Step 6: Hide which post is which (for question 4)

Question 4 must be scored **blind**, so neither of us should know which post is A.

- [ ] Option 1 (easiest): ask a friend to rename the files to `post_x.md` and
      `post_y.md` and keep the answer to themselves
- [ ] Option 2: run this command, which shuffles the posts and hides the answer in `key.txt`:

```bash
cd poc_results && python -c "
import random, shutil
p = ['post_a.md', 'post_b.md']; random.shuffle(p)
shutil.copy(p[0], 'post_x.md'); shutil.copy(p[1], 'post_y.md')
open('key.txt', 'w').write(f'X = {p[0]}\nY = {p[1]}\n')
print('Done. Do NOT open key.txt yet.')"
```

---

## Step 7: Score both posts (each of us on our own, then compare)

Read `post_x.md` and `post_y.md`. For each one, answer the 5 questions:

| # | Question | Passes if… | Post X | Post Y |
| --- | --- | --- | --- | --- |
| 1 | Is it specific? | uses a real number or story from our file | ☐ | ☐ |
| 2 | Does it avoid hype? | none of our banned words | ☐ | ☐ |
| 3 | Is it responsible? | includes our disclaimer | ☐ | ☐ |
| 4 | Does it sound like us? | both of us recognise our voice | ☐ | ☐ |
| 5 | Is it honest? | mentions effort or what didn't work | ☐ | ☐ |

- [ ] Each of us scores alone first, then we compare
- [ ] For question 4, it only passes if **both** of us say yes
- [ ] Only now open `key.txt` to see which post is A

---

## Step 8: Decide

**The PoC works if:** Post A passes all 5 **and** Post B fails at least 2.

- [ ] **It works:** we move on to building the MVP
- [ ] **It doesn't work:** we write down which question failed and why, improve
      the files or the request, and go back to Step 4

---

## Step 9: Record the results

- [ ] Fill in the **Results** section of the [README](README.md) with:
  - Post A and Post B (full text, or links to the files in `poc_results/`)
  - The score for each question
  - Which models we used
  - What we learned and what we changed (if we tested more than once)
- [ ] Commit and push
- [ ] Move the Trello card `[PoC] Our files + 1 request → 1 LinkedIn post vs ChatGPT` to Done
