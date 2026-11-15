/* s-agents.js: Settings, Agents, and one agent opened in the drawer (contract 3.13 to 3.18). Package agents of wave 4.
   Reads PD.agents (order, behind, by, buttons), PD.path and PD.pathBeside, PD.as_of, PD.settings.controls, PD.insights and PD.sets,
   and the texts beside the page (P.text). Gives openAgent, which a row and the address agent-<key> open, and agentBlock and
   agentsNeed, which Home draws.
   It writes through the store only. Run it now is a press of the agent's run action, in the store's form, with args {}. Its timer is
   a switch change (store map row 27). Teach it is a part change, P.save('part', id, { words }), which keeps the tagged lines that
   wait on that part, and takes once the words Teach it for good carries (teach-carry:<agent>). A finding's Build these builds its set
   as Home does, and its other buttons are the presses Insights makes, under the same keys: run:mail and do:<finding id>. A state the
   build worked out (Late, Needs setup) says it was true as of the build. */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const esc = P.esc, ui = P.ui, PD = P.d || {};
const obj = x => (x && typeof x === 'object' && !Array.isArray(x)) ? x : {};
const arr = x => (Array.isArray(x) ? x : []);
const A = () => obj(PD.agents);
const by = k => obj(obj(A().by)[k]);
const stop = s => { s = String(s == null ? '' : s).trim(); return !s || /[.!?]$/.test(s) ? s : s + '.'; };
const quiet = (label, act, data) => ui.button(label, act, 'quiet', data);
const cap = s => (s ? `<p class="cap">${esc(s)}</p>` : '');

const my = { text: {}, part: {}, carried: {}, n: 0, set: {} };
P.on('ag-text', d => { my.text[d.k] = !my.text[d.k]; P.render(); });

/* ---------- where a button sits: the tab and section of config/agents.toml, named as the side bar names them ---------- */
function placeOf(tab, section) {
  const t = P.tabs().find(x => x.key === tab), s = t ? t.sections.find(x => x.key === section) : null;
  return s ? { tab, section, words: `${t.label}, ${s.label}` } : null;
}
const placeLink = p => (p ? `<a class="ag-place" href="${esc(P.href(p.tab, p.section))}">${esc(p.words)}</a>` : '');

/* ---------- the state of a save, as the store reads it (P.saveState), drawn as the one tag of the page ---------- */
const SAVE_TAG = { waiting: 'saved', applied: 'applied', unchanged: 'unchanged', refused: 'refused', told: 'told' };
const saveTag = st => (obj(st).bad ? cap(st.line) : SAVE_TAG[obj(st).state]
  ? ui.stateTag({ kind: 'save', state: SAVE_TAG[st.state], kept: true, undo: false, said: st.line, word: st.tag, reason: st.line }) : '');

/* ---------- Run it now: the agent's run action, pressed in the store's form with args {} ---------- */
const BUSY = ['waiting', 'running', 'held'];
function runOf(a) {
  const b = obj(a.button);
  if (!b.act) return null;
  const p = arr(a.press).find(x => x && x.id === b.act);
  return { act: String(b.act), label: String(b.label || 'Run it now'), chrome: !!(p ? p.chrome : a.chrome) };
}
const runState = a => { const r = runOf(a); return r ? obj(P.pressState(r.act, {})) : { state: 'none' }; };
/* the button, off while its press waits, runs or is held. While the agent cannot run (a.waits: the mail read before Gmail is linked), it
   gives way to that line, which waitLine draws where the button would be (T27 session 2). */
const waitLine = (a, tag) => (a.waits ? `<${tag || 'p'} class="cap ag-wait">${esc(a.waits)}</${tag || 'p'}>` : '');
function runBtn(a) {
  const r = runOf(a);
  if (!r || a.waits) return '';
  return ui.button(r.label, 'ag-run', 'outline', { agent: a.key, disabled: BUSY.includes(runState(a).state) || undefined });
}
/* its tag: Waiting for Claude with Undo, Running, Done, Failed or Refused with Press again. A press that was not saved says why. */
function runTag(a) {
  if (!runOf(a)) return '';
  const st = runState(a);
  if (st.bad) return `<span class="cap ag-bad">${esc(st.line)}</span>`;
  if (!st.state || st.state === 'none') return '';
  return ui.stateTag({ kind: 'press', state: st.state, key: st.undo ? st.id : '', undo: !!st.undo, result: st.line, reason: st.line,
    over: !!st.over, chrome: !!st.chrome, again: { act: 'ag-run', data: { agent: a.key } } });
}
/* the line under it while it waits or runs: what starts Claude, or since when it runs */
const runLine = a => { const st = runState(a); return ['waiting', 'running'].includes(st.state) && st.line ? `<p class="cap how-run">${esc(st.line)}</p>` : ''; };
P.on('ag-run', d => {
  const a = by(d.agent), r = runOf(a);
  if (!r) return;
  const body = P.press(r.act, {}, []);
  if (body) P.note(`${r.label}: ${a.name}. Waiting for Claude.`, { undo: body.id, sub: P.howRunOf([r.act], r.chrome) });
});

