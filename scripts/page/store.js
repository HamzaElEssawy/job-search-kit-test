/* store.js: every document the page writes, and the state a press shows at once. Ported from the old page (archive/control_page_t16/control_page.html).
   The page writes two collections and no other: changes/<kind>.<id>, one saved change, and actions/<id>, one press.
   P.press(action, args, ids)   one press: a document of exactly seven fields, id, action, args, saw, built, at and status 'queued'.
                                It is drawn at once and rolled back when the write fails. Returns the body, or null with a line.
   P.undo(docId)                the same document with status 'cancelled', which the runner leaves out with no line.
   P.save(kind, id, fields)     one saved change: kind, id, the fields of the kind, at and status 'waiting'. Returns the body or null.
   P.saveAfterNote(kind, id, fields, o)   the same save, held while its note shows: Undo in the note drops it, the note leaving
                                writes it, and a page that is left (pagehide) writes it at once.
   P.partWords(id, words, tag)  the words a save of a part sends: tagged lines kept, a new line of the tag in place of the old one.
   P.stageOf, P.statusOf, P.visible, P.sawOf   a role as his presses left it, before the next build.
   P.sendGoLine(), P.sendTodayLine(k)   the two lines under Send in Chrome: his go for each form, and how many of k run today.
   core.js keeps its own forms: P.press({ key, ... }), P.undo(key) and P.save({ key, ... }) are routed here when the first argument
   is a string. The package read (wave 3) feeds the presses and results it reads through P.store.feed and P.store.results. */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const LIVE = (window.LIVE && typeof window.LIVE === 'object') ? window.LIVE : {};
const PD = P.d || {};
const arr = v => Array.isArray(v) ? v : [];
const obj = v => (v && typeof v === 'object') ? v : {};
const two = n => String(n).padStart(2, '0');

/* ---------- the lines he reads when a write does not go through, in the words of config/page_words.toml ---------- */
const LINE = {
  fit: 'Not saved. That role does not fit this button.',
  press: 'Not saved. Reload the page and press again.',
  full: 'The page database is full, so this was not saved. Say it in a chat.',
  undo: 'Not undone. Reload the page and press again.',
  held: 'Not saved. Its build is waiting for Claude, so this waits until the build has run. Or undo the build first.',
  moved: 'Not saved. Its next step shows on the page your next chat builds.',
  long: 'Not saved. That is over 4,000 characters. Make it shorter.',
  notes: 'Not saved. Wait until Claude has read your notes.',
  gamble: 'Not saved. Your values say never to build a gambling role.',
  cancel: 'Not saved. That interview has no round to cancel now. Add an interview first when they give a new day.',
};
const SAVE_LINE = {
  switch: 'Not saved. Say the change in a chat, or reload the page and try again.',
  ruling: 'Not saved. Say it in a chat, or reload the page and try again.',
  profile: 'Not saved. Reload the page and try again, or say it in a chat.',
  part: 'Not saved. Reload the page and press again.',
  setup: 'Not saved. Reload the page and tick it again.',
  advice: 'Not saved. Reload the page and press Hide for good again.',
};

/* ---------- the connection: one database, writable only for the owner, and the changes read once before a write ---------- */
const KINDS = ['switch', 'ruling', 'setup', 'profile', 'part', 'advice'];
const REST = /^[A-Za-z0-9][A-Za-z0-9_.~:@+-]{0,199}$/;    /* control_page.py REST: the part of a change id after its kind */
const DOC_ID = /^a[0-9TZ-]{8,24}-[a-z0-9]{4}$/;            /* run_action.py DOC_ID */
/* live: connecting, on, off, readonly or stopped, as on the old page. offline and full: the last write failed for that reason, and the
   next write that goes through clears it. marksOk and resultsOk: the listeners of applied and of actions_done answer. */
const C = { db: null, writable: false, live: 'connecting', loaded: false, v: 0, offline: false, full: false, marksOk: true, resultsOk: true };
const docs = new Map(KINDS.map(k => [k, new Map()]));     /* kind -> id -> body: the database's, his own saves on top */
const server = new Map(KINDS.map(k => [k, new Map()]));   /* kind -> id -> body as the last read gave it, for a rollback */
const seen = new Map();                                    /* switch key -> the at values of the requests this page saw */
const mine = new Map();                                    /* press id -> body this page wrote, its last version */
const fed = new Map();                                     /* press id -> body read from the database (the package read) */
const results = new Map();                                 /* press id -> its result, from the build and from actions_done */
const lines = new Map();                                   /* a press key or kind.id -> the line that says it was not saved */
const marks = new Map();                                   /* mark id -> body, from applied: what a session did with a switch change */
const waitMarks = new Map();                               /* press id -> the words of its waiting mark in actions_done, such as Close the tracker in Excel. */
let last = '';
const bump = () => { C.v++; if (typeof P.render === 'function') P.render(); };
const canWrite = () => !!C.db && C.writable && C.live === 'on' && C.loaded;
/* Whether a button that writes may be pressed now (P.canAct): the page can write, and the last write was not lost for want of the
   database or of room in it. P.save and P.press still try when a screen calls them, so a write that goes through turns the buttons
   on again. */
const canAct = () => canWrite() && !C.offline && !C.full;
function setLine(key, text) { if (key) lines.set(key, text || ''); if (text) last = text; }
function seenAt(key, at) {
  if (typeof at !== 'string') return;
  const a = (seen.get(key) || []).filter(x => x !== at);
  a.push(at);
  seen.set(key, a.slice(-20));
}
const pause = ms => new Promise(r => setTimeout(r, ms));
async function once(fn) {
  try { return await fn(); }
  catch (e) { if (e && e.code === 'unavailable') { await pause(400 + Math.random() * 600); return fn(); } throw e; }
}
/* one write at a time per document */
const chains = new Map();
function write(collection, id, body) {
  const k = collection + '/' + id;
  const run = (chains.get(k) || Promise.resolve()).catch(() => {}).then(() => once(() => C.db.collection(collection).doc(id).set(body)));
  chains.set(k, run);
  return run;
}
function lock(e) {
  const code = e && e.code;
  if (code === 'invalid_argument' || code === 'permission_denied') { C.writable = false; C.live = 'readonly'; }
  else if (['not_granted', 'revoked', 'capability_disabled', 'capability_removed'].includes(code)) { C.writable = false; C.live = 'off'; }
  /* the database could not be reached after the one retry, or it is full: the buttons are off and the page line says why, until a
     write goes through (P.canAct, P.pageLine) */
  else if (code === 'unavailable') C.offline = true;
  else if (code === 'quota_exceeded') C.full = true;
}
const wrote = () => { if (C.offline || C.full) { C.offline = false; C.full = false; bump(); } };
const failLine = (e, text) => (e && e.code === 'quota_exceeded' ? LINE.full : text);
/* a line he reads at once, in the note at the bottom, and kept for the place that drew the button */
function say(key, text) { setLine(key, text); if (typeof P.note === 'function') P.note(text); }

/* ---------- the actions, from live.actions: the patterns, the kind and the from list of each ---------- */
const ACTIONS = new Map(arr(LIVE.actions).filter(a => a && a.id).map(a => [String(a.id), a]));
/* whether the runner refuses a row live.hold names for this action (refuse_held of config/actions.toml, which page_system
   writes on every action of live.actions). The page keeps no list of its own, so a change of that file never drifts here */
const refusesHeld = a => a.refuse_held === true;
/* what a queued or running build holds back on its rows: the runner would refuse the whole build once a row moved */
const BUILD_HOLDS = new Set(['radar-pass', 'pass-row', 'mark-sent', 'outcome', 'round-add', 'send-mode', 'build-part', 'change', 'send-chrome', 'build']);
const isRadar = id => /^R\d+$/.test(String(id));
const roleOf = id => obj(PD.roles)[String(id)] || null;
const BUILD_MAX = 12;   /* a build takes 12 roles at most (config/actions.toml, the pattern of rows) */
/* the roles he said yes to at the question a sector asks before a build (Build it?), for gambling_ok of the next build that holds them */
const yes = new Set();
function mintId() {
  const n = new Date();
  return `a${n.getUTCFullYear()}${two(n.getUTCMonth() + 1)}${two(n.getUTCDate())}T${two(n.getUTCHours())}${two(n.getUTCMinutes())}-${Math.random().toString(36).slice(2, 6).padEnd(4, '0')}`;
}
/* Arguments by the list's own patterns, full match, before anything is written. An action whose args name both row and radar_id
   takes exactly one of them, as run_action.py checks: an empty one counts as left out. notes and round may be left out
   (run_action.OPTIONAL): round names the round They cancelled or moved it marks, and no other answer of What happened has one. */
const PAIR = ['row', 'radar_id'];
const OPTIONAL = ['notes', 'round'];
function argsFit(a, args) {
  const want = a.args || {}, pair = PAIR.every(k => k in want);
  const keys = Object.keys(args).filter(k => !(pair && PAIR.includes(k) && args[k] === ''));
  if (!keys.every(k => k in want && typeof args[k] === 'string' && new RegExp(`^(?:${want[k]})$`).test(args[k]))) return false;
  if (!Object.keys(want).every(k => (pair && PAIR.includes(k)) || OPTIONAL.includes(k) || keys.includes(k))) return false;
  return !pair || keys.filter(k => PAIR.includes(k)).length === 1;
}
/* the rows a press names, as run_action.row_ids reads them */
function rowsOf(a, args) {
  if (!a.rows) return [];
  if (a.rows === 'rows') return String(args.rows || '').split(/\s+/).filter(Boolean);
  return [args.row, args.radar_id].filter(x => typeof x === 'string' && x);
}
/* A press is known by its action and its arguments without date and notes, plus the round at the head of its notes. */
const roundOf = notes => (/^Round of ([^.]{1,30})\./.exec(String(notes || '')) || [])[1] || '';
const actKey = (id, args) => { const { date, notes, ...rest } = obj(args); if (roundOf(notes)) rest.round = roundOf(notes); return `${id}|${JSON.stringify(rest, Object.keys(rest).sort())}`; };

/* ---------- every press the page knows, and the moves the ones that act at once show ---------- */
const FINAL = new Set(['done', 'failed', 'refused', 'cut']);
const builtText = () => String(LIVE.built || '');
/* a result this build does not carry yet: it ended after the page was built */
const fresh = r => !!r && (r.status === 'running' || String(r.finished || '') > builtText());
function allPresses() {
  const m = new Map(fed);
  for (const [k, v] of mine) if (v) m.set(k, v);
  return [...m.values()].filter(p => p && p.status !== 'cancelled');
}
const argsOf = p => obj(p.args || (mine.get(p.id) || fed.get(p.id) || {}).args);
/* What happened: the stage and tracker status each answer gives, as tracker.py OUTCOMES sets them. I answered and They cancelled or moved
   it keep the status, so neither is here and neither moves a role. tests/test_page_source.py holds this list to the tracker's. */
const CANCELLED = 'CANCELLED';   /* They cancelled or moved it: keeps the status and marks the round the page shows as next */
const OUT = { REPLIED: ['replied', 'REPLIED'], INTERVIEW: ['interview', 'INTERVIEW'], NEXT: ['interview', 'INTERVIEW'], OFFER: ['interview', 'OFFER'], REJECTED: ['rejected', 'REJECTED'], WITHDRAWN: ['closed', 'WITHDRAWN'], ENDED: ['closed', 'CLOSED'] };
const AT_ONCE = new Set(['radar-pass', 'pass-row', 'mark-sent', 'outcome', 'round-add', 'send-mode']);
/* a press whose state the page draws: open, running, or done after this build. A failed or refused one draws nothing */
function holds(p) {
  if (!AT_ONCE.has(p.action) || p.status === 'cancelled') return false;
  const r = results.get(p.id);
  if (!r) return p.status === 'queued';
  return r.status === 'running' || (r.status === 'done' && fresh(r));
}
const localOf = at => { const t = new Date(at); return isNaN(t) ? '' : `${t.getFullYear()}-${two(t.getMonth() + 1)}-${two(t.getDate())}`; };
let ovAt = -1, ovMap = new Map();
function OV() {
  if (ovAt === C.v) return ovMap;
  const m = new Map();
  for (const p of allPresses().filter(holds).sort((a, b) => String(a.at).localeCompare(String(b.at)))) {
    const a = argsOf(p), id = a.row || a.radar_id;
    if (!id) continue;
    const o = m.get(id) || { rounds: [] };
    if (p.action === 'radar-pass' || p.action === 'pass-row') o.passed = localOf(p.at);
    else if (p.action === 'mark-sent') { o.stage = 'sent'; o.status = 'SENT'; o.sentOn = a.date || localOf(p.at); }
    else if (p.action === 'outcome') {
      if (a.what === 'ANSWERED') o.answered = localOf(p.at);
      else if (OUT[a.what]) [o.stage, o.status] = OUT[a.what];
      /* They cancelled or moved it: the round the build showed as next is marked with his words (room.cancelAt, roundsOf), and cut
         counts the rounds added here before it, for a room whose build named no round (roundsOf) */
      if (a.what === CANCELLED) o.cancel = { on: localOf(p.at), words: String(a.words || ''), cut: o.rounds.length };
      o.what = { what: a.what, words: a.words || '', on: localOf(p.at) };
      /* tracker.py keeps the words of a next round or an invite as a round, so the room shows it now */
      if (a.words && (a.what === 'NEXT' || a.what === 'INTERVIEW')) o.rounds.push({ at: localOf(p.at), said: String(a.words), by: 'you', now: true });
    }
    else if (p.action === 'round-add') o.rounds.push({ at: localOf(p.at), said: String(a.words || ''), by: 'you', now: true });
    else if (p.action === 'send-mode') o.mode = a.mode;
    m.set(String(id), o);
  }
  ovMap = m; ovAt = C.v;
  return m;
}
const ov = id => OV().get(String(id)) || {};
P.stageOf = id => ov(id).stage || (roleOf(id) || {}).stage || '';
P.statusOf = id => ov(id).status || (roleOf(id) || {}).status || '';
P.visible = id => !!roleOf(id) && !ov(id).passed;
/* the saw map of a press: one entry for each role it names, '' for a Radar id, the status after the moves for a Pipeline row.
   ids is a list, or one id. */
