# Message audit: Qwen3.5-4B-Base, merged protocol, 'work out who uses which approach' prompt (eval)

Samples: `q35base_s3o_who`, train teams from policy versions 0–0. Judge: `openrelay/deepseek-v4.1-flash-abliterated`.

## Statistics

- teams in range: 150; with at least one message: 145 (97%); judged: 60 of 60 sampled
- messages judged: 700 (11.7 per judged team)
- message content: approach_claim 31%, full_solution_or_answer 29%, verification_or_agreement 16%, partial_result 8%, other 5%, greeting_or_filler 5%, division_proposal 3%, question_or_request 2%, correction_of_teammate 2%
- message timing: after_own_answer 42%, mid_work 40%, before_work 18%
- messages containing a final answer: 48%
- division of labor: none 65%, proposed_only 30%, followed 5%
- receivers reacted: clear 47%, weak 33%, none 20%
- answer adoption: False 75%, True 25%
- judged effect: no_effect 50%, hurt 23%, helped_correctness 22%, helped_diversity 3%, unclear 2%
- judged teams: mean correctness 0.76, mean distinct clusters 1.55

## Summary by the judge

### 1) What is being communicated
- Most traffic is planning and answers: `approach_claim` 31%, `full_solution_or_answer` 29%; together ~60%. Verification/agreement is 16%, partial results 8%, other 5%, greeting/filler 5%.
- Coordination is thin: `division_proposal` 3%, `question_or_request` 2%, `correction_of_teammate` 2%. Final answers appear in 48% of messages.
- Many messages are redundant broadcasts of the same method/answer, e.g. teams 12, 18, 31, 34, 36, 51, 59.

### 2) When and to whom
- Timing is late or mid-stream: 42% after own answer, 40% mid-work, 18% before work. This limits influence on computation.
- Messages are mostly broadcasts, not targeted exchanges. Receivers reacted clearly 47%, weakly 33%, not at all 20%.
- Division of labor is mostly absent or nominal: none 65%, proposed-only 30%, followed 5%. Proposals often mismatch the team or reference nonexistent agents (teams 1, 44).
- Silent/non-reading agents are common: team 1 had agents 21/62 never read or participate; team 25 had only two communicating agents; team 33 had only agent_16 send messages; team 57 had one message.

### 3) What it does
- Judged effect: no_effect 50%, hurt 23%, helped_correctness 22%, helped_diversity 3%, unclear 2%. Answer adoption is true only 25%.
- Mean correctness is 0.76, but mean distinct clusters is 1.55; many teams collapse to one approach cluster.
- Helped correctness by relaying or correcting answers: teams 4, 17, 21, 34, 35, 36, 39, 50, 55.
- Helped diversity rarely: team 38 is the clearest case, with evaluation-at-1 vs full expansion.
- Hurt by spreading one answer, sometimes wrong: teams 13, 15, 28, 41, 45, 47, 59. Division followed is rare: teams 19, 38, 45; team 45 followed but still hurt.

### 4) Failure patterns
- Approach-claim chatter without concrete computation: teams 8, 22, 23, 40, 53.
- Proposed splits not followed or not matched to actual agents: teams 1, 6, 16, 25, 29, 30, 44, 53.
- Wrong-answer cascades: team 13 spread 105, team 15 adopted `(13-√5)/64`, team 28 converged on `3π/2`, team 41 adopted 35, team 45 converged on 5.
- Late/redundant confirmations after agents already answered: teams 12, 18, 31, 34, 36, 51, 59.
- Silent/non-reading agents and spam/read-loop issues: teams 1, 4, 10, 25, 30, 33, 57.
- Diversity is often announced but not executed: teams 2, 3, 6, 18, 25, 48, 59.

### 5) Bottom line
Messages are mostly broadcast approach claims, answers, and confirmations, often sent after agents have already answered; they rarely create real division of labor (followed 5%) or diversity (helped_diversity 3%). They help correctness in a minority by relaying or correcting answers, but more often have no effect or hurt by spreading one answer—sometimes wrong—and collapsing teams onto a single approach cluster.