/* ---------- one count of agents, the same on Home and on Settings ---------- */
const order = () => arr(A().order).map(by).filter(x => x.key);
const helpers = () => arr(A().behind).map(by).filter(x => x.key);
const countLine = () => { const n = order().length; return `${P.plural(n, 'agent')} ${n === 1 ? 'works' : 'work'} on your search.`; };
/* the agents that work behind the others, in the background: named by what they do, never as helpers */
const helpersLine = () => { const n = helpers().length; return `${n} more ${n === 1 ? 'works' : 'work'} in the background.`; };
/* the presses of its buttons that wait for Claude or run now, from Claude's work */
const actsOf = a => arr(a.press).map(b => String(obj(b).id || '')).filter(Boolean);
function inHand(a) {
  const mine = actsOf(a);
  return typeof P.work !== 'function' ? 0 : arr(obj(P.work()).groups).filter(g => mine.includes(g.action)).reduce((n, g) => n + (Number(g.n) || 0), 0);
}

/* ---------- how it stands, in one line ---------- */
/* Late and Needs setup were worked out when the page was built. Late says so, since the timer may have run since (plan 3, row 14).
   A setup step he ticked is his word that it is done, until a chat checks it. edge is the colour of its row: you when it needs a look.
   Who needs a look is the build's one flag (a.look: late, or a step it waits on now), less a step he ticked: Home and the list count
   the same agents. stepOf is the step it waits on now, the first the build tagged Not done, never an optional one. Its row names that
   step, else the optional card the build marks as holding it (holds: the card that adds Chrome, K3 of T27 session 5). */
const stepOf = a => arr(a.setup).find(x => x && x.step && x.tag === 'Not done') || null;
const ticked = a => !!stepOf(a) && P.saveState('setup', stepOf(a).step).state === 'waiting';
const looks = a => !!a.look && !(a.state !== 'Late' && ticked(a));
/* its last run, or since when it runs: its Run it now running now (P.pressState), else the build's fact, which reads Running since <time>
   for a run that ran at the build (page_system._since), with no Last before it */
function lastOf(a) {
  const st = runState(a), fact = stop(a.fact);
  if (st.state === 'running' && st.line) return stop(st.line);
  return !fact ? '' : /^Running since /.test(fact) ? fact : `Last: ${fact}`;
}
function standOf(a) {
  const s = String(a.state || ''), step = stepOf(a) || arr(a.setup).find(x => x && x.holds) || null, last = lastOf(a);
  if (s === 'Late') return { edge: looks(a) ? 'you' : '', html: `${ui.stateWord(PD.as_of ? `Late as of ${PD.as_of}.` : 'Late.', 'you')}${last ? ` <span class="ag-fact">${esc(last)}</span>` : ''}` };
  if (s === 'Needs setup' && step) {
    const did = ticked(a), you = looks(a) ? 'you' : '';
    /* the line of what it waits for (a.waits, drawn after this) already names the step, so the step is said once (G3, T27 session 2) */
    const named = !did && !!a.waits && !!step.name && String(a.waits).includes(String(step.name));
    return { edge: you, html: `${ui.stateWord('Needs setup.', you)}${named ? '' : ` ${esc(did ? 'You said its setup step is done.' : stop(step.name))}`}` };
  }
  /* one with no timer of its own (no switch, as page_system writes it when it has no job) says how it starts in place of a bare On */
  if (s === 'On' && a.plan && a.switch == null && !a.switchControl) return { edge: '', html: `${ui.stateWord(stop(a.plan))}${last ? ` <span class="ag-plan">${esc(last)}</span>` : ''}` };
  const bits = [a.plan ? stop(a.plan) : '', last].filter(Boolean).join(' ');
  return { edge: '', html: `${ui.stateWord(bits ? stop(s) : s)}${bits ? ` <span class="ag-plan">${esc(bits)}</span>` : ''}` };
}