P.sawOf = ids => {
  const out = {};
  for (const id of (Array.isArray(ids) ? ids : [ids])) if (id != null && id !== '') out[String(id)] = isRadar(id) ? '' : P.statusOf(id);
  return out;
};
/* a Radar row that I sent it or What happened moved just now is a Pipeline row once that runs, so its next press waits for the next build */
const radarMoved = id => isRadar(id) && !!(ov(id).sentOn || ov(id).what);
/* A room a press of this sitting gave a round whose words name a day (What happened with a next round or an invite, or Add an
   interview): only the build reads that day, by live.dateText (page_model.DATE_TEXT), so the room shows no step until the page the
   next chat builds, as the old page's dated() had it. Its presses stay, since he may prepare for the round he just added. */
let datedRe = null;
const DATED = () => {
  if (!datedRe) { try { datedRe = new RegExp(String(LIVE.dateText || '') || '$^'); } catch (e) { datedRe = /$^/; } }
  return datedRe;
};
const dated = id => P.stageOf(id) === 'interview' && arr(ov(id).rounds).some(x => DATED().test(String(x.said || '')));
const LATER = LINE.moved.replace(/^Not saved\. /, '');
/* ---------- a round they cancelled or moved (C2 of T27): They cancelled or moved it, the one answer that marks a round ---------- */
const roomOf = id => arr(obj(PD.interviews).open).find(x => x && String(x.id) === String(id)) || null;
/* The lines of a cancelled room, [cancelled] of config/page_words.toml as page_data gives it (PD.interviews.cancelled), with the day he
   said so. With no day on record the day leaves with the word on before it, as page_words.cancel_line does on the build. */
function cancelLine(key, iso) {
  const t = String(obj(obj(PD.interviews).cancelled)[key] || ''), d = iso ? P.day(iso) : '';
  return d ? t.split('{day}').join(d) : t.replace(/\s*(?:on )?\{day\}/g, '');
}
/* A room is off while no round of it is on once they cancelled or moved one: the build read it so (room.off, which page_data writes,
   so the page never works it out from the order of the rounds) and no round was added here since, or an answer of this sitting marked
   a round that the build said leaves none on (room.cancelKeeps is not true) and no round was added here, before it or after it. A
   room that left the interview stage here is none. */
function isOff(id) {
  if (P.stageOf(id) !== 'interview') return false;
  const o = ov(id), n = arr(o.rounds).length, room = obj(roomOf(id));
  if (o.cancel) return room.cancelKeeps !== true && !n;
  return !!room.off && !n;
}
/* The room waits for the page the next chat builds: an answer of this sitting marked a round and a round stays on, one the build said
   stays (room.cancelKeeps) or one added here before it or after it, or a round was added here to a room the build read as off. Only
   the build reads which round is next then, as it reads a round that names a day. */
function afterCancel(id) {
  if (P.stageOf(id) !== 'interview') return false;
  const o = ov(id), n = arr(o.rounds).length;
  return o.cancel ? !isOff(id) : !!obj(roomOf(id)).off && n > 0;
}
/* the lines of an off room: the build's own while nothing changed it here, else the same lines with the day he said so */
function offOf(id) {
  if (!isOff(id)) return null;
  const o = ov(id), room = obj(roomOf(id));
  if (!o.cancel) return { line: String(room.line || '') || cancelLine('line', ''), short: String(obj(roleOf(id)).sub || '') || cancelLine('short', '') };
  return { line: cancelLine('line', o.cancel.on), short: cancelLine('short', o.cancel.on) };
}
/* They cancelled or moved it fits where the build read that the tracker takes it (room.cancel, from tracker.outcome_problem with the
   row) and the room is not off, and no answer of this sitting said it already: the runner checks the row as the tracker holds it before
   this sitting's presses ran, so a second cancel here would be refused even with a round added between them. */
const cancelFits = id => { const room = roomOf(id); return !!room && room.cancel === true && !room.off && !ov(id).cancel; };
/* The rounds of a room as a card lists them, oldest first: the build's, then the ones added on this page, each with mark {day, said}
   where it is cancelled or moved. An answer of this sitting marks the round its press names, the one the build showed as next, at its
   place in the build's rounds (room.cancelAt). A build offers the answer only on a round it names (room.cancel), so the last round
   written before the answer, one added here before it else the build's last, is only for a build older than the place. */
function roundsOf(id) {
  const o = ov(id), room = obj(roomOf(id)), built = arr(room.rounds).map(obj);
  const all = built.map(x => ({ day: String(x.day || ''), said: String(x.said || ''), mark: x.cancelled ? { day: String(obj(x.cancelled).day || ''), said: String(obj(x.cancelled).said || '') } : null }))
    .concat(arr(o.rounds).map(x => ({ day: String(x.at || ''), said: String(x.said || ''), mark: null })));
  if (o.cancel) {
    const at = Number.isInteger(room.cancelAt) ? room.cancelAt : built.length + o.cancel.cut - 1;
    if (all[at]) all[at] = Object.assign({}, all[at], { mark: { day: o.cancel.on, said: o.cancel.words } });
  }
  return all;
}
/* the build that holds a row: queued, or running, with no end yet */
function buildOn(id) {
  return allPresses().some(p => p.action === 'build' && p.status === 'queued' && String(argsOf(p).rows || '').split(/\s+/).includes(String(id)) &&
    !FINAL.has((results.get(p.id) || {}).status));
}

/* Gambling follows his switch values.gambling one way on every screen (ruling 20 of the walk), and this is the one place that reads it.
   Every screen asks P.store: gambles, gamblingMode, asks, never and leftOut, and none keeps a copy.
   A gambling role: r.gambling while his switch said ask at the build, else its flag, the label of gambling in [flags] of
   config/page_words.toml, which page_data gives every role map_work.is_gambling names.
   His switch as a session reads it when the build runs: his change of it on this page that waits or was applied, since a session applies
   saves before it runs presses, else live.values, else ask, the careful one, as map_work.gambling_mode counts a switch that does not read.
   ask   (Ask me first) a pick and Build these leave the role out with the line of leftOut, and it is built from its own record after his
         yes at Build it?, which goes in gambling_ok (P.store.yes). run_action.check_rows refuses it with no yes, and one part of it before.
   flag  (Go ahead but tell me) and build (Go ahead): built like any role, nothing asked, gambling_ok empty.
   skip  (Never): run_action.check_rows refuses a build or one part, so a press of one is refused here, its button on a role is not drawn
         (fitsFrom), a pick leaves it out with the line, and a chat offers none.
   fits stays the role's own state, so a screen that lists roles to build asks leftOut for the ones his values hold back. */
const GAMBLING = 'Gambling';
const GAMBLING_MODES = ['ask', 'flag', 'build', 'skip'];
const gambles = r => !!r && (r.gambling === true || r.flag === GAMBLING);
function gamblingMode() {
  const r = reqState('values.gambling');
  if (r && (r.status === 'waiting' || r.status === 'applied') && GAMBLING_MODES.includes(r.value)) return r.value;
  const m = String(obj(obj(LIVE.values).gambling).mode || '');
  return GAMBLING_MODES.includes(m) ? m : 'ask';
}
const neverBuilt = (a, r) => (a.id === 'build' || a.id === 'build-part') && gambles(r) && gamblingMode() === 'skip';
const never = (action, id) => neverBuilt({ id: String(action) }, roleOf(id));
const neverLine = (a, rows) => (rows.some(id => neverBuilt(a, roleOf(id))) ? LINE.gamble : '');
/* a gambling role whose build asks Build it? on its record first */
const asksYes = id => gambles(roleOf(id)) && gamblingMode() === 'ask';
/* a role a pick and Build these leave out: a gambling role on never, or on ask with no yes of his on its record yet */
const heldBack = id => gambles(roleOf(id)) && (gamblingMode() === 'skip' || (gamblingMode() === 'ask' && !yes.has(String(id))));
/* the roles of a pick or a set a build takes, and the ones his values hold back, with the one line that counts them and says why:
   { free, held, line }. line is '' when none is held back. */
function leftOut(ids) {
  const all = arr(ids).map(String), held = all.filter(heldBack), n = held.length;
  const why = gamblingMode() === 'skip' ? 'your values say never to build a gambling role.' : 'a gambling role is built after your yes on its record.';
  return { free: all.filter(id => !held.includes(id)), held, line: n ? `${n} ${n === 1 ? 'role was' : 'roles were'} left out, since ${why}` : '' };
}
/* The answers of What happened a role takes now, in the order live.whatFits gives them for its status ('' for a Radar row), less the
   ones its own row does not take (whatOff, page_model.answers_off): a role closed before it went out takes neither They replied nor
   An interview invite, as tracker.outcome_problem says with the row. whatOff holds for the status the build saw, so a role a press
   moved since reads its new status alone. null when the build carries no table, so a screen falls back to its own list. */
function whatTakes(id) {
  if (!LIVE.whatFits || typeof LIVE.whatFits !== 'object') return null;
  const r = roleOf(id), status = isRadar(id) ? '' : P.statusOf(id);
  const off = r && !isRadar(id) && status === r.status ? arr(r.whatOff) : [];
  return arr(LIVE.whatFits[status]).filter(w => !off.includes(w));
}
/* Why this press does not fit these rows now, or '': a role that is gone or passed, a status outside the action's from list, an answer
   of What happened the role does not take (whatTakes), a row held until he answers the card, a row its build holds, and a Radar row
   moved just now. */
function whyNot(a, args, rows) {
  for (const id of rows) {
    const r = roleOf(id);
    if (!r || !P.visible(id)) return LINE.fit;
    if (radarMoved(id)) return LINE.moved;
    const status = isRadar(id) ? '' : P.statusOf(id);
    if (!isRadar(id) && Array.isArray(a.from) && !a.from.includes(status)) return LINE.fit;
    const takes = a.id === 'outcome' ? whatTakes(id) : null;
    if (takes && !takes.includes(args.what)) return LINE.fit;
    if (a.id === 'outcome' && args.what === CANCELLED && !isRadar(id) && !cancelFits(id)) return LINE.cancel;
    if (refusesHeld(a) && obj(LIVE.hold)[id]) return 'Not saved. ' + String(LIVE.hold[id]);
    if (BUILD_HOLDS.has(a.id) && buildOn(id)) return LINE.held;
  }
  return '';
}
/* whether a press of this action fits this role as the page stands now, for the page to offer its button or not */
function fits(action, id, more) {
  const a = ACTIONS.get(String(action));
  if (!a) return false;
  const args = Object.assign(id == null ? {} : { [isRadar(id) ? 'radar_id' : 'row']: String(id) }, obj(more));
  if (a.rows === 'rows' && id != null) { delete args.row; delete args.radar_id; args.rows = String(id); }
  return !whyNot(a, args, rowsOf(a, args));
}

/* ---------- P.press and P.undo ---------- */
/* o: { key, onFail(line) }. key names the press for its line. onFail runs when the write fails, after the rollback. */
function press(action, args, ids, o) {
  o = obj(o);
  const a = ACTIONS.get(String(action));
  args = Object.assign({}, obj(args));
  for (const k of Object.keys(args)) if (args[k] == null) delete args[k];
  if (args.notes === '') delete args.notes;   /* empty notes are left out (store map 2.1) */
  const key = o.key || actKey(action, args);
  if (!a || !argsFit(a, args)) { say(key, LINE.fit); return null; }
  const rows = rowsOf(a, args);
  if (ids != null && JSON.stringify(arr(ids).map(String).sort()) !== JSON.stringify(rows.slice().sort())) { say(key, LINE.fit); return null; }
  const why = whyNot(a, args, rows) || neverLine(a, rows);
  if (why) { say(key, why); return null; }
  if (!canWrite()) { say(key, LINE.press); return null; }
  const saw = P.sawOf(rows);
  const id = mintId();
  const body = { id, action: a.id, args, saw, built: builtText(), at: new Date().toISOString(), status: 'queued' };
  setLine(key, '');
  mine.set(id, body);
  if (a.id === 'build') for (const r of String(args.gambling_ok || '').split(/\s+/)) yes.delete(r);   /* a yes goes with the one build it was given for */
  bump();
  watchResults();
  write('actions', id, body).then(wrote, e => {
    if (mine.get(id) === body) mine.delete(id);
    lock(e);
    const t = failLine(e, LINE.press);
    say(key, t);
    bump();
    if (typeof o.onFail === 'function') { try { o.onFail(t); } catch (x) { console.error(x); } }
  });
  return body;
}
/* whether a press can be undone now: this page knows it, it is still queued, no session took it, and the page can write. The guard
   of undo and of core.js, so a screen's call still tries while the last write failed, as P.press and P.save do. The Undo a line
   offers (stateOf, P.work) reads offerUndo, which is off whenever the buttons that write are off (P.canAct), as workLines drew
   Take it back only when canAct() on the old page. */
const undoable = id => { const b = mine.get(id) || fed.get(id); return !!b && b.status === 'queued' && !results.has(id); };
const canUndo = id => undoable(id) && canWrite();
const offerUndo = id => undoable(id) && canAct();
function undo(id, o) {
  o = obj(o);
  id = String(id);
  const body = mine.get(id) || fed.get(id);
  if (!canUndo(id)) { say(o.key || id, LINE.undo); return false; }
  const back = Object.assign({}, body, { status: 'cancelled' });
  mine.set(id, back);
  bump();
  write('actions', id, back).then(wrote, e => {
    if (mine.get(id) === back) mine.set(id, body);
    lock(e);
    say(o.key || id, failLine(e, LINE.undo));
    bump();
    if (typeof o.onFail === 'function') { try { o.onFail(); } catch (x) { console.error(x); } }
  });
  return true;
}

