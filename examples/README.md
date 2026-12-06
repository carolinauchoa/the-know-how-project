# Example runs

Three real runs of the pipeline, copied unchanged from `outputs/`. `outputs/` itself is not tracked in git:
every run writes there, and it gets large.

A run folder holds:

- `brief.md`: the approved brief (story fact + source, pillar + tip)
- `linkedin_v*.md` / `instagram_v*.md`: each attempt, with its `status:` (`ready` or `failed`) on the first line
- `hype_report.md`: the hype check for every attempt, then the AI fact check and any human review notes
- `slides/`, `linkedin_cover.png`: images, rendered only for ready posts
- `feedback_v1.md`, `changes_v1_to_v2.md`: only when there was a v2

| Folder | What it shows |
|---|---|
| [00_poc_post_A](00_poc_post_A/) | **The PoC, before the pipeline.** 3 December 2026, `poc.py`: our files + one request, no checks. The posts contain real numbers, invented prices and hours, `#SideHustle`, and a photo of a real person. See "PoC history" in the main README. |
| [01_clean-pass_ana](01_clean-pass_ana/) | **Clean pass.** Run N, 5 December 2026. Ana Colak Fustin, pillar "Reality check". LinkedIn and Instagram v1 both passed every check on the first try (11 and 20 checks), and both fact checks were clean. These are the posts in [comparison/RESULTS.md](../comparison/RESULTS.md). |
| [02_fail-then-fix_ana-audience](02_fail-then-fix_ana-audience/) | **Fail, then fix.** Run K, 5 December 2026. Ana, pillar "Find it". Instagram v1 FAILED (icon "globe" is not on the allowlist), and the automatic retry v1b PASSED. The fact check then flagged slide 1: "6,000+ resume templates … in 50 countries", where the source says 6,000 products and 50+ countries. We fixed it as v2 (`feedback_v1.md`, `changes_v1_to_v2.md`, `slides_v2/`); v1b is kept. |
| [03_human-review_alex-five-weeks](03_human-review_alex-five-weeks/) | **A person caught it.** Run B, 4 December 2026. Alex Benjamin. Instagram v1b passed all 16 automatic checks, but slide 1 merged two true facts into a false claim: "$2,000 a month … in just five weeks". A human review set it to `failed`; see "Human review notes" in `hype_report.md`. The full story is in [comparison/human_review_example.md](../comparison/human_review_example.md). This run is from before the story + tip model and the fact check, so it has no tip and no fact-check section. |

To make your own run: `python -m src.main` (see the main [README](../README.md#run-it)).
