/* s-record.js: a role's record at each stage, the walk over To decide and To build, a reply to answer, and the chats of a role.
   Reads PD.roles, the record files through P.rec, PD.checks, PD.takes, PD.reply, PD.interviews, and live.hold and live.whatFits. His
   gambling switch and his go for each form are the store's (P.store.gamblingMode, P.sendGoLine). Gives openRole(id, open), openWalk(list, filter, ids, start)
   and openReply(id). openRole(id, 'build', words) opens a gambling role his values ask about on Build it?, his words going with that build.
   Every press is a row of the store map, written through P.press: Judge, Pass, Build, Build only this file, Change this on each built
   file, I sent it, Send in Chrome, How this one goes out, What happened and Add an interview. The guard of core.js (ROW_ACTS) draws a
   button only on a status its action takes, and turns off one whose role is held, with the line of why.
   The chats are P.chat: Ask about this role, Draft my answer, Why it stops and Ask the coach. A PDF opens in the page through P.file and
   downloads through P.download. A role shows what its record holds and no more: no example, no stand in. */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const esc = P.esc, ui = P.ui, PD = P.d || {};
const obj = x => (x && typeof x === 'object' && !Array.isArray(x)) ? x : {};
const arr = x => (Array.isArray(x) ? x : []);
const live = () => obj(window.LIVE);
const isRadar = id => /^R\d+$/.test(String(id));

/* the module's own state, in memory only: which panel is open and what he picked. A reload starts fresh. */
const fresh = () => ({ what: {}, pick: {}, files: {}, change: {}, one: {}, edit: {}, words: {}, ask: {}, post: {}, gap: {}, walk: null });
let my = fresh();
P.onReset(() => { my = fresh(); });

/* the words of section 6, for the lines a record wrote before the words changed */
const words = t => String(t == null ? '' : t).replace(/\bas a room\b/g, 'as an interview').replace(/\bquiet rooms?\b/gi, 'gone quiet').replace(/\brooms\b/g, 'interviews').replace(/\broom\b/g, 'interview');
/* where a role stands now and its status: the list his presses put it in, as store.js reads them. 'passed' is off every list. */
const stageOf = r => P.stageNow(r.id) || r.stage;
const statusOf = r => String((typeof P.statusOf === 'function' ? P.statusOf(r.id) : r.status) || '');
const overlay = id => (P.store && typeof P.store.overlay === 'function' ? obj(P.store.overlay(id)) : {});
const shortCo = co => String(co || '').replace(/\s*\(.*\)\s*$/, '');
const room = id => arr(obj(PD.interviews).open).find(x => String(x.id) === String(id)) || null;
const replyOf = id => (String(obj(PD.reply).id) === String(id) ? PD.reply : null);
const chats = () => typeof P.canChat === 'function' && P.canChat();
/* a card of the record. state ('you', 'claude', 'done', 'bad') gives it the 3 px edge of that state, and word says the state once, beside the title. */
const card = (title, html, state, word) => `<div class="card rc-card${state ? ' ' + ui.edge(state) : ''}">` +
  (word ? `<div class="rc-chead"><h3>${esc(title)}</h3>${ui.stateWord(word, state)}</div>` : `<h3>${esc(title)}</h3>`) + `${html}</div>`;