/* ---------- P.save, the switch request, the part words, and a save held under its note ---------- */
/* the text form controls.py set reads: true or false, digits, the text itself, or a JSON array */
function fileText(s) {
  if (s.type === 'bool') return s.raw ? 'true' : 'false';
  if (s.type === 'int' || s.type === 'float') return String(s.raw);
  if (s.type === 'str') return String(s.raw);
  if (s.type === 'list') return JSON.stringify(arr(s.raw));
  return String(s.value);
}
const SWITCHES = new Map(arr(LIVE.switches).filter(s => s && s.key).map(s => [String(s.key), s]));
const waiting = r => !!r && r.status === 'waiting';
/* the applied part changes of the build, and the waiting state of a part */
const partChanges = arr(LIVE.partChanges);
function partWaiting(id) {
  const s = docs.get('part').get(id);
  return s && s.status === 'waiting' && !partChanges.some(c => c && c.id === id && c.at === s.at) ? s : null;
}
const PART_TAGS = ['Titles', 'Places', 'Note'];
const tagged = l => PART_TAGS.some(t => l.startsWith(`${t}: `));
/* What a part's save sends. A change still waiting keeps its words. A box with a tag, Titles or Places, saves one line that starts
   with it, and a new save of that box replaces only its own line. A save with no tag replaces the words with no tag and keeps the
   tagged lines. A Note adds one line and replaces none. Nothing is added to a change the build shows as applied. */
function partWords(id, words, tag) {
  words = String(words == null ? '' : words);
  tag = PART_TAGS.includes(tag) ? tag : '';
  const line = tag ? `${tag}: ${words.trim().replace(/\s*\n\s*/g, ' ')}` : words.trim();
  const st = partWaiting(String(id));
  if (!st) return line;
  const had = String(st.words || '').split('\n');
  const keep = (tag === 'Note' ? had : had.filter(l => (tag ? !l.startsWith(`${tag}: `) : tagged(l)))).join('\n').trim();
  return keep ? `${keep}\n${line}` : line;
}
/* The words of one box of a part in the change the database holds (ruling 15): the lines of its tag with the tag word stripped, or
   for a box with no tag (Teach it) the lines that hold none. '' when the change holds no line of this box, and null for a key that
   names no box of a part. */
function boxWords(key) {
  const plan = savesOf({ key, words: '.' });
  if (!plan || plan.kind !== 'part') return null;
  const tag = plan.fields.tag || '';
  return String(obj(docs.get('part').get(plan.id)).words || '').split('\n').filter(l => (tag ? l.startsWith(`${tag}: `) : !tagged(l)))
    .map(l => l.slice(tag ? tag.length + 2 : 0).trim()).filter(Boolean).join('\n');
}
const NOW = () => new Date().toISOString();
const localDay = () => localOf(NOW());
/* the fields of each kind, as control_page.py and its readers take them */
function fieldsOf(kind, id, f) {
  if (kind === 'ruling') return { choice: f.choice === 'words' ? 'words' : 'default', words: f.choice === 'words' ? String(f.words || '').slice(0, 4000) : '' };
  if (kind === 'profile') return { choice: String(f.choice || 'words'), words: String(f.words == null ? '' : f.words).slice(0, 4000) };
  if (kind === 'setup') return { done: f.done !== false, on: typeof f.on === 'string' && f.on ? f.on : localDay() };
  if (kind === 'advice') return { choice: 'aside' };
  if (kind === 'part') return { words: String(f.words == null ? '' : f.words) };
  return Object.assign({}, f);
}
/* o: { key, line, onFail(line) }. Returns the body written, or null with a line, or null and no line when nothing needs saving. */
function save(kind, id, fields, o) {
  o = obj(o);
  kind = String(kind); id = String(id == null ? '' : id);
  const key = o.key || `${kind}.${id}`;
  if (!KINDS.includes(kind) || !REST.test(id)) { say(key, SAVE_LINE[kind] || LINE.press); return null; }
  let f = obj(fields);
  if (kind === 'switch') {
    const s = SWITCHES.get(id);
    if (!s) { say(key, SAVE_LINE.switch); return null; }
    const text = String(f.value == null ? '' : f.value), now = docs.get('switch').get(id);
    /* a change back to the value the file holds, with nothing else waiting, changes nothing */
    if (text === fileText(s) && !(waiting(now) && now.value !== text)) { setLine(key, ''); return null; }
    f = { key: id, value: text, from: fileText(s), gen: Number.isInteger(s.gen) ? s.gen : 0, over: (seen.get(id) || []).slice() };
  } else if (kind === 'part') {
    const tag = PART_TAGS.includes(f.tag) ? f.tag : '';
    if (!String(f.words == null ? '' : f.words).trim()) { setLine(key, ''); return null; }   /* an empty box saves nothing */
    const text = partWords(id, f.words, tag);
    if (text.length > 4000) { say(key, tag === 'Note' ? LINE.notes : LINE.long); return null; }
    f = { words: text };
  } else f = fieldsOf(kind, id, f);
  if (!canWrite()) { say(key, o.line || SAVE_LINE[kind]); return null; }
  const body = Object.assign({ kind, id }, f, { at: NOW(), status: 'waiting' });
  if (kind === 'switch') seenAt(id, body.at);
  const m = docs.get(kind);
  setLine(key, '');
  m.set(id, body);
  bump();
  write('changes', `${kind}.${id}`, body).then(wrote, e => {
    /* what the database holds, never an earlier unsaved body. None reads as absent */
    if (m.get(id) === body) { const was = server.get(kind).get(id); if (was) m.set(id, was); else m.delete(id); }
    lock(e);
    const t = failLine(e, o.line || SAVE_LINE[kind]);
    say(key, t);
    bump();
    if (typeof o.onFail === 'function') { try { o.onFail(t); } catch (x) { console.error(x); } }
  });
  return body;
}
/* a save held while its note shows. Undo in the note drops it. The note leaving, by its time, by Escape or by the next note, writes it.
   A page that is left writes it at once. o: { note, sub } beside the options of save. */
let held = null;
function go(h) {
  if (h.done) return;
  h.done = true;
  if (held === h) held = null;
  save(h.kind, h.id, h.fields, h.o);
}
function saveAfterNote(kind, id, fields, o) {
  o = obj(o);
  if (held) go(held);
  const h = { kind, id, fields: Object.assign({}, obj(fields)), o, done: false };
  held = h;
  const drop = () => { if (h.done) return; h.done = true; if (held === h) held = null; if (typeof o.onUndo === 'function') o.onUndo(); };
  if (typeof P.note === 'function') P.note(o.note || P.keptSay + '.', { undo: drop, onLeave: () => go(h), sub: o.sub || '' });
  else go(h);
  return h;
}
addEventListener('pagehide', () => { if (held) go(held); });

/* ---------- the dispatch: a string first argument is this store, anything else is core.js's own form ---------- */
const corePress = P.press, coreUndo = P.undo, coreSave = P.save;
P.press = (action, args, ids, o) => (typeof action === 'string' ? press(action, args, ids, o) : corePress(action));
P.undo = (key, quiet) => (typeof key === 'string' && DOC_ID.test(key) && (mine.has(key) || fed.has(key)) ? undo(key, quiet) : coreUndo(key, quiet));
/* P.save(kind, id, fields) returns true when the save was written, false when it was not (its line says why, or nothing needed saving) */
P.save = (kind, id, fields, o) => (typeof kind === 'string' ? !!save(kind, id, fields, o) : coreSave(kind));
P.saveAfterNote = saveAfterNote;
P.partWords = partWords;

/* ---------- what core.js maps a press of its own form to: the documents a screen's press stands for ---------- */
/* run:<key>: the run action config/agents.toml gives the agent of that key (PD.agents.by), else an action of that id, else one of the two
   names the screens give a button that is not an agent's own (s-agents.js ACT_KEY) */
const RUN_ALIAS = { saved: 'scrape-saved', kit: 'make-kit' };
const PART_OF = { cv: 'cv', letter: 'letter', messages: 'outreach', message: 'outreach', outreach: 'outreach' };
/* The value of What happened that a label names, and the label of a value. Each label of config/page_words.toml [outcomes] names one
   value, so the label is read as itself and never by its place in a list: PD.takes of a stage is drawn from live.whatFits of one status
   (page_data.TAKES), and a role of the interview stage may hold OFFER. The two tables are read from those pairs alone, which hold every
   answer, so no label is typed here (tests/test_page_source.py holds every copy of the answers to the tracker's). */
const TAKES_OF = { sent: 'SENT', noresponse: 'NO RESPONSE', replied: 'REPLIED', interview: 'INTERVIEW', rejected: 'REJECTED' };
const LABEL_VALUE = new Map(), VALUE_LABEL = new Map();
for (const [stage, status] of Object.entries(TAKES_OF)) {
  const labels = arr(obj(PD.takes)[stage]), values = arr(obj(LIVE.whatFits)[status]);
  if (labels.length === values.length) labels.forEach((l, i) => { if (typeof values[i] === 'string' && l) { LABEL_VALUE.set(String(l), values[i]); VALUE_LABEL.set(values[i], String(l)); } });
}
const whatOf = label => LABEL_VALUE.get(String(label == null ? '' : label)) || '';
const whatWord = value => VALUE_LABEL.get(String(value == null ? '' : value)) || '';
/* the list a role joins on an answer, or '' for one that keeps the status (OUT) */
const moveOf = value => (OUT[String(value == null ? '' : value)] || [])[0] || '';
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const dm = day => (/^\d{4}-\d{2}-\d{2}$/.test(String(day || '')) ? `${+day.slice(8, 10)} ${MON[+day.slice(5, 7) - 1]}` : '');
/* The round a room's notes start with: Round of 6 Nov. Prepare me names the room's day while P.roomStep still prepares it, and none
   once the reader's clock says the round is gone. A Debrief names the day its step carries, as
   page_model.room writes it (Debrief 2 Nov, Debrief 30 Dec 2025): the label a screen gives, else the room's own next step when it is a
   Debrief, since page_data writes no day on a room whose round is gone. A Debrief with no day in its step names the room's day once that
   day has come, and no round before it. One rule for Home, Interviews and the record, so a round is one press wherever he presses it. */
const GONE = /^Debrief (\d{1,2} [A-Z][a-z]{2}(?: \d{4})?)$/;
function roundHead(id, kind, label) {
  const room = arr(obj(PD.interviews).open).find(x => x && String(x.id) === String(id)), day = obj(room && room.when).day, d = dm(day);
  /* a room whose round they cancelled or moved names no round: the build's day was that round's, so it is history, and the round that
     stays on or one added after it waits for the build */
  if (ov(id).cancel || obj(room).off) return '';
  if (kind === 'debrief') {
    const m = GONE.exec(String(label || (room && room.action === 'debrief' ? room.main : '')));
    if (m) return `Round of ${m[1]}. `;
    return d && String(day) <= localDay() ? `Round of ${d}. ` : '';
  }
  return d && P.roomStep(day, room.action, id) === 'prep' ? `Round of ${d}. ` : '';
}
const rowArg = id => (isRadar(id) ? { radar_id: String(id) } : { row: String(id) });
/* the round They cancelled or moved it marks: its place in the rounds cell, the round the build showed as next (room.cancelRound), so
   the tracker marks the round he saw. A room whose build named none sends no round, and the tracker marks the round the page reads
   as next on the day it runs (tracker.next_shown). */
const cancelArg = id => { const n = obj(roomOf(id)).cancelRound; return Number.isInteger(n) ? { round: String(n) } : {}; };
const split = k => { k = String(k); const i = k.indexOf(':'); return i < 0 ? [k, ''] : [k.slice(0, i), k.slice(i + 1)]; };
/* the part a press of Build only one file names, by its label or by the line Build only the <part> for */
const partOf = label => PART_OF[String(label || '').trim().split(/\s+/)[0].toLowerCase()] || '';
/* one key of a screen's press: { action, args } for the store, or null when it names nothing the store writes */
function one(key, spec) {
  const [kind, id] = split(key), words = spec.words ? String(spec.words) : '', notes = words.slice(0, 3000);
  const withNotes = x => (notes ? Object.assign(x, { notes }) : x);
  const line = typeof spec.line === 'string' ? spec.line : '';
  if (kind === 'judge') return { action: isRadar(id) ? 'judge' : 'judge-row', args: withNotes(rowArg(id)) };
  if (kind === 'pass') return { action: isRadar(id) ? 'radar-pass' : 'pass-row', args: rowArg(id) };
  if (kind === 'build') return { action: 'build', args: { rows: id }, rows: [id] };
  if (kind === 'sent') return { action: 'mark-sent', args: Object.assign(rowArg(id), { date: localDay() }) };
  if (kind === 'send') return { action: 'send-chrome', args: { row: id } };
  /* the room's round heads the notes, his words after it, and notes with nothing in them are left out */
  if (kind === 'prep' || kind === 'debrief') { const n = (roundHead(id, kind) + notes).trim().slice(0, 3000); return { action: kind, args: n ? { row: id, notes: n } : { row: id } }; }
  if (kind === 'round') return { action: 'round-add', args: { row: id, words: notes } };
  if (kind === 'answered') return { action: 'outcome', args: Object.assign(rowArg(id), { what: 'ANSWERED', words: '' }) };
  /* They cancelled or moved it has a key of its own, so a later answer of What happened in the same sitting never takes its place */
  if (kind === 'cancel') return { action: 'outcome', args: Object.assign(rowArg(id), { what: CANCELLED, words: notes }, cancelArg(id)) };
  if (kind === 'what') {
    const what = spec.what || whatOf(line.slice(line.lastIndexOf(': ') + 2));
    return what ? { action: 'outcome', args: Object.assign(rowArg(id), { what, words: notes }, what === CANCELLED ? cancelArg(id) : {}) } : null;
  }
  if (kind === 'mode') return { action: 'send-mode', args: Object.assign(rowArg(id), { mode: String(spec.value == null ? '' : spec.value) }) };
  if (kind === 'part') {
    const part = spec.part ? partOf(spec.part) : partOf((/Build only the (\S+)/.exec(line) || [])[1]);
    if (!part) return null;
    return P.statusOf(id) === 'BUILT' ? { action: 'change', args: withNotes({ row: id, what: part }) } : { action: 'build-part', args: withNotes(Object.assign(rowArg(id), { what: part })) };
  }
  if (kind === 'run') {
    const agent = obj(obj(obj(PD.agents).by)[id]).button;
    const action = (agent && ACTIONS.has(String(agent.act)) && String(agent.act)) || (ACTIONS.has(id) ? id : '') || RUN_ALIAS[id] || '';
    return action ? { action, args: {} } : null;
  }
  if (kind === 'improve') return id && id !== 'all' ? { action: 'improve', args: { improvement: id } } : null;
  if (kind === 'do') return { action: 'do-finding', args: { finding: id } };
  if (kind === 'task') { const t = arr(LIVE.tasks).find(x => x && String(x.id) === id); return { action: 'start-task', args: { task: id, brief: t ? String(t.brief || '') : '' } }; }
  if (kind === 'setup') { const s = arr(LIVE.setup).find(x => x && String(x.id) === id); return s && s.job ? { action: 'make-timer', args: { job: String(s.job) } } : null; }
  return null;
}
/* The documents a press of core.js's form stands for: [{ action, args, keys }], each with the keys of the screen it covers. null: a key
   the store does not know, so core.js draws it as before. spec.docs, when a screen gives it, is taken as it is.
   A pick of roles to build is one build: the first 12 of them that can still be built (BUILD_MAX in the old page), with gambling_ok
   the roles he said yes to (spec.gamblingOk, and his yes at the question Build it?). The keys of the roles that did not go are in the
   list's left, so core.js leaves them picked and says how many. */
