# Pair 129

## Problem

How many noncongruent triangles are there with one side of length 20, one side of length 17, and one \(60^\circ\) angle?

## Solution 1

Okay, working out that math problem: "How many noncongruent triangles can we have with one side of length 20, one side of length 17, and one 60-degree angle?" 

We need to figure out all the possible distinct triangles given these pieces of info. The tricky part is which sides and which angles are given. There are essentially three cases: 

1. The 60-degree angle is between the 20 and 17 sides.
2. The 60-degree angle is opposite the 17 side.
3. The 60-degree angle is opposite the 20 side.

Let's look at the first: the 60-degree angle is between 20 and 17. This is easily calculated using the Law of Cosines. The third side would be sqrt(20^2 + 17^2 - 2*20*17*cos(60)). Cos(60) is 0.5. So we get sqrt(20^2 + 17^2 - 20*17). That's a valid real number, so this gives exactly one triangle.

Second case: 60-degree angle opposite the 17 side. Then side 20 is opposite the 60-degree angle, and side b (unknown) opposite the other angle. Using the Law of Sines: sin(60)/17 = sin(angle opposite 20)/20. 60 degrees, which is pi/3 radians, so sin(pi/3) is sqrt(3)/2. So sin(angle opposite 20) = (20/17)*(sqrt(3)/2) = (10*sqrt(3))/17. Since this is less than 1, there's a solution. The inverse sine of this value will give two possible angles: one acute and one obtuse. That means two distinct triangles in this case.

Third case: 60-degree angle opposite the 20 side. Then side 17 is opposite the unknown angle, let's call it angle B. Using Law of Sines: sin(60)/20 = sin(B)/17. So sin(B) = (17/20)*sin(60). Sin(60) is sqrt(3)/2, so sin(B) = (17*sqrt(3))/40. That's approximately 0.737, which is less than 1. Thus this also results in two possibilities: an acute and an obtuse angle for angle B. That yields two distinct triangles.

Now wait—let's double check these cases because the numbers are small enough that maybe there's something we're missing. 

In the first case, since the angle is between two known sides, the triangle is uniquely determined. Second case: since the side opposite the given angle (17) is not the longest possible side, we can get both acute and obtuse solutions. Third case: side 20 opposite 60 degrees is longer than 17, but since sin(B) is still less than 1, we get two solutions. So that gives total of 1 + 2 + 2 = 5 possibilities? But let's verify those trig values more carefully.

Second case, angle oppositeDeveloping the second approach thoroughly: 

For second case (angle 60 opposite side 17), the side opposite angle 60 degrees is 20. Then angle opposite side 17 has sine equal to (17/20)*sin(60). Since sin(60) is sqrt(3)/2, that's (17*sqrt(3))/40 ≈ 0.737. This is indeed less than 1, so there are two possibilities: one acute angle ≈48.5 degrees, and one obtuse angle ≈131.5 degrees. Yes, so two solutions here.

In the third case, angle 60 degrees is opposite side 20. Then side 17 is opposite an unknown angle B: sin(B) = (17/20)*sin(60) ≈ 0.737. This is still less than 1, so again two solutions: acute B ≈48.5 degrees and obtuse B ≈131.5 degrees. 

How could there be any confusion? One thing to check is if the second or third cases actually violate the triangle inequality or something. For example, in the second case, if we have the angle 60 degrees opposite side 20, side 17 opposite angle B. The actual computation of the sides should satisfy triangle inequality. But since we're using Law of Sines, and angle 60 degrees is fixed, as long as the sine value is less than 1, the triangles are valid. And in both those cases, since the computed angle B in second case (opposite 17) is less than the angle opposite side 20 (which is 60 degrees if not already known), we can verify consistency. 

Wait, but actually, looking back at the problem: "How many noncongruent triangles are there" with sides 20, 17, and a 60-degree angle. So the choices of sides adjacent to the angle or opposite one are the ones that matter. Permutations of which sides are where. Yes, the three distinct cases are exactly those. So 1 + 2 + 2 = 5. 

So the final answer is \boxed{5}.

## Solution 2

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
