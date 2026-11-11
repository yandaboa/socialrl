"""Build the async-messaging transcript page. Usage: python build_async_page.py ASYNC_JSON REPORT_JSON OUT_HTML [TAG]
ASYNC_JSON from extract_async.py; REPORT_JSON from report_sync.py (metrics per model__set__cond)."""
import json, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import gen_async as ga
from gen_sync import TEAM

d = json.load(open(sys.argv[1]))
rep = json.load(open(sys.argv[2]))
TAG = sys.argv[4] if len(sys.argv) > 4 else "qwen3p5_4b_v019"
CONDS = [("indep", "independent"), ("sync", "1 sync round"), ("insight", "mid-solve insight"), ("leader", "coordinator"), ("async", "async messaging (free)"), ("async_claim", "async + opening claim")]
rows = []
for es, label in [("math_500", "MATH-500 (4k tokens)"), ("aime25", "AIME25 (8k tokens)")]:
    for c, cl in CONDS:
        v = rep.get(f"{TAG}__{es}__{c}")
        if v:
            g = lambda k, dg=3: ("–" if v.get(k) is None or v[k][0] != v[k][0] else f"{v[k][0]:.{dg}f}")
            rows.append({"set": label, "cond": cl, "tool": g("tool", 2), "acc": g("acc"), "pass8": g("pass8"), "maj": g("maj"), "uniq": g("uniq", 2), "set": label, "setscore": g("setscore"),
                         "len": g("len", 0), "clip": g("clip", 2), "sends": g("sends", 2), "recv": g("recv", 2), "pushes": g("pushes", 2), "waits": g("waits", 2)})
page = {"teams": d["teams"], "stats": d["stats"], "rows": rows, "system": TEAM.format(i=3, n=8) + ga.ASYNC_RULES, "claim": ga.CLAIM_USER.split("\n\n", 1)[1], "tools": ga.TOOLS}
data = json.dumps(page, ensure_ascii=False).replace("</", "<\\/").replace("\ufffd", "\\ufffd")