/* ---------- its timer: the one switch of its control in Controls, so one switch has two doors (contract 3.16) ---------- */
const ctrlOf = a => arr(obj(PD.settings).controls).find(c => c && a.switchControl && c.key === a.switchControl) || null;
const timerKey = a => { const s = arr(obj(ctrlOf(a)).switches); return s.length === 1 ? String(s[0]) : ''; };
/* on as he asked while his change waits or was applied after the build, else as the file held it at the build */
function timerOn(a) {
  const k = timerKey(a), d = k ? obj(P.store.saved('switch', k)) : {};
  return k && ['waiting', 'applied', 'unchanged'].includes(P.saveState('switch', k).state) && typeof d.value === 'string' ? d.value === 'true' : !!obj(ctrlOf(a)).on;
}
const switchOf = (a, words) => { const on = timerOn(a); return timerKey(a) ? ui.sw(words ? (on ? 'On' : 'Off') : '', on, 'ag-switch', { key: a.key, 'aria-label': `${a.name}, its timer` }) : ''; };
P.on('ag-switch', d => {
  const a = by(d.key), k = timerKey(a), on = !timerOn(a);
  if (k && P.save('switch', k, { value: on ? 'true' : 'false' })) P.note(`${a.name}, its timer: ${on ? 'On' : 'Off'}. ${P.keptSay}.`);
});

/* ---------- one agent as a row: on Settings, Agents, and in Home's block (o.home, where no timer is switched) ---------- */
/* a new time for the press timer reaches it once Set it up for me runs again in a chat in the Claude app (interface 3 of T27 session 5):
   its row offers that press as Settings, Setup draws it, with the line of how the new time gets there */
const retimeBtn = a => (a.retime && P.provided('timerBtn') ? P.call('timerBtn', a.retime.label, a.retime.job) : '');
function rowOf(a, o) {
  o = obj(o);
  const st = standOf(a), n = inHand(a), stack = P.phone() || P.mid(), sw = o.home ? '' : switchOf(a), btn = runBtn(a) || retimeBtn(a), tag = runTag(a);
  const say = `<span class="ag-say">${st.html}${n ? ` ${ui.go(`${n} in Claude's work`, 'home', 'work')}` : ''}</span>${tag}${waitLine(a, 'span')}` +
    waitLine({ waits: btn && a.retime ? a.retime.line : '' }, 'span');
  const edge = n ? 'claude' : st.edge;
  const open = `<a class="ag-open" href="${esc(P.href(P.at.tab, P.at.section, 'agent-' + a.key))}"><span class="ag-name">${esc(a.name)}</span> <span class="ag-does">${esc(a.does || '')}</span></a>`;
  const go = '<span class="row-go" aria-hidden="true"></span>';
  const head = `<div class="ag-row${o.home ? ' ag-home' : ''}${stack ? ' ag-stack' : ''}${edge ? ' ' + ui.edge(edge) : ''}" data-act="open-agent" data-key="${esc(a.key)}">`;
  if (!stack) return `${head}${open}<div class="ag-l2">${say}</div>${o.home ? '' : `<span class="ag-sw">${sw}</span>`}<span class="ag-btn">${btn}</span>${go}</div>`;
  return `${head}${open}${go}<div class="ag-l2">${say}</div>${sw || btn ? `<div class="ag-act"><span class="ag-right">${sw}${btn}</span></div>` : ''}</div>`;
}

/* ---------- the list ---------- */
/* the order they work in, from PD.path: each agent a door to itself under the name the data gives it, with what it hands the next as
   a whole line that names the next of the path ("Gives Judge a found role."), the last what it leaves him, and the ones beside them */
