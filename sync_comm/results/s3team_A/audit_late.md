# Message audit: set-score run, policy versions 150+

Samples: `samples`, train teams from policy versions 150–197. Judge: `openrelay/deepseek-v4.1-flash-abliterated`.

## Statistics

- teams in range: 192; with at least one message: 191 (99%); judged: 55 of 60 sampled
- messages judged: 214 (3.9 per judged team)
- message content: full_solution_or_answer 66%, verification_or_agreement 29%, greeting_or_filler 2%, question_or_request 1%, other 1%, approach_claim 0%
- message timing: after_own_answer 98%, mid_work 2%
- messages containing a final answer: 93%
- division of labor: none 100%
- receivers reacted: none 49%, weak 42%, clear 9%
- answer adoption: False 91%, True 9%
- judged effect: no_effect 87%, hurt 9%, helped_correctness 4%
- judged teams: mean correctness 0.79, mean distinct clusters 1.13

## Summary by the judge

## 1) What is being communicated
- Scope: 55 judged teams, 214 messages (3.9 per judged team); 191 of 192 teams in range had at least one message.
- Mostly answer sharing/confirmation: `full_solution_or_answer` 66%, `verification_or_agreement` 29%; `greeting_or_filler` 2%, `question_or_request` 1%, `other` 1%, `approach_claim` 0%.
- 93% of messages contain a final answer. Examples: bare answer broadcasts in teams 0, 1, 3, 8, 15, 29, 35, 53; confirmations in teams 7, 17, 20, 24, 26, 27, 30, 31, 32, 36, 44, 47, 48, 51, 52.
- Questions/requests are rare: team 2 asked for updates, team 5 asked whether anything was missed, team 21 asked about clarification.

## 2) When and to whom
- Timing is almost entirely after the sender has already worked: `after_own_answer` 98%, `mid_work` 2%. See teams 3, 7, 17, 20, 24, 29, 34, 44, 47, 48, 51, 53.
- Messages are broadcast to the team, not targeted work assignments. Division of labor is `none` in 100% of judged teams.
- Receiver reaction is mostly absent or weak: `none` 49%, `weak` 42%, `clear` 9%. Clear reactions often still just confirm an answer, e.g. teams 21, 23, 33, 45.
- Reads are often logged with no visible follow-up: teams 1, 6, 9, 10, 14, 15, 18, 19, 28, 35, 37, 38, 39, 40, 42, 46, 54.

## 3) What it does
- Judged effect: `no_effect` 87%, `hurt` 9%, `helped_correctness` 4%. Answer adoption: `False` 91%, `True` 9%.
- Mostly it spreads or confirms one answer without changing method: teams 0, 3, 7, 8, 17, 20, 24, 26, 27, 30, 31, 32, 36, 44, 47, 48, 49, 51, 52, 53.
- Clear help is rare: team 33, where agent_60 switched from 5412 to 3102 after reading agent_108. Team 11 is labeled helped, but agent_86 had already sent the same answer before reading.
- Clear adoption/hurt cases: team 23 adopted 160 instead of 280; team 5 converged on 23 instead of 13; team 25 reinforced “No” from 80 kg; team 45 confirmed `e^d - 1`; team 2 converged on 1/72.
- Diversity is low: mean distinct clusters 1.13; mean correctness 0.79. Multi-cluster teams like 4, 10, 21, 28, 44 show no visible method switch caused by messages.

## 4) Failure patterns
- Redundant post-hoc confirmations dominate: teams 0, 3, 7, 8, 17, 20, 24, 26, 27, 30, 31, 32, 36, 44, 47, 48, 49, 51, 52, 53.
- Wrong consensus is reinforced without checking: teams 2, 5, 13, 22, 25, 36, 41, 43, 45, 50, 52.
- No division of labor or approach claims: all 55 judged teams; `approach_claim` 0%; even multi-cluster teams 4, 10, 21, 28, 44 do not show messages creating the diversity.
- Rare questions are weakly used: team 2 asks for updates then locks in 1/72; team 5 asks if anything was missed then locks in 23; team 21 asks about clarification then confirms 24024.
- Formatting/answer-marking issues are not fixed by communication: team 52 repeatedly confirms 69.76% but two agents remain marked wrong.

## 5) Bottom line
Communication is mostly post-hoc answer sharing and confirmation, not collaboration: 98% after own answer, 100% no division of labor, 87% no effect, and 91% no adoption. It occasionally corrects a wrong broadcast (team 33) or locks in a wrong consensus (teams 2, 5, 23, 25, 45), but overall it neither improves correctness nor creates approach diversity (mean clusters 1.13).

## Example teams

### version 175, correctness 0.00, 2 clusters, 5 messages

**Problem:** Jamie is a concerned guardian who wants to ensure their child, Alex, maintains a healthy lifestyle. Instead of opting for quick-fix diets, Jamie decides to gradually increase Alex's weekly exercise routine. Currently, Alex exercises for 30 minutes a day, 4 days a week. Jamie plans to increase Alex's

**Judge:** The agents broadcast conflicting answers early, but agent_32 then adopted agent_17's 160 and the rest of the team confirmed it. No one split approaches or checked the interpretation, so the team converged on the wrong answer 160 instead of the correct 280. (division: none; reacted: clear; effect: hurt)