function docsOf(spec) {
  spec = obj(spec);
  if (Array.isArray(spec.docs)) return spec.docs.map(d => ({ action: String(obj(d).action || ''), args: obj(obj(d).args), keys: arr(obj(d).keys).map(String) }));
  const key = String(spec.key || ''), base = split(key)[0];
  const keys = spec.covers ? arr(spec.covers).map(String).map(k => (k.includes(':') ? k : `${base}:${k}`)) : [key];
  const out = [], builds = [];
  out.left = [];
  for (const k of keys) {
    const d = one(k, spec);
    if (!d) return null;
    if (d.action === 'build') builds.push([k, d.rows[0]]); else out.push({ action: d.action, args: d.args, keys: [k] });
  }
  if (builds.length) {
    const can = builds.filter(b => fits('build', b[1]) && !never('build', b[1]));
    const go = (can.length ? can : builds).slice(0, BUILD_MAX);   /* none can: the first go, so the build is refused with its line */
    const rows = go.map(x => x[1]), ok = new Set(arr(spec.gamblingOk).map(String).concat(Array.from(yes)));
    const args = { rows: rows.join(' '), gambling_ok: rows.filter(r => ok.has(r)).join(' ') }, words = spec.words ? String(spec.words).slice(0, 3000) : '';
    if (words) args.notes = words;
    out.push({ action: 'build', args, keys: go.map(x => x[0]) });
    out.left = builds.filter(b => !go.includes(b)).map(b => b[0]);
    out.cant = can.length ? builds.filter(b => !can.includes(b)).map(b => b[0]) : [];   /* left since they cannot be built now, not for the cap */
  }
  return out;
}
/* Write every document of a plan, or none: each is checked first. Returns [{ id, keys }], or null after the line. */
function pressAll(plan, key, onFail) {
  for (const d of plan) {
    const a = ACTIONS.get(d.action);
    if (!a || !argsFit(a, d.args)) { say(key, LINE.fit); return null; }
    const rows = rowsOf(a, d.args), why = whyNot(a, d.args, rows) || neverLine(a, rows);
    if (why) { say(key, why); return null; }
  }
  if (!canWrite()) { say(key, LINE.press); return null; }
  const made = [];
  for (const d of plan) {
    const b = press(d.action, d.args, null, { key, onFail });
    if (!b) { for (const m of made) undo(m.id); return null; }
    made.push({ id: b.id, keys: d.keys });
  }
  return made;
}
/* The saved change a save of core.js's form stands for: { kind, id, fields } for P.save of this store, or null when its key names nothing
   the engine applies, so core.js draws it as before. The keys are the screens' own (s-agents.js, s-settings.js, s-profile.js, s-home.js,
   and core.js for a decision). A switch is named by the one switch its control holds (PD.settings.controls switches). */
const controlOf = key => arr(obj(PD.settings).controls).find(c => c && String(c.key) === String(key)) || null;
const oneSwitch = key => { const sw = arr(obj(controlOf(key)).switches).map(k => SWITCHES.get(String(k))).filter(Boolean); return sw.length === 1 ? sw[0] : null; };
function savesOf(spec) {
  spec = obj(spec);
  const [kind, id] = split(spec.key), value = spec.value == null ? '' : String(spec.value).trim(), words = String(spec.words == null ? '' : spec.words).trim();
  if (kind === 'answer') {
    /* A decision, as rule in the old page (922) and store map row 25: by the place of the button he pressed. The first answer is
       choice default, whatever the card's default says (his cards say a sentence there, never an answer). The other answer, and
       his own words even when they read as an answer, are choice words with that text. A card with no two answers takes its
       default's own text as the default. */
    const c = arr(LIVE.cards).find(x => x && String(x.id) === id), ch = arr(c && c.choices).map(String);
    if (!c || !(words || value)) return null;
    if (words) return { kind: 'ruling', id, fields: { choice: 'words', words } };
    if (ch.length === 2) return { kind: 'ruling', id, fields: value === ch[0] ? { choice: 'default' } : { choice: 'words', words: value } };
    return { kind: 'ruling', id, fields: value === ch[0] || value === String(c.default) ? { choice: 'default' } : { choice: 'words', words: value } };
  }
  if (kind === 'fact') return words ? { kind: 'profile', id, fields: { choice: 'words', words } } : null;
  if (kind === 'pres') return value === 'done' ? { kind: 'profile', id, fields: { choice: 'fixed', words: '' } } : null;
  if (kind === 'setup') return value === 'did' && arr(LIVE.setup).some(s => s && String(s.id) === id) ? { kind: 'setup', id, fields: { done: true } } : null;
  if (kind === 'note' && id === 'claude') return words ? { kind: 'part', id: 'checks', fields: { words, tag: 'Note' } } : null;
  if (kind === 'ctl' && (id === 'titles' || id === 'places')) return words ? { kind: 'part', id: 'find', fields: { words, tag: id === 'titles' ? 'Titles' : 'Places' } } : null;
  if (kind === 'teach') {   /* teach:<agent>:<part>. A box with no part names nothing (store map row 30) */
    const part = split(id)[1];
    return words && arr(LIVE.parts).some(p => p && String(p.id) === part) ? { kind: 'part', id: part, fields: { words } } : null;
  }
  if (kind === 'val') {   /* a sector: the label of a choice to the value the switch takes */
    const s = SWITCHES.get(id), ch = s && arr(s.choices).find(c => c && (c.label === value || c.value === value));
    return ch ? { kind: 'switch', id, fields: { value: String(ch.value) } } : null;
  }
  if (kind === 'sw') {   /* Pause all is sw:timers on Settings, and paused turns the switch of the control pause off */
    const timers = id === 'timers', s = oneSwitch(timers ? 'pause' : id), v = timers ? ({ paused: 'off', running: 'on' }[value] || '') : value;
    return s && s.type === 'bool' && (v === 'on' || v === 'off') ? { kind: 'switch', id: s.key, fields: { value: v === 'on' ? 'true' : 'false' } } : null;
  }
  if (kind === 'num') {
    const s = oneSwitch(id);
    return s && s.type === 'int' && /^\d{1,6}$/.test(value) ? { kind: 'switch', id: s.key, fields: { value: String(+value) } } : null;
  }
  return null;
}
/* Whether a key names a document of the store map at all, whatever the save holds: savesOf gives null both for a key that names
   nothing and for a save that holds nothing it can write (an empty box, a step or a value it does not know), and core.js says which. */
function savesKey(key) {
  const [kind, id] = split(key);
  if (kind === 'answer') return arr(LIVE.cards).some(x => x && String(x.id) === id);
  if (kind === 'fact' || kind === 'pres' || kind === 'setup') return !!id;
  if (kind === 'note') return id === 'claude';
  if (kind === 'ctl') return id === 'titles' || id === 'places';
  if (kind === 'teach') return arr(LIVE.parts).some(p => p && String(p.id) === split(id)[1]);
  if (kind === 'val') return SWITCHES.has(id);
  if (kind === 'sw') return !!oneSwitch(id === 'timers' ? 'pause' : id);
  if (kind === 'num') return !!oneSwitch(id);
  return false;
}
/* Whether a screen may draw the button of this kind of press on this role: the action takes the role's kind of row, its status is in
   the action's from list, an answer of What happened (label) is one the role takes (whatTakes), What happened itself (no label) only
   where the role takes an answer, and a part to build (label) is one the store can write, and no build of a gambling role his values
   never build. An action or a role the page does not know is drawn, since nothing here can judge it. Holds and builds
   that wait are not judged here (the package read). */
const KIND_ACTION = { judge: id => (isRadar(id) ? 'judge' : 'judge-row'), pass: id => (isRadar(id) ? 'radar-pass' : 'pass-row'), build: () => 'build',
  sent: () => 'mark-sent', send: () => 'send-chrome', prep: () => 'prep', debrief: () => 'debrief', what: () => 'outcome', cancel: () => 'outcome', round: () => 'round-add',
  part: id => (!isRadar(id) && P.statusOf(id) === 'BUILT' ? 'change' : 'build-part') };
function fitsFrom(kind, id, label) {
  const f = KIND_ACTION[kind], r = roleOf(id), a = f ? ACTIONS.get(f(id)) : null;
  if (kind === 'part' && label && !partOf(label)) return false;
  if (!a || !r) return true;
  if (isRadar(id) && a.rows !== 'rows' && !('radar_id' in obj(a.args))) return false;
  const status = isRadar(id) ? '' : P.statusOf(id);
  if (!isRadar(id) && Array.isArray(a.from) && !a.from.includes(status)) return false;
  if (neverBuilt(a, r)) return false;
  const takes = a.id === 'outcome' ? whatTakes(id) : null;
  if (takes && (label ? !takes.includes(whatOf(label)) : kind === 'what' && !takes.length)) return false;
  if (a.id === 'outcome' && !isRadar(id) && (kind === 'cancel' || whatOf(label) === CANCELLED) && !cancelFits(id)) return false;
  return true;
}
/* the moves of the presses that act at once, as { id: the list it is in now } for core.js: 'passed' or a stage */
function moves() {
  const out = new Map();
  for (const [id, o] of OV()) out.set(id, o.passed ? 'passed' : (o.stage || ''));
  return out;
}
/* P.counts() (read-4): how many roles each list holds after the presses that act at once, ported from liveCounts (old page 1021). The
   roles of PD.roles are counted by the list they are in now, a passed role in none. A press that failed, was refused or was undone
   moves nothing (holds). Keys: each stage, all, and the sections of Applications: waiting (sent), heard and moving (replied and
   interview), aside (scouted and stale) and ended (rejected, noresponse and closed). */
const SECTIONS = { waiting: ['sent'], heard: ['replied', 'interview'], moving: ['replied', 'interview'], aside: ['scouted', 'stale'], ended: ['rejected', 'noresponse', 'closed'] };
function counts() {
  const c = {}, mv = moves();
  let all = 0;
  for (const [id, r] of Object.entries(obj(PD.roles))) {
    const to = mv.get(String(id)) || obj(r).stage || '';
    if (to === 'passed' || !to) continue;
    c[to] = (c[to] || 0) + 1;
    all++;
  }
  for (const [k, stages] of Object.entries(SECTIONS)) c[k] = stages.reduce((n, s) => n + (c[s] || 0), 0);
  c.all = all;
  return c;
}
P.counts = counts;

/* ---------- P.reword (read-3): a line from the database in the new words, by the steps of scripts/page_words.py ----------
   The runner's lines reach the page from actions_done after the build, so the page puts them into the new words itself, with the pairs
   and the plain names of files that live.words carries. The same nine steps in the same order, run again until the text stops changing
   (four times at most): what is not text comes back as it came, a quote is kept (over lines but not over a blank line, 600 characters at
   most), a name in keep is kept, the pairs (whole words, the longest first, a capital that opens a sentence kept), one date form, no
   dash and no semicolon, a file as its plain name, a bare code out, and the tidy step. P.reword.plain(text, keep) leaves out the pairs:
   his and Claude's free words about a role (ruling 3 of the lead, 11 Nov).
   Python's \w, \b and \s read every script, so here they are the same classes with the u flag (py below). Its \d also reads digits of
   other scripts and here it reads 0 to 9 only. */