function pathBox() {
  const path = arr(PD.path).filter(s => s && by(s.agent).key), name = s => s.name || by(s.agent).name;
  const gives = (s, i) => (!s.hands ? '' : path[i + 1] ? `Gives ${name(path[i + 1])} ${s.hands}.` : `Leaves ${String(s.hands).replace(/^you, /, 'you ')}.`);
  const steps = path.map((s, i) => ({ key: s.agent, name: name(s), href: P.href(P.at.tab, P.at.section, 'agent-' + s.agent), sub: gives(s, i) }));
  if (!steps.length) return '';
  const beside = arr(PD.pathBeside).map(by).filter(x => x.key);
  return `<div class="ag-way">${ui.path({ cap: 'The order they work in', steps })}` +
    `${beside.length ? `<div class="ag-beside"><span class="cap">Beside them</span>${beside.map(x => ui.agentName(x.key, x.name)).join('')}</div>` : ''}</div>`;
}
/* one button that starts an agent, with what it does, what it uses (usage_facts.USES) and, on a press no timer runs, why a chat runs it,
   and where it sits, and in the list of every button the agent it starts. BY_WHAT is usage_facts.BY_WHAT, said once where they list. */
const BY_WHAT = 'The line under each press comes from what it does, not from a measure.';
const buttonRow = (b, who) => `<div class="swrow ag-press"><div><strong>${esc(b.label)}</strong>${b.does ? `<span class="cap">${esc(b.does)}</span>` : ''}` +
  `${b.uses ? `<span class="cap ag-uses">${esc(b.uses)}</span>` : ''}${b.whyChat ? `<span class="cap ag-why">${esc(b.whyChat)}</span>` : ''}` +
  `<span class="cap ag-where">${placeLink(placeOf(b.tab, b.section))}${who ? ` ${who}` : ''}</span></div>${b.chrome ? `<span class="btns">${ui.mark('Needs Chrome')}</span>` : ''}</div>`;
function drawAgents() {
  const rows = order().map(x => rowOf(x)).join(''), behind = helpers();
  const buttons = arr(A().buttons).filter(b => b && b.label);
  const every = buttons.map(b => buttonRow(b, b.agent && by(b.agent).key ? ui.agentName(b.agent, b.agentName || by(b.agent).name) : '')).join('');
  const list = `<div class="card ag-list">${rows || ui.empty('No agent yet.')}</div>` +
    (behind.length ? ui.fold(helpersLine(), `<div class="ag-list ag-behind">${behind.map(x => rowOf(x)).join('')}</div>`, { k: 'ag-behind', card: true }) : '') +
    (every ? ui.fold(`Every button (${buttons.length})`, `${cap(BY_WHAT)}<div class="ag-buttons">${every}</div>`, { k: 'ag-every', card: true }) : '');
  return ui.sec('Agents', pathBox() + list, { cap: rows ? `${countLine()} Open one to teach it, switch it or set it up.` : '' });
}

/* ---------- Home's block: Agents ---------- */
/* The ones with work in hand or that need a look from him, helpers among them, each as the row Settings draws, in one list, then one
   line for the rest, so the two add up to the one count. A helper shows only when it has work in hand or needs a look. */
const wants = a => inHand(a) > 0 || looks(a);
function agentBlock() {
  const all = order();
  if (!all.length) return '';
  const mine = all.filter(wants), k = all.length - mine.length, shown = mine.concat(helpers().filter(wants));
  const rest = !mine.length ? 'None of them has anything in hand.' : k === 1 ? 'The other one has nothing in hand.' : k > 1 ? `The other ${k} have nothing in hand.` : '';
  return `<div class="ag-block"><h3>Agents</h3><p class="cap">${esc(countLine())}</p>` +
    `${shown.length ? `<div class="card ag-list ag-brows">${shown.map(x => rowOf(x, { home: true })).join('')}</div>` : ''}` +
    `<p class="cap ag-brest"><span>${esc(rest)}</span>${ui.go('All agents', 'settings', 'agents')}</p></div>`;
}
P.provide('agentBlock', agentBlock);
/* Home, Today: the agents that wait on him, helpers among them, as names: { n, late: [names], setup: [names] } */
function agentsNeed() {
  const all = order().concat(helpers()).filter(a => !inHand(a) && looks(a));
  const late = all.filter(a => a.state === 'Late'), setup = all.filter(a => a.state !== 'Late');
  return { n: all.length, late: late.map(a => a.name), setup: setup.map(a => a.name) };
}
P.provide('agentsNeed', agentsNeed);

/* ---------- one agent opened: Teach it ---------- */
/* His words go on one part of the agent. With several parts he picks one first. A part changed on Profile (canon, his profile) is
   changed there, so it is a door and not a box. Under the box, each part's own words and their state: Saved, waiting for Claude
   while they wait, Applied on <day> once applied, and never the lines another box saved on the same part (ruling 15). */
