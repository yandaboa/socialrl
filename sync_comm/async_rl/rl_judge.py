"""Clustering judge (same prompt as Poly-EPO training: math_cluster_fn) and math_verify correctness, used by rl_train.py."""
import asyncio, importlib.util, json, os, signal, time
from openai import AsyncOpenAI

_spec = importlib.util.spec_from_file_location("cluster_prompts", os.environ.get("CLUSTER_PROMPTS", "/root/work/polyepo_fast/verl/trainer/ppo/cluster_prompts.py"))
_mod = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_mod)
math_cluster_fn = _mod.math_cluster_fn

_verify = None


def _init_verify():
    global _verify
    from math_verify.metric import math_metric
    from math_verify.parser import ExprExtractionConfig, LatexExtractionConfig
    _verify = math_metric(gold_extraction_target=(LatexExtractionConfig(),), pred_extraction_target=(ExprExtractionConfig(), LatexExtractionConfig()))


class _Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def correct(text, gt):
    if _verify is None:
        _init_verify()
        signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(2)
    try:
        s, _ = _verify([f"\\boxed{{{gt}}}"], [text or ""])
        return int(float(s) > 0.5)
    except Exception:
        return 0
    finally:
        signal.alarm(0)


# Characters of each response the judge sees.  0 (default since Nov 15) = the full generation.  Until then it was 8000 (~2.5k tokens, the
# first third of a typical team solution), which let agents put unjudged filler after the opening.  The judge server needs a context of
# about 4 x the per-agent token allowance + 5k (rubric + output): ~34k for the 6144 + 1024 allowance.
MAX_CHARS = int(os.environ.get("S3_JUDGE_MAX_CHARS", "0"))


TEAM_RULES = """

    **ADDITIONAL RULES FOR THIS BATCH (they override the rules above where they conflict):**
    - These responses were written by agents working in a team. Ignore everything a response says about teammates, messages, plans, or about choosing a "different" approach. Judge ONLY the mathematics actually carried out.
    - Cluster on the macro-strategy that the response actually carries through to its answer. Differences in wording, ordering, exploration, restarts, abandoned attempts, or minor intermediate steps do NOT create a new cluster.
    - When in doubt, put two responses in the SAME cluster.
    - A response that only plans or discusses and never carries a method through to an answer gets cluster_id 100.
    """


# v2 (Nov 16): cluster 100 only when there is no mathematical work at all.  With v1, padding/repetition/chatter (which the base rubric
# sends to cluster 100) put 28% of the final policy's CORRECT solutions in no cluster; v2 brings that to ~4% and is more accurate.
TEAM_RULES_V2 = """

    **ADDITIONAL RULES FOR THIS BATCH (they override the rules above where they conflict):**
    - These responses were written by agents working in a team. Ignore everything a response says about teammates, messages, plans, or about choosing a "different" approach. Judge ONLY the mathematics actually carried out.
    - Cluster on the macro-strategy of the mathematical work the response actually carries out. Differences in wording, ordering, exploration, restarts, abandoned attempts, or minor intermediate steps do NOT create a new cluster.
    - When in doubt, put two responses in the SAME cluster.
    - Responses may contain long stretches of repetition, filler, loops, team chatter, tool calls, or the final answer repeated many times. IGNORE those stretches; they do NOT make a response cluster 100. Cluster the mathematical work that is present.
    - A response that does some real mathematical work and then states an answer (even an incomplete derivation, or an answer it took from a teammate) is clustered by the method of the work it did.
    - Use cluster_id 100 ONLY for a response that contains no mathematical work on this problem at all: empty, gibberish, off-topic, or nothing but planning and chatter.
    
"""


async def cluster_one(client, sem, context, responses, model, max_tokens=3072):
    async with sem:
        # S3_JUDGE_VIEW=tail: show the judge the END of an over-long solution (where the method is actually carried out and the
        # answer given) instead of its beginning.  With team transcripts the first 8k characters are often planning and discussion,
        # which the judge splits into different clusters even when the mathematics that follows is the same.
        if not MAX_CHARS:
            pass
        elif os.environ.get("S3_JUDGE_VIEW", "head") == "tail":
            responses = [(r if len(r) <= MAX_CHARS else "[earlier part omitted]...\n" + r[-MAX_CHARS:]) for r in responses]
        else:
            responses = [(r if len(r) <= MAX_CHARS else r[:MAX_CHARS] + "\n...[truncated]") for r in responses]
        sys_p, user_p = math_cluster_fn(context, responses)
        strict = os.environ.get("S3_JUDGE_STRICT", "0")       # team transcripts: 1 = v1 team rules, 2 = v2 (recommended)
        if strict == "1":
            sys_p += TEAM_RULES
        elif strict == "2":
            sys_p += TEAM_RULES_V2
        n = len(responses)
        item = {"type": "object", "properties": {"chain_of_thought": {"type": "string"}, "cluster_id": {"type": "integer"}}, "required": ["chain_of_thought", "cluster_id"]}
        schema = {"type": "object", "properties": {str(i): item for i in range(1, n + 1)}, "required": [str(i) for i in range(1, n + 1)]}
        t_fail = time.time() + float(os.environ.get("S3_JUDGE_RETRY_S", "150")); attempt = 0; err = None
        while True:      # retry with backoff (remote endpoint: blips, restarts) for up to S3_JUDGE_RETRY_S seconds
            try:
                # after a malformed reply (e.g. JSON cut off mid-string) a temperature-0 retry repeats it exactly: sample instead, with more room
                bad_json = isinstance(err, (json.JSONDecodeError, KeyError, ValueError)) if attempt else False
                r = await client.chat.completions.create(model=model, messages=[{"role": "user", "content": f"{sys_p}\n\n{user_p}"}], temperature=0.6 if bad_json else 0.0,
                                                         max_tokens=2 * max_tokens if bad_json else max_tokens,
                                                         response_format={"type": "json_schema", "json_schema": {"name": "clusters", "schema": schema}},
                                                         extra_body={"chat_template_kwargs": {"enable_thinking": False}})
                d = json.loads(r.choices[0].message.content)
                return [int(d[str(i)]["cluster_id"]) for i in range(1, n + 1)]
            except Exception as e:
                err = e; attempt += 1
                if time.time() > t_fail or (isinstance(e, (json.JSONDecodeError, KeyError, ValueError)) and attempt >= 4): break
                await asyncio.sleep(min(2 * attempt, 15))
        # Give up: no diversity credit (all responses in one cluster), never "all distinct" - a dead judge must not hand out reward.
        print(f"[judge] failed after {attempt} attempts, scoring the team as one cluster: {err!r}"[:300], flush=True)
        return JudgeFailed([1] * n)


class JudgeFailed(list):
    """Cluster ids returned when the judge could not be reached; callers can check isinstance(..., JudgeFailed)."""


async def cluster_all(jobs, base_url, model="judge", concurrency=64):
    """jobs: list of (context, responses) -> list of cluster-id lists"""
    client = AsyncOpenAI(base_url=base_url, api_key="EMPTY", timeout=600)
    sem = asyncio.Semaphore(concurrency)
    try:
        return await asyncio.gather(*(cluster_one(client, sem, c, r, model) for c, r in jobs))
    finally:
        await client.close()