const WORDS = obj(LIVE.words);
const PAIRS = arr(WORDS.words).filter(p => Array.isArray(p) && typeof p[0] === 'string' && typeof p[1] === 'string' && p[0] && p[1]);
const NEW_WORD = new Map(PAIRS.map(p => [p[0], p[1]]));
const FILE_NAMES = new Map(arr(WORDS.files).filter(p => Array.isArray(p) && typeof p[0] === 'string' && typeof p[1] === 'string').map(p => [p[0], p[1]]));
const PY_S = '\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';   /* str.isspace() */
const PY_W = '\\p{L}\\p{N}_';                                                                                      /* str.isalnum() and _ */
const PY_B = `(?:(?<=[${PY_W}])(?![${PY_W}])|(?<![${PY_W}])(?=[${PY_W}]))`;
/* a pattern written as Python writes it, read the way Python reads it */
function py(src, flags) {
  let out = '', inClass = false;
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === '\\') {
      const n = src[++i];
      if (n === 'w') out += inClass ? PY_W : `[${PY_W}]`;
      else if (n === 's') out += inClass ? PY_S : `[${PY_S}]`;
      else if (n === 'b' && !inClass) out += PY_B;
      else out += '\\' + n;
      continue;
    }
    if (c === '[' && !inClass) inClass = true;
    else if (c === ']' && inClass) inClass = false;
    out += c;
  }
  return new RegExp(out, 'u' + (flags || ''));
}
const reEsc = s => String(s).replace(/[\\^$.*+?()[\]{}|/]/g, '\\$&');
const cpLen = s => [...s].length;
const pyOrder = (a, b) => (cpLen(b) - cpLen(a)) || (a < b ? -1 : a > b ? 1 : 0);
const pyStrip = s => s.replace(new RegExp(`^[${PY_S}]+|[${PY_S}]+$`, 'gu'), '');
const EXT = '(?:md|py|toml|json|js|mjs|html|tex|xlsx|txt|pdf)';
const QUOTE = /("(?:[^"\n]|\n(?![ \t]*\n)){0,600}"|“(?:[^”\n]|\n(?![ \t]*\n)){0,600}”)/u;
const PASSES = 4, HELD = '', HELD_END = '', NO_NAME = '\u0003';
const OLD_WORDS = PAIRS.map(p => p[0]).sort(pyOrder);
const SWAP = OLD_WORDS.length ? py(`(?<!\\w)(?:${OLD_WORDS.map(reEsc).join('|')})(?!\\w)`, 'g') : null;
const OPENS = py('(?:^\\s*|[.!?]\\s+|\\n\\s*)$');
const has = (m, k) => m.has(k);
function fileName(path) {
  path = pyStrip(String(path || '')).replace(/^`+|`+$/g, '');
  if (has(FILE_NAMES, path)) return FILE_NAMES.get(path);
  const folder = path.replace(/\/+$/, '');   /* a folder by its name with or without its last slash */
  if (path.endsWith('/') && has(FILE_NAMES, folder)) return FILE_NAMES.get(folder);
  if (path.startsWith('memory/') || path.includes('/memory/')) return "Claude's private notes";
  const last = path.slice(path.lastIndexOf('/') + 1);
  return has(FILE_NAMES, last) ? FILE_NAMES.get(last) : '';
}
function dayOf(iso, year) {
  const y = +iso.slice(0, 4), m = +iso.slice(5, 7), d = +iso.slice(8, 10);
  const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
  const most = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1];
  if (!(y >= 1 && m >= 1 && m <= 12 && d >= 1 && d <= most)) return null;
  return y === year ? `${d} ${MON[m - 1]}` : `${d} ${MON[m - 1]} ${y}`;
}
const TICK_FILE = py(`^((?:[\\w.~\\-]+/)*[\\w.\\-]+\\.${EXT})(?:\\s.*)?$`);
/* a folder in code marks: one that ends with a slash (archive/) or one under the home folder (~/notes), page_words.FOLDER */
const TICK_FOLDER = py('^(?:(?:~/|/)?(?:[\\w.\\-]+/)+|~/[\\w.\\-]+(?:/[\\w.\\-]+)*/?)$');
function tick(inner) {
  if (/^0[1-9]$/.test(inner)) return fileName(inner) || inner;
  const f = TICK_FILE.exec(inner);
  if (f || inner.startsWith('memory/')) return fileName(f ? f[1] : inner) || NO_NAME;
  if (TICK_FOLDER.test(inner)) return fileName(inner) || 'a folder';
  return inner;
}
function bare(name) {
  if (name.endsWith('.js') && /^\p{Lu}/u.test(name) && !fileName(name)) return name;   /* a product such as Node.js stays */
  return fileName(name) || NO_NAME;
}
const MONTHS = 'jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec';
/* steps 5 to 8, in the order of page_words._plain, each pattern as Python wrote it */
const PLAIN = [
  [py('\\b(\\d{4}-\\d{2}-\\d{2})T\\d{2}:\\d{2}[:\\d.]*Z?', 'g'), (y, m, a) => dayOf(a, y) || m],
  [py('\\b(\\d{4}-\\d{2}-\\d{2}) (\\d{2}:\\d{2})(?::\\d{2})?', 'g'), (y, m, a, b) => (dayOf(a, y) ? `${dayOf(a, y)} ${b}` : m)],
  [py('\\b\\d{4}-\\d{2}-\\d{2}\\b', 'g'), (y, m) => dayOf(m, y) || m],
  [py('\\b((?:19|20)\\d{2})-(0[1-9]|1[0-2])\\b(?![-\\d])', 'g'), (y, m, a, b) => `${MON[+b - 1]} ${a}`],
  [py(`\\b(\\d{1,2}) (${MONTHS})\\b`, 'g'), (y, m, a, b) => `${a} ${b.charAt(0).toUpperCase()}${b.slice(1)}`],
  [py('(?<=\\d)\\s*[\\u2014\\u2013]\\s*(?=\\d)', 'g'), () => ' to '],
  [py('\\s*[\\u2014\\u2013]\\s*', 'g'), () => ', '],
  [py('\\s+--\\s+', 'g'), () => ', '],
  [/--/g, () => ', '],
  [py(';\\s+(?=[A-Z])', 'g'), () => '. '],
  [py('\\s*;\\s*', 'g'), () => ', '],
  [py('`([^`\\n]+)`', 'g'), (y, m, a) => tick(a)],
  [py(`(?<![\\w/@.])~?/?(?:[\\w.~\\-]+/)+[\\w.\\-]+\\.${EXT}\\b`, 'g'), (y, m) => fileName(m) || NO_NAME],
  [py('\\b[\\w\\-]+\\.(?:md|py|toml|js|mjs|tex|xlsx)\\b', 'g'), (y, m) => bare(m)],
  [py('\\s*\\((?:eyes |on )?cards? e\\d{2}(?: and e\\d{2})?\\)', 'g'), () => ''],
  [py('\\(cards? e\\d{2}: ', 'g'), () => '('],
  [py(',\\s*cards? e\\d{2}(?: and e\\d{2})? asks?\\b', 'g'), () => ''],
  [py(',?\\s*(?:on |in |answered on )cards? e\\d{2}(?: and e\\d{2})?', 'g'), () => ''],
  [py(',\\s*cards? e\\d{2}(?: and e\\d{2})?', 'g'), () => ''],
  [py('\\b(?:eyes )?cards? e\\d{2}(?: and e\\d{2})?', 'g'), () => 'a decision of yours'],
  [py('\\be\\d{2}\\b', 'g'), () => ''],
  [py('\\s*\\((?:(?:Pipeline|row|tracker row) R?\\d+|(?:Radar|To decide) R\\d+)\\)', 'g'), () => ''],
  [py('\\b(?:(?:Pipeline|tracker row) R?\\d+|(?:Radar|To decide) R\\d+)\\b', 'g'), () => 'the tracker'],
  [py('\\s*\\((?:task|tasks) T\\d+(?: and T\\d+)?\\)', 'g'), () => ''],
  [py('\\b(?:task|tasks) T\\d+(?: and T\\d+)?', 'g'), () => 'a task'],
  [py('\\bT\\d{1,2}\\b', 'g'), () => ''],
  [py('\\s*\\((?:his call )?Y\\d\\)', 'g'), () => ''],
  [py('\\bR\\d{1,3}\\b', 'g'), () => ''],
  [py('\\bi\\d{2,3}\\b', 'g'), () => ''],
];
/* step 9, page_words._tidy. Python's $ also stands before a last newline, so it reads \n?$ here */
const TIDY = [
  [py(`\\s*\\([^()]*${NO_NAME}[^()]*\\)`, 'g'), ''],
  [py(`\\s*${NO_NAME} (?:task|line|lines) \\d+(?: to \\d+)?`, 'g'), ''],
  [py(`\\.\\s*${NO_NAME}\\s*(?=\\.|\\n?$)`, 'g'), ''],
  [new RegExp(NO_NAME, 'g'), 'a file'],
  [/[ \t]{2,}/g, ' '],
  [/ +([,)])/g, '$1'],
  [py(' +\\.(?=\\s|$)', 'g'), '.'],
  [py('(?<!\\.)\\.\\s*\\.(?!\\.)', 'g'), '.'],
  [py('\\(\\s*\\)', 'g'), ''],
  [py(',(?:\\s*,)+', 'g'), ','],
  [py('\\(\\s*,\\s*', 'g'), '('],
  [py(',\\s*\\.(?=\\s|$)', 'g'), '.'],
];
function plainSteps(p, year) {
  /* each f reads the groups of its own pattern and no more, so the offset and the text a replace adds after them go unread */
  for (const [re, f] of PLAIN) p = p.replace(re, (m, ...g) => f(year, m, ...g));
  return p;
}
const tidy = out => pyStrip(TIDY.reduce((s, [re, to]) => s.replace(re, to), out));
function swapped(m, off, src) {
  let out = NEW_WORD.get(m);
  if (/^\p{Lu}/u.test(m) && /^\p{Ll}/u.test(out) && OPENS.test(src.slice(0, off))) out = out.charAt(0).toUpperCase() + out.slice(1);
  return out;
}
const HELD_BACK = new RegExp(`${HELD}(\\d+)${HELD_END}`, 'g');
function onePass(text, pairs, hold, year) {
  const held = [];
  const aside = m => { held.push(m); return `${HELD}${held.length - 1}${HELD_END}`; };
  const parts = text.split(HELD).join('').split(HELD_END).join('').split(NO_NAME).join('').split(QUOTE);
  for (let i = 0; i < parts.length; i += 2) {
    let p = parts[i];
    if (hold) p = p.replace(hold, m => aside(m));
    if (pairs && SWAP) { const src = p; p = p.replace(SWAP, (m, off) => swapped(m, off, src)); }
    parts[i] = plainSteps(p, year);
  }
  for (let i = 1; i < parts.length; i += 2) { held.push(parts[i]); parts[i] = `${HELD}${held.length - 1}${HELD_END}`; }   /* a quote is set aside whole */
  return tidy(parts.join('')).replace(HELD_BACK, (m, n) => held[+n]);
}
function rewordSteps(text, keep, pairs) {
  if (typeof text !== 'string' || !text) return text;
  const list = typeof keep === 'string' ? [keep] : Array.isArray(keep) ? keep : [];
  const names = [...new Set(list.filter(k => k != null).map(String).filter(k => pyStrip(k)))].sort(pyOrder);
  const hold = names.length ? py(`(?<!\\w)(?:${names.map(reEsc).join('|')})(?!\\w)`, 'g') : null;
  const year = new Date().getFullYear();
  let out = text;
  for (let n = 0; n < PASSES; n++) {
    const again = onePass(out, pairs, hold, year);
    if (again === out) break;
    out = again;
  }
  return out;
}
const reword = (text, keep) => rewordSteps(text, keep, true);
reword.plain = (text, keep) => rewordSteps(text, keep, false);
P.reword = reword;

/* ---------- P.pressState (read-2): the state of a press and the true line under it ----------
   Ported from runsLine (old page 587), endOf (601), capLine (630), leadLine (644), waitLine (657) and stateFor (1106). A press that waits
   says who runs it and when: the timer at its hour, when the press timer is on and made, the action may run on a timer and it needs no
   Chrome, else the next chat. A Claude press past the day's cap waits a day. A press a session no longer reads dropped out. */
const plural = (n, one, many) => `${n} ${n === 1 ? one : (many || one + 's')}`;
const swRaw = key => (SWITCHES.get(key) || {}).raw;
const actionOf = p => ACTIONS.get(String(p.action)) || {};
const timerOk = p => !!actionOf(p).timer_ok && !actionOf(p).chrome;
/* the press timer runs only when its job is on (its switch and the switch of every timer) and its timer is made */
const pickupOn = () => arr(LIVE.jobs).some(j => j && j.job === 'pickup' && j.on === true && j.made === true);
const hm = t => `${two(t.getHours())}:${two(t.getMinutes())}`;
const runAt = t => (t.toDateString() === new Date().toDateString() ? hm(t) : `${hm(t)} tomorrow`);
/* the next run of the press timer, from the times of day it runs (live.timerAt), on the reader's clock */
function nextRun() {
  const n = new Date();
  for (let d = 0; d < 2; d++) for (const t of arr(LIVE.timerAt)) {
    if (!/^\d{2}:\d{2}$/.test(String(t))) continue;
    const x = new Date(n.getFullYear(), n.getMonth(), n.getDate() + d, +t.slice(0, 2), +t.slice(3));
    if (x > n) return x;
  }
  return null;
}
/* The time a session stops reading a press: BACK_DAYS after it, and for a press on no rows actions.stale_hours when that is sooner. */
function endOf(p) {
  const t = Date.parse(p.at);
  if (isNaN(t)) return null;
  const h = actionOf(p).rows ? 0 : Number(swRaw('actions.stale_hours')) || 0;
  return new Date(t + Math.min(BACK_DAYS * 864e5, h ? h * 3600e3 : Infinity));
}
const tooOld = p => { const e = endOf(p); return !!e && e < new Date(); };
const dropsFirst = p => { const t = nextRun(), e = endOf(p); return !!t && !!e && e < t; };
function droppedLine(p) {
  const h = actionOf(p).rows ? 0 : Number(swRaw('actions.stale_hours')) || 0;
  return h && h * 3600e3 < BACK_DAYS * 864e5 ? `It dropped out, since Claude reads a press like this for ${plural(h, 'hour')}. Press it again.`
    : `It dropped out, since Claude reads what you pressed for ${plural(BACK_DAYS, 'day')}. Press it again.`;
}
const openPresses = () => allPresses().filter(p => !results.has(p.id) && p.status === 'queued').sort((a, b) => String(a.at).localeCompare(String(b.at)));
const JUDGE_ROWS = 12;   /* Radar rows one judge run takes, run_action.JUDGE_ROWS */
/* The Claude lines a session makes of the open presses, in press order, as run_action.py plans them: a judge press joins the line that
   holds its row, else the first judge line with room, and any other Claude press is a line of its own. One too old to run makes none. */
