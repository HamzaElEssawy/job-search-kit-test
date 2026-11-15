/* The control page: the skeleton and the shared pieces. One global, P.
   The screens (the s- files) draw from PD through the pieces here. store.js holds every document the page writes and every state
   it reads back, and more.js the chats, the files beside the page and the full records.
   A press or a save whose key the store knows is written, and its tag reads the state the database gives it (P.pressed, P.saved), so it
   holds after a reload. One the store writes nothing for is not drawn at all: what cannot be kept is not shown.
   One name for a call only he can make, wherever he reads it: a decision. The ones on Profile are facts to fill in. */
(function () {
'use strict';

const PD = (window.PD && typeof window.PD === 'object') ? window.PD : {};
/* A row of PD.roles comes keyed by its id, without the id and without the fields that are empty, so the page opens light.
   Here each row gets its id from its key and the empty value of every field it lacks, so a screen reads a row as it always did.
   ROW_EMPTY is the one list of the fields every row holds, from the fields page_data.ROW_FIELDS writes. A row whose own id is
   not its key keeps it. v and send are null when nobody judged it or nobody knows who sent it, status is empty on a found role
   and gambling is false unless his switch says ask. fitN, site, lang, on, next and whatOff stay missing when empty, since each
   read of them tests them first. next is {day} with no hour, and move is never written. old is true on a row of Set aside or
   Ended that came with the fields page_data.KEEP alone: more.js puts the rest in from roles_old.json when asked (P.oldMore). */
const ROW_EMPTY = { co: '', role: '', place: '', stage: '', status: '', v: null, fit: '', send: null, why: '', region: '', found: '', sent: '', flag: '', gambling: false, sub: '', chunk: null, old: false };
for (const [id, r] of Object.entries((PD.roles && typeof PD.roles === 'object') ? PD.roles : {})) {
  if (!r || typeof r !== 'object') continue;
  if (r.id === undefined) r.id = id;
  for (const k of Object.keys(ROW_EMPTY)) if (r[k] === undefined) r[k] = ROW_EMPTY[k];
}
const P = window.P = { d: PD, ui: {} };

const $ = id => document.getElementById(id);
const arr = v => Array.isArray(v) ? v : [];
const obj = v => (v && typeof v === 'object') ? v : {};
const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const esc = P.esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ESC[c]);
const hashOf = s => { s = String(s); let h = 5381; for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) >>> 0; return h.toString(36) + s.length.toString(36); };
const cssq = v => (window.CSS && CSS.escape) ? CSS.escape(String(v)) : String(v).replace(/["\\\]]/g, '\\$&');
/* {id: 'R1', key: 'build:R1', disabled: true} becomes data-id, data-key and disabled. A screen that draws its own button off says why
   beside it, as every Save does through P.ui.save: on 12 Nov he took a silent Save for a broken page. The guard below adds its own line. */
function attrs(data) {
  let s = '';
  for (const [k, v] of Object.entries(obj(data))) {
    if (v == null || v === false) continue;
    if (k === 'disabled') s += ' disabled';
    else if (k === 'title' || k.startsWith('aria-')) s += ` ${k}="${esc(v)}"`;
    else s += ` data-${k.replace(/[A-Z]/g, c => '-' + c.toLowerCase())}="${esc(v)}"`;
  }
  return s;
}
P.cap = s => { s = String(s == null ? '' : s); return s.charAt(0).toUpperCase() + s.slice(1); };
P.plural = (n, one, many) => `${n} ${n === 1 ? one : (many || one + 's')}`;

/* ---------- the tabs and their side lists, fixed by contract section 2 ---------- */
/* a section: [key, label, 'W' when its count waits on him]. 'gap' is the space the contract writes as "then". */
const TABS = [
  { key: 'home', label: 'Home', secs: [['today', 'Today'], ['work', "Claude's work"]] },
  { key: 'applications', label: 'Applications', secs: [['decide', 'To decide', 'W'], ['build', 'To build'], ['send', 'To send', 'W'], ['waiting', 'Waiting for news'], ['heard', 'Heard back'], 'gap', ['aside', 'Set aside'], ['ended', 'Ended'], 'gap', ['all', 'All']] },
  { key: 'interviews', label: 'Interviews', secs: [['open', 'Open now'], ['past', 'Past interviews'], ['training', 'Daily training']] },
  { key: 'profile', label: 'Profile', secs: [['stand', 'Where you stand'], ['advice', 'Advice'], ['answers', 'Form answers'], ['questions', 'Facts to fill in', 'W'], ['salary', 'Salary'], ['facts', 'Facts and stories'], ['interviews', 'Interviews'], ['presence', 'Social presence'], ['best', 'Applications that got answers']] },
  { key: 'insights', label: 'Insights', secs: [['findings', 'Findings'], ['replies', 'What got replies']] },
  { key: 'settings', label: 'Settings', secs: [['controls', 'Controls'], ['agents', 'Agents'], ['setup', 'Setup', 'W'], ['improvements', 'Improvements'], ['decisions', 'Your decisions', 'W'], ['rules', 'Your rules'], ['system', 'The system']] },
];
const TAB = {};
for (const t of TABS) { TAB[t.key] = t; t.keys = t.secs.filter(s => s !== 'gap').map(s => s[0]); }
P.tabs = () => TABS.map(t => ({ key: t.key, label: t.label, sections: t.secs.filter(s => s !== 'gap' && secOn(t.key, s[0])).map(s => ({ key: s[0], label: s[1] })) }));

/* ---------- state: all of it in memory, gone on a reload ---------- */
const S = {
  at: { tab: 'home', section: 'today', open: '' },
  last: {},              // the section last open on each tab
  presses: new Map(),    // key -> press
  cover: new Map(),      // a key a batch covers -> the batch's key
  saves: new Map(),      // key -> saved change
  ticks: {},             // list -> Set of ids, in tick order
  kept: new Map(),       // data-keep key -> what he typed
  forced: new Set(),
  folds: new Map(),      // data-k -> open or shut, as he left it
  drawer: null, chat: null, sheet: null, note: null, dock: '',
  layers: [],            // open overlays, the top one last
  seq: 0, rendering: false, again: false, booted: false, backWait: null,
  v: 0,                  // goes up with every change to a press, so what is worked out from the presses is worked out once
};
const E = {};            // the fixed elements of the skeleton
const HOOKS = { render: [], reset: [], key: [] };
P.hook = (name, fn) => { if (HOOKS[name] && typeof fn === 'function') HOOKS[name].push(fn); };
/* Each screen still hands over a function for a fresh start, as it loads. The fresh start was the preview's own and left with it,
   so the function is kept and never run. */
P.onReset = fn => P.hook('reset', fn);

/* ---------- the data, read safely, as his presses left it ---------- */
/* Where his presses put a role. A press that acts at once moves its roles as he presses, and a build that is done moves its roles to
   To send. 'passed' is off every list, as on his live page. Undo puts them back. */
const MOVE_TO = new Set(['passed', 'decide', 'build', 'send', 'sent', 'replied', 'interview', 'scouted', 'stale', 'rejected', 'noresponse', 'closed']);
/* each count of PD.n a move can change, as a test of a role and the list it is in. Each gives the number of PD.n on the data as it is. */
const COUNTS = {
  decide: (r, l) => l === 'decide', notJudged: (r, l) => l === 'decide' && r.v == null, wouldPass: (r, l) => l === 'decide' && r.v === 'pass',
  build: (r, l) => l === 'build', clean: (r, l) => l === 'build' && r.v === 'clean', honest: (r, l) => l === 'build' && r.v === 'honest', stretch: (r, l) => l === 'build' && r.v === 'stretch',
  canSend: (r, l) => l === 'build' && r.send === 'claude', youSend: (r, l) => l === 'build' && r.send === 'you', unknown: (r, l) => l === 'build' && r.send === 'unknown',
  send: (r, l) => l === 'send', waiting: (r, l) => l === 'sent', replies: (r, l) => l === 'replied', interviews: (r, l) => l === 'interview', heard: (r, l) => l === 'replied' || l === 'interview',
  replyToAnswer: (r, l) => l === 'replied' && r.on === 'you',
  beforeBuild: (r, l) => l === 'scouted', old: (r, l) => l === 'stale', aside: (r, l) => l === 'scouted' || l === 'stale',
  rejected: (r, l) => l === 'rejected', noResponse: (r, l) => l === 'noresponse', closed: (r, l) => l === 'closed', ended: (r, l) => l === 'rejected' || l === 'noresponse' || l === 'closed',
  all: (r, l) => l !== 'passed',
};
let MV = { v: -1 };
/* the version of what moves a role: the presses drawn here and the documents of store.js */
const moveV = () => S.v + '|' + (P.store && typeof P.store.v === 'function' ? P.store.v() : 0);
function moved() {
  if (MV.v === moveV()) return MV;
  const at = new Map(), delta = {}, wait = new Map();
  for (const p of Array.from(S.presses.values()).sort((a, b) => a.seq - b.seq)) {
    /* every document of it undone in the database, as the Undo of Claude's work on Home does by the document: the role is back */
    if (arr(p.docs).length && canRead() && p.docs.every(d => !P.store.known().some(x => x.id === d.id))) continue;
    if (p.state === 'waiting') for (const k of (p.covers || [p.key])) { const i = k.indexOf(':'); if (i > 0) { const id = k.slice(i + 1); if (!wait.has(id)) wait.set(id, new Set()); wait.get(id).add(k.slice(0, i)); } }
    if (!p.moves || (p.state !== 'atonce' && p.state !== 'done')) continue;
    for (const m of p.moves) {
      const id = String(obj(m).id), to = String(obj(m).to), r = obj(PD.roles)[id];
      if (!r || !MOVE_TO.has(to)) continue;
      if (to === r.stage) at.delete(id); else at.set(id, to);
    }
  }
  /* the presses of the database that still wait for Claude, so a role keeps its waiting press after a reload (P.pending) */
  if (canRead()) for (const p of P.store.known()) {
    const k = ACT_KIND[p.action];
    if (!k || p.status !== 'queued' || (typeof P.store.result === 'function' && P.store.result(p.id))) continue;
    for (const id of rowsIn(obj(p.args))) { if (!wait.has(id)) wait.set(id, new Set()); wait.get(id).add(k); }
  }
  /* a role's list by the presses store.js wrote (P.stageOf, P.visible): it has the last word over a drawing of the same role */
  if (P.store && typeof P.store.moves === 'function') {
    for (const [id, to] of P.store.moves()) {
      const r = obj(PD.roles)[id];
      if (!r || !MOVE_TO.has(to)) continue;
      if (to === r.stage) at.delete(id); else at.set(id, to);
    }
  }
  for (const [id, to] of at) { const r = PD.roles[id]; for (const k of Object.keys(COUNTS)) { const d = (COUNTS[k](r, to) ? 1 : 0) - (COUNTS[k](r, r.stage) ? 1 : 0); if (d) delta[k] = (delta[k] || 0) + d; } }
  MV = { v: moveV(), at, delta, wait, ids: {} };
  return MV;
}
P.role = id => obj(PD.roles)[String(id)];
P.ids = key => {
  const base = arr(obj(PD.order)[key]).map(String), m = moved();
  if (!m.at.size) return base;
  if (!m.ids[key]) {
    if (key === 'all') m.ids[key] = base.filter(id => m.at.get(id) !== 'passed');
    else { const came = []; for (const [id, to] of m.at) if (to === key) came.unshift(id); m.ids[key] = came.concat(base.filter(id => !m.at.has(id))); }
  }
  return m.ids[key].slice();
};
P.n = key => { const v = obj(PD.n)[key]; return typeof v !== 'number' ? null : Math.max(0, v + (moved().delta[key] || 0)); };
/* the list a role is in after his presses: a key of PD.order, or 'passed' */
P.stageNow = id => { const r = P.role(id); return r ? (moved().at.get(String(id)) || r.stage || '') : ''; };
/* how many roles of a list hold a press that waits for Claude: P.pending('decide', 'judge'). With no kind, a press of any kind. */
P.pending = (list, kind) => { const w = moved().wait; let n = 0; for (const id of P.ids(list)) { const s = w.get(id); if (s && (kind ? s.has(String(kind)) : s.size)) n++; } return n; };
const STAGE_SECTION = { decide: 'decide', build: 'build', send: 'send', sent: 'waiting', replied: 'heard', interview: 'heard', scouted: 'aside', stale: 'aside', rejected: 'ended', noresponse: 'ended', closed: 'ended' };
const STAGE_WORD = { decide: 'To decide', build: 'To build', send: 'To send', sent: 'Waiting for news', replied: 'Reply', interview: 'Interview', scouted: 'Set aside', stale: 'Set aside', rejected: 'Rejected', noresponse: 'No response', closed: 'Closed' };
P.stageSection = stage => STAGE_SECTION[stage] || 'all';
P.stageWord = stage => STAGE_WORD[stage] || '';
/* the names of the agents by their keys, as config/agents.toml names them (PD.agents.by), so no name typed here drifts from the file */
P.agents = {};
for (const [k, a] of Object.entries(obj(obj(PD.agents).by))) if (a && a.name) P.agents[k] = String(a.name);
/* the roles that hold every word typed, in their company, role or place. A company that starts with the first word leads, then the live stages. */
const FIND_ORDER = ['interview', 'replied', 'send', 'decide', 'build', 'sent', 'scouted', 'stale', 'rejected', 'noresponse', 'closed'];
P.find = (text, limit) => {
  const words = String(text == null ? '' : text).toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const out = [], gone = moved().at;
  for (const r of Object.values(obj(PD.roles))) {
    if (gone.get(String(r.id)) === 'passed') continue;   /* a role he passed is off every list */
    const hay = `${r.co || ''} ${r.role || ''} ${r.place || ''}`.toLowerCase();
    if (words.every(w => hay.includes(w))) out.push(r);
  }
  const rank = r => (String(r.co || '').toLowerCase().startsWith(words[0]) ? 0 : 100) + (FIND_ORDER.indexOf(r.stage) + 1 || 50);
  out.sort((a, b) => rank(a) - rank(b));
  return limit ? out.slice(0, limit) : out;
};

/* a role's full record (P.record, P.rec) and the rest of the profile (P.profileMore) come from the files beside the page: more.js */

/* ---------- days, from the reader's own clock ---------- */
/* Today is the day of the device he reads the page on. The data holds days and no hour (an interview carries its day and his own
   sentence), so nothing here works out an hour or a zone. A line the build wrote was true at the build, and the header says when that was. */
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const DOW = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
function parseDay(iso) { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso == null ? '' : iso)); return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null; }
P.now = () => new Date();
P.day = iso => { const d = parseDay(iso); return d ? `${d.getDate()} ${MON[d.getMonth()]}` : String(iso == null ? '' : iso); };
P.weekday = iso => { const d = parseDay(iso); return d ? `${DOW[d.getDay()]} ${d.getDate()} ${MON[d.getMonth()]}` : String(iso == null ? '' : iso); };
/* a day said from today: 'today', 'tomorrow' or 'on Fri 6 Nov'. No field holds an hour (ruling 11), so none is added. */
P.near = iso => {
  const d = parseDay(iso); if (!d) return '';
  const n = P.now(), t = new Date(n.getFullYear(), n.getMonth(), n.getDate());
  const diff = Math.round((d - t) / 864e5);
  if (diff === 0) return 'today';
  if (diff === 1) return 'tomorrow';
  return 'on ' + P.weekday(iso);
};
/* a day is past from the day after it, by the reader's clock. Anything passed after the day is not read. */
P.past = iso => {
  const d = parseDay(iso); if (!d) return false;
  d.setDate(d.getDate() + 1); return P.now() >= d;
};
/* Prepare me or Debrief for a room, by the day of its round and the reader's clock (ruling 21 of the walk): 'prep' while the round is
   ahead, 'debrief' from the day after, even when the build said Prepare me. On the round's own day the clock cannot tell (no field holds
   an hour), so the step the build gave stands when it is one of the two (page_model.room counts a booked round of today as gone), else
   'prep'. A room with no day keeps the step the build gave when it is one of the two (a Debrief of a round gone), else ''. Home,
   Interviews, the record, the rows of Applications, the header and the round a press names (P.store.roundHead) ask this one function
   with the room's own step, and none reads the day of a round itself. With the role's id, a room that a press of this sitting gave a
   round whose words name a day has no step, '', until the next build reads that day (P.roomLater says why, the old page's DATED). */
const BUILT = given => (given === 'prep' || given === 'debrief' ? given : '');
P.roomLater = id => (id != null && id !== '' && P.store && typeof P.store.later === 'function' ? P.store.later(String(id)) : '');
/* The line of a room left with no round on once they cancelled or moved one (P.store.off), or '': it has no step, no day, no
   Prepare me and no Debrief until a round comes after it, from the moment he saves the answer, and the page the next chat builds says the
   same (C2 of T27). */
P.roomOff = id => (id != null && id !== '' && P.store && typeof P.store.off === 'function' ? String(obj(P.store.off(String(id))).line || '') : '');
/* true once They cancelled or moved it was saved on this page for the room since the build: the day and the line the build gave are the
   round it marks, so no screen shows them, and a round that stays on shows with the next build (P.roomLater says so) */
P.roomCancelled = id => (id != null && id !== '' && P.store && typeof P.store.overlay === 'function' ? !!obj(P.store.overlay(String(id))).cancel : false);
P.roomStep = (day, given, id) => {
  if (P.roomLater(id) || P.roomOff(id)) return '';
  if (!parseDay(day)) return BUILT(given);
  if (P.past(day)) return 'debrief';
  return P.near(day) === 'today' ? BUILT(given) || 'prep' : 'prep';
};
/* the step the build gave the room of a role on Interviews (its action), '' when it has none */
P.roomGiven = id => { const room = arr(obj(PD.interviews).open).find(x => x && String(x.id) === String(id)); return room ? String(room.action || '') : ''; };
P.updated = () => (PD.as_of ? 'Updated ' + PD.as_of : '');

/* ---------- registering: tabs, sections, screens, presses of a button ---------- */
const REG = {}, PROV = {}, ACTS = {}, INPUTS = {}, OPENERS = {};
P.reg = (tab, def) => {
  const t = TAB[tab];
  if (!t) { console.warn(`P.reg: there is no tab "${tab}"`); return; }
  const secs = def && def.sections ? def.sections : def;
  for (const [k, v] of Object.entries(obj(secs))) {
    const d = typeof v === 'function' ? { draw: v } : obj(v);
    if (typeof d.draw !== 'function') { console.warn(`P.reg: ${tab}/${k} has no draw function`); continue; }
    if (!t.keys.includes(k)) { console.warn(`P.reg: ${tab}/${k} is not a section of the contract, so it is added last`); t.secs.push([k, d.label || k]); t.keys.push(k); }
    (REG[tab] = REG[tab] || {})[k] = d;
  }
  if (S.booted) render();
};
P.has = (tab, section) => !!(REG[tab] && REG[tab][section]);
/* A section a screen registers with shown (a value, or a function read at each draw) leaves the side list and the address while shown
   is false, and an address to it opens the tab's first section: Daily training on a page with no training link says nothing of a
   training page, as the old page did not. A section with no shown always shows. */
function secOn(tab, key) {
  const d = REG[tab] && REG[tab][key];
  if (!d || d.shown === undefined) return true;
  try { return !!(typeof d.shown === 'function' ? d.shown() : d.shown); } catch (e) { console.error(e); return true; }
}
const isSec = (tab, key) => TAB[tab].keys.includes(key) && secOn(tab, key);
P.provide = (name, fn) => { PROV[name] = fn; };
P.provided = name => typeof PROV[name] === 'function';
P.call = (name, ...args) => {
  if (typeof PROV[name] !== 'function') { console.warn(`P.call: nobody provides "${name}" yet`); return undefined; }
  try { return PROV[name](...args); } catch (e) { console.error(`P.call: "${name}" threw`, e); return undefined; }
};
/* The acts whose tap writes a document, drawn off while the page cannot write (P.canAct, read-5): every row press (ROW_ACTS), the
   shell's own, an act whose handler calls P.press, P.save, P.saveAfterNote, P.undo or the store's own, and an act registered with
   P.on(act, fn, { writes: true }), for a handler that writes through a helper of its own. */