const onProfile = p => p.edit === 'profile';
const teachParts = a => arr(a.parts).filter(p => p && p.key && !onProfile(p));
const pickOf = a => { const ps = teachParts(a); return ps.length === 1 ? ps[0].key : ps.some(p => p.key === my.part[a.key]) ? my.part[a.key] : ''; };
const TEACH_SAY = 'Say in your words what it should do differently.', CARRY_SAY = 'From your words for one press. Save keeps them for every press.';
/* the line beside Save while it cannot write (P.ui.save): a part to pick first, then his words */
const PICK_PART = 'Pick where your words go first.', TEACH_FIRST = 'Write what it should do differently first.';
/* Teach it for good (core's teach-carry): the words he wrote for one press wait under teach-carry:<agent>. Opening the agent takes them
   once into its Teach it box, after any words he already typed there, and opens Teach it. */
function carry(key) {
  const w = P.kept('teach-carry:' + key).trim(), box = 'ag-teach-' + key, had = P.kept(box).trim();
  if (!w || !teachParts(by(key)).length) return;
  P.keep('teach-carry:' + key, '');
  if (!had.includes(w)) P.keep(box, had ? `${had}\n${w}` : w);
  my.carried[key] = true;
  P.fold('ag-r-teach-' + key, true);
}
function teachBody(a) {
  const ps = teachParts(a), prof = arr(a.parts).filter(p => p && p.key && onProfile(p));
  const pick = pickOf(a), one = ps.find(p => p.key === pick), box = 'ag-teach-' + a.key;
  const picks = ps.length > 1 ? `<div class="ag-pick"><span class="cap">Where your words go</span><div class="picks ag-parts">${ps.map(p =>
    `<button type="button" class="btn" aria-pressed="${p.key === pick}" data-act="ag-part" data-agent="${esc(a.key)}" data-key="${esc(p.key)}">${esc(p.name)}</button>`).join('')}</div></div>` : '';
  const say = (one && one.teach) || TEACH_SAY, from = my.carried[a.key] && P.kept(box).trim() ? cap(CARRY_SAY) : '';
  const form = ps.length ? `${picks}${from}<label class="field"><span class="cap">${esc(say)}</span><textarea rows="3" data-keep="${esc(box)}" aria-label="${esc(`${a.name}: ${say}`)}"></textarea></label>` +
    `<div class="btns">${ui.save({ act: 'ag-teach', data: { agent: a.key }, need: pick ? '' : PICK_PART, box, empty: TEACH_FIRST })}</div>` : '';
  const said = ps.map(p => { const t = ui.pressTag(`teach:${a.key}:${p.key}`); return t ? `<div class="ag-said"><strong>${esc(p.name)}</strong>${t}</div>` : ''; }).join('');
  const door = prof.length ? `<div class="swrow"><div><strong>${esc(prof.map(p => p.name).join(', '))}</strong><span class="cap">Change it on your Profile.</span></div>` +
    `<span class="btns">${ui.go('Open Facts and stories', 'profile', 'facts')}</span></div>` : '';
  return form + (said ? `<div class="ag-kept">${said}</div>` : '') + door;
}
P.on('ag-part', d => { my.part[d.agent] = d.key; P.render(); });
P.on('ag-teach', d => {
  const a = by(d.agent), part = pickOf(a), box = 'ag-teach-' + d.agent, words = P.kept(box).trim();
  if (!part || !words) return;   /* its Save is off until both are there, with the line of what is missing beside it */
  if (P.save('part', part, { words })) {
    P.keep(box, '');
    my.carried[d.agent] = false;
    P.note(`${P.keptSay}.`, { sub: 'Claude reads it when you start a new chat in your job search folder.' });
  }
});