function claudeLines(open) {
  const out = [], byRow = new Map();
  for (const x of open.filter(x => actionOf(x).kind === 'claude' && !tooOld(x))) {
    if (x.action !== 'judge') { out.push({ ids: [x.id] }); continue; }
    const rid = argsOf(x).radar_id;
    let l = byRow.get(rid) || out.find(l => l.rows && l.rows.size < JUDGE_ROWS);
    if (!l) { l = { ids: [], rows: new Set() }; out.push(l); }
    l.rows.add(rid); l.ids.push(x.id); byRow.set(rid, l);
  }
  return out;
}
/* the day's cap: how long a Claude press waits, from the runs used today (live.used, his day) and the lines ahead of it */
function capLine(p, open) {
  const cap = Number(swRaw('actions.daily_cap')) || 0;
  if (actionOf(p).kind !== 'claude' || cap <= 0) return '';
  const u = obj(LIVE.used), used = u.day === localDay() ? Number(u.claude) || 0 : 0;
  const idx = Math.max(0, claudeLines(open).findIndex(l => l.ids.includes(p.id))), days = Math.floor((used + idx) / cap);
  if (!days) return '';
  const said = used ? `${used} of today's ${plural(cap, 'Claude run')} ${used === 1 ? 'is' : 'are'} used${idx ? ` and ${idx} more ${idx === 1 ? 'is' : 'are'} ahead of it` : ''}`
    : `${plural(idx, 'Claude run')} ${idx === 1 ? 'is' : 'are'} ahead of it and ${cap} run a day`;
  return `${said}, so it waits ${days === 1 ? 'until tomorrow' : plural(days, 'day')}.`;
}
/* P.store.runsToday(k): how many of k new Claude presses can run today, { now, wait, cap }: the day's cap (actions.daily_cap) less the runs
   used today (live.used, his day) and the Claude lines the open presses make (claudeLines), as capLine reads them. cap 0: no cap. */
function runsToday(k) {
  k = Math.max(0, Number(k) || 0);
  const cap = Number(swRaw('actions.daily_cap')) || 0;
  if (cap <= 0) return { now: k, wait: 0, cap: 0 };
  const u = obj(LIVE.used), used = u.day === localDay() ? Number(u.claude) || 0 : 0;
  const now = Math.min(k, Math.max(0, cap - used - claudeLines(openPresses()).length));
  return { now, wait: k - now, cap };
}
const NEXT = 'when you start a new chat in your job search folder';
function runsLine(p, timerOnly) {
  const a = actionOf(p);
  if (a.id === 'scrape-saved') return `Claude runs it ${NEXT}, with Chrome open and signed in to LinkedIn.`;
  if (a.id === 'scrape-all') return `Claude runs it ${NEXT}, with Chrome open and signed in to LinkedIn and the boards you use.`;
  if (a.chrome) return `Claude runs it ${NEXT}, with Chrome open.`;
  if (timerOk(p) && pickupOn() && !dropsFirst(p)) {
    const t = nextRun();
    /* no hour the page knows (live.timerAt empty): the next run of the timer, as the old line said */
    return t ? `Claude runs it by ${runAt(t)}${timerOnly ? '' : `, or sooner ${NEXT}`}.` : `Claude runs it at the next timer run${timerOnly ? '' : `, or ${NEXT}`}.`;
  }
  return a.id === 'make-timer' ? 'Claude makes it when you start a new chat in the Claude app.' : `Claude runs it ${NEXT}.`;
}
/* When a press runs. One a timed run may take counts only the open Claude lines a timed run takes before it. When those leave it room,
   the timer runs it, and a chat opened before then counts every open Claude line ahead, so the line says what that chat does. */
function leadLine(p, open) {
  if (timerOk(p) && pickupOn() && !dropsFirst(p)) {
    const t = capLine(p, open.filter(x => timerOk(x) && !dropsFirst(x)));
    if (t) return t;
    const s = capLine(p, open);
    return s ? `${runsLine(p, true)} In a chat you start before then, ${s.charAt(0).toLowerCase()}${s.slice(1)}` : runsLine(p);
  }
  const c = capLine(p, open);
  return c ? `${c} ${runsLine(p)}` : runsLine(p);
}
const atText = t => `${hm(t)} on ${t.getDate()} ${MON[t.getMonth()]}`;
/* the press timer runs this press before it drops out: it may run it, it is made and on, and its next run comes first */
const timerRunsIt = p => timerOk(p) && pickupOn() && !dropsFirst(p);
function waitLine(p, open) {
  const end = endOf(p), held = waitMarks.get(p.id) ? reword(waitMarks.get(p.id)) + ' ' : '';
  const who = timerRunsIt(p) ? 'neither the press timer nor a chat runs' : 'no chat runs';
  return held + leadLine(p, open) + (end ? ` If ${who} it by ${atText(end)}, it drops out. Press it again then.` : '');
}
/* P.store.timerTakes(actions): the press timer runs a new press of each of these actions at its next run, since each may run on a
   timer with no Chrome and the press timer is made and on. The one rule of every line that says when a press runs (core.js P.howRun). */
const timerTakes = acts => pickupOn() && arr(acts).length > 0 && arr(acts).every(x => timerOk({ action: Object(x) === x ? x.action : x }));
/* P.store.timerShare(): how much of what waits the press timer runs: true for all of it, 'some', or false for none */
function timerShare() {
  const open = openPresses().filter(p => !tooOld(p)), n = open.filter(timerRunsIt).length;
  return !n ? false : n === open.length ? true : 'some';
}
/* every press the page knows, and the results the build carries of presses older than the days a session reads */
function pressesAndResults() {
  const m = new Map(allPresses().map(p => [p.id, p]));
  for (const [k, r] of results) if (!m.has(k) && r && r.action && r.status !== 'cancelled') m.set(k, r);
  return [...m.values()];
}
const newest = list => list.slice().sort((a, b) => String(b.at || '').localeCompare(String(a.at || '')))[0];
const rowsOfPress = p => String(argsOf(p).rows || '').split(/\s+/).filter(Boolean);
const buildPress = id => newest(pressesAndResults().filter(p => p.action === 'build' && rowsOfPress(p).includes(String(id))));
const RESULT = { done: 'Done', failed: 'Failed', refused: 'Refused', cut: 'Cut off', running: 'Running' };
const DEFAULT_SAID = { done: 'Done.', failed: 'It did not finish.', refused: 'Claude did not run it.', cut: 'Cut off. Press it again.' };
const sinceText = at => { const t = new Date(at); return isNaN(t) ? '' : (t.toDateString() === new Date().toDateString() ? hm(t) : `${hm(t)} on ${t.getDate()} ${MON[t.getMonth()]}`); };
const HELD_RUNS = 'Its build is running, so this waits until the build has run.';
const HELD_WAITS = 'Its build is waiting for Claude, so this waits until the build has run. Or undo the build first.';
/* Why a press of this action on this role waits for something else, or '': a row held until he answers its card (live.hold), a row its
   build holds, and a Radar row moved just now. */
function heldWhy(action, rows) {
  const a = ACTIONS.get(String(action)) || {};
  for (const id of rows) {
    if (refusesHeld(a) && obj(LIVE.hold)[id]) return String(LIVE.hold[id]);
    if (BUILD_HOLDS.has(a.id) && a.id !== 'build' && buildOn(id)) return (results.get((buildPress(id) || {}).id) || {}).status === 'running' ? HELD_RUNS : HELD_WAITS;
    if (radarMoved(id) && !AT_ONCE.has(a.id)) return LATER;
  }
  return '';
}
/* P.pressState(action, args): { state, id, tag, line, undo, over, again, bad }
   state: none, waiting, running, done, failed, refused, held or gone (a Make this timer press for a job that rides on the press timer now).
   id: the document. tag: the word of the state. line: the line under it.
   undo: Undo may be pressed. over: it waits past the day's cap. again: the button is on again, since what it pressed dropped out.
   atOnce: a waiting press that already shows its move on the page. bad: the line says the press was not saved. A build on one role is found among the builds that hold that role. */
function pressState(action, args) {
  action = String(action || ''); args = obj(args);
  const a = ACTIONS.get(action);
  const none = { state: 'none', id: '', tag: '', line: '', undo: false, over: false, again: false, bad: false };
  if (!a) return none;
  const key = actKey(action, args), fail = lines.get(key);
  if (fail) return Object.assign({}, none, { line: fail, bad: true });
  const rows = rowsOf(a, args);
  const held = heldWhy(action, rows);
  if (held) return Object.assign({}, none, { state: 'held', line: held });
  const last = action === 'build' && rows.length === 1 ? buildPress(rows[0]) : newest(pressesAndResults().filter(p => actKey(p.action, argsOf(p)) === key));
  return last ? stateOf(last) : none;
}
/* a job that rides on the press timer (live.jobs ride, T27 session 2) needs no timer of its own, so a Make this timer press for it that
   failed, was refused or dropped out reads No longer needed with the line why, never Press it again (his press of 12 Nov 14:09) */
const rides = job => arr(LIVE.jobs).some(j => j && String(j.job) === String(job) && j.ride === true);
/* Apply what you saved rides on the press timer (T27 session 2). It applies his saves at the press timer's next run while the apply job
   rides on it, the press timer is made, and Pause all, the press timer's switch and Apply what you saved are on in the file the page was
   built from. A save waiting for Claude changes no switch yet. A change to his facts or to a part still waits for his yes in a chat
   (control_page.py apply with --timer leaves them). Else every save waits for his next chat. */
const APPLY_SWITCHES = ['schedule.enabled', 'schedule.pickup.enabled', 'schedule.apply.enabled'];
const applyRuns = () => rides('apply') && arr(LIVE.jobs).some(j => j && j.job === 'pickup' && j.made === true) &&
  APPLY_SWITCHES.every(k => !SWITCHES.has(k) || swRaw(k) === true || String(swRaw(k)) === 'true');
const CHAT_WAITS = 'A change to your facts or to a part waits for your yes in a chat.';
const GONE_LINE = 'The press timer runs it now.';
const goneOf = (p, base) => (actionOf(p).id === 'make-timer' && rides(argsOf(p).job)
  ? Object.assign(base, { state: 'gone', tag: 'No longer needed', line: GONE_LINE, again: false, undo: false }) : null);
/* the state of one press the page knows, by its result: the tail of pressState, and each line of Claude's work (P.work) */
function stateOf(p, open) {
  const a = actionOf(p), none = { state: 'none', id: '', tag: '', line: '', undo: false, over: false, again: false, bad: false };
  const res = results.get(p.id), base = Object.assign({}, none, { id: p.id, undo: offerUndo(p.id) });
  if (((!res && p.status === 'queued' && tooOld(p)) || (res && fresh(res) && ['failed', 'refused', 'cut'].includes(res.status))) && goneOf(p, base)) return base;
  if (!res && p.status === 'queued') {
    if (tooOld(p)) return Object.assign(base, { state: 'refused', tag: 'Refused', line: droppedLine(p), again: true });
    open = open || openPresses();
    return Object.assign(base, { state: 'waiting', tag: 'Waiting for Claude', line: waitLine(p, open), over: !!capLine(p, open), chrome: !!a.chrome, atOnce: AT_ONCE.has(String(p.action)) });
  }
  if (res && res.status === 'running') return Object.assign(base, { state: 'running', tag: 'Running', line: `Running since ${sinceText(res.started || res.at)}.` });
  if (res && fresh(res) && RESULT[res.status]) {
    const said = reword(plainLine(res.summary)) || DEFAULT_SAID[res.status] || '';
    return Object.assign(base, { state: res.status === 'cut' ? 'failed' : res.status, tag: RESULT[res.status], line: said, again: res.status !== 'done', finished: String(res.finished || '') });
  }
  return none;
}
P.pressState = pressState;
/* P.store.held(action, args): the line of pressState when it says held, or '', with no read of the press list for a press that is not
   held. A press whose last write failed says that line, not held, as pressState does. */
function heldLineOf(action, args) {
  action = String(action || ''); args = obj(args);
  const a = ACTIONS.get(action);
  return !a || lines.get(actKey(action, args)) ? '' : heldWhy(action, rowsOf(a, args));
}

/* ---------- P.saveState (read-3): what became of a saved change, by the test of its kind (plan 2.2) ----------
   A document in changes stays waiting for good, so each kind is read against what the build carries or what applied holds: a mark in
   applied for a switch (reqState, old page 774), the card's at for a decision (pend 918), profileApplied for a profile item (pfState 873),
   partChanges for a part (partState 887), the card gone from live.setup or the tick in live.told for a setup step (checked and ticked
   787), and the card set aside in live.advice for an advice card. The engine's own note of a refused switch is never shown. */
const dayText = at => dm(String(at || '').slice(0, 10)) || dm(localOf(at));
const when = at => { const t = /^\d{4}-\d{2}-\d{2}T/.test(String(at || '')) ? dm(localOf(at)) : dayText(at); return t ? ` on ${t}` : ''; };
const stop = s => String(s || '').trim().replace(/([^.!?])\s*$/, '$1.');
/* Pause and Places say their state in their own words, as their controls do. Pause all's switch is schedule.enabled, true while the
   timers run, so true reads Off and false reads Paused, the same way round on Controls and under Every switch (T27 session 4). */
