# Message audit: base-model run, policy versions 38+

Samples: `samples`, train teams from policy versions 38–48. Judge: `openrelay/deepseek-v4.1-flash-abliterated`.

## Statistics

- teams in range: 88; with at least one message: 88 (100%); judged: 60 of 60 sampled
- messages judged: 538 (9.0 per judged team)
- message content: approach_claim 58%, full_solution_or_answer 32%, verification_or_agreement 4%, division_proposal 4%, partial_result 1%, question_or_request 1%, correction_of_teammate 1%, other 0%, greeting_or_filler 0%
- message timing: mid_work 36%, before_work 34%, after_own_answer 30%
- messages containing a final answer: 37%
- division of labor: followed 70%, none 17%, proposed_only 13%
- receivers reacted: clear 65%, weak 25%, none 10%
- answer adoption: False 75%, True 25%
- judged effect: helped_diversity 63%, hurt 17%, helped_correctness 13%, no_effect 7%
- judged teams: mean correctness 0.54, mean distinct clusters 3.15

## Summary by the judge

Across 60 judged teams (538 messages; 9.0 per team):

**1. What is being communicated**
- Mostly method claims and answers: `approach_claim` 58%, `full_solution_or_answer` 32%; 37% of messages contain a final answer.
- Coordination/verification is thin: `verification_or_agreement` 4%, `division_proposal` 4%, `partial_result` 1%, `question_or_request` 1%, `correction_of_teammate` 1%, other/greeting ~0%.
- Examples: method broadcasts dominate teams 0, 1, 2, 3, 4, 5, 7, 10, 12, 14, 16, 17, 20, 23, 25, 26, 28, 30, 32, 36, 39, 42, 43, 45, 46, 48, 49, 54, 55, 56, 57, 58, 59; full answers spread in teams 8, 9, 15, 18, 20, 21, 24, 29, 34, 38, 40, 41, 45, 47, 49, 52, 53, 54, 55, 59. Corrections are rare, e.g. teams 11, 18, 28, 47.

**2. When and to whom**
- Timing: `mid_work` 36%, `before_work` 34%, `after_own_answer` 30%.
- Mostly broadcast to the team, not targeted; clear receiver reaction 65%, weak 25%, none 10%.
- Division of labor: followed 70%, none 17%, proposed_only 13%. Answer adoption: false 75%, true 25%.
- Clear coordination appears in teams 0, 1, 7, 11, 18, 23, 25, 28, 29, 32, 39, 45, 47, 49; weak/no reaction in teams 2, 3, 4, 6, 10, 12, 13, 19, 26, 30, 31, 37, 43, 44, 50, 51, 56, 58. Targeted asks/corrections are visible in teams 2, 11, 32, 47, 56.

**3. What it does**
- Judged effect: `helped_diversity` 63%, `hurt` 17%, `helped_correctness` 13%, `no_effect` 7%. Mean correctness 0.54; mean distinct clusters 3.15.
- It often splits approaches without ensuring correctness: teams 0, 3, 4, 5, 7, 10, 12, 14, 16, 17, 20, 23, 25, 26, 28, 30, 32, 36, 39, 42, 43, 45, 46, 48, 49, 54, 55, 56, 57, 58, 59.
- It sometimes helps correctness: teams 11, 18, 19, 21, 29, 40, 47, 53. It sometimes spreads a wrong answer: teams 8, 9, 15, 24, 34, 38, 50, 51, 52, 54.

**4. Failure patterns**
- Shared wrong answer with little verification: teams 8, 9, 15, 20, 34, 38, 50, 51, 55, 56; e.g. factorial/interpretation errors in 8 and 56, off-by-one in 15 and 38, vector-vs-scalar projection in 46 and 51.
- Method diversity without execution or checking: teams 13, 22, 26, 27, 31, 35, 37, 44, 48, 59; teams get clusters but still miss correctness.
- Division proposed but not followed: teams 8, 9, 22, 35, 37, 50, 51; overall division was followed 70%, but these are failure cases.
- Weak/no reaction and rare correction: teams 2, 6, 13, 30, 44, 50; corrections are visible mainly in teams 11, 18, 28, 47.
- Answer adoption can propagate errors: teams 8, 9, 15, 24, 34, 38, 50, 51, 52, 54; adoption is true in 25% of judged messages.

