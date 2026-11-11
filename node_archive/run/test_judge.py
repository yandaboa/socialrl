import asyncio, os, time
os.environ.setdefault("JUDGE_BASE_URL", "http://127.0.0.1:8100/v1")
os.environ.setdefault("JUDGE_MODEL", "judge")
os.environ.setdefault("JUDGE_DISABLE_THINKING", "1")
from verl.trainer.ppo.diversity_judge import fetch_all_cluster_assignments_async
ctx = "What is the least common multiple of 72 and 96?"
resps = [
 "72 = 2^3 * 3^2, 96 = 2^5 * 3. LCM = 2^5 * 3^2 = 288. \\boxed{288}",
 "gcd(72,96)=24 by Euclid; lcm = 72*96/24 = 288. \\boxed{288}",
 "Prime factors: 72 -> 2,2,2,3,3; 96 -> 2,2,2,2,2,3. Union: 2^5*3^2=288. \\boxed{288}",
 "List multiples of 96: 96, 192, 288. 288/72=4 so \\boxed{288}",
 "The answer is 288. The answer is 288. The answer is 288. The answer is 288.",
 "asdf qwer 9999 ??? \\boxed{7}",
 "72*96 = 6912, divide by gcd 24 gives \\boxed{288}",
 "I guess \\boxed{144}",
]
jobs = [{"context": ctx, "responses": resps, "prompt_id": i} for i in range(4)]
t = time.time()
out = asyncio.run(fetch_all_cluster_assignments_async(jobs))
print("elapsed", round(time.time() - t, 1), "s")
for o in out: print(o)
