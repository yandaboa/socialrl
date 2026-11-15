# Pair 218

## Problem

Find all roots of the polynomial $x^3-5x^2+3x+9$. Enter your answer as a list of numbers separated by commas. If a root occurs more than once, enter it as many times as its multiplicity.

## Solution 1

I need to find all roots of the polynomial $x^3-5x^2+3x+9$. Let me approach this systematically by trying to factor the polynomial.

First, I can try to find rational roots using the Rational Root Theorem, which states that any rational root p/q must have p as a factor of the constant term and q as a factor of the leading coefficient.

For $x^3-5x^2+3x+9$:
- The constant term is 9, so possible values for p are: ±1, ±3, ±9
- The leading coefficient is 1, so possible values for q are: ±1
- Therefore, possible rational roots are: ±1, ±3, ±9

Let me test these one by one:

For x = 1: $(1)^3 - 5(1)^2 + 3(1) + 9 = 1 - 5 + 3 + 9 = 8 \neq 0$
For x = -1: $(-1)^3 - 5(-1)^2 + 3(-1) + 9 = -1 - 5 - 3 + 9 = 0$ ✓

Great! x = -1 is a root, so (x + 1) is a factor.

Now I'll use polynomial division to divide $x^3-5x^2+3x+9$ by (x + 1):

$(x^3-5x^2+3x+9):(x+1)$:
$-5x^3 - 5x^2$
$= -6x^2 + 3x$
$= -6x^2 - 6x$
$= 9x + 9$

I'd like all 4 agents to take different approaches to ensure we have unique solutions. I'll use the Quadratic Formula with complex numbers approach:

I'll treat the cubic as x²(x-5) + (3x+9). Since x=0 is a root of x², I'll substitute x=0 into the second part: 3(0)+9=9≠0. Let me set x=0 in the original to confirm: 0^3-5(0)^2+3(0)+9=9≠0, so x=0 is not a root.

Let me instead use the Rational Root Theorem systematic method: test x=1: 1-5+3+9=8≠0
Maybe x=3: 27-45+9+9=0! So x=3 is a root.

So (x-3) is a factor. Now I need to divide the polynomial by (x-3). Using synthetic division:
Coefficients: 1, -5, 3, 0 (constant from original if we make it degree 3: 0)
Wait, I've made an error. The polynomial is x³-5x²+3x+9, so coefficients are 1, -5, 3, 9.

Let's try synthetic division with x=3:
3 | 1  -5   3   9
  |     3  -6  -9
  |_______ _________
    1  -2  -3   0

So the quotient is x²-2x-3.

Now x²-2x-3 factors as (x-3)(x+1)!

So the complete factorization is (x-3)(x-3)(x+1), meaning x=3 with multiplicity 2, and x=-1.

The roots are: -1, 3, 3

\boxed{-1,3,3}

## Solution 2

I'll solve this polynomial $x^3-5x^2+3x+9$ using multiple approaches to ensure I use a different method from my teammates.

First, let me try using the Rational Root Theorem. The possible rational roots are factors of the constant term (9) divided by factors of the leading coefficient (1), so possible roots are: ±1, ±3, ±9.

Let me test these:
- For $x=1$: $1^3-5(1)^2+3(1)+9 = 1-5+3+9 = 8$ ✓ Not a root
- For $x=-1$: $(-1)^3-5(-1)^2+3(-1)+9 = -1-5-3+9 = 0$ ✓ This is a root!
- For $x=3$: $3^3-5(3)^2+3(3)+9 = 27-45+9+9 = 0$ ✓ This is also a root!
- For $x=-3$: $(-3)^3-5(-3)^2+3(-3)+9 = -27-45-9+9 = -72$ ✗ Not a root
- For $x=9$: $9^3-5(9)^2+3(9)+9 = 729-405+27+9 = 360$ ✗ Not a root
- For $x=-9$: $(-9)^3-5(-9)^2+3(-9)+9 = -729-405-27+9 = -1152$ ✗ Not a root

So we have two roots: $x=-1$ and $x=3

I'll continue by factoring out $(x+1)$ using synthetic division:

```
Coefficients: 1  -5   3   9
r = -1:
1   | 1  -5   3   9
    |    -1   6  -9
    ----------------
      1  -6   9   0
```

This gives me $x^3-5x^2+3x+9 = (x+1)(x^2-6x+9)$.

Now I need to factor $x^2-6x+9$. This is a perfect square trinomial: $x^2-6x+9 = (x-3)^2$.

So I have $x^3-5x^2+3x+9 = (x+1)(x-3)^2$.

Therefore, the roots are $x=-1$ and $x=3$ (with multiplicity 2).

Let me also verify using the Change of Sign Theorem:
- For $x < -2$, function is positive
- Between $-2$ and $-1$, one sign change (one negative root)
- Between $1$ and $3$, function changes sign (one positive root)
- Between $3$ and $7$, another sign change (but we already have $x=3$ as a root with multiplicity 2)

This matches our findings!

So the roots are $x=-1$ and $x=3$ (with multiplicity 2).

I'll verify using the quadratic formula on the factored quadratic:
$x^2-6x+9=0 \Rightarrow x=\frac{6\pm\sqrt{36-36}}{2}=\frac{6\pm0}{2}=3$

So $x=3$ is a repeated root, totaling with $x=-1$ from the linear factor.

Final answer: \boxed{-1, 3, 3}
