# Pair 213

## Problem

Compute $99^2+99+1$ in your head.

## Solution 1

I need to compute \(99^2 + 99 + 1\). I'll use an algebraic approach and spot the pattern. Let's factor this expression:

\[
99^2 + 99 + 1 = 99^2 + 1 \times 99 + 1^2
\]

Wait, that's actually a perfect square trinomial form! The pattern \(a^2 + 2ab + b^2 = (a+b)^2\). But here I have \(99^2 + 1 \times 99 + 1^2\), which is similar to \(a^2 + a + 1\).

Actually, let me think differently. I notice that:
\[
99 + 1 = 100
\]
So I can rewrite:
\[
99^2 + 99 + 1 = 99^2 + (99 + 1) = 99^2 + 100
\]

But that doesn't seem particularly helpful. Let me try another approach using direct computation:
\[
99^2 = (100-1)^2 = 100^2 - 2(100)(1) + 1^2 = 10000 - 200 + 1 = 9801
\]
Then:
\[
99^2 + 99 + 1 = 9801 + 99 + 1 = 9801 + 100 = 9901
\]

Let me re-check my pattern recognition. Looking at similar expressions:
- \(9^2 + 9 + 1 = 81 + 9 + 1 = 91 = 9^2 + 9 + 1 = (9+1)(9)+1+1 = 10 \times 9 + 2 = 90 + 2 = 92\)... no wait.

Actually \(99^2 + 99 + 1 = 99 \times 99 + 99 + 1 = 99 \times (99+1) + 1 = 99 \times 100 + 1 = 9900 + 1 = 9901\).

Yes! That's a better approach using factorization:
\[
99^2 + 99 + 1 = 99^2 + 99 + 1 = 99(99+1) + 1 = 99 \times 100 + 1 = 9900 + 1 = 9901
\]

\boxed{9901}

## Solution 2

This is a nice algebraic problem. I'll work through it systematically.

I notice that $99 = 100 - 1$, so I can use this substitution to simplify the expression.

Let's substitute $x = 99$ and $x = 100 - 1$:
$$99^2 + 99 + 1 = (100 - 1)^2 + (100 - 1) + 1$$

Now expand $(100 - 1)^2$ using the formula $(a - b)^2 = a^2 - 2ab + b^2$:
$$(100 - 1)^2 = 10000 - 200 + 1 = 9801$$

Now substitute back:
$$99^2 + 99 + 1 = 9801 + 99 + 1$$

Add up the terms:
$$9801 + 99 = 9900$$
$$9900 + 1 = 9901$$

So $99^2 + 99 + 1 = 9901$.

Actually, I see a beautiful algebraic pattern here. Let me check if there's a more elegant way to see this:
$$99^2 + 99 + 1 = (99+1)^2 - 99 + 1 = 100^2 - 99 + 1$$
Wait, that doesn't seem right. Let me reconsider.

Oh! I see - $99^2 + 99 + 1 = (100-1)^2 + (100-1) + 1 = 9801 + 99 + 1 = 9901$.

I'll also notice that this looks like it might be following the pattern $x^2 + x + 1$ with $x=99$, but that doesn't simplify to $x+1$ in general.

Let me verify by direct calculation:
$99^2 = 9801$
$9801 + 99 = 9900$
$9900 + 1 = 9901$

This appears to be the correct answer.

\boxed{9901}
