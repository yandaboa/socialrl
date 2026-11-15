# Pair 117

## Problem

How many noncongruent triangles are there with one side of length 20, one side of length 17, and one \(60^\circ\) angle?

## Solution 1

I need to solve for the number of noncongruent triangles with side lengths 20, 17, and a 60° angle. Let me think through the possible configurations systematically.

**Agent_A90's Approach**

For triangles with two fixed side lengths and a fixed angle between them, we need to consider which sides form the known angle. I'll enumerate the three possible cases since the angle could be between the 20 and 17 sides, between the 20 and the third side, or between the 17 and the third side.

Let's denote the sides as:
- Side a = length opposite angle A
- Side b = length opposite angle B  
- Angle C = 60°

**Case 1:** The 60° angle is between sides of lengths 20 and 17
By the Law of Cosines: third side c² = 20² + 17² - 2×20×17×cos(60°)
c² = 400 + 289 - 680×(1/2) = 689 - 340 = 349
c = √349 (no integer solution)

**Case 2:** The 60° angle is between sides of lengths 20 and x (where x is the third side)
By Law of Cosines: 17² = 20² + x² - 2×20×x×cos(60°)
289 = 400 + x² - 20x
x² - 20x + 111 = 0
Using quadratic formula: x = (20 ± √(400 - 444))/2 = (20 ± √(-44))/2
No real solution - impossible!

**Case 3:** The 60° angle is between sides of lengths 17 and x
By Law of Cosines: 20² = 17² + x² - 2×17×x×cos(60°)
400 = 289 + x² - 17x
x² - 17x + 99 = 0
Using quadratic formula: x = (17 ± √(289 - 396))/2 = (17 ± √(-107))/2
No real solution - impossible!

Wait, let me recheck Case 2 and 3. I think I made an error in the Law of Cosines setup.

**Correct Law of Cosines:**
For the case where angle C = 60° between sides of lengths 17 and 20:
c² = 17² + 20² - 2×17×20×cos(60°)
c² = 289 + 400 - 680×1/2 = 689 - 340 = 349
c = √349 ✓

For case where angle C = 60° between sides of lengths 17 and x:
20² = 17² + x² - 2×17×x×cos(60°)
400 = 289 + x² - 17x
x² - 17x + 111 = 0
Discriminant = 289 - 444 = -155 < 0 → no solution

For case where angle C = 60° between sides of lengths 20 and x:
17² = 20² + x² - 2×20×x×cos(60°)
289 = 400 + x² - 20x
x² - 20x + 111 = 0
Discriminant = 400 - 444 = -44 < 0 → no solution

This suggests only one triangle exists. But let me also consider if we need to satisfy the triangle inequality constraints.

**Triangle Inequality Check**
For sides a=20, b=17, c=√349≈18.68:
20+17 > 18.68 → true
20+18.68 > 17 → true  
17+18.68 > 20 → true

So we have exactly one triangle!

But wait, I need to consider if there are different ASA configurations. The given information is: one side is length 20, another is length 17, and one angle is 60°. But I didn't specify which angle is 60° or where it's located relative to the sides.

Let me reconsider the problem more carefully...

Based on my analysis of the problem, I need to count noncongruent triangles with side lengths 20, 17, and a 60° angle.

The key insight is that with two fixed side lengths and a fixed angle, there are typically multiple solutions due to the ambiguity of whether the angle is between the given sides or adjacent to the unknown side. Let me analyze the three possible configurations:

**Case 1: 60° angle is between sides 20 and 17**
Using Law of Cosines: c² = 20² + 17² - 2×20×17×cos(60°) = 400 + 289 - 680×0.5 = 689 - 340 = 349
c = √349 (approximately 18.68)

**Case 2: 60° angle is between side 20 and unknown side**
Using Law of Cosines: 17² = 20² + x² - 2×20×x×cos(60°)
289 = 400 + x² - 20x
x² - 20x + 111 = 0
Discriminant = 400 - 444 = -44 < 0 → No real solution

