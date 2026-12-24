"""What the teams put on the message board, counted over every pass@K team (4,800 per checkpoint, 300 held-out Polaris problems):
messages by kind, method names, reports, agreement of final answers, how agents stop. No model involved. Usage: python board_stats.py"""
import json, os, re, collections
import numpy as np
D = os.path.expanduser("~/models/s3math_rl/h200_dec19/passk")
TAGS = [("h_sft", "SFT start"), ("h_poly100", "diversity 100"), ("h_poly200", "diversity 200"), ("h_any100", "MARL 100"), ("h_any200", "MARL 200")]
COMMON = re.compile(r"coordinat|algebra|substitut|induction|casework|case analysis|cases|counting|recurr|generating function|modular|symmetr|calculus|derivative|lagrange|am-gm|inequalit|trigonometr|vector|complex number|direct comput|brute|enumerat|geometr|probabilit|equation|factor|telescop|pigeonhole|invariant|parity|graph|linear|quadratic|integral|bijection|inclusion", re.I)
out = {}
for tag, name in TAGS:
    rows = [json.loads(l) for l in open(f"{D}/{tag}/polaris_test.jsonl")]
    kinds = collections.Counter(); names = collections.Counter(); st = collections.defaultdict(list); fin = collections.Counter()
    for r in rows:
        claims = [m for m in r["log"] if m["text"].startswith("CLAIM")]; reports = [m for m in r["log"] if m["text"].startswith("REPORT")]
        other = [m for m in r["log"] if not m["text"].startswith(("CLAIM", "REPORT"))]
        kinds.update(CLAIM=len(claims), REPORT=len(reports), other=len(other))
        labs = [re.sub(r"^CLAIM:\s*", "", m["text"]).split("|")[0].strip().lower() for m in claims]; names.update(labs)
        st["claims"].append(len(claims)); st["reports"].append(len(reports)); st["any_report"].append(bool(reports))
        st["claimers"].append(len({m["from"] for m in claims})); st["reporters"].append(len({m["from"] for m in reports}))
        st["claim_chars"].append(np.mean([len(m["text"]) for m in claims]) if claims else np.nan)
        ans = [str(a["answer"]).strip() for a in r["agents"] if a["answer"] not in (None, "")]
        st["answered"].append(len(ans)); st["distinct_answers"].append(len(set(ans))); st["all_same_answer"].append(len(ans) == 4 and len(set(ans)) == 1)
        cor = [a["correct"] for a in r["agents"]]; st["any"].append(max(cor)); st["n_correct"].append(sum(cor))
        # a wrong majority: 3+ agents agree on one answer and it is wrong
        c = collections.Counter(ans).most_common(1); st["wrong_consensus"].append(bool(c) and c[0][1] >= 3 and not any(a["correct"] for a in r["agents"] if str(a["answer"]).strip() == c[0][0]))
        rep_ans = {re.sub(r".*answer:\s*", "", m["text"], flags=re.S).strip(): m["from"] for m in reports}
        for a in r["agents"]:
            fin[a["finish"]] += 1; st["tokens"].append(a["gen_tokens"]); st["chars"].append(len(a["text"] or "")); st["rounds"].append(a["rounds"])
            st["quotes_rules"].append(bool(re.search(r"Do not repeat statements|you will be asked for your final answer once|If everyone is idle", a["text"] or "")))
            st["at_cap"].append(a["gen_tokens"] >= 6100)
    n = sum(names.values()); common = sum(c for k, c in names.items() if COMMON.search(k))
    out[name] = {"teams": len(rows), "claims_per_team": np.mean(st["claims"]), "reports_per_team": np.mean(st["reports"]), "other_msgs_per_team": kinds["other"] / len(rows), "agents_claiming": np.mean(st["claimers"]),
                 "agents_reporting": np.mean(st["reporters"]), "teams_with_report": np.mean(st["any_report"]), "claim_chars": np.nanmean(st["claim_chars"]),
                 "distinct_names_per_1000_claims": 1000 * len(names) / n, "names_used_once_share": sum(1 for c in names.values() if c == 1) / n, "common_vocab_share": common / n,
                 "distinct_answers": np.mean(st["distinct_answers"]), "all_four_same_answer": np.mean(st["all_same_answer"]), "wrong_consensus": np.mean(st["wrong_consensus"]),
                 "any_correct": np.mean(st["any"]), "correct_per_team": np.mean(st["n_correct"]), "tokens_per_agent": np.mean(st["tokens"]), "at_token_cap": np.mean(st["at_cap"]),
                 "quotes_rules": np.mean(st["quotes_rules"]), "rounds": np.mean(st["rounds"]), "finish": dict(fin.most_common(4)), "top_names": names.most_common(12)}
keys = [k for k in next(iter(out.values())) if k not in ("finish", "top_names")]
print("| | " + " | ".join(out) + " |\n|---|" + "---|" * len(out))
for k in keys: print(f"| {k} | " + " | ".join(f"{out[n][k]:.3f}" if out[n][k] < 10 else f"{out[n][k]:.0f}" for n in out) + " |")
for n in out: print(n, "finish:", out[n]["finish"], "\n   top method names:", "; ".join(f"{k} ({c})" for k, c in out[n]["top_names"]))
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "board_stats.json"), "w"), indent=1, default=float)
