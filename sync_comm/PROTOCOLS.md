# Communication protocols tested (zero training)

All protocols run a team of 8 agents on one problem, temperature 1.0, with the same system framing
("the team scores highest when its agents reach correct solutions by DIFFERENT approaches"). Communication is
done through one tool, `share_strategy(message)`, exposed via the chat template's native tool-calling format
(vLLM `--enable-auto-tool-choice`, Hermes parser for Qwen3, `qwen3_coder` parser for Qwen3.5). A server-parsed
tool call counts as `tool`; a `<tool_call>{...}` block that the server parser rejected (usually invalid JSON escapes
from LaTeX backslashes) is recovered by a regex and counts as `raw_tool`; anything else is skipped and shown on the
board as "(no message received in time)". Round budgets: 1024 tokens for a message round (2048 for the
coordinator), 4096 for the solve (8192 / 12288 in the budget variants).

| cond | rounds | what is communicated | who sees it | RL note |
|---|---|---|---|---|
| `indep` | 1 | nothing | – | control |
| `private` | 2 | own strategy (tool call) | only the author | controls for the extra turn / format |
| `sync` | 2 | strategy before solving | everyone, after a barrier | the user's protocol; one extra short generation per agent |
| `sync2` | 3 | strategy, then a revised strategy after seeing the board | everyone, two barriers | cheap second round; gives the policy a chance to de-duplicate |
| `leader` | 2 | agent 1 assigns a different approach to every agent | everyone (single solve turn each) | only one agent generates in round 1; coordinator is a natural RL target |
| `insight` | 2 | approach + a concrete intermediate result found while solving | everyone, after a barrier | message is grounded in work already done; closest to a shared scratchpad |
| `critique` | 2 | every agent's final answer + first 300 chars of its solution | everyone, after all have solved | answer-level exchange; tests self-correction from peers, not diversification |

Forced sequential board (`board_eval/`, AMD node): plans posted one after another, solver i sees plans 1..i-1 and
then all 8 plans while solving. Tested on Qwen3-4B-Base and Poly-EPO step 500 only.

## Metrics
- tool-call rate: share of agents whose message was usable (`tool` + `raw_tool`).
- mean@1: per-agent accuracy; pass@8 / maj@8: per team of 8 (any correct / majority answer correct).
- distinct answers per team; judge clusters per team (Qwen3-4B-Instruct-2507 clustering, same prompt as training);
  Poly-EPO set score (mean over 4-subsets of mean correctness x unique clusters / 4).
- len / clip: mean solution tokens, fraction of solutions that hit the generation or context limit.
- Error bars are bootstrap SEs over problems (MATH-500: 500 problems, 4 teams each for indep/private/sync and
  2 teams for the others; AIME25: 30 problems, 8 teams each).
