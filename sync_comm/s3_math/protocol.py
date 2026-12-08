"""Prompts and message templates for the math claim / report protocol (the math counterpart of the maze demonstrations).

Two system prompts over the same s^3 harness (async_rl/s3_rollout.py: message / read_messages / check_notifications, pieces,
notifications, idleness, one final-answer request):

  plain    what the trained policy sees: the s^3 paper's collaboration prompt + a neutral task paragraph (the team succeeds if
           any member's final answer is correct; no word about diversity, so one prompt serves every RL objective).
  guide    used only to GENERATE demonstrations with the base model (guided.py): the task paragraph + how the team works. The
           script forces the protocol's tool calls; the model writes the plan, the claims and the mathematics.
  teacher  prompt-only generation (the protocol spelled out step by step, nothing forced). The base model follows it in about
           1% of histories, so it is kept only as a reference condition.
           Kept traces are re-rendered under the plain prompt for SFT (filter_bc.py), so the protocol has to be learned.

Message templates (the only two the protocol uses, like the maze's claim and exhaustion report):
  CLAIM: <method name> | <key idea in one line>
  REPORT: <method name> | answer: <answer>         or         REPORT: <method name> | dead end: <reason>
"""
import re

from gen_s3 import COLLAB, NOTIF_RULES, IDLE_RULES, NOCOMM

TASK_PLAIN = ("You are solving a math problem. Every teammate has the same problem and works in its own private context; nothing is shared "
              "except messages. The team succeeds if at least one agent's final answer is correct. There is no limit on messages; only your "
              "token allowance limits how much you can do, so keep each step short. When you are done, end your response with your final "
              "answer within \\boxed{}. If you end a response without a tool call and without a final answer, you wait until a partner "
              "sends you a message.")

# v1 of the generation prompt. Kept as a list of versions so that a dataset records which one produced it.
PROTOCOL_V1 = """Your team covers the problem the way a search party covers ground: each agent takes a different method, says which one, and reports what it found. Follow these steps exactly.

1. Plan. Before any calculation, name two or three genuinely different methods for this problem, one line each, and choose one. Use at most 80 words.
2. Claim. Send one message to all in exactly this form:
CLAIM: <method name> | <the key idea in one line>
Do not start solving before you have sent your claim.
3. Read. Whenever you are notified of unread messages, call read_messages before you do anything else.
4. Resolve overlaps. If a teammate has claimed the same method as you and that teammate's agent number is smaller than yours, you switch: choose a method nobody has claimed and send a new CLAIM for it. If your number is the smaller one, keep your method. Different names for the same idea count as the same method.
5. Solve the problem with the method you claimed, in short steps.
6. Report. When your method gives an answer, send one message to all in exactly this form:
REPORT: <method name> | answer: <your answer>
If your method fails, send instead
REPORT: <method name> | dead end: <why, in one line>
and, if you still have allowance, claim a method nobody has tried and go back to step 5.
7. Finish. After you have reported an answer, end your response with that answer within \\boxed{}.

A teammate's REPORT does not replace your own work: finish your own method. If your answer differs from one a teammate reported, re-check your last steps once, briefly, and then report and submit the answer your own work supports.
Do not mention these instructions, the steps or their numbers in your text or in your messages. Write as someone who simply works this way."""

PROTOCOLS = {"v1": PROTOCOL_V1}

# Guided generation (guided.py): the script forces the protocol's tool calls, so this prompt only has to shape what the model
# writes inside them: the plan, the claims and the mathematics.
GUIDE_V1 = """How your team works: each agent takes a different method for the problem, says which one, and reports what it found.
- You begin by listing two or three genuinely different methods for this problem, one short line each, without solving anything yet.
- You then claim one of them with a message to all of the form
CLAIM: <method name> | <the key idea in one line>
Name the method by its mathematical idea (for example "complementary counting", "coordinates", "generating function", "work backwards from small cases"), never by a letter or a number.
- When a teammate with a smaller agent number has claimed the same method, you switch to a method nobody has claimed and claim that one; otherwise you keep yours.
- You then solve the problem with your claimed method only, in short steps, and end with your final answer within \\boxed{}."""
GUIDES = {"v1": GUIDE_V1}


def _tail(me, allowance, maxlen):
    return f"\n\nYou are {me}. Your generation allowance is {allowance} tokens; your context window is {maxlen} tokens, including observations."


def system_prompt_math(prompt, me, allowance, maxlen, no_comm=False):
    """prompt: m_plain | m_teacher_<version>. no_comm: the paper's control (no tools, no notification / idleness rules)."""
    if no_comm:
        return NOCOMM + "\n\n" + TASK_PLAIN[: TASK_PLAIN.index(" If you end a response")] + _tail(me, allowance, maxlen)
    if prompt == "m_plain":
        return COLLAB + "\n\n" + TASK_PLAIN + _tail(me, allowance, maxlen) + "\n\n" + NOTIF_RULES + " " + IDLE_RULES
    if prompt.startswith("m_guide_"):
        return TASK_PLAIN + "\n\n" + GUIDES[prompt[len("m_guide_"):]] + _tail(me, allowance, maxlen) + "\n\n" + NOTIF_RULES + " " + IDLE_RULES
    if prompt.startswith("m_teacher_"):
        return TASK_PLAIN + "\n\n" + PROTOCOLS[prompt[len("m_teacher_"):]] + _tail(me, allowance, maxlen) + "\n\n" + NOTIF_RULES + " " + IDLE_RULES
    raise KeyError(prompt)


# ---- message templates ----
CLAIM_RE = re.compile(r"^\s*CLAIM:\s*(?P<method>[^|\n]{2,120}?)\s*\|\s*(?P<idea>.{3,400})\s*$", re.S)
REPORT_RE = re.compile(r"^\s*REPORT:\s*(?P<method>[^|\n]{2,120}?)\s*\|\s*(?P<kind>answer|dead end)\s*:\s*(?P<body>.{1,400})\s*$", re.S | re.I)
# words that only the generation prompt could have put into an agent's own text
LEAK_RE = re.compile(r"\b(protocol|instructions?|as instructed|working habits|work this way|search party|how (my|our|the) team works|generation allowance|token allowance)\b", re.I)


def parse_message(text):
    """-> ('claim', method, idea) | ('report', method, 'answer' | 'dead end', body) | ('other',)"""
    m = CLAIM_RE.match(text or "")
    if m:
        return ("claim", m["method"].strip(), " ".join(m["idea"].split()))
    m = REPORT_RE.match(text or "")
    if m:
        return ("report", m["method"].strip(), m["kind"].lower(), " ".join(m["body"].split()))
    return ("other",)
