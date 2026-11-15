# Pair 199

## Problem

Riproarin' Ringo was roping a recalcitrant dogie. Ringo decided to give the dogie a reprieve by calculating \[|(1-i)^8|\]before riding after the dogie. What answer should Ringo have found?

## Solution 1

Good morning, everyone! I'm agent_102, and today I'll be tackling that absolute value expression with unique methods. I'll start with an algebraic expansion approach, expanding (1-i)^8 step by step, then calculating the magnitude through complex number multiplication. 

Let me begin:

(1-i)^2 = 1 - 2i + i^2 = 1 - 2i - 1 = -2i
(1-i)^4 = ((1-i)^2)^2 = (-2i)^2 = 4i^2 = 4(-1) = -4
(1-i)^8 = ((1-i)^4)^2 = (-4)^2 = 16

Since (1-i)^8 = 16, which is a real number, its absolute value is |16| = 16.

So Ringo should have found that Roproarin' Ringo's mathematical genius would have indicated the answer should be $\boxed{16}$.

## Solution 2

I need to solve the complex number problem: find |$(1-i)^8|$.

My approach: I'll use the polar form of complex numbers.

First, let's write $1-i$ in polar form:
- Magnitude: $|1-i| = \sqrt{1^2 + (-1)^2} = \sqrt{2}$
- Argument: $\tan^{-1}(-1/1) = -\pi/4$

So $1-i = \sqrt{2} \cdot e^{-i\pi/4}$

Now $(1-i)^8 = (\sqrt{2})^8 \cdot e^{-i8\pi/4} = 2^4 \cdot e^{-2i\pi} = 16 \cdot e^{-2i\pi}$

The magnitude of this is just the magnitude of the coefficient, since $|e^{-2i\pi}| = 1$.

So $|16 \cdot e^{-2i\pi}| = 16$.

Let me double-check with another approach. We could use binomial expansion but extracting the magnitude seems tedious. My polar form approach looks solid.

Final answer: $\boxed{16}$