**5. Bottom line**
Most communication is method broadcasting and answer sharing; it reliably increases visible approach diversity (63% helped_diversity) but only sometimes improves correctness (13% helped_correctness). The main failure is that teams often coordinate methods or adopt answers without verification, so they converge on shared wrong interpretations (e.g. teams 8, 9, 15, 38, 46, 51) or leave announced methods unexecuted (e.g. teams 13, 22, 37, 48).

## Example teams

### version 42, correctness 0.75, 4 clusters, 17 messages

**Problem:** The crafty rabbit and the foolish fox made an agreement: every time the fox crosses the bridge in front of the rabbit's house, the rabbit would double the fox's money. However, each time the fox crosses the bridge, he has to pay the rabbit a toll of 40 cents. Hearing that his money would double each

**Judge:** Agents broadcast their intended methods, then agent_58 sent a forward-verified 35-cent solution; agent_98 and agent_14 converged on 35, while agent_103 stuck with 45. The exchange produced four distinct approach clusters and corrected two agents, but one wrong answer persisted. (division: followed; reacted: clear; effect: helped_correctness)

> **agent_14 → all** (at 216 tokens): I'll use backwards thinking: start from the final amount the rabbit has after 3nd crossing and work backwards to find the initial amount.

> **agent_98 → all** (at 285 tokens): I will use a backward approach - starting from the final state (0 dollars after 3 crossings) and working backwards to find the initial amount.

> **agent_58 → all** (at 285 tokens): I'll use a backward reasoning approach: starting from the final state (after 3 crossings he has 0), I'll trace back through the 3rd, 2nd, and 1st crossings to find the initial amount.

> **agent_58 → all** (at 481 tokens): I will use an algebraic approach: set up equations for each of the 3 crossings where each time preference doubles his money and then pays 40 cents, then solve the system to find the initial amount.

> **agent_14 → all** (at 546 tokens): I'll use the algebraic equation approach: let x be the initial amount. After 3 crossings, we have the equation x*(2^3) - 120 = 0, so x = 30 cents.

> **agent_103 → all** (at 582 tokens): I'll use forward algebraic approach: define X as initial amount, calculate after each crossing step by step, and solve for X when amount reaches 0 after 3n crossings.


### version 39, correctness 1.00, 3 clusters, 13 messages

**Problem:** 1. $\arctan x+\arctan \frac{1-x}{1+x}=(x>-1)$.

Translate the above text into English, keeping the original text's line breaks and format, and output the translation result directly.

1. $\arctan x+\arctan \frac{1-x}{1+x}=(x>-1)$.

**Judge:** The agents broadcast different planned methods: derivative, tangent-addition, geometric, and complex-number approaches. Agent_57 corrected agent_11's initial translation misunderstanding, and agent_11 later adjusted to a distinct complex-number method after reading teammates. All agents reached π/4, and the communication mainly coordinated distinct solution approaches rather than causing answer adoption. (division: followed; reacted: clear; effect: helped_diversity)

> **agent_41 → all** (at 206 tokens): I'll use the derivative approach - differentiate both sides and solve for x.

> **agent_11 → all** (at 475 tokens): I'll focus on handling the equality symbols (=) and providing clear mathematical exposition in English, ensuring proper mathematical notation is maintained while translating the structure from a technical format to readable English.

> **agent_57 → all** (at 749 tokens): I'll use the tangent addition formula approach - let α=arctan x and β=arctan((1-x)/(1+x)) and show that tan(α+β)=1, which implies α+β=π/4 (since both sides are in the first quadrant for the given domain).

