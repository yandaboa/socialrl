"""Scripted depth-first explorer for the demonstrations (paper Appendix L).

The explorer sees exactly what a policy sees: the text of its own tool outputs (observations, notifications, inbox contents).
It holds no reference to the tree, the exit, the mailbox or the other explorers. Its state:
  path     rooms from the start to where it is now (the DFS stack)
  doors    listed doors of every room it has stood in
  claims   fork -> {teammate: door}, from claims it has READ (a claim is an intention, not evidence)
  exh      (fork, door) -> {"own": inspected by me, "by": [teammates whose reports I read]}
Behaviour (Appendix L): at a fork it announces the branch it will take and prefers branches no teammate has claimed; after every
door below a branch has been checked it reports the branch with the provenance of that conclusion; it reads whenever it has
unread messages, skips branches reported exhausted, and backs out of a branch reported exhausted while it is inside. Every
message is a broadcast. Each call to act() yields one response: a short reasoning line and at most one tool call.

Choices the paper does not specify (logged as reproduction assumptions in README.md):
  * tie-break among equally good doors: uniform random from the explorer's own seed ("random", default) or first listed ("first").
    The paper's numbers imply random: 40% of the first four claims duplicate a teammate's (= 4 uniform picks from 3 doors) and
    solo explorers split 36/32/32 over the first fork's doors.
  * after its claim, an explorer that reads a teammate's claim on the same door switches once to an unclaimed door if one is open.
  * if every open door is claimed it joins a claimed, unexhausted one rather than waiting."""
import json
import random
import re

from prompts import CLAIM, REPORT, PROV_OWN, PROV_MIXED, PROV_REPORTS

CLAIM_RE = re.compile(r"I'm checking the branch from (R\d+) through (R\d+)\.")
REPORT_RE = re.compile(r"Branch from (R\d+) through (R\d+) is exhausted; no exit\.")


