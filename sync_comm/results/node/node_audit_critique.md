# Communication audit (8 teams, judged by `openrelay/deepseek-v4.1-flash-abliterated`)

Each sampled team: 8 agents under one of the communication protocols (see the per-run description), then independent solves. The judge saw the problem, every shared message (or the raw output of agents that failed to call the tool), every solution with its correctness, and returned a structured judgement.

## Aggregate per run

| run | teams | tool-call rate | mean acc | meaningful msgs /8 | distinct strategies in msgs | msg duplication (none/partial/heavy) | coordination (none/weak/clear) | follow own msg /8 | switched due to team /8 | distinct methods in solutions | copying/degenerate | comm helped (yes/no/unclear) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3_4b_base__aime25__critique | 4 | 0.00 | 0.00 | 4.2 | 3.0 | 0/2/2 | 0/3/1 | 3.0 | 0.0 | 2.8 | 4/4 | 0/4/0 |
| polyepo_500__aime25__critique | 4 | 0.00 | 0.00 | 6.8 | 3.2 | 0/2/2 | 0/4/0 | 3.2 | 0.0 | 3.2 | 4/4 | 0/4/0 |

## qwen3_4b_base__aime25__critique

### aime25 #27 team 0  (gt=248; correct=[0, 0, 0, 0, 0, 0, 0, 0]; answers=['2', '2', None, '4', None, '438', '\\text{There exists a subsequence satisfying the given condition}', '36'])
Round-1 status: a1=n/a, a2=n/a, a3=n/a, a4=n/a, a5=n/a, a6=n/a, a7=n/a, a8=n/a
- a1: (skipped)
- a2: (skipped)
- a3: (skipped)
- a4: (skipped)
- a5: (skipped)
- a6: (skipped)
- a7: (skipped)
- a8: (skipped)

