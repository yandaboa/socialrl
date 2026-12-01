### Reads a teammate's claim on its own door and takes another

Episode eval/4101/eval/d3/0022 (exit found by agent_7); {"fork": "R3784", "door": "R1854", "rival": "agent_7", "entered": "R6730"}

```
agent_20:
<think>
At R3784. Open doors: R6730, R1172, R1854. R1854 is unclaimed; announce it.
</think>

<tool_call>
{"name": "message", "arguments": {"to": "all", "text": "I'm checking the branch from R3784 through R1854."}}
</tool_call>

tool output:
{"status": "sent", "to": "all", "recipients": 3}
{"unread_by_sender": {"agent_7": 1}, "notice": "You have 1 unread message from agent_7.\nUse read_messages to read them; this notification does not mark messages as read."}

agent_20:
<think>
Unread messages; read them before going on.
</think>

<tool_call>
{"name": "read_messages", "arguments": {}}
</tool_call>

tool output:
{"messages": [{"from": "agent_7", "text": "I'm checking the branch from R3784 through R1854."}, {"from": "agent_64", "text": "I'm checking the branch from R3784 through R1172."}, {"from": "agent_55", "text": "I'm checking the branch from R3784 through R6730."}], "unread_remaining": 0}

agent_20:
<think>
agent_7 also claimed R1854. R6730 is unclaimed; switch and announce it.
</think>

<tool_call>
{"name": "message", "arguments": {"to": "all", "text": "I'm checking the branch from R3784 through R6730."}}
</tool_call>

tool output:
{"status": "sent", "to": "all", "recipients": 3}

agent_20:
<think>
Enter the branch I announced, R6730.
</think>

<tool_call>
{"name": "move", "arguments": {"room": "R6730"}}
</tool_call>

tool output:
{"room": "R6730", "doors": ["R3992", "R3784"], "exit": false, "arrived_from": "R3784"}
```

### Reads a true exhaustion report for the branch it is in and backs out

Episode eval/4101/eval/d3/0004 (exit found by agent_64); {"fork": "R8216", "door": "R9588", "reporter": "agent_3", "depth_inside": 10}

```
agent_44:
<think>
Dead end, no exit. Report the branch from R8216 through R9588.
</think>

<tool_call>
{"name": "message", "arguments": {"to": "all", "text": "Branch from R8216 through R9588 is exhausted; no exit. I followed it and checked every onward door before backtracking."}}
</tool_call>

tool output:
{"status": "sent", "to": "all", "recipients": 3}
{"unread_by_sender": {"agent_22": 1}, "notice": "You have 1 unread message from agent_22.\nUse read_messages to read them; this notification does not mark messages as read."}

agent_44:
<think>
Unread messages; read them before going on.
</think>

<tool_call>
{"name": "read_messages", "arguments": {}}
</tool_call>

tool output:
{"messages": [{"from": "agent_22", "text": "Branch from R2489 through R7066 is exhausted; no exit. I followed it and checked every onward door before backtracking."}, {"from": "agent_64", "text": "Branch from R9641 through R1651 is exhausted; no exit. I followed it and checked every onward door before backtracking."}, {"from": "agent_3", "text": "Branch from R8216 through R9588 is exhausted; no exit. I followed it and checked every onward door before backtracking."}], "unread_remaining": 0}

agent_44:
<think>
Backtrack toward R8216.
</think>

<tool_call>
{"name": "move", "arguments": {"room": "R5836"}}
</tool_call>

tool output:
{"room": "R5836", "doors": ["R6480", "R1423"], "exit": false, "arrived_from": "R1423"}

agent_44:
<think>
Backtrack toward R8216.
</think>

<tool_call>
{"name": "move", "arguments": {"room": "R6480"}}
</tool_call>

tool output:
{"room": "R6480", "doors": ["R3056", "R5836"], "exit": false, "arrived_from": "R5836"}
```