HTML = r"""<title>Async Team Messaging</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap">
<style>
:root{--bg:#f7f6f2;--fg:#1f2320;--muted:#6a6f68;--line:#dcdad2;--panel:#ffffff;--accent:#1f5f8b;--mark:#fff3b0;--markfg:#3d2e00;--sys:#eef1ea;--user:#e9eef5;--asst:#ffffff;--tool:#f3ecdf;--inbox:#e6f0ea;--ok:#2d7f4f;--bad:#b23a3a;
 --serif:"Source Serif 4",Georgia,serif;--sans:"IBM Plex Sans",system-ui,sans-serif;--mono:"IBM Plex Mono",ui-monospace,Menlo,monospace}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#15181a;--fg:#e6e4dc;--muted:#9aa09a;--line:#33393c;--panel:#1d2124;--accent:#7fb6e0;--mark:#5a4a12;--markfg:#ffe9a0;--sys:#232a24;--user:#1f2731;--asst:#1d2124;--tool:#2c261b;--inbox:#1e2b24;--ok:#6fcf97;--bad:#e07a7a;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#15181a;--fg:#e6e4dc;--muted:#9aa09a;--line:#33393c;--panel:#1d2124;--accent:#7fb6e0;--mark:#5a4a12;--markfg:#ffe9a0;--sys:#232a24;--user:#1f2731;--asst:#1d2124;--tool:#2c261b;--inbox:#1e2b24;--ok:#6fcf97;--bad:#e07a7a;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font-family:var(--sans);line-height:1.5;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:24px 48px}
main{max-width:980px;margin:0 auto}
h1{font-family:var(--serif);font-weight:600;font-size:2rem;margin:0 0 .25rem;text-wrap:balance}
h2{font-family:var(--serif);font-weight:600;font-size:1.45rem;margin:2.5rem 0 .5rem;text-wrap:balance}
h3{font-size:1.05rem;margin:1.5rem 0 .5rem}
p{max-width:68ch}.lede{color:var(--muted);max-width:70ch}
.eyebrow{font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:.75rem 0}
.tab{border:1px solid var(--line);background:var(--panel);color:var(--fg);padding:6px 12px;border-radius:999px;cursor:pointer;font:inherit;font-size:.9rem}
.tab[aria-selected="true"]{background:var(--accent);border-color:var(--accent);color:#fff}
.tab:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.problem{font-family:var(--serif);font-size:1.05rem;border-left:3px solid var(--accent);padding:4px 12px;margin:.5rem 0 1rem;background:var(--panel)}
.meta{color:var(--muted);font-size:.85rem;margin-bottom:.5rem}
table{border-collapse:collapse;font-size:.84rem;margin:.5rem 0 1rem;max-width:100%;display:block;overflow-x:auto}
th,td{border-bottom:1px solid var(--line);padding:5px 8px;text-align:right;white-space:nowrap}th{color:var(--muted);font-weight:500}td:first-child,th:first-child,td:nth-child(2),th:nth-child(2){text-align:left}
.timeline{border:1px solid var(--line);border-radius:6px;background:var(--panel);margin:.5rem 0 1rem}
.ev{display:grid;grid-template-columns:64px 90px 1fr;gap:10px;padding:6px 12px;border-bottom:1px solid var(--line);font-size:.88rem}
.ev:last-child{border-bottom:0}.ev .t{font-family:var(--mono);font-size:.78rem;color:var(--muted)}.ev .who{font-weight:600}.ev .what{white-space:pre-wrap;overflow-wrap:anywhere;min-width:0}
.ev.wait{color:var(--muted)}
.scores{display:flex;gap:4px;flex-wrap:wrap;align-items:center}.scores span{width:22px;height:22px;border-radius:3px;display:inline-grid;place-items:center;font-size:.72rem;color:#fff}
.chat{display:flex;flex-direction:column;gap:8px;margin:.5rem 0 1rem}
.msg{border-radius:8px;padding:10px 12px;min-width:0;border:1px solid var(--line)}
.msg .role{font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-bottom:4px}
.msg .body{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.9rem}
.msg.system{background:var(--sys)}.msg.user{background:var(--user)}.msg.assistant{background:var(--asst);border-left:3px solid var(--accent)}
.msg.tool_call,.msg.tool{background:var(--tool);font-family:var(--mono);font-size:.84rem}.msg.inbox{background:var(--inbox);font-family:var(--mono);font-size:.84rem;border-left:3px solid var(--ok)}
.clip{max-height:14em;overflow:hidden;position:relative}.clip::after{content:"";position:absolute;inset:auto 0 0 0;height:3em;background:linear-gradient(transparent,var(--panel))}
.more{border:0;background:none;color:var(--accent);cursor:pointer;font:inherit;font-size:.85rem;padding:4px 0}
mark{background:var(--mark);color:var(--markfg);padding:0 2px;border-radius:2px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font-family:var(--mono);font-size:.82rem;background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px}
@media (prefers-reduced-motion: reduce){*{transition:none!important}}
</style>
<main>
<p class="eyebrow">Asynchronous agent-to-agent messaging, zero training · Qwen3.5-4B · Nov 5 2026</p>
<h1>What eight agents say to each other when nobody schedules the conversation</h1>
<p class="lede">Each agent solves the same problem as a stream of tokens. At any point it can call <code>send_message</code>, <code>check_inbox</code> or <code>wait_for_messages</code>; messages addressed to it are also pushed into its context at the next paragraph break. Time is the agent's own token count. Below: the numbers, then real teams with the full message timeline and every agent's transcript.</p>

<h2>1. Effect on the team (MI355X, vLLM 0.19, same stack for every row)</h2>
<p>Teams of 8, temperature 1. "judge clusters" = distinct solution approaches per team according to the Qwen3-4B-Instruct clustering judge used in training; "set score" = the Poly-EPO objective (mean correctness × distinct clusters, averaged over 4-subsets). Message columns are per agent.</p>
<div id="table"></div>

<h2>2. What the protocol looks like to an agent</h2>
<p>The system prompt (agent 3 of 8) and the three tools. In the free condition the user turn is just the problem; the claim condition appends one sentence.</p>
<div class="chat" id="proto"></div>

<h2>3. Real teams</h2>
<p>Picked automatically from the MATH-500 runs by simple criteria (named on each tab). Timeline first, then one tab per agent. Green/red squares are per-agent correctness; the number inside is the judge cluster.</p>
<div class="tabs" id="ttabs" role="tablist"></div>
<div id="team"></div>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const REF = /(agents?\s*\d+(?:\s*(?:,|and|&|\/)\s*\d+)*|teammates?'?s?|the team|everyone|nobody|claimed|already (?:taken|covered|using)|switch(?:ing|ed)? to|instead|different from|distinct from|avoid(?:ing)? duplicat\w+|I will (?:take|use|stick)|uncovered|not (?:yet )?covered)/gi;
const hl = s => esc(s).replace(REF, m => `<mark>${m}</mark>`);
// table
const cols = [["set","set"],["cond","protocol"],["tool","agents who sent ≥1 msg"],["acc","mean@1"],["pass8","pass@8"],["maj","maj@8"],["uniq","judge clusters /8"],["setscore","set score"],["sends","msgs sent"],["recv","msgs received"],["pushes","interrupted"],["waits","waits"],["len","tokens"],["clip","cut off"]];
document.getElementById('table').innerHTML = `<table><thead><tr>${cols.map(c=>`<th>${c[1]}</th>`).join('')}</tr></thead><tbody>${D.rows.map(r=>`<tr>${cols.map(c=>`<td>${esc(r[c[0]])}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
// protocol
const proto = document.getElementById('proto');
proto.innerHTML = `<div class="msg system"><div class="role">system</div><div class="body">${esc(D.system)}</div></div>
<div class="msg tool"><div class="role">tools (rendered by the chat template into the system prompt)</div><div class="body">${esc(JSON.stringify(D.tools, null, 1))}</div></div>
<div class="msg user"><div class="role">user (free condition)</div><div class="body">&lt;problem&gt;\n\nPlease reason step by step, and put your final answer within \\boxed{}.</div></div>
<div class="msg user"><div class="role">user (claim condition)</div><div class="body">&lt;problem&gt;\n\n${esc(D.claim)}</div></div>
<div class="msg inbox"><div class="role">pushed inbox block (appears inside the agent's own running text, between paragraphs)</div><div class="body">&lt;tool_response&gt;\nInbox (2 new messages):\n[agent 5 → all]: ...\n[agent 2 → you]: ...\n&lt;/tool_response&gt;</div></div>`;
// teams
const ttabs = document.getElementById('ttabs'), teamEl = document.getElementById('team');
function timeline(tm){
  const ev = [];
  tm.agents.forEach((a, i) => a.events.forEach(e => { if (e.type==='send' && e.text) ev.push({t:e.t, i:i+1, kind:'send', to:e.to, text:e.text}); if (e.type==='wait') ev.push({t:e.t, i:i+1, kind:'wait', n:e.n}); if (e.type==='end') ev.push({t:e.t, i:i+1, kind:'end', fin:e.finish}); }));
  ev.sort((a,b)=>a.t-b.t || a.i-b.i);
  return `<div class="timeline">${ev.map(e => e.kind==='send' ? `<div class="ev"><span class="t">t=${e.t}</span><span class="who">agent ${e.i} → ${e.to? e.to.join(','):'all'}</span><span class="what">${hl(e.text)}</span></div>`
     : e.kind==='wait' ? `<div class="ev wait"><span class="t">t=${e.t}</span><span class="who">agent ${e.i}</span><span class="what">waited for messages (${e.n} arrived)</span></div>`
     : `<div class="ev wait"><span class="t">t=${e.t}</span><span class="who">agent ${e.i}</span><span class="what">finished (${e.fin})</span></div>`).join('')}</div>`;
}
function agentChat(a){
  return `<div class="chat">${a.transcript.map(m => { const role = m.role; const body = role==='assistant' ? hl(m.content) : esc(m.content); const long = (m.content||'').length > 1200;
    return `<div class="msg ${role}"><div class="role">${role==='inbox'?'pushed inbox (inline)':role==='tool_call'?'tool call':role==='tool'?'tool result':role}</div><div class="body${long?' clip':''}">${body}</div>${long?'<button class="more">show all</button>':''}</div>`; }).join('')}</div>`;
}
function showTeam(k){
  const tm = D.teams[k];
  ttabs.querySelectorAll('.tab').forEach((t,i)=>t.setAttribute('aria-selected', i===k));
  const sq = tm.correct.map((c,i)=>`<span style="background:${c?'var(--ok)':'var(--bad)'}" title="agent ${i+1}: ${c?'correct':'wrong'}, cluster ${tm.clusters?tm.clusters[i]:'?'}">${tm.clusters?tm.clusters[i]:''}</span>`).join('');
  teamEl.innerHTML = `<h3>${esc(tm.set)} #${tm.idx}, team ${tm.team} — ${esc(tm.why)}</h3><div class="problem">${esc(tm.problem)}</div>
   <div class="meta">ground truth <b>${esc(tm.gt)}</b> · ${tm.n_msgs} messages, ${tm.targeted} addressed to specific agents · distinct approaches ${tm.uniq ?? '?'}/8 · run ${esc(tm.tag)}</div>
   <div class="scores">${sq}<span style="background:none;color:var(--muted);width:auto">answers: ${tm.answers.map(a=>esc(a)).join(' · ')}</span></div>
   <h3>Message timeline (t = sender's token count)</h3>${timeline(tm)}
   <h3>Agent transcripts</h3><div class="tabs" id="atabs" role="tablist"></div><div id="achat"></div>`;
  const atabs = document.getElementById('atabs'), achat = document.getElementById('achat');
  tm.agents.forEach((a,i)=>{ const b=document.createElement('button'); b.className='tab'; b.setAttribute('role','tab'); b.textContent=`agent ${i+1} (${tm.correct[i]?'✓':'✗'}, sent ${a.n_send}, got ${a.n_recv})`;
    b.onclick=()=>{ atabs.querySelectorAll('.tab').forEach(t=>t.setAttribute('aria-selected', t===b)); achat.innerHTML = agentChat(a); }; atabs.appendChild(b); });
  atabs.firstChild.click();
}
D.teams.forEach((tm,k)=>{ const b=document.createElement('button'); b.className='tab'; b.setAttribute('role','tab'); b.textContent=`${tm.why} (#${tm.idx})`; b.onclick=()=>showTeam(k); ttabs.appendChild(b); });
if (D.teams.length) showTeam(0);
document.addEventListener('click', e => { if (e.target.classList.contains('more')) { const c = e.target.previousElementSibling; c.classList.toggle('clip'); e.target.textContent = c.classList.contains('clip') ? 'show all' : 'collapse'; } });
</script>
"""
open(sys.argv[3], "w").write(HTML.replace("__DATA__", data))
print("wrote", sys.argv[3])
