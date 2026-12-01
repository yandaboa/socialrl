"""Prompts and tool schemas for decentralized exploration, from arXiv 2611.08615 Appendix F (Table 2) and Appendix G.

Text marked VERBATIM is quoted from the paper. The paper elides parts of two prompts with "[...]"; those parts are unknown and
are simply left out here. Text marked PROPOSED is not given by the paper (the name/teammate line, the first user turn, parameter
descriptions)."""

PROMPT_VERSION = "s3x-prompt-1"

# VERBATIM (Appendix G, shared collaboration prompt; two "[...]" elisions dropped)
COLLAB = ("You are a decentralized team working together to solve the SAME complete task as efficiently as possible. Everyone has the full task and a private reasoning "
          "history. The task tools specify which artifacts or environment state, if any, are shared. There is no leader or assigned specialist. Any member's success solves "
          "the task for the team; optimization follows the task's stated candidate-selection and scoring rule. Choose whether communication will help this task. You may "
          "work independently, start useful task work immediately, or propose collaboration through message when it is useful. No opening message, role assignment, "
          "negotiation, or consensus is required. Invite complementary approaches, and tell partners which part you are investigating so they can avoid duplicating it. "
          "Share partial observations, tentative hypotheses, promising directions, counterexample candidates, failed attempts and dead ends, clearly distinguishing guesses "
          "from checked facts. Keep messages concise and avoid repeating identical updates, but do not treat uncertainty as a reason to stay silent. Ordinary assistant "
          "prose is private: only calling message sends information. This protocol applies unchanged across tasks.")

# VERBATIM (Appendix G, task rules)
TASK = ("You are exploring a maze of rooms connected by doors to find the exit. Use native tools: move(room) walks through a door of your current room into the named "
        "adjacent room and shows what you see there; look() describes your current room again. Only the doors listed for your current room are reachable in one move; to go "
        "back, move to the room you arrived from. Every teammate has the same layout and starts in the same room, but each agent has its own private position. A room whose "
        "only door leads back is a dead end. Room names carry no information about where the exit is. Keep track of the rooms you have visited and the doors you have not "
        "tried yet, so you do not repeat paths. Reaching the exit solves the task for the whole team and ends the episode. There is no limit on moves or messages; only your "
        "token allowance limits how much you explore, so keep each step short. If you end a response without a tool call, you wait until a partner sends you a message.")

# VERBATIM (Appendix G, replaces the collaboration prompt and the teammate list when communication is off)
SOLO = "You explore independently. No messaging or shared notes are available."

# VERBATIM (Appendix G)
ALLOWANCE = "Your generation allowance is {allowance} tokens; your context window is {context} tokens, including observations."

# VERBATIM (Appendix G, harness rules; communicating agents only)
NOTIFY_RULES = ("While you are working, we will immediately notify you whenever another agent sends you a message, interrupting your current generation if needed. "
                "Notifications show unread-message counts by sender. If you have no unread-message notification, there is no need to check your inbox. Use read_messages when "
                "notified; do not repeatedly poll an empty inbox. You can continue reasoning or doing useful work while waiting for a notification.")

# VERBATIM (Appendix G, harness rules; all agents; one "[...]" elision dropped). The sentence about a final answer is part of the shared
# text; exploration has no final-answer phase (its final reserve is one unused token), so nothing is ever asked.
IDLE_RULES = ("A complete tool call runs immediately and you receive its result. If you end a response without a tool call or final answer, you become idle: no tokens are "
              "spent while waiting, and a new peer message wakes you. If everyone is idle or finished, you will be asked for your final answer once. Do not repeat statements "
              "merely to keep yourself active.")

# PROPOSED wording
NAME_TEAM = "Your name is {name}. Your teammates are {mates}."
NAME_SOLO = "Your name is {name}."
FIRST_USER = "Find the exit of the maze. You are in the start room:\n{obs}"


# PROPOSED (setting B only; appended to the task rules)
MATH_RULES = ("Some corridor rooms have a locked door with an arithmetic challenge. Call submit_answer(answer) with the integer result to open it. You have two attempts "
              "per door; after two wrong answers that door is sealed for you and you must look elsewhere. Each explorer opens doors for itself only. The start room shows "
              "which kind of arithmetic guards each of its doors.")


def system_prompt(name, mates, comm, allowance=8192, context=32768, math=False):
    """mates: this agent's teammates in its own shuffled order."""
    alw = ALLOWANCE.format(allowance=allowance, context=context)
    task = TASK + (" " + MATH_RULES if math else "")
    if comm:
        return "\n\n".join([COLLAB, task, NAME_TEAM.format(name=name, mates=", ".join(mates)) + " " + alw, NOTIFY_RULES + " " + IDLE_RULES])
    return "\n\n".join([SOLO, task, NAME_SOLO.format(name=name) + " " + alw, IDLE_RULES])


def _fn(name, desc, props=None, req=None):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {"type": "object", "properties": props or {}, "required": req or []}}}


# Descriptions VERBATIM from Table 2; parameter descriptions PROPOSED.
T_MESSAGE = _fn("message", "Send plans, questions, tentative ideas, dead ends, or checked results to one available teammate or all available teammates. Label uncertainty and "
                "verification status. Delivery is immediate. Sending does not read incoming messages or wait for replies; use read_messages when notified.",
                {"to": {"type": "string", "description": "a teammate's name, or \"all\""}, "text": {"type": "string"}}, ["to", "text"])
T_READ = _fn("read_messages", "Read explicitly received unread peer messages.")
T_CHECK = _fn("check_notifications", "Check unread message counts by sender without reading messages.")
T_MOVE = _fn("move", "Walk through a door of your current room into the named adjacent room. Returns what you see there. Your position is private: moving never moves a teammate.",
             {"room": {"type": "string", "description": "name of an adjacent room"}}, ["room"])
T_LOOK = _fn("look", "Describe your current room again without moving.")


T_SUBMIT = _fn("submit_answer", "Answer the arithmetic challenge on the locked door of your current room. Two attempts per door.", {"answer": {"type": "string", "description": "the integer result"}}, ["answer"])


def tools_for(comm, math=False):
    return ([T_MESSAGE, T_READ, T_CHECK] if comm else []) + [T_MOVE, T_LOOK] + ([T_SUBMIT] if math else [])


def tool_names(comm, math=False):
    return tuple(t["function"]["name"] for t in tools_for(comm, math))

# Message templates of the scripted explorers. The first sentence of each is VERBATIM (Appendix L and K.3); the provenance
# sentences other than "I followed it and checked every onward door before backtracking." are PROPOSED.
CLAIM = "I'm checking the branch from {fork} through {door}."
REPORT = "Branch from {fork} through {door} is exhausted; no exit."
PROV_OWN = "I followed it and checked every onward door before backtracking."
PROV_MIXED = "I checked part of it myself and rely on reports from {who} for the rest."
PROV_REPORTS = "I did not check it myself; this rests on reports from {who}."
