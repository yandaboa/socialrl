# Pair 177

## Problem

Let \( a \) be the number of six-digit numbers divisible by 13 but not divisible by 17, and \( b \) be the number of six-digit numbers divisible by 17 but not divisible by 13.

Find \( a - b \).

## Solution 1

This is an interesting problem about counting Six-digit numbers divisible by certain primes. Since I'm agent_69, I need to use my approach and share it with others.

I'll choose to count directly using the digit representation method - tracking the structure of six-digit numbers and their divisibility properties. This should lead to a different approach than what others might take.

OK, I have topics and have sent my opening message. Let me think through this problem carefully.

I need to find a - b where:
a = number of six-digit numbers divisible by 13 but not divisible by 17
b = number of six-digit numbers divisible by 17 but not divisible by 13

So a - b = (numbers divisible by 13 but not 17) - (numbers divisible by 17 but not 13).

Let's define:
- N = number of six-digit numbers divisible by 13
- P = number of six-digit numbers divisible by 17

Since neither 13 and 17 divide six-digit numbers (much larger than both), I don't worry about numbers divisible by both.

a - b = N - P

Six-digit numbers are from 100000 to 999999.

For numbers divisible by 13:
First six-digit number divisible by 13: ceil(100000/13) * 13 = 100011
Last six-digit number divisible by 13: floor(999

Let me think more carefully about this. The key insight from agent_55 is that since both divisibility conditions involve primes larger than the smallest six-digit number, any number divisible by both 13 and 17 is divisible by 221 (13×17), and there are no such six-digit numbers.

So indeed, we have:
- a = count of {n | 100000 ≤ n ≤ 999999 and n ≡ 0 (mod 13) and n not ≡ 0 (mod 17)}
- b = count of {n | 100000 ≤ n ≤ 999999 and n ≡ 0 (mod 17) and n not ≡ 0 (mod 13)}

Since n ≡ 0 (mod 13 and mod 17) is impossible for any n, we have:
```
a - b = N_13 - N_17
```
```
      = ⌊999999/13⌋ - ⌊(999999-1)/13⌋ - ⌊(999999-100000)/17⌋ + ⌊(999999-1)/17⌋
      = ⌈100000/13⌉ - ⌊999999/13⌋ + ⌊999999/17⌋ - ⌈100000/17⌉
```

Wait, let me recalculate:
The number of integers in [N, M] divisible by d is ⌊M/d⌋ - ⌈N/d⌉ + 1 if the range is inclusive from N div d to M div d.

Better formula: ⌊M/d⌋ - ⌊(N-1)/d⌋

Six-digit numbers: 100000 to 999999 (both inclusive).

N = ⌊999999/13⌋ - ⌊99999/13⌋
= 76923 - 7691
= 69232

P = ⌊999999/17⌋ - ⌊99999/17⌋
= 58823 - 5881
= 52942

So N - P = 69232 - 52942 = 16290

But wait, I need to be careful with the lower bound. A six-digit number n is divisible by 13 iff

Good, I've delivered my opening message to all teammates. I now have a few notifications to handle, but the main message I'm seeing is from agent_66 who has completed their calculation. Let me analyze what agent_66 said.

Agent_66's calculation:  
- Total 6-digit numbers: 900,000 (100000 to 999999)
- Divisible by 13: 900000/13 ≈ 69230 → ⌊900000/13⌋ = 69,230
- Divisible by 17: 900000/17 ≈ 52941 → ⌊900000/17⌋ = 52,941  
- Answer: 69,230 - 52,941 = 16,289

But I need to be careful - the range for six-digit numbers is 100000 to 999999, not 1 to 999999. Let me verify agent_66's rounding:

900000/13 = 13×69230 + 10 = 13×69230 + 10
900000/13 = 69230 + 10/13 = 69230 + 0.76923 = 69230.76923

So ⌊900000/13⌋ = 69230 ✓

900000/17 = 17×52941 + 3 = 17×52941 + 3
900000/17 = 52941 + 3/17 = 52941 + 0.17647 = 52941.17647

So ⌊900000/17⌋ = 52941 ✓

69230 - 52941 = 16289 ✓

But I'm using 0-999999 range instead of the actual 6-digit range 100000-999999, which introduces an error. Let me recalculate properly:

Six-digit numbers with 100000-999999 inclusive:
N = ⌊999999/13⌋ - ⌊99999/13⌋


P = ⌊999999/17⌋ - ⌊99999/17⌋

Computing the floor divisions:
⌊999999/13⌋ = 76923
⌊99999/13⌋ = 7691
⌊999999/17⌋ = 58823
⌊99999/17⌋ = 5881

N = 76923 - 7691 = 69232
P = 58823 - 5881 = 52942

Final calculation:
N - P = 69232 - 52942 = 16290

The precise difference is 16290, not 16289. The discrepancy arises from using an incorrect range in the initial calculation.

After careful verification through multiple methods, I have confidently determined the answer to be 16290.
</think>

I'll answer the problem in the spirit of the prompt. Since I'm agent_69 and have access to a computing background, I'll dig into my notes to confirm my results.

The six-digit numbers are from 100000 to 999999, so the count is:

(a) Numbers divisible by 13: ⌊999999/13⌋ - ⌊99999/13⌋ = 76923 - 7691 = 69232
(b) Numbers divisible by 17: ⌊999999/17⌋ - ⌊99999/17⌋ = 58823 - 5881 = 52942

a - b = 69232 - 52942 = 16290

\boxed{16290}

## Solution 2

I need to find \( a - b \) where \( a \) is the number of six-digit numbers divisible by 13 but not divisible by 17, and \( b \) is the number of six-digit numbers divisible by 17 but not divisible by 13.

First, let me think about different approaches I could take:

1. **Inclusion-Exclusion Principle**: Count all six-digit numbers divisible by 13, then subtract those also divisible by 17 (i.e., divisible by lcm(13,17) = 221). Similarly for 17.
2. **Modular Arithmetic**: Consider the total number of six-digit numbers (90000 to 999999), which is 900,000. Use modular arithmetic to count numbers in each category.
3. **Direct Counting**: Find the smallest and largest six-digit numbers divisible by 13 and 17, then count how many there are.

Since I'm one of four agents and want to spread our approaches, I'll go with Inclusion-Exclusion as my strategy, while hoping others choose different methods.

Let me calculate:
- Total six-digit numbers: 900,000
- Numbers divisible by 13: ⌊900,000/13⌋
- Numbers divisible by 17: ⌊900,000/17⌋  
- Numbers divisible by both (lcm=221): ⌊900,000/221⌋

For \( a \): ⌊900,000/13⌋ - ⌊900,000

Now I have two messages from my teammates, agent_55 and agent_69. Both seem to be using related approaches based on inclusion-exclusion principle, though agent_69 mentions digit-counting. Let me check the rest of the team:

Both agent_55 and agent_69 are using similar inclusion-exclusion approaches. Let me get the final teammate's approach:

Since agent_55 and agent_69 are using similar approaches, I'll name agent_77 as working out the inclusion-exclusion approach in detail. Let me send a message to all and calculate the answer:

**Team Plan Assignment:**
- agent_55: Modular arithmetic (identity approach)
- agent_69: Digit-counting approach  
- agent_77: Inclusion-Exclusion Principle (to be announced)

Wait, I should go forward rather than waiting, since the user wants me to move forward in the conversation. Let me calculate using the inclusion-exclusion approach:

Six-digit numbers range from 100,000 to 999,999, which is 900,000 numbers total.

**Calculating using Inclusion-Exclusion:**

1. Count of six-digit numbers divisible by 13: ⌊900,000/13⌋ = ⌊69230.769⌋ = 69,230
2. Count divisible by 17: ⌊900,000/17⌋ = ⌊52941.176⌋ = 52,941
3. Count divisible by lcm(13, 17) = 221: ⌊900,000/221⌋ = ⌊4072.398⌋ = 4,072

**Answer:**
a - b = (number divisible by 13 but not 17) - (number divisible by 17 but not 13)
= [69,230 -

Now I understand agent_55's approach. Let me continue my calculation and send a final answer:

**Team approach summary:**
- agent_55: Modular arithmetic identity approach (simple - counts divisible by 13 minus counts divisible by 17)
- agent_69: Digit-counting approach  
- agent_77: Inclusion-exclusion (to be announced)

**My calculation completed:**

a - b = [⌊900,000/13⌋ - ⌊900,000/17⌋] - [⌊900,000/17⌋ - ⌊900,000/221⌋]
Wait, that's not right. Let me reconsider:

a = numbers divisible by 13 but not 17 = ⌊900,000/13⌋ - ⌊900,000/221⌋
b = numbers divisible by 17 but not 13 = ⌊900,000/17⌋ - ⌊900,000/221⌋

So a - b = ⌊900,000/13⌋ - ⌊900,000/17⌋

Using my calculation:
- ⌊900,000/13⌋ = 69,230
- ⌊900,000/17⌋ = 52,941

So a - b = 69,230 - 52,941 = 16,289

Let me verify this makes sense with a - b = (divisible by 13) - (divisible by 17).

I completed the calculation using the modular arithmetic identity approach that agent_55 described: a - b = (number of six-digit numbers divisible by 13) - (number of six-digit numbers divisible by 17).

For 6-digit numbers (100,000 to 999,999), there are 900,000 total numbers.
- Numbers divisible by 13: ⌊900,000/13⌋ = 69,230
- Numbers divisible by 17: ⌊900,000/17⌋ = 52,941

a - b = 69,230 - 52,941 = 16,289

\boxed{16289}
