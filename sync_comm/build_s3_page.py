"""Build the s3-harness transcript page. Usage: python build_s3_page.py S3_JSON REPORT_JSON OUT_HTML [TAG]
ASYNC_JSON from extract_async.py; REPORT_JSON from report_sync.py (metrics per model__set__cond)."""
import json, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import gen_s3 as g3

d = json.load(open(sys.argv[1]))
rep = json.load(open(sys.argv[2]))
TAG = sys.argv[4] if len(sys.argv) > 4 else "qwen3p5_4b_v019"
CONDS = [("indep", "independent"), ("s3_nocomm", "s3 prompt, messaging removed"), ("s3", "s3 harness (teams of 8)"), ("s3_n4", "s3 harness, teams of 4"), ("s3_n16", "s3 harness, teams of 16"), ("async", "our async protocol (free)"), ("async_claim", "our async + opening claim"), ("sync", "1 sync round")]
rows = []
for es, label in [("math_500", "MATH-500 (4k tokens)"), ("aime25", "AIME25 (8k tokens)")]:
    for c, cl in CONDS:
        v = rep.get(f"{TAG}__{es}__{c}")
        if v:
            g = lambda k, dg=3: ("–" if v.get(k) is None or v[k][0] != v[k][0] else f"{v[k][0]:.{dg}f}")
            rows.append({"set": label, "cond": cl, "tool": g("tool", 2), "acc": g("acc"), "pass8": g("pass8"), "maj": g("maj"), "uniq": g("uniq", 2), "set": label, "setscore": g("setscore"),
                         "len": g("len", 0), "clip": g("clip", 2), "sends": g("sends", 2), "recv": g("recv", 2), "pushes": g("pushes", 2), "waits": g("waits", 2)})
system = g3.COLLAB + "\n\n" + g3.TASK + "\n\nYou are agent_17. Your teammates: agent_4, agent_52, agent_9, agent_61, agent_33, agent_28, agent_7. Your generation allowance is 4096 tokens; your context window is 16384 tokens, including observations.\n\n" + g3.NOTIF_RULES + " " + g3.IDLE_RULES
page = {"teams": d["teams"], "stats": d["stats"], "rows": rows, "system": system, "notice": g3.notice({"agent_52": 1, "agent_9": 2}), "final": g3.FINAL_USER, "tools": g3.TOOLS}
data = json.dumps(page, ensure_ascii=False).replace("</", "<\\/").replace("\ufffd", "\\ufffd")