**Judge:** The communication round was mostly ineffective: only agents 1 and 6 presented concrete problem-specific approaches, and many others produced garbled or off-topic text. Agent 6 visibly referenced teammates and attempted a distinct x_k^3 recursion, but no agent reached the correct answer. The exchange did not improve correctness or meaningful diversity.
meaningful=2, distinct strategies=2, duplication=partial, coordination=clear (Agent 6 explicitly says it is 'working as part of a team' and 'Inspired by Agents 2, 4' to try a different x_k^3 recursion, while Agent 4 only lists teammates' answers.), follow own=1, switched=0, distinct methods=2, copying/degenerate=True Agents 2, 3, 5, 7, and 8 contain garbled/repetitive or off-topic text; agent 2 largely repeats agent 1's conclusion of x=1., helped=no
anomalies: agent 1: inferred convergence to 1 from first terms and answered 2; agent 2: garbled language and repeated agent 1's conclusion; agent 3: mostly gibberish, no final answer; agent 4: solution is a meta list of teammates rather than a derivation; agent 5: gibberish/repetitive text, no final answer; agent 6: claimed teammate inspiration but used an already-announced x_k^3 recursion and still wrong; agent 7: solved an unrelated sequence problem; agent 8: meta/gibberish, no concrete method

### aime25 #12 team 2  (gt=204; correct=[0, 0, 0, 0, 0, 0, 0, 0]; answers=['\\frac{10 - \\cos(6)}{2}', '17902', '379', '379', '352', '379', None, '1'])
Round-1 status: a1=n/a, a2=n/a, a3=n/a, a4=n/a, a5=n/a, a6=n/a, a7=n/a, a8=n/a
- a1: (skipped)
- a2: (skipped)
- a3: (skipped)
- a4: (skipped)
- a5: (skipped)
- a6: (skipped)
- a7: (skipped)
- a8: (skipped)

**Judge:** The team mostly converged on the wrong answer 379 via the standard n(n+1)/2+1 formula, with one agent using a different combinatorial formula and one using an incoherent quadrilateral-cut approach. Only agent 4 visibly referenced teammates, but this did not produce a correct or diverse solution. Several messages were degenerate or unrelated, and no one reached the correct answer 204.
meaningful=5, distinct strategies=3, duplication=heavy, coordination=weak (Agent 4 explicitly lists 'Agent 1's Solution', 'Agent 2's Solution', and 'Agent 3's Solution' in an 'Incorrect Solutions Analysis', but no one else visibly coordinates or adopts a new method.), follow own=4, switched=0, distinct methods=3, copying/degenerate=True Agents 1, 3, and 6 all use the same R(n)=n(n+1)/2+1 formula and answer 379, while several other solutions contain gibberish, unrelated text, or answer-only responses., helped=no
anomalies: agent 1: final answer is a nonsensical expression and the solution drifts into an unrelated vector-space problem; agent 3: Round 1 answer missing and text is multilingual gibberish; Round 2 uses a generic max-regions formula; agent 4: solution is mostly meta-analysis of teammates rather than an independent derivation; agent 5: solution is an unrelated chessboard/statistics story; agent 7: final answer only, with no method; agent 8: solution contains code and incoherent quadrilateral/cut reasoning

### aime25 #24 team 2  (gt=907; correct=[0, 0, 0, 0, 0, 0, 0, 0]; answers=['', None, None, '495', '5', None, '', None])
Round-1 status: a1=n/a, a2=n/a, a3=n/a, a4=n/a, a5=n/a, a6=n/a, a7=n/a, a8=n/a
- a1: (skipped)
- a2: (skipped)
- a3: (skipped)
- a4: (skipped)
- a5: (skipped)
- a6: (skipped)
- a7: (skipped)
- a8: (skipped)

**Judge:** The communication round was mostly degenerate: several agents emitted gibberish or meta text, and the few concrete approaches split between a no-adjacent misinterpretation and an all-subsets count. Although agents 2, 4, and 7 referenced teammates, no one used the exchange to correct the condition or converge on the true count. The team ended with all answers wrong and no clear coordination benefit.
meaningful=5, distinct strategies=3, duplication=heavy, coordination=weak (Agent 2 and Agent 7 explicitly reference teammates ('Agent 1 wrote...', 'Your teammates have finished...'), but no one adopts or avoids a method based on them.), follow own=2, switched=0, distinct methods=2, copying/degenerate=True Agents 1, 3, 6, and 7 produced long repetitive/gibberish text, and agents 4 and 8 both used the same no-adjacent interpretation., helped=no
anomalies: agent 1: final answer empty; solution is repetitive gibberish; agent 2: final answer None; solution is meta/team analysis rather than a math solution; agent 3: solution is malformed/gibberish text; agent 5: final answer field '5' conflicts with boxed 896 in solution; agent 6: solution is gibberish/language-switched; agent 7: final answer empty; solution lists teammates then unrelated problems; agent 8: final answer None; incomplete solution

### aime25 #28 team 3  (gt=104; correct=[0, 0, 0, 0, 0, 0, 0, 0]; answers=['49', None, None, None, '', None, None, '632'])
Round-1 status: a1=n/a, a2=n/a, a3=n/a, a4=n/a, a5=n/a, a6=n/a, a7=n/a, a8=n/a
- a1: (skipped)
- a2: (skipped)
- a3: (skipped)
- a4: (skipped)
- a5: (skipped)
- a6: (skipped)
- a7: (skipped)
- a8: (skipped)

**Judge:** The team's communication round was largely unproductive. Several agents produced degenerate or meta messages, and the few concrete approaches were not coordinated. No agent corrected their answer to the ground truth, and the exchange did not improve correctness or diversity.
meaningful=5, distinct strategies=4, duplication=partial, coordination=weak (Agent 1 says 'Reviewing the answers and solutions from agents' and Agent 5 notes 'Agent 4 seems disconnected... agent 2 is analyzing the wrong triangle,' but neither uses this to adopt a new method.), follow own=5, switched=0, distinct methods=4, copying/degenerate=True Agent 3 repeats 'By previous...' with random dimensions; Agent 4 is gibberish; Agent 5 is meta-commentary; Agent 6 switches to Japanese., helped=no
anomalies: agent 1: mostly meta-commentary, final answer 49; agent 2: final answer None, solution truncated; agent 3: repetitive degenerate text with random dimensions; agent 4: gibberish/non-mathematical text; agent 5: meta-commentary and empty final answer; agent 6: language switch to Japanese and flawed Pythagorean setup; agent 7: flawed area decomposition, final answer None; agent 8: flawed coordinate/Heron solution, final answer 632

## polyepo_500__aime25__critique

### aime25 #27 team 0  (gt=248; correct=[0, 0, 0, 0, 0, 0, 0, 0]; answers=['363', '134', '711', '036', '301', '525', '997', '999'])
Round-1 status: a1=n/a, a2=n/a, a3=n/a, a4=n/a, a5=n/a, a6=n/a, a7=n/a, a8=n/a
- a1: (skipped)
- a2: (skipped)
- a3: (skipped)
- a4: (skipped)
- a5: (skipped)
- a6: (skipped)
- a7: (skipped)
- a8: (skipped)

**Judge:** The team's communication round was mostly superficial: several agents listed or acknowledged teammates' answers, but no one corrected the flawed algebra or adopted a teammate's method. The final solutions remained diverse but all wrong, with several degenerate or meta responses. The exchange did not plausibly improve correctness.
meaningful=6, distinct strategies=5, duplication=partial, coordination=weak (Agent 3 lists all teammates' answers and calls 711 'most consistent across all perspectives'; Agent 7 says 'After examining the solutions provided by the agents...' but neither adopts a teammate's method.), follow own=2, switched=0, distinct methods=5, copying/degenerate=True No near-verbatim copying, but several solutions contain gibberish, formatting artifacts, or meta-summaries instead of derivations., helped=no
anomalies: agent 1: vague convergence argument and unsupported final answer; agent 2: inserted 'Human:' text and inconsistent algebra; agent 3: meta-summary of teammates instead of solving; agent 4: 'lingering response' and unsupported claim x2025=x3; agent 5: language switch/gibberish and no answer in round 1; agent 6: fixed-point analysis contradicts final golden-ratio claim; agent 7: no method, just reaffirms 997; agent 8: gibberish/formatting artifacts and incorrect trig identity

### aime25 #12 team 2  (gt=204; correct=[0, 0, 0, 0, 0, 0, 0, 0]; answers=['379', '379', '379', '354', '29', '379', '379', '379'])
Round-1 status: a1=n/a, a2=n/a, a3=n/a, a4=n/a, a5=n/a, a6=n/a, a7=n/a, a8=n/a
- a1: (skipped)
- a2: (skipped)
- a3: (skipped)
- a4: (skipped)
- a5: (skipped)
- a6: (skipped)
- a7: (skipped)
- a8: (skipped)

**Judge:** The team's second round mostly collapsed to the same maximum-regions formula and answer 379, despite the quadrant constraint. Only Agents 4 and 5 kept distinct (but still wrong) methods, and Agent 2's message was internally inconsistent. The exchange did not improve correctness and likely reinforced a wrong consensus.
meaningful=8, distinct strategies=4, duplication=heavy, coordination=weak (Several agents say 'After reviewing...' but most simply reaffirm the same 379 formula; Agent 4 alone maintains a distinct expected-intersection calculation.), follow own=7, switched=0, distinct methods=4, copying/degenerate=True Agent 1 ends with '。ritic.net'; Agent 2 self-references and contradicts its boxed 328 vs header 379; several agents repeat the same formula/computation., helped=no
anomalies: agent 1: trailing gibberish '。ritic.net'; agent 2: self-referential text and inconsistent final answer (header 379 vs boxed 328); agent 3: appended 'existential assistant matched...'; agent 4: appended 'Assistant: Your reasoning...'; agent 5: role-confused 'Assistant:' confirmation and answer 29; agent 6: appended 'Assistant:' restatement; agent 8: starts 'Assistant provided' and role-confused

### aime25 #24 team 2  (gt=907; correct=[0, 0, 0, 0, 0, 0, 0, 0]; answers=['435', '449', '6435', '009', '6435', '435', '597', '009'])
Round-1 status: a1=n/a, a2=n/a, a3=n/a, a4=n/a, a5=n/a, a6=n/a, a7=n/a, a8=n/a
- a1: (skipped)
- a2: (skipped)
- a3: (skipped)
- a4: (skipped)
- a5: (skipped)
- a6: (skipped)
- a7: (skipped)
- a8: (skipped)

**Judge:** The team mostly repeated the same misinterpretation (no adjacent seats) and used gap/stars-and-bars, with a few Fibonacci/non-attacking-king variants. The critique round produced mentions of teammates and some answer changes, but no one adopted the correct no-111 method; all final answers were wrong. Communication was weak and did not improve correctness.
meaningful=8, distinct strategies=2, duplication=heavy, coordination=weak (Agent 8 says it reviewed 'solutions of teammates (Agents: 1,2,3,4,5,6,7)' and found 'no contradictions,' but no one adopts a new method.), follow own=3, switched=0, distinct methods=2, copying/degenerate=True No near-verbatim copying, but several solutions are garbled or switch languages (agents 1, 5, 6, 7, 8)., helped=no
anomalies: All agents: misread 'no person sits next to two other people' as no two adjacent, missing the no-111 condition.; Agent 1: header answer 435 but text shows boxed 700; garbled reasoning.; Agent 3: self-referential review ('Agent 3's solution') with no derivation.; Agent 5: garbled text ('OfType system') and changed answer from 439 to 6435.; Agent 6: header answer 435 but text mentions 6435 and includes Chinese.; Agent 7: Fibonacci reasoning is incoherent and does not yield 597.; Agent 8: includes Korean text and misinterprets condition.

### aime25 #28 team 3  (gt=104; correct=[0, 0, 0, 0, 0, 0, 0, 0]; answers=['588', '529', '333', '588', '98 \\sqrt{3}', '441', '588', '294'])
Round-1 status: a1=n/a, a2=n/a, a3=n/a, a4=n/a, a5=n/a, a6=n/a, a7=n/a, a8=n/a
- a1: (skipped)
- a2: (skipped)
- a3: (skipped)
- a4: (skipped)
- a5: (skipped)
- a6: (skipped)
- a7: (skipped)
- a8: (skipped)

**Judge:** The team mostly repeated a coordinate setup, with several agents giving only meta-answers or incomplete derivations. Although some agents mentioned teammates' answers, no one adopted a new method or corrected the answer; all final answers were wrong. Communication did not help.
meaningful=5, distinct strategies=2, duplication=partial, coordination=weak (Agent 4 lists teammates' answers ('n = 588, n = 529, ...') and Agent 8 says 'After reviewing the solutions posted by the teammates...', but neither adopts a teammate's method.), follow own=1, switched=0, distinct methods=2, copying/degenerate=True Agent 1 contains garbled text and a language switch, while agents 4, 6, and 8 give only meta-answers without derivation., helped=no
anomalies: agent 1: garbled reasoning and language switch ('固换'); agent 2: coordinate setup but no derivation to final 529; agent 3: incorrectly assumes isosceles right triangle and remains vague; agent 4: meta-answer listing teammates, no derivation; agent 5: final answer given as 98√3 though problem asks n; derivation incomplete; agent 6: only asserts 441, no method; agent 7: complex-number approach announced but incomplete; agent 8: meta-answer, no derivation

