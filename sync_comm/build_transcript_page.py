"""Build the transcript artifact page from transcripts.json. Usage: python build_transcript_page.py IN_JSON OUT_HTML"""
import html, json, sys

d = json.load(open(sys.argv[1]))
LABELS = {"qwen3_4b": "Qwen3-4B (post-trained)", "qwen3p5_4b": "Qwen3.5-4B (post-trained)", "qwen3p5_4b_base_nt": "Qwen3.5-4B-Base (thinking off)",
          "qwen3_4b_base": "Qwen3-4B-Base", "polyepo_500": "Poly-EPO step 500"}
PROTO = [("sync", "One synchronous round", "Think briefly, call share_strategy once, wait for everyone, see all messages, solve uniquely."),
         ("private", "Own message only (control)", "Same tool round, but the tool result shows only your own message."),
         ("sync2", "Two synchronous rounds", "After seeing the board, call share_strategy again with a final, possibly revised, strategy; then solve."),
         ("leader", "Coordinator assigns", "Agent 1 alone calls the tool with an assignment of a different approach to each of the 8 agents; everyone then solves their assignment in one turn."),
         ("insight", "Mid-solve insight", "Start solving, then call share_strategy with your approach and a concrete intermediate result; finish after seeing teammates' results."),
         ("critique", "See answers, revise", "Solve independently; then see every teammate's final answer and the opening of their solution, and revise if you now think you were wrong."),
         ("indep", "Independent (control)", "Same team framing, no tool, one turn.")]
page = {"examples": d["examples"], "protocols": d["protocols"], "labels": LABELS, "proto": PROTO}
data = json.dumps(page, ensure_ascii=False).replace("</", "<\\/").replace("\ufffd", "\\ufffd")