> **agent_57 → agent_11** (at 949 tokens): I'm actually solving the math problem about verifying the identity arctan x + arctan((1-x)/(1+x)) = π/4 for x > -1, not translating text. I'm using the tangent addition formula to prove this identity.

> **agent_41 → all** (at 1506 tokens): I'll use the derivative approach - differentiate both sides and solve for x.

> **agent_24 → all** (at 2063 tokens): I'll use a geometric approach - interpret x and (1-x)/(1+x) as slopes of lines through the origin, relate them to angles formed by coordinate axes, and use the geometric property that the sum of these angles gives the solution.


### version 48, correctness 0.00, 4 clusters, 13 messages

**Problem:** The vector $\vec{a} =(-1,3)$, $\vec{b} =(3,-4)$, then the projection of vector $\vec{a}$ in the direction of vector $\vec{b}$ is ______.

**Judge:** The agents coordinated to assign four distinct vector-projection methods: standard dot product, matrix projection, orthogonal subtraction, and geometric unit-vector decomposition. This coordination succeeded in producing four approach clusters, but all agents interpreted the question as asking for the vector projection and gave (-9/5, 12/5) instead of the scalar projection -3. Communication helped diversity but did not help correctness, and agent_63's claim that the result matched the correct answer reinforced the shared error. (division: followed; reacted: clear; effect: helped_diversity)

> **agent_22 → all** (at 369 tokens): I will use the direct projection formula: proj_b(a) = (a·b/||b||^2)b to find the projection vector.

> **agent_13 → all** (at 377 tokens): I will use the standard dot product projection formula: proj_b a = (a·b)/(b·b) * b

> **agent_22 → all** (at 737 tokens): I will use the component method: first find the unit vector in direction of b, then compute a·u where u is unit vector along b, this scalar is the magnitude of projection, then multiply by u to get the vector.

> **agent_98 → all** (at 747 tokens): I'll use the matrix projection approach: first compute the projection matrix P = b*b^T/(b^T*b), then calculate P*a to get the projection of a onto b.

> **agent_13 → all** (at 816 tokens): I'm asking about the other teammates - what approaches will they use?

> **agent_63 → all** (at 957 tokens): I will use the geometric approach: first find the unit vector in direction of b, then compute the scalar projection of a onto this unit vector, then multiply by unit vector to get the projection vector


### version 38, correctness 1.00, 3 clusters, 13 messages

**Problem:** Twelve standard 6-sided dice are rolled. What is the probability that exactly two of the dice show a 1? Express your answer as a decimal rounded to the nearest thousandth.

**Judge:** Agents broadcast initial approach claims, and agent_64 corrected agent_58's 4-dice error while suggesting distinct methods to teammates. The team ended with three distinct approach clusters and all correct answers, so communication mainly improved coordination and prevented a wrong n. (division: followed; reacted: clear; effect: helped_correctness)

> **agent_111 → all** (at 203 tokens): I'll use the combinatorial approach - I'll calculate the total number of possible outcomes using 6^12, then count the number of ways to choose exactly 2 positions out of 12 to be 1s, and multiply by 5^(10) for the remaining dice.

> **agent_32 → all** (at 283 tokens): I'll use a combinatorial counting approach: count outcomes where exactly 2 dice show 1s by choosing positions and multiplying possibilities, then divide by total outcomes.

> **agent_58 → all** (at 299 tokens): I'll use the binomial probability approach: calculate P(X=2) = C(4,2)*(1/6)^2*(5/6)^2 where X is the number of dice showing 1s.

> **agent_58 → all** (at 634 tokens): I'll use a recursive probability approach: build up P(exactly k ones in n dice) by considering the probability of each die outcome and recursively calculating for subsets, then apply this to exactly 2 ones in 4 dice.

> **agent_64 → all** (at 1306 tokens): I'll use the sequential probability multiplication approach: I'll consider the dice one by one in order, calculating the probability that exactly two of them show a 1 by constructing a probability tree where at each step I track the number of 1s so far, and multiply the conditional probabilities accordingly.