/* the door to the agent that made a card, on the card's last text line: "Judged 3 Nov. Agent: Judge" */
const by = agent => (agent ? ui.agentLink(agent) : '');
const last = (text, agent) => (text || agent ? `<p class="cap rc-by">${esc(text || '')}${text && agent ? ' ' : ''}${by(agent)}</p>` : '');
const fold = (title, html, k) => `<div class="rc-fold">${ui.fold(title, html, { k, card: true })}</div>`;
const toTop = () => { const sc = document.querySelector('#drawer .dr-scroll'); if (sc) sc.scrollTop = 0; };
/* a link a record holds: its first word, when that is a web address. Some records hold a note there, or a note after the address. */
const linkOf = v => { const s = String(v == null ? '' : v).trim().split(/\s+/)[0]; return /^https?:\/\//i.test(s) ? s : ''; };
const siteOf = v => String(v == null ? '' : v).trim().split(/\s+/)[0];
/* a day a record wrote as numbers reads as a day: "added 22 Sep" */
const days = t => String(t == null ? '' : t).replace(/\b\d{4}-\d{2}-\d{2}\b/g, d => P.day(d));
const focusBox = keep => { const el = Array.from(document.querySelectorAll('#drawer [data-keep]')).find(x => x.getAttribute('data-keep') === keep); if (el) el.focus({ preventScroll: true }); };

/* ---------- a gambling role by his switch, as run_action.check_rows reads it: ask (Build asks Build it? first, no one file),
   flag (Claude tells him at the build), build (nothing said), skip (no build and no one file, and the record says why).
   The store reads his switch for every screen (P.store.gamblingMode, ruling 20), so the record and Home never disagree. ---------- */
const gambleMode = r => (r && P.store && P.store.gambles(r) ? P.store.gamblingMode() : '');
const asksFirst = r => gambleMode(r) === 'ask';
const never = r => gambleMode(r) === 'skip';
const NEVER = 'Your values say never to build a gambling role.';
/* a role may build one file before its build (canPart of the old page): on To decide or To build, not stopped by a language,
   and not a gambling role that asks first or is never built, since the engine takes no part of either */
const canPart = (r, st) => ['decide', 'build'].includes(st) && (isRadar(r.id) || ['SCOUTED', 'TO BUILD'].includes(statusOf(r))) && !r.lang && !asksFirst(r) && !never(r);
const canChange = r => !isRadar(r.id) && statusOf(r) === 'BUILT';

/* ---------- one press of a role, with the words every tab shows. Pass and I sent it act at once and move the role. ---------- */
const VERB = { judge: ['Judge', 'judge'], pass: ['Pass', 'judge'], build: ['Build', 'build'] };
function pressRole(r, kind, o) {
  o = obj(o);
  const id = r.id;
  if (kind === 'build' && never(r)) return null;   /* the engine refuses it, so nothing is written */
  if (kind === 'pass') return P.press({ key: 'pass:' + id, line: `${r.co} passed`, agent: 'judge', atOnce: true, moves: [{ id, to: 'passed' }], note: o.note });
  if (kind === 'sent') return P.press({ key: 'sent:' + id, line: `${r.co} marked as sent`, agent: 'presses', atOnce: true, moves: [{ id, to: 'sent' }], note: o.note });
  const both = kind === 'build' && r.v == null;
  return P.press({ key: kind + ':' + id, line: `${both ? 'Judge and build' : VERB[kind][0]} ${r.co}${o.words ? ', with your words' : ''}`, agent: both ? 'judge' : VERB[kind][1],
    words: o.words || undefined, note: o.note, undo: o.undo, gamblingOk: o.yes ? [String(id)] : undefined });
}
/* one file of a role: build-part before its build, change of a built role. Each file is its own press, so a second file never takes
   the place of the first. The document is the one a chat's button writes for the same file. */
const PARTS = [['CV', 'cv', 'CV'], ['Letter', 'letter', 'letter'], ['Messages', 'outreach', 'messages']];
const PART_KEY = { CV: 'cv', Letter: 'letter', Messages: 'outreach' };
const partKey = (id, what) => `part:${id}:${what}`;
function pressPart(r, what, w, undo) {
  const id = String(r.id), built = canChange(r), name = obj(PARTS.find(p => p[1] === what))[2] || what, key = partKey(id, what);
  const args = Object.assign(isRadar(id) ? { radar_id: id } : { row: id }, { what }, w ? { notes: String(w).slice(0, 3000) } : {});
  return P.press({ key, docs: [{ action: built ? 'change' : 'build-part', args, keys: [key] }], line: `${built ? 'Change' : 'Build only'} the ${name} for ${r.co}`,
    agent: 'build', words: w || undefined, undo });
}
/* What happened acts at once: the role joins the list its outcome names, as the store moves it (P.store.moveOf). An answer that keeps
   the status, I answered or They cancelled or moved it, leaves it where it is. They cancelled or moved it is a press of its own key, so a
   later answer in the same sitting never takes its place. */
const whatOf = label => (P.store && typeof P.store.whatOf === 'function' ? P.store.whatOf(label) : '');
const whatWord = value => (P.store && typeof P.store.whatWord === 'function' ? P.store.whatWord(value) : '');
const whatKey = (id, what) => (what === 'CANCELLED' ? 'cancel:' : 'what:') + id;
function logWhat(id, choice, w, undo) {
  const r = P.role(id);
  if (!r || !choice) return null;
  const what = whatOf(choice), to = P.store && typeof P.store.moveOf === 'function' ? P.store.moveOf(what) : '';
  return P.press({ key: whatKey(r.id, what), line: `What happened at ${r.co}: ${choice}`, agent: 'presses', atOnce: true, moves: to ? [{ id: r.id, to }] : [],
    what: what || undefined, words: w || undefined, undo });
}
const choiceOf = p => (p && typeof p.line === 'string' ? p.line.split(': ').pop() : '');
/* the answers of What happened for this role, in the order live.whatFits gives them for its status, less those its row does not take
   (P.store.whatTakes: a role closed before it went out takes none). The guard of core.js draws only these. */
function takesOf(r) {
  const labels = Array.from(new Set([].concat(...Object.values(obj(PD.takes)).map(arr))));
  const own = P.store && typeof P.store.whatTakes === 'function' ? P.store.whatTakes(String(r.id)) : null;
  const fits = own ? arr(own) : arr(obj(live().whatFits)[isRadar(r.id) ? '' : statusOf(r)]);
  const out = fits.map(v => labels.find(l => whatOf(l) === v)).filter(Boolean);
  /* They cancelled or moved it only where the room takes it now (P.store.fitsFrom), never on a room already off */
  const fit = l => !P.store || typeof P.store.fitsFrom !== 'function' || P.store.fitsFrom('what', String(r.id), l);
  return (out.length ? out : arr(obj(PD.takes)[stageOf(r)])).filter(fit);
}

/* ---------- how a role goes out, as the old page named each way. The two ways in Chrome need a link to apply. ---------- */
const MODES = [['chrome', 'Claude sends this in Chrome'], ['chrome-step', 'Claude sends this, and you do one step'], ['you', 'You send this'],
  ['email', 'You send this by email'], ['check', 'Claude checks how it goes in at build']];
const SEND_MODE = { claude: 'chrome', step: 'chrome-step', you: 'you', unknown: 'check' };
const modeOf = (r, rec) => String(overlay(r.id).mode || obj(obj(rec).how).mode || SEND_MODE[r.send] || 'check');
/* the line under Send in Chrome (store map row 7) is P.sendGoLine of store.js, the one Applications draws (ruling 24) */

/* ---------- the posting: its text without the machine lines some postings open on, and the day it was posted ---------- */
const MACHINE = /^(Title|Company|Location|Posted|URL|Apply|Source)\s*:/i;
const SAVED = /^#\s*Saved\s+\d{4}-\d{2}-\d{2}\b/i;   /* the line a saved posting opens on: the day it was saved and its row. Never the company's words. */
const NOTE_HEAD = /^#\s+\S/;   /* a heading Claude wrote over its own note of a posting */
const NOTE_FROM = /^[-*\s]*\**\s*(Source|Retrieved)\b|\bpasted\b|\b\w+'s paste\b|\bsaved \d{4}-\d{2}-\d{2}\b/i;   /* a line that says where the text came from */
const NOTE_FILE = /\b[\w-]+\/[\w/-]+\.(?:md|py|toml|xlsx)\b|\b\d\d-[\w-]+\.md\b|\bcanon\b/;   /* a file of the repo, or its inside word. Small letters only: Canon is also a company. */
function postingOf(rec) {
  const lines = String(obj(obj(rec).posting).text || '').replace(/\r\n?/g, '\n').split('\n');
  let i = 0, n = 0, posted = '';
  while (i < lines.length && !lines[i].trim()) i++;
  if (i < lines.length && SAVED.test(lines[i].trim())) { i++; while (i < lines.length && !lines[i].trim()) i++; }
  const start = i;
  while (i < lines.length && MACHINE.test(lines[i].trim())) {
    const m = /^Posted\s*:\s*(\d{4}-\d{2}-\d{2})/i.exec(lines[i].trim());
    if (m) posted = m[1];
    i++; n++;
  }
  if (n < 2) { i = start; posted = ''; }   /* one such line alone is the posting's own words */
  while (i < lines.length && !lines[i].trim()) i++;
  /* An older posting is Claude's note of what he pasted, not the company's text. Three things in such a note are never the company's words,
     and only these are touched: the heading Claude wrote over it when a Source line follows, a line that names a file of the repo or its
     inside word canon, and the day on a line that says where the text came from, which reads as 17 Oct here. Every other line stays. */
  let rest = lines.slice(i);
  const next = rest.slice(1).find(l => l.trim()) || '';
  if (rest.length > 1 && NOTE_HEAD.test(rest[0].trim()) && NOTE_FROM.test(next.trim())) rest = rest.slice(1);
  rest = rest.filter(l => !NOTE_FILE.test(l)).map(l => (NOTE_FROM.test(l.trim()) ? l.replace(/\b(\d{4}-\d{2}-\d{2})\b/g, (m, d) => P.day(d)) : l));
  while (rest.length && !rest[0].trim()) rest.shift();
  return { text: rest.join('\n').replace(/\s+$/, ''), posted };
}
/* the fewest lines the text can take when a line holds per letters at most. Over 14, the record cuts it. */
const linesOf = (text, per) => String(text).split('\n').reduce((n, l) => n + Math.max(1, Math.ceil(l.length / per)), 0);

const DEBRIEF_SAY = 'Debrief gives you what went well, what to fix, and adds it to your prep.';
const WHY_STOP = 'Why does the language stop the build?';
/* the answer to a recruiter his messages hold, which he copies: the old page's Copy my answer */
const answerOf = rec => arr(obj(rec).files).find(f => f && f.answer && f.copy && f.text && !f.priv) || null;

/* ---------- the head: every start of the stage, each with its one tag, then Ask about this role and More ---------- */
function startsOf(r, st, rec) {
  const id = r.id;
  const b = (label, act, key, data, extra) => Object.assign({ label, act, key, data: Object.assign({ id }, data) }, extra);
  const press = (label, kind) => b(label, 'rc-press', kind + ':' + id, { kind });
  const item = (label, act, data) => ({ label, act, data: Object.assign({ id }, data) });
  const what = b('What happened', 'rc-what', '', null, { outline: true });
  const withWords = kind => item(kind === 'judge' ? 'Judge with your words' : 'Build with your words', 'rc-words', { kind });
  const sent = item('I sent it', 'rc-sent');
  if (st === 'passed') return { row: [], more: [] };
  if (['decide', 'build', 'scouted', 'stale'].includes(st)) {
    const part = canPart(r, st) ? [item('Build only one file', 'rc-one')] : [];
    /* a posting in a language he does not speak, or a gambling role his values never build: no build, and the line of why */
    if (r.lang || never(r)) return { row: [press('Pass', 'pass')], more: [item(r.v == null ? 'Judge' : 'Judge again', 'rc-press', { kind: 'judge' }), withWords('judge'), 'gap', sent],
      stops: r.lang ? P.cap(String(r.lang)) : NEVER, why: !!r.lang };
    if (r.v == null) return { row: [press('Judge', 'judge'), press('Judge and build', 'build'), press('Pass', 'pass')], more: [withWords('judge'), ...part, 'gap', sent] };
    if (r.v === 'pass') return st === 'decide'
      ? { row: [press('Pass', 'pass')], more: [item('Build anyway', 'rc-press', { kind: 'build' }), withWords('build'), ...part, 'gap', sent] }
      : { row: [press('Build anyway', 'build')], more: [withWords('build'), ...part, item('Pass', 'rc-press', { kind: 'pass' }), 'gap', sent] };
    return { row: [press('Build', 'build')], more: [withWords('build'), ...part, item('Judge again', 'rc-press', { kind: 'judge' }), item('Pass', 'rc-press', { kind: 'pass' }), 'gap', sent] };
  }
  if (st === 'send') {
    /* Claude sends only where the record holds a link to send it in. Before the record loads, the short row is trusted. */
    const mode = modeOf(r, rec), link = rec == null || !!linkOf(obj(rec).apply_url), chrome = link && !['you', 'email'].includes(mode);
    const one = item(canChange(r) ? 'Change one file' : 'Build only one file', 'rc-one');
    if (chrome && /^chrome/.test(mode)) return { row: [b('Send in Chrome', 'rc-send', 'send:' + id, null, { mark: 'Needs Chrome' })], more: [sent, one] };
    return { row: [b('I sent it', 'rc-sent', 'sent:' + id)], more: chrome ? [item('Send in Chrome', 'rc-send'), one] : [one] };
  }
  if (st === 'sent') return { row: [what], more: [] };
  if (st === 'replied') {
    const prep = item('Prepare me', 'rc-prep');
    /* a reply that is his to answer: Copy my answer where his messages hold one, else Draft my answer in the role's chat */
    if (r.on === 'you' && !P.pressed('answered:' + id)) {
      const ans = answerOf(rec), row = ans ? [{ copy: ans.text, label: 'Copy my answer', f: ans, i: arr(obj(rec).files).indexOf(ans) }] : chats() ? [b('Draft my answer', 'rc-draft')] : [];
      return { row, more: [item('What happened', 'rc-what'), prep], already: true };
    }
    return { row: [what], more: [prep] };
  }
  if (st === 'interview') {
    /* Prepare me or Debrief by the day of the round and the reader's clock (P.roomStep, ruling 21), as Home and Interviews offer it */
    const step = P.roomStep(obj(obj(room(id)).when).day || obj(r.next).day, P.roomGiven(id), id);
    const round = item('Add an interview', 'rc-round'), whatItem = item('What happened', 'rc-what');
    /* Ask the coach by the buttons and Ask about this role in More, as the old page has them */
    const ask = chats() ? [item('Ask about this role', 'rc-ask')] : [];
    /* a round they cancelled or moved with no round after it: What happened, and Add an interview in More, with no Prepare me and no
       Debrief until a round comes after it (C2 of T27) */
    if (P.roomOff(id)) return { row: [what], more: [round, ...ask], coach: true };
    if (step === 'prep') return { row: [b('Prepare me', 'rc-prep', 'prep:' + id)], more: [round, whatItem, item('Debrief', 'rc-debrief'), ...ask], coach: true };
    if (step === 'debrief') return { row: [b('Debrief', 'rc-debrief', 'debrief:' + id)], more: [round, whatItem, ...ask], coach: true };
    /* a round he added names a day only the next build reads: no step until then, the line says so, and Prepare me stays in More */
    const later = P.roomLater(id);
    if (later) return { row: [what], more: [round, item('Prepare me', 'rc-prep'), item('Debrief', 'rc-debrief'), ...ask], coach: true, later };
    return { row: [what], more: [round, item('Debrief', 'rc-debrief'), ...ask], coach: true };
  }
  /* rejected, no response and closed: What happened where live.whatFits gives the status an answer (the guard of core.js) */
  return { row: [what], more: [] };
}
/* a press of this role whose button is not in the row any more (it sits in More, or the role moved on): the button shut, with its tag */
const ALSO = [['pass', () => 'Pass'], ['sent', () => 'I sent it'], ['build', r => (r.v == null ? 'Judge and build' : r.v === 'pass' ? 'Build anyway' : 'Build')],
  ['judge', r => (r.v == null ? 'Judge' : 'Judge again')], ['send', () => 'Send in Chrome'], ['prep', () => 'Prepare me'], ['debrief', () => 'Debrief']];
const HOW = ['send', 'build', 'judge', 'prep', 'debrief'];
function tagOf(key, id) {
  const p = P.pressed(key);
  if (!p) return '';
  /* See it would open the record he is already reading, whichever screen he opened it from */
  const here = !!p.link && String(p.link).endsWith('/' + encodeURIComponent('role-' + id));
  return ui.stateTag(here ? Object.assign({}, p, { link: '' }) : p);
}
const answeredFits = id => !P.store || typeof P.store.fitsFrom !== 'function' || P.store.fitsFrom('what', String(id), whatWord('ANSWERED'));
function headOf(r, rec) {
  const id = r.id, st = stageOf(r), m = startsOf(r, st, rec), tagStage = st === 'passed' ? r.stage : st, R = obj(rec);
  const sentByHim = !!P.pressed('sent:' + id) || !!overlay(id).sentOn;   /* he marked it as sent, so the tag says he sent it wherever the role goes next */
  const post = postingOf(R);
  const place = r.place ? (post.posted ? `${String(r.place).replace(/[.\s]+$/, '')}. Posted ${P.day(post.posted)}.` : r.place) : (post.posted ? `Posted ${P.day(post.posted)}.` : '');
  /* A role Claude would pass says so once, in the title of the card that opens the record, so the head leaves it out there. */
  const passSaid = r.v === 'pass' && (tagStage === 'decide' || tagStage === 'build');
  const verdict = passSaid ? '' : ui.verdict(r.v);
  /* Who sends: before a build only the exception is drawn, never Claude can send, and nothing while the role is still to decide. */
  const whoRole = Object.assign({}, r, { send: sentByHim ? 'you' : r.send });
  const noSender = tagStage === 'sent' && r.stage === 'sent' && whoRole.send == null ? '<span class="who">Sender not on record</span>' : '';
  const who = tagStage === 'decide' || P.sendWord(whoRole, tagStage) === 'Claude can send' ? '' : (ui.sendTag(whoRole, tagStage) || noSender);
  const all = `${verdict}${who}${r.flag ? ui.tag(r.flag) : ''}`;
  const tags = all ? `<div class="tags">${all}</div>` : '';
  /* a role held off Build and off the send list says why by its buttons, without opening More */
  const hold = String(obj(live().hold)[id] || '');
  let btns, mini = '';
  if (my.ask[id]) {
    btns = `<div class="rc-ask"><p><strong>This role is in ${esc(r.flag || 'Gambling')}. Build it?</strong></p><div class="btns">${ui.button('Build it too', 'rc-ask-yes', 'main', { id })}${ui.button('Leave it out', 'rc-ask-no', 'outline', { id })}</div></div>`;
  } else {
    const inRow = new Set(m.row.filter(x => x.key).map(x => x.key));
    const also = ALSO.filter(a => !inRow.has(a[0] + ':' + id) && P.pressed(a[0] + ':' + id))
      .map(a => `<span class="press">${ui.button(a[1](r), 'rc-none', 'outline', { disabled: true })}${tagOf(a[0] + ':' + id, id)}</span>`).join('');
    /* three weights and no fourth. One solid button a screen: the first start of the row, unless a panel is open under the head with its own,
       or a chat lies beside the record with its own. The second start is an outline button. Every other start and every door is a quiet word. */
    const busy = !!(my.words[id] || my.what[id] || my.one[id] || my.edit[id] || P.chat.isOpen());
    const row = m.row.map((x, i) => (x.copy != null
      ? copyOf(r, x.i, x.f || { text: x.copy }, x.label, 'outline', 'head').replace('class="btn"', `class="btn${i === 0 && !busy ? ' main' : ''}"`)
      : ui.pressButton({ label: x.label, act: x.act, kind: i === 0 && !x.outline && !busy ? 'main' : i < 2 ? 'outline' : 'quiet', key: x.key || undefined, data: x.data, mark: x.mark }))).join('');
    /* Copy my answer on an answer that still holds a gap asks first, under the buttons (ruling 28) */
    const asked = m.row.filter(x => x.copy != null && x.f).map(x => gapAsk(r, x.i, x.f, 'head')).join('');
    /* an answer he already sent: a quiet word beside his answer, with what it does */
    const already = m.already && answeredFits(id) ? `<span class="rc-with">${ui.quiet('I sent my answer', 'rc-answered', { id })}<span class="cap">Takes it off Waiting on you.</span></span>` : '';
    const ask = !chats() ? '' : m.coach ? ui.quiet('Ask the coach', 'rc-coach', { id }) : ui.quiet('Ask about this role', 'rc-ask', { id });
    const how = HOW.map(k => ui.howRun(k + ':' + id)).find(Boolean) || '';
    const first = m.row[0];
    /* what Debrief gives back, said before he presses it, in the words Interviews and Home use */
    const gives = first && first.act === 'rc-debrief' && !P.pressed(first.key) ? `<p class="cap">${esc(DEBRIEF_SAY)}</p>` : '';
    /* his go for each form, under Send in Chrome before he presses it, unless a hold says why it is off */
    const go = first && first.act === 'rc-send' && !P.pressed(first.key) && !hold ? `<p class="cap rc-go">${esc(P.sendGoLine())}</p>` : '';
    const stops = m.stops ? `<p class="cap rc-stops">${esc('Build stops here. ' + m.stops)}${m.why && chats() ? ' ' + ui.quiet('Why it stops', 'rc-why', { id }) : ''}</p>` : '';
    const later = m.later ? `<p class="cap rc-later">${esc(m.later)}</p>` : '';
    /* the quiet words keep together, so on a phone they take one line under the buttons and More never stands alone */
    btns = `<div class="btns rc-btns">${also}${row}${already}<span class="rc-quiets">${ask}${ui.more(m.more, { title: r.co, sub: r.role })}</span></div>${asked}${gives}${go}${stops}${later}${how}`;
    if (first && first.act && !first.outline && !busy && !(first.key && P.pressed(first.key))) mini = ui.button(first.label, first.act, 'main', Object.assign({}, first.data, first.key ? { key: first.key } : {}));
  }
  /* the role's one held line, as the guard of core.js names its own: the file presses the hold stops are drawn off without one */
  const held = hold ? `<p class="cap held-line rc-hold">${esc(hold)}</p>` : '';
  return { html: `<h2>${esc(r.co)}</h2><p class="rc-role">${esc(r.role)}</p>${place ? `<p class="cap">${esc(place)}</p>` : ''}${tags}${btns}${held}`, mini };
}

/* ---------- presses of the head ---------- */
P.on('rc-none', () => {});
P.on('rc-press', d => {
  const r = P.role(d.id);
  if (!r || !VERB[d.kind]) return;
  /* the box for his words is open on this same press: the words go with it, whichever of the two buttons he taps */
  if (my.words[r.id] === d.kind) { goWords(r.id); return; }
  /* the question takes the place of the buttons at the top, so the record goes there: on a phone the press can come from the short head of a scrolled record */
  if (d.kind === 'build' && asksFirst(r)) { my.ask[r.id] = { words: '' }; P.render(); toTop(); return; }
  pressRole(r, d.kind);
});
const yes = id => { if (P.store && typeof P.store.yes === 'function') P.store.yes(String(id)); };
P.on('rc-ask-yes', d => {
  const r = P.role(d.id), a = my.ask[d.id];
  if (!r || !a) return;
  my.ask[d.id] = null;
  if (a.pick) { yes(r.id); walkPick(r); return; }
  if (a.walk) { walkPress(r, 'build', true); return; }
  if (a.words) P.keep(wordsKey(r.id), '');
  pressRole(r, 'build', { yes: true, words: a.words, undo: a.words ? () => P.keep(wordsKey(r.id), a.words) : undefined });
}, { writes: true });
/* Leave it out: no press is made. In the walk over To build it is the answer for that role, so the next one shows. */
P.on('rc-ask-no', d => { const a = my.ask[d.id]; my.ask[d.id] = null; if (a && a.pick && my.walk) step(1); else P.render(); });
P.on('rc-send', d => { const r = P.role(d.id); if (r) P.press({ key: 'send:' + r.id, line: 'Send in Chrome: ' + r.co, agent: 'send', chrome: true }); });
P.on('rc-sent', d => { const r = P.role(d.id); if (r) pressRole(r, 'sent'); });
P.on('rc-prep', d => { const r = P.role(d.id); if (r) P.press({ key: 'prep:' + r.id, line: 'Prepare me for ' + r.co, agent: 'coach', words: P.kept('prep-words:' + r.id).trim() || undefined }); });
P.on('rc-debrief', d => { const r = P.role(d.id); if (r) P.press({ key: 'debrief:' + r.id, line: 'Debrief ' + r.co, agent: 'coach', words: P.kept('prep-words:' + r.id).trim() || undefined }); });
/* the chats of a role: each is P.chat, which says in a line why when this view cannot ask Claude */
P.on('rc-coach', d => P.chat('coach', d.id));
P.on('rc-ask', d => P.chat('role', d.id));
P.on('rc-why', d => P.chat('role', d.id, WHY_STOP));
P.on('rc-draft', d => P.chat('role', d.id, 'Draft my answer'));

/* with your words: one box for this one press, and the door that keeps the words for every run */
const wordsKey = id => 'rc-words-' + id;
P.on('rc-words', d => {
  my.words[d.id] = my.words[d.id] === d.kind ? '' : d.kind;
  P.render();
  if (my.words[d.id]) { toTop(); focusBox(wordsKey(d.id)); }
});
function goWords(id) {
  const r = P.role(id), kind = my.words[id], w = P.kept(wordsKey(id)).trim();
  if (!r || !VERB[kind]) return;
  my.words[id] = '';
  if (kind === 'build' && asksFirst(r)) { my.ask[r.id] = { words: w }; P.render(); toTop(); return; }
  P.keep(wordsKey(r.id), '');
  pressRole(r, kind, { words: w, undo: w ? () => P.keep(wordsKey(r.id), w) : undefined });
}
P.on('rc-words-go', d => goWords(d.id), { writes: true });

/* What happened and Add an interview: a panel in place, and a press that acts at once */
P.on('rc-what', d => { my.what[d.id] = my.what[d.id] === true ? false : true; P.render(); if (my.what[d.id]) toTop(); });
P.on('rc-pick', d => { my.pick[d.id] = d.key; P.render(); });
P.on('rc-what-save', d => {
  const r = P.role(d.id), choice = my.pick[d.id];
  if (!r || !choice) return;
  const box = 'rc-what-' + r.id, w = P.kept(box).trim();
  my.what[d.id] = false; my.pick[d.id] = '';
  logWhat(r.id, choice, w, w ? () => P.keep(box, w) : undefined);
  P.keep(box, '');
}, { writes: true });
P.on('rc-round', d => { my.what[d.id] = my.what[d.id] === 'round' ? false : 'round'; P.render(); if (my.what[d.id]) { toTop(); focusBox('rc-round-' + d.id); } });
P.on('rc-round-save', d => {
  const r = P.role(d.id), box = 'rc-round-' + d.id, w = P.kept(box).trim();
  if (!r || !w) return;   /* its Save is off until the box holds words, and says so beside it */
  my.what[d.id] = false;
  P.press({ key: 'round:' + r.id, line: 'Add an interview at ' + r.co, agent: 'presses', atOnce: true, moves: [{ id: r.id, to: 'interview' }], words: w, undo: () => P.keep(box, w) });
  P.keep(box, '');
});
/* one file: on a role before its build it builds at once. On a built role Change this opens one box for his words first. */
P.on('rc-one', d => { my.one[d.id] = !my.one[d.id]; my.edit[d.id] = ''; P.render(); if (my.one[d.id]) toTop(); });
const editKey = id => 'rc-edit-' + id;
P.on('rc-one-go', d => {
  const r = P.role(d.id), what = PART_KEY[d.part];
  if (!r || !what) return;
  my.one[d.id] = false;
  if (canChange(r)) { my.edit[d.id] = what; P.render(); toTop(); focusBox(editKey(d.id)); return; }
  pressPart(r, what);
});
P.on('rc-edit-go', d => {
  const r = P.role(d.id), what = my.edit[d.id], box = editKey(d.id), w = P.kept(box).trim();
  if (!r || !what) return;
  if (!w) { focusBox(box); return; }
  my.edit[d.id] = '';
  P.keep(box, '');
  pressPart(r, what, w, () => P.keep(box, w));
}, { writes: true });
P.on('rc-edit-close', d => { my.edit[d.id] = ''; P.render(); });
/* a file of the record: its text in place, a PDF in the page, and its PDF saved through the downloads of this view */
const fileAt = d => obj(arr(obj(P.rec(d.id)).files)[+d.i]);
const fileName = (r, f) => `${shortCo(r.co)} ${f.t || 'File'}`;
P.on('rc-file', d => { const k = d.id + ':' + d.i; my.files[k] = !my.files[k]; P.render(); });
P.on('rc-pdf', d => { const r = P.role(d.id), f = fileAt(d); if (r && f.download) P.file(f.download, { title: `${shortCo(r.co)}, ${f.t || 'File'}`, name: fileName(r, f) }); });
P.on('rc-download', d => { const r = P.role(d.id), f = fileAt(d); if (r && f.download) P.download(f.download, fileName(r, f)); });
/* Copy at a gap (ruling 28): the question first, with the focus on Copy anyway. Copy anyway copies the text as written, Not yet copies
   nothing, and both give the focus back to the Copy he tapped. The role's chat at the gap opens with the gap in its box. */
const inDrawer = (act, d) => Array.from(document.querySelectorAll(`#drawer [data-act="${act}"]`))
  .find(b => b.dataset.id === String(d.id) && b.dataset.i === String(d.i) && b.dataset.at === gapAt(d.at)) || null;
const backToCopy = d => { const b = inDrawer('rc-copy', d); if (b) b.focus({ preventScroll: true }); return b; };
P.on('rc-copy', d => {
  const f = fileAt(d);
  if (!f.text) return;
  if (!f.gap) { P.copy(String(f.text)); return; }
  my.gap[d.id] = { i: String(d.i), at: gapAt(d.at) };
  P.render();
  const yes = inDrawer('rc-gap-yes', d);
  if (yes) yes.focus({ preventScroll: true });
});
P.on('rc-gap-yes', d => {
  const f = fileAt(d);
  my.gap[d.id] = null;
  P.render();
  const b = backToCopy(d);
  P.copy(String(f.text || '')).then(ok => {
    if (!ok || !b || !b.isConnected) return;
    const was = b.textContent;
    b.textContent = 'Copied';
    setTimeout(() => { if (b.isConnected && b.textContent === 'Copied') b.textContent = was; }, 1600);
  });
});
P.on('rc-gap-no', d => { my.gap[d.id] = null; P.render(); backToCopy(d); });
P.on('rc-gap-chat', d => { const f = fileAt(d); if (f.gap) P.chat('role', d.id, gapFirst(f)); });
/* How this one goes out: the ways, and a pick writes send-mode at once */
P.on('rc-change', d => { my.change[d.id] = !my.change[d.id]; P.render(); });
P.on('rc-mode', d => {
  const r = P.role(d.id);
  if (!r || !d.mode) return;
  my.change[d.id] = false;
  P.press({ key: 'mode:' + r.id, line: `How ${r.co} goes out: ${d.label}`, agent: 'presses', atOnce: true, value: d.mode });
});
P.on('rc-post', d => { my.post[d.id] = true; P.render(); });

/* ---------- the panels that open in place, and what a press of them left ---------- */
function wordsPanel(r) {
  const kind = my.words[r.id];
  if (!VERB[kind]) return '';
  const say = `How Claude should ${kind} this one, in your words`;
  const label = kind === 'judge' ? 'Judge' : r.v == null ? 'Judge and build' : r.v === 'pass' ? 'Build anyway' : 'Build';
  return `<div class="panel"><label class="field"><span class="cap">${say}</span><textarea rows="3" data-keep="${esc(wordsKey(r.id))}" aria-label="${say}"></textarea></label>` +
    `<div class="btns">${ui.button(label, 'rc-words-go', 'main', { id: r.id })}${ui.teachLink(kind, wordsKey(r.id))}${ui.button('Close', 'rc-words', 'quiet', { id: r.id, kind })}</div></div>`;
}
/* Each Save stays off until it can write, with the line of what it still needs beside it (P.ui.save): on 12 Nov he typed his words,
   found Save off with no reason on the screen, and took it for a broken page. What happened needs an answer picked, and Add this
   interview needs his words in its box. */
const PICK_FIRST = 'Pick what happened above, then Save.', ROUND_FIRST = 'Write the interview in your words first.';
function whatPanel(r) {
  const id = r.id;
  if (my.what[id] === 'round') return `<div class="panel"><label class="field"><span class="cap">The interview, in your words. The day, who, and how.</span><textarea rows="2" data-keep="rc-round-${esc(id)}" aria-label="The interview, in your words"></textarea></label>` +
    `<div class="btns">${ui.save({ label: 'Add this interview', act: 'rc-round-save', kind: 'main', data: { id }, box: 'rc-round-' + id, empty: ROUND_FIRST, also: ui.button('Close', 'rc-round', 'quiet', { id }) })}</div></div>`;
  if (!my.what[id]) return '';
  return `<div class="panel"><h3>What happened</h3><div class="picks">${takesOf(r).map(t => `<button type="button" class="btn" aria-pressed="${my.pick[id] === t}" data-act="rc-pick" data-id="${esc(id)}" data-key="${esc(t)}">${esc(t)}</button>`).join('')}</div>` +
    `<label class="field"><span class="cap">Their words, or yours. Claude keeps them on the record.</span><textarea rows="2" data-keep="rc-what-${esc(id)}" aria-label="Their words, or yours"></textarea></label>` +
    `<div class="btns">${ui.save({ act: 'rc-what-save', kind: 'main', data: { id }, need: my.pick[id] ? '' : PICK_FIRST, also: ui.button('Close', 'rc-what', 'quiet', { id }) })}</div></div>`;
}
/* the files one press builds or changes: never Form answers, which no build writes on its own (store map row 4) */
function onePanel(r) {
  if (!my.one[r.id]) return '';
  const change = canChange(r);
  return `<div class="panel"><h3>${change ? 'Change one file' : 'Build only one file'}</h3><div class="btns">${PARTS.map(p => partButton(r, p[0], p[0], 'outline')).join('')}${ui.button('Close', 'rc-one', 'quiet', { id: r.id })}</div></div>`;
}
function editPanel(r) {
  const what = my.edit[r.id], p = PARTS.find(x => x[1] === what);
  if (!p) return '';
  const say = `What to change in the ${p[2]}, in your words`;
  return `<div class="panel"><label class="field"><span class="cap">${say}. Claude writes a new version and keeps the one on record.</span><textarea rows="3" data-keep="${esc(editKey(r.id))}" aria-label="${say}"></textarea></label>` +
    `<div class="btns">${ui.button('Change this', 'rc-edit-go', 'main', { id: r.id })}${ui.button('Close', 'rc-edit-close', 'quiet', { id: r.id })}</div></div>`;
}
function panelsOf(r) {
  const open = [wordsPanel(r), whatPanel(r), onePanel(r), editPanel(r)].filter(Boolean).join('');
  return open ? `<div class="rc-panels">${open}</div>` : '';
}
/* what he logged on this record, each with its tag and Undo, and his own words as he wrote them */
function loggedOf(r) {
  const id = r.id, out = [], w = P.pressed('what:' + id), cut = P.pressed('cancel:' + id), rd = P.pressed('round:' + id);
  const said = p => (p.words ? `<p class="said">${esc(p.words)}</p>` : '');
  /* I answered on a reply is said by the card What they wrote */
  const viaReply = !!w && choiceOf(w) === whatWord('ANSWERED') && !!replyOf(id) && !w.words;
  /* They cancelled or moved it: its words show once, under the round it marks on the card The interview */
  if (cut && my.what[id] !== true) out.push(card('What happened', `<p>${esc(choiceOf(cut))}.</p><div class="btns">${ui.pressTag('cancel:' + id)}</div>`, 'done'));
  if (w && my.what[id] !== true && !viaReply) out.push(card('What happened', `<p>${esc(choiceOf(w))}.</p>${said(w)}<div class="btns">${ui.pressTag('what:' + id)}</div>`, 'done'));
  if (rd && my.what[id] !== 'round') out.push(card('Add an interview', `${said(rd)}<div class="btns">${ui.pressTag('round:' + id)}</div>`, 'done'));
  /* each file he built or changed alone, with its own tag. How it runs is said once, under the buttons of the head. */
  const parts = PARTS.filter(p => P.pressed(partKey(id, p[1])));
  if (parts.length && !my.one[id]) {
    const lines = parts.map(p => { const k = partKey(id, p[1]), q = P.pressed(k); return `<div class="rc-part"><strong>${esc(p[0])}</strong>${said(q)}<div class="btns">${ui.pressTag(k)}</div></div>`; }).join('');
    out.push(card(canChange(r) ? 'Change one file' : 'Build only one file', lines, parts.some(p => obj(P.pressed(partKey(id, p[1]))).state === 'waiting') ? 'claude' : ''));
  }
  return out.join('');
}

/* ---------- the cards ---------- */
/* what Claude does with a flagged role: asks first, or tells him at the build. Nothing at Go ahead, and Never says why by the buttons. */
function flagLine(r) {
  const g = gambleMode(r);
  if (!r.flag || g === 'build' || g === 'skip') return '';
  return g === 'ask' ? `<p class="cap">${esc(r.flag)}. Claude asks you before a build.</p>` : `<p class="cap">${ui.tag(r.flag)} Claude tells you at the build.</p>`;
}
function verdictCard(r, rec, folded) {
  const j = obj(rec.judged);
  const line = j.line || (rec.gap && r.v ? 'Gap: ' + rec.gap : '') || r.why || '';
  if (!r.v && !line) return '';
  const fit = r.fitN ? `<p class="cap">Fit ${esc(r.fitN)} of 100</p>` : '';
  const flag = flagLine(r);
  const turn = rec.turn ? `<p class="cap">How the letter turns the gap: ${esc(rec.turn)}</p>` : '';
  /* the verdict is said once on a screen: by the head, or for a role Claude would pass by this card's own title. Folded, the card says it itself. */
  const said = folded && r.v ? `<div class="tags">${ui.verdict(r.v)}</div>` : '';
  const html = `${said}${line ? `<p>${esc(line)}</p>` : ''}${fit}${turn}${flag}${last(j.on ? `Judged ${P.day(j.on)}.` : '', 'judge')}`;
  return folded ? fold('Verdict', html, 'rc-v-' + r.id) : card(r.v === 'pass' ? 'Why Claude would pass' : 'Verdict', html);
}
/* o: { folded, whole }. In a record the first 14 lines and one quiet button for the rest. In the walk the whole posting, since reading it is the job there. */
function postingCard(r, rec, o) {
  o = obj(o);
  const p = obj(rec.posting), text = postingOf(rec).text, url = linkOf(p.url), host = siteOf(p.host);
  const link = url ? `<a class="btn quiet" href="${esc(url)}" target="_blank" rel="noopener">Open the posting${host ? ' on ' + esc(host) : ''}</a>` : '';
  let html, rest = '';
  if (!text) html = `<p class="empty">${esc(p.saved || 'No posting saved on this record.')}</p>`;
  else {
    /* a line of 68 letters wide holds more thin letters than that, so the count is taken on the generous side and a posting is never cut that would have fitted */
    const whole = !!o.whole || !!my.post[r.id] || linesOf(text, P.phone() ? 56 : 84) <= 14;
    html = `<div class="rc-post${whole ? '' : ' rc-post-cut'}">${esc(text)}</div>`;
    rest = whole ? '' : ui.button('Read the whole posting', 'rc-post', 'quiet', { id: r.id });
  }
  html += rest || link ? `<div class="btns">${rest}${link}</div>` : '';
  return o.folded ? fold('The posting', html, 'rc-p-' + r.id) : card('The posting', html);
}
/* How this one goes out: the way on record, or the one he picked, and the ways he can pick. A pick writes send-mode at once. */
function sendsCard(r, rec) {
  const how = obj(rec.how), st = stageOf(r);
  if (st === 'passed' || (!how.why && !how.mode && !r.send)) return '';
  const mode = modeOf(r, rec), link = !!linkOf(rec.apply_url), name = MODES.find(x => x[0] === mode) || MODES[4];
  const picked = !!P.pressed('mode:' + r.id);
  const picks = my.change[r.id] ? `<div class="picks">${MODES.slice(0, 4).filter(x => x[0] !== mode && (!/^chrome/.test(x[0]) || link)).map(x => ui.button(x[1], 'rc-mode', 'outline', { id: r.id, mode: x[0], label: x[1] })).join('')}</div>` : '';
  return card('How this one goes out', `<div class="swrow"><div><p><strong>${esc(name[1])}.</strong></p>${how.why && !picked ? `<p class="cap">${esc(how.why)}</p>` : ''}</div>` +
    `<span class="btns">${picked ? ui.pressTag('mode:' + r.id) : ''}${ui.quiet(my.change[r.id] ? 'Close' : 'Change it', 'rc-change', { id: r.id })}</span></div>${picks}`);
}
function foundCard(r, rec) { return rec.found ? card('Found', `<p>${esc(P.cap(words(rec.found)))}.</p>${last('', 'find')}`) : ''; }
function timelineCard(r, rec, folded) {
  const tl = arr(rec.timeline);
  if (!tl.length) return '';
  /* a line the tracker wrote with a semicolon in it reads with a comma. A company's own mail subject stays as they wrote it. */
  const plain = w => (/^(Receipt|Mail)\b/.test(w) ? w : w.replace(/\s*;\s+/g, ', '));
  const html = `<ol class="tl">${tl.map(t => `<li><span>${esc(t.d || '')}</span><span>${esc(plain(words(t.w || t.what || '')))}</span></li>`).join('')}</ol>`;
  return folded ? fold('Timeline', html, 'rc-t-' + r.id) : card('Timeline', html);
}
function checksCard(r, rec, folded) {
  const c = obj(obj(PD.checks)[r.id]), line = c.line || '';
  if (!line) return '';
  const html = `<p>${esc(line)}</p>${last('', 'build')}${arr(c.scores).length ? ui.fold('Scores', `<ul class="rc-ul">${arr(c.scores).map(s => `<li>${esc(s)}</li>`).join('')}</ul>`, { k: 'rc-s-' + r.id }) : ''}`;
  return folded ? fold('Checks', html, 'rc-c-' + r.id) : card('Checks', html);
}
/* ---------- Files: the CV, the letter and the messages as rows, the form answers as one fold, his private notes as one closed fold ---------- */
/* a message in his people notes comes with no text and no download: its entry is kept, as one row with nothing to press */
const shownFiles = rec => arr(rec.files).filter(f => f && (f.text || f.download || f.inNotes || f.gone || (f.priv && arr(f.lines).length)));
const MSG = /message|\bnotes?\b|e-?mail|\bDMs?\b|variant|opener|follow-up|\breply\b|InMail|script|conversation/i;
const OTHER = /^interview prep\b|\byours alone\b|^notes? for you\b/i;
/* what a file is, read from its title: cv, letter, msg (anything he sends to a person), form (an answer for a box of the form), other.
   His private notes and an entry of his people notes are known before any title is read, so a title with the word note never offers Copy. */
function kindOf(f) {
  if (f.priv) return 'priv';
  if (f.inNotes) return 'notes';
  const t = String(f.t || '');
  if (/^cv$/i.test(t)) return 'cv';
  if (/^(cover )?letter$/i.test(t)) return 'letter';
  if (/^form answer\s*:/i.test(t)) return 'form';
  if (OTHER.test(t)) return 'other';
  if (MSG.test(t)) return 'msg';
  return f.text ? 'form' : 'other';
}
/* a blank the files still hold: before the send the amber word To fill in, after it a grey fact. Sending a message is his choice.
   xs: [{ f, i }]. Before the send the line offers the role's chat with the gap in its box, where this view can ask Claude (ruling 28). */
function blanksOf(r, xs, st) {
  const blanks = Array.from(new Set(xs.filter(x => x.f.gap).map(x => x.f.gap)));
  return blanks.map(blank => {
    if (st !== 'send') return ui.tag('Holds ' + blank, 'quiet');
    const x = xs.find(y => y.f.gap === blank), find = linkOf(obj(xs.map(y => y.f).find(f => f.gap === blank && f.find)).find);
    return `${ui.stateWord('To fill in', 'you')}<span class="rc-gap-what">${esc(blank)}</span>${find ? `<a class="btn quiet" href="${esc(find)}" target="_blank" rel="noopener">Find the person</a>` : ''}` +
      (chats() ? ui.quiet('Fill it in the chat', 'rc-gap-chat', { id: r.id, i: x.i }) : '');
  }).map(h => `<span class="rc-gap">${h}</span>`).join('');
}
/* Copy on a text that still holds a gap such as [First name] names the gap and asks first (ruling 28, the old page's copyFile): one line,
   Copy anyway and Not yet. A text with no gap copies at once. my.gap[id] is the question open, one at a time: the file and where its
   Copy sits (at), since an answer has one Copy by the head's buttons and one on its message, and the question shows by the one he tapped. */
const gapAt = at => (at === 'head' ? 'head' : 'file');
const copyOf = (r, i, f, label, kind, at) => (f.gap ? ui.button(label || 'Copy', 'rc-copy', kind, { id: r.id, i, at: gapAt(at) }) : ui.copy(f.text, label ? { label } : undefined));
const gapAsk = (r, i, f, at) => {
  const open = my.gap[r.id];
  if (!f.gap || !open || open.i !== String(i) || open.at !== gapAt(at)) return '';
  const say = `This still has a gap: ${f.gap}.`, d = { id: r.id, i, at: gapAt(at) };
  return `<div class="rc-gap-ask" role="group" aria-label="${esc(say)}"><p>${esc(say)}</p><div class="btns">${ui.button('Copy anyway', 'rc-gap-yes', 'outline', d)}${ui.quiet('Not yet', 'rc-gap-no', d)}</div></div>`;
};
/* the chat's first line at a gap, naming the gap and the message: "Fill in [First name] in the letter, and give it back to me whole." */
const gapFirst = f => `Fill in ${f.gap} in the ${String(f.t || 'message').replace(/^[A-Z](?=[a-z]+\b)/, c => c.toLowerCase())}, and give it back to me whole.`;
/* Change this on a file of a built role: the press of change for that file, held off with the role (the guard of core.js) */
const KIND_PART = { cv: 'CV', letter: 'Letter', msg: 'Messages' };
/* a press of one file. On a role in live.hold it is off with no role on it, so the guard of core.js adds no second line of why. */
const partButton = (r, label, part, kind) => ui.button(label, 'rc-one-go', kind, obj(live().hold)[r.id] ? { part, disabled: true } : { id: r.id, part });
const changeOf = (r, kind) => (canChange(r) && KIND_PART[kind] ? partButton(r, 'Change this', KIND_PART[kind], 'quiet') : '');
/* one file as a row: its name, Open (its text in place, or its PDF in the page), Copy, Download and Change this */
function fileRow(r, x, st) {
  const f = x.f, k = r.id + ':' + x.i, open = !!my.files[k], d = { id: r.id, i: x.i };
  const acts = f.gone ? '' : [
    f.download ? ui.button('Open', 'rc-pdf', 'outline', d) : f.text ? ui.button(open ? 'Close' : 'Open', 'rc-file', 'outline', d) : '',
    f.download && f.text ? ui.quiet(open ? 'Hide the text' : 'Read the text', 'rc-file', d) : '',
    f.text && (f.copy || x.kind === 'letter') ? copyOf(r, x.i, f) : '',
    f.download && P.canDownload() ? ui.quiet('Download', 'rc-download', d) : '',
    changeOf(r, x.kind),
  ].join('');
  const body = open && f.text ? `<div class="rc-open"><div class="rc-post">${esc(f.text)}</div></div>` : '';
  return `<div class="file rc-file"><div><strong>${esc(f.t || 'File')}</strong>${f.s ? `<span class="cap">${esc(days(f.s))}</span>` : ''}</div><div class="btns">${acts}</div>${gapAsk(r, x.i, f)}${blanksOf(r, [x], st)}${body}</div>`;
}
/* the messages as one row. Opened, each message shows its name, its text and its own Copy. */
function messagesRow(r, msgs, st) {
  if (!msgs.length) return '';
  const open = !!my.files[r.id + ':msgs'], one = msgs.length === 1, names = msgs.map(x => x.f.t || 'Message');
  const sub = one ? days(msgs[0].f.s || '') : names.length > 3 ? `${names.slice(0, 3).join(', ')} and ${names.length - 3} more` : names.join(', ');
  const body = !open ? '' : `<div class="rc-open rc-msgs">${msgs.map(x => {
    const text = String(x.f.text || '');
    const name = one ? '' : `<strong>${esc(x.f.t || 'Message')}</strong>${x.f.s ? `<span class="cap">${esc(days(x.f.s))}</span>` : ''}`;
    return `<div class="rc-msg"><div class="rc-msg-top"><div>${name}</div><div class="btns">${text ? copyOf(r, x.i, x.f) : ''}</div></div>${gapAsk(r, x.i, x.f)}<div class="rc-post">${esc(text)}</div></div>`;
  }).join('')}</div>`;
  return `<div class="file rc-file"><div><strong>${esc(one ? names[0] : `Messages (${msgs.length})`)}</strong>${sub ? `<span class="cap">${esc(sub)}</span>` : ''}</div>` +
    `<div class="btns">${ui.button(open ? 'Close' : 'Open', 'rc-file', 'outline', { id: r.id, i: 'msgs' })}${changeOf(r, 'msg')}</div>${blanksOf(r, msgs, st)}${body}</div>`;
}
/* a message that lies in his people notes: its plain name with the line under it, and no Open, Copy, Download or Change this.
   No word of the file is in the data, so there is nothing to show or hand him. */
const notesRow = x => `<div class="file rc-file rc-notes"><div><strong>${esc(x.f.t || 'Your people notes')}</strong>${x.f.s ? `<span class="cap">${esc(x.f.s)}</span>` : ''}</div></div>`;
/* the form answers as one fold. A short answer is one line, the field and its value. A long one shows its first lines, and one quiet word opens the rest. */
function formFold(r, forms) {
  if (!forms.length) return '';
  const lines = forms.map(x => {
    const f = x.f, field = String(f.t || 'Answer').replace(/^form answer\s*:\s*/i, ''), text = String(f.text || '');
    if (text.length <= 90 && !/\n/.test(text)) return `<div class="rc-fa"><p class="rc-fa-line"><span class="rc-fa-k">${esc(/[?:.]$/.test(field) ? field : field + ':')}</span> ${esc(text)}</p><div class="btns">${copyOf(r, x.i, f)}</div>${gapAsk(r, x.i, f)}</div>`;
    const big = text.length > 240 || text.split('\n').length > 3, open = !!my.files[r.id + ':' + x.i];
    return `<div class="rc-fa rc-fa-long"><div class="rc-fa-main"><p class="rc-fa-line"><span class="rc-fa-k">${esc(field)}</span></p>${f.s ? `<p class="cap">${esc(P.cap(days(f.s)))}</p>` : ''}` +
      `<div class="rc-post${big && !open ? ' rc-clamp' : ''}">${esc(text)}</div></div>` +
      `<div class="btns">${copyOf(r, x.i, f)}${big ? ui.quiet(open ? 'Show less' : 'Read it all', 'rc-file', { id: r.id, i: x.i }) : ''}</div>${gapAsk(r, x.i, f)}</div>`;
  }).join('');
  return `<div class="rc-fold rc-fa-fold">${ui.fold(`Form answers (${forms.length})`, `<div class="rc-fas">${lines}</div>`, { k: 'rc-fa-' + r.id })}</div>`;
}
/* his private notes on the role: for his eyes, never sent, so no Copy. The fold stays closed until he opens it. They are his and
   Claude's free words about the role, so each line goes through the plain steps only (ruling 3 of the lead: dates, dashes, codes,
   paths, never the word pairs), the role's names kept whole. A line with no word left, as a rule line of dashes, is no line. */
const freeLine = (r, t) => (typeof P.reword === 'function' && typeof P.reword.plain === 'function' ? P.reword.plain(String(t == null ? '' : t), [r.co, r.role, r.place]) : String(t == null ? '' : t));
function privFold(r, privs) {
  if (!privs.length) return '';
  const html = privs.map(x => {
    const lines = arr(x.f.lines).map(l => freeLine(r, l)).filter(l => /[\p{L}\p{N}]/u.test(l));
    return `<div class="rc-priv"><strong>${esc(freeLine(r, x.f.t) || 'Note')}</strong>${lines.length ? `<ul class="rc-ul">${lines.map(l => `<li>${esc(l)}</li>`).join('')}</ul>` : ''}</div>`;
  }).join('');
  return `<div class="rc-fold rc-priv-fold">${ui.fold('Your private notes on this role', `${html}<p class="cap">For your eyes. It never goes out, so it has no Copy.</p>`, { k: 'rc-priv-' + r.id })}</div>`;
}
function filesCard(r, rec) {
  const files = shownFiles(rec), st = stageOf(r), note = rec.filesNote || '';
  if (!files.length) {
    if (!note || st === 'decide' || st === 'passed') return '';
    if (st !== r.stage) return '';   /* a press of this sitting moved the role, and the note was written for the list it left */
    return card('Files', last(note, 'build'));
  }
  const all = files.map((f, i) => ({ f, i: arr(rec.files).indexOf(f), kind: kindOf(f) })), pick = k => all.filter(x => x.kind === k);
  const rows = pick('cv').concat(pick('letter')).map(x => fileRow(r, x, st)).join('') + messagesRow(r, pick('msg'), st) + pick('notes').map(notesRow).join('') + pick('other').map(x => fileRow(r, x, st)).join('');
  return card('Files', `${rows ? `<div class="rc-files">${rows}</div>` : ''}${formFold(r, pick('form'))}${privFold(r, pick('priv'))}${last(note, 'build')}`);
}
/* the form he or Claude sends it through: only a link to apply. A role with none says so by its hold, and its posting keeps its own link. */
function formCard(r, rec) {
  const url = linkOf(rec.apply_url);
  if (!url) return '';
  const site = r.site || siteOf(obj(rec.posting).host) || '';
  const step = modeOf(r, rec) === 'chrome-step' ? `<p>${ui.stateWord('Your step', 'you')} Claude fills the form, and one step is yours.</p>` : '';
  return card('Open the form', `${step}<div class="btns"><a class="btn" href="${esc(url)}" target="_blank" rel="noopener">Open the form${site ? ' on ' + esc(site) : ''}</a></div>`, step ? 'you' : '');
}
function beforeCard(r, rec) {
  const lines = [];
  if (rec.gap && r.v != null) lines.push(`<li><strong>The honest read.</strong> ${esc(P.cap(rec.gap))}</li>`);
  shownFiles(rec).forEach(f => { if (f.gap) lines.push(`<li>${esc(f.t)} still holds ${esc(f.gap)}.</li>`); });
  if (!lines.length) return '';
  return card(/^chrome/.test(modeOf(r, rec)) ? 'Before Claude sends' : 'Before you send', `<ul class="rc-ul">${lines.join('')}</ul>`);
}
function sentCard(r, rec) {
  const s = obj(obj(rec.how).sent), tl = arr(rec.timeline).find(t => /^Sent\b/.test(String(t.w || ''))), mine = overlay(r.id).sentOn;
  const line = mine ? `Sent by you on ${P.day(mine)}.` : s.line || (tl ? tl.w : '');
  if (!line && !r.sent) return '';
  const receipt = mine ? '' : s.receipt || obj(rec.how).receipt || '', agent = !mine && r.send === 'claude' ? 'send' : '';
  return card('Sent', `<p>${esc(line || 'Sent ' + P.day(r.sent) + '.')}</p>${last(receipt, agent)}`);
}
function interviewCard(r) {
  const iv = room(r.id);
  if (!iv) return '';
  /* a round they cancelled or moved with no round after it: the off line with no day and the word Waiting, as the build draws it. A room
     the build read as off that has a round added since drops that line, which no longer holds. */
  const off = P.roomOff(r.id), gone = P.roomCancelled(r.id), w = off || gone ? {} : obj(iv.when), over = P.roomStep(w.day, iv.action) === 'debrief',
    line = off || (iv.off || gone ? '' : iv.line || '');
  const when = w.day ? `${P.cap(P.near(w.day))}, ${P.day(w.day)}.` : '';
  /* the rounds once there are two, or one they cancelled or moved, each mark with his words under the round it marks */
  const all = P.store.roundsOf(r.id), marked = all.some(x => x.mark);
  const mark = m => (m ? `<span class="cap iv-mark">${esc(P.store.cancelLine('mark', m.day))}</span>${m.said ? `<span class="said">${esc(m.said)}</span>` : ''}` : '');
  const rounds = all.length > 1 || marked ? `<ol class="tl">${all.map(x => `<li><span>${esc(P.day(x.day))}</span><span>${esc(x.said || '')}${mark(x.mark)}</span></li>`).join('')}</ol>` : '';
  /* the state the Interviews tab shows on this card, as the same edge and word: his until he pressed Prepare me or Debrief, then Claude's.
     With no day set the grey word says whose move it is. */
  const stateOf = key => { const s = obj(P.pressed(key)).state; return s === 'waiting' || s === 'running' ? 'claude' : s === 'done' || s === 'atonce' ? 'done' : s === 'failed' || s === 'refused' ? 'bad' : ''; };
  let state = '', word = '', tag = '';
  if (w.day && !over) { const ps = stateOf('prep:' + r.id); state = ps === 'claude' || ps === 'done' ? ps : 'you'; word = 'Coming up'; }
  else if (w.day && !P.pressed('debrief:' + r.id)) { state = 'you'; word = 'To debrief'; }
  else if (w.day) state = stateOf('debrief:' + r.id);
  else if (off && !iv.off) tag = ui.tag('Waiting', 'muted');
  else if (iv.tag) tag = ui.tag(iv.tag, 'muted');
  return card('The interview', `${tag ? `<div class="tags">${tag}</div>` : ''}${when ? `<p><strong>${esc(when)}</strong> ${esc(line)}</p>` : line ? `<p>${esc(line)}</p>` : ''}${last(iv.logged ? `Logged ${P.day(iv.logged)}.` : '', 'coach')}${rounds}` +
    `<div class="btns">${ui.go('Open on Interviews', 'interviews', 'open')}</div>`, state, word);
}
/* the mails on the role, as the mail read placed them: the day, what kind, the subject and who wrote */
function mailsCard(r, rec) {
  const ms = arr(rec.mails).length ? arr(rec.mails) : arr(obj(replyOf(r.id)).mails);
  if (!ms.length) return '';
  const line = m => [`${P.cap(String(m.kind || 'mail'))}${m.subject ? ': ' + m.subject : ''}`, m.from ? 'from ' + m.from : ''].filter(Boolean).join(', ');
  return card('Mails', `<ol class="tl">${ms.map(obj).map(m => `<li><span>${esc(P.day(String(m.day || m.date || '').slice(0, 10)))}</span><span>${esc(line(m))}</span></li>`).join('')}</ol>${last('', 'mail')}`);
}
/* What they wrote. While the answer is his it holds the state Waiting on you, and once he answered it says so with the day. */
function replyCard(r) {
  const rp = replyOf(r.id);
  if (!rp) return '';
  const done = !!P.pressed('answered:' + r.id), mine = r.on === 'you' && !done;
  let html = rp.wrote ? `<p>${esc(rp.wrote)}</p>` : '';
  if (arr(rp.note).length) html += `<ul class="rc-ul">${rp.note.map(n => `<li>${esc(n)}</li>`).join('')}</ul>`;
  const contact = rp.contact ? `Their contact: ${rp.contact}. You send the answer from your own mail. This page cannot send mail.` : '';
  /* the press that said so: Home's row and this record make the same one, so Undo here takes it back on both */
  if (done) html += `<p>${ui.pressTag(P.pressed('what:' + r.id) ? 'what:' + r.id : 'answered:' + r.id)}</p>`;
  return card('What they wrote', html + last(contact, 'mail'), done ? 'done' : mine ? 'you' : '', done ? 'You answered' : mine ? 'Waiting on you' : '');
}

function bodyOf(r, rec) {
  const now = stageOf(r), st = now === 'passed' ? r.stage : now;
  const out = [panelsOf(r), loggedOf(r)], F = { folded: true };
  if (st === 'decide') {
    if (r.v == null) out.push(postingCard(r, rec), sendsCard(r, rec), foundCard(r, rec));
    else out.push(verdictCard(r, rec), postingCard(r, rec));
  } else if (st === 'build') {
    out.push(verdictCard(r, rec), postingCard(r, rec), sendsCard(r, rec), filesCard(r, rec));
  } else if (st === 'send') {
    out.push(formCard(r, rec), beforeCard(r, rec), filesCard(r, rec), sendsCard(r, rec), verdictCard(r, rec, true), checksCard(r, rec, true), postingCard(r, rec, F), timelineCard(r, rec, true));
  } else if (st === 'sent') {
    out.push(sentCard(r, rec), filesCard(r, rec), mailsCard(r, rec), timelineCard(r, rec), verdictCard(r, rec, true), checksCard(r, rec, true), postingCard(r, rec, F));
  } else if (st === 'replied') {
    out.push(replyCard(r), mailsCard(r, rec), filesCard(r, rec), timelineCard(r, rec), verdictCard(r, rec, true), checksCard(r, rec, true), postingCard(r, rec, F));
  } else if (st === 'interview') {
    out.push(interviewCard(r), mailsCard(r, rec), filesCard(r, rec), timelineCard(r, rec), verdictCard(r, rec, true), checksCard(r, rec, true), postingCard(r, rec, F));
  } else {
    out.push(timelineCard(r, rec), mailsCard(r, rec), filesCard(r, rec), postingCard(r, rec), verdictCard(r, rec, true), checksCard(r, rec, true));
  }
  return out.filter(Boolean).join('');
}

/* A record whose file did not load says so, under its short row: the head is drawn from the row, which the page holds. A role of
   Set aside or Ended that came short waits for the rest of its row too (P.oldMore), since its head reads the verdict and the sender. */
function drawRole(id) {
  const r = P.role(id);
  if (!r) return { title: 'Not here', body: ui.empty('This role is not in the data.') };
  const rec = P.rec(id), rest = r.old ? P.oldMore() : true;
  if (rest !== true) return { title: r.co, body: rest === false ? ui.failed() : ui.empty('Loading the record.') };
  const h = headOf(r, rec);
  const failed = rec === null && (r.chunk != null || (typeof P.recFailed === 'function' && P.recFailed(id)));
  const body = rec === undefined ? ui.empty('Loading the record.') : failed ? ui.failed() : rec === null ? ui.empty('No record of this role is on this page.') : bodyOf(r, rec);
  return { title: r.co, head: h.html, body, mini: h.mini };
}
/* open: what opens with the record (what, round or build). pick, a label of What happened, comes picked where the role still takes it, so
   its Save is on at once and nothing is written until he presses it (a held cancel mail on Home). */
P.provide('openRole', (id, open, words, pick) => {
  id = String(id);
  if (open === 'what') { my.what[id] = true; const r = P.role(id); my.pick[id] = pick && r && takesOf(r).includes(String(pick)) ? String(pick) : ''; }
  if (open === 'round') my.what[id] = 'round';
  /* Build on a row of a gambling role his values ask about opens its record on Build it? (ruling 20) */
  if (open === 'build' && asksFirst(P.role(id))) my.ask[id] = { words: String(words || '') };
  /* a question Build asked and he left open goes with the record, so the buttons are there when he opens it again.
     Words he typed for that build are back in their open box. */
  P.drawer.open({ key: 'role-' + id, draw: () => drawRole(id), onClose: () => { const a = my.ask[id]; if (a && a.words) my.words[id] = 'build'; my.ask[id] = null; my.gap[id] = null; } });
});

/* ---------- a reply to answer: the record on What they wrote, and the role's chat with Draft my answer in its box ---------- */
/* I sent my answer: the press Home's reply row makes, so one state shows on both. It acts at once and takes the reply off Waiting on you. */
P.on('rc-answered', d => {
  const r = P.role(d.id);
  if (!r) return;
  if (P.chat.isOpen()) P.chat.close();
  P.press({ key: 'what:' + r.id, agent: 'presses', atOnce: true, line: `What happened at ${r.co}: ${whatWord('ANSWERED')}`, what: 'ANSWERED', covers: ['answered:' + r.id], note: `${shortCo(r.co)} marked as answered. It is off Waiting on you.` });
});
P.provide('openReply', id => {
  id = String(id);
  P.drawer.open({ key: 'reply-' + id, draw: () => drawRole(id) });
  const r = P.role(id);
  if (r && r.on === 'you' && !P.pressed('answered:' + id) && !answerOf(P.rec(id)) && chats()) P.chat('role', id, 'Draft my answer');
});

/* ---------- the walk: the list as filtered, one role at a time, in the record's drawer ----------
   my.walk: { list, filter, pool (the ids it opened on, so a role he passes keeps its place), whole (every id the list held then), mode ('groups' or 'one'), group, i, hist, all, keys, built }.
   To decide opens on its groups, each on one card. One by one walks one group and comes back to the cards. To build walks one by one and ends on one build. */
const GROUPS = { decide: [
  { key: 'notJudged', test: r => r.v == null, kind: 'judge', verb: 'Judge', what: 'not judged', say: 'One tap answers each role.' },
  { key: 'wouldPass', test: r => r.v === 'pass', kind: 'pass', verb: 'Pass', what: 'Claude would pass', say: 'Pass takes a role off your list, and Claude does not build it. Undo puts it back.' },
] };
const answered = (list, r) => (list === 'build' ? !!P.pressed('build:' + r.id) : !!(P.pressed('judge:' + r.id) || P.pressed('pass:' + r.id) || P.pressed('build:' + r.id)));
const answerKey = r => (P.pressed('pass:' + r.id) ? 'pass:' + r.id : P.pressed('judge:' + r.id) ? 'judge:' + r.id : 'build:' + r.id);
const groupOf = (w, key) => arr(GROUPS[w.list]).find(g => g.key === key) || null;
/* a batch key nobody holds yet, so a second batch never takes the place of the first */
const freeKey = base => { let k = base, n = 1; while (P.pressed(k)) k = base + ':' + (++n); return k; };
function poolOf(list, filter, ids) {
  let rows = (ids.length ? ids : P.ids(list)).map(P.role).filter(Boolean);
  if (filter) {
    const G = arr(GROUPS[list]).find(g => g.key === filter), set = obj(obj(PD.sets)[filter]);
    if (G) rows = rows.filter(G.test);
    else if (arr(set.ids).length) { const s = new Set(set.ids.map(String)); rows = rows.filter(r => s.has(String(r.id))); }
    else if (['clean', 'honest', 'stretch'].includes(filter)) rows = rows.filter(r => r.v === filter);
  }
  return rows.map(r => String(r.id));
}
const rowsOf = w => w.pool.map(P.role).filter(Boolean);
const oneOf = w => { const g = w.group ? groupOf(w, w.group) : null, rows = rowsOf(w); return g ? rows.filter(g.test) : rows; };
/* past the last role of a group of To decide the walk goes back to the cards, where the finished one says so */
function settle(w) { if (w.list !== 'build' && w.mode === 'one' && w.i >= oneOf(w).length) { w.mode = 'groups'; w.group = ''; w.i = 0; } }

function drawGroups(w, rows, title) {
  const gs = arr(GROUPS[w.list]).map(g => { const all = rows.filter(g.test); return { g, all, left: all.filter(r => !answered(w.list, r)) }; }).filter(x => x.all.length);
  let solid = false;
  const cards = gs.map(x => {
    const g = x.g, n = x.left.length, batch = w.keys[g.kind] || g.kind + ':walk';
    if (!n) {
      const tag = P.pressed(batch) ? `<div class="btns">${ui.pressTag(batch)}</div>${ui.howRun(batch)}` : '';
      /* answered: what is left of it waits for Claude, or it is done */
      const waits = x.all.some(r => ['judge', 'build'].some(k => obj(P.pressed(k + ':' + r.id)).state === 'waiting'));
      return `<div class="card rc-group ${ui.edge(waits ? 'claude' : 'done')}"><h3>${x.all.length} ${esc(g.what)}. All answered.</h3>${tag}<div class="btns">${ui.button('One by one', 'rc-walk-one', 'quiet', { g: g.key })}</div></div>`;
    }
    const kind = solid ? 'outline' : 'main';
    solid = true;
    const lines = (w.all[g.key] ? x.left : x.left.slice(0, 5)).map(r => `<li><span><strong>${esc(r.co)}</strong> ${esc(r.role)}</span>${r.why ? `<span class="cap">${esc(r.why)}</span>` : ''}</li>`).join('');
    const all = n > 5 && !w.all[g.key] ? `<div class="btns">${ui.button(`All ${n}`, 'rc-walk-list', 'quiet', { g: g.key })}</div>` : '';
    return `<div class="card rc-group ${ui.edge('you')}"><div class="rc-chead"><h3>${esc(P.plural(n, 'role'))} ${esc(g.what)}</h3>${ui.stateWord('Waiting on you', 'you')}</div>` +
      `<div class="btns">${ui.button(`${g.verb} all ${n}`, 'rc-walk-all', kind, { g: g.key })}${ui.button('One by one', 'rc-walk-one', 'outline', { g: g.key })}</div>` +
      `<p class="cap">${esc(g.say)}</p><ul class="rc-lines">${lines}</ul>${all}</div>`;
  }).join('');
  let end = '';
  if (gs.length && gs.every(x => !x.left.length)) {
    /* a walk opened on a part of the list speaks for the whole list once every role of it has an answer */
    const whole = arr(w.whole).map(P.role).filter(r => r && arr(GROUPS[w.list]).some(g => g.test(r)));
    const here = [].concat(...gs.map(x => x.all));
    const all = whole.length > here.length && whole.every(r => answered(w.list, r)) ? whole : here, total = all.length;
    const waits = k => all.filter(r => obj(P.pressed(k + ':' + r.id)).state === 'waiting').length;
    const j = waits('judge'), b = waits('build'), p = all.filter(r => P.pressed('pass:' + r.id)).length;
    const say = [total === 1 ? 'The one role has an answer.' : `All ${total} have an answer.`, j ? `${j} ${j === 1 ? 'waits' : 'wait'} for Claude to judge.` : '', b ? `${b} ${b === 1 ? 'waits' : 'wait'} for Claude to build.` : '', p ? `${p} ${p === 1 ? 'is' : 'are'} passed.` : ''].filter(Boolean).join(' ');
    const nb = P.n('build');
    end = `<div class="card rc-group"><h3>${esc(say)}</h3><div class="btns">${nb ? ui.go(`To build, ${P.plural(nb, 'role')}`, 'applications', 'build', 'main') : ''}${ui.button('Close', 'close-drawer', 'outline')}</div></div>`;
  }
  return { title, head: `<h2>${esc(title)}</h2>`, body: end + cards };
}

function drawOne(w, rows, title) {
  const pool = oneOf(w), n = pool.length, build = w.list === 'build', phone = P.phone(), max = P.ticks.max.build;
  /* To build ends on one build: after 12 picks, or after the last role */
  if (w.i >= n) {
    const picked = P.ticks.count('build'), sent = w.built ? P.pressed(w.built) : null, shown = sent ? w.builtN : picked;
    const say = shown >= max ? `${shown} picked. That is one build.` : `${shown} picked.`;
    const acts = sent ? `<div class="btns">${ui.pressTag(w.built)}</div>${ui.howRun(w.built)}<div class="btns">${ui.button('Close', 'close-drawer', 'outline')}</div>`
      : `<div class="btns">${ui.button(`Build these (${picked})`, 'rc-walk-build', 'main', { disabled: !picked })}${ui.button('Back', 'rc-walk-back', 'outline')}</div>`;
    return { title, head: `<h2>${esc(title)}</h2>`, body: `<div class="card rc-group"><h3>${esc(say)}</h3>${acts}</div>` };
  }
  const r = pool[w.i], rec = P.rec(r.id), state = answered(w.list, r), ticked = build && P.ticks.has('build', r.id);
  /* the limit of one build rides in the count itself, 0 of 12 picked, and its sentence stays with the tick bar of the list */
  const count = build ? `${w.i + 1} of ${n}. ${P.ticks.count('build')} of ${max} picked.` : `${w.i + 1} of ${n}`;
  const ans = (label, kind, hot, cls, off) => `<button type="button" class="btn${cls}" data-act="rc-walk-answer" data-kind="${kind}" data-hot="${hot}"${off ? ' disabled' : ''}>${esc(label)}</button>`;
  let two;
  if (my.ask[r.id]) two = `${ui.button('Build it too', 'rc-ask-yes', 'main', { id: r.id })}${ui.button('Leave it out', 'rc-ask-no', 'outline', { id: r.id })}`;
  else if (state) two = `<span class="btns rc-foot-state">${ui.pressTag(answerKey(r))}</span>`;
  else if (build && never(r)) two = ans('Next', 'skip', 1, ' main');   /* his values never build it: no pick, and the line of why */
  else if (build) two = (ticked ? `<button type="button" class="btn chosen" aria-pressed="true" data-act="rc-walk-answer" data-kind="pick" data-hot="1">Picked</button>` : ans('Pick', 'pick', 1, ' main', P.ticks.full('build'))) + ans('Next', 'skip', 2, '');
  else if (r.v == null) two = ans('Judge', 'judge', 1, ' main') + ans('Pass', 'pass', 2, '');
  else two = ans('Pass', 'pass', 1, ' main') + (never(r) ? '' : ans('Build anyway', 'build', 2, ''));
  const asking = my.ask[r.id] ? `<p><strong>This role is in ${esc(r.flag || 'Gambling')}. Build it?</strong></p>` : never(r) ? `<p class="cap rc-stops">${esc('Build stops here. ' + NEVER)}</p>` : '';
  /* Back, Next and Undo last are quiet words. In the bottom bar of a phone Back and Next stand at its two ends. */
  const back = foot => `<button type="button" class="btn quiet${foot ? ' rc-fq' : ''}" data-act="rc-walk-back"${w.i === 0 ? ' disabled' : ''}>Back</button>`;
  /* a laptop: the answers in the head, Back as a quiet word, and Next as a quiet word only where it leaves a role unanswered */
  const nav = `<span class="rc-nav">${back(false)}${build && !state ? '' : ui.quiet('Next', 'rc-walk-next')}${w.hist.length ? ui.quiet('Undo last', 'rc-walk-undo') : ''}</span>`;
  /* the way back to the group cards of To decide, where Judge all and Pass all are. It names what he goes back to. */
  const groups = build ? 0 : arr(GROUPS[w.list]).filter(G => rows.some(G.test)).length;
  const toGroups = !groups ? '' : ui.quiet(groups > 1 ? 'Back to both groups' : `Back to all ${n}`, 'rc-walk-groups');
  const post = postingOf(obj(rec)).posted;
  const place = r.place ? (post ? `${String(r.place).replace(/[.\s]+$/, '')}. Posted ${P.day(post)}.` : r.place) : '';
  /* The verdict is said once on a screen: Claude would pass by the title of the card under the head, any other by its mark here.
     Who sends is drawn only where a build is being picked, and only the exception, never Claude can send. */
  const whoWord = build ? P.sendWord(r) : '';
  /* A values flag is said once too: the card under the head names it with what Claude does about it, so the head draws it only while that card is not there. */
  const vCard = rec ? verdictCard(r, rec) : '';
  const tags = `${r.v === 'pass' ? '' : ui.verdict(r.v)}${whoWord && whoWord !== 'Claude can send' ? ui.sendTag(r) : ''}${r.flag && !(vCard && flagLine(r)) ? ui.tag(r.flag) : ''}`;
  const head = `<div class="rc-walk-top"><span class="rc-count num">${esc(count)}</span>${toGroups}</div><h2>${esc(r.co)}</h2><p class="rc-role">${esc(r.role)}</p>${place ? `<p class="cap">${esc(place)}</p>` : ''}` +
    (tags ? `<div class="tags">${tags}</div>` : '') +
    (phone ? '' : `${asking}<div class="btns rc-btns">${two}${nav}${state || my.ask[r.id] || never(r) ? '' : '<span class="mark">Keys 1 and 2 answer.</span>'}</div>`);
  const body = (rec === undefined ? ui.empty('Loading the record.') : rec === null ? ui.failed() : vCard + postingCard(r, rec, { whole: true }) + (build ? sendsCard(r, rec) : ''));
  /* a phone: the bottom bar holds Back as a quiet word, the two answers, and Next as a quiet word where the answers do not hold it */
  const foot = !phone ? '' : (asking ? `<div class="rc-foot-ask">${asking}</div>` : '') + back(true) + two + (build && !state ? '' : `<button type="button" class="btn quiet rc-fq" data-act="rc-walk-next">Next</button>`);
  /* the top line holds the quiet way back to the groups, so Close, which leaves the walk altogether, is a quiet word beside it: one weight on that line */
  return { title: count, head, body, foot, mini: toGroups, quietClose: !!toGroups };
}
function drawWalk() {
  const w = my.walk;
  if (!w) return { title: 'Go through', body: '' };
  const rows = rowsOf(w), title = w.list === 'build' ? 'Go through, To build' : 'Go through, To decide';
  if (!rows.length) return { title, head: `<h2>${esc(title)}</h2>`, body: ui.empty('Nothing here to go through.') };
  return w.mode === 'groups' ? drawGroups(w, rows, title) : drawOne(w, rows, title);
}
/* Back from the end of To build returns to the role he was on, since a full build jumps there from any role */
function step(n) {
  const w = my.walk;
  if (!w) return;
  const len = oneOf(w).length;
  if (n < 0 && w.i >= len && w.from != null) w.i = Math.min(w.from, len - 1);
  else w.i = Math.max(0, Math.min(w.i, len) + n);
  w.from = null;
  settle(w); P.render(); toTop();
}
/* on from a role of To build: the next role, or the end once the build is full */
function onward(w) { const len = oneOf(w).length; if (P.ticks.full('build')) { w.from = w.i; w.i = len; } else w.i += 1; }
/* one answer of the walk: the same press the list makes, with no note, then the next role by itself. yes: his yes to a role that asks first. */
function walkPress(r, kind, ok) {
  const w = my.walk;
  if (!w) return;
  pressRole(r, kind, { note: false, yes: ok });
  w.hist.push({ i: w.i, g: w.group, key: kind + ':' + r.id });
  w.i += 1; settle(w); P.render(); toTop();
}
/* one pick in the walk over To build: the tick the list shares, then the next role, or the end once the build is full */
function walkPick(r) {
  const w = my.walk;
  if (!w || P.ticks.full('build')) return;
  P.ticks.toggle('build', r.id);
  w.hist.push({ i: w.i, g: w.group, tick: r.id });
  onward(w);
  settle(w); P.render(); toTop();
}
P.on('rc-walk-one', d => { const w = my.walk; if (!w) return; w.mode = 'one'; w.group = d.g || ''; w.i = 0; w.hist = []; P.render(); toTop(); });
P.on('rc-walk-list', d => { const w = my.walk; if (!w) return; w.all[d.g] = true; P.render(); });
/* from one role back to the group cards, with every answer given so far kept */
P.on('rc-walk-groups', () => { const w = my.walk; if (!w || w.list === 'build') return; w.mode = 'groups'; w.group = ''; w.i = 0; w.hist = []; w.from = null; P.render(); toTop(); });
P.on('rc-walk-all', d => {
  const w = my.walk, g = w && groupOf(w, d.g);
  if (!g) return;
  const ids = rowsOf(w).filter(g.test).filter(r => !answered(w.list, r)).map(r => String(r.id));
  if (!ids.length) return;
  const key = freeKey(g.kind + ':walk');
  w.keys[g.kind] = key;
  if (g.kind === 'pass') P.press({ key, line: n => `${P.plural(n, 'role')} passed`, agent: 'judge', atOnce: true, covers: ids.map(id => 'pass:' + id), moves: ids.map(id => ({ id, to: 'passed' })) });
  else P.press({ key, line: n => `Judge ${P.plural(n, 'role')}`, agent: 'judge', covers: ids.map(id => 'judge:' + id) });
});
P.on('rc-walk-next', () => step(1));
P.on('rc-walk-back', () => step(-1));
P.on('rc-walk-answer', d => {
  const w = my.walk;
  if (!w || w.mode !== 'one') return;
  const pool = oneOf(w), r = pool[w.i];
  if (!r) return;
  if (d.kind === 'pick') {
    if (P.ticks.has('build', r.id)) { P.ticks.toggle('build', r.id); return; }   /* Picked, tapped again: the pick is taken back and the role stays */
    if (P.ticks.full('build') || never(r)) return;
    if (asksFirst(r)) { my.ask[r.id] = { walk: true, pick: true }; P.render(); toTop(); return; }   /* a pick is a build, so the sector's question comes first */
    walkPick(r);
    return;
  } else if (d.kind === 'skip') onward(w);
  else if (!VERB[d.kind] || (d.kind === 'build' && never(r))) return;
  else if (d.kind === 'build' && asksFirst(r)) { my.ask[r.id] = { walk: true }; P.render(); toTop(); return; }
  else { walkPress(r, d.kind); return; }
  settle(w); P.render(); toTop();
}, { writes: true });
P.on('rc-walk-undo', () => {
  const w = my.walk, h = w && w.hist.pop();
  if (!h) return;
  if (h.tick) { if (P.ticks.has('build', h.tick)) P.ticks.toggle('build', h.tick); } else P.undo(h.key);
  w.mode = 'one'; w.group = h.g || ''; w.i = h.i; w.from = null;
  P.render();
});
P.on('rc-walk-build', () => {
  const w = my.walk;
  if (!w) return;
  const ids = P.ticks.all('build').filter(id => P.role(id) && !P.pressed('build:' + id));
  if (!ids.length) return;
  w.built = freeKey('build:walk'); w.builtN = ids.length;
  P.press({ key: w.built, line: n => `Build ${P.plural(n, 'role')}`, agent: 'build', covers: ids.map(id => 'build:' + id), undo: () => P.ticks.set('build', ids) });
  P.ticks.clear('build');
});
/* start: 'one' opens To decide one by one at once, on the group the filter names, where a screen wants the role and not the cards */
P.provide('openWalk', (list, filter, ids, start) => {
  list = list === 'build' ? 'build' : 'decide';
  filter = filter || '';
  const one = list === 'build' || start === 'one';
  my.walk = { list, filter, pool: poolOf(list, filter, arr(ids).map(String)), whole: P.ids(list).map(String), mode: one ? 'one' : 'groups', group: one && arr(GROUPS[list]).some(g => g.key === filter) ? filter : '', i: 0, hist: [], all: {}, keys: {}, built: '', builtN: 0 };
  P.drawer.open({ key: 'walk-' + list + (filter ? '-' + filter : ''), draw: drawWalk, onClose: () => { my.walk = null; my.ask = {}; } });
});
})();