HTML = r"""<title>Team Transcripts</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap">
<style>
/* layout: one reading column; transcripts are stacked message rows, head-to-head cases switch by model tab */
:root{--bg:#f7f6f2;--fg:#1f2320;--muted:#6a6f68;--line:#dcdad2;--panel:#ffffff;--accent:#1f5f8b;--mark:#fff3b0;--markfg:#3d2e00;--sys:#eef1ea;--user:#e9eef5;--asst:#ffffff;--tool:#f3ecdf;--ok:#2d7f4f;--bad:#b23a3a;
 --serif:"Source Serif 4",Georgia,serif;--sans:"IBM Plex Sans",system-ui,sans-serif;--mono:"IBM Plex Mono",ui-monospace,Menlo,monospace}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#15181a;--fg:#e6e4dc;--muted:#9aa09a;--line:#33393c;--panel:#1d2124;--accent:#7fb6e0;--mark:#5a4a12;--markfg:#ffe9a0;--sys:#232a24;--user:#1f2731;--asst:#1d2124;--tool:#2c261b;--ok:#6fcf97;--bad:#e07a7a;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#15181a;--fg:#e6e4dc;--muted:#9aa09a;--line:#33393c;--panel:#1d2124;--accent:#7fb6e0;--mark:#5a4a12;--markfg:#ffe9a0;--sys:#232a24;--user:#1f2731;--asst:#1d2124;--tool:#2c261b;--ok:#6fcf97;--bad:#e07a7a;color-scheme:dark}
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
.agent{border:1px solid var(--line);border-radius:6px;background:var(--panel);margin:10px 0;min-width:0}
.agent header{display:flex;flex-wrap:wrap;gap:10px;align-items:baseline;padding:8px 12px;border-bottom:1px solid var(--line);font-size:.85rem}
.agent header b{font-size:.95rem}
.pill{padding:1px 8px;border-radius:999px;font-size:.75rem;border:1px solid var(--line)}
.pill.ok{color:var(--ok);border-color:var(--ok)}.pill.bad{color:var(--bad);border-color:var(--bad)}
.row{display:grid;grid-template-columns:120px 1fr;gap:10px;padding:8px 12px;border-bottom:1px solid var(--line)}
.row:last-child{border-bottom:0}.row .k{color:var(--muted);font-size:.8rem;padding-top:2px}
.row .v{min-width:0;white-space:pre-wrap;overflow-wrap:anywhere;font-size:.9rem}
.v.mono{font-family:var(--mono);font-size:.82rem}
mark{background:var(--mark);color:var(--markfg);padding:0 2px;border-radius:2px}
.clip{max-height:9.5em;overflow:hidden;position:relative}
.clip::after{content:"";position:absolute;inset:auto 0 0 0;height:3em;background:linear-gradient(transparent,var(--panel))}
.more{border:0;background:none;color:var(--accent);cursor:pointer;font:inherit;font-size:.85rem;padding:4px 0}
.chat{display:flex;flex-direction:column;gap:8px;margin:.5rem 0 1rem}
.msg{border-radius:8px;padding:10px 12px;min-width:0;border:1px solid var(--line)}
.msg .role{font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-bottom:4px}
.msg .body{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.9rem}
.msg.system{background:var(--sys)}.msg.user{background:var(--user)}.msg.assistant{background:var(--asst);border-left:3px solid var(--accent)}.msg.tool{background:var(--tool);font-family:var(--mono);font-size:.84rem}
.msg.note{background:none;border:1px dashed var(--line);color:var(--muted);text-align:center}
.legend{font-size:.85rem;color:var(--muted);margin:.25rem 0 1rem}
.scores{display:flex;gap:4px;flex-wrap:wrap}.scores span{width:18px;height:18px;border-radius:3px;display:inline-grid;place-items:center;font-size:.7rem;color:#fff}
@media (prefers-reduced-motion: reduce){*{transition:none!important}}
@media (max-width:560px){.row{grid-template-columns:1fr}}
</style>
<main>
<p class="eyebrow">Zero-training communication protocols, Nov 3 2026</p>
<h1>Team Transcripts</h1>
<p class="lede">Real transcripts behind two claims from the overnight eval: Qwen3-4B acknowledges that teammates chose the same method and then does not switch, while the Qwen3.5 models (base included) read the board and actually change method. Below that, the exact conversation each protocol presents to an agent, with the model's real outputs. Sentences that refer to teammates are <mark>highlighted</mark>; LaTeX is shown raw.</p>

<h2>1. Same problem, same team slot, three models</h2>
<p>Each case shows all 8 agents of the one-synchronous-round protocol on the same MATH-500 problem and team index. Pick a model, then read each agent's shared message (round 1) next to what it then did in its solution. Solutions are collapsed to their opening; expand to read the whole thing.</p>
<div id="cases"></div>

<h2>2. What the Qwen3-family base models produce</h2>
<p>For contrast, the same problem for Qwen3-4B-Base and our Poly-EPO step-500 checkpoint: tool-call-shaped text that the server parser rejects, generic messages, and solutions that drift into other text.</p>
<div id="basecases"></div>

<h2>3. What each protocol looks like to an agent</h2>
<p>Rendered from the prompt templates with the real outputs of Qwen3.5-4B on AIME25 problem 1 (bases b&gt;9 with 17_b dividing 97_b, answer 70), team 0, agent 2. Roles follow the chat template: the system turn, the user turn, the assistant's tool call, the tool result injected by the harness, and the final solution.</p>
<div class="tabs" id="ptabs" role="tablist"></div>
<p class="legend" id="pdesc"></p>
<div id="proto"></div>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const esc = s => (s ?? '').replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const REF = /[^.\n]*?(agents? \d|teammates?|all agents|other agents|every agent|most agents|several agents|distinct from|the team(?:'s)? (?:has|have|is|are|strateg|message|other)|not yet (?:taken|used|covered)|already (?:used|claimed|covered|taken)|uncovered|different (?:strategy|approach|method)|unique (?:approach|perspective|angle|solution|strategy)|shared (?:strateg|message)|my announced)[^.\n]*(?:[.\n]|$)/gi;
function hl(t){ return esc(t).replace(REF, m => '<mark>' + m + '</mark>'); }
function clipBox(inner, cls){
  const id = 'c' + Math.random().toString(36).slice(2);
  return `<div class="v ${cls||''}"><div class="clip" id="${id}">${inner}</div><button class="more" data-t="${id}">show full text</button></div>`;
}
document.addEventListener('click', e => {
  const b = e.target.closest('.more'); if (!b) return;
  const box = document.getElementById(b.dataset.t); const open = box.classList.toggle('clip');
  b.textContent = open ? 'show full text' : 'collapse';
});
function agentCard(ex, i){
  const st = ex.r1_status[i], ok = ex.correct ? ex.correct[i] : null;
  const msg = ex.msgs[i] ? hl(ex.msgs[i]) : `<i>no usable tool call (${esc(st)})</i>`;
  const raw = (!ex.msgs[i] && ex.r1_text[i]) ? `<div class="row"><div class="k">raw round-1 output</div>${clipBox(esc(ex.r1_text[i]), 'mono')}</div>` : '';
  const m1 = ex.msgs1 && ex.msgs1[i] && ex.msgs1[i] !== ex.msgs[i] ? `<div class="row"><div class="k">first message</div><div class="v">${hl(ex.msgs1[i])}</div></div>` : '';
  return `<section class="agent"><header><b>agent ${i+1}</b><span class="pill">${esc(st)}</span>${ok===null?'':`<span class="pill ${ok?'ok':'bad'}">${ok?'correct':'wrong'}</span>`}<span style="color:var(--muted)">final answer: ${esc(ex.answers[i] ?? '(none)')}</span><span style="color:var(--muted)">${esc(ex.finish[i])}</span></header>
  ${m1}<div class="row"><div class="k">shared message</div><div class="v">${msg}</div></div>${raw}
  <div class="row"><div class="k">solution</div>${clipBox(hl(ex.texts[i]))}</div></section>`;
}
function caseBlock(ex){
  const n = ex.correct ? ex.correct.filter(Boolean).length : '?';
  const tool = ex.r1_status.filter(s => s==='tool'||s==='raw_tool').length;
  return `<div class="meta">${esc(D.labels[ex.tag]||ex.tag)} · ${esc(ex.set)} #${ex.idx} team ${ex.team} · protocol: ${esc(ex.cond)} · usable tool calls ${tool}/8 · correct ${n}/8 · ground truth ${esc(String(ex.gt))}</div>` + ex.texts.map((_, i) => agentCard(ex, i)).join('');
}
// section 1: group by problem, tabs by model
const groups = {};
for (const ex of D.examples) if (['qwen3_4b','qwen3p5_4b','qwen3p5_4b_base_nt'].includes(ex.tag)) (groups[ex.set+'#'+ex.idx] ||= []).push(ex);
const order = ['math_500#455','math_500#197','math_500#388'];
const casesEl = document.getElementById('cases');
for (const key of order){
  const exs = groups[key]; if (!exs) continue;
  const wrap = document.createElement('div');
  wrap.innerHTML = `<h3>Problem ${esc(key.split('#')[1])}</h3><div class="problem">${esc(exs[0].problem)}</div><div class="tabs" role="tablist"></div><div class="body"></div>`;
  const tabs = wrap.querySelector('.tabs'), body = wrap.querySelector('.body');
  exs.forEach((ex, j) => {
    const b = document.createElement('button'); b.className = 'tab'; b.setAttribute('role','tab'); b.textContent = D.labels[ex.tag]; b.setAttribute('aria-selected', j===0);
    b.onclick = () => { tabs.querySelectorAll('.tab').forEach(t => t.setAttribute('aria-selected', t===b)); body.innerHTML = caseBlock(ex); };
    tabs.appendChild(b);
  });
  body.innerHTML = caseBlock(exs[0]);
  casesEl.appendChild(wrap);
}
// section 2: base models
const baseEl = document.getElementById('basecases');
for (const ex of D.examples) if (['qwen3_4b_base','polyepo_500'].includes(ex.tag)){
  const w = document.createElement('div'); w.innerHTML = `<h3>${esc(D.labels[ex.tag])}</h3><div class="problem">${esc(ex.problem)}</div>` + caseBlock(ex); baseEl.appendChild(w);
}
// section 3: protocols
const ptabs = document.getElementById('ptabs'), pdesc = document.getElementById('pdesc'), proto = document.getElementById('proto');
function roleClass(r){ if (r.startsWith('system')) return 'system'; if (r.startsWith('user')) return 'user'; if (r.startsWith('tool')) return 'tool'; if (r.startsWith('--')) return 'note'; return 'assistant'; }
function chat(conv){
  return '<div class="chat">' + conv.map(m => {
    const cls = roleClass(m.role); const long = (m.text||'').length > 1200;
    const body = cls==='assistant' ? hl(m.text) : esc(m.text);
    return `<div class="msg ${cls}"><div class="role">${esc(m.role)}</div>${long ? clipBox(body) : `<div class="body">${body}</div>`}</div>`;
  }).join('') + '</div>';
}
function showProto(cond){
  ptabs.querySelectorAll('.tab').forEach(t => t.setAttribute('aria-selected', t.dataset.c===cond));
  const p = D.protocols[cond], pr = D.proto.find(x => x[0]===cond);
  pdesc.textContent = pr[2];
  const tm = p.team, n = tm.correct ? tm.correct.filter(Boolean).length : '?';
  let h = `<div class="meta">Qwen3.5-4B · ${esc(tm.set)} #${tm.idx} team ${tm.team} · this team: ${n}/8 correct · answers ${esc(JSON.stringify(tm.answers))}</div>`;
  if (p.leader_conv) h += `<h3>Agent 1 (the coordinator)</h3>` + chat(p.leader_conv) + `<h3>Agent 2 (a solver)</h3>`;
  h += chat(p.conv);
  proto.innerHTML = h;
}
for (const [c, name] of D.proto){ const b = document.createElement('button'); b.className='tab'; b.setAttribute('role','tab'); b.dataset.c=c; b.textContent=name; b.onclick=()=>showProto(c); ptabs.appendChild(b); }
showProto('sync');
</script>
"""
open(sys.argv[2], "w").write(HTML.replace("__DATA__", data))
print("wrote", sys.argv[2], len(data) // 1024, "KB of data")