/* ---------- one agent opened: the other rows ---------- */
/* Control it: its timer, and the controls that steer it with their value now, each changed in Controls */
function controlBody(a) {
  const k = timerKey(a);
  const timer = k ? `<div class="ag-ctl"><div class="ag-ctl-h"><strong>Its timer</strong><span class="btns">${saveTag(P.saveState('switch', k))}${switchOf(a, true)}</span></div></div>` : '';
  return timer + arr(a.controls).filter(c => c && c.name && c.control !== a.switchControl).map(c => `<div class="ag-ctl"><div class="ag-ctl-h">` +
    `<span><strong>${esc(c.name)}</strong>${c.value ? ` <span class="num">${esc(c.value)}</span>` : ''}</span>${ui.go('Change it in Controls', 'settings', 'controls')}</div></div>`).join('');
}
/* Set it up: each step it needs, with his tick when he gave one. The step itself is done in Setup. */
const setupBody = a => arr(a.setup).filter(s => s && s.name).map(s => {
  const st = s.step ? P.saveState('setup', s.step) : null;
  const tag = s.tag === 'Optional' ? cap('Optional') : ui.stateWord(s.tag || 'Not done', 'you');   /* an optional step is not his to do */
  return `<div class="swrow ag-set"><div><strong>${esc(s.name)}</strong>${saveTag(st) || tag}</div><span class="btns">${ui.go('Open in Setup', 'settings', 'setup')}</span></div>`;
}).join('');
/* What it knows: its instructions, each opened in place from the texts beside the page, what it uses and its limits */
const textBody = key => {
  const t = P.text(key);
  if (t === undefined) return cap('Loading the text.');
  if (t === null) return cap(P.textFailed() ? 'The text did not load. Reload the page.' : 'Its text is not on this page.');
  return `${cap('Written for Claude. It holds codes and file names.')}<div class="filetext ag-text">${esc(t)}</div>`;
};
function knowsBody(a) {
  const k = obj(a.knows), tools = arr(k.tools).filter(Boolean), limits = arr(k.limits).map(l => obj(l).text).filter(Boolean);
  const files = arr(k.instructions).filter(t => t && t.name).map((t, i) => {
    const id = `${a.key}-${i}`, open = !!my.text[id];
    return `<div class="swrow"><div><span>${esc(t.name)}</span></div><span class="btns">${t.text ? quiet(open ? 'Close it' : 'Read it', 'ag-text', { k: id }) : ''}</span></div>${open && t.text ? textBody(t.text) : ''}`;
  }).join('');
  return (files ? `<h3>Its instructions</h3><div class="ag-in">${files}</div>` : '') + (tools.length ? `<h3>What it uses</h3>${cap(tools.join(', ') + '.')}` : '') +
    (limits.length ? `<h3>Its limits</h3>${cap(limits.map(stop).join(' '))}` : '');
}
/* What you can press: each button that starts it, and where it sits on the page */
const pressBody = a => { const l = arr(a.press).filter(b => b && b.label).map(b => buttonRow(b, '')).join(''); return l && cap(BY_WHAT) + l; };

/* Its chats: the chats its card carries (chats of config/agents.toml, through page_system), each where it opens, and the button
   that opens it here when it can open now. CHAT holds the words of each kind of chat the page has. */
const CHAT = {
  role: { name: 'Ask about this role', does: "Answers from one role's record and your rules.", tab: 'applications', section: 'all', on: 'On each role you open' },
  coach: { name: 'Ask the coach', does: 'Answers about one interview from its record and your rules.', tab: 'interviews', section: 'open', on: 'On each interview' },
  search: { name: 'Ask about my search', does: 'Answers from your advice, your roles and your rules.', tab: 'home', section: 'today', on: 'On Home' },
};
const coachId = () => { const r = arr(obj(PD.interviews).open).find(x => x && P.role(x.id)); return r ? String(r.id) : ''; };
const roleId = () => { const b = P.drawer.beneath(); return b && b.kind === 'role' && P.role(b.id) ? String(b.id) : ''; };
const chatId = kind => (kind === 'coach' ? coachId() : kind === 'role' ? roleId() : '');
const chatsOf = a => arr(a.chats).filter(kind => CHAT[kind]);
const chatsBody = a => chatsOf(a).map(kind => {
  const c = CHAT[kind], can = typeof P.chat === 'function' && (kind === 'search' || !!chatId(kind));
  return `<div class="swrow ag-chat"><div><strong>${esc(c.name)}</strong><span class="cap">${esc(c.does)}</span><span class="cap ag-where">${esc(c.on)}: ${placeLink(placeOf(c.tab, c.section))}</span></div>` +
    `<span class="btns">${can ? ui.button('Open it', 'ag-chat', 'outline', { kind }) : ''}</span></div>`;
}).join('');
P.on('ag-chat', d => { if (typeof P.chat === 'function') P.chat(d.kind, chatId(d.kind)); });

