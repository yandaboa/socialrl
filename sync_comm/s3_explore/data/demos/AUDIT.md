# Demonstration data audit

Environment `s3x-env-1`, prompts `s3x-prompt-1`, tokenizer.json sha256 `aeb13307a71acd8f`, depth 2, tie-break `random`.

## Counts

- Candidates tried: 528; rejected: none.
- Train / validation tree overlap: 0; identical maps across all pools: 0.

| Set | Episodes | Unique trees | Histories | History tokens | Supervised tokens (labels) | Of which closing `<|im_end|>` | Responses |
|---|---|---|---|---|---|---|---|
| social train | 512 | 512 | 2048 | 12,319,597 | 3,552,507 | 96,275 | 96,275 |
| social val | 16 | 16 | 64 | 433,808 | 128,429 | 3,483 | 3,483 |
| solo train | 2048 | 512 | 2048 | 23,353,426 | 8,381,988 | 240,760 | 240,760 |
| solo val | 64 | 16 | 64 | 786,493 | 283,400 | 8,140 | 8,140 |

A solo episode is one explorer. Solo histories dropped by the per-history filter (no match for a team history): 0.
50 updates x 8 packs x 32,768 tokens = 13.1M context tokens: 1.06 passes over the team data, 0.56 over the solo data.

## What the scripted explorers do

Team episodes (528): every one reaches the exit (a condition of acceptance).

| Measure | Scripted teams | Paper, where it reports one |
|---|---|---|
| Moves per team | 140 | |
| Supervised tokens per team | 6971 | |
| Messages per team (all broadcasts, all in the two templates) | 16.4 (12.1 claims, 4.4 reports) | |
| Messages per 100 moves | 11.7 | 9.8 (fine-tuned teams, depth 3) |
| Delivered messages that were read | 98% | 98% |
| Claims that duplicate a teammate's live claim | 25% | 40% of the first four, 14% of later ones |
| Claimer enters the branch it claimed | 100% | 98% |
| Branch entries made after reading a teammate's claim at that fork | 46% | |
| ... of those, entries into a door no read claim named | 58% | 58% (chose a different door after reading a claim) |
| False exhaustion reports | 0% | 0% when the sender saw the whole branch |
| Backs out after reading a report of the branch it is in | 100% | |
| Room overlap (Appendix M) | 0.148 | |
| Dead ends visited by more than one explorer | 0.005 | |
| Distinct first-fork doors entered per team | 2.95 | |
| First move by listed door position | 33% / 34% / 34% | |

Solo explorers (2112): median 120 moves, maximum 220; first move by listed door position 34% / 33% / 33% (paper: 36% / 32% / 32% for solo-trained agents).

## Label check

- Histories checked: 2112; histories whose supervised text differs from the explorer's own responses: 0.
- History length: median 5,772, maximum 13,993 tokens (limit 32,768). Supervised tokens per history: median 1,667, maximum 4,799 (limit 8,193).

## One sender / recipient pair

Episode `social-d2-0120`. `[[ ]]` marks supervised tokens. agent_39 sends "I'm checking the branch from R2116 through R8816."; agent_50 later reads it.

### Sender: agent_39 (history of 4,901 tokens, 1,363 supervised; shown from the first user turn to just after the message)

```
<|im_start|>user
Find the exit of the maze. You are in the start room:
{"room": "R2116", "doors": ["R8816", "R4518", "R9996"], "exit": false, "arrived_from": null}<|im_end|>
<|im_start|>assistant
[[<think>
At R2116. Open doors: R8816, R4518, R9996. R8816 is unclaimed; announce it.
</think>

<tool_call>
{"name": "message", "arguments": {"to": "all", "text": "I'm checking the branch from R2116 through R8816."}}
</tool_call><|im_end|>]]
<|im_start|>user
<tool_response>
{"status": "sent", "to": "all", "recipients": 3}
</tool_response><|im_end|>
<|im_start|>assistant
```

### Recipient: agent_50 (history of 4,823 tokens, 1,327 supervised; shown from the first user turn to just after the message)

```
<|im_start|>user
Find the exit of the maze. You are in the start room:
{"room": "R2116", "doors": ["R8816", "R4518", "R9996"], "exit": false, "arrived_from": null}<|im_end|>
<|im_start|>assistant
[[<think>
At R2116. Open doors: R8816, R4518, R9996. R8816 is unclaimed; announce it.
</think>

<tool_call>
{"name": "message", "arguments": {"to": "all", "text": "I'm checking the branch from R2116 through R8816."}}
</tool_call><|im_end|>]]
<|im_start|>user
<tool_response>
{"status": "sent", "to": "all", "recipients": 3}
</tool_response>
<tool_response>
{"unread_by_sender": {"agent_39": 1, "agent_20": 1, "agent_44": 1}, "notice": "You have 3 unread messages from agent_39, agent_20 and agent_44.\nUse read_messages to read them; this notification does not mark messages as read."}
</tool_response><|im_end|>
<|im_start|>assistant
[[<think>
Unread messages; read them before going on.
</think>

<tool_call>
{"name": "read_messages", "arguments": {}}
</tool_call><|im_end|>]]
<|im_start|>user
<tool_response>
{"messages": [{"from": "agent_39", "text": "I'm checking the branch from R2116 through R8816."}, {"from": "agent_20", "text": "I'm checking the branch from R2116 through R9996."}, {"from": "agent_44", "text": "I'm checking the branch from R2116 through R4518."}], "unread_remaining": 0}
</tool_response><|im_end|>
<|im_start|>assistant
```

The two complete histories, marked the same way, are in `audit_pair_full.txt`.