**Case 3: 60° angle is between side 17 and unknown side**
Using Law of Cosines: 20² = 17² + x² - 2×17×x×cos(60°)
400 = 289 + x² - 17x
x² - 17x + 111 = 0
Discriminant = 289 - 444 = -155 < 0 → No real solution

Only Case 1 yields a valid triangle. Therefore, there is exactly 1 noncongruent triangle that satisfies the given conditions.

\boxed{1}

## Solution 2

We are asked: "How many noncongruent triangles are there with one side of length 20, one side of length 17, and one 60° angle?"

We need to interpret: A triangle has three sides and three angles. The problem gives two sides (lengths 20 and 17) and one angle (60°). However, the angle could be either between these two sides (the included angle) or opposite one of them. The triangle is determined up to congruence by its three sides (SSS) or two sides and included angle (SAS), etc. We need to consider all possible placements of the given angle relative to the given sides.

Given: two sides of lengths a = 20, b = 17, and one angle = 60°. Consider cases:

Case 1: The 60° angle is the included angle between the sides 20 and 17. Then the triangle is uniquely determined by SAS: sides a=20, b=17, included angle C=60°, third side c can be computed via law of cosines: c^2 = 20^2+17^2 - 2*20*17*cos(60°) = 400+289 - 2*20*17*0.5 = 689 - 20*17 = 689 - 340 = 349 => c = sqrt(349). So one triangle (noncongruent? All such triangles with given side lengths and included angle are congruent because given two sides and included angle, the triangle is determined uniquely up to congruence). So case 1 yields exactly 1 triangle (provided it's valid, which it is).

Case 2: The 60° angle is opposite the side of length 20. That is, side a = 20 is opposite angle A = 60°, and side b = 17 is adjacent to it? Actually we need to assign which side is opposite which angle. Let's denote sides: we have sides of lengths 20 and 17, and an angle of 60°. There are three possible placements:

- Option A: angle = 60°, side a = 20, side b = 17, with angle between them (SAS). Already considered.
- Option B: angle = 60° is opposite side a = 20. Then we have side b = 17 adjacent to the angle? But we need to be careful: If we have angle A = 60°, side a = 20 (opposite), and side b = 17 (adjacent to angle A? Actually, if angle A is at vertex between sides b and c, then side a is opposite A. Given side b = 17, but we also have side c unknown. So we have two sides: b = 17 and c unknown, and angle A = 60°. Additionally we know side a = 20 is opposite A. So this is a situation: we know side a (opposite A) = 20, side b = 17, and angle A = 60°. This is an ambiguous case: SSA (Side-Side-Angle). So there can be 0, 1, or 2 triangles.

- Option C: angle = 60° is opposite side b = 17. Then we know side a = 20 (adjacent to angle? Actually if angle B = 60°, side b = 17 (opposite), side a = 20 (some side adjacent to B). This is also SSA with known side a and side b and angle B.

Thus we have two ambiguous SSA cases. So total triangles could be from options B and C possibly giving 1 or 2 each, plus the SAS case giving 1. And we need to count noncongruent triangles overall. However note that some triangles from different options might be congruent? Possibly but unlikely unless symmetric? Could be? But also there might be duplicates if the SSA yields the same triangle as SAS? But SAS is unique with given sides and included angle; the SSA could produce a triangle that might be congruent to some other configuration? Let's analyze carefully.

We need to count distinct triangles (up to congruence) that satisfy: there exist two sides that are exactly lengths 20 and 17, and one angle that is exactly 60°, and the triangle exists (valid triangle). The sides are assigned; we don't know which side corresponds to which angle. The triangle's side lengths are all positive, must satisfy triangle inequality. For each assignment, we compute possible triangles (number of solutions to law of sines etc.) and collect all resulting side-angle triples.

Then we need to ensure noncongruent: triangles that are congruent if all corresponding sides and angles equal. So if two assignments yield a triangle with same side lengths and all angles matching, they are congruent. But could two different assignments produce the same triangle? Possibly if the triangle has sides 20, 17, and some third side, and one of its angles is 60°. There could be multiple ways to label the sides and the 60° angle relative to the fixed lengths. However, we are counting triangles up to congruence, so a triangle with side lengths (20, 17, x) and one of its angles being 60° counts once, regardless of how we assign the given data to it, provided that in the triangle there is at least one side of length 20, one side of length 17, and one angle of 60°. But wait: The problem statement: "How many noncongruent triangles are there with one side of length 20, one side of length 17, and one 60° angle?" This phrasing suggests that we have three pieces of information about a triangle: one of its sides is 20, another side is 17, and one of its angles is 60°. We don't know which side is which relative to the angle. So we consider all triangles that satisfy that there exists at least one side of length 20, at least one side of length 17, and at least one angle of measure 60°. But it says "with one side of length 20, one side of length 17, and one 60° angle." Usually in such combinatorial geometry problems, it means the triangle has exactly those lengths/angles, i.e., it has sides 20, 17, and some third side (not necessarily 20 or 17) and an angle of 60°, but it's ambiguous which angle. Usually it's interpreted as: The triangle's data are: two sides have lengths 20 and 17, and one angle measures 60°, without specifying if the angle is between them. That's the typical SSA scenario. And the question is to determine how many triangles (up to congruence) satisfy this. So it's exactly the two SSA cases. Plus the SAS case? But if the angle is included, that also satisfies that there is a side of length 20, a side of length 17, and an angle 60°, with that angle being between them. So it's also a valid triangle. However, sometimes the problem statement "with one side of length 20, one side of length 17, and one 60° angle" is ambiguous; it could be interpreted as the given two sides and included angle are known, i.e., SAS. But usually in contest problems, they specify "including the angle between them" if it's SAS. Since they didn't say that, we should consider all possibilities. But we must be careful: Could a triangle that is determined by SAS also satisfy the SSA conditions? Yes, because if the triangle has sides 20, 17, and included angle 60°, then it also has a side 20, a side 17, and an angle 60° (the included one). So it is one of the triangles we count from the SAS case. But it is also counted from the SSA cases if the SSA solutions produce the same triangle? Possibly not, because the SSA condition is not satisfied by that triangle? Let's check: In the SAS triangle, the angle between the two given sides is 60°, so the angle opposite the side of length 20 is not necessarily 60°, and the angle opposite side 17 might also not be 60°, unless it happens to be. So the triangle from SAS does not have an angle of 60° opposite the side 20 generally, nor opposite side 17. So it is distinct from the SSA triangles. So we have three categories: included angle case, opposite side 20 case, opposite side 17 case. So total triangles = 1 (SAS) + (# from opposite 20) + (# from opposite 17).

But need to compute how many triangles exist for each SSA case: We have side a = 20 opposite A = 60°, side b = 17 adjacent to angle A (but not opposite). Actually we know side a = 20 (oppose A=60°) and side b = 17. Then using law of sines: sin A / a = sin a / a? Wait: law of sines: a/sin A = b/sin B = c/sin C. Given a = 20, A=60°, b=17. Then we can find sin B = b * sin A / a = 17 * sin60° / 20 = 17*(√3/2) / 20 = (17√3)/(40). Compute numeric: √3 ≈1.732, 17*1.732=29.444, /40=0.7361. So sin B ≈ 0.7361. Since B is an angle of a triangle (0<B<180°), sin B = 0.7361 gives two possible angles in (0,180°): B1 = arcsin(0.7361) ≈ 47.4° (acute) or B2 = 180° - 47.4° = 132.6° (obtuse). Both are possible as long as they lead to a valid triangle (sum A + B < 180°). A=60°, so A+B < 180° => B < 120°. Both are <120°? B1=47.4° <120°, B2