/* Update it: each finding on its parts with the button Insights gives it, under the same key, and each improvement, built in Improvements */
const findingOf = id => arr(obj(PD.insights).search).concat(arr(obj(PD.insights).system)).find(f => f && f.id === id) || null;
/* Build these, as Home builds an advice set (s-home.js buildable): the roles of its set a build can take now (P.store.fits), at most 12
   in one build, and a gambling role his values hold back left out with the one line of the store (P.store.leftOut, ruling 20). Each
   press has a key of its own, so Build the N left can follow while the first build waits. */
const MAX = () => (P.ticks && P.ticks.max && P.ticks.max.build) || 12;
function setOf(f) {
  const b = obj(f.button), fit = id => !!(P.store && typeof P.store.fits === 'function' && P.store.fits('build', id));
  let ids = arr(obj(obj(PD.sets)[b.set]).ids).map(String);
  if (!ids.length) ids = arr(b.ids).map(String);
  ids = [...new Set(ids)].filter(id => P.role(id));
  const out = P.store.leftOut(ids.filter(fit));
  return { ids, free: out.free, gamble: out.held, line: out.line };
}
const ownSet = f => (my.set[f.id] && P.pressed(my.set[f.id]) ? my.set[f.id] : '');
function findingBtn(f) {
  const b = obj(f.button);
  if (!b.label) return '';
  if (b.kind === 'build') {
    const s = setOf(f), own = ownSet(f), n = Math.min(s.free.length, MAX());
    const btn = n ? ui.button(s.free.length < s.ids.length ? `Build the ${n} left` : b.label, 'ag-build', 'outline', { id: f.id }) : '';
    if (own) return btn + ui.pressTag(own);
    if (btn) return btn;
    return s.ids.some(x => obj(P.pressed('build:' + x)).state === 'waiting') ? `<span class="state">${ui.stateWord('Waiting for Claude', 'claude')}</span>${ui.go('See them', 'home', 'work')}` : '';
  }
  if (b.kind === 'mail') return P.mailWaits() ? `<span class="cap mail-wait">${esc(P.mailWaits())}</span>` : ui.pressButton({ label: b.label, act: 'ag-mail', kind: 'outline', key: 'run:mail' });
  return ui.pressButton({ label: b.label, act: 'ag-do', kind: 'outline', key: 'do:' + f.id, data: { id: f.id } });
}
const findingKey = f => { const b = obj(f.button); return b.kind === 'build' ? ownSet(f) : b.kind === 'mail' ? 'run:mail' : 'do:' + f.id; };
/* after the line of what starts Claude on a press that waits, why a chat runs it when no timer does (why_chat of live.actions) */
const whyOf = (key, act) => { const a = arr(obj(window.LIVE).actions).find(x => x && x.id === act) || {}; return ui.howRun(key) && a.why_chat ? cap(a.why_chat) : ''; };
P.on('ag-build', d => {
  const f = findingOf(d.id);
  if (!f) return;
  const b = obj(f.button), s = setOf(f), set = obj(obj(PD.sets)[b.set]), n = Math.min(s.free.length, MAX());
  if (!n) { P.note(s.line || 'Nothing new to build. Claude already has these roles.'); return; }
  const key = `build:set:${b.set || f.id}:${++my.n}`;
  if (P.press({ key, covers: s.free.map(id => 'build:' + id), agent: 'build', line: k => `Build ${P.plural(k, 'role')}${set.name ? ', ' + set.name : ''}`,
    note: s.line ? `Build ${P.plural(n, 'role')}. Waiting for Claude. ${s.line}` : undefined })) my.set[f.id] = key;
});
P.on('ag-mail', () => P.press({ key: 'run:mail', line: 'Read my mail', agent: 'mail' }));
P.on('ag-do', d => { const f = findingOf(d.id); P.press({ key: 'do:' + d.id, line: obj(obj(f).button).label || 'Do what the finding says', agent: 'improve' }); });
function updateBody(a) {
  const finds = arr(a.findings).filter(f => f && f.id).map(f0 => {
    const f = Object.assign({}, f0, findingOf(f0.id) || {});
    const k = obj(f.button).label ? findingKey(f) : '';
    return `<div class="ag-up"><strong>${esc(f.title || '')}</strong>${f.shows ? cap(f.shows) : ''}<div class="btns">${findingBtn(f)}</div>${k ? ui.howRun(k) + (k.startsWith('do:') ? whyOf(k, 'do-finding') : '') : ''}</div>`;
  }).join('');
  const ups = arr(a.updates).filter(u => u && u.id).map(u => `<div class="ag-up"><strong>${esc(u.title || '')}</strong>${u.changes ? cap(u.changes) : ''}` +
    `<div class="btns">${ui.go('Open in Improvements', 'settings', 'improvements')}</div></div>`).join('');
  return finds + ups;
}

