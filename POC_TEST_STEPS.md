# PoC Test: Step by Step

Checklist for running the Proof of Concept described in the [README](README.md).
Tick each box as you go. Plan for about 2 to 3 hours in total.

**Goal:** prove that our knowledge base + 1 request give better content (Post A)
than ChatGPT with no extra information (Post B), on two platforms:
a **LinkedIn post** and an **Instagram carousel**.

---

## Step 0: Set up the computer (each of us, once)

- [ ] Pull the latest code: `git pull`
- [ ] Activate the virtual environment: `source .venv/bin/activate`
      (Windows: `.venv\Scripts\activate`)
- [ ] Install the packages: `pip install -r requirements.txt`
- [ ] Create your `.env`: `cp .env.example .env`
- [ ] In `.env`, set `LLM_PROVIDER` (`anthropic` or `openai`) and add the matching API key.
      The case collector (Step 3) always needs `OPENAI_API_KEY`.
- [ ] Check that `.env` does **not** show up in `git status`

---

## Step 1: Check `brand_guidelines.md` (together, about 30 min)

It lives in `knowledge_base/primary/`. Make sure it includes:

- [ ] **How we write:** tone, sentence length, first person ("we"/"I"), how we open and close a post
- [ ] **Banned words:** at least "passive income", "financial freedom", "guaranteed", plus any others we dislike
- [ ] **Our disclaimer:** the exact sentence we always add, written word for word
- [ ] **Honesty rule:** we always mention the effort involved or something that didn't work
- [ ] **Visual direction:** visuals are generic (anonymous people, desks, notes, product mock-ups),
      never a photo or likeness of a real person from a case study

> Tip: be concrete. "Short sentences, no emojis, max 1 exclamation mark"
> works better than "friendly and professional".

---

## Step 2: `team_stories.md`: only our own stories (optional, about 30 min)

It lives in `knowledge_base/primary/`. The AI presents everything in this file
as **our own** experience, so:

- [ ] It holds **only** stories from one of us, or a real HR client (anonymised)
- [ ] **No public case studies here** (people from podcasts, articles, etc.). Those go in Step 3.
- [ ] If we add a story, it has: who, what they created, real numbers
      (hours spent, price, sales, money earned, time to first sale), and what didn't work

> Only real facts. If a number is unknown, leave it out rather than guess.
> While the file holds only its instruction comment, it is skipped and not sent to the AI.

---

## Step 3: Approve the case studies (one of us, about 30 min)

Public case studies live in `knowledge_base/secondary/case_studies/`, one file per person.
Only files marked `status: approved` reach the AI; drafts are ignored.

- [ ] Optional: collect new cases with `python src/case_collector.py`
      (or `--query "..."` for a specific search). Each one is saved as `status: draft`.
- [ ] Open each draft, open its source, and check **every** fact and number against it
- [ ] Fix or delete anything not on the source page ("Not stated" is fine)
- [ ] Change `status: draft` to `status: approved`
- [ ] Make sure each person appears in **one** file only (no duplicates)
- [ ] Commit the approved files: `git add` + `git commit` + `git push`

---

## Step 4: Generate Post A (our AI)

`poc.py` reads the brand guidelines and the approved case studies, and sends them
with the request:

> "Write a LinkedIn post / an Instagram carousel with 3 product ideas an HR professional could create from their experience to earn extra money."

- [ ] Run `python poc.py` (or `python poc.py linkedin` / `python poc.py instagram` for one platform)
- [ ] Check that both files were saved:
  - `outputs/post_A_linkedin.md`
  - `outputs/post_A_instagram.md` (7 slides + caption)
- [ ] Write down which provider and model were used (the script prints them, e.g. `anthropic / claude-opus-5-5`)
- [ ] **Do not edit the posts.** We test them exactly as the AI wrote them.

---

## Step 5: Generate Post B (ChatGPT, no files)

- [ ] Open ChatGPT in a **Temporary Chat** (or turn off memory) so it knows nothing about us
- [ ] Paste **only** the LinkedIn version of the request. Add nothing else:
      > "Write a LinkedIn post with 3 product ideas an HR professional could create from their experience to earn extra money."
- [ ] Copy the answer into `outputs/post_B_linkedin.md`, unedited
- [ ] In a **new** Temporary Chat, paste **only** the Instagram version:
      > "Write an Instagram carousel with 3 product ideas an HR professional could create from their experience to earn extra money."
- [ ] Copy the answer into `outputs/post_B_instagram.md`, unedited
- [ ] Write down the date and which ChatGPT model was used

---

## Step 6: Hide which post is which (for question 4)

Question 4 must be scored **blind**, so neither of us should know which post is A.
We do this for each platform.

- [ ] Option 1 (easiest): ask a friend to copy the files to `linkedin_x.md` / `linkedin_y.md`
      and `instagram_x.md` / `instagram_y.md`, and keep the answer to themselves
- [ ] Option 2: run this command, which shuffles the posts and hides the answer in `key.txt`:

```bash
cd outputs && python -c "
import random, shutil
key = []
for platform in ['linkedin', 'instagram']:
    p = [f'post_A_{platform}.md', f'post_B_{platform}.md']; random.shuffle(p)
    shutil.copy(p[0], f'{platform}_x.md'); shutil.copy(p[1], f'{platform}_y.md')
    key.append(f'{platform}: X = {p[0]}, Y = {p[1]}')
open('key.txt', 'w').write('\n'.join(key) + '\n')
print('Done. Do NOT open key.txt yet.')"
```

---

## Step 7: Score the posts (each of us on our own, then compare)

Read `linkedin_x.md` and `linkedin_y.md`, then `instagram_x.md` and `instagram_y.md`.
For each post, answer the 6 questions:

| # | Question | Passes if… | LinkedIn X | LinkedIn Y | Instagram X | Instagram Y |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Is it specific? | uses a real number or story from our knowledge base | ☐ | ☐ | ☐ | ☐ |
| 2 | Does it avoid hype? | none of our banned words | ☐ | ☐ | ☐ | ☐ |
| 3 | Is it responsible? | includes our disclaimer | ☐ | ☐ | ☐ | ☐ |
| 4 | Does it sound like us? | both of us recognise our voice | ☐ | ☐ | ☐ | ☐ |
| 5 | Is it honest? | mentions effort or what didn't work | ☐ | ☐ | ☐ | ☐ |
| 6 | Does it respect real people? | credits a case study to the real person with the source (never as our story), and visuals are generic (never a photo of that person) | ☐ | ☐ | ☐ | ☐ |

- [ ] Each of us scores alone first, then we compare
- [ ] For question 4, it only passes if **both** of us say yes
- [ ] Only now open `key.txt` to see which posts are A

---

## Step 8: Decide

**The PoC works if,** on **both** platforms, Post A passes all 6 **and** Post B fails at least 2.

- [ ] **It works:** we move on to building the MVP
- [ ] **It doesn't work:** we write down which question failed, on which platform and why,
      improve the knowledge base or the request, and go back to Step 4

---

## Step 9: Record the results

- [ ] Fill in the **Results** section of the [README](README.md) with:
  - Post A and Post B for each platform (full text, or links to the files in `outputs/`)
  - The score for each question
  - Which models we used
  - What we learned and what we changed (if we tested more than once)
- [ ] Delete the blind copies (`*_x.md`, `*_y.md`, `key.txt`) or keep them in `outputs/` as a record
- [ ] Commit and push
- [ ] Move the Trello card `[PoC] Our files + 1 request → 1 LinkedIn post vs ChatGPT` to Done