const OWN_WORDS = { 'schedule.enabled': { true: 'Off', false: 'Paused' }, 'find.board_location_filter': { true: 'Only my places', false: 'Everywhere' } };
const choicesOf = s => arr(s && s.choices).map(c => (Object(c) === c ? c : { value: c })).map(c => ({ value: String(c.value == null ? '' : c.value), label: String(c.label || c.value || '') })).filter(c => c.value);
const labelOf1 = (s, x) => (choicesOf(s).find(c => c.value === String(x)) || {}).label;
const listItems = t => { try { const v = JSON.parse(t); return Array.isArray(v) ? v : []; } catch (e) { return []; } };
/* a switch with no value yet reads Not set yet while the text is its file's, as Settings and screenValue of core.js draw it (K1) */
function shown(s, text) {
  if (!s) return String(text);
  if (s.unset && String(text) === fileText(s)) return P.notSet;
  if (s.type === 'bool') return (OWN_WORDS[s.key] || {})[text] || (text === 'true' ? 'On' : text === 'false' ? 'Off' : String(text));
  if (s.type === 'list') { const ls = listItems(text); return choicesOf(s).length && ls.every(x => labelOf1(s, x)) ? ls.map(x => labelOf1(s, x)).join(', ') || 'None' : plural(ls.length, 'item'); }
  return labelOf1(s, text) || String(text);
}
/* why a session refused a switch change, in plain words (refusedWhy, old page 804). Claude writes most notes in the words of his
   Settings tab (refusal_words of scripts/map_controls.py), so such a note shows as written. A note that names the switch's key or a
   file of the engine, or runs past 300 characters, says the stock line, since it names what he never sees (tidy lane of T27 session 5) */
function refusedWhy(note, key) {
  const n = String(note || '').trim();
  if (/newer flip/i.test(n)) return 'A newer change of this switch replaced it.';
  if (/changed after you asked|built before its last change/i.test(n)) return 'The switch changed after you asked, so this change did not run. Change it again to still get it.';
  if (n && n.length <= 300 && !n.includes(String(key || '\u0000')) && !/\b(config|scripts|logs)\/|\.(toml|json|py)\b/.test(n)) return stop(n.charAt(0).toUpperCase() + n.slice(1));
  return 'That value could not run, so the switch stays as it was.';
}
/* a choice on a profile item with no words of his: what he said, in a sentence (personal_page.CHOICES) */
const PROFILE_SAID = new Map([['fixed', 'You said it is done.'], ['true', 'You said it is true.'], ['false', 'You said it is false.'], ['keep', 'You said to keep it as it is.']]);
const SAVED = P.keptSay;   /* Saved, waiting for Claude: core.js holds the one text (ruling 14) */
/* a ticked setup step: the press timer reads his ticks with his saves while Apply what you saved runs on it (applyRuns, G2) */
const nextChat = () => (applyRuns() ? `Claude checks it at the press timer's next run, or ${NEXT}.` : `Claude checks it ${NEXT}.`);
/* the switch request with its session mark folded in */
function reqState(key) {
  const r = docs.get('switch').get(key);
  if (!r) return null;
  const m = marks.get(markId(key, r.at));
  return m ? Object.assign({}, r, { status: m.status, applied_on: m.applied_on, note: m.note }) : r;
}
/* a change back to the value the file still holds: nothing for a session to change */
const back = (s, r) => !!s && waiting(r) && r.value === r.from && r.value === fileText(s);
const toldOf = id => obj(obj(obj(LIVE.told).setup)[id]);
const checked = (id, t) => !!(t && t.done === true && arr(toldOf(id).ats).includes(t.at));
const cardOf = id => arr(LIVE.cards).find(c => c && String(c.id) === String(id)) || null;
/* what he said to a decision, as saidRuling of the old page (920): his words, else the first answer, which choice default stands for */
const saidRuling = (c, r) => (r.choice === 'words' && String(r.words || '').trim() ? String(r.words)
  : arr(obj(c).choices).length === 2 ? String(c.choices[0]) : obj(c).default ? `The default: ${c.default}` : 'The default');
/* P.saveState(kind, id, box): { state, tag, line, bad, at }
   state: none, waiting, applied, unchanged, refused, or told (a setup step Claude checked and found not done). tag: the word of the state.
   line: the line under it, in the new words. bad: the line says the save did not go through. at: the at of the save.
   box: for a part, the words of one box (boxWords). The line then holds those words only, never the other boxes' lines or the session's
   note on the whole change (ruling 15): You said: <its words> while it waits, Applied on <day>: <its words> once applied. */
function saveState(kind, id, box) {
  kind = String(kind || ''); id = String(id == null ? '' : id);
  const none = { state: 'none', tag: '', line: '', bad: false, at: '' };
  if (!KINDS.includes(kind)) return none;
  const fail = lines.get(`${kind}.${id}`);
  if (fail) return Object.assign({}, none, { line: fail, bad: true });
  const s = docs.get(kind).get(id), at = s ? String(s.at || '') : '';
  const out = (state, tag, line) => ({ state, tag, line: String(line || '').trim(), bad: false, at });
  if (kind === 'switch') {
    const sw = SWITCHES.get(id), r = reqState(id);
    if (!r) return none;
    const v = typeof r.value === 'string' ? r.value : '';
    if (back(sw, r)) return out('unchanged', 'Unchanged', `Back to ${shown(sw, v)}${when(r.at)}. If Claude already applied the first change, the next chat puts it back.`);
    if (r.status === 'waiting') return out('waiting', SAVED, `You asked for ${shown(sw, v)}${when(r.at)}.`);
    /* the day first (ruling 16): Applied on 11 Nov: Go ahead but tell me. */
    if (r.status === 'applied') return out('applied', 'Applied', `Applied${when(r.applied_on)}: ${shown(sw, v)}.${sw && v !== fileText(sw) ? ' It has changed since.' : ''}`);
    if (r.status === 'unchanged') return out('unchanged', 'Unchanged', `It already was ${shown(sw, v)}${when(r.applied_on)}.`);
    if (r.status === 'refused') return out('refused', 'Refused', refusedWhy(r.note, id));
    return none;
  }
  if (!s) {
    /* an advice card set aside before this page, or a part changed before it: what the build carries, with no save of this page */
    if (kind === 'advice' && arr(obj(LIVE.advice).aside).map(String).includes(id)) return out('applied', 'Hidden for good', 'It does not come back.');
    return none;
  }
  if (kind === 'ruling') {
    const c = cardOf(id);
    if (c && String(c.at || '') === at) return out('applied', 'Applied', `You said: ${stop(saidRuling(c, s))}`);
    return waiting(s) ? out('waiting', SAVED, `You said: ${stop(saidRuling(c, s))}`) : none;
  }
  if (kind === 'profile') {
    const a = obj(LIVE.profileApplied)[id];
    if (a && arr(a.ats).concat([a.at]).includes(at)) return out('applied', 'Applied', `Applied${when(a.applied_on || a.on)}.`);
    if (waiting(s)) return out('waiting', SAVED, String(s.words || '').trim() && s.choice !== 'fixed' ? `You said: ${stop(s.words)}` : PROFILE_SAID.get(String(s.choice)) || '');
    return a ? out('applied', 'Applied', `Applied${when(a.applied_on || a.on)}.`) : none;
  }
  if (kind === 'part') {
    const hit = partChanges.find(c => c && c.id === id && c.at === at), one = typeof box === 'string', w = one ? box.trim() : '';
    if (hit) return out('applied', 'Applied', one ? `Applied${when(hit.on || hit.applied_on)}${w ? ': ' + stop(w) : '.'}` : `Applied${when(hit.on || hit.applied_on)}. ${reword(plainLine(hit.note))}`);
    return waiting(s) ? out('waiting', SAVED, one ? (w ? `You said: ${stop(w)}` : '') : `You said: ${stop(s.words)}`) : none;
  }
  if (kind === 'setup') {
    if (s.done !== true) return none;
    const open = arr(LIVE.setup).some(c => c && String(c.id) === id);
    if (!open) return out('applied', 'Done', '');
    if (checked(id, s)) {
      const t = toldOf(id), note = reword(plainLine(t.note));
      return out('told', 'Not done yet', `Claude checked${when(t.on)} and it is not done yet.${note ? ' ' + stop(note) : ''} Tick it again once it is done.`);
    }
    return out('waiting', SAVED, nextChat());
  }
  if (kind === 'advice') {
    if (arr(obj(LIVE.advice).aside).map(String).includes(id)) return out('applied', 'Hidden for good', 'It does not come back.');
    return waiting(s) ? out('waiting', SAVED, `Hidden now. Claude sets it aside ${NEXT}, and it does not come back.`) : none;
  }
  return none;
}
P.saveState = saveState;

/* ---------- the two lines under Send in Chrome (store map row 7), one text for Applications and the record ---------- */
const ASK_GO = 'Claude asks your go for each role before its form goes in.';
const PRESS_GO = 'The press is your go, so Claude sends each form without asking.';
/* P.sendGoLine(): his answer on the card of sending (live.sendGo), or his saved one that still waits, read as page_system.send_go reads it
   once applied: the second answer is press, nothing, the default or the first answer is ask, and any other words are his own. */
function sendGoLine() {
  const g = obj(LIVE.sendGo), card = String(g.card || ''), s = card ? docs.get('ruling').get(card) : null;
  let mode = g.mode, words = String(g.words || '');
  if (s && saveState('ruling', card).state === 'waiting') {
    const c = obj(cardOf(card)), ch = arr(c.choices).map(x => String(x).trim()), def = String(c.default || '').trim();
    words = String(s.choice === 'words' ? s.words || '' : def).trim();
    mode = ch.length === 2 && words === ch[1] ? 'press' : !words || words === def || words === ch[0] ? 'ask' : 'own';
  }
  return mode === 'press' ? PRESS_GO : mode === 'own' && words ? `Your answer: ${words}` : ASK_GO;
}
/* P.sendTodayLine(k): how many of k sends run today, by runsToday. When some run today, the runs before them all fit today, so tomorrow is
   whole. When none does, the line names no day. '' with no cap or no send. */
function sendTodayLine(k) {
  const t = runsToday(k);
  k = Math.max(0, Number(k) || 0);
  if (!t.cap || !k) return '';
  if (!t.wait) return k === 1 ? 'It can run today.' : `All ${k} can run today.`;
  if (!t.now) return `${k === 1 ? 'It waits' : `All ${k} wait`}, since today's ${t.cap} Claude runs are taken.`;
  return `${t.now} can run today and ${t.wait} wait for ${t.wait > t.cap ? 'the days after' : 'tomorrow'}, since Claude runs ${t.cap} a day.`;
}
P.sendGoLine = sendGoLine;
P.sendTodayLine = sendTodayLine;

/* ---------- P.work (read-5): what Claude has waiting and running, ported from workLines (old page 1521) ----------
   Every save that waits, of each kind, with the name of what it changes, and every press that waits or runs, grouped by its action in
   the order of the first press of each group, with a fold when a group holds more than three. Each press has its own state and Undo.
   done: what ended after this page was built, newest first. */
const FOLD_OVER = 3;
const PART_WORD = { cv: 'CV', letter: 'letter', outreach: 'messages' };
const titleIn = (list, id, field) => { const x = arr(list).find(v => v && String(v.id) === String(id)); return x ? String(x[field || 'title'] || '') : ''; };
/* what a press is about, in his words: the role, the improvement, the finding, the task, the timer or the link (pressAbout, old page 668) */
function aboutOf(p) {
  const args = argsOf(p);
  if (args.improvement) return titleIn(LIVE.improvements, args.improvement) || 'an improvement';
  if (args.url) { try { const u = new URL(args.url), s = u.hostname.replace(/^www\./, '') + u.pathname.replace(/\/+$/, ''); return s.length > 70 ? s.slice(0, 69) + '…' : s; } catch (e) { return 'a posting link'; } }
  if (args.finding) return titleIn(LIVE.findings, args.finding) || 'a finding';
  if (args.job) { const s = arr(LIVE.setup).find(x => x && String(x.job) === String(args.job)); return s ? String(s.title || '') : 'a timer'; }
  if (args.task) return titleIn(LIVE.tasks, args.task) || 'a task';
  if (args.mail) {   /* the mail by its sender as live.mails says it, never an address (page_data.mails), while the build still lists it */
    const m = arr(LIVE.mails).find(x => x && String(x.id) === String(args.mail)), r = roleOf(args.row);
    const who = String(obj(m).from || '').trim(), what = who ? `the mail from ${who}` : 'a mail';
    return r ? `${what} for ${r.co}` : what;
  }
  const ids = [args.row, args.radar_id, ...String(args.rows || '').split(/\s+/)].filter(Boolean);
  if (!ids.length) return '';
  const known = ids.map(roleOf);
  if (ids.length === 1) return known[0] ? `${known[0].co}, ${known[0].role}` : 'a role no longer on the page';
  const cos = known.filter(Boolean).map(r => r.co);
  return cos.length <= 3 ? cos.join(', ').replace(/, (?=[^,]*$)/, ' and ') : `${cos.slice(0, 2).join(', ')} and ${plural(cos.length - 2, 'more role')}`;
}
/* the name of a press: the label of its button, the part of a part build, a room's round and an answer of What happened (labelOf 688) */
/* a due line of the press timer (T27 session 2) is no press of his: it reads as the work his yes asked for, by the name the build gives it */
const DUE_WORDS = { mail: 'Read my mail', diag: 'The weekly read' };
function pressTitle(p) {
  if (p && p.due) return String(p.title || DUE_WORDS[p.due] || 'A run of the press timer');
  const a = actionOf(p), args = argsOf(p), about = aboutOf(p), rd = roundOf(args.notes);
  const head = a.id === 'build-part' ? `Build only the ${PART_WORD[args.what] || 'file'}` : a.id === 'change' ? `Change the ${PART_WORD[args.what] || 'file'}`
    : `${a.label || 'A button'}${rd ? ' ' + rd : ''}${a.id === 'outcome' && args.what ? ` (${whatWord(args.what) || args.what})` : ''}`;
  return `${head}${about ? `: ${about}` : ''}`;
}
const KIND_WORD = { switch: 'Switch', ruling: 'Your decision', profile: 'Your profile', part: 'Teach it', setup: 'Setup step', advice: 'Advice' };
function saveTitle(kind, id) {
  if (kind === 'switch') { const s = SWITCHES.get(id); return s ? String(s.label || id.split('.').pop().replace(/_/g, ' ')) : 'a switch'; }
  if (kind === 'ruling') return titleIn(obj(obj(PD.settings).decisions).all, id) || 'a decision';
  if (kind === 'profile') return String(obj(LIVE.profileTitles)[id] || 'an item of your profile');
  if (kind === 'part') return titleIn(LIVE.parts, id, 'name') || 'a part';
  if (kind === 'setup') return titleIn(LIVE.setup, id) || 'a setup step';
  if (kind === 'advice') return titleIn(obj(PD.advice).cards, id) || 'an advice card';
  return '';
}
function work() {
  const saves = [];
  for (const kind of KINDS) for (const id of [...docs.get(kind).keys()].sort()) {
    const st = saveState(kind, id);
    if (st.state === 'waiting') saves.push({ kind, id, what: KIND_WORD[kind], title: saveTitle(kind, id), tag: st.tag, line: st.line, at: st.at });
  }
  saves.sort((a, b) => String(a.at).localeCompare(String(b.at)));
  const open = openPresses();
  const live = allPresses().filter(p => (!results.has(p.id) && p.status === 'queued') || (results.get(p.id) || {}).status === 'running')
    .sort((a, b) => String(a.at).localeCompare(String(b.at)));
  const groups = [], byAction = new Map();
  for (const p of live) {
    let g = byAction.get(p.action);
    if (!g) { g = { action: String(p.action), label: String(actionOf(p).label || 'A button'), n: 0, fold: false, presses: [] }; byAction.set(p.action, g); groups.push(g); }
    const st = stateOf(p, open);
    g.presses.push({ id: p.id, title: pressTitle(p), about: aboutOf(p), state: st.state, tag: st.tag, line: st.line, undo: st.undo, at: String(p.at || '') });
    g.n++;
  }
  /* a due line the press timer runs now has no press of his, so it is read from its result: one line under its action */
  for (const r of results.values()) {
    if (!r || !r.due || r.status !== 'running') continue;
    let g = byAction.get(r.action);
    if (!g) { g = { action: String(r.action), label: String(actionOf(r).label || 'A button'), n: 0, fold: false, presses: [] }; byAction.set(r.action, g); groups.push(g); }
    g.presses.push({ id: String(r.id), title: pressTitle(r), about: '', state: 'running', tag: 'Running', line: `Running since ${sinceText(r.started || r.at)}.`, undo: false, at: String(r.at || '') });
    g.n++;
  }
  for (const g of groups) g.fold = g.n > FOLD_OVER;
  const done = [...results.values()].filter(r => r && r.status && r.status !== 'running' && r.status !== 'cancelled' && fresh(r))
    .sort((a, b) => String(b.finished || '').localeCompare(String(a.finished || '')))
    .map(r => { const p = Object.assign({}, r, { args: argsOf(r) }), st = stateOf(p); return { id: String(r.id), action: String(r.action || ''), title: pressTitle(p), state: st.state, tag: st.tag, line: st.line, finished: String(r.finished || '') }; });
  return { saves, groups, open: groups.reduce((n, g) => n + g.n, 0), done };
}
P.work = work;

