# Pair 093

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

I need to find the magnitude of \((1-i)^8\). Let me think through this step by step.

First, I remember that the magnitude of \((a+bi)^n\) can be found using properties of complex numbers. For any complex number \(z = re^{i\theta}\), where \(r\) is the magnitude and \(\theta\) is the argument, \(z^n = r^n e^{i n\theta}\).

Let me convert \(1-i\) to polar form:

The magnitude of \(1-i\) is \(\sqrt{1^2 + (-1)^2} = \sqrt{2}\).

The argument is \(\arctan\left(\frac{-1}{1}\right) = -\frac{\pi}{4}\) or \(\frac{7\pi}{4}\).

So \(1-i = \sqrt{2} e^{-i\pi/4}\) or \(1-i = \sqrt{2} e^{i7\pi/4}\).

Let me check my work. If I square \(1-i\):
\((1-i)^2 = 1 - 2i + i^2 = 1 - 2i - 1 = -2i\).

So \(\sqrt{2}^2 e^{i2(-\pi/4)} = 2 e^{-i\pi/2} = 2(\cos(-\pi/2) + i\sin(-\pi/2)) = 2(0 - i) = -2i\), which matches!

Great. So \((1-i)^8 = (\sqrt{2} e^{-i\pi/4})^8 = 2^4 e^{-i8\pi/4} = 16 e^{-i2\pi}\).

Since \(e^{-i2\pi} = \cos(2\pi) - i\sin(2\pi) = 1 - 0i = 1\), we have:
\((1-i)^8 = 16 \cdot 1 = 16\).

Therefore, \(|(1-i)^8| = |16| = 16\).

This is a clean and elegant approach using Euler's formula. Let me double-check with another method to ensure I'm not missing anything.

I could also compute \((1-i)^8\) step by step:
\((1-i)^2 = -2i\)
\((1-i)^4 = (-2i)^2 = 4i^2 = 4(-1) = -4\)
\((1-i)^8 = (-4)^2 = 16\)

Yes, this confirms my result. The magnitude is \(16\).

\boxed{16}