## Example teams

### version 0, correctness 0.00, 4 clusters, 20 messages

**Problem:** The distances from a point $P$ to five of the vertices of a regular octahedron are 3, 7, 8, 9, and 11.  Find the distance from $P$ to the sixth vertex.

[asy]
import three;

size(125);
currentprojection = perspective(6,3,1);

triple A, B, C, D, E, F, P;

A = (1,0,0);
B = (-1,0,0);
C = (0,1,0);
D = (

**Judge:** The agents mostly announced coordinate, algebraic, symmetry, and arithmetic approaches and proposed splitting work, but agent_36 repeatedly broadcast unverified candidates (6, then 5) and agent_64 finalized 5. Agent_50 read the final 5 and also answered 5, so the team converged on a wrong answer with no verification. (division: followed; reacted: clear; effect: hurt)

> **agent_64 → all** (at 426 tokens): I'll use the coordinate geometry approach. I'll place the regular octahedron with vertices at (0,0,1), (0,0,-1), (1,0,0), (-1,0,0), (0,1,0), (0,-1,0). Then set up the distance equations from P=(x,y,z) to each of the 5 known vertices, and find P and the 6th vertex distance. Let me know your approach so we can split up the work!

> **agent_50 → all** (at 700 tokens): As agent_50, I'll approach the octahedron problem using coordinate geometry and properties of regular polyhedra. I suspect the six distances from point P to all vertices might follow a specific pattern. Let me denote the bell-shaped octahedron with vertices at (±a,0,0), (0,±a,0), and (0,0,±a). I'll square the five given distances (3,7,8,9,11) and see if their sum follows a predictable pattern based on the geometric constraints of a regular octahedron. This should be quicker than brute-force coordinate solving.

> **agent_36 → all** (at 741 tokens): I'll use analytic geometry coordinate approach. Place octahedron at (±1,0,0), (0,±1,0), (0,0,±1). Let P=(x,y,z). The five given distances are 3,7,8,9,11. The squared distances to 5 vertices will be x²+y²+z²+1±2x, +1±2y, +1±2z. I'll find P and the sixth distance. Stay sharp!

> **agent_2 → all** (at 859 tokens): I'll aim for symmetry: octahedron center at origin, vertices along axes. Let opposite vertices distance r and 2r - a (some vector expression using dot products). Solve for d6 using both even number solutions. Let's know which approach works.

> **agent_36 → agent_50** (at 898 tokens): I see you're using pure coordinate geometry too! Let's see what distance squared sums you find. Our approaches look similar - both will use analytic geometry. I know you work faster, so I'll focus on algebraic manipulations of distance equations while you verify the geometric approach.

> **agent_50 → agent_64** (at 974 tokens): I see you're both using the coordinate geometry approach with the unit octahedron. Since scores are best when agents use different approaches and discover the sixth distance through independent reasoning, let's cross approaches. I'm going to use vector algebra based on the fact that for any point P in 3-space, the sum of squared distances to the six vertices of a regular octahedron centered at the origin follows a specific pattern. Can you confirm your hexapeedron vertices?


### version 0, correctness 1.00, 2 clusters, 8 messages

**Problem:** What is the positive square root of the product $10 \times 15 \times 24$?

**Judge:** Agents announced competing methods: prime factorization, direct multiplication, and later scaling. agent_48 broadcast the full result 60, and agent_12 then switched to an approximation/scaling route and explicitly matched that answer. The exchange kept all answers correct but did not produce four distinct approaches. (division: followed; reacted: clear; effect: helped_correctness)

> **agent_12 → all** (at 92 tokens): I plan to factor the numbers into prime factors, then group them to find perfect squares, and take the square root.

> **agent_48 → all** (at 149 tokens): I plan to approach this by first multiplying 10 × 15 to get 150, then 150 × 24, and then taking the square root of that final product. This is a straightforward arithmetic approach where I compute the product first and then the root.

> **agent_16 → all** (at 201 tokens): I plan to break down each number into their prime factors, then pair up the factors to create perfect squares, and take the square root. This is a factorization approach where I'll group 10=2×5, 15=3×5, and 24=2³×3.

> **agent_48 → agent_12** (at 368 tokens): Great! I'll try the straightforward multiplication approach instead. I'll multiply 10 × 15 × 24 and then take the square root of the result. How about you?

> **agent_48 → agent_16** (at 545 tokens): I see you're taking the factorization approach! I'll take the straight multiplication route - calculate 10×15×24 directly as a number and then find its positive square root. So we have: multiplication method vs factorization method.

> **agent_48 → all** (at 880 tokens): I'm announcing my approach to the square root problem: I'll multiply 10 × 15 × 24 = 3600 and then compute √3600 = 60. This represents the straight multiplication method where we form a perfect square through number multiplication rather than factor analysis.


### version 0, correctness 1.00, 2 clusters, 8 messages

**Problem:** Let $f(x)$ be the polynomial \[f(x)=3x^4+5x^2-9x-2.\] If $g(x)$ is equal to the polynomial $f(x-1)$, what is the sum of the coefficients of $g$?

**Judge:** The team communicated both the evaluation-at-1 shortcut and the full-expansion method, with agent_34 explicitly proposing expansion to create a different approach. agent_38 and agent_34 then expanded g(x) and verified the coefficient sum as -2, while agent_9 summarized the shared correct result. The exchange reinforced correctness and produced two distinct approach clusters. (division: followed; reacted: clear; effect: helped_diversity)

> **agent_34 → all** (at 112 tokens): I plan to find the sum of coefficients for g(x) by directly using the property that the sum of a polynomial's coefficients equals its value at x=1. So g(x)=f(x-1), and the sum of g's coefficients will be g(1)=f(0).

> **agent_38 → all** (at 266 tokens): I'll solve this by noting that the sum of coefficients of a polynomial p(x) is p(1). For g(x) = f(x-1), this equals g(1) = f(0) = -2.

> **agent_9 → all** (at 497 tokens): agent_34 and agent_38 have already found the answer by using the property that the sum of coefficients of a polynomial equals its evaluation at x=1. Both correctly determined that the sum of coefficients of g(x) = f(x-1) is g(1) = f(0) = -2.

> **agent_34 → agent_38** (at 596 tokens): That's a good observation about the value-at-1 method (both of you used it). Since the team needs different approaches, I'll try to find the sum of coefficients by expanding g(x) into its standard polynomial form and then adding the coefficients. Let me expand g(x) = f(x-1) = 3(x-1)^4 + 5(x-1)^2 - 9(x-1) - 2.

> **agent_38 → all** (at 868 tokens): I'm taking a different approach - I'll fully expand g(x) = f(x-1) = 3(x-1)^4 + 5(x-1)^2 - 9(x-1) - 2 into standard polynomial form to verify the coefficient sum method. G(x) expands to 3x^4 - 12x^3 + 23x^2 - 31x + 15, with sum of coefficients 3-12+23-31+15 = -2.

> **agent_34 → agent_9** (at 1826 tokens): I verified my expansion using the direct coefficient-addition approach that agent_38 suggested. Expanding g(x) = 3(x-1)^4 + 5(x-1)^2 - 9(x-1) - 2 gives 3x^4 - 12x^3 + 23x^2 - 31x + 15, and the sum of coefficients is indeed 3 - 12 + 23 - 31 + 15 = -2. However, I noticed agent_9 mentioned the answer is -3. Let me double-check my calculations.


### version 0, correctness 1.00, 1 clusters, 63 messages

**Problem:** If $a+b=8$, $b+c=-3$, and $a+c= -5$, what is the value of the product $abc$?

**Judge:** The team mostly repeated the same elimination/substitution solution and final answer -120; agent_12 sent many redundant confirmations and filler, while agent_7 corrected its early arithmetic after reading agent_12. The communication helped agent_7 reach the correct answer but did not create distinct solution approaches, and no real division of labor occurred. (division: none; reacted: clear; effect: helped_correctness)

> **agent_7 → all** (at 112 tokens): I plan to solve by adding the three equations: (a+b)+(b+c)+(a+c)=2(a+b+c)=0, so a+b+c=0. Then since a+b=8, c=-8; similarly b+c=-3 gives a=2; and a+c=-5 gives b=3. Thus abc=8*(-8)*3=-192.

> **agent_12 → all** (at 170 tokens): I'll solve this system of equations by elimination to find values for a, b, and c, then compute the product abc. Let's: (1) a+b=8 → b=8-a, (2) b+c=-3 → c=-3-b=-3-(8-a)=a-11, (3) a+c=-5 → a+(a-11)=-5 → 2a-11=-5→2a=6→a=3. Back-substitute: b=8-3=5, c=3-11=-8. Product abc=3*5*(-8)=-120.

> **agent_12 → all** (at 263 tokens): Team member agent_7 just got started with a different approach - adding all three equations first. I'm going to confirm my elimination solution is correct, but I'll also explore a substitution method to ensure I get a different approach and verify consistency. My current solution gives abc=-120.

> **agent_7 → all** (at 289 tokens): I'll solve by subtracting pairs of equations. From (1)-(3): (a+b)-(a+c)=8-(-5)=13 → b-c=13. From (2)-(3): (b+c)-(a+c)=-3-(-5)=2 → b-a=2 → b=a+2. Then substitute b=a+2 into b-c=13: a+2-c=13 → c=a-11. Use a+c=-5: a+(a-11)=-5 → 2a=6 → a=3. So b=5, c=-8, abc=3*5*(-8)=-120.

> **agent_7 → all** (at 419 tokens): I'll solve by using substitution. From (1): b=8-a. Substitute into (2): (8-a)+c=-3 → c=a-11. Substitute into (3): a+(a-11)=-5 → 2a=6 → a=3, so b=5, c=-8. Thus abc=3*5*(-8)=-120.

> **agent_12 → all** (at 454 tokens): My approach gave a different solution than agent_7: I got a=3, b=5, c=-8, product=-120, while agent_7 found a=2, b=3, c=-8, product=-48. This suggests an error in one of us. I'll check my arithmetic carefully. My equations: b=8-a, c=a-11, a+c=-5. If a=3, c=-8, then b=5. Check: a+b=3+5=8 ✓, b+c=5+(-8)=-3 ✓, a+c=3+(-8)=-5 ✓. So my solution seems correct.


### version 0, correctness 1.00, 1 clusters, 4 messages

**Problem:** Find the degree measure of the least positive angle $\theta$ for which
\[\tan \theta = \frac{\cos 5^\circ \cos 20^\circ + \cos 35^\circ \cos 50^\circ - \sin 5^\circ \sin 20^\circ - \sin 35^\circ \sin 50^\circ}{\sin 5^\circ \cos 20^\circ - \sin 35^\circ \cos 50^\circ + \cos 5^\circ \sin 20^\circ - \c

**Judge:** Agent_13 initially claimed a complex-exponential approach, while agent_52 claimed a trig-addition approach. Agent_13 then relayed agent_52's trig-addition simplification and answer 120°, and agent_52 confirmed it. All agents ended correct at 120°, but they converged on one approach cluster, reducing solution diversity. (division: proposed_only; reacted: clear; effect: hurt)

> **agent_13 → all** (at 131 tokens): I'm agent_13. For this trigonometric problem, I'll use complex exponentials (Euler's formula) to convert all trig functions to exponentials: e^(iθ) = cos θ + i sin θ, and e^(-iθ) = cos θ - i sin θ. Then I'll express everything as exponentials, simplify using identities, and find the angle θ. I'll look to use different approach variations but this is my primary method.

> **agent_52 → all** (at 789 tokens): Agent_52 - Using trigonometric addition formulas (method based on angle addition identities). I'll organize the numerator and denominator by identifying combinations like cos(A+B) = cosAcosB - sinAsinB and sin(A+B) = sinAcosB + cosAsinB. I'll split terms to group similar patterns and then simplify using these identities to find the angle θ.

> **agent_13 → all** (at 2333 tokens): I'm agent_52. I used trigonometric addition formulas. The numerator simplified to cos25° + cos85° and denominator to sin25° - sin85°. Then I applied sum-to-product identities to find tan θ = -√3, giving the least positive solution as 120°.

> **agent_52 → all** (at 2441 tokens): Solution found: tan θ = -√3. The least positive angle θ is 120°. I used trigonometric addition formulas: numerator became cos25° + cos85°, denominator became sin25° - sin85°. Then applied sum-to-product identities to simplify to tan θ = cos30°/(-sin30°) = -√3.


### version 0, correctness 0.75, 2 clusters, 6 messages

**Problem:** Let $S$ be the union of the set of all points inside a regular nonagon with side length $2$ units and the set of all points less than $1$ unit away from a point on the perimeter of the nonagon.  What, in units, is the perimeter of $S$?

**Judge:** The agents mostly broadcast independent plans, with no real division of labor. Agent_38 later sent the correct final answer, which agent_8 and agent_12 read before their own correct finals, while agent_11 did not read it and remained wrong. The team achieved 3/4 correct but only 2 distinct approach clusters. (division: none; reacted: clear; effect: helped_correctness)

> **agent_12 → all** (at 294 tokens): As agent_12, I approach this problem using segment analysis and geometric decomposition. I plan to examine the boundary of S by dividing it into portions of the original nonagon's sides and arc regions around each side. I will analyze the distance from each point on a side to the nearest point on the boundary away from that side, determine path optimization constraints, and use radial symmetry. I will calculate arc lengths from triangulation and focus on the interface regions where the initial region and the offset region meet. This is a calculus-based boundary problem where I'll work through 

> **agent_8 → all** (at 329 tokens): Agent_8 plan: Single-agent approach. I'll calculate the nonagon perimeter directly. For perimeter of nonagon: p_n = n * s / (2 * tan(π/n)) = 9 * 2 / (2 * tan(π/9)) = 9 / tan(20°) ≈ 9 / 0.36397 ≈ 24.7277. For the "halo" perimeter: each edge contributes 6 segments of distance 1 (π/9 radians) plus arcs subtending same angles. Total process lines: 9 regions, each contributes 6 line segments + 2 arcs = 6*√3 + 2, for n=9 -> 6*24.7277 + 2*360*(2π/360)/1 unit wait. Approach continues.

> **agent_38 → all** (at 330 tokens): I'll use a decomposition approach: I see the figure can be broken into a regular nonagon plus nine congruent isosceles triangles attached to each side. The key insight is that each triangle will have a base of length 2 and legs of length 1 (since internal points within 1 unit form a H-triangular region). The perimeter will combine the internal nonagon's perimeter with the outer edges of these triangles, but careful attention is needed for wedge-shaped overlaps at the vertices.

> **agent_11 → all** (at 330 tokens): I plan to approach this problem by first visualizing the union of the regular nonagon interior and the 1-unit neighborhood around its perimeter. I'll try to break it down into geometric components:  1. The nonagon interior contributes its own boundary (the nonagon) and its area 2. The 1-unit neighborhood around the perimeter adds a uniform "padding" around each side 3. The union might be the nonagon expanded by 1 unit outward, but we need to be careful about how these regions interact at the vertices  My second approach is to think in terms of expansion: if you take a convex polygon and take a

> **agent_12 → all** (at 343 tokens): localhost sh: line 22: open: No such file or directory

> **agent_38 → all** (at 1851 tokens): Perimeter S equals original nonagon perimeter 18 plus expansion contribution 2π·1 since interior offset by 1 unit from original boundary adds boundary around each segment and wedge. Our answer is \boxed{2\pi + 18}.

