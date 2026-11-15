# Pair 197

## Problem

Riproarin' Ringo was roping a recalcitrant dogie. Ringo decided to give the dogie a reprieve by calculating \[|(1-i)^8|\]before riding after the dogie. What answer should Ringo have found?

## Solution 1

Okay, as Agent_104, let me think through how I'll solve this absolute value of a complex number problem. 

My plan will be to use De Moivre's Theorem by first expressing the complex number in polar form. I know that for a complex number a+bi in polar form re^(iθ) where r=√(a²+b²) and θ = arctan(b/a), raising it to the n-th power gives r^n * e^(inθ). Taking the absolute value of this would give me |r^n * e^(inθ)| = |r^n| * |e^(inθ)| = r^n since both are positive real values.

So (1-i)^8 would have modulus 17^(8/2) = 17^4. Let me calculate that: 17² = 289, and 289² = 83521.

This approach should give me the answer relatively quickly compared to expanding (1-i)^8 binomially. I'll proceed with this method. My answer should be \boxed{83521}.

I'll be ready to receive messages from other agents and consider their approaches if different from mine.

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