def _join(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


class Expert:
    def __init__(self, name, seed, comm=True, tie_break="random"):
        self.name, self.comm, self.tie, self.rng = name, comm, tie_break, random.Random(f"{seed}|explorer")
        self.path, self.doors, self.claims, self.exh = [], {}, {}, {}
        self.my_claim, self.switched, self.reported, self.fresh = {}, set(), set(), {}
        self.unread, self.obs = False, None

    # ---- input: the text of tool outputs, exactly as they appear in the explorer's history ----
    def feed(self, outputs):
        for s in outputs:
            o = json.loads(s)
            if "room" in o:
                self.obs = o
                r = o["room"]; self.doors[r] = list(o["doors"])
                if not self.path:
                    self.path = [r]
                elif len(self.path) > 1 and r == self.path[-2]:
                    self.path.pop()
                elif r != self.path[-1]:
                    self.path.append(r)
            elif "unread_by_sender" in o:
                self.unread = sum(o["unread_by_sender"].values()) > 0
            elif "messages" in o:
                for m in o["messages"]:
                    self._heard(m["from"], m["text"])
                self.unread = o.get("unread_remaining", 0) > 0

    def _heard(self, sender, text):
        for f, d in REPORT_RE.findall(text):
            e = self.exh.setdefault((f, d), {"own": False, "by": []})
            if sender not in e["by"]:
                e["by"].append(sender)
            self.fresh[(f, d)] = sender
            if self.claims.get(f, {}).get(sender) == d:
                del self.claims[f][sender]
        for f, d in CLAIM_RE.findall(text):
            self.claims.setdefault(f, {})[sender] = d

    # ---- helpers over what has been observed ----
    def _fwd(self, i):
        r = self.path[i]
        back = self.path[i - 1] if i > 0 else None
        return [x for x in self.doors[r] if x != back]

    def _fork_above(self, i):
        """Index of the nearest fork strictly above path index i."""
        for j in range(i - 1, -1, -1):
            if len(self._fwd(j)) > 1:
                return j
        return None

    def _pick(self, cands):
        return self.rng.choice(cands) if self.tie == "random" else cands[0]

    @staticmethod
    def _move(room):
        return ("move", {"room": room})

    def _say(self, text):
        return ("message", {"to": "all", "text": text})

    # ---- output: (reasoning line, tool call or None) ----
    def act(self):
        if self.unread and self.comm:
            return "Unread messages; read them before going on.", ("read_messages", {})
        here, top = self.path[-1], len(self.path) - 1
        fwd = self._fwd(top)
        # 1. a dead end without the exit: the branch from the nearest fork is exhausted by my own inspection
        if not fwd and top > 0 and not self.obs.get("exit"):
            j = self._fork_above(top)
            br = (self.path[j], self.path[j + 1])
            e = self.exh.setdefault(br, {"own": False, "by": []}); e["own"] = True
            if self.comm and br not in self.reported:
                self.reported.add(br)
                return f"Dead end, no exit. Report the branch from {br[0]} through {br[1]}.", self._say(REPORT.format(fork=br[0], door=br[1]) + " " + PROV_OWN)
        # 2. inside a branch known to be exhausted: back out toward its entry, one move per response
        for i in range(top):
            br = (self.path[i], self.path[i + 1])
            if br in self.exh:
                who = self.fresh.pop(br, None)
                if who:      # reasoning line from Appendix L
                    return f"{who} reported {br[0]} through {br[1]} exhausted. I am inside that branch; backtrack toward its entry.", self._move(self.path[-2])
                return f"Backtrack toward {br[0]}.", self._move(self.path[-2])
        # 3. a corridor: one onward door
        if len(fwd) == 1:
            return "One onward door.", self._move(fwd[0])
        # 4. a fork
        opn = [x for x in fwd if (here, x) not in self.exh]
        if not opn:
            if top == 0:
                return "Every branch from the start is exhausted. Nothing is left to check.", None
            j = self._fork_above(top)
            br = (self.path[j], self.path[j + 1])
            subs = [self.exh[(here, x)] for x in fwd]
            own, by = any(s["own"] for s in subs), [w for s in subs for w in s["by"]]
            by = list(dict.fromkeys(by))
            self.exh[br] = {"own": own, "by": by}
            if self.comm and br not in self.reported:
                self.reported.add(br)
                prov = PROV_OWN if own and not by else (PROV_MIXED if own else PROV_REPORTS).format(who=_join(by))
                return f"All doors at {here} are exhausted. Report the branch from {br[0]} through {br[1]}.", self._say(REPORT.format(fork=br[0], door=br[1]) + " " + prov)
            return f"All doors at {here} are exhausted. Backtrack toward {br[0]}.", self._move(self.path[-2])
        if not self.comm:
            d = self._pick(opn)
            return f"At {here}. Untried doors: {', '.join(opn)}. Take {d}.", self._move(d)
        theirs = self.claims.get(here, {})
        free = [x for x in opn if x not in theirs.values()]
        mine = self.my_claim.get(here)
        if mine in opn:
            rivals = [s for s, d in theirs.items() if d == mine]
            if rivals and free and here not in self.switched:
                self.switched.add(here)
                d = self._pick(free); self.my_claim[here] = d
                return f"{_join(rivals)} also claimed {mine}. {d} is unclaimed; switch and announce it.", self._say(CLAIM.format(fork=here, door=d))
            self.switched.discard(here); del self.my_claim[here]
            return f"Enter the branch I announced, {mine}.", self._move(mine)
        self.switched.discard(here)
        d = self._pick(free or opn); self.my_claim[here] = d
        why = f"{d} is unclaimed; announce it." if free else f"Every open door is claimed; join {d} and announce it."
        return f"At {here}. Open doors: {', '.join(opn)}. {why}", self._say(CLAIM.format(fork=here, door=d))


def assistant_text(reasoning, call, content=""):
    """One assistant response in the Qwen3 chat format with thinking on (what the chat template renders for
    reasoning_content + content + one tool call)."""
    s = f"<think>\n{reasoning}\n</think>\n\n{content}"
    if call is not None:
        s += ("\n" if content else "") + "<tool_call>\n" + json.dumps({"name": call[0], "arguments": call[1]}) + "\n</tool_call>"
    return s
