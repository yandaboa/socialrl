# What the agents say to each other (s³ set-score run)

Date: 2026-11-12. Run: `/workspace/ckpt/s3team` on mi355x-4 — Qwen3.5-4B from base weights, 32 problems × 8 teams × 4 agents
per step, team-level reward = team set score (mean correctness × distinct approach clusters ÷ 4) minus the mean of the
other 7 teams on the problem. Audited at about step 200 of 400.

## Bottom line

Messages are almost entirely agents announcing or confirming an answer they have already reached. No sampled team used
messages to split solution approaches. Training made messaging more frequent but narrower: the early mid-work content
(partial results, approach claims) has all but disappeared, and what grew is "the answer is X" and "confirmed, X".
Messaging therefore neither raises correctness nor creates approach diversity.

## Evidence

Judge: DeepSeek (`openrelay/deepseek-v4.1-flash-abliterated`) labelled every message and each team's behaviour on saved
team transcripts. Percentages are the judge's labels and move by a few points between runs of the audit.

| | early training (policy versions 0–15) | late training (versions 150+) |
|---|---|---|
| Teams judged / messages judged | 33 / 65 | 55 / 214 |
| Saved teams with at least one message | 58% | 99% |
| Messages per judged team | 2.0 | 3.9 |
| Content: full solution or answer | 60% | 66% |
| Content: verification or agreement | 23% | 29% |
| Content: partial result or approach claim | 14% | under 1% |
| Sent after the sender already had its answer | 72% | 98% |
| Messages containing a final answer | 85% | 93% |
| Teams with any division of labor | 0% | 0% |
| Receivers clearly reacted to a message | 15% | 9% |
| Judged effect: none / hurt / helped correctness | 97% / 0% / 3% | 87% / 9% / 4% |
| Mean distinct clusters in judged teams (of 4) | 1.18 | 1.13 |

## Findings

1. **Content is post-hoc answer sharing.** Late in training, 95% of messages are an answer/solution broadcast or an
   agreement with one; 93% contain a final answer. Questions and requests are about 1%.
2. **Messages come too late to coordinate.** 98% are sent after the sender has solved the problem, usually to `all`.
   Approach claims before or during work fell from 6% of messages to none.
3. **No division of labor, early or late.** 0% of judged teams split approaches between agents, even though the system
   prompt says dividing approaches is worthwhile.
4. **The visible effect is consensus, and it cuts both ways.** One clear correction was found (an agent dropped a wrong
   answer after reading a teammate). Several teams confirmed and locked in a wrong answer. Net judged effect: none in 87%
   of teams, hurt in 9%, helped correctness in 4%.
5. **Diversity does not come from messages.** Teams with more than one approach cluster show no method switch caused by
   a message; their diversity comes from independent work.
6. **Reading lags sending, and reactions are weak.** Reads are often logged with no visible follow-up; receivers clearly
   reacted in 9% of late teams.

## How this fits the training curves

- Messages sent per agent rose from about 0.3 to 0.7–1.0 in training and to about 1.0–1.3 in eval, while eval set score
  (0.26–0.29) and eval clusters (1.1–1.2 of 4) stayed at the base model's level through 200 updates.
- The only diversity movement is in training: distinct clusters ÷ 4 went from 0.30 to about 0.34 in the set-score run
  and stayed at 0.30 in the accuracy-only baseline. The audit suggests that gain comes from agents' independent work,
  not from what they tell each other.
- In the accuracy-only baseline (mi355x-4b), eval messaging faded to about 0.1 sent per agent by 160–180 updates. That
  run has not been audited yet.

## Why the protocol produces this (interpretation, not measured)

- Every teammate gets the same reward, so broadcasting a finished answer is free and harmless; nothing specifically
  rewards claiming an approach before working.
- Messages only help diversity if they arrive before teammates commit to a method. Agents start solving immediately and
  in parallel, so by the time anyone has something to say, everyone has already chosen.
- Reading is optional and costs tokens; incoming messages also use context under the 8,192-token response cap.

## Caveats

- **Sample bias:** the saved transcripts are the first teams to finish in each step, so they skew to easier, faster
  problems (correctness about 0.8 vs about 0.65 over all training teams). Longer, harder problems are under-represented.
- Single judge model, one pass, no human spot-check of its labels beyond reading the example teams.
- Late sample: 55 of 60 sampled teams parsed; early sample: 33 of 37.

## Options this points to (not yet tried)

- A no-communication control with the same reward (`NO_COMM=1`, implemented, not run) to measure what messaging adds.
- Force an opening exchange before solving (each agent states its intended approach, then sees teammates' claims), the
  pattern that raised diversity in the zero-shot protocol evals (see `COMM_PROTOCOLS_REPORT.md`).
- Save a random sample of teams per step, not the first to finish, so audits are unbiased.

## Reproduce

    python sync_comm/verl_s3/audit_messages.py SAMPLES_DIR OUT.md --teams 60 --min-ver 150 --label "..."

Reports and per-team judgements: `sync_comm/results/s3team_A/audit_late.md`, `audit_early.md` (+ `.jsonl`).
Transcripts: `sync_comm/results/s3team_A/samples/` (copied from the pod's `teams/samples/`).
