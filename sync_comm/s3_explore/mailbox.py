"""Per-episode message board (paper Appendix F). One Mailbox per team attempt; nothing is shared between episodes.

Sending enqueues the message for its recipients and returns at once. A notification shows unread counts by sender and never
message bodies; one is due whenever a recipient's unread counts have changed since it was last told. Reading returns up to
MAX_READ unread messages, oldest first, and marks only those as read. The event log keeps send / deliver / notify / read apart.
`drop=True` is the delivery-drop control: the interface is unchanged but no message ever reaches an inbox."""
import json

MAX_READ = 16


class Mailbox:
    def __init__(self, names, drop=False):
        self.names, self.drop = list(names), drop
        self.inbox = {n: [] for n in names}          # unread, FIFO: (msg_id, sender, text)
        self.told = {n: {} for n in names}           # unread counts each agent last saw (notification, check or read)
        self.events, self.n_sent = [], 0

    def send(self, sender, to, text, t):
        to = str(to).strip()
        if to == "all":
            rcpt = [n for n in self.names if n != sender]
        elif to in self.names and to != sender:
            rcpt = [to]
        else:
            return {"error": f"Unknown recipient {to!r}. Use a teammate's name or \"all\"."}, []
        mid = self.n_sent; self.n_sent += 1
        self.events.append({"t": t, "ev": "send", "id": mid, "from": sender, "to": to, "text": text})
        delivered = []
        if not self.drop:
            for n in rcpt:
                self.inbox[n].append((mid, sender, text)); delivered.append(n)
                self.events.append({"t": t, "ev": "deliver", "id": mid, "to": n})
        return {"status": "sent", "to": to, "recipients": len(rcpt)}, delivered

    def counts(self, name):
        c = {}
        for _, s, _ in self.inbox[name]:
            c[s] = c.get(s, 0) + 1
        return c

    @staticmethod
    def _notice(c):
        n = sum(c.values())
        if not n:
            return {"unread_by_sender": {}, "notice": "You have no unread messages."}
        ss = list(c)
        who = ss[0] if len(ss) == 1 else ", ".join(ss[:-1]) + " and " + ss[-1]
        return {"unread_by_sender": c, "notice": f"You have {n} unread message{'s' if n > 1 else ''} from {who}.\nUse read_messages to read them; this notification does not mark messages as read."}

    def due(self, name):
        """True if the agent's unread counts changed (by an arrival) since it was last told."""
        c = self.counts(name)
        return bool(c) and c != self.told[name]

    def notify(self, name, t):
        """The pushed notification (call only when due)."""
        c = self.counts(name); self.told[name] = dict(c)
        self.events.append({"t": t, "ev": "notify", "to": name, "unread": dict(c)})
        return self._notice(c)

    def check(self, name, t):
        c = self.counts(name); self.told[name] = dict(c)
        self.events.append({"t": t, "ev": "check", "to": name, "unread": dict(c)})
        return self._notice(c)

    def read(self, name, t):
        take, self.inbox[name] = self.inbox[name][:MAX_READ], self.inbox[name][MAX_READ:]
        rest = self.counts(name); self.told[name] = dict(rest)
        self.events.append({"t": t, "ev": "read", "to": name, "ids": [m for m, _, _ in take], "unread_left": sum(rest.values())})
        return {"messages": [{"from": s, "text": x} for _, s, x in take], "unread_remaining": sum(rest.values())}, [m for m, _, _ in take]


def render(obj):
    return json.dumps(obj)
