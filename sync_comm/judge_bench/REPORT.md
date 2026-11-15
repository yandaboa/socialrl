# Which open model should judge approach diversity?

Benchmark of 22 open models × 4 judging prompts (88 configurations) as the clustering judge for the s³ team reward, run on `mi355x-4b` on Nov 14, 2026.
The question: which judges count *genuinely different computations* as different, and are not fooled by agents that announce a different approach but compute the same thing (the hack the base-model run learned).

![Pareto frontier](pareto_frontier.png)

## Headline

| Judge | Balanced accuracy on real transcripts (95% CI) | Same computation → split | Different → split | s per 256 teams, 1 GPU |
|---|---|---|---|---|
| **Qwen3.8-27B · strict prompt** (recommended) | **0.76 [0.71, 0.81]** | 39% | 91% | 114 |
| Qwen3.8-27B · strict · thinking | 0.79 [0.75, 0.83] | 42% | 100% | 591 |
| DeepSeek V4.1 Flash (API) · strict | 0.76 [0.72, 0.81] | 42% | 94% | 107 (remote) |
| Mistral-Small-3.2-24B · claimed-vs-executed | 0.68 [0.61, 0.74] | 41% | 76% | 63 |
| Ministral-3-8B · claimed-vs-executed | 0.61 [0.55, 0.67] | 53% | 75% | 29 |
| **Current training judge** (Qwen3-4B-Instruct · Poly-EPO rubric) | 0.60 [0.54, 0.64] | 69% | 88% | ~27 |

0.5 is chance. "Same computation → split" is the hack: the share of pairs that do the same mathematics which the judge still rewards as diverse.

## Findings

1. **The current judge is near chance on the run's transcripts.** It splits 69% of same-computation pairs, and 92% of them in the final policy's teams. That is the reward hacking we saw, measured directly.
2. **Qwen3.8-27B with the "strict" prompt matches DeepSeek V4.1 Flash** (0.76 vs 0.76) and runs locally. The strict prompt is the existing Poly-EPO rubric plus four lines: ignore talk about teammates and "different" approaches, judge only the mathematics carried out, when in doubt merge, and planning-only responses get their own bucket (`run_judge.py` TEAM_RULES, already in `rl_judge.py` behind `S3_JUDGE_STRICT=1`).
3. **The prompt matters as much as the model, but only for strong models.** Qwen3.8-27B goes from 0.60 with the plain rubric to 0.76 with the strict one. For models at or below ~14B the strict addendum makes little difference.
4. **Thinking is not worth it.** Qwen3.8-27B with thinking is +0.03 (inside the noise) at 5× the time. For small Qwen3.5 models thinking made things worse and caused 14–41% failed calls.
5. **Small models are not usable.** Everything at or below 9B scores 0.50–0.61. Qwen3.5-9B is no better than the current 4B judge; GLM-4.7-Flash, LFM2.5 and Nemotron-3.5-Lightning are at chance.
6. **Announced labels alone fool nobody; the messy transcripts do.** On the constructed teams (four clean write-ups of one method, each prefixed with a different approach name), good judges split almost none of them, and the label adds ~0 points of splitting. The failures happen on real transcripts, where the framing, chatter and abandoned attempts make the same computation look different.
7. **The pairwise prompt looks good on paper but is biased to "same".** Asking "do these two compute the same thing?" for every pair gets 0.75 on real transcripts even with Ministral-3-8B, but on the constructed set it merges genuinely different methods (it splits only 43% of them). As a reward it would under-pay real diversity, so it is excluded from the frontier.
8. **No judge closes the hole.** The best still splits ~40% of same-computation pairs. A policy trained against it will find what is left, so a better judge has to come with the other fixes (don't pay for copied answers, keep the judged text to the actual solution).
9. **DeepSeek's own grouping (from the earlier claim check) was too generous.** Scored against the blind labels it gets 0.68 and splits 65% of same-computation pairs, so the earlier "2.6 distinct computations per team" overstated real diversity; the conclusion that real diversity did not rise stands.

## Recommendation

Switch the training judge to **Qwen3.8-27B, strict prompt, thinking off**, then re-run the claim check on a short run before trusting it.

Deployment cost: the bf16 weights are ~56 GB, so the judge needs about 0.3 of each GPU's memory instead of the current 0.1 (or an FP8 checkpoint, untested here). Judging throughput is 114 s per 256 teams per GPU, about 30 s per step across 4 replicas, and judging overlaps rollout because teams are judged as they finish.

If memory is too tight, **Mistral-Small-3.2-24B with the claimed-vs-executed prompt** (0.68, 63 s) is the next point on the frontier.

## Method

**Natural set (what the frontier is scored on).** 240 teammate pairs drawn from the base-model run's saved transcripts (early, middle and final policy; training and eval). A blind reader saw only the problem and the two solutions, truncated to the 8,000 characters the training judge sees, and labelled each pair same / different computation / unclear. 12 unclear pairs were dropped, leaving 161 same and 67 different. Balanced accuracy = mean of (share of different pairs split) and (share of same pairs merged).

**Constructed set (a sanity check).** For 68 problems DeepSeek wrote four independent write-ups of one method and two of a genuinely different method. These were assembled into teams with known truth: one method with four different announced labels, one method with no labels, two methods with different labels, and two methods sharing one label. A configuration is on the frontier only if it splits at least 70% of genuinely different methods here.

**Protocols.** `rubric` = the production Poly-EPO prompt; `strict` = rubric + the team rules; `cc` = for each agent name what it claims and what it executes, then group by execution; `pair` = one same/different call per pair (6 calls per team). Every judge sees the same 8,000-character view. A failed call counts as "all different", as in the trainer.

**Timing.** Each model ran alone on one MI355X (bf16, vLLM 0.32, 64 concurrent requests, AITER attention where it loaded). Seconds are wall time for the 550 benchmark teams scaled to 256. The current judge's rubric timing was taken before switching to the faster attention backend, so its cost is quoted from the strict run (same prompt length).

## Caveats

- **The natural labels come from one blind reader.** A second independent pass was started and stopped by a usage limit, so inter-rater agreement is unknown. With 67 "different" pairs, differences under ~0.05 are noise (see the intervals).
- **The labels are pair-level, and the reader leaned "same".** Close calls were often solutions sharing an opening step before one diverged; judges that merge such pairs score higher here.
- **Not tested:** Phi-4 (16k context, too short), OLMo-3.1-32B (disk filled during download), models above ~35B total parameters, and quantized checkpoints.

## Files

- `REPORT.md`, `pareto_frontier.png`, `results_table.md` (all 88 configurations), `scores.json`
- `run_judge.py` (one config against an endpoint), `bench_model.sh` / `queue.sh` (pod runners), `score2.py` (scoring), `plot_frontier.py`
- `build_dataset.py`, `gen_controlled.py`, `data/` (items, gold, blind labels and keys)
- `out/` raw judge outputs; pod copy in `/workspace/judge_bench`