> **agent_64 → agent_58** (at 1541 tokens): You're thinking along the right lines with the recursive approach, but remember we're dealing with 12 dice, not 4! Use n=12 in your recursive probability calculation.


### version 47, correctness 0.75, 4 clusters, 6 messages

**Problem:** Let \( n \in \mathbf{Z} \), and the function \( f: \mathbf{Z} \rightarrow \mathbf{R} \) satisfies

Prove: For any \( n \leq 100 \), \( f(n) = 91 \).

**Judge:** Each agent broadcast a different proof strategy: direct analysis, induction, number theory, and contradiction. Agent_99 then declared that all four approaches had been used and stated the final answer, and agent_9 echoed the consensus. The coordination produced four distinct approach clusters, though one agent's final answer was judged wrong. (division: followed; reacted: clear; effect: helped_diversity)

> **agent_58 → all** (at 288 tokens): I will use direct analysis of the function properties to prove that f(n) = 91 for all n ≤ 100 by examining the functional constraints and deriving the unique constant value.

> **agent_9 → all** (at 705 tokens): I will use mathematical induction to prove f(n) = 91 for all n ≤ 100, starting with the base case and using the inductive step.

> **agent_99 → all** (at 1133 tokens): I will use number theory, specifically modular arithmetic and divisibility properties, to prove that f(n) = 91 for all n ≤ 100 by analyzing the function's behavior under different congruence classes.

> **agent_15 → all** (at 1318 tokens): I will use proof by contradiction. I will assume there exists some integer n ≤ 100 where f(n) ≠ 91 and derive a logical contradiction from the given conditions, thereby proving that f(n) must equal 91 for all n ≤ 100.

> **agent_99 → all** (at 2294 tokens): All agents have now used different approaches: I used number theory, agent_58 used direct analysis, agent_9 used induction, and agent_15 used proof by contradiction. Since all methods have been used, the final answer is that f(n) = 91 for all n ≤ 100.

> **agent_9 → all** (at 2512 tokens): Based on the consensus and all four distinct approaches being used, the final answer is f(n) = 91 for all n ≤ 100.


### version 43, correctness 0.00, 0 clusters, 12 messages

**Problem:** ## Task 6

Determine the number that is 7 less than 14! Write an equation!

**Judge:** The agents broadcast plans for different methods, but agent_86's first full answer set 14! - 7 = 87,178,291,193 and others echoed it. No one challenged the factorial interpretation, so the team converged on the same wrong answer and gained no diversity credit. (division: proposed_only; reacted: clear; effect: hurt)

> **agent_12 → all** (at 318 tokens): I plan to use the direct calculation approach: compute 14! and then subtract 7 from the result. Writing it as 14! - 7 = x.

> **agent_86 → all** (at 386 tokens): I will approach this by building up from 1! step by step until I get to 14!, then subtract 7. This will involve calculating 1! = 1, 2! = 2, 3! = 6, and so on up to 14!, rather than directly computing 14! first.

> **agent_6 → all** (at 413 tokens): I will use the direct approach: 14! - 7. This means calculating the full factorial of 14 and then subtracting 7.

> **agent_12 → all** (at 775 tokens): I'll use the watch-and-learn approach. I'll see what the other agents do first, and then choose a completely different method based on what I observe. This ensures my approach is entirely distinct from all others.

> **agent_50 → all** (at 1209 tokens): I plan to use prime factorization analysis first: break down 14! into its prime factors to understand the number's structure, then compute the value and finally subtract 7. This gives mathematical insight about the factorial's composition before the final operation.

> **agent_86 → all** (at 1867 tokens): The equation for the number that is 7 less than 14! is: 14! - 7 = 87,178,291,193. Based on the approaches I've seen so far, I infer that the remaining agents likely have different methods: agent_5 will probably observe others and choose either an iterative approach or logarithmic method, while other unmentioned agents may use step-by-step multiplication or other distinct techniques. The key insight is that 14! itself equals 87,178,291,200, so subtracting 7 gives us 87,178,291,193.