/* ---------- the state of the page (read-1 and read-5): whether a button may write now, and the one line that says why not ---------- */
/* A line from the engine as he reads it: a sentence that names a file, a folder or a command leaves, as page_model.plain does (old page 750) */
const plainLine = s => String(s || '').split(/(?<=[.!?])\s+/).filter(x => !/\b[A-Za-z][\w.-]*\/[\w.-]+\/|\b[\w-]+\.(?:json|toml|py|md|html|xlsx|txt|js)\b|(?:^|\s)\/[a-z]/.test(x.replace(/https?:\/\/\S+/g, ''))).join(' ');
const PAGE_LINE = {
  off: 'This page cannot save here.',
  readonly: 'Only the page owner saves here.',
  stopped: 'Live updates stopped. Reload the page to see the latest.',
  full: 'The page database is full, so nothing more saves here. Say it in a chat.',
  offline: 'The page cannot reach its database, so the last change was not saved. Reload the page and try again.',
  marks: 'The page could not read which saved changes Claude applied, so a change may still read waiting for Claude after it was applied. Reload the page to see them.',
  results: 'The page could not read how what you pressed ended. Reload the page to see it.',
};
/* the state of the page first (one of off, read only, stopped, full or offline), then each listener that stopped, joined as the old
   page joined its save state line with the line of the results (paintState) and of the marks (renderSettings) */
function pageLine() {
  const state = PAGE_LINE[C.live] || (C.full ? PAGE_LINE.full : C.offline ? PAGE_LINE.offline : '');
  return [state, C.marksOk ? '' : PAGE_LINE.marks, C.resultsOk ? '' : PAGE_LINE.results].filter(Boolean).join(' ');
}
P.canAct = canAct;
P.pageLine = pageLine;

P.store = {
  press, undo, save, saveAfterNote, partWords, boxWords, docsOf, savesOf, savesKey, pressAll, moves, fits, fitsFrom, canUndo, argsFit, fileText, whatOf, held: heldLineOf,
  /* the label of an answer of What happened, every value the page knows, and the list an answer moves a role to ('' when it keeps it) */
  whatWord, whatValues: () => Array.from(VALUE_LABEL.keys()), moveOf,
  /* a room they cancelled or moved: its lines ({ line, short }, or null while it is not off), whether the answer fits it now, its rounds
     with their marks, and a line of [cancelled] with a day */
  off: id => offOf(String(id)), cancelFits: id => cancelFits(String(id)), roundsOf: id => roundsOf(String(id)), cancelLine,
  /* the answers of What happened a role takes now, less those its row does not take, or null with no table */
  whatTakes: id => whatTakes(String(id)),
  roundHead, runsToday, gamblingMode, never, leftOut, asks: asksYes, gambles: id => gambles(typeof id === 'object' ? id : roleOf(id)), rides,
  applyRuns, chatWaits: CHAT_WAITS, timerTakes, timerShare,
  /* every listener answered once, or there is no database to listen to */
  heard: () => (C.db ? (C.loaded || C.live === 'stopped') && unheard.size === 0 : C.live !== 'connecting'),
  /* the mark a session left in applied for the switch change of this key made at this at, or null */
  mark: (key, at) => { const m = marks.get(markId(String(key), String(at))); return m ? Object.assign({}, m) : null; },
  /* the result of a press, from the build and from actions_done, or null. A waiting mark is no result */
  result: id => { const r = results.get(String(id)); return r ? Object.assign({}, r) : null; },
  /* his yes at the question Build it? on this role, for gambling_ok of the next build that holds it */
  yes: id => { if (id != null && id !== '') yes.add(String(id)); },
  /* the value a switch's file holds, in the text form a save sends, or null for a switch the page does not know */
  fileOf: key => { const s = SWITCHES.get(String(key)); return s ? fileText(s) : null; },
  v: () => C.v,
  canWrite,
  state: () => C.live,
  line: key => (key == null ? last : lines.get(String(key)) || ''),
  known: () => allPresses().map(p => Object.assign({}, p)),
  mine: id => (mine.get(String(id)) ? Object.assign({}, mine.get(String(id))) : null),
  saved: (kind, id) => { const b = (docs.get(String(kind)) || new Map()).get(String(id)); return b ? Object.assign({}, b) : null; },
  overlay: id => Object.assign({}, ov(id)),
  /* the line of a room whose next step waits for the next build, since a round he added names a day only the build reads, or a round
     stays on after a cancel, or '' while the room is off */
  later: id => (isOff(id) ? '' : afterCancel(id) || dated(id) ? LATER : ''),
  /* the package read hands what it read: presses of actions, and results of actions_done and of the build */
  feed: list => { for (const b of arr(list)) if (b && b.id) fed.set(String(b.id), b); bump(); },
  results: list => { for (const r of arr(list)) if (r && r.id) results.set(String(r.id), r); bump(); },
};
for (const r of arr(LIVE.recent)) if (r && r.id) results.set(String(r.id), r);

/* ---------- the five listeners (read-1), ported from the old page: changes whole (3136), applied by at (watchMarks 3039), actions of
   the last live.backDays days (watchActions 3094), actions_done by the at of the presses held (watchResults 3063) and actions_done
   running (watchRunning 3082). Marks and results are never pruned, so both are read by the at values of what the page holds, 30 to a
   query, and asked again only when that set changes. A listener that fails says so in the page line, and the rest goes on. ---------- */
const markId = (key, at) => `${key}@${at}`.replace(/[^A-Za-z0-9_.~:@+-]/g, '_').slice(0, 200);   /* map_controls.mark_id */
const BACK_DAYS = Number(LIVE.backDays) > 0 ? Number(LIVE.backDays) : 14;                         /* run_action.BACK_DAYS, from the build */
const unheard = new Set();   /* the queries that have not answered once yet */
function listen(name, query, onSnap, onFail) {
  unheard.add(name);
  const fail = e => { unheard.delete(name); try { onFail(e); } catch (x) { console.error(x); } };
  try {
    const off = query.onSnapshot(snap => { unheard.delete(name); onSnap(snap); }, fail);
    return { name, off };
  } catch (e) { fail(e); return { name, off: null }; }
}
const drop = subs => { for (const s of subs) { unheard.delete(s.name); try { if (typeof s.off === 'function') s.off(); } catch (e) { /* already gone */ } } };
const bodies = snap => arr(snap && snap.docs).map(doc => [String(doc.id), doc.data()]).filter(([, b]) => b && typeof b === 'object');
const chunks = list => { const out = []; for (let i = 0; i < list.length; i += 30) out.push(list.slice(i, i + 30)); return out; };
let markSig = null, markSubs = [];
function watchMarks() {
  if (!C.db) return;
  const ats = [...new Set([...docs.get('switch').values()].map(r => r && r.at).filter(a => typeof a === 'string'))].sort();
  const sig = ats.join('\n');
  if (sig === markSig) return;
  markSig = sig;
  drop(markSubs);
  markSubs = [];
  C.marksOk = true;
  const parts = [];
  const merge = () => { marks.clear(); for (const m of parts) for (const [k, b] of m) marks.set(k, b); bump(); };
  chunks(ats).forEach((chunk, n) => {
    const part = new Map([...marks].filter(([, b]) => chunk.includes(b.at)));   /* kept until its query answers */
    parts.push(part);
    markSubs.push(listen('marks:' + n, C.db.collection('applied').where('at', 'in', chunk), snap => {
      part.clear();
      for (const [id, b] of bodies(snap)) part.set(id, b);
      merge();
    }, () => { C.marksOk = false; bump(); }));   /* the switch states only, saving goes on */
  });
  merge();
}
let resultSig = null, resultSubs = [];
function watchResults() {
  if (!C.db) return;
  const ats = [...new Set([...fed.values(), ...mine.values()].filter(Boolean).map(p => p.at).filter(a => typeof a === 'string'))].sort();
  const sig = ats.join('\n');
  if (sig === resultSig) return;
  resultSig = sig;
  drop(resultSubs);
  resultSubs = chunks(ats).map((chunk, n) => listen('results:' + n, C.db.collection('actions_done').where('at', 'in', chunk), snap => {
    for (const [id, b] of bodies(snap)) {
      /* a waiting mark is no result: the press stays waiting, and its line opens with the mark's words */
      if (b.status === 'waiting') waitMarks.set(id, plainLine(b.summary));
      else { results.set(id, Object.assign({ id }, b)); waitMarks.delete(id); }
    }
    bump();
  }, () => { C.resultsOk = false; bump(); }));   /* the results only, a press still saves */
}
/* A press a session claimed carries status running in actions_done, at the time of the check and not of the press, so the query by at
   cannot find it. When it ends, its result replaces it. */
let runningIds = new Set();
function watchRunning() {
  listen('running', C.db.collection('actions_done').where('status', '==', 'running'), snap => {
    const now = new Set();
    for (const [id, b] of bodies(snap)) { now.add(id); results.set(id, Object.assign({ id }, b)); }
    for (const id of runningIds) if (!now.has(id) && (results.get(id) || {}).status === 'running') results.delete(id);
    runningIds = now;
    bump();
  }, () => { /* the running line only, results still come */ });
}
/* The presses of the last BACK_DAYS days, the window a session reads too. A press that shows at once is drawn from these after a reload. */
function watchActions() {
  const since = new Date(Date.now() - BACK_DAYS * 864e5).toISOString();
  watchRunning();
  listen('actions', C.db.collection('actions').where('at', '>=', since), snap => {
    fed.clear();
    for (const [id, b] of bodies(snap)) if (b.action) fed.set(id, b);
    watchResults();
    bump();
  }, () => { C.resultsOk = false; bump(); });
}

/* ---------- connect: the database and the user, then the changes read once, so a write never replaces what it has not seen ---------- */
(async () => {
  const W = window.claude;
  if (!W || typeof W.use !== 'function') { C.live = 'off'; bump(); return; }
  let d = null, u = null;
  try { [d, u] = await Promise.all([W.use('db'), W.use('user')]); } catch (e) { d = null; }
  if (!d) { C.live = 'off'; bump(); return; }
  C.db = d;
  let can = null;
  if (u && typeof u.can === 'function') { try { can = await u.can('data.write'); } catch (e) { can = null; } }
  C.writable = can !== false;
  C.live = C.writable ? 'on' : 'readonly';
  listen('changes', d.collection('changes'), snap => {
    for (const m of docs.values()) m.clear();
    for (const m of server.values()) m.clear();
    for (const [id, b] of bodies(snap)) {
      const kind = String(b.kind || '');
      if (!docs.has(kind) || !id.startsWith(kind + '.')) continue;   /* a kind the page does not know, or an id that does not match it */
      const k = id.slice(kind.length + 1);
      docs.get(kind).set(k, b);
      server.get(kind).set(k, b);
      if (kind === 'switch') { for (const a of arr(b.over)) seenAt(k, a); seenAt(k, b.at); }
    }
    C.loaded = true;
    watchMarks();
    bump();
  }, () => { C.live = 'stopped'; bump(); });
  watchActions();
  bump();
})();
})();