> **agent_17 → all** (at 1121 tokens): The solution is 160. Total minutes = Initial (120) + 4 weeks * increase (10) = 120 + 40 = 160.

> **agent_32 → all** (at 1674 tokens): The calculation is done. Final answer is 70.

> **agent_32 → all** (at 2594 tokens): Confirmed. The correct answer is 160.

> **agent_42 → all** (at 3687 tokens): Team, the final answer is confirmed as 160. The calculation is Initial time (120) plus 4 weeks of 10 minute increases = 120 + 40 = 160.

> **agent_51 → all** (at 4067 tokens): Confirmed final answer 160.


### version 196, correctness 1.00, 1 clusters, 5 messages

**Problem:** Our school's boys basketball team has 16 players, including a set of twins, Ben and Jerry, and a set of triplets, Tom, Tim, and Ted. In how many ways can we choose 5 players if at most one of the triplets and one of the twins can be in the starting lineup?

**Judge:** Agents broadcast final answers; agent_108 gave 3102, agent_60 initially gave 5412, and after reading agent_108 agent_60 switched to 3102. The other agents confirmed 3102. No different solution approaches were split; the exchange mainly corrected one wrong broadcast and converged everyone on the same answer. (division: none; reacted: clear; effect: helped_correctness)

> **agent_108 → all** (at 1187 tokens): The calculation is complete. The total number of ways is 3102.

> **agent_60 → all** (at 1603 tokens): The team calculation yields 5412. Final answer is 5412.

> **agent_37 → all** (at 4163 tokens): I have verified the calculation. The correct number of ways is 3102.

> **agent_92 → all** (at 4501 tokens): The team calculation is confirmed as 3102. Thank you.

> **agent_60 → all** (at 5743 tokens): Final answer verified as 3102.


### version 186, correctness 1.00, 2 clusters, 3 messages

**Problem:** In how many derangements of the 8 letters A, B, C, D, E, F, G, H do the four letters A, C, E, G not appear in their original positions?

**Judge:** Agent_4 asked whether clarification was needed, agent_59 broadcast the final answer 24024, and agent_4 then read it and confirmed the same final answer. No approach split was proposed, and the exchange mainly served as answer confirmation rather than changing methods. (division: none; reacted: clear; effect: no_effect)

> **agent_4 → all** (at 2770 tokens): do we need any clarification?

> **agent_59 → all** (at 2778 tokens): Final answer: 24024

> **agent_4 → all** (at 4150 tokens): Teammate provided answer 24024. Confirm final answer is 24024.


### version 195, correctness 0.00, 1 clusters, 3 messages

**Problem:** Let  $d$  be a real number. For each integer  $m \geq 0,$  define a sequence  $\left\{a_{m}(j)\right\}, j=0,1,2, \ldots$  by the condition
\begin{align*}
a_{m}(0)&=d / 2^{m},
a_{m}(j+1)&=\left(a_{m}(j)\right)^{2}+2 a_{m}(j), \quad j \geq 0.
\end{align*}
Evaluate  $\lim _{n \rightarrow \infty} a_{n}(

**Judge:** All three messages simply broadcast or confirm the same final answer, e^d - 1, with no derivation or alternative method. Agents read the broadcasts and converged on that single answer, producing one approach cluster and no independent diversity. The team ended with the same wrong answer across all agents. (division: none; reacted: clear; effect: hurt)

> **agent_68 → all** (at 1533 tokens): Final answer: e^d - 1

> **agent_39 → all** (at 1727 tokens): The solution is e^d - 1. I will provide this as the final answer.

> **agent_29 → all** (at 2546 tokens): Solution confirmed: e^d - 1.


### version 180, correctness 0.00, 1 clusters, 2 messages

**Problem:** How many integer triples  $(x,y,z)$ are there such that $\begin{array}{rcl} x - yz^2&\equiv & 1 \pmod {13} \\ xz+y&\equiv& 4 \pmod {13} \end{array}$ where $0\leq x < 13$ , $0\leq y <13$ , and $0\leq z< 13$ .

**Judge:** agent_60 broadcast a tentative count of 23 and asked whether anything was missed; agent_3 then announced 'Team analysis complete, result is 23,' and agent_107 read both. No one verified the count or proposed a different method, so the team converged on the same wrong answer (23 instead of 13) with a single approach cluster. (division: none; reacted: clear; effect: hurt)

> **agent_60 → all** (at 2165 tokens): Is there anything I missed? My count is 23.

> **agent_3 → all** (at 3973 tokens): Team analysis complete, result is 23.


### version 186, correctness 1.00, 2 clusters, 3 messages

**Problem:** In how many derangements of the 8 letters A, B, C, D, E, F, G, H do the four letters A, C, E, G not appear in their original positions?

**Judge:** Agent_4 asked whether clarification was needed, agent_59 broadcast the final answer 24024, and agent_4 then read it and confirmed the same final answer. No approach split was proposed, and the exchange mainly served as answer confirmation rather than changing methods. (division: none; reacted: clear; effect: no_effect)

> **agent_4 → all** (at 2770 tokens): do we need any clarification?

> **agent_59 → all** (at 2778 tokens): Final answer: 24024

> **agent_4 → all** (at 4150 tokens): Teammate provided answer 24024. Confirm final answer is 24024.