const WRITES = new Set(['press', 'press-again', 'undo', 'note-undo']);
const WRITE_CALL = /\bP\.(?:press|save|saveAfterNote|undo)\s*\(|\bP\.store\.(?:press|save|saveAfterNote|pressAll|undo)\s*\(/;
P.on =(act, fn, o) => { ACTS[act] = fn; if (obj(o).writes || WRITE_CALL.test(String(fn))) WRITES.add(String(act)); };
P.writes = act => WRITES.has(String(act)) || Object.prototype.hasOwnProperty.call(ROW_ACTS, String(act));
const canActNow = () => typeof P.canAct !== 'function' || !!P.canAct();
/* a button off for want of the database: it writes, and the page cannot write now. Undo of a drawing the page never kept writes nothing. */
const writeOff = (act, d) => !canActNow() && P.writes(act) && !(act === 'undo' && obj(d).key && obj(P.pressed(String(d.key))).kept === false);
P.onInput = (name, fn) => { INPUTS[name] = fn; };
/* what the third part of the address opens: role-<id>, agent-<key>, walk-<list>-<filter>, reply-<id> */
P.opener = (prefix, fn) => { OPENERS[prefix] = fn; };
P.opener('role', id => P.call('openRole', id));
P.opener('agent', key => P.call('openAgent', key));
P.opener('reply', id => P.call('openReply', id));
P.opener('walk', rest => { const i = rest.indexOf('-'); return i < 0 ? P.call('openWalk', rest) : P.call('openWalk', rest.slice(0, i), rest.slice(i + 1)); });

/* ---------- the address: #tab/section, and #tab/section/role-<id> with a drawer open ---------- */
function sideCount(tab, key) {
  const d = REG[tab] && REG[tab][key];
  if (d && d.count !== undefined) { try { const v = typeof d.count === 'function' ? d.count() : d.count; return v == null ? null : v; } catch (e) { console.error(e); return null; } }
  const v = obj(obj(PD.side)[tab])[key];
  if (typeof v !== 'number') return null;
  return tab === 'applications' ? Math.max(0, v + (moved().delta[key] || 0)) : v;   /* the lists follow his presses */
}
/* which section opens first, contract section 2. Settings opens on his controls, his fourth answer of 10 Nov, which no card holds. */
function firstSection(tab) {
  if (tab === 'applications') { for (const k of ['decide', 'build', 'send']) if (sideCount(tab, k) > 0) return k; return 'decide'; }
  return tab === 'settings' ? 'controls' : (TAB[tab].keys.find(k => secOn(tab, k)) || TAB[tab].keys[0]);
}
/* Home always opens on Today. Every other tab opens on the section last open on it in this sitting. */
const openFirst = tab => (tab !== 'home' && S.last[tab] && isSec(tab, S.last[tab]) ? S.last[tab] : firstSection(tab));
P.first = firstSection;
/* claude.ai keeps #settings for itself, so Settings is #my-settings, as on the old page. #settings still opens it. */
const HASH_OF = { settings: 'my-settings' };
P.href = (tab, section, open) => { if (!TAB[tab]) tab = 'home'; return `#${HASH_OF[tab] || tab}/${isSec(tab, section) ? section : openFirst(tab)}${open ? '/' + encodeURIComponent(open) : ''}`; };
/* The old page's addresses still land where they did (control_page.html route): a tab of old (prepare, improve, now, work), a part of
   Settings by its name alone, #app-<id> and #app/<id> for a role's record, and #room-<id> for an interview. A role's id is read in any case. */
const OLD = { 'my-settings': ['settings'], prepare: ['interviews'], improve: ['insights'], now: ['home', 'today'], work: ['home', 'work'],
  agents: ['settings', 'agents'], presses: ['settings', 'agents'], controls: ['settings', 'controls'], rules: ['settings', 'rules'], system: ['settings', 'system'] };
const NO_RECORD = 'That record is not on this page. Every role on it is in All.', NO_ROOM = 'That interview is not on this page. Every open interview is here.';
const roleKey = want => { want = String(want).toUpperCase(); return Object.keys(obj(PD.roles)).find(k => k.toUpperCase() === want) || ''; };
function parse(h) {
  const whole = String(h || '').replace(/^#\/?/, '');
  const parts = whole.split('/').map(s => { try { return decodeURIComponent(s); } catch (e) { return s; } });
  const app = /^app[-/]([A-Za-z0-9][A-Za-z0-9-]{0,40})$/i.exec(parts.join('/'));
  if (app) { const id = roleKey(app[1]); return id ? { tab: 'applications', section: P.stageSection(P.stageNow(id)), open: 'role-' + id } : { tab: 'applications', section: 'all', open: '', say: NO_RECORD }; }
  const room = /^room-(.{1,41})$/i.exec(parts[0]);
  if (room && parts.length === 1) {
    const id = roleKey(room[1]);
    if (id && P.stageNow(id) === 'interview') return { tab: 'interviews', section: 'open', open: '', room: id };
    return id ? { tab: 'applications', section: P.stageSection(P.stageNow(id)), open: 'role-' + id } : { tab: 'interviews', section: 'open', open: '', say: NO_ROOM };
  }
  const old = OLD[String(parts[0]).toLowerCase()];
  let tab = old ? old[0] : parts[0], section = (old && old[1]) || parts[1] || '', open = parts.slice(2).join('/');
  if (!TAB[tab]) { tab = 'home'; section = ''; open = ''; }
  if (!isSec(tab, section)) section = openFirst(tab);
  return { tab, section, open };
}
/* what an old address leaves after it is read: the line when its record is not on the page, and an interview brought into sight */
function landed(at) {
  if (at.say) P.note(at.say);
  if (at.room) { const el = E.view.querySelector(`.iv-card[data-id="iv-${cssq(at.room)}"]`); if (el && el.scrollIntoView) el.scrollIntoView({ block: 'start' }); }   /* its card (s-interviews.js) */
}
/* gives true when a new step was added to the browser's history, so closing may step back over it */
function setAddress(h, replace) {
  if (S.backWait) { S.backWait.then = () => setAddress(h, replace); return false; }
  if (location.hash === h) return false;
  try { history[replace ? 'replaceState' : 'pushState'](null, '', h); }
  catch (e) { try { if (replace) location.replace(h); else location.hash = h; } catch (e2) { /* the address stays as it was, and the page still works */ } }
  return !replace && location.hash === h;
}
function fromAddress() {
  if (S.backWait) { const w = S.backWait; S.backWait = null; clearTimeout(w.timer); if (w.then) { w.then(); return; } }
  const at = parse(location.hash);
  setAddress(P.href(at.tab, at.section, at.open), true);
  apply(at);
  landed(at);
}
function apply(at) {
  const prev = S.at, moved = prev.tab !== at.tab || prev.section !== at.section;
  S.at = at; S.last[at.tab] = at.section;
  if (moved) { dropTicks(); closeSheet(true); if (S.chat && !at.open) closeChat(true); }   /* another tab or side entry: no tick outlives what is in sight */
  if (!at.open && S.drawer) shutDrawer();
  /* the browser's Back from an agent opened over a role: the role shows again where he left it, as Close does */
  if (at.open && S.drawer && S.drawer.under && S.drawer.under.key === at.open) backUnder(!!S.drawer.over);
  else render();
  /* a new screen starts at its top: under the pinned bar, or with the lines above the tabs scrolled away as they were */
  if (moved && E.frame) E.frame.scrollTop = Math.min(E.frame.scrollTop, document.documentElement.classList.contains('wide') ? 0 : E.hd.offsetHeight);
  if (at.open && (!S.drawer || S.drawer.key !== at.open)) openFromAddress(at.open);
}
function openFromAddress(open) {
  const i = open.indexOf('-'), fn = OPENERS[i < 0 ? open : open.slice(0, i)];
  if (fn) { try { fn(i < 0 ? '' : open.slice(i + 1)); } catch (e) { console.error(e); } }
  if (!S.drawer || S.drawer.key !== open) { S.at = { tab: S.at.tab, section: S.at.section, open: '' }; setAddress(P.href(S.at.tab, S.at.section), true); }
}
Object.defineProperty(P, 'at', { get: () => ({ tab: S.at.tab, section: S.at.section, open: S.at.open }) });
P.go = (tab, section, open) => {
  if (!TAB[tab]) { console.warn(`P.go: there is no tab "${tab}"`); return; }
  const at = { tab, section: isSec(tab, section) ? section : openFirst(tab), open: open || '' };
  setAddress(P.href(at.tab, at.section, at.open), false);
  apply(at);
};

/* ---------- drawing: every region is drawn from state, and only what changed touches the page ---------- */
const DRAWN = new WeakMap();
const keyOf = el => (el.getAttribute('data-m') || '') + '|' + (el.getAttribute('data-k') || '') + '|' + (el.getAttribute('data-id') || '');
function sameNode(a, b) {
  if (a.nodeType !== b.nodeType) return false;
  if (a.nodeType !== 1) return true;
  return a.nodeName === b.nodeName && a.id === b.id && keyOf(a) === keyOf(b);
}
function morphNode(f, t) {
  if (f.nodeType !== 1) { if (f.nodeValue !== t.nodeValue) f.nodeValue = t.nodeValue; return; }
  const fold = f.nodeName === 'DETAILS';   /* a fold stays as he left it */
  for (const a of Array.from(f.attributes)) if (!t.hasAttribute(a.name) && !(fold && a.name === 'open')) f.removeAttribute(a.name);
  for (const a of Array.from(t.attributes)) if (f.getAttribute(a.name) !== a.value && !(fold && a.name === 'open')) f.setAttribute(a.name, a.value);
  const n = f.nodeName;
  if (n === 'INPUT' && (f.type === 'checkbox' || f.type === 'radio')) { f.checked = t.hasAttribute('checked'); return; }
  if (n === 'INPUT' || n === 'TEXTAREA') {
    if (!f.hasAttribute('data-keep') && f !== document.activeElement) { const v = n === 'TEXTAREA' ? t.textContent : (t.getAttribute('value') || ''); if (f.value !== v) f.value = v; }
    return;
  }
  morphKids(f, t);
}
function morphKids(from, to) {
  let f = from.firstChild, t = to.firstChild;
  while (t) {
    const next = t.nextSibling;
    if (f && sameNode(f, t)) { morphNode(f, t); f = f.nextSibling; }
    else from.insertBefore(t, f);
    t = next;
  }
  while (f) { const next = f.nextSibling; from.removeChild(f); f = next; }
}
/* Everything a screen draws goes through put, so the guard of the row buttons (rowActFits, below) holds for a button a screen writes as
   its own HTML too, such as the answers of What happened: a button that presses on a role in a state its action does not take is
   left out before the drawing reaches the page. What fits changes with the presses of the store, so its version is part of the drawing.
   The same guard turns a button off when it may not write now: every button that writes while the page cannot write (P.writes), and a
   press on a role that is held, or whose build waits or runs (P.pressState gives held), with the line of why under it, once for a role.
   A Save is left to P.ui.save, which draws its own off state and its own line for the same reasons. */
const guardV = () => (P.store && typeof P.store.v === 'function' ? P.store.v() : 0) + (canActNow() ? '' : 'off');
function guard(root) {
  const said = new Set();
  for (const el of Array.from(root.querySelectorAll('[data-act]'))) {
    const act = el.getAttribute('data-act');
    if (ROW_ACTS[act] && el.hasAttribute('data-id') && !rowActFits(act, el.dataset)) {
      const line = el.hasAttribute('data-save') ? root.querySelector('#' + cssq(el.getAttribute('data-save'))) : null;
      if (line) line.remove();
      el.remove();
      continue;
    }
    if (el.tagName !== 'BUTTON' || el.hasAttribute('data-save')) continue;
    if (writeOff(act, el.dataset)) el.setAttribute('disabled', '');
    const held = heldLine(act, el.dataset);
    if (!held) continue;
    el.setAttribute('disabled', '');
    const box = el.parentNode && el.parentNode.classList && el.parentNode.classList.contains('press') ? el.parentNode : el;
    if (box !== el && box.querySelector('.state')) continue;   /* a press already made says its own state */
    const k = (el.getAttribute('data-id') || '') + '\u0000' + held;
    if (said.has(k) || !box.parentNode) continue;
    said.add(k);
    const p = box.ownerDocument.createElement('p');
    p.className = 'cap held-line';
    p.textContent = held;
    box.parentNode.insertBefore(p, box.nextSibling);
  }
}
function put(el, html) {
  const sig = html + '\u0000' + guardV();
  if (!el || DRAWN.get(el) === sig) return false;
  DRAWN.set(el, sig);
  const t = document.createElement('template');
  t.innerHTML = html;
  guard(t.content);
  morphKids(el, t.content);
  return true;
}
P.put = put;

/* ---------- what waits on him: the one list the header and Home read ---------- */
/* the replies that are his to answer, less the ones he answered on this page */
function repliesOpen() {
  const all = arr(obj(PD.order).replied).map(String).map(id => obj(PD.roles)[id]).filter(Boolean);
  if (!all.some(r => r.on)) { const n = P.n('replyToAnswer'); return { known: n != null, n: n || 0, id: n ? String(obj(PD.reply).id || '') : '' }; }   /* no row says whose move it is: the count as the data has it */
  const ids = P.ids('replied').filter(id => { const r = P.role(id); return r && r.on === 'you' && !P.pressed('answered:' + id); });
  return { known: true, n: ids.length, id: ids[0] || '' };
}
/* P.openQuestions(): his decisions (PD.questions) that hold no answer: none of this sitting, no ruling his card already carries (his),
   and no ruling the store holds from before this sitting, waiting for Claude or applied, as Home shows it. An answered decision never
   counts as open (ruling 23 of the walk): the header, Home and P.waits read this one test. P.decisionOpen(id) asks it of one decision. */
const ruled = id => ['saved', 'applied'].includes(obj(P.saved('answer:' + id)).state);
P.openQuestions = () => arr(PD.questions).filter(q => q && q.id != null && q.question && !heldOf(q) && !ruled(q.id));
P.decisionOpen = id => (Array.isArray(PD.questions) ? P.openQuestions().some(q => String(q.id) === String(id)) : !ruled(id));
/* P.heldKey(id): his answer on a mail held on a role, They cancelled or moved it or What happened, else ''. P.mailOpen(s): a mail step of
   Home still waits on him, a held mail on a role the page holds with no such answer, or a mail to place with no press placing it on
   one of its roles or on none of them. The header's count (P.waits), Home and Interviews read this one rule (finding day-1 of T27 session 4).
   P.mailPicks(s): each answer of a mail to place with its press state, one for each likely role the page holds (mail-row) and None of
   these last (mail-none, id ''), as [{ id, st }]. P.mailPicked(s): the one of them a press waiting, running, done or held gave, or null. */
P.heldKey = id => ['cancel:' + id, 'what:' + id].find(k => P.pressed(k)) || '';
P.mailPicks = s => {
  s = obj(s); const mail = String(s.id == null ? '' : s.id), m = obj(arr(obj(PD.home).toPlace).find(x => x && String(x.id) === mail));
  return arr(s.likely || m.likely).map(String).filter(r => P.role(r)).map(id => ({ id, st: obj(P.pressState(s.action || 'mail-row', { mail, row: id })) }))
    .concat({ id: '', st: obj(P.pressState('mail-none', { mail })) });
};
P.mailPicked = s => P.mailPicks(s).find(x => ['waiting', 'running', 'done', 'held'].includes(x.st.state)) || null;
P.mailOpen = s => {
  s = obj(s); const id = String(s.id == null ? '' : s.id);
  if (s.kind === 'heldmail') return !!P.role(id) && !P.heldKey(id);
  return s.kind === 'mail' && !P.mailPicked(s);
};
/* P.waits(): what only he can answer, most urgent first: interview, debrief, mail, reply, call, decide, questions, as [{ kind, n, words, tab, section, id }].
   The kinds are keys he never reads. What he reads is words, with no full stop: "Interview with <company> today", "1 debrief", "2 mails"
   (the mail steps of Home that P.mailOpen reads open), "1 reply",
   "5 decisions" (kind call: his decisions), "39 roles to decide", "8 facts to fill in" (kind questions: the facts a form asked for).
   interview: the one that is coming up, today or later. It also carries short ("interview today"), the words a phone's one line uses, and co.
   debrief: the same interview once its day has gone by, until he presses Debrief (the press debrief:<id>). It carries co.
   decide carries left, the roles that hold no press waiting for Claude, and its words count those: what still waits on him.
   It follows his presses and his saved answers. Setup steps are not among them: an agent that waits on one needs a look, by the one
   flag of the build (look of page_system.agents), and Home's Agents row says so (agentsNeed of s-agents.js). */
P.waits = () => {
  const out = [], iv = obj(PD.header).interview;
  /* an interview whose round they cancelled or moved on this page waits on no one but them: no interview and no debrief */
  if (iv && iv.day && iv.co && !P.roomOff(String(iv.id == null ? '' : iv.id))) {
    const id = String(iv.id == null ? '' : iv.id), co = String(iv.co);
    const step = P.roomStep(iv.day, P.roomGiven(id) || 'prep', id);
    if (step === 'prep') { const near = P.near(iv.day); out.push({ kind: 'interview', n: 1, words: `Interview with ${co} ${near}`, short: 'interview ' + near, tab: 'interviews', section: 'open', id, co }); }
    else if (!P.roomLater(id) && !P.pressed('debrief:' + id)) out.push({ kind: 'debrief', n: 1, words: '1 debrief', tab: 'interviews', section: 'open', id, co });
  }
  const ml = arr(obj(PD.home).steps).filter(P.mailOpen).length;
  if (ml) out.push({ kind: 'mail', n: ml, words: P.plural(ml, 'mail'), tab: 'home', section: 'today', id: '' });
  const rp = repliesOpen();
  if (rp.n) out.push({ kind: 'reply', n: rp.n, words: P.plural(rp.n, 'reply', 'replies'), tab: 'applications', section: 'heard', id: rp.id });
  const qs = Array.isArray(PD.questions) ? P.openQuestions() : arr(obj(obj(PD.settings).decisions).open).filter(x => x && x.id != null && P.decisionOpen(x.id));
  if (qs.length) out.push({ kind: 'call', n: qs.length, words: P.plural(qs.length, 'decision'), tab: 'settings', section: 'decisions', id: String(qs[0].id == null ? '' : qs[0].id) });
  const d = P.n('decide') || 0, left = Math.max(0, d - P.pending('decide'));
  if (d) out.push({ kind: 'decide', n: d, left, words: `${P.plural(left || d, 'role')} to decide`, tab: 'applications', section: 'decide', id: '' });
  /* the facts to fill in: from the profile once P.profileMore read it (its part open), else the count the build wrote beside Profile */
  const facts = arr(obj(obj(PD.profile).open).items);
  const f = facts.length ? facts.filter(x => x && P.factOpen(x.id)).length : (Number(obj(obj(PD.side).profile).questions) || 0);
  if (f) out.push({ kind: 'questions', n: f, words: `${P.plural(f, 'fact')} to fill in`, tab: 'profile', section: 'questions', id: '' });
  return out;
};

/* P.factOpen(id): a fact to fill in, or a change to his presence, still waits on him: no answer of his waits for Claude or went in
   (P.saveState of profile). The header's count (P.waits) and Profile's counts, lists and cards read this one rule. */
P.factOpen = id => !['waiting', 'applied'].includes(obj(typeof P.saveState === 'function' ? P.saveState('profile', String(id)) : null).state);

/* The header, said from P.waits(): { one, two, parts, rest, more, all, first, phone(k) }.
   one: the interview that is coming up, "Interview with <company> today.", or '' when none is. first is where it goes.
   two: "Waiting on you: 1 debrief, 1 reply, 5 decisions, and more." It names three parts at most, the most urgent first
   (debrief, mails, reply, decisions, roles to decide, facts to fill in), then "and more" when it leaves any out. "Nothing waits on you." with nothing left.
   all: every part that waits on him now, in that order. rest: the ones two names (three at most). more: how many it leaves out.
   Roles to decide that all hold a press waiting for Claude wait on Claude, so they are not named. Setup steps stay out, as round 5 decided.
   The sentence is always whole: with no interview coming up it stands alone, and no part of it is moved up to line one.
   phone(k): the one line a phone shows, naming k things at most: "Waiting on you: 1 debrief, 1 reply, and more."
   While an interview is coming up the line opens with it in short words and drops the lead, so it still fits:
   "Interview tomorrow, 1 reply, and more." The shell lowers k until the line fits (drawHeader). */
const HEAD_ORDER = ['debrief', 'mail', 'reply', 'call', 'decide', 'questions'], HEAD_MOST = 3;
function headLines() {
  const none = obj(PD.header).none || 'Nothing waits on you.';
  const parts = P.waits(), iv = parts.find(x => x.kind === 'interview') || null;
  const all = HEAD_ORDER.map(k => parts.find(x => x.kind === k)).filter(x => x && !(x.kind === 'decide' && !x.left));
  const rest = all.slice(0, HEAD_MOST), more = all.length - rest.length;
  const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
  const names = (iv ? [cap(String(iv.short || iv.words))] : []).concat(all.map(x => x.words));
  const phone = k => { k = Math.max(1, Math.min(k == null ? HEAD_MOST : k, names.length)); return names.length ? `${iv ? '' : 'Waiting on you: '}${names.slice(0, k).join(', ')}${k < names.length ? ', and more' : ''}.` : none; };
  return { one: iv ? iv.words + '.' : '', two: all.length ? `Waiting on you: ${rest.map(x => x.words).join(', ')}${more ? ', and more' : ''}.` : none, parts, rest, more, all, first: iv, phone, things: names.length };
}
P.headLines = headLines;
/* the two lines as html. On a laptop each part of line two is a link to its place, "and more" opens Home, and line one opens the interview. */
function sayHtml(H, home) {
  const upd = P.updated(), u = upd ? `<span class="hd-upd">${esc(upd)}</span>` : '';
  if (home) return u ? `<p class="hd-2">${u}</p>` : '';   /* on Home the first block says the rest */
  const to = x => esc(P.href(x.tab, x.section));
  const one = !H.one ? '' : H.first ? `<a class="hd-1" href="${to(H.first)}">${esc(H.one)}</a>` : `<p class="hd-1">${esc(H.one)}</p>`;
  const more = H.more ? `, <a class="hd-more" href="${esc(P.href('home', 'today'))}">and more</a>` : '';
  /* the sentence opens with the round mark of what waits on him, the one the path of a role is drawn with */
  const list = !H.two ? '' : H.rest.length ? `<span class="hd-w">${P.ui.dot('you')}Waiting on you:</span> ${H.rest.map(x => `<a href="${to(x)}">${esc(x.words)}</a>`).join(', ')}${more}.` : esc(H.two);
  /* with no interview the sentence takes the first line, and the Updated words the second */
  if (!one) return (list ? `<p class="hd-1 hd-list">${list}</p>` : '') + (u ? `<p class="hd-2">${u}</p>` : '');
  return one + (list || u ? `<p class="hd-2">${list}${list && u ? ' ' : ''}${u}</p>` : '');
}
/* Laptop: the name sits with the tabs, and the header holds the two lines (Home: the Updated words alone).
   Phone: Home shows the name alone. Every other tab shows one line, never two, as one door to Home, where each thing that waits has its row.
   The line names three things at most. While it is wider than the screen it names one fewer, down to one. */
/* The line of the state of the page (P.pageLine, read-5): why nothing saves here, on every tab and at every width, under the header. */
const pageLineHtml = () => { const t = typeof P.pageLine === 'function' ? String(P.pageLine() || '') : ''; return t ? `<p class="hd-line" role="status">${esc(t)}</p>` : ''; };
function drawHeader() {
  const H = headLines(), home = S.at.tab === 'home', state = pageLineHtml();
  if (P.phone()) {
    /* Home on a phone draws no line of its own over the tabs: its first block says what waits. The name stays for a screen reader. */
    if (home) { put(E.hd, `<div class="hd-in${state ? '' : ' hd-none'}"><h1 class="sr">Job Search Control</h1>${state}</div>`); return ''; }
    const mark = H.things ? P.ui.dot('you') : '';   /* something waits on him: the line opens with the warm round mark */
    const line = k => `<div class="hd-in"><a class="hd-go" href="${esc(P.href('home', 'today'))}"><span class="hd-1">${mark}${esc(H.phone(k))}</span></a>${state}</div>`;
    let k = Math.min(HEAD_MOST, H.things || 1);
    put(E.hd, line(k));
    const wide = () => { const el = E.hd.querySelector('.hd-1'); return !!el && el.scrollWidth > el.clientWidth + 1; };
    while (k > 1 && wide()) put(E.hd, line(--k));
    const go = E.hd.querySelector('.hd-go');
    if (go) go.classList.toggle('hd-wrap', wide());   /* one thing alone is still too wide: it takes a second line and no word is cut */
    return '';
  }
  const say = sayHtml(H, home);
  put(E.hd, `<div class="hd-in">${say ? `<div class="hd-say">${say}</div>` : ''}${state}</div>`);
  return home ? sayHtml(H, false) : say;
}
/* On a phone the word Home carries the warm round mark while something waits on him: the tabs stay in sight when the waiting line has scrolled away. */
function drawTabs() {
  const phone = P.phone(), name = phone ? '' : '<h1 class="hd-name">Job Search Control</h1>';
  const waits = phone && headLines().things > 0;
  const mark = waits ? `${P.ui.dot('you')}<span class="sr">Something waits on you.</span>` : '';
  put(E.tabs, `<div class="slide"><div class="slide-in">${name}${TABS.map(t => `<a class="tab${t.key === 'home' && mark ? ' tab-waits' : ''}" href="${esc(P.href(t.key))}"${t.key === S.at.tab ? ' aria-current="page"' : ''}>${esc(t.label)}${t.key === 'home' ? mark : ''}</a>`).join('')}</div></div>`);
}
/* The side list of the open tab: words in a column on a laptop, words in one row that slides on a phone, the open one filled.
   On Applications its first five entries are the path of a role, drawn by the piece Home and Agents use (pathSteps): a column on a laptop, the strip on a phone.
   A count that waits on him takes the warm state colour. It turns grey once every role left on that list holds a press that waits for Claude. */
function drawSide() {
  const t = TAB[S.at.tab], path = {};
  if (t.key === 'applications') for (const st of P.pathSteps()) path[st.key] = st;
  const of = s => {
    const d = REG[t.key] && REG[t.key][s[0]], c = sideCount(t.key, s[0]);
    let waits = s[2] === 'W', said = false;
    if (d && d.waits !== undefined) { said = true; try { waits = !!(typeof d.waits === 'function' ? d.waits() : d.waits); } catch (e) { console.error(e); } }
    else if (waits && t.key === 'applications' && c > 0 && obj(PD.order)[s[0]]) waits = c > P.pending(s[0]);
    return { c, waits: waits && c > 0, said };
  };
  const steps = [], form = P.phone() ? 'strip' : 'col';
  const pathOf = () => `<div class="path path-${form}">${pathSteps(steps, { current: S.at.section, form })}</div>`;
  let items = '', placed = false;
  for (const s of t.secs) {
    if (s !== 'gap' && path[s[0]]) {
      const x = of(s), st = path[s[0]];
      /* the count beside the list is the one its module registered, and a module that says the list does not wait on him is believed */
      steps.push({ key: s[0], name: s[1], n: x.c == null ? st.n : x.c, tab: t.key, section: s[0], state: x.said ? (x.waits ? 'you' : st.state === 'you' ? '' : st.state) : st.state });
      continue;
    }
    if (steps.length && !placed) { placed = true; items += pathOf(); }
    if (s === 'gap') { items += '<span class="gap"></span>'; continue; }
    if (!secOn(t.key, s[0])) continue;
    const x = of(s), count = x.c == null ? '' : `<span class="c${x.waits ? ' waits' : ''}">${esc(x.c)}</span>`;
    items += `<a href="${esc(P.href(t.key, s[0]))}"${s[0] === S.at.section ? ' aria-current="true"' : ''}><span>${esc(s[1])}</span>${count}</a>`;
  }
  if (steps.length && !placed) items += pathOf();
  /* a tab with no path strip wraps its words on a phone, so every section is in sight with no sliding (T27 session 4) */
  sideHeight(put(E.side, `<div class="slide"><nav class="index slide-in${steps.length ? '' : ' index-wrap'}" aria-label="Sections of ${esc(t.label)}">${items}</nav></div>`));
}
/* The height of the pinned row of sections, as --side-h on the frame, which scrolls: what scrolls into view stops under the row however
   many lines it takes (app.css .phone #frame). Read when the row is drawn anew, and by a watch when a narrower or wider screen wraps it
   again, so a draw that leaves the row as it was reads nothing. */
let sideSeen = null;
const sideSet = () => { const f = document.getElementById('frame'); if (f && E.side) f.style.setProperty('--side-h', E.side.offsetHeight + 'px'); };
function sideHeight(changed) {
  if (changed) sideSet();
  if (sideSeen || typeof ResizeObserver !== 'function' || !E.side) return;
  sideSeen = new ResizeObserver(sideSet);
  sideSeen.observe(E.side);
}
function drawView() {
  const { tab, section } = S.at, d = REG[tab] && REG[tab][section];
  S.dock = '';
  let html;
  if (!d) html = '<p class="empty">This screen is not drawn yet.</p>';
  else {
    try { html = String(d.draw(P.at) || ''); }
    catch (e) { console.error(`P: ${tab}/${section} did not draw`, e); html = '<p class="empty">This screen did not draw. Reload the page.</p>'; }
  }
  E.frame.dataset.tab = tab; E.frame.dataset.section = section;
  const sec = TAB[tab].secs.find(s => s !== 'gap' && s[0] === section);
  E.view.setAttribute('aria-label', `${TAB[tab].label}, ${sec ? sec[1] : section}`);
  put(E.view, html);
  if (d && typeof d.after === 'function') { try { d.after(E.view); } catch (e) { console.error(e); } }
}
function drawDrawer() {
  const d = S.drawer;
  if (!d) return;
  let o;
  try { o = obj(d.draw()); } catch (e) { console.error('P: the drawer did not draw', e); o = { title: '', body: '<p class="empty">This did not draw. Reload the page.</p>' }; }
  d.title = String(o.title || '');
  /* an agent opened from a role keeps the role beneath, and Close says where it goes back to */
  const under = P.drawer.beneath();
  /* o.quietClose: Close is drawn as a quiet word, for a head whose first line already holds a quiet way back (the walk), so that line has one weight */
  const close = `<button type="button" class="btn${o.quietClose ? ' quiet' : ''}" data-act="close-drawer">${under ? esc('Back to ' + under.name) : 'Close'}</button>`;
  E.drawer.setAttribute('aria-label', o.title || 'Record');
  put(E.drawer, `<div class="dr-mini"><span class="dr-mini-t">${esc(o.title || '')}</span>${o.mini || ''}${close}</div>` +
    `<div class="dr-scroll" tabindex="-1"><div class="dr-head"><div>${o.head || `<h2>${esc(o.title || '')}</h2>`}</div>${close}</div><div class="dr-body">${o.body || ''}</div></div>` +
    (o.foot ? `<div class="dr-foot">${o.foot}</div>` : ''));
}
/* m.more: html more.js draws under an answer, such as the buttons a chat offers */
function msgHtml(m, i) {
  m = obj(m);
  const you = m.who === 'you';
  const offer = m.offer ? P.ui.button(m.offer.label, m.offer.act, m.offer.kind || 'main', m.offer.data) : '';
  const acts = you ? '' : `<div class="msg-acts">${m.copy === false || !m.text ? '' : P.ui.copy(m.text)}${offer}</div>`;
  return `<div class="msg ${you ? 'you' : 'claude'}" data-m="msg-${i}"><span class="who">${you ? 'You' : 'Claude'}${m.tag ? P.ui.tag(m.tag) : ''}</span><div class="msg-text">${esc(m.text)}</div>${m.more || ''}${acts}</div>`;
}
/* A chat is drawn from its spec, or from what its live() gives at each draw: { messages, line, busy, chips } (P.chat of more.js) */
function drawChat() {
  const c = S.chat;
  if (!c) return;
  const v = typeof c.live === 'function' ? obj(c.live()) : { messages: c.messages };
  E.chat.classList.toggle('beside', !!S.drawer && !P.phone() && E.stage.clientWidth >= 1240);
  E.chat.setAttribute('aria-label', c.title);
  const chips = arr(v.chips).length ? `<div class="suggest">${arr(v.chips).map(t => `<button type="button" class="btn quiet" data-act="chat-suggest" data-text="${esc(t)}">${esc(t)}</button>`).join('')}</div>` : '';
  const go = v.busy ? '<button type="button" class="btn" data-act="chat-stop">Stop</button>' : '<button type="button" class="btn main" data-act="chat-ask">Ask</button>';
  put(E.chat, `<div class="chat-head"><div><h2>${esc(c.title)}</h2>${c.sub ? `<p class="cap">${esc(c.sub)}</p>` : ''}${c.cap ? `<p class="cap">${esc(c.cap)}</p>` : ''}</div><button type="button" class="btn" data-act="close-chat">Close</button></div>` +
    `<div class="chat-log" aria-live="polite">${arr(v.messages).map(msgHtml).join('')}${v.line ? `<p class="cap chat-line">${esc(v.line)}</p>` : ''}</div>` +
    `<div class="chat-form">${chips}<div class="send"><textarea rows="1" maxlength="2000" data-keep="chat-box" data-enter="chat-ask" aria-label="${esc(c.placeholder)}" placeholder="${esc(c.placeholder)}"${v.busy ? ' disabled' : ''}></textarea>${go}</div></div>`);
}
function drawDock() {
  const on = !!S.dock;
  E.dock.hidden = !on;
  put(E.dock, on ? `<div class="dock-in">${S.dock}</div>` : '');
  E.stage.style.setProperty('--dock-h', on ? E.dock.offsetHeight + 'px' : '0px');
}
/* focus is found again when the thing that held it was drawn anew */
function sigOf(el) {
  if (!el || !el.getAttribute || el === document.body) return '';
  if (el.id) return '#' + cssq(el.id);
  let s = '';
  for (const k of ['act', 'id', 'i', 'key', 'keep', 'list', 'name', 'tab']) { const v = el.getAttribute('data-' + k); if (v != null) s += `[data-${k}="${cssq(v)}"]`; }
  const href = el.getAttribute('href'); if (href) s += `[href="${cssq(href)}"]`;
  return s ? el.nodeName.toLowerCase() + s : '';
}
function trail(el) { const out = []; for (let e = el, i = 0; e && e !== document.body && i < 6; e = e.parentElement, i++) { const s = sigOf(e); if (s) out.push(s); } return out; }
const FOCUSABLE = 'a[href], button:not(:disabled), input:not(:disabled), textarea:not(:disabled), select:not(:disabled), summary, [tabindex]:not([tabindex="-1"])';
const shown = el => !!(el && el.getClientRects().length);
function focusIn(root) { const el = Array.from(root.querySelectorAll(FOCUSABLE)).find(shown); (el || root).focus({ preventScroll: true }); }
/* Where focus lands when an overlay opens. The drawer takes it on its own scroll area, which shows no ring: no blue box sits on the first link
   of a record, an agent or the walk, the next Tab goes to the first link or button inside, and the arrow keys scroll it.
   A sheet takes it on its first button, as a menu does. */
function landIn(root) {
  const area = root === E.drawer ? root.querySelector('.dr-scroll') : null;
  if (area) area.focus({ preventScroll: true }); else focusIn(root);
}
function refocus(sigs, root) {
  for (const s of sigs) {
    let el = null;
    try { el = (root || document).querySelector(s); } catch (e) { el = null; }
    if (el && shown(el)) { if (el.matches(FOCUSABLE)) el.focus({ preventScroll: true }); else focusIn(el); return true; }
  }
  return false;
}
const rootOf = el => (el && el.closest && el.closest('#sheet, #chat, #drawer, #note, #dock, #frame')) || null;

function render() {
  if (!S.booted) return;
  if (S.rendering) { S.again = true; return; }
  S.rendering = true;
  const act = document.activeElement, sigs = trail(act), root = rootOf(act);
  try {
    measure();
    const longSay = drawHeader(); drawTabs(); fitHeader(longSay);
    drawSide(); drawView();
    if (sightChanged()) drawView();   /* the filter, the set or the search changed under a tick: the ticks went, so the list is drawn once more without them */
    drawDrawer(); drawChat(); drawDock();
    for (const fn of HOOKS.render) { try { fn(); } catch (e) { console.error(e); } }
    after();
    if (act && act !== document.body && !act.isConnected && root && root.isConnected && !refocus(sigs, root)) (root === E.frame ? E.view : root).focus({ preventScroll: true });
  } finally { S.rendering = false; }
  if (S.again) { S.again = false; render(); }
}
P.render = render;

/* after each draw: boxes get back what he typed, rows that slide get their cut item and their fade */
function after() {
  for (const el of document.querySelectorAll('[data-keep]')) {
    const k = el.getAttribute('data-keep'), v = S.kept.get(k) || '';
    if ((el !== document.activeElement || S.forced.has(k)) && el.value !== v) el.value = v;
  }
  S.forced.clear();
  for (const el of document.querySelectorAll('.slide')) wireSlide(el);
}
function fade(sl, sc) {
  const max = sc.scrollWidth - sc.clientWidth;
  sl.classList.toggle('more-l', max > 1 && sc.scrollLeft > 4);
  sl.classList.toggle('more-r', max > 1 && sc.scrollLeft < max - 4);
}
function wireSlide(sl) {
  const sc = sl.querySelector('.slide-in');
  if (!sc) return;
  if (!sc._wired) { sc._wired = true; sc.addEventListener('scroll', () => fade(sl, sc), { passive: true }); }
  sc.style.columnGap = '';
  if (sc.scrollWidth - sc.clientWidth > 1) {
    /* the row ends on a cut item: when its edge falls between two items, the gap grows a little until one is cut */
    const base = parseFloat(getComputedStyle(sc).columnGap) || 8, kids = Array.from(sc.children).filter(shown);
    for (let add = 0; add <= 14; add += 2) {
      if (add) sc.style.columnGap = (base + add) + 'px';
      const edge = sc.getBoundingClientRect().right + sc.scrollLeft * 0;
      if (sc.scrollLeft > 4 || kids.some(k => { const r = k.getBoundingClientRect(); return r.left < edge - 14 && r.right > edge + 10; })) break;
      if (add === 14) sc.style.columnGap = '';
    }
    const cur = sc.querySelector('[aria-current]');
    if (cur && sc !== S.slid) {
      const r = cur.getBoundingClientRect(), b = sc.getBoundingClientRect();
      if (r.right > b.right - 24) sc.scrollLeft += r.right - b.right + 40;
      else if (r.left < b.left + 24) sc.scrollLeft -= b.left - r.left + 40;
    }
  }
  fade(sl, sc);
}
P.ui.slide = (html, cls) => `<div class="slide${cls ? ' ' + esc(cls) : ''}"><div class="slide-in">${html}</div></div>`;

/* ---------- laptop, a narrow window or a phone: classes on <html>, never a media query ---------- */
/* phone: the stage is under 700 px.  mid: from 700 to 1000 px, where a role's row is stacked as on a phone.
   wide: from 1100 px, when the name, the tabs and the two lines of the header fit on one pinned bar (fitHeader, after each draw).
   small-screen: the window itself is under 700 px, as on a real phone. */
P.phone = () => document.documentElement.classList.contains('phone');
P.mid = () => document.documentElement.classList.contains('mid');
P.small = () => window.innerWidth < 700;   /* a real phone */
/* The row of a role is stacked while the stage is under 1200 px: under that the one row has too little room left for the company and the role,
   and at 1100 px it cut 18 of the 39 names of To decide. P.stacked() says which form ui.row draws. The class mid stays 700 to 1000 px. */
let STACK = false;
P.stacked = () => STACK;
function measure() {
  const h = document.documentElement, was = h.classList.contains('phone'), wasMid = h.classList.contains('mid'), wasStack = STACK;
  h.classList.toggle('small-screen', P.small());
  const w = E.stage ? E.stage.clientWidth : window.innerWidth;
  const now = w < 700, mid = !now && w < 1000;
  h.classList.toggle('phone', !!now);
  h.classList.toggle('mid', mid);
  if (E.stage) E.stage.classList.toggle('mid', mid);   /* the stage carries it too */
  if (now) h.classList.remove('wide');
  STACK = !!now || w < 1200;
  return was !== !!now || wasMid !== mid || wasStack !== STACK;
}
/* The header on one pinned bar. It is tried from 1100 px and kept only when the two lines clear the last tab by 24 px,
   measured on the long form of the lines (the one every tab but Home shows), so the bar never changes form between tabs. */
const FIT = { key: '', html: '', w: 0 };
function sayWidth(html) {
  if (FIT.html === html && FIT.w) return FIT.w;
  const m = document.createElement('div');
  m.className = 'hd-say hd-measure';
  m.innerHTML = html;
  E.hd.appendChild(m);
  FIT.html = html; FIT.w = m.offsetWidth;
  m.remove();
  return FIT.w;
}
function fitHeader(longSay) {
  const h = document.documentElement, w = E.stage.clientWidth;
  /* while the page says why nothing saves (P.pageLine), the header keeps its form of two lines over the tabs, so that line has its room */
  if (P.phone() || w < 1100 || pageLineHtml()) { h.classList.remove('wide'); FIT.key = ''; return; }
  const key = w + '|' + longSay;
  if (FIT.key === key) return;
  FIT.key = key;
  h.classList.add('wide');
  const last = E.tabs.querySelector('.tab:last-child'), box = E.hd.querySelector('.hd-in');
  if (!last || !box) return;
  const cs = getComputedStyle(box), right = box.getBoundingClientRect().right - (parseFloat(cs.paddingRight) || 0);
  if (right - sayWidth(longSay) - last.getBoundingClientRect().right < 24) h.classList.remove('wide');
}

/* ---------- overlays: focus moves in when one opens and back when it closes, and Escape closes the top one ---------- */
/* The note is the last thing in the layer, so it shows above whatever is open. */
function setInert() {
  const names = S.layers.map(l => l.name), has = n => names.includes(n);
  const sheetModal = has('sheet') && P.phone();
  E.frame.inert = has('drawer') || has('chat') || sheetModal;
  E.dock.inert = E.frame.inert;
  E.drawer.inert = sheetModal || (has('chat') && !E.chat.classList.contains('beside'));
  E.chat.inert = sheetModal;
  E.scrim.hidden = !(has('drawer') || has('chat') || sheetModal);
  E.layer.classList.toggle('sheet-open', sheetModal);
}
function pushLayer(name, el, close, from) {
  if (S.layers.some(l => l.name === name)) return;
  const a = from && from.isConnected ? from : document.activeElement;
  S.layers.push({ name, el, close, from: a, sigs: trail(a), root: rootOf(a) });
  setInert();
  landIn(el);
}
function popLayer(name, quiet) {
  const i = S.layers.findIndex(l => l.name === name);
  if (i < 0) return;
  const l = S.layers.splice(i, 1)[0];
  setInert();
  if (quiet) return;
  if (l.from && l.from.isConnected && shown(l.from)) l.from.focus({ preventScroll: true });
  else if (!(l.root && l.root.isConnected && refocus(l.sigs, l.root))) { const top = S.layers[S.layers.length - 1]; (top ? top.el : E.view).focus({ preventScroll: true }); }
}
P.layer = { push: pushLayer, pop: popLayer, top: () => { const l = S.layers[S.layers.length - 1]; return l ? l.name : ''; } };

/* the drawer: a role, an agent or the walk. A panel on the right on a laptop, full screen on a phone. */
const runSafe = fn => { if (typeof fn === 'function') { try { fn(); } catch (e) { console.error(e); } } };
function shutDrawer(quiet) {
  const d = S.drawer;
  if (!d) return;
  S.drawer = null;
  if (S.chat) closeChat(true);
  E.drawer.hidden = true; E.drawer.classList.remove('scrolled');
  put(E.drawer, '');
  popLayer('drawer', quiet);
  runSafe(d.onClose);
  if (d.under) runSafe(d.under.onClose);
}
/* an agent, and a file opened from a record (P.file), stand over what is open and go back to it */
const isAgent = key => /^(agent|file)-/.test(String(key || ''));
/* the agent closes and what it was opened over shows again, where he left it. popped: the step the agent added to the browser's history is left behind. */
function backUnder(popped) {
  const d = S.drawer, u = d.under;
  if (S.chat) closeChat(true);
  S.drawer = { key: u.key, draw: u.draw, onClose: u.onClose, steps: Math.max(0, d.steps - (popped ? 1 : 0)), under: null, over: false, title: u.title };
  runSafe(d.onClose);
  S.at = { tab: S.at.tab, section: S.at.section, open: u.key };
  render();
  const sc = E.drawer.querySelector('.dr-scroll');
  if (sc) sc.scrollTop = u.top || 0;
  E.drawer.classList.remove('scrolled');
  landIn(E.drawer);
}
/* closing steps back over what the drawer added to the browser's history, so Back never opens it again. The timer sets the address where the browser does not step. */
function stepBack(n) {
  S.backWait = { then: null, timer: setTimeout(() => { S.backWait = null; setAddress(P.href(S.at.tab, S.at.section, S.at.open), true); }, 400) };
  try { if (n > 1) history.go(-n); else history.back(); } catch (e) { /* the timer sets the address */ }
}
P.drawer = {
  /* spec: { key, draw, onClose }. draw() gives { title, head, body, foot, mini } and runs again on every P.render().
     An agent opened while a role, a reply or the walk is open keeps that one beneath: Close then reads "Back to" and its name and goes back to it.
     The agent adds its own step to the browser's history (over), so the browser's Back goes back to the role too. steps counts what the drawer added. */
  open(spec) {
    spec = obj(spec);
    if (typeof spec.draw !== 'function') { console.warn('P.drawer.open: it needs a draw function'); return; }
    const cur = S.drawer, fresh = !cur, key = String(spec.key || ''), swap = !fresh && cur.key !== key;
    if (S.sheet) closeSheet(true);
    if (swap && S.chat) closeChat(true);
    let under = fresh ? null : cur.under || null, over = fresh ? false : !!cur.over, onto = false;
    if (swap) {
      const sc = E.drawer.querySelector('.dr-scroll');
      if (!isAgent(key)) { under = null; over = false; }   /* a role takes the place of what was open, as before */
      else if (!isAgent(cur.key) && cur.key) { under = { key: cur.key, draw: cur.draw, onClose: cur.onClose, title: cur.title || '', top: sc ? sc.scrollTop : 0 }; over = false; onto = true; }
    }
    const steps = fresh ? 0 : cur.steps;
    S.drawer = { key, draw: spec.draw, onClose: spec.onClose, steps, under, over, title: '' };
    if (key && S.at.open !== key) {
      S.at = { tab: S.at.tab, section: S.at.section, open: key };
      const stepped = setAddress(P.href(S.at.tab, S.at.section, key), !(fresh || onto));
      if (stepped) { S.drawer.steps = steps + 1; if (onto) S.drawer.over = true; }
    } else if (onto) { S.drawer.steps = steps + 1; S.drawer.over = true; }   /* opened from the address, by Forward: the browser made the step */
    E.drawer.hidden = false;
    render();
    if (fresh) pushLayer('drawer', E.drawer);
    if (fresh || swap) { const sc = E.drawer.querySelector('.dr-scroll'); if (sc) sc.scrollTop = 0; E.drawer.classList.remove('scrolled'); if (swap) landIn(E.drawer); }
  },
  /* what an agent was opened over: { kind: 'role' | 'reply' | 'walk', id, name }, or null. name is the company, or the title of the walk. */
  beneath() {
    const u = S.drawer && S.drawer.under;
    if (!u) return null;
    const i = u.key.indexOf('-'), kind = i < 0 ? u.key : u.key.slice(0, i), id = i < 0 ? '' : u.key.slice(i + 1);
    const r = kind === 'role' || kind === 'reply' ? obj(PD.roles)[id] : null;
    return { kind, id, name: (r && r.co) || u.title || 'the record' };
  },
  /* closes it. The address goes back to #tab/section, and Back does not open it again. With a role beneath, it goes back to the role,
     and the browser's Back does the same (apply). */
  close() {
    const d = S.drawer;
    if (!d) return;
    if (d.under) {
      const u = d.under, popped = !!d.over && !S.backWait;
      backUnder(popped);
      if (popped) stepBack(1);
      else setAddress(P.href(S.at.tab, S.at.section, u.key), true);
      return;
    }
    const hadKey = !!S.at.open;
    shutDrawer();
    if (hadKey) {
      S.at = { tab: S.at.tab, section: S.at.section, open: '' };
      if (d.steps >= 1 && !S.backWait) stepBack(d.steps);
      else setAddress(P.href(S.at.tab, S.at.section), true);
    }
    render();
  },
  isOpen: () => !!S.drawer,
  get key() { return S.drawer ? S.drawer.key : ''; },
};

/* the chat panel: beside the drawer on a laptop, over it on a phone. Each chat of more.js gives its own line (cap). */
function closeChat(quiet) {
  if (!S.chat) return;
  const c = S.chat;
  S.chat = null;
  E.chat.hidden = true; put(E.chat, '');
  popLayer('chat', quiet);
  runSafe(c.onClose);
}
P.chat = {
  /* spec: { title, sub, cap, messages: [{ who: 'you' | 'claude', text, tag, offer: { label, act, data }, more }], placeholder, answer(text) }.
     The chats that ask Claude (more.js) give live() in place of messages, send(text) in place of answer, and stop() and onClose(). */
  open(spec) {
    spec = obj(spec);
    const fresh = !S.chat;
    if (S.sheet) closeSheet(true);
    if (S.chat && S.chat.onClose !== spec.onClose) runSafe(S.chat.onClose);
    S.chat = { title: spec.title || 'Ask Claude', sub: spec.sub || '', cap: spec.cap || '', messages: arr(spec.messages).slice(), placeholder: spec.placeholder || 'Ask Claude',
      answer: spec.answer, live: spec.live, send: spec.send, stop: spec.stop, onClose: spec.onClose };
    P.keep('chat-box', '');
    E.chat.hidden = false;
    render();
    if (fresh) pushLayer('chat', E.chat);
    setInert();
    const log = E.chat.querySelector('.chat-log'); if (log) log.scrollTop = log.scrollHeight;
    const box = E.chat.querySelector('textarea'); if (box) box.focus({ preventScroll: true });
  },
  add(m) { if (!S.chat) return; S.chat.messages.push(obj(m)); render(); const log = E.chat.querySelector('.chat-log'); if (log) log.scrollTop = log.scrollHeight; },
  close() { closeChat(false); render(); },
  isOpen: () => !!S.chat,
};

/* More: a small menu under the button on a laptop, a sheet from the bottom on a phone */
function closeSheet(quiet) {
  if (!S.sheet) return;
  S.sheet = null;
  E.sheet.hidden = true; put(E.sheet, '');
  popLayer('sheet', quiet);
}
function placeSheet() {
  const s = S.sheet;
  if (!s) return;
  E.sheet.style.left = ''; E.sheet.style.top = '';
  if (P.phone() || !s.anchor || !s.anchor.isConnected) return;
  const sr = E.stage.getBoundingClientRect(), ar = s.anchor.getBoundingClientRect(), w = E.sheet.offsetWidth, h = E.sheet.offsetHeight;
  let left = ar.right - sr.left - w, top = ar.bottom - sr.top + 4;
  if (top + h > sr.height - 8) top = ar.top - sr.top - h - 4;
  E.sheet.style.left = Math.max(8, Math.min(left, sr.width - w - 8)) + 'px';
  E.sheet.style.top = Math.max(8, top) + 'px';
}
function itemHtml(it) {
  if (it === 'gap') return '<span class="gap"></span>';
  it = obj(it);
  if (it.html) return String(it.html);
  if (!rowActFits(it.act, it.data)) return '';
  return `<button type="button" class="sheet-item" role="menuitem" data-act="${esc(it.act || '')}"${attrs(it.data)}><span>${esc(it.label)}</span>${it.mark ? `<span class="mark">${esc(it.mark)}</span>` : ''}</button>`;
}
P.sheet = {
  /* spec: { title, sub, items: [{ label, act, data, mark } or 'gap'], html, anchor }
     On a phone: the title in 16 px (a row gives the company) with sub under it in grey (the role), Close as a quiet word at the top right,
     then the items as plain rows 48 px tall with a thin line between them. On a laptop: a small menu under the button, with no head. */
  open(spec) {
    spec = obj(spec);
    closeSheet(true);
    S.sheet = { anchor: spec.anchor || document.activeElement };
    E.sheet.hidden = false;
    E.sheet.setAttribute('aria-label', spec.title || 'More');
    const items = arr(spec.items).filter(Boolean);
    put(E.sheet, `<div class="sheet-head"><div><p class="sheet-title">${esc(spec.title || 'More')}</p>${spec.sub ? `<p class="cap sheet-sub">${esc(spec.sub)}</p>` : ''}</div>` +
      `<button type="button" class="btn quiet sheet-close" data-act="close-sheet">Close</button></div>` +
      (items.length ? `<div class="sheet-items">${items.map(itemHtml).join('')}</div>` : '') + (spec.html ? `<div class="sheet-more">${spec.html}</div>` : ''));
    placeSheet();
    pushLayer('sheet', E.sheet, null, S.sheet.anchor);
  },
  close() { closeSheet(false); },
  isOpen: () => !!S.sheet,
};

/* the one line after a press, at the bottom. It leaves by itself and carries one Undo. */
function leaveNote(undone) {
  const n = S.note;
  if (!n) return;
  S.note = null; clearTimeout(n.timer);
  const had = E.note.contains(document.activeElement);
  E.note.hidden = true; put(E.note, '');
  if (had) E.view.focus({ preventScroll: true });
  if (!undone && typeof n.onLeave === 'function') { try { n.onLeave(); } catch (e) { console.error(e); } }
}
function armNote() {
  const n = S.note;
  if (!n) return;
  clearTimeout(n.timer);
  n.timer = setTimeout(() => { if (S.note !== n) return; if (E.note.matches(':hover') || E.note.contains(document.activeElement)) armNote(); else leaveNote(false); }, n.long ? 10000 : 7000);
}
/* an address outside the page, as a link that opens in a new tab. Only http and https make a link. */
const outLink = (url, text) => (/^https?:\/\//i.test(String(url || '')) ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : esc(text));
/* P.note('Judge 18 roles. Waiting for Claude.', { undo: 'judge:all' })   undo is a press key or a function. onLeave runs when it leaves without Undo.
   sub: a second line in grey. link: { text, url }, a last sentence that is a link out of the page. */
P.note = (text, o) => {
  o = obj(o);
  leaveNote(false);
  S.note = { undo: o.undo, onLeave: o.onLeave, timer: 0, long: !!(o.sub || o.link) };
  E.note.hidden = false;
  const link = o.link && o.link.text ? ' ' + outLink(o.link.url, o.link.text) : '';
  put(E.note, `<div class="note-say"><p>${esc(text)}${link}</p>${o.sub ? `<p class="cap">${esc(o.sub)}</p>` : ''}</div>${o.undo ? '<div class="btns"><button type="button" class="btn" data-act="note-undo">Undo</button></div>' : ''}`);
  armNote();
};

/* the tick bar, stuck to the bottom once a row is ticked. Call it inside a section's draw function: each draw starts with an empty dock. */
P.dock = html => { S.dock = html ? String(html) : ''; if (!S.rendering && S.booted) drawDock(); };

/* ---------- ticks, shared by a list and the walk over it ---------- */
/* Ticks follow what is in sight: one press never acts on a role he cannot see. Every tick of every list is dropped, and the tick bar leaves, when
   1. the tab or the side entry changes (apply),
   2. the filters pressed on the open screen change: the buttons of class filter with aria-pressed="true", as P.ui.filters draws them (sightChanged),
   3. the words in the screen's box change, the one the key / jumps to (data-slash), since words typed there search (sightChanged),
   4. a module says so: P.ticks.see(list, key) in its draw function, where key names what the list shows now, or P.ticks.drop() from an act. */
const tickSet = list => (S.ticks[list] = S.ticks[list] || new Set());
function dropTicks() { let n = 0; for (const k of Object.keys(S.ticks)) { n += S.ticks[k].size; S.ticks[k].clear(); } return n; }
const SEEN = new Map();   /* list -> the key of what it showed at the last draw */
const SIGHT = { at: '', sig: '' };
function sightSig() {
  const on = Array.from(E.view.querySelectorAll('.filter[aria-pressed="true"]')).map(el => el.getAttribute('data-key') || el.textContent || '').sort().join('|');
  const box = E.view.querySelector('[data-slash][data-keep]');
  return on + '||' + (box ? String(S.kept.get(box.getAttribute('data-keep')) || '').trim() : '');
}
/* after the open section is drawn: true when what it shows changed while a tick was held. The ticks are dropped and the section is drawn once more. */
function sightChanged() {
  const at = S.at.tab + '/' + S.at.section, sig = sightSig(), same = SIGHT.at === at, was = SIGHT.sig;
  SIGHT.at = at; SIGHT.sig = sig;
  return same && was !== sig && dropTicks() > 0;
}
P.ticks = {
  max: { build: 12 },   /* a build takes 12 roles and no thirteenth */
  has: (list, id) => tickSet(list).has(String(id)),
  all: list => Array.from(tickSet(list)),
  count: list => tickSet(list).size,
  full: list => P.ticks.max[list] != null && tickSet(list).size >= P.ticks.max[list],
  set(list, ids) { const s = tickSet(list); s.clear(); for (const id of arr(ids)) { if (P.ticks.max[list] != null && s.size >= P.ticks.max[list]) break; s.add(String(id)); } render(); },
  toggle(list, id) { const s = tickSet(list); id = String(id); if (s.has(id)) s.delete(id); else if (!P.ticks.full(list)) s.add(id); render(); },
  clear(list) { tickSet(list).clear(); render(); },
  /* P.ticks.drop(): every tick of every list goes and the tick bar leaves. It gives how many it dropped. Call it from an act that changes what is in sight. */
  drop() { const n = dropTicks(); if (n && !S.rendering) render(); return n; },
  /* P.ticks.see(list, key): call it first in the draw function of a list that takes ticks. key is any string that names what the list shows now
     (the chosen filter, the set, the words searched). When it differs from the key of the draw before, every tick is dropped before the list is drawn,
     so the bar that draw makes is already at rest. It gives true when it dropped any. */
  see(list, key) { list = String(list); key = String(key == null ? '' : key); const had = SEEN.has(list), was = SEEN.get(list); SEEN.set(list, key); return had && was !== key && dropTicks() > 0; },
};

/* ---------- boxes keep what he typed across a draw ---------- */
P.kept = key => S.kept.get(String(key)) || '';
P.keep = (key, value) => { key = String(key); S.kept.set(key, String(value == null ? '' : value)); S.forced.add(key); if (S.booted && !S.rendering) { after(); syncSaves(key); } };
/* a fold opened or shut from code: P.fold('scores', true) */
P.fold = (k, open) => { S.folds.set(String(k), !!open); for (const el of document.querySelectorAll(`details[data-k="${cssq(k)}"]`)) el.open = !!open; };

/* ---------- a press and its states, contract section 4, the same on every tab ---------- */
const lineOf = p => { try { return typeof p.line === 'function' ? String(p.line(p.covers ? p.covers.length : (p.n || 0))) : String(p.line || ''); } catch (e) { return ''; } };
/* what starts Claude, said the same way wherever a press waits. P.howRun(true) ends on Chrome.
   P.howRun(chrome, true) is the sentence of a press over the day's limit: it does not run in a chat of the same day.
   timer: what the press timer takes (P.timerTakes, P.timerShare). true: it runs it at its next run, or a chat runs it sooner. 'some': it
   runs some of what waits, and a chat runs the rest. false: a chat he opens runs it. One rule for every line (G1, T27 session 2). */
const IN_CHAT = 'when you start a new chat in your job search folder';
P.howRun = (chrome, over, timer) => (timer === 'some' ? `Claude runs what you pressed ${IN_CHAT}. The press timer runs some of it at its next run.`
  : timer && !chrome ? (over ? `Claude runs it on a later day, at a press timer run or ${IN_CHAT}.` : `Claude runs what you pressed at the press timer's next run, or sooner ${IN_CHAT}.`)
    : (over ? `Claude runs it ${IN_CHAT} on a later day` : `Claude runs what you pressed ${IN_CHAT}`) + (chrome ? ', with Chrome open.' : '.'));
/* whether the press timer runs a new press of each of these actions, and how much of what waits it runs (store.js) */
P.timerTakes = acts => !!(P.store && typeof P.store.timerTakes === 'function' && P.store.timerTakes(acts));
P.timerShare = () => (P.store && typeof P.store.timerShare === 'function' ? P.store.timerShare() : false);
/* the line of a new press of these actions */
P.howRunOf = (acts, chrome, over) => P.howRun(chrome, over, P.timerTakes(acts));
/* what starts Claude on a saved change, the second line of the note after a save */
const REAL_SAVE = 'Claude applies it when you start a new chat in your job search folder.';
/* while Apply what you saved rides on a press timer that runs (P.store.applyRuns), the timer applies a save, and the chat line follows */
const realSave = () => (P.store && typeof P.store.applyRuns === 'function' && P.store.applyRuns()
  ? `The press timer applies it at its next run, or your next chat does. ${P.store.chatWaits}` : REAL_SAVE);
/* A press or a save the store writes no document for cannot be kept, so it is not drawn and says so in the console: every button
   the page draws stands for a document of the store map (P.store.docsOf, P.store.savesOf), and the walk of the page fails on this line. */
const notWritten = (what, key) => { console.warn(`P.${what}: no document of the store stands for the key "${key}", so nothing is drawn`); return null; };
/* A save whose key names a document of the store map but which holds nothing it can write (an empty box, a step or a value the page
   does not know) draws nothing too, and its console line says that. No screen draws such a save, so the walk fails on it as well. */
const holdsNothing = key => { console.warn(`P.save: the key "${key}" holds nothing the store can save (an empty box, or a step or a value it does not know), so nothing is drawn`); return null; };
/* the words of a press that waits: the tag and the note say the same */
const waitWords = p => (p.over ? "Waiting for Claude. Over today's limit." : p.chrome ? 'Waiting for Claude. Needs Chrome.' : 'Waiting for Claude');
const stop = s => (/[.!?]$/.test(s) ? s : s + '.');
const kindOf = key => { key = String(key); const i = key.indexOf(':'); return i < 0 ? [key, ''] : [key.slice(0, i), key.slice(i + 1)]; };
/* P.press({ key, line, agent, chrome, covers, atOnce, moves, over, note, undo })
   key: the same button anywhere shows the same state.  line: what Claude's work shows, such as 'Judge 18 roles', or a function of how many roles are left in it.
   agent: an agent key.  chrome: it needs Chrome.  covers: the keys of the single presses a batch stands for.  atOnce: it acts at once.
   moves: [{ id, to }] beside atOnce. Each role leaves its list as he presses and joins the list to: 'passed' (off every list), 'sent' (Waiting for news),
   'replied', or any other key of PD.order. P.ids, P.n, the counts beside the lists and the header follow, and Undo puts the roles back.
   note: the words of the note, or false for none.  undo: a function run when he takes it back.
   onFail: a function run once when a write of the press fails, after its drawing is taken back, so a screen puts back what he had.
   A press that waits says in its note, as a second grey line, what starts Claude (P.howRun). */
/* A press whose key store.js knows (P.store.docsOf) writes its documents first, each checked before any is written: one that does not fit
   draws nothing and its line shows in the note. p.docs holds [{ id, keys }], so Undo cancels them. A key the store writes nothing for
   draws nothing at all (notWritten), never Waiting for Claude, since no session would find it. A write that fails later takes the
   drawing back and says so. */
function dropDrawn(key) {
  const gone = S.presses.get(key);
  if (!gone) return;
  S.presses.delete(key);
  if (gone.covers) for (const k of gone.covers) if (S.cover.get(k) === key) S.cover.delete(k);
  for (const d of arr(gone.docs)) if (P.store.canUndo(d.id)) P.store.undo(d.id);
  S.v++;
  if (S.note && S.note.undo === key) S.note.undo = null;
  render();
}
P.press = spec => {
  spec = obj(spec);
  const key = String(spec.key || '');
  if (!key) { console.warn('P.press: it needs a key'); return null; }
  if (stale(S.presses.get(key))) { S.presses.delete(key); S.v++; }   /* its documents were undone in the database: nothing to take back */
  if (S.presses.has(key)) P.undo(key, true);
  const plan = P.store && typeof P.store.docsOf === 'function' ? P.store.docsOf(spec) : null;
  if (!plan) return notWritten('press', key);
  const made = P.store.pressAll(plan, key, () => {
    const q = S.presses.get(key);
    if (!q || q.docs !== made) return;
    dropDrawn(key);
    if (typeof spec.onFail === 'function') { try { spec.onFail(); } catch (e) { console.error('P.press: onFail threw', e); } }
  });
  if (!made) { render(); return null; }
  /* the roles a build could not take stay picked: they leave the press, and one line says how many (BUILD_MAX in the old page) */
  const left = new Set(arr(plan.left).map(String));
  const covers = spec.covers ? arr(spec.covers).map(String).filter(k => !left.has(k)) : null;
  const p = { kind: 'press', key, line: spec.line, agent: spec.agent || '', chrome: !!spec.chrome, over: !!spec.over, state: spec.atOnce ? 'atonce' : 'waiting', kept: true,
    covers, moves: spec.moves ? arr(spec.moves).filter(m => m && m.id != null && m.to && !left.has(kindOf(key)[0] + ':' + m.id)).map(m => ({ id: String(m.id), to: String(m.to) })) : null,
    n: spec.n, words: spec.words ? String(spec.words) : '', undo: spec.undo, seq: ++S.seq, docs: made, left: left.size, spec,
    timer: P.timerTakes(plan.map(d => d.action)) };
  S.presses.set(key, p); S.v++;
  if (p.covers) for (const k of p.covers) S.cover.set(k, key);
  /* the reason the roles stay picked: the cap of one build, or that they cannot be built now (plan.cant), or both */
  const cant = new Set(arr(plan.cant).map(String)), over = left.size - cant.size, max = P.ticks.max.build || 12;
  const stays = n => `${n === 1 ? 'stays' : 'stay'} picked`, can = n => `since ${n === 1 ? 'it cannot' : 'they cannot'} be built now`;
  const leftSay = !left.size ? '' : !cant.size ? ` ${P.plural(left.size, 'role')} ${stays(left.size)}, since one build takes ${max} at most.`
    : !over ? ` ${P.plural(left.size, 'role')} ${stays(left.size)}, ${can(left.size)}.`
      : ` ${P.plural(left.size, 'role')} ${stays(left.size)}: ${over} since one build takes ${max} at most, and ${cant.size} ${can(cant.size)}.`;
  if (spec.note !== false || left.size) P.note((spec.note || (p.state === 'atonce' ? `${lineOf(p)}. Done at once.` : `${lineOf(p)}. ${stop(waitWords(p))}`)) + leftSay, { undo: key, sub: p.state === 'waiting' ? P.howRun(p.chrome, p.over, p.timer) : '' });
  render();
  return p;
};
/* ---------- the state a key shows, as store.js reads it from the database (P.pressState, P.saveState), so it holds after a reload ---------- */
/* each kind of key a screen presses on a role, and the actions of config/actions.toml it stands for */
const KEY_ACTS = { judge: ['judge', 'judge-row'], pass: ['radar-pass', 'pass-row'], build: ['build'], sent: ['mark-sent'], send: ['send-chrome'], prep: ['prep'], debrief: ['debrief'],
  what: ['outcome'], answered: ['outcome'], cancel: ['outcome'], round: ['round-add'], mode: ['send-mode'], part: ['build-part', 'change'] };
/* the answer of What happened a key of its own stands for: I answered and They cancelled or moved it, which what:<id> never reads */
const OWN_WHAT = { answered: 'ANSWERED', cancel: 'CANCELLED' };
const ACT_KIND = {};
for (const [k, v] of Object.entries(KEY_ACTS)) for (const a of v) if (!ACT_KIND[a]) ACT_KIND[a] = k;
const ID_ARGS = ['improvement', 'finding', 'task', 'job'];
const canRead = () => !!P.store && typeof P.store.known === 'function' && typeof P.pressState === 'function';
const rowsIn = a => [a.row, a.radar_id].concat(String(a.rows || '').split(/\s+/)).filter(Boolean).map(String);
/* the newest press in the database that a key of a screen stands for, or null. part:<id>:<what> is one file of a role (cv, letter or
   outreach), so a second file never reads the first file's press. */
function pressOf(key) {
  if (!canRead()) return null;
  let [kind, id] = kindOf(key), what = '';
  if (kind === 'part' && id.includes(':')) [id, what] = kindOf(id);
  let acts = KEY_ACTS[kind], test;
  if (acts) test = p => rowsIn(obj(p.args)).includes(id) && (!OWN_WHAT[kind] || obj(p.args).what === OWN_WHAT[kind]) &&
    (kind !== 'what' || obj(p.args).what !== OWN_WHAT.cancel) && (!what || obj(p.args).what === what);
  else {
    const plan = typeof P.store.docsOf === 'function' ? P.store.docsOf({ key }) : null;
    if (!plan || plan.length !== 1) return null;
    const want = obj(plan[0].args);
    acts = [plan[0].action]; test = p => ID_ARGS.every(k => obj(p.args)[k] === want[k]);
  }
  let best = null;
  for (const p of P.store.known()) if (acts.includes(p.action) && test(p) && (!best || String(p.at) > String(best.at))) best = p;
  return best;
}
/* a press of the database as a tag reads it. base: what this sitting drew for it, kept under the state the database gives */
const STORE_STATE = { waiting: 'waiting', running: 'running', done: 'done', failed: 'failed', refused: 'refused', held: 'held', gone: 'gone' };
function fromStore(key, p, base) {
  const st = obj(P.pressState(p.action, p.args));
  let state = STORE_STATE[st.state];
  if (!state) return null;
  if (state === 'waiting' && st.atOnce) state = 'atonce';
  const bad = st.state === 'failed' || st.state === 'refused' || st.state === 'held';
  return Object.assign({ kind: 'press', line: '', agent: ACT_KIND[p.action] === 'judge' ? 'judge' : '' }, base || {}, { key, state, chrome: !!st.chrome, over: !!st.over,
    said: st.line || '', result: st.state === 'done' ? st.line || '' : '', reason: bad || st.state === 'gone' ? st.line || '' : '', doc: st.id || p.id, undo: st.undo ? (base && base.undo) || undefined : false, kept: true });
}
/* a press this sitting wrote: the state its document has now. null once the document was undone in the database. */
function docState(key, base, d) {
  d = d || arr(base.docs)[0];
  if (!d || !canRead()) return base;
  const p = P.store.known().find(x => x.id === d.id);
  return p ? (fromStore(key, p, base) || base) : null;
}
const stale = p => !!p && arr(p.docs).length > 0 && canRead() && p.docs.every(d => !P.store.known().some(x => x.id === d.id));
/* the state of a key: its own press, the batch that covers it, a saved change, or a press of the database. null when nothing was pressed. */
P.pressed = key => {
  key = String(key);
  const own = S.presses.get(key);
  if (own) return arr(own.docs).length ? docState(key, own) : own;
  const b = S.cover.has(key) ? S.presses.get(S.cover.get(key)) : null;
  if (b) { const one = Object.assign({}, b, { key, batch: b.key, covers: null }); return arr(b.docs).length ? docState(key, one, b.docs.find(d => arr(d.keys).includes(key))) : one; }
  /* a switch put back or a step found not done still has its tag. setup:<id> names both his tick (I did it) and the make-timer press
     of its step (Set it up for me): the one he did last shows. */
  const s = P.saved(key) || saveRead(key, null), setup = kindOf(key)[0] === 'setup', p = !s || setup ? pressOf(key) : null;
  const later = s && p && setup && String(p.at) > String(obj(P.store.saved('setup', kindOf(key)[1])).at || '');
  if (s && !later) return s;
  return p ? fromStore(key, p, null) || s : null;
};
/* the saved change a key of a screen stands for, as the kind and id of changes/<kind>.<id> */
const SAVE_KIND = { answer: 'ruling', fact: 'profile', pres: 'profile', setup: 'setup', val: 'switch' };
function saveOf(key) {
  const [k, id] = kindOf(key);
  if (SAVE_KIND[k]) return [SAVE_KIND[k], id];
  if (k === 'teach') return ['part', kindOf(id)[1]];
  if (k === 'note' && id === 'claude') return ['part', 'checks'];
  if (k === 'ctl' && (id === 'titles' || id === 'places')) return ['part', 'find'];
  if ((k === 'sw' || k === 'num') && P.store && typeof P.store.savesOf === 'function') { const s = P.store.savesOf({ key, value: k === 'num' ? '1' : id === 'timers' ? 'paused' : 'on' }); return s ? [s.kind, s.id] : null; }
  return null;
}
const SAVE_STATE = { waiting: 'saved', applied: 'applied', unchanged: 'unchanged', refused: 'refused', told: 'told' };
/* a saved change as its tag reads it: the one of this sitting (own) with the state the database gives it, or with no own, the one the
   database holds from before this sitting */
const boxOf = key => (P.store && typeof P.store.boxWords === 'function' ? P.store.boxWords(key) : null);
/* A box of a part reads its own words only (ruling 15): its words, and the line of its state, come from boxWords, never the whole change */
function saveRead(key, own) {
  if (own && !own.kept) return own;
  const k = typeof P.saveState === 'function' ? saveOf(key) : null, box = k && k[0] === 'part' ? boxOf(key) : null;
  const st = k ? obj(P.saveState(k[0], k[1], box == null ? undefined : box)) : null, state = st && SAVE_STATE[st.state];
  if (!state) return own;
  if (!own && box === '') return null;   /* a part change that holds no line of this box is another box's */
  return Object.assign({ kind: 'save', line: 'Saved change', undo: false }, own || {}, box ? { words: box } : {},
    { key, state, kept: true, word: st.tag || '', said: st.line || '', reason: state === 'refused' ? st.line || '' : '' });
}
/* the value a screen gives a switch key (sw:, num:, val:), from the text a switch takes in a save or its file: 'true' is on (Running for
   Pause all), a number is itself, a sector's value is the label of its choice. undefined when there is no text. A switch with no value
   yet (unset) reads Not set yet while the text is its file's, as Settings draws it before any save, never TBD (K1 of T27 session 5). */
const NOT_SET = P.notSet = 'Not set yet';
function screenValue(key, sw, text) {
  const [k, id] = kindOf(key), s = arr(obj(window.LIVE).switches).find(x => x && String(x.key) === sw);
  if (s && s.unset && String(text == null ? '' : text) === String(s.raw == null ? '' : s.raw)) return NOT_SET;
  if (text == null || text === '') return undefined;
  text = String(text);
  if (k === 'sw') return id === 'timers' ? (text === 'true' ? 'running' : 'paused') : (text === 'true' ? 'on' : 'off');
  if (k === 'val') {
    const c = arr(s && s.choices).map(x => (Object(x) === x ? x : { value: x, label: x })).find(x => String(x.value) === text);
    return c ? String(c.label || c.value) : text;
  }
  return text;
}
/* the states a save from before this sitting still shows on its screen: it waits, it went in, or it was refused. A switch put back to
   its file's value (unchanged) and a setup step Claude found not done (told) leave the step to him again (AGAIN), so only their tag says
   it and its button stays on. */
const DB_SHOWS = ['saved', 'applied', 'refused'], AGAIN = ['told', 'unchanged'];
/* P.saved(key): a change he saved, with its value and words, and its state now. null for none.
   One of this sitting carries what the screen gave. One from before this sitting (after a reload) carries what the database holds: the
   value a switch asked for while it waits, else the value its file holds now, and the words of the change. A box of a part (Titles,
   Places, Leave a note, Teach it) carries only its own lines, with the tag word stripped, and is null when the change holds none. */
P.saved = key => {
  key = String(key);
  const own = S.saves.get(key);
  if (own) return saveRead(key, own);
  const s = saveRead(key, null);
  if (!s || !DB_SHOWS.includes(s.state)) return null;
  const k = saveOf(key), doc = k && P.store && typeof P.store.saved === 'function' ? obj(P.store.saved(k[0], k[1])) : {};
  if (k && k[0] === 'switch') {
    const file = typeof P.store.fileOf === 'function' ? P.store.fileOf(k[1]) : null;
    s.value = screenValue(key, k[1], s.state === 'saved' ? doc.value : file);
    s.change = { kind: 'switch', id: k[1] };
    s.undo = undefined;   /* Undo writes the value its file holds back, as for a switch of this sitting */
  } else if (k && k[0] === 'profile' && doc.choice === 'fixed') s.value = 'done';
  else if (k && k[0] === 'setup') s.value = 'did';
  const box = boxOf(key);
  s.words = box == null ? String(doc.words || '') : box;
  return s;
};
/* the switch a key of a screen saved before this sitting, while that change still asks for a value its file does not hold, else '' */
function switchFrom(key) {
  const k = saveOf(key);
  if (!k || k[0] !== 'switch' || !P.store || typeof P.store.saved !== 'function' || typeof P.store.fileOf !== 'function') return '';
  const s = P.saved(key), file = P.store.fileOf(k[1]);
  return s && s.state === 'saved' && file != null && obj(P.store.saved('switch', k[1])).value !== file ? k[1] : '';
}
/* the documents of a press are undone with it: when one of them cannot be (a session took it), nothing changes and the line says so */
const docsUndo = docs => {
  if (!arr(docs).length) return true;
  if (!docs.every(d => P.store.canUndo(d.id))) { P.note(P.store.line(docs[0].id) || 'Not undone. Reload the page and press again.'); return false; }
  for (const d of docs) P.store.undo(d.id);
  return true;
};
P.undo = (key, quiet) => {
  key = String(key);
  let gone = null;
  if (stale(S.presses.get(key))) { gone = S.presses.get(key); S.presses.delete(key); }   /* undone in the database already */
  else if (S.presses.has(key)) {
    if (!docsUndo(S.presses.get(key).docs)) { if (!quiet) render(); return; }
    gone = S.presses.get(key); S.presses.delete(key); if (gone.covers) for (const k of gone.covers) if (S.cover.get(k) === key) S.cover.delete(k);
  }
  else if (S.saves.has(key)) {
    const s = S.saves.get(key);
    if (s.kept && s.undo === false) { if (!quiet) render(); return; }   /* a kept save with no way back: he changes it again */
    /* a kept switch: the value its file holds is written back, so nothing is left to change */
    if (s.kept && s.change && s.change.kind === 'switch') {
      const file = P.store.fileOf(s.change.id);
      if (file == null) { if (!quiet) render(); return; }
      P.store.save('switch', s.change.id, { value: file }, { key });
      const line = P.store.line(key);
      if (line) { P.note(line); if (!quiet) render(); return; }
    }
    gone = s; S.saves.delete(key);
  }
  else if (S.cover.has(key)) {
    const b = S.presses.get(S.cover.get(key));
    /* One role of a batch: its own document is undone. A build of several roles is one document, so it is undone whole and every role of
       it comes back (store map row 40: he undoes the whole build and presses again). */
    const d = b && arr(b.docs).find(x => arr(x.keys).includes(key));
    let back = [key];
    if (d) {
      if (!P.store.canUndo(d.id)) { P.note('Not undone. Reload the page and press again.'); if (!quiet) render(); return; }
      P.store.undo(d.id);
      b.docs = b.docs.filter(x => x !== d);
      back = arr(d.keys).map(String);
      if (back.length > 1 && !quiet) P.note(`The whole build is undone, so its ${back.length} roles are back. Pick the ones you want and build again.`);
    }
    for (const k of back) if (S.cover.get(k) === (b && b.key)) S.cover.delete(k);
    S.cover.delete(key);
    if (b && b.covers) {
      b.covers = b.covers.filter(k => !back.includes(k));
      if (b.moves) { const ids = back.map(k => kindOf(k)[1]); b.moves = b.moves.filter(m => !ids.includes(m.id)); }   /* those roles go back to their list */
      if (!b.covers.length) S.presses.delete(b.key);
    }
  }
  else if (switchFrom(key)) {
    /* a switch saved before this sitting: the value its file holds is written back, as for one of this sitting */
    const id = switchFrom(key);
    P.store.save('switch', id, { value: P.store.fileOf(id) }, { key });
    const line = P.store.line(key);
    if (line && !quiet) P.note(line);
  }
  else {
    /* a press the database holds from before this sitting: its document is undone, when no session took it */
    const p = pressOf(key);
    if (p && P.store.canUndo(p.id)) P.store.undo(p.id, { key });
    else if (p && !quiet) P.note(P.store.line(key) || 'Not undone. Reload the page and press again.');
  }
  S.v++;
  if (gone && typeof gone.undo === 'function') { try { gone.undo(); } catch (e) { console.error(e); } }
  if (S.note && S.note.undo === key) leaveNote(true);
  if (!quiet) render();
};
/* P.save({ key, line, value, words, agent, note })   a saved change: a switch, a value, a teach box, a fact, a step he did. A second save of words under one key adds to the first.
   A key store.js knows (P.store.savesOf) is written as that saved change: it is kept, its tag reads Saved, waiting for Claude, and Undo is
   offered only on a switch, where it writes the value the file holds back. A save the store refuses draws nothing and its line shows in
   the note, and one whose write fails later takes the drawing back. A key the store writes nothing for draws nothing at all (notWritten).
   note: false for no note. Every save says the same note: Saved, waiting for Claude, and under it what starts Claude (REAL_SAVE).
   The key answer:<id> is his answer to a decision (a card of PD.questions), and an answer takes the place of the one before it.
   mode:<id>, How this one goes out, is a press (store map row 8). */
/* One text in three places (ruling 14): this tag, the tag of P.saveState in store.js, which reads P.keptSay, and the new word of
   config/page_words.toml. It says who acts next. */
const KEPT_SAY = P.keptSay = 'Saved, waiting for Claude';
P.save = spec => {
  spec = obj(spec);
  const key = String(spec.key || '');
  if (!key) { console.warn('P.save: it needs a key'); return null; }
  if (key.startsWith('mode:') && P.store && typeof P.store.docsOf === 'function' && P.store.docsOf(spec)) return P.press(Object.assign({}, spec, { atOnce: true }));
  const plan = P.store && typeof P.store.savesOf === 'function' ? P.store.savesOf(spec) : null;
  if (!plan) return P.store && typeof P.store.savesKey === 'function' && P.store.savesKey(key) ? holdsNothing(key) : notWritten('save', key);
  if (key.startsWith('answer:')) ASK_CHANGE.delete(key.slice(7));
  const old = key.startsWith('answer:') ? null : S.saves.get(key);
  const words = spec.words ? (old && old.words ? old.words + '\n' + spec.words : String(spec.words)) : (old ? old.words : '');
  const body = P.store.save(plan.kind, plan.id, plan.fields, { key, onFail: () => { const q = S.saves.get(key); if (q && q.body === body) { S.saves.delete(key); S.v++; render(); } } });
  if (!body) {   /* refused with its line, or nothing to save: a switch back to the value its file holds */
    const line = P.store.line(key);
    if (S.saves.has(key)) { S.saves.delete(key); S.v++; }
    if (line && spec.note !== false) P.note(line);
    render();
    return null;
  }
  const s = { kind: 'save', key, line: spec.line || 'Saved change', agent: spec.agent || '', value: spec.value, words, state: 'saved', kept: true, body,
    change: { kind: plan.kind, id: plan.id }, undo: plan.kind !== 'switch' ? false : spec.undo, seq: ++S.seq };
  S.saves.set(key, s);
  S.v++;
  if (spec.note !== false) P.note(KEPT_SAY + '.', { undo: s.undo === false ? null : key, sub: realSave() });
  render();
  return s;
};
const lineView = p => ({ key: p.key, kind: p.kind, kept: true, line: p.kind === 'press' ? lineOf(p) : p.line, agent: p.agent, state: p.state, chrome: !!p.chrome, over: !!p.over, n: p.covers ? p.covers.length : (p.n || null), value: p.value, words: p.words || '' });
/* every press and saved change of this sitting, oldest first */
P.presses = () => Array.from(S.presses.values()).concat(Array.from(S.saves.values())).sort((a, b) => a.seq - b.seq).map(lineView);
/* what waits for Claude: the lines Home draws under Waiting for Claude. A press that acted at once is not among them. */
P.waiting = () => P.presses().filter(p => p.state === 'waiting' || p.state === 'saved');
/* the presses that acted at once, oldest first, for Home's group Done at once: [{ key, line }] */
P.doneAtOnce = () => P.presses().filter(p => p.state === 'atonce');

/* ---------- what a press reads once it ran ---------- */
/* What came of a press is the line store.js reads from its result (P.pressState), shown by the tag of its key. Home's list of what
   ran is the package read's (P.work). No press of this sitting is marked as ran, so this list stays empty. */
P.ranLines = () => [];
/* What the mail read needs before it can run (Gmail to link, or the address replies come to), as its agent's card carries it
   (page_system.agents, waits), or ''. Every button that would read the mail gives way to this line while it is there (T27 session 2). */
P.mailWaits = () => { const a = Object.values(obj(obj(PD.agents).by)).find(x => x && x.waits); return a ? String(a.waits) : ''; };

/* the one tag after a press. s: { state, key, chrome, over, result, link, see, reason, day, undo, again }.
   state: waiting, running, done, failed, refused, cut, atonce, expired, saved, applied, unchanged, gone.
   One word in its tone, never underlined and never blue: grey for what waits for Claude, the text colour for Running, green for what is done, red for what failed.
   The word opens Claude's work from every other screen, and is plain text on Claude's work itself. Undo is a quiet word, shown once.
   A word that a sentence follows ends on a full stop, so the tag reads "Done. Built." and "Failed. It needs Chrome open."
   done: result, then link as "See it" (see gives other words, such as "Read the prep").
   failed and cut: the reason, then Press again.
   saved: a save store.js wrote reads Saved, waiting for Claude, with the line of P.saveState after it (what he asked for), and Undo
   only where it has a way back (a switch).
   A key read from the database (P.pressed, P.saved) also carries said, the line store.js wrote for its state, and word, the word of a save
   that was applied, such as Hidden for good. held: a press that waits until something else has run. told: a setup step Claude found not done. */
const BAD = { failed: 'Failed', refused: 'Refused', cut: 'Cut off' };
P.ui.stateTag = s => {
  s = obj(s);
  const key = s.key ? ` data-key="${esc(s.key)}"` : '';
  const undo = s.key && s.undo !== false ? `<button type="button" class="linkbtn quiet" data-act="undo"${key}>Undo</button>` : '';
  const again = `<button type="button" class="linkbtn" data-act="${esc(obj(s.again).act || 'press-again')}"${key}${attrs(obj(s.again).data)}>Press again</button>`;
  const say = (word, tone, more) => (more ? `<span class="state-say"><span class="word ${tone}">${esc(word)}.</span> <span class="cap">${esc(stop(String(more)))}</span></span>` : `<span class="word ${tone}">${esc(word)}</span>`);
  /* a line that opens with its own word, as Applied on 11 Nov: Go ahead but tell me., is drawn whole and never after a second word */
  const said = (word, line) => { const m = String(line).startsWith(word) && /^([^:.]*[:.])\s*([\s\S]*)$/.exec(stop(String(line))); return m ? `<span class="state-say"><span class="word good">${esc(m[1])}</span>${m[2] ? ` <span class="cap">${esc(m[2])}</span>` : ''}</span>` : say(word, 'good', line); };
  /* the word as a door to Claude's work, where the press is listed. On Claude's work it is the word alone. */
  const onWork = S.at.tab === 'home' && S.at.section === 'work' && !S.drawer;
  const door = (word, tone) => (onWork ? `<span class="word ${tone}">${word}</span>` : `<a class="word ${tone}" href="${esc(P.href('home', 'work'))}">${word}</a>`);
  let h;
  switch (s.state) {
    case 'waiting': h = `${door(waitWords(s), 'muted')}${undo}`; break;
    case 'running': h = '<span class="word">Running</span>'; break;
    case 'done': h = `${say('Done', 'good', s.result)}${s.link ? `<a class="linkbtn" href="${esc(s.link)}">${esc(s.see || 'See it')}</a>` : ''}`; break;
    case 'failed': case 'cut': h = `${say(BAD[s.state], 'bad', s.reason)}${again}`; break;
    case 'refused': h = `${say('Refused', 'bad', s.reason)}${s.kind === 'save' ? '' : again}`; break;
    case 'atonce': h = `<span class="word good">Done at once</span>${undo}`; break;
    case 'expired': h = `<span class="word muted">Expired</span>${again}`; break;
    case 'saved': h = say(KEPT_SAY, 'muted', s.said) + (s.undo === false ? '' : undo); break;   /* said: what he asked for (P.saveState) */
    case 'applied': h = s.said ? said(s.word || 'Applied', s.said) : `<span class="word good">${esc(s.word || 'Applied')}${s.day ? ' ' + esc(P.day(s.day)) : ''}</span>`; break;
    case 'unchanged': h = say('Unchanged', 'muted', s.said); break;
    /* a setup step Claude checked and found not done, and a press held until something else has run (store.js) */
    case 'told': h = say(s.word || 'Not done yet', '', s.said); break;
    case 'held': h = `${say('Waiting', 'muted', s.reason)}${undo}`; break;
    /* a press of a timer for a job that rides on the press timer now: it ended, and nothing is to be pressed again (store.js goneOf) */
    case 'gone': h = say('No longer needed', 'muted', s.reason || s.result); break;
    default: return '';
  }
  return h ? `<span class="state">${h}</span>` : '';
};
P.ui.pressTag = key => { const p = P.pressed(key); return p ? P.ui.stateTag(p) : ''; };
P.ui.saveTag = P.ui.pressTag;
/* the grey line under a button while its press waits: what starts Claude. Nothing once it runs, is done, or acted at once. */
P.ui.howRun = key => { const p = P.pressed(key); return p && p.kind === 'press' && p.state === 'waiting' ? `<p class="cap how-run">${esc(p.said || P.howRun(p.chrome, p.over, p.timer))}</p>` : ''; };
/* a button with its mark before the press, and the same button shut with its tag beside it after:
   P.ui.pressButton({ label: 'Prepare me', act: 'iv-prep', kind: 'main', key: 'prep:12', data: { id: '12' }, mark: 'Needs Chrome' }) */
P.ui.pressButton = o => {
  o = obj(o);
  const p = o.key ? P.pressed(o.key) : null;
  const data = Object.assign({}, obj(o.data), o.key ? { key: o.key } : {}, p && !AGAIN.includes(p.state) ? { disabled: true } : {});
  return `<span class="press">${P.ui.button(o.label, o.act, o.kind, data)}${!p && o.mark ? P.ui.mark(o.mark) : ''}${p ? P.ui.stateTag(p) : ''}</span>`;
};

/* ---------- the small pieces ---------- */
/* Three weights of action, the same on every screen. A fourth form is never drawn.
   main     solid blue: the one main thing on a screen at rest.            P.ui.button(label, act, 'main', data)      class "btn main"
   outline  a box with a thin line: a row's one action.                     P.ui.button(label, act, 'outline', data)   class "btn"
   quiet    a word in the link colour with no box, 44 px tall on a phone:   P.ui.quiet(label, act, data)               class "btn quiet"
            everything else. More, Undo, Why, Hide for good, In my own words, All 5 decisions, Its setup.
   The older kind link, and the classes "btn link", "linkbtn", "linkbtn quiet" and "btn more", are drawn as the same quiet word (app.css),
   so no small underlined link stands beside a quiet word. A link inside a sentence stays a link of that sentence: underlined, in its size. */
const BTN_KIND = { main: ' main', link: ' link', quiet: ' quiet' };
/* A button of a row action is drawn only on a role whose status is in that action's from list (live.actions), and an answer of What
   happened only where live.whatFits lists it, so the page never offers what the runner refuses. Each act of the screens that presses
   on a role, and the press of its kind. P.store.fitsFrom judges it, and an act it does not know is drawn. */
const ROW_ACTS = {
  'ap-press': d => [d.kind], 'rc-press': d => [d.kind], 'ap-send': () => ['send'], 'rc-send': () => ['send'], 'ap-sent': () => ['sent'], 'rc-sent': () => ['sent'],
  'rc-prep': () => ['prep'], 'iv-prep': () => ['prep'], 'rc-debrief': () => ['debrief'], 'iv-debrief': () => ['debrief'],
  'hm-coach': d => [d.kind === 'debrief' ? 'debrief' : 'prep'], 'ap-what': () => ['what'], 'rc-what': () => ['what'], 'iv-what': () => ['what'],
  'hm-replied': d => ['what', P.store.whatWord(d.how === 'closed' ? 'WITHDRAWN' : 'ANSWERED')], 'iv-pick': d => ['what', d.key], 'rc-pick': d => ['what', d.key],
  'rc-one-go': d => ['part', d.part],   /* Build only one file: a part the store cannot write, such as Form answers, is not drawn */
  /* How it goes in and Add a round, with the buttons that open them, each off while its press is held (a build that waits holds both).
     The store judges no kind mode, so How it goes in is drawn as before. Add a round is drawn where round-add takes the role. */
  'rc-change': () => ['mode'], 'rc-mode': () => ['mode'], 'rc-round': () => ['round'], 'rc-round-save': () => ['round'],
};
const rowActFits = (act, data) => {
  const f = ROW_ACTS[act], d = obj(data);
  if (!f || d.id == null || !P.store || typeof P.store.fitsFrom !== 'function') return true;
  const [kind, label] = f(d);
  return !kind || P.store.fitsFrom(kind, String(d.id), label);
};
/* the press a button on a role stands for, as [action, args], or null: a row press (ROW_ACTS) by its kind and the role's status, and a
   button of P.ui.act by the action and the arguments it holds */
function buttonPress(act, data) {
  const d = obj(data);
  if (act === 'press') { try { return d.action ? [String(d.action), obj(JSON.parse(d.args || '{}'))] : null; } catch (e) { return null; } }
  const f = ROW_ACTS[act];
  if (!f || d.id == null || d.id === '') return null;
  const id = String(d.id), radar = /^R\d+$/.test(id), acts = KEY_ACTS[f(d)[0]];
  if (!acts) return null;
  const action = acts.length < 2 ? acts[0] : acts === KEY_ACTS.part ? acts[typeof P.statusOf === 'function' && P.statusOf(id) === 'BUILT' ? 1 : 0] : acts[radar ? 0 : 1];
  return [action, action === 'build' ? { rows: id } : { [radar ? 'radar_id' : 'row']: id }];
}
/* why a press on a role waits for something else to run first (P.pressState held: a hold of the build, a build that waits or runs, a
   Radar role moved just now), or '' */
function heldLine(act, data) {
  if (typeof P.pressState !== 'function') return '';
  const p = buttonPress(act, data), st = p ? obj(P.pressState(p[0], p[1])) : null;
  return st && st.state === 'held' ? String(st.line || '') : '';
}
/* A button is off while it may not write now: one that writes while the page cannot (P.writes), and a press on a role that is held.
   The guard of put turns off the same buttons drawn as a screen's own HTML, and puts the line of why under a held one. */
P.ui.button = (label, act, kind, data) => {
  if (!rowActFits(act, data)) return '';
  const off = !obj(data).disabled && (writeOff(act, data) || !!heldLine(act, data));
  return `<button type="button" class="btn${BTN_KIND[kind] || ''}" data-act="${esc(act)}"${attrs(off ? Object.assign({}, data, { disabled: true }) : data)}>${esc(label)}</button>`;
};
/* a button that presses one action of store.js as it is: P.ui.act('Judge', 'judge', { radar_id: 'R1' }, 'outline') */
P.ui.act = (label, action, args, kind) => P.ui.button(label, 'press', kind, { action, args: JSON.stringify(obj(args)) });
P.ui.quiet = (label, act, data) => P.ui.button(label, act, 'quiet', data);
/* a link to a screen, drawn as a quiet word, or with kind outline or main as that button */
P.ui.go = (label, tab, section, kind) => `<a class="btn${kind === 'outline' ? '' : BTN_KIND[kind] || ' quiet'}" href="${esc(P.href(tab, section))}">${esc(label)}</a>`;
/* Save, one rule on every screen (C1 of task T27). On 12 Nov he found the Save of What happened off until an answer was picked, while
   the Save of Add an interview, one press of More away on the same card, showed on and wrote nothing. Every Save of the page is drawn
   here, and no screen draws one of its own (a source test holds it).
   P.ui.save({ label, act, kind, data, need, box, empty, check, also })
   label   its words: Save, or what it saves where the panel says so (Add this interview).
   act, kind, data   as P.ui.button. kind is outline unless the Save is the main thing of its panel.
   need    what it still needs that only a redraw brings, such as an answer picked: the line that names it, or nothing once it is there.
   box     the data-keep key of the box whose words it needs. check(words) gives the line of what those words still lack, or nothing.
           With no check, any words do, and empty is the line while the box is empty.
   also    what stands between it and its line, such as Close. The group ends its row, so its line stands last in that row.
   Off while it cannot write: the page cannot save now, the role is held, or its need or its box says so. Off is aria-disabled, so Tab
   still reaches it, with its one line beside it, tied to it by aria-describedby, so a screen reader reads the two together. A click,
   Enter or Space on it writes nothing and leaves the keyboard where it was (onClick, onKey and the mousedown of boot). On, with no
   line, once it can write. As he types, the words of its box turn it on and off in place (syncSaves), with no redraw that moves his
   caret or his focus. */
const SAVE_OFF = 'This page cannot save now.', SAVE_EMPTY = 'Write your words first.';
const SAVES = new Map();   /* the id of a Save and its line, and what turns it on and off in place: { before, check, box, after } */
/* the line of a Save, or nothing when it can write: what holds it whatever he types, then what his words still lack, then the page
   while it is still connecting */
function saveLine(s, words) {
  if (s.before) return s.before;
  let line = '';
  if (s.check) { try { line = String(s.check(String(words == null ? '' : words)) || ''); } catch (e) { console.error(e); } }
  return line || s.after;
}
P.ui.save = o => {
  o = obj(o);
  const act = String(o.act || ''), also = String(o.also || ''), data = Object.assign({}, obj(o.data));
  delete data.disabled;
  if (!act || !rowActFits(act, data)) return also;
  const id = 'sv-' + hashOf(act + '\u0000' + JSON.stringify(data)), box = o.box == null ? '' : String(o.box);
  /* the page cannot write: said at once where the page says why in its header, and after his own step while it is still connecting */
  const off = writeOff(act, data), says = off && typeof P.pageLine === 'function' && !!P.pageLine(), empty = String(o.empty || SAVE_EMPTY);
  const s = { before: (says ? SAVE_OFF : '') || heldLine(act, data) || String(o.need || ''), box, after: off ? SAVE_OFF : '',
    check: !box ? null : typeof o.check === 'function' ? o.check : words => (words.trim() ? '' : empty) };
  SAVES.set(id, s);
  const line = saveLine(s, box ? P.kept(box) : '');
  const at = Object.assign(data, { save: id }, box ? { box } : {}, line ? { 'aria-disabled': 'true', 'aria-describedby': id } : {});
  return `<button type="button" class="btn${BTN_KIND[o.kind] || ''}" data-act="${esc(act)}"${attrs(at)}>${esc(o.label || 'Save')}</button>${also}` +
    (line ? `<span class="cap save-why" id="${esc(id)}">${esc(line)}</span>` : '');
};
/* The Saves of a box (of every box, with no key) turned on or off in place as its words now say. The line goes last in the Save's row,
   where P.ui.save draws it, so the next draw finds the page as it would draw it and changes nothing. */
function syncSaves(key) {
  for (const b of Array.from(document.querySelectorAll('button[data-save][data-box]'))) {
    const box = b.getAttribute('data-box'), s = SAVES.get(b.getAttribute('data-save'));
    if (s && (key == null || box === key)) setSave(b, saveLine(s, P.kept(box)));
  }
}
function setSave(b, line) {
  const id = b.getAttribute('data-save');
  let el = document.getElementById(id);
  if (!line) { b.removeAttribute('aria-disabled'); b.removeAttribute('aria-describedby'); if (el) el.remove(); return; }
  b.setAttribute('aria-disabled', 'true');
  b.setAttribute('aria-describedby', id);
  if (!el && b.parentNode) { el = document.createElement('span'); el.className = 'cap save-why'; el.id = id; b.parentNode.appendChild(el); }
  if (el && el.textContent !== line) el.textContent = line;
}
/* whether the Save of a box is off now, so Enter in the box writes nothing, as a press of that Save does not */
const boxSaveOff = el => {
  const k = el.getAttribute('data-keep');
  return k != null && Array.from(document.querySelectorAll('button[data-save][data-box]'))
    .some(b => b.getAttribute('data-box') === k && (b.disabled || b.getAttribute('aria-disabled') === 'true'));
};
/* Colour carries state and nothing else. Three state colours, each one token of app.css, and red for what failed:
   you     waits on you: the warm one of the Your decision mark        --s-you
   claude  waits on Claude: the cool slate of the words Waiting for Claude   --s-claude
   done    done: green                                                  --s-done
   bad     failed, refused or cut off: red                              --s-bad
   P.ui.edge('you')             the classes "edge edge-you" for a row or a card that holds that state: a 3 px edge on its left.
                                Put its state word inside: P.ui.stateWord('Waiting for Claude'), or P.ui.stateWord('Your step', 'you').
   P.ui.dot('you')              the small round mark of that state, the one the path of a role is drawn with. P.ui.dot() is the empty ring.
   P.ui.stateWord(text, state)  the word in the colour of that state. Without state the tone is read from the word, as before. */
const STATES = ['you', 'claude', 'done', 'bad'];
const stateKey = v => (STATES.includes(v) ? v : '');
P.ui.edge = state => (stateKey(state) ? `edge edge-${state}` : '');
P.ui.dot = state => `<span class="dot${stateKey(state) ? ' dot-' + state : ''}" aria-hidden="true"></span>`;
/* kind: none for an outlined fact, quiet for a grey outline, a state (you, claude, done, bad) or a tone (good, accent, muted, warning, bad)
   for a coloured word. need is the older name of what is his to do: it is drawn as the amber state word, and no amber fill is left anywhere. */
P.ui.tag = (text, kind) => {
  if (!text) return '';
  if (kind === 'need') return `<span class="word you">${esc(text)}</span>`;
  if (kind === 'text') return `<span class="word">${esc(text)}</span>`;
  if (['good', 'accent', 'muted', 'warning', 'bad', 'you', 'claude', 'done'].includes(kind)) return `<span class="word ${kind}">${esc(text)}</span>`;
  return `<span class="tag${kind === 'quiet' ? ' quiet' : ''}">${esc(text)}</span>`;
};
/* A state is one word in its tone, never underlined and never blue. Grey: Waiting for Claude, Off, You start it, Answers now.
   The text colour: Running. Green: Done, Done at once, On, Saved, Applied. Amber: Late. Red: Failed, Refused, Cut off.
   P.ui.stateWord('Off') draws a word a screen holds as data in the tone of that list. A word the list does not know is grey. */
const TONES = [['Waiting for Claude', 'muted'], ['You start it', 'muted'], ['Answers now', 'muted'], ['Off', 'muted'], ['Running', ''], ['Done at once', 'good'], ['Done', 'good'], ['On', 'good'],
  ['Saved', 'good'], ['Applied', 'good'], ['Late', 'warning'], ['Failed', 'bad'], ['Refused', 'bad'], ['Cut off', 'bad']];
P.ui.toneOf = text => { text = String(text == null ? '' : text); const t = TONES.find(x => text === x[0] || text.startsWith(x[0] + ' ') || text.startsWith(x[0] + '.')); return t ? t[1] : 'muted'; };
P.ui.stateWord = (text, state) => {
  if (!text) return '';
  const tone = stateKey(state) || P.ui.toneOf(text);
  return `<span class="word${tone ? ' ' + tone : ''}">${esc(text)}</span>`;
};
P.ui.mark = text => (text ? `<span class="mark">${esc(text)}</span>` : '');
/* one grey line. o: { sub, button: { label, act, data } } adds a second grey line and one outline button, for an empty list that has a door. */
P.ui.empty = (text, o) => {
  o = obj(o);
  const b = o.button ? obj(o.button) : null;
  if (!o.sub && !(b && b.label)) return `<p class="empty">${esc(text)}</p>`;
  return `<div class="empty"><p>${esc(text)}</p>${o.sub ? `<p class="cap">${esc(o.sub)}</p>` : ''}${b && b.label ? `<div class="btns">${P.ui.button(b.label, b.act, 'outline', b.data)}</div>` : ''}</div>`;
};
/* the one line for a record that did not load: P.rec(id) === null */
P.ui.failed = () => `<p class="empty">${esc(P.recordFailed)}</p>`;
/* The door to an agent, the same wherever a card, a row or a record was made by one.
   P.ui.agentLink('judge') reads "Agent: Judge": the grey word, then the name as a 12 px link that opens that agent.
   P.ui.agentLink(['judge', 'build']) reads "Agents: Judge, Build".
   P.ui.agentName('build', 'Build') is the name alone as a link, for inside a sentence. label gives it other words.
   (P.ui.agentLink(key, label) with a label still draws the label alone, as P.ui.agentName does: its first callers use it.) */
P.ui.agentName = (key, label) => `<button type="button" class="linkbtn agent-name" data-act="open-agent" data-key="${esc(key)}">${esc(label || P.agents[key] || key)}</button>`;
P.ui.agentLink = (key, label) => {
  if (label && !Array.isArray(key)) return `<button type="button" class="linkbtn agent-link" data-act="open-agent" data-key="${esc(key)}">${esc(label)}</button>`;
  const keys = (Array.isArray(key) ? key : [key]).filter(k => k != null && k !== '').map(String);
  if (!keys.length) return '';
  return `<span class="agent-link"><span class="agent-word">${keys.length === 1 ? 'Agent:' : 'Agents:'}</span> ${keys.map(k => P.ui.agentName(k)).join(', ')}</span>`;
};
/* P.ui.teachLink('build', 'ap-words') draws the link "Teach it for good" beside a box of words for one run. A tap keeps what that box holds
   under teach-carry:<agent> (read it with P.kept) and opens the agent, whose Teach it box starts from those words. */
P.ui.teachLink = (agent, boxKey) => `<button type="button" class="linkbtn teach-link" data-act="teach-carry" data-agent="${esc(agent)}"${boxKey ? ` data-box="${esc(boxKey)}"` : ''}>Teach it for good</button>`;
/* the bar of a list: on top at rest, in the dock at the bottom once a row is ticked. Call it inside the section's draw function and put what it gives where the bar sits at rest. */
P.ui.bar = (html, docked) => { if (!docked) return `<div class="bar plain">${html || ''}</div>`; P.dock(`<div class="bar">${html || ''}</div>`); return ''; };   /* at rest it is plain: no card */
const VERDICT = { clean: ['Clean', 3], honest: ['Honest stretch', 2], stretch: ['Stretch', 1] };
P.ui.verdict = v => {
  if (v === 'pass') return '<span class="verdict v-pass">Claude would pass</span>';
  const d = VERDICT[v];
  if (!d) return '<span class="tag quiet">Not judged</span>';
  return `<span class="verdict v-${v}"><span class="dots" aria-hidden="true">${[1, 2, 3].map(i => `<i${i <= d[1] ? ' class="on"' : ''}></i>`).join('')}</span>${d[0]}</span>`;
};
/* who sends, by where the role stands: before a build, once built, after it went */
P.sendWord = (role, as) => {
  const r = obj(role), st = as || r.stage, s = r.send;
  if (['decide', 'build', 'scouted', 'stale'].includes(st)) return s === 'claude' ? 'Claude can send' : s === 'you' ? 'You send' : s === 'step' ? 'You do one step' : s === 'unknown' ? 'Not known yet' : '';
  if (st === 'send') return s === 'claude' ? 'Claude sends' : s === 'you' ? 'You send' : s === 'step' ? 'Your step' : s === 'unknown' ? 'Not known yet' : '';
  return s === 'claude' ? 'Claude sent' : s === 'you' ? 'You sent' : '';
};
/* One treatment for who sends: plain grey words (class who), for Claude sends, You send, Claude sent and You sent. Not known yet reads
   "Sender not known yet" in the same grey words, so it says what is not known. Only a step that is his takes colour, as the amber state word.
   No outlined tag and no fill for who sends anywhere: the outlined tag stays for a fact such as Crypto. */
P.ui.sendTag = (role, as) => {
  const w = P.sendWord(role, as);
  if (!w) return '';
  if (w === 'Your step' || w === 'You do one step') return P.ui.stateWord(w, 'you');
  return `<span class="who">${esc(w === 'Not known yet' ? 'Sender not known yet' : w)}</span>`;
};
/* Filters are words in a row: the chosen one filled, the rest plain. No outline on any of them.
   items: [{ key, label, n }], 'gap' between two groups, or any other string as the grey name of the group that follows ('Verdict').
   active: one key, or a list of keys. act: the data-act each button carries, with data-key. data: more data- attributes for each button. */
P.ui.filters = (items, active, act, data) => {
  const on = new Set((active instanceof Set ? Array.from(active) : Array.isArray(active) ? active : [active]).filter(k => k != null).map(String));
  const html = arr(items).filter(Boolean).map(it => {
    if (it === 'gap') return '<span class="gap"></span>';
    if (typeof it === 'string') return `<span class="filter-cap">${esc(it)}</span>`;
    const o = Array.isArray(it) ? { key: it[0], label: it[1], n: it[2] } : obj(it);
    return `<button type="button" class="filter" aria-pressed="${on.has(String(o.key))}" data-act="${esc(act)}" data-key="${esc(o.key)}"${attrs(data)}>${esc(o.label)}${o.n == null ? '' : `<span class="n">${esc(o.n)}</span>`}</button>`;
  }).join('');
  return `<div class="slide filters"><div class="slide-in">${html}</div></div>`;
};
/* open: true or false, or { open, k, card, right }. A fold stays as he left it. card: the fold is its own card and the whole closed card takes the tap. */
P.ui.fold = (title, html, open) => {
  const o = (open && typeof open === 'object') ? open : { open: !!open };
  const k = String(o.k || 'fold-' + hashOf(title));
  const isOpen = S.folds.has(k) ? S.folds.get(k) : !!o.open;
  return `<details class="fold${o.card ? ' card' : ''}" data-k="${esc(k)}"${isOpen ? ' open' : ''}><summary><span>${esc(title)}</span>${o.right ? `<span class="fold-r">${o.right}</span>` : ''}</summary><div class="in">${html}</div></details>`;
};
const MORE = new Map(), COPY = new Map();
/* items: [{ label, act, data, mark } or 'gap'].  o: { title, sub }. A menu under the button on a laptop, a sheet from the bottom on a phone,
   where title heads it (a row gives the company) and sub sits under it in grey (the role). More is a quiet word: no box, a 44 px tap height. */
P.ui.more = (items, o) => {
  items = arr(items).filter(Boolean);
  if (!items.length) return '';
  o = obj(o);
  const id = hashOf(JSON.stringify(items) + (o.title || '') + '|' + (o.sub || ''));
  MORE.set(id, { items, title: o.title || 'More', sub: o.sub || '' });
  return `<button type="button" class="btn quiet more" data-act="more" data-more="${id}" aria-haspopup="menu"${o.title ? ` aria-label="More for ${esc(o.title)}"` : ''}>More</button>`;
};
/* P.ui.copy(text)   o: { label, then, data }. then is an act that runs once the text is copied, such as the one that turns Draft my answer into I sent my answer. */
P.ui.copy = (text, o) => {
  o = obj(o);
  const id = hashOf(text);
  COPY.set(id, String(text == null ? '' : text));
  return `<button type="button" class="btn" data-act="copy" data-copy="${id}"${o.then ? ` data-then="${esc(o.then)}"` : ''}${attrs(o.data)}>${esc(o.label || 'Copy')}</button>`;
};
/* a switch: P.ui.sw('Find roles', true, 'ag-switch', { key: 'find' }) */
P.ui.sw = (label, on, act, data) => `<button type="button" class="sw" role="switch" aria-checked="${!!on}" data-act="${esc(act)}"${attrs(data)}><span class="track"></span><span>${esc(label)}</span></button>`;
/* a section with its heading: o: { cap, right } where right is html */
P.ui.sec = (title, body, o) => {
  o = obj(o);
  return `<section class="sec"><div class="sec-head"><div><h2>${esc(title)}</h2>${o.cap ? `<p class="cap">${esc(o.cap)}</p>` : ''}</div>${o.right ? `<div class="sec-right">${o.right}</div>` : ''}</div>${body || ''}</section>`;
};

/* ---------- the path of a role: the one picture of this page ---------- */
/* To decide, To build, To send, Waiting for news, Heard back. It is drawn by one piece, with the same shapes, order and colours wherever it stands:
   on Home under the headline with his counts, as the side list of Applications (a column on a laptop, one row that slides on a phone),
   and on Settings, Agents as How a role moves, with the agent that does each step.
   P.pathSteps()   the five steps with his counts, each a door to its list: [{ key, name, n, tab, section, state }].
                   state is 'you' where something on that step waits on him, 'claude' where what is left on it waits for Claude, else ''.
   P.ui.path({ steps, current, form, cap, label })
     steps    [{ key, name, n, agent, or, sub, tab, section, href, state }]. Left out: P.pathSteps().
              name: the step's name.   n: a count, drawn in the serif with even digits.
              agent: an agent key, or a list of keys, each drawn as a door to that agent. or: words after them, such as 'or you'.
                     A step with one agent and no name of its own, or the agent's own name, is named once: the name is the door to the agent.
              sub: one short grey line.   tab and section, or href: where a tap goes. With none the step is no door.
              state: 'you', 'claude', 'done' or ''. It colours the step's round mark and nothing else.
     current  the key of the step that is open now.
     form     'row' (left out): the steps side by side, joined by one thin line. On a phone a row of names and counts is the same row made small,
              and a row whose steps name an agent or hold a sub line is drawn as the column by itself, so it never runs on as text.
              'col': a column, one step a line (its name, then who does it), the count at the right.   'strip': one compact row that slides.
     cap      a grey line over it, such as 'Where your search stands'.   label: its name for a screen reader (left out: cap, else 'The path of a role').
   A step with no agent is one door. A step with an agent is not: its name is the door to the list and each agent is a door of its own. */
const PATH_FORMS = ['row', 'col', 'strip'], PATH_SAY = { you: 'Waits on you.', claude: 'Waits for Claude.', done: 'Done.' };
P.pathSteps = () => {
  const n = k => P.n(k) || 0;
  /* his: the list waits on him while a role on it holds no press. Not his (To build): it shows a state only once a press waits for Claude. */
  const st = (list, his) => { const c = n(list), w = c ? P.pending(list) : 0; return !c ? '' : w >= c ? 'claude' : his ? 'you' : w ? 'claude' : ''; };
  const step = (key, name, state) => ({ key, name, n: n(key), tab: 'applications', section: key, state });
  return [step('decide', 'To decide', st('decide', true)), step('build', 'To build', st('build', false)), step('send', 'To send', st('send', true)),
    step('waiting', 'Waiting for news', ''), step('heard', 'Heard back', repliesOpen().n ? 'you' : '')];
};
function pathStep(s, o) {
  s = obj(s);
  const cur = o.current != null && o.current !== '' && String(o.current) === String(s.key), state = stateKey(s.state);
  const href = s.href || (s.tab ? P.href(s.tab, s.section) : '');
  const agents = (Array.isArray(s.agent) ? s.agent : [s.agent]).filter(k => k != null && k !== '').map(String);
  const cls = `path-step${state ? ' is-' + state : ''}${cur ? ' is-cur' : ''}${s.n == null ? '' : ' has-n'}`;
  const at = cur ? ` aria-current="${o.form === 'row' ? 'step' : 'true'}"` : '';
  const dot = `<span class="path-dot" aria-hidden="true"></span>${PATH_SAY[state] ? `<span class="sr">${PATH_SAY[state]}</span>` : ''}`;
  const n = s.n == null ? '' : `<span class="path-n">${esc(s.n)}</span>`;
  const sub = s.sub ? `<span class="path-sub">${esc(s.sub)}</span>` : '';
  if (!agents.length) {
    const inner = `${dot}${n}<span class="path-name">${esc(s.name)}</span>${sub}`;
    return href ? `<a class="${cls}" href="${esc(href)}"${at}>${inner}</a>` : `<div class="${cls}"${at}>${inner}</div>`;
  }
  const or = s.or ? ` <span class="path-or">${esc(s.or)}</span>` : '';
  /* a step named as its one agent is named once: the name is the door to that agent */
  if (agents.length === 1 && !href && (!s.name || String(s.name) === String(P.agents[agents[0]] || agents[0])))
    return `<div class="${cls} has-by"${at}>${dot}${n}<span class="path-name is-agent">${P.ui.agentName(agents[0])}${or}</span>${sub}</div>`;
  const name = href ? `<a class="path-name" href="${esc(href)}">${esc(s.name)}</a>` : `<span class="path-name">${esc(s.name)}</span>`;
  /* the name and who does the step are one line of the column, and two short lines of the row */
  return `<div class="${cls} has-by"${at}>${dot}${n}<span class="path-line">${name}<span class="path-by">${agents.map(k => P.ui.agentName(k)).join(', ')}${or}</span></span>${sub}</div>`;
}
const pathSteps = (steps, o) => arr(steps).filter(Boolean).map(s => pathStep(s, o)).join('');
const stepSays = s => { s = obj(s); return !!s.sub || (Array.isArray(s.agent) ? s.agent.length > 0 : s.agent != null && s.agent !== ''); };
P.ui.path = o => {
  o = obj(o);
  const steps = arr(o.steps ? o.steps : P.pathSteps()).filter(Boolean);
  let form = PATH_FORMS.includes(o.form) ? o.form : 'row';
  /* on a phone a row whose steps name an agent or hold a line of words has no room side by side, so it is drawn as the column: one step a line, never running text */
  if (form === 'row' && P.phone() && steps.some(stepSays)) form = 'col';
  const html = pathSteps(steps, { current: o.current, form });
  if (!html) return '';
  const label = esc(o.label || o.cap || 'The path of a role'), cap = o.cap ? `<p class="cap path-cap">${esc(o.cap)}</p>` : '';
  const nav = `<nav class="path path-${form}${form === 'strip' ? ' slide-in' : ''}" aria-label="${label}">${html}</nav>`;
  return `<div class="path-wrap">${cap}${form === 'strip' ? `<div class="slide">${nav}</div>` : nav}</div>`;
};

/* ---------- the row of a role, contract section 5 ---------- */
/* o: { list, tick, tickOff, stage, button: { label, act, data, key, mark }, more: [items], sub, as, open: { act, data }, tags: [html], below,
        verdict, who, state, act, stageHtml }
   button.kind 'quiet' draws the action as a quiet word.  stageHtml: html in the place of the stage word, with stage: true.
   list: the list it sits in, which names its ticks (default: the open section).  tick: this list takes ticks.  stage: show the stage word (All, Heard back, Home, search).
   button: the one outline button, and key is its press key, so the row shows its state once pressed.  as: draw it as if at this stage (To send examples).

   What a row draws, and what it leaves out. A row shows what differs first: the company in bold, the role, then Claude's reason or the gap on the second line.
   A cell that reads the same on almost every row is not drawn, and the cells that are drawn are small and grey.
     who sends   "Claude can send" is never drawn. Only the exception is: You send, Not known yet, You do one step. On To decide nothing is drawn,
                 since nothing is judged or built yet. On To send and after it both are drawn (Claude sends, You send, Claude sent, You sent).
                 who: true draws it whatever it says, who: false never.
     verdict     drawn when the role has one. A role nobody judged shows no mark at all: the heading of its group says it once.
                 verdict: false never draws it (a list under one heading, or filtered to one verdict). verdict: true draws Not judged too.
     the place   after the reason, small and grey.
   state: 'you', 'claude', 'done' or 'bad' gives the row its 3 px edge when the list knows a state the row's own press does not say.
          A pressed row takes its edge by itself: claude while it waits, done once it is done, bad when it failed.
   act: false says the list has no button and no More, so the names take that room. act: true keeps the column on a row that holds neither,
        for a list where only some rows hold a button.

   From 1200 px: one row, 56 px. The company and the role with the reason under them. Then one column for the verdict with the exception under it.
   Then one column of fixed width (--act-w, 15rem) for the state and the action: the outline button at rest, the state word with Undo once pressed,
   and More pinned at its right end. So the verdict and More stay where they are when the row turns to Waiting, to a Chrome press or to a failed press.
   Under 1200 px (P.stacked()): line 1 the company and the role, line 2 the reason on two lines at most, line 3 the small cells with the button and More
   at the right. Once pressed the state takes a line of its own under them, and Undo stands where the button stood. */
const stateWords = p => (p.state === 'failed' || p.state === 'cut' ? BAD[p.state] : p.state === 'atonce' ? 'Done at once' : p.state === 'running' ? 'Running' : p.state === 'done' ? 'Done' : p.state === 'gone' ? 'No longer needed' : p.state === 'saved' ? KEPT_SAY : p.state === 'waiting' ? waitWords(p) : '');
const stateTone = p => (p.state === 'failed' || p.state === 'cut' ? ' bad' : p.state === 'atonce' || p.state === 'done' ? ' good' : p.state === 'running' ? '' : ' muted');
/* the state colour a press gives its row */
const edgeOf = p => (!p ? '' : p.state === 'waiting' || p.state === 'running' ? 'claude' : p.state === 'done' || p.state === 'atonce' ? 'done' : ['failed', 'cut', 'refused'].includes(p.state) ? 'bad' : '');
P.ui.row = (role, o) => {
  const r = obj(role); o = obj(o);
  if (r.old && P.oldMore) P.oldMore();   /* a row that came short: its rest loads once, and the page draws again */
  const id = String(r.id == null ? '' : r.id), now = (id && P.stageNow(id)) || r.stage, stage = o.as || now, list = String(o.list || S.at.section), stacked = P.stacked();
  /* a role his press moved is drawn where it is now (P.stageNow) */
  const b = o.button ? obj(o.button) : null, pressed = b && b.key ? P.pressed(b.key) : null;
  const ticked = !!o.tick && P.ticks.has(list, id);
  const tickOff = o.tickOff != null ? !!o.tickOff : (!!pressed || (!ticked && P.ticks.full(list)));
  const tick = o.tick ? `<button type="button" class="tick" role="checkbox" aria-checked="${ticked}" aria-label="Pick ${esc(r.co)}" data-act="tick" data-list="${esc(list)}" data-id="${esc(id)}"${tickOff ? ' disabled' : ''}><span class="tick-box"></span></button>` : '';
  const names = `<strong>${esc(r.co)}</strong> <span>${esc(r.role)}</span>`;
  const openTag = o.open ? `button type="button" class="open" data-act="${esc(o.open.act)}" data-id="${esc(id)}"${attrs(o.open.data)}` : `a class="open" href="${esc(P.href(S.at.tab, S.at.section, 'role-' + id))}"`;
  const openEnd = o.open ? 'button' : 'a';
  const rowAct = o.open ? `data-act="${esc(o.open.act)}"${attrs(o.open.data)}` : 'data-act="open-role"';
  /* who sends: only what differs. A role he marked as sent on this page: he sent it. */
  const whoRole = now === 'sent' && r.stage !== 'sent' ? Object.assign({}, r, { send: 'you' }) : r, whoWord = P.sendWord(whoRole, stage);
  const whoOn = o.who === true || (o.who !== false && stage !== 'decide' && whoWord !== 'Claude can send');
  const send = whoOn ? P.ui.sendTag(whoRole, stage) : '';
  /* stageHtml: the list's own word in the place of the stage word, such as the amber Yours to answer on the one reply that is his */
  const stageWord = o.stage && o.stageHtml ? `<span class="row-stage">${o.stageHtml}</span>` : o.stage && P.stageWord(now) ? `<span class="who row-stage">${esc(P.stageWord(now))}</span>` : '', flag = r.flag ? P.ui.tag(r.flag) : '';
  const tags = (o.tags ? arr(o.tags) : [send, flag]).filter(Boolean).slice(0, 2).join('');   /* the verdict and two tags at most */
  /* a role nobody judged shows no verdict */
  const verdict = o.verdict === false ? '' : (r.v == null && o.verdict !== true) ? '' : P.ui.verdict(r.v);
  const why = o.sub != null ? String(o.sub) : (r.why || (stage === 'decide' || stage === 'build' ? '' : (r.sub || '')));
  const more = o.more ? P.ui.more(o.more, { title: r.co, sub: r.role }) : '';
  const state = edgeOf(pressed) || stateKey(o.state);
  const hasAct = o.act === true || (o.act !== false && !!(b || more));
  const cls = `row role${o.tick ? ' has-tick' : ''}${ticked ? ' ticked' : ''}${state ? ' ' + P.ui.edge(state) : ''}${hasAct ? '' : ' no-act'}${b && b.kind === 'quiet' ? ' quiet-act' : ''}`;
  const below = o.below ? `<div class="below">${o.below}</div>` : '';
  /* button.kind 'quiet' draws the row's action as a quiet word, for a list where most rows never need it (What happened on Waiting for news) */
  const press = !b || pressed ? '' : P.ui.button(b.label, b.act, b.kind === 'quiet' ? 'quiet' : 'outline', Object.assign({ id }, obj(b.data), b.key ? { key: b.key } : {}));
  /* the mark Needs Chrome says nothing new beside a button that reads Send in Chrome */
  const mark = b && !pressed && b.mark && !(/chrome/i.test(b.mark) && /chrome/i.test(b.label || '')) ? P.ui.mark(b.mark) : '';
  const place = r.place ? `<span class="row-place">${esc(r.place)}</span>` : '';
  if (!stacked) {
    const sub = why || place ? `<div class="row-sub">${why ? `<span class="row-why">${esc(why)}</span>` : ''}${place}</div>` : '';
    /* every row of a list keeps the same columns, also the row that has nothing to say in one */
    const meta = `<div class="row-meta">${o.stage ? `<span class="x-slot">${stageWord}</span>` : ''}<span class="v-slot">${verdict}${tags ? `<span class="row-tags">${tags}</span>` : ''}</span></div>`;
    const act = hasAct ? `<div class="row-act"><div class="row-do">${pressed ? P.ui.stateTag(pressed) : mark + press}</div>${more}</div>` : '<div class="row-act"></div>';
    return `<div class="${cls}" ${rowAct} data-id="${esc(id)}">${tick}<div class="row-main"><div class="row-title"><${openTag}>${names}</${openEnd}></div>${sub}</div>${meta}${act}<span class="row-go" aria-hidden="true"></span>${below}</div>`;
  }
  /* stacked. Once pressed the state takes its own line, a failed one with its reason, and Undo or Press again stands where the button stood. */
  const bad = pressed && (pressed.state === 'failed' || pressed.state === 'cut');
  const word = !pressed || !stateWords(pressed) ? ''
    : bad && pressed.reason ? `<span class="state-say"><span class="word bad">${esc(stateWords(pressed))}.</span> <span class="cap">${esc(stop(String(pressed.reason)))}</span></span>`
      : pressed.state === 'done' && pressed.result ? `<span class="state-say"><span class="word good">Done.</span> <span class="cap">${esc(stop(String(pressed.result)))}</span></span>`
          : `<span class="word${stateTone(pressed)}">${esc(stateWords(pressed))}</span>`;
  const after = !pressed ? press : bad ? P.ui.button('Press again', 'press-again', 'outline', { key: b.key })
    : ['waiting', 'atonce', 'saved'].includes(pressed.state) ? P.ui.quiet('Undo', 'undo', { key: b.key })
      : pressed.state === 'done' && pressed.link ? `<a class="btn quiet" href="${esc(pressed.link)}">${esc(pressed.see || 'See it')}</a>` : '';
  const cells = `${verdict}${tags}${stageWord}${place}${mark}`;
  const act = after || more ? `<div class="row-act">${after}${more}</div>` : '';
  const l3 = cells || act ? `<div class="row-l3"><span class="row-cells">${cells}</span>${act}</div>` : '';
  const l4 = word ? `<div class="row-l4">${word}</div>` : '';
  return `<div class="${cls} stacked" ${rowAct} data-id="${esc(id)}">${tick}<div class="row-main"><${openTag}><span class="row-l1 row-title">${names}</span>` +
    `${why ? `<span class="row-l2 row-why">${esc(why)}</span>` : ''}<span class="row-go" aria-hidden="true"></span></${openEnd}>${l3}${l4}</div>${below}</div>`;
};

/* ---------- one listener for every press of a button, routed by data-act ---------- */
const YES_ACTS = new Set(['rc-ask-yes']);
function onClick(ev) {
  const t = ev.target;
  if (!t || !t.closest) return;
  if (S.sheet && !P.phone() && !E.sheet.contains(t) && !(S.sheet.anchor && S.sheet.anchor.contains(t))) closeSheet(true);
  if (t === E.scrim) { ev.preventDefault(); closeTop(); return; }
  const el = t.closest('[data-act]');
  if (!el || el.disabled || el.getAttribute('aria-disabled') === 'true') return;
  /* a link or a control of its own inside a row keeps its own work */
  const inner = t.closest('a[href], button, input, textarea, select, summary, label');
  if (inner && inner !== el && el.contains(inner)) return;
  if (!el.matches('a, button, input, summary') && String(window.getSelection && window.getSelection()).trim()) return;   /* he was marking text, not opening the row */
  const act = el.dataset.act, fn = ACTS[act];
  /* Safari leaves focus where it was when a button is clicked. Focus goes to what he pressed, so an overlay it opens knows where to hand focus back. */
  const origin = el.matches(FOCUSABLE) ? el : el.querySelector('.open');
  if (origin && document.activeElement !== origin) { try { origin.focus({ preventScroll: true }); } catch (e) { /* it stays where it was */ } }
  if (E.sheet.contains(el) && act !== 'close-sheet') closeSheet(false);
  if (typeof fn !== 'function') { console.warn(`P.on: nothing listens for the act "${act}"`); return; }
  ev.preventDefault();
  /* his yes at the question a sector asks before a build (Build it too) goes with the build that follows, as gambling_ok */
  if (YES_ACTS.has(act) && el.dataset.id && P.store && typeof P.store.yes === 'function') P.store.yes(el.dataset.id);
  try { fn(el.dataset, el, ev); } catch (e) { console.error(`P.on: "${act}" threw`, e); }
}
function closeTop() {
  const l = S.layers[S.layers.length - 1];
  if (!l) return false;
  if (l.name === 'sheet') closeSheet(false);
  else if (l.name === 'chat') P.chat.close();
  else if (l.name === 'drawer') P.drawer.close();
  else if (typeof l.close === 'function') l.close();
  return true;
}
const typing = el => !!el && (el.nodeName === 'TEXTAREA' || el.nodeName === 'SELECT' || el.isContentEditable || (el.nodeName === 'INPUT' && !['checkbox', 'radio', 'button', 'submit'].includes(el.type)));
/* P.key(fn): fn(key, event) runs for a key pressed outside a box, and returns true when it took it */
P.key = fn => P.hook('key', fn);
function onKey(ev) {
  const el = document.activeElement;
  if (ev.key === 'Escape') { if (closeTop()) ev.preventDefault(); else if (S.note) leaveNote(false); return; }
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing && el && el.getAttribute && el.getAttribute('data-enter') && typeof ACTS[el.getAttribute('data-enter')] === 'function') {
    ev.preventDefault();
    if (boxSaveOff(el)) return;   /* the Save of this box is off: Enter writes nothing, and the keyboard stays in the box */
    try { ACTS[el.getAttribute('data-enter')](el.dataset, el, ev); } catch (e) { console.error(e); }
    return;
  }
  if (S.sheet && (ev.key === 'ArrowDown' || ev.key === 'ArrowUp')) {
    const items = Array.from(E.sheet.querySelectorAll('button')).filter(shown), i = items.indexOf(el);
    if (items.length) { ev.preventDefault(); items[(i + (ev.key === 'ArrowDown' ? 1 : items.length - 1)) % items.length].focus(); }
    return;
  }
  if (ev.metaKey || ev.ctrlKey || ev.altKey || typing(el)) return;
  const top = S.layers[S.layers.length - 1], root = top ? top.el : E.view;
  /* / jumps to the box, when one is on the screen */
  if (ev.key === '/' && !top) { const box = Array.from(E.view.querySelectorAll('[data-slash]')).find(shown); if (box) { ev.preventDefault(); box.focus(); if (box.select) box.select(); } return; }
  for (const fn of HOOKS.key) { try { if (fn(ev.key, ev) === true) { ev.preventDefault(); return; } } catch (e) { console.error(e); } }
  /* a button that carries data-hot="1" answers to the key 1, in the open overlay or else on the screen, unless it is off */
  if (ev.key.length === 1) { const hot = Array.from(root.querySelectorAll(`[data-hot="${cssq(ev.key)}"]`)).find(b => shown(b) && !b.disabled && b.getAttribute('aria-disabled') !== 'true'); if (hot) { ev.preventDefault(); hot.click(); } }
}
function onInput(ev) {
  const el = ev.target;
  if (!el || !el.getAttribute) return;
  const k = el.getAttribute('data-keep');
  if (k != null) { S.kept.set(k, el.value); syncSaves(k); }   /* a Save of this box turns on or off as he types, in place */
  const name = el.getAttribute('data-input');
  if (name && typeof INPUTS[name] === 'function') { try { INPUTS[name](el.value, el, ev); } catch (e) { console.error(`P.onInput: "${name}" threw`, e); } }
}

/* the acts the shell answers itself */
P.on('open-role', d => { if (P.provided('openRole')) P.call('openRole', d.id); else P.go(S.at.tab, S.at.section, 'role-' + d.id); });
P.on('open-agent', d => P.call('openAgent', d.key));
P.on('teach-carry', d => { if (!d.agent) return; P.keep('teach-carry:' + d.agent, d.box ? P.kept(d.box).trim() : ''); P.call('openAgent', d.agent); });
P.on('tick', d => P.ticks.toggle(d.list, d.id));
P.on('undo', d => P.undo(d.key));
/* the button of P.ui.act: one press of store.js, its action and its arguments as the button holds them */
P.on('press', d => { let args = null; try { args = JSON.parse(d.args || '{}'); } catch (e) { args = null; } if (args && typeof args === 'object') P.press(String(d.action || ''), args); });
/* Press again on a press that failed, was refused or dropped out: a new press of the same, written as the first one was */
P.on('press-again', d => {
  const key = String(d.key || ''), own = S.presses.get(key);
  if (own && own.spec) { S.presses.delete(key); S.v++; P.press(own.spec); return; }
  const p = pressOf(key);
  if (p) { P.press(p.action, Object.assign({}, obj(p.args))); return; }
  console.warn('P: Press again has no press to bring back for the key "' + key + '"');
});
P.on('more', (d, el) => { const m = MORE.get(d.more); if (m) P.sheet.open({ title: m.title, sub: m.sub, items: m.items, anchor: el }); });
P.on('copy', (d, el) => {
  const text = COPY.get(d.copy) || '';
  const done = () => { const was = el.textContent; el.textContent = 'Copied'; setTimeout(() => { if (el.isConnected && el.textContent === 'Copied') el.textContent = was; }, 1600); if (d.then && typeof ACTS[d.then] === 'function') ACTS[d.then](d, el); };
  P.copy(text).then(ok => { if (el.isConnected) el.focus({ preventScroll: true }); if (ok) done(); });   /* P.copy (more.js) says it in a line when the browser refuses */
});
P.on('close-drawer', () => P.drawer.close());
P.on('close-chat', () => P.chat.close());
P.on('close-sheet', () => P.sheet.close());
P.on('note-undo', () => { const n = S.note; if (!n) return; const u = n.undo; leaveNote(true); if (typeof u === 'function') { try { u(); } catch (e) { console.error(e); } render(); } else if (u) P.undo(u); });
P.on('chat-ask', () => {
  const c = S.chat, text = P.kept('chat-box').trim();
  if (!c || !text) return;
  if (typeof c.send === 'function') { P.keep('chat-box', ''); runSafe(() => c.send(text)); return; }   /* a chat that asks Claude (more.js) */
  c.messages.push({ who: 'you', text });
  P.keep('chat-box', '');
  let a = null;
  try { a = typeof c.answer === 'function' ? c.answer(text) : null; } catch (e) { console.error(e); }
  /* a chat with no answer of its own says so in one plain line. The chats that ask Claude come with more.js. */
  for (const m of (Array.isArray(a) ? a : [a || { text: 'This page does not ask Claude yet.', copy: false }])) c.messages.push(Object.assign({ who: 'claude' }, obj(m)));
  render();
  const log = E.chat.querySelector('.chat-log'); if (log) log.scrollTop = log.scrollHeight;
});
P.on('chat-stop', () => { const c = S.chat; if (c && typeof c.stop === 'function') runSafe(c.stop); });
/* a suggested question goes in the box, where he reads it and asks */
P.on('chat-suggest', d => { P.keep('chat-box', String(d.text || '')); const box = E.chat.querySelector('textarea'); if (box) box.focus({ preventScroll: true }); });

/* ---------- one of his decisions, with its two answers ---------- */
/* ASK_OPEN: the box In my own words is open.  ASK_CHANGE: he tapped Change on one he answered before. */
const ASK = new Map(), ASK_OPEN = new Set(), ASK_CHANGE = new Set();
/* the line beside the Save of In my own words while its box is empty */
const ASK_EMPTY = 'Write your answer first.';
/* one card of PD.questions, by its id */
function cardOf(id) { return arr(PD.questions).find(q => q && q.id != null && String(q.id) === String(id)) || null; }
/* What a decision holds: null while it is open, else { words, choice, s, fresh }.
   words: his answer.  choice: 'default' (its first answer), 'other' (its second) or 'words' (his own).  s: the save of this sitting, when one holds it.
   fresh: he gave it in this sitting, so its card still shows the two answers and the tag of its save.
   An answer from before (his card carries it as his) is not fresh: its card reads "You said:" with his words and the quiet word
   Change, and shows no button until he taps it. */
function heldOf(q) {
  q = obj(q);
  const id = String(q.id == null ? '' : q.id), a = arr(q.answers).map(String);
  const choiceOf = t => (t === a[0] ? 'default' : t === a[1] ? 'other' : 'words');
  const s = S.saves.get('answer:' + id);
  if (s) { const t = String(s.value == null ? '' : s.value); return { words: t, choice: s.words ? 'words' : choiceOf(t), s, fresh: true }; }
  const his = q.his || q.said;
  if (!his) return null;
  return { words: String(his), choice: ['default', 'other', 'words'].includes(q.choice) ? q.choice : choiceOf(String(his)), s: null, fresh: false };
}
/* P.decision(n): one card of PD.questions, by its number or by its id, or null. */
P.decision = n => arr(PD.questions).find(q => q && q.id != null && q.question && (q.n === n || String(q.id) === String(n))) || null;
/* P.ui.ask(q, { compact, readOnly, count, changes })   q: { id, n, of, question, answers: [default, other], changes }, and his when his card already holds his words.
   Open: the question in bold, its two answers as buttons with the default first, "In my own words", then the grey line "If you say nothing:" and the default.
   A tap saves answer:<id> with P.save. The chosen button takes the pale form, the grey line turns to "You said:" and his answer, and the
   tag of the save stands under it, as under every other save.
   Answered before this sitting: "You said:" with his words and the quiet word Change, which brings the two answers back. No button until he taps it.
   compact: the question and its answers on one row, for a card that asks in the place the decision changes. Once the decision was answered
   before this sitting it is the question, "You said:" and Change, as any other card: a screen that shows only what waits on him
   (Home) asks P.openQuestions() first and draws no card for a settled decision.  readOnly: the two answers named on one line, no button.
   count: the grey line "Decision 1 of 5" on top.  changes: the line "What it changes". */
P.ui.ask = (q, o) => {
  q = obj(q); o = obj(o);
  const id = String(q.id == null ? '' : q.id);
  if (!id || !q.question) return '';
  ASK.set(id, q);
  const a = arr(q.answers).map(String).slice(0, 2), h = heldOf(q), s = h ? h.s : null;
  const said = h ? h.words : '', before = !!h && !h.fresh;
  const changing = before && ASK_CHANGE.has(id), buttons = !o.readOnly && (!before || changing);
  const open = buttons && ASK_OPEN.has(id);
  const count = o.count && q.n && q.of ? `<p class="cap">Decision ${esc(q.n)} of ${esc(q.of)}</p>` : '';
  const changes = o.changes && q.changes ? `<p class="cap ask-ch"><span class="ask-k">What it changes</span> ${esc(q.changes)}</p>` : '';
  const pick = o.readOnly
    ? `<p class="ask-ro"><span>${esc(a[0] || '')}</span><span class="cap">Default</span>${a[1] ? `<span class="ask-or">${esc(a[1])}</span>` : ''}</p>`
    : !buttons ? ''
      : `<div class="btns ask-a">${a.map((t, i) => `<button type="button" class="btn" aria-pressed="${said === t}" data-act="ask-answer" data-id="${esc(id)}" data-i="${i}">${esc(t)}</button>`).join('')}` +
        `<button type="button" class="linkbtn" data-act="ask-words" data-id="${esc(id)}" aria-expanded="${open}">In my own words</button></div>`;
  const box = open ? `<div class="ask-box"><input type="text" data-keep="ask-words:${esc(id)}" data-enter="ask-words-save" data-id="${esc(id)}" aria-label="In my own words" autocomplete="off">` +
    `${P.ui.save({ act: 'ask-words-save', data: { id }, box: 'ask-words:' + id, empty: ASK_EMPTY })}</div>` : '';
  let line;
  if (!h) line = `<p class="cap ask-until">If you say nothing: ${esc(q.default || a[0] || '')}</p>`;
  else {
    const change = before && !o.readOnly ? `<button type="button" class="btn quiet ask-change" data-act="ask-change" data-id="${esc(id)}" aria-expanded="${changing}">Change</button>` : '';
    line = `<p class="ask-said"><span class="cap">You said:</span> <span>${esc(said)}</span>${change}</p>`;
    if (s) line += `<p class="ask-drawn">${P.ui.stateTag(s)}</p>`;   /* an answer of this sitting: a drawing, as every other save */
  }
  /* compact: the answers come straight after the question, so the two share a row */
  return `<div class="ask${o.compact ? ' compact' : ''}${before ? ' answered' : ''}" data-id="${esc(id)}">${count}<p class="ask-q"><strong>${esc(q.question)}</strong></p>${o.compact ? pick + changes : changes + pick}${box}${line}</div>`;
};
const askLine = (q, t) => (q.title ? `${q.title}: ${t}` : `${q.question} ${t}`);
P.on('ask-answer', d => {
  const id = String(d.id), q = ASK.get(id) || cardOf(id), t = q ? arr(q.answers)[+d.i] : null;
  if (t == null) return;
  const h = heldOf(q);
  if (h && h.words === String(t)) { if (ASK_CHANGE.delete(id)) render(); return; }   /* the answer it already holds: nothing is saved again */
  ASK_OPEN.delete(id);
  P.save({ key: 'answer:' + id, value: String(t), line: askLine(q, t) });
});
/* Change on a decision he answered before: the two answers show again, and a second tap puts them away */
P.on('ask-change', d => { const id = String(d.id); if (!ASK_CHANGE.delete(id)) ASK_CHANGE.add(id); ASK_OPEN.delete(id); render(); });
P.on('ask-words', (d, el) => {
  const id = String(d.id);
  if (ASK_OPEN.has(id)) ASK_OPEN.delete(id); else ASK_OPEN.add(id);
  render();
  const root = el && el.closest ? el.closest('.ask') : null, box = root ? root.querySelector('.ask-box input') : null;
  if (box) box.focus({ preventScroll: true });
});
P.on('ask-words-save', d => {
  const id = String(d.id), q = ASK.get(id) || cardOf(id), t = P.kept('ask-words:' + id).trim();
  if (!q || !t) return;
  ASK_OPEN.delete(id);
  P.keep('ask-words:' + id, '');
  P.save({ key: 'answer:' + id, value: t, words: t, line: q.title || q.question });
});

/* the element that scrolls now: the open drawer, or the frame. The capture tool reads it. */
P.scroller = () => {
  if (S.chat && !E.chat.classList.contains('beside')) return E.chat.querySelector('.chat-log') || E.frame;
  return (S.drawer ? E.drawer.querySelector('.dr-scroll') : null) || E.frame;
};

/* ---------- start ---------- */
function boot() {
  for (const id of ['stage', 'frame', 'hd', 'tabs', 'side', 'view', 'layer', 'scrim', 'drawer', 'chat', 'sheet', 'note', 'dock']) E[id] = $(id);
  if (!E.frame || !E.view) { console.error('P: the skeleton is not on the page'); return; }
  S.booted = true;
  const title = obj(window.LIVE).title;   /* the tab's name is the build's, as on the old page */
  if (typeof title === 'string' && title.trim()) document.title = title;
  document.addEventListener('click', onClick);
  document.addEventListener('keydown', onKey);
  document.addEventListener('input', onInput);
  /* a press on what is off, such as an off Save, leaves the keyboard where it was, where the browser would put it on the button */
  document.addEventListener('mousedown', ev => { const t = ev.target; if (t && t.closest && t.closest('[aria-disabled="true"]')) ev.preventDefault(); });
  document.addEventListener('toggle', ev => { const el = ev.target; if (el && el.nodeName === 'DETAILS' && el.getAttribute('data-k')) S.folds.set(el.getAttribute('data-k'), el.open); }, true);
  E.drawer.addEventListener('scroll', ev => { const sc = ev.target; if (!sc.classList || !sc.classList.contains('dr-scroll')) return; const t = sc.querySelector('.dr-head h2'); E.drawer.classList.toggle('scrolled', t ? t.getBoundingClientRect().bottom < sc.getBoundingClientRect().top + 4 : sc.scrollTop > 56); }, true);
  E.frame.addEventListener('scroll', () => { if (S.sheet && !P.phone()) closeSheet(false); }, { passive: true });
  E.frame.addEventListener('pointerdown', ev => { const sc = ev.target.closest && ev.target.closest('.slide-in'); S.slid = sc || null; }, { passive: true });
  window.addEventListener('hashchange', fromAddress);
  window.addEventListener('popstate', fromAddress);
  window.addEventListener('resize', () => { if (measure()) closeSheet(true); render(); placeSheet(); });
  if (window.ResizeObserver) new ResizeObserver(() => { if (measure()) { closeSheet(true); render(); } }).observe(E.stage);
  measure();
  const at = parse(location.hash);
  setAddress(P.href(at.tab, at.section, at.open), true);
  S.at = { tab: at.tab, section: at.section, open: '' };
  apply(at);
  landed(at);
  /* once the fonts are in, the widths the header was fitted on are measured again */
  if (document.fonts && document.fonts.ready && document.fonts.ready.then) document.fonts.ready.then(() => { FIT.key = ''; FIT.html = ''; render(); }, () => {});
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
