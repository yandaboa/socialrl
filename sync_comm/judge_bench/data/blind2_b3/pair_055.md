# Pair 055

## Problem

Simplify first, then evaluate: $(1- \frac {2}{x+1})÷ \frac {x^{2}-x}{x^{2}-1}$, where $x=-2$.

## Solution 1

I'll try to simplify the expression and then evaluate it for x = -2.

## Approach
- Summarise step-by-step manipulations
- Choose algebraic simplification/pre-evaluation of expressions

**Simplification**

Let \(A = 1 - \frac{2}{x+1}\) and \(B = \frac{x^2-x}{x^2-1}\).

Rewrite \(A\) as a single fraction:
\[
1 = \frac{x+1}{x+1}, \quad \Rightarrow 
A = \frac{x+1-2}{x+1} = \frac{x-1}{x+1}
\]

Rewrite \(B\):
\[
x^2-x = x(x-1), \quad 
x^2-1 = (x-1)(x+1)
\]
Hence
\[
B = \frac{x(x-1)}{(x-1)(x+1)} = \frac{x}{x+1}, \quad \text{if } x\neq 1.
\]

Now
\[
(1-\frac{2}{x+1}) \div \frac{x^2-x}{x^2-1} = A \div B = A \cdot \frac{1}{B} = \frac{\frac{x-1}{x+1}}{\frac{x}{x+1}} = \frac{x-1}{x+1} \cdot \frac{x+1}{x} = \frac{x-1}{x}.
\]

Thus the simplified expression is \(\frac{x-1}{x}\), provided \(x\neq -1, 0\).

**Evaluation**

For \(x=-2\):
\[
\frac{x-1}{x} = \frac{-2-1}{-2} = \frac{-3}{-2} = \frac{3}{2}.
\]

\[
\boxed{\frac{3}{2}}
\]

## Solution 2

First, I need to solve $(1- \frac {2}{x+1})÷ \frac {x^{2}-x}{x^{2}-1}$ where $x=-2$.

**Approach 1: Direct substitution**
BUT before the direct substitution, let me simplify the expression first, which is likely the intended method to show:


\[
\text{Expression} = \left(1 - \frac{2}{x+1}\right) \div \frac{x^2-x}{x^2-1}
= \left(\frac{x+1-2}{x+1}\right) \div \frac{x(x-1)}{(x+1)(x-1)}
= \frac{x-1}{x+1} \div \frac{x(x-1)}{(x+1)(x-1)}
\]
Provided $x\neq \pm 1$, we can cancel $x-1$ and $x+1$ from numerator and denominator:
\[
= \frac{1}{x}
\]
Thus the expression simplifies to $1/x$. However, $x=-2$ is allowed.
So the result is $1/(-2) = -\frac12$.

Based on the solution I provided in my previous message, the final answer is:

\boxed{-\frac{1}{2}}
