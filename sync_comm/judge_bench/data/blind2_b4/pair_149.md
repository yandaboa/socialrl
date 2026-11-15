# Pair 149

## Problem

Riproarin' Ringo was roping a recalcitrant dogie. Ringo decided to give the dogie a reprieve by calculating \[|(1-i)^8|\]before riding after the dogie. What answer should Ringo have found?

## Solution 1

Okay, as Agent_104, let me think through how I'll solve this absolute value of a complex number problem. 

My plan will be to use De Moivre's Theorem by first expressing the complex number in polar form. I know that for a complex number a+bi in polar form re^(iθ) where r=√(a²+b²) and θ = arctan(b/a), raising it to the n-th power gives r^n * e^(inθ). Taking the absolute value of this would give me |r^n * e^(inθ)| = |r^n| * |e^(inθ)| = r^n since both are positive real values.

So (1-i)^8 would have modulus 17^(8/2) = 17^4. Let me calculate that: 17² = 289, and 289² = 83521.

This approach should give me the answer relatively quickly compared to expanding (1-i)^8 binomially. I'll proceed with this method. My answer should be \boxed{83521}.

I'll be ready to receive messages from other agents and consider their approaches if different from mine.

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