/* History: what was applied on its parts, newest first, and its last runs */
function historyBody(a) {
  const h = obj(a.history), taught = arr(h.taught).filter(t => t && (t.his || t.title)), runs = arr(h.runs).filter(r => r && r.what);
  const tl = (title, list, f) => (list.length ? `<h3>${esc(title)}</h3><ol class="tl">${list.map(x => `<li><span>${esc(x.day ? P.day(x.day) : '')}</span><span>${f(x)}</span></li>`).join('')}</ol>` : '');
  return tl('Changes applied on its parts', taught, t => `${esc(stop(t.his || t.title))}${t.his && t.title ? ` <span class="cap">${esc(t.title)}</span>` : ''}`) +
    tl('Its last runs', runs, r => `${esc(stop(r.what))}${r.from ? ` <span class="cap">${esc(r.from)}</span>` : ''}`);
}

function drawAgent(key) {
  const a = by(key);
  if (!a.key) return { title: 'Not here', body: ui.empty('There is no such agent.') };
  /* what it gets and hands on, for an agent of the path or beside it. One that works in the background keeps no such line: its
     gets and hands are the order of the runs, nothing he acts on */
  const behind = helpers().some(x => x.key === a.key);
  const st = standOf(a), r = runOf(a), hands = behind ? '' : [a.gets, a.hands].filter(Boolean).join(' ');
  const own = r ? `<div class="btns ag-own">${runBtn(a)}${r.chrome && !a.waits ? ui.mark('Needs Chrome') : ''}${runTag(a)}</div>${waitLine(a)}${runLine(a)}` : '';
  const head = `<h2>${esc(a.name)}</h2><p>${esc(a.does || '')}</p><p class="ag-st">${st.html}</p>${own}${a.starts ? cap(a.starts) : ''}${hands ? `<p class="cap ag-hands">${esc(hands)}</p>` : ''}`;
  /* a row that holds nothing is one plain line, so every name shows. At rest Teach it and Control it are open, the rest folded. */
  const row = (id, title, html, o) => {
    o = obj(o);
    if (!html) return `<div class="ag-none"><span>${esc(title)}</span><span class="fold-r">${esc(o.none || 'Nothing yet')}</span></div>`;
    return ui.fold(title, html, { k: `ag-r-${id}-${a.key}`, open: !!o.open, right: o.right || '' });
  };
  const files = arr(obj(a.knows).instructions).length, nPress = arr(a.press).filter(b => b && b.label).length;
  const nUp = arr(a.findings).length + arr(a.updates).length, nRuns = arr(obj(a.history).runs).length;
  const setup = row('setup', 'Set it up', setupBody(a), { open: !!a.setupFirst, none: 'Nothing to set up' });
  const rows = (a.setupFirst ? setup : '') +
    row('teach', 'Teach it', teachBody(a), { open: true, none: 'It takes no words' }) +
    row('control', 'Control it', controlBody(a), { open: true, none: 'Nothing to set' }) + (a.setupFirst ? '' : setup) +
    row('knows', 'What it knows', knowsBody(a), { right: files ? esc(P.plural(files, 'file')) : '' }) +
    row('press', 'What you can press', pressBody(a), { right: esc(P.plural(nPress, 'button')), none: 'No button' }) +
    (chatsOf(a).length ? row('chats', 'Its chats', chatsBody(a), { right: esc(P.plural(chatsOf(a).length, 'chat')) }) : '') +
    row('update', 'Update it', updateBody(a), { right: nUp ? esc(`${nUp} open`) : '', none: 'Nothing open' }) +
    row('history', 'History', historyBody(a), { right: nRuns ? esc(P.plural(nRuns, 'run')) : '' });
  return { title: a.name, head, body: `<div class="card ag-rows">${rows}</div>` };
}
P.provide('openAgent', key => {
  key = String(key);
  if (!by(key).key) { P.note('There is no such agent.'); return; }
  carry(key);
  P.drawer.open({ key: 'agent-' + key, draw: () => drawAgent(key) });
});

P.reg('settings', { agents: { draw: drawAgents, count: () => null } });
})();