HTML = r"""<title>s3 Swarm Harness</title>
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
<p class="eyebrow">The s³ swarm harness (scalingswarms.com), zero training · Qwen3.5-4B · Nov 2026</p>
<h1>Qwen3.5-4B under the s³ message-passing harness</h1>
<p class="lede">Re-implementation of the harness in Appendix F/G of <em>s³: Simple Scaling of Swarms via Cooperative Multi-agent RL</em>: tools <code>message(to, text)</code>, <code>read_messages()</code>, <code>check_notifications()</code>; generation in pieces of at most 1,024 tokens; unread-count notifications (never contents) injected as tool outputs at piece boundaries; agents that end a response without a tool call go idle and are woken by new messages; when everyone is idle the harness asks each unanswered agent once for its final answer. Names are sampled from agent_1..agent_64. Below: the numbers, what an agent sees, and real teams with the message timeline and every transcript.</p>

<h2>1. Accuracy and diversity (MI355X, vLLM 0.29, same stack for every row)</h2>
<p>MATH-500 with 2 teams per problem (1 for teams of 16), AIME25 with 8 teams per problem, temperature 1. "judge clusters" = distinct solution approaches per team according to the Qwen3-4B-Instruct clustering judge used in Poly-EPO training; "set score" = the Poly-EPO objective (mean correctness × distinct clusters, averaged over 4-subsets). For the s3 rows the message columns are: messages sent, read_messages calls, notifications received, idle episodes, all per agent.</p>
<div id="table"></div>

<h2>2. What the harness looks like to an agent</h2>
<p>The system prompt (collaboration prompt, task rules, identity, allowance, notification and idleness rules), the three tools, a notification, and the final-answer request.</p>
<div class="chat" id="proto"></div>

<h2>3. Real teams</h2>
<p>Picked automatically from the MATH-500 runs by simple criteria (named on each tab). Timeline first (t = sender's generated-token count at send time), then one tab per agent. Green/red squares are per-agent correctness; the number inside is the judge cluster.</p>
<div class="tabs" id="ttabs" role="tablist"></div>
<div id="team"></div>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const REF = /(agent_\d+|teammates?'?s?|the team|everyone|nobody|claimed|already (?:taken|covered|using)|switch(?:ing|ed)? to|instead|different from|distinct from|avoid(?:ing)? duplicat\w+|I will (?:take|use|stick|try)|uncovered|not (?:yet )?covered|unread|notification|read_messages)/gi;
const hl = s => esc(s).replace(REF, m => `<mark>${m}</mark>`);
// table
const cols = [["set","set"],["cond","protocol"],["tool","agents who sent ≥1 msg"],["acc","mean@1"],["pass8","pass@N (team success)"],["maj","maj@N"],["uniq","judge clusters /N"],["setscore","set score"],["sends","msgs sent"],["recv","reads"],["pushes","notifications"],["waits","idle episodes"],["len","tokens"],["clip","allowance spent"]];
document.getElementById('table').innerHTML = `<table><thead><tr>${cols.map(c=>`<th>${c[1]}</th>`).join('')}</tr></thead><tbody>${D.rows.map(r=>`<tr>${cols.map(c=>`<td>${esc(r[c[0]])}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
// protocol
const proto = document.getElementById('proto');
proto.innerHTML = `<div class="msg system"><div class="role">system</div><div class="body">${esc(D.system)}</div></div>
<div class="msg tool"><div class="role">tools (rendered by the chat template into the system prompt)</div><div class="body">${esc(JSON.stringify(D.tools, null, 1))}</div></div>
<div class="msg user"><div class="role">user</div><div class="body">&lt;problem&gt;\n\nPlease reason step by step, and put your final answer within \\boxed{}.</div></div>
<div class="msg inbox"><div class="role">notification (appended as a tool output at the next ≤1024-token piece boundary, or with the next tool result; contents are never included)</div><div class="body">${esc(D.notice)}</div></div>
<div class="msg user"><div class="role">user (final-answer request, only for agents still without a boxed answer when the team is quiet)</div><div class="body">${esc(D.final)}</div></div>`;
// teams
const ttabs = document.getElementById('ttabs'), teamEl = document.getElementById('team');
function timeline(tm){
  const ev = [];
  tm.log.forEach(m => ev.push({t:m.t, who:m.from, kind:'send', to:m.to, text:m.text}));
  tm.agents.forEach(a => a.events.forEach(e => { if (e.type==='read') ev.push({t:e.t, who:a.name, kind:'read', n:e.n, from:e.from}); if (e.type==='idle') ev.push({t:e.t, who:a.name, kind:'idle'}); if (e.type==='wake') ev.push({t:e.t, who:a.name, kind:'wake', n:e.n}); }));
  ev.sort((a,b)=>a.t-b.t);
  return `<div class="timeline">${ev.map(e => e.kind==='send' ? `<div class="ev"><span class="t">t=${e.t}</span><span class="who">${esc(e.who)} → ${esc(e.to)}</span><span class="what">${hl(e.text)}</span></div>`
     : e.kind==='read' ? `<div class="ev wait"><span class="t">t=${e.t}</span><span class="who">${esc(e.who)}</span><span class="what">read_messages: ${e.n} message${e.n===1?'':'s'}${e.from&&e.from.length?' from '+esc(e.from.join(', ')):''}</span></div>`
     : e.kind==='idle' ? `<div class="ev wait"><span class="t">t=${e.t}</span><span class="who">${esc(e.who)}</span><span class="what">went idle (response ended without a tool call or answer)</span></div>`
     : `<div class="ev wait"><span class="t">t=${e.t}</span><span class="who">${esc(e.who)}</span><span class="what">woken by ${e.n} new message${e.n===1?'':'s'}</span></div>`).join('')}</div>`;
}
function agentChat(a){
  return `<div class="chat">${a.transcript.map(m => { const role = m.role; const body = role==='assistant' ? hl(m.content) : esc(m.content); const long = (m.content||'').length > 1200;
    const label = {assistant:'assistant', tool_call:'tool call', tool:'tool result', notification:'notification (tool output)', user:'user (final-answer request)'}[role] || role;
    const cls = role==='notification' ? 'inbox' : role;
    return `<div class="msg ${cls}"><div class="role">${label}</div><div class="body${long?' clip':''}">${body}</div>${long?'<button class="more">show all</button>':''}</div>`; }).join('')}</div>`;
}
function showTeam(k){
  const tm = D.teams[k];
  ttabs.querySelectorAll('.tab').forEach((t,i)=>t.setAttribute('aria-selected', i===k));
  const sq = tm.correct.map((c,i)=>`<span style="background:${c?'var(--ok)':'var(--bad)'}" title="${tm.agents[i].name}: ${c?'correct':'wrong'}, cluster ${tm.clusters?tm.clusters[i]:'?'}">${tm.clusters?tm.clusters[i]:''}</span>`).join('');
  teamEl.innerHTML = `<h3>${esc(tm.set)} #${tm.idx}, team ${tm.team} — ${esc(tm.why)}</h3><div class="problem">${esc(tm.problem)}</div>
   <div class="meta">ground truth <b>${esc(tm.gt)}</b> · ${tm.n_msgs} messages, ${tm.direct} addressed to a named agent, ${tm.reads} read_messages calls · distinct approaches ${tm.uniq ?? '?'}/${tm.n} · run ${esc(tm.tag)}</div>
   <div class="scores">${sq}<span style="background:none;color:var(--muted);width:auto">answers: ${tm.answers.map(a=>esc(a)).join(' · ')}</span></div>
   <h3>Message timeline (t = sender's token count)</h3>${timeline(tm)}
   <h3>Agent transcripts</h3><div class="tabs" id="atabs" role="tablist"></div><div id="achat"></div>`;
  const atabs = document.getElementById('atabs'), achat = document.getElementById('achat');
  tm.agents.forEach((a,i)=>{ const b=document.createElement('button'); b.className='tab'; b.setAttribute('role','tab'); b.textContent=`${a.name} (${tm.correct[i]?'✓':'✗'}, sent ${a.stats.n_msg}, read ${a.stats.n_read}, ${a.finish})`;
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
