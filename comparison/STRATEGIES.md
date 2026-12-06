# What makes our output different from a plain ChatGPT prompt

ChatGPT got one sentence. Our pipeline gives the model our own files and rules, then checks the result before
a person approves it. Each strategy below says where it lives in the code. The evidence is in
[RESULTS.md](RESULTS.md) and [human_review_example.md](human_review_example.md).

1. **Knowledge-base grounding, approved files only.** Every fact comes from a case file we checked against
   its public source and marked `status: approved`. Drafts never reach the model, and the playbook is used
   only once approved.
   - [knowledge_base.py](../src/knowledge_base.py) `needs_review_skip`
   - [content_pipeline.py](../src/content_pipeline.py) `load_approved_items`, `is_fact_source`
   - [case_collector.py](../src/case_collector.py): new cases are saved as drafts

2. **Story + tip.** Every post tells one real story, credited to the real person, then gives one practical
   tip from our own playbook (4 pillars). The story belongs to the person; the tip is ours.
   - [playbook.md](../knowledge_base/primary/playbook.md)
   - [content_pipeline.py](../src/content_pipeline.py) `playbook_tips`, `require_playbook`, `_playbook_rules`,
     `LINKEDIN_FORMAT`, `INSTAGRAM_FORMAT`

3. **Anti-slop rules.** Banned phrases come from our brand guidelines plus an anti-slop list. Banned openers,
   vague and generic headlines, number-free headlines, no merged facts and no income promises are all written
   into the prompt.
   - [brand_guidelines.md](../knowledge_base/primary/brand_guidelines.md)
   - [prompt_templates.py](../src/prompt_templates.py) `ANTI_SLOP_PHRASES`, `BANNED_OPENERS`
   - [content_pipeline.py](../src/content_pipeline.py) `all_banned_phrases`, `_headline_rules`

4. **Templates.** Fixed post shapes (claim vs. reality carousel, trade-off card, bias breakdown) and a fixed
   order: hook → story → lesson → tip → reality check → question → disclaimer.
   - [templates/](../templates/)
   - [prompt_templates.py](../src/prompt_templates.py) `load_template`, `build_prompt`

5. **Hype check (rule-based, no LLM).** Every post is checked for:
   - banned phrases, including inside hashtags
   - the exact disclaimer
   - length and format
   - numbers found in the approved knowledge base
   - income promises
   - a practical tip
   - generic visuals, never a real person

   A failed post is regenerated once automatically, with the failures as fix instructions.
   - [hype_check.py](../src/hype_check.py) `check_post`
   - [main.py](../src/main.py) `publish_platform`

6. **Fact check (AI-assisted, flags only).** Compares every sentence with a number against the source case,
   to catch true numbers in a false context ("$2,000 a month … in five weeks"). It never approves anything.
   - [fact_check.py](../src/fact_check.py) `run_fact_check`, `fact_check_prompt`

7. **Human approval gates.** A person approves:
   - each case file (`status: approved`)
   - the playbook
   - each brief (only an approved brief is published)
   - every failed post (accept anyway / regenerate / quit)

   Nothing is published automatically.
   - [content_pipeline.py](../src/content_pipeline.py) `approve_brief`, `brief_is_approved`
   - [main.py](../src/main.py) `review_brief`, `publish_platform`

8. **v1 → v2 iteration.** Our feedback goes to `revise_post`. The v2 goes through the same hype check and
   fact check. v1 is never overwritten, and `changes_v1_to_v2.md` shows what changed and how the checks
   moved.
   - [content_pipeline.py](../src/content_pipeline.py) `revise_post`
   - [main.py](../src/main.py) `iterate`, `revise_round`
   - [change_summary.py](../src/change_summary.py)
