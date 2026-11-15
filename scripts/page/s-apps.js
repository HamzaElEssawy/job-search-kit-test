/* s-apps.js: Applications. Every list with the one line that says what it is for, the roles first, the bar that acts on ticked roles,
   and To send as the start for Chrome. Round 5 plan, package apps, the lead's round 6 decisions L3, L9, L12 and L17, and the real page
   (apps-1 to apps-4 and apps-6 of wave 4).
   Reads PD.roles, PD.order, PD.sets, PD.regions, PD.takes, PD.interviews.open, PD.home.fresh and PD.settings.controls, and nothing of
   live itself. His gambling switch is the store's (P.store.asks, P.store.leftOut), and his go for each form and how many of a pick run
   today are P.sendGoLine and P.sendTodayLine of store.js. A role's list is P.stageOf and P.visible, so a press that acts at once moves it here at once, and each list counts what P.counts gives.
   Gives pickSet(name) and openList(list, filter). The box is Home's own, drawn with P.call('addBox'). All has its own search box. */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const esc = P.esc, ui = P.ui, PD = P.d || {};
const obj = x => (x && typeof x === 'object' && !Array.isArray(x)) ? x : {};
const arr = x => (Array.isArray(x) ? x : []);

/* the module's own state, in memory only. f: the chosen filter of each group of a list. words: the bar's box of his words, by list.
   row: the box of his words under one row, by role id. search: the box is open on a phone. */
const fresh = () => ({ f: {}, shown: {}, sort: 'best', words: {}, search: false, row: {} });
let my = fresh();
P.onReset(() => { my = fresh(); });

/* ---------- who sends a role and whether a press fits it now ---------- */
/* How this one goes out shows at once: the mode his press set (the store's overlay) gives who sends, as page_data.SENDS reads a mode */
const SENDS = { chrome: 'claude', 'chrome-step': 'step', you: 'you', email: 'you', check: 'unknown' };
const MODES = [['chrome', 'Claude sends in Chrome'], ['you', 'I send it'], ['email', 'I send it by mail']];
const sendOf = r => SENDS[P.store.overlay(r.id).mode] || r.send;
const fits = (action, id) => !!P.store && P.store.fits(action, id);
const canChrome = r => !!r && sendOf(r) === 'claude' && fits('send-chrome', r.id);
/* a Radar role that I sent it or What happened moved just now: its next press waits for the page the next chat builds */
const MOVED = 'Its next step shows on the page your next chat builds.';
const movedNow = id => /^R\d+$/.test(String(id)) && (() => { const o = P.store.overlay(id); return !!(o.sentOn || o.what); })();
/* the answers of What happened this role's status takes (live.whatFits through the store), from the labels of its stage */
const whatLabels = id => arr(obj(PD.takes)[P.stageOf(id)]).filter(l => P.store.fitsFrom('what', String(id), l));
/* A gambling role follows his switch as the store reads it (ruling 20). On Ask me first its Build opens its record on Build it?, and a
   pick leaves it out with the store's line (P.store.leftOut). On Go ahead but tell me it is built like any role, its flag on the row. */
const asksFirst = r => !!r && P.store.asks(r.id);
const openOnAsk = (r, words) => P.call('openRole', r.id, 'build', words);
/* a role that cannot be picked for a build: its posting needs a language he does not speak, or the build would be refused now */
const noPick = (list, r) => list === 'build' && (!!r.lang || !fits('build', r.id));
const stageIs = s => r => P.stageOf(r.id) === s;
const nowIn = (...stages) => r => stages.includes(P.stageOf(r.id));

/* ---------- the lists: the line under the title, the groups of filters, the empty state ---------- */
const lastFind = () => obj(obj(obj(PD.home).fresh).find).day;
/* the 30 of Ended is his control Days before no response */
function noResponseDays() {
  const c = arr(obj(PD.settings).controls).find(x => obj(x).key === 'noResponse'), n = parseInt(obj(c).value, 10);
  return n > 0 ? n : 30;
}
/* A list's first group of filters stands on the screen as words. Every other group sits behind the one button Filter.
   An item: [key, label, test, held, say]. held: drawn only while a role holds it. say: one grey line under the filters once it is chosen. */
const LISTS = {
  /* To decide has no filter: its two groups stand under two headings, so the state is said once */
  decide: { title: 'To decide', stages: ['decide'], tick: true, none: 'Nothing to decide.',
    line: () => 'New roles. Judge scores one against your profile. Pass takes it off your list.' + (lastFind() ? ` Last find ${P.day(lastFind())}.` : ''),
    groups: [] },
  build: { title: 'To build', stages: ['build'], tick: true, none: 'Nothing to build.',
    line: () => 'Judged roles. Build writes the CV, the letter and the messages.',
    groups: [
      { g: 'v', cap: 'Verdict', items: [['clean', 'Clean', r => r.v === 'clean'], ['honest', 'Honest stretch', r => r.v === 'honest'], ['stretch', 'Stretch', r => r.v === 'stretch']] },
      { g: 'send', cap: 'Who sends', items: [['claude', 'Claude can send', r => sendOf(r) === 'claude'], ['you', 'You send', r => sendOf(r) === 'you' || sendOf(r) === 'step'], ['unknown', 'Not known yet', r => sendOf(r) === 'unknown' || sendOf(r) == null]] },
      { g: 'set', cap: 'Sets', sets: true }, { g: 'region', cap: 'Place', regions: true }] },
  /* To send is short, and each row says who sends, so it holds no filter: the roles come first */
  send: { title: 'To send', stages: ['send'], tick: true, none: 'Nothing to send.',
    line: () => 'Built and ready. Claude fills the form in your Chrome, or you send it.',
    groups: [] },
  waiting: { title: 'Waiting for news', stages: ['sent'], none: 'Nothing is waiting for news.',
    line: () => 'Sent. Nothing to do here until a company writes.',
    groups: [{ g: 'send', cap: 'Who sent', items: [['claude', 'Claude sent', r => r.send === 'claude'], ['you', 'You sent', r => r.send === 'you'], ['none', 'Not on record', r => r.send !== 'claude' && r.send !== 'you']] },
      { g: 'region', cap: 'Place', regions: true }] },
  heard: { title: 'Heard back', stages: ['replied', 'interview'], stage: true, none: 'Nobody has answered yet.',
    line: () => 'A company wrote. Answer it or get ready for the interview.',
    groups: [{ g: 'kind', items: [['replied', 'Reply', stageIs('replied')], ['interview', 'Interview', stageIs('interview')]] }] },
  aside: { title: 'Set aside', stages: ['scouted', 'stale'], none: 'Nothing is set aside.',
    line: () => 'Not built. You can still judge or build any of them.',
    groups: [{ g: 'kind', items: [
      ['scouted', 'Looked at, not built', stageIs('scouted'), false, 'Found, looked at, and set aside before a build.'],
      ['stale', 'Never decided', stageIs('stale'), false, 'Found over a month ago, and never judged or passed.']] }] },
  ended: { title: 'Ended', stages: ['rejected', 'noresponse', 'closed'], none: 'Nothing has ended.',
    line: () => `Rejected, no answer after ${noResponseDays()} days, or closed.`,
    groups: [{ g: 'kind', items: [['rejected', 'Rejected', stageIs('rejected')], ['noresponse', 'No response', stageIs('noresponse')], ['closed', 'Closed', stageIs('closed')]] }] },
  all: { title: 'All', stages: null, stage: true, none: 'No roles yet.',
    line: () => { const n = obj(P.counts()).all; return n ? `Every role, ${n}. Search by company or role.` : ''; },
    groups: [{ g: 'stage', cap: 'Stage', items: [['decide', 'To decide', nowIn('decide'), true], ['build', 'To build', nowIn('build'), true], ['send', 'To send', nowIn('send'), true],
      ['waiting', 'Waiting for news', nowIn('sent'), true], ['heard', 'Heard back', nowIn('replied', 'interview'), true], ['aside', 'Set aside', nowIn('scouted', 'stale'), true],
      ['ended', 'Ended', nowIn('rejected', 'noresponse', 'closed'), true]] }] },
};
/* a stage filter of All under which every row would say the same stage word, so the rows leave it out */
const ONE_WORD = ['decide', 'build', 'send', 'waiting', 'aside'];

/* All: its own box searches every role by company, role or place */
const ALLQ = 'ap-all-q';
const allWords = () => { const q = P.kept(ALLQ).trim(); return q.length >= 2 ? q : ''; };
/* the roles of a list: the model's order of each stage (P.ids, with a role his press moved there first), each still visible and in that stage now */
function base(list) {
  const L = LISTS[list];
  if (list === 'all' && allWords()) return P.find(allWords()).filter(r => P.visible(r.id));
  const ids = L.stages ? [].concat(...L.stages.map(s => P.ids(s))) : P.ids('all');
  return Array.from(new Set(ids)).filter(id => P.visible(id) && (!L.stages || L.stages.includes(P.stageOf(id)))).map(P.role).filter(Boolean);
}
function groupsOf(list, rows) {
  return arr(LISTS[list].groups).map(G => {
    let items = G.items;
    if (G.sets) items = Object.keys(obj(PD.sets)).map(k => { const ids = new Set(arr(PD.sets[k].ids).map(String)); return [k, PD.sets[k].name || k, r => ids.has(String(r.id))]; });
    if (G.regions) items = arr(PD.regions).map(x => [x, x, r => r.region === x]);
    /* a place, a set, and a filter marked as drawn only when held (a fourth entry) leave when no role holds them */
    return { g: G.g, cap: G.cap || '', items: arr(items).map(it => ({ g: G.g, key: G.g + ':' + it[0], plain: it[0], label: it[1], test: it[2], n: rows.filter(it[2]).length, held: !!it[3], say: it[4] || '' })).filter(it => it.n > 0 || !(G.regions || G.sets || it.held)) };
  }).filter(G => G.items.length);
}
function view(list) {
  const rows = base(list), gs = groupsOf(list, rows), on = obj(my.f[list]);
  let out = rows;
  const active = [];
  /* a chosen filter that holds no role any more lets go, so a list he emptied by passing shows what is left */
  for (const G of gs) { const it = on[G.g] && G.items.find(x => x.key === on[G.g]); if (it && it.n) { out = out.filter(it.test); active.push(it); } }
  if (list === 'build' && my.sort === 'new') out = out.slice().sort((a, b) => String(b.found || '').localeCompare(String(a.found || '')));
  return { rows, gs, out, active };
}
/* what a list shows now, as one string: its filters, its sort and the words searched. When it changes, every tick goes (P.ticks.see),
   so one press never acts on a role he cannot see. A change of sort counts too: past 40 roles it can move a ticked role out of sight. */
const sightKey = list => JSON.stringify([obj(my.f[list]), list === 'build' ? my.sort : '', boxNow().words]);

/* ---------- the box: Home's own, so its button, its More and the lines under it are the same. Words typed in it search every stage here. ---------- */
const BOX = 'hm-box';
const isLink = t => /^https?:\/\/[^\s/]+\.[^\s]+$/i.test(t);
const looksLikeLink = t => /^(https?:|www\.)/i.test(t) || /^[^\s/]+\.[a-z]{2,}\/\S*$/i.test(t);
function boxNow() {
  const tokens = P.kept(BOX).trim().split(/\s+/).filter(Boolean);
  return { links: tokens.filter(isLink), words: tokens.filter(t => !isLink(t) && !looksLikeLink(t)).join(' ') };
}
/* here words typed in the box find roles, so its grey words say so first */
const BOX_SAY = 'Search roles, paste a link, or ask';
const drawBox = () => (P.provided('addBox') ? `<div class="ap-box">${P.call('addBox', { hits: false, placeholder: BOX_SAY }) || ''}</div>` : '');
const FIND_SAY = 'Search by company or role';
const drawFind = () => `<div class="ap-box ap-find"><input type="text" data-keep="${ALLQ}" data-input="${ALLQ}" data-slash aria-label="${FIND_SAY}" placeholder="${FIND_SAY}" autocomplete="off"></div>`;
P.onInput(ALLQ, () => { my.shown.all = 40; P.render(); });
const focusBox = () => setTimeout(() => { const el = document.querySelector('#view .ap-box input'); if (el) el.focus({ preventScroll: true }); }, 0);

/* ---------- one press of a role, with the words the record uses, so every tab shows one line. Pass and I sent it act at once and move the role. ---------- */
const VERB = { judge: ['Judge', 'judge'], pass: ['Pass', 'judge'], build: ['Build', 'build'] };
/* a press of this role that still waits is taken back first, so a role he passes or sent himself is not also judged, built or sent by Claude */
function letGo(id, kinds) { for (const k of kinds) if (P.pressed(k + ':' + id)) P.undo(k + ':' + id, true); }
function pressRole(r, kind, words, undo) {
  const id = String(r.id);
  if (kind === 'pass') { letGo(id, ['judge', 'build']); return P.press({ key: 'pass:' + id, line: `${r.co} passed`, agent: 'judge', atOnce: true, moves: [{ id, to: 'passed' }] }); }
  if (kind === 'sent') { letGo(id, ['send']); return P.press({ key: 'sent:' + id, line: `${r.co} marked as sent`, agent: 'presses', atOnce: true, moves: [{ id, to: 'sent' }] }); }
  if (!VERB[kind]) return null;
  const both = kind === 'build' && r.v == null;
  return P.press({ key: kind + ':' + id, line: `${both ? 'Judge and build' : VERB[kind][0]} ${r.co}${words ? ', with your words' : ''}`, agent: both ? 'judge' : VERB[kind][1], words: words || undefined, undo });
}
/* where the keyboard goes once the thing he pressed has left the screen. Left alone, the shell puts it on the first thing in the view,
   which is Find roles or the box, so the next key he pressed would land there. A row that left hands over to the row that took its place:
   to its name, the door to its record, and never to its button, so a key held a moment too long cannot pass the next role too. */
const overlaid = el => !!(el && el.closest && el.closest('#sheet, #drawer, #chat'));
function focusOn(find) {
  setTimeout(() => {
    if (P.at.tab !== 'applications' || overlaid(document.activeElement)) return;
    const el = find();
    if (el && el.getClientRects().length) el.focus({ preventScroll: true });
  }, 0);
}
const listRows = () => Array.from(document.querySelectorAll('#view .ap-list .card.list > .row'));
const rowAt = id => listRows().findIndex(el => el.getAttribute('data-id') === String(id));
function rowDoor(i) {
  const rows = listRows(), row = rows[Math.min(i, rows.length - 1)];
  return (row && row.querySelector('.open')) || document.getElementById('view');
}
/* the press a row holds, by the list it sits in: its state, whatever button made it */
const KINDS = { decide: ['build', 'judge'], build: ['build', 'judge'], aside: ['build', 'judge'], send: ['send', 'sent'] };
const heldBy = (list, r) => { for (const k of arr(KINDS[list])) { const p = P.pressed(k + ':' + r.id); if (p) return p; } return null; };
const waitsFor = (list, r) => { const p = heldBy(list, r); return !!p && p.state === 'waiting'; };
const free = (list, r) => !heldBy(list, r) && !noPick(list, r);

/* a tick holds only while its role is in the list and free. One he passed, marked as sent, or pressed by its own button is no longer picked,
   so the bar never counts a role it will not act on and never keeps a button that does nothing. */
function liveTicks(list) {
  const here = new Map(base(list).map(r => [String(r.id), r]));
  return P.ticks.all(list).filter(id => { const r = here.get(String(id)); return !!r && free(list, r); });
}
function pruneTicks(list) {
  if (!LISTS[list] || !LISTS[list].tick) return;
  const live = liveTicks(list);
  if (live.length !== P.ticks.count(list)) P.ticks.set(list, live);
}
/* a press made somewhere else (a record, the walk, Home) is seen at the next draw, and tidied once that draw is over */
let tidying = false;
function tidyTicks(list) {
  if (tidying || liveTicks(list).length === P.ticks.count(list)) return;
  tidying = true;
  setTimeout(() => { tidying = false; pruneTicks(list); }, 0);
}

/* ---------- a role in Set aside: what differs is its reason. The row holds the language a posting asks for.
   Where a role Claude would pass holds none, the reason is the first sentence of the gap in the role's record, which loads once. ---------- */
const REASON = new Map(), REASON_ASKED = new Set();
const firstSentence = t => { t = String(t == null ? '' : t).trim(); const m = /^.*?[.!?](?=\s|$)/.exec(t); return m ? m[0] : t; };
function reasonOf(r) {
  if (r.why) return r.why;
  if (r.lang) return r.lang;
  return REASON.get(String(r.id)) || '';
}
function askReasons(rows) {
  const need = rows.filter(r => r.v === 'pass' && !r.why && !r.lang && !REASON_ASKED.has(String(r.id)));
  if (!need.length) return;
  for (const r of need) REASON_ASKED.add(String(r.id));
  Promise.all(need.map(r => P.record(r.id).then(rec => { REASON.set(String(r.id), firstSentence(obj(rec).gap)); }, () => {}))).then(() => P.render());
}

/* ---------- one row, by the list it sits in ---------- */
/* What happened is a quiet word: most roles never get news, so a list of 265 is not a wall of buttons. Draft my answer and Prepare me keep their outline. */
const what = () => ({ label: 'What happened', act: 'ap-what', kind: 'quiet' });
/* a role before a build: Judge on one nobody judged, Pass or Build anyway on one Claude would pass, Build on the rest. More holds every other start.
   Once pressed, More keeps its place and holds what is still true of the role: he can pass it, and the press that waited is taken back.
   A role whose posting needs a language he does not speak offers no build. I sent it stands in More for a role he sent himself. */
function startOf(list, r) {
  const id = r.id, on = k => !!P.pressed(k + ':' + id);
  const press = (kind, label) => ({ label, act: 'ap-press', key: kind + ':' + id, data: { kind } });
  const item = (kind, label) => ({ label, act: 'ap-press', data: { id, kind } });
  const words = kind => ({ label: kind === 'judge' ? 'Judge with your words' : 'Build with your words', act: 'ap-row-words', data: { id, kind } });
  const pass = [item('pass', 'Pass')], sent = list === 'decide' ? [] : [{ label: 'I sent it', act: 'ap-sent', data: { id } }];
  if (r.lang) return { button: press('pass', 'Pass'), more: r.v == null ? [item('judge', 'Judge')] : [] };
  if (r.v == null) {
    if (on('build')) return { button: press('build', 'Judge and build'), more: pass };
    if (on('judge')) return { button: press('judge', 'Judge'), more: pass };
    return { button: press('judge', 'Judge'), more: [item('build', 'Judge and build'), words('judge'), item('pass', 'Pass')].concat(sent) };
  }
  if (on('build')) return { button: press('build', r.v === 'pass' ? 'Build anyway' : 'Build'), more: pass };
  if (r.v === 'pass') return list === 'decide'
    ? { button: press('pass', 'Pass'), more: [item('build', 'Build anyway'), words('build')] }
    : { button: press('build', 'Build anyway'), more: [words('build'), item('pass', 'Pass')].concat(sent) };
  if (on('judge')) return { button: press('judge', 'Judge again'), more: pass };
  return { button: press('build', 'Build'), more: [words('build'), item('judge', 'Judge again'), item('pass', 'Pass')].concat(sent) };
}
/* with your words: one box under the row, for this one press */
const rowBox = id => 'ap-row-words-' + id;
function rowWords(r) {
  const kind = my.row[r.id];
  if (!VERB[kind] || heldBy('decide', r)) return '';
  const say = `How Claude should ${kind} this one, in your words`;
  const label = kind === 'judge' ? 'Judge' : r.v == null ? 'Judge and build' : r.v === 'pass' ? 'Build anyway' : 'Build';
  return `<div class="panel ap-rowbox" data-act="ap-stay"><label class="field"><span class="cap">${say}</span><textarea rows="2" data-keep="${esc(rowBox(r.id))}" aria-label="${say}"></textarea></label>` +
    `<div class="btns">${ui.button(label, 'ap-row-go', 'outline', { id: r.id })}${ui.teachLink(kind, rowBox(r.id))}${ui.quiet('Close', 'ap-row-words', { id: r.id, kind })}</div></div>`;
}
/* the round of an interview on its row: Prepare me or Debrief by the day of its round and the reader's clock (P.roomStep, ruling 21),
   else the step PD.interviews gives, with the state of its press for this round (s-interviews.js) */
function roomOf(r) {
  const room = arr(obj(PD.interviews).open).find(x => x && String(x.id) === String(r.id)), day = obj(obj(room).when).day || obj(r.next).day;
  const action = P.roomStep(day, room ? room.action : '', r.id);
  if (action !== 'prep' && action !== 'debrief') return null;
  const st = P.provided('roundState') ? P.call('roundState', action, r.id) : 'none';
  return { action, label: action === 'prep' ? 'Prepare me' : 'Debrief', pressed: st !== 'none', day };
}
/* said: what the heading or the chosen filter above the row already names (its verdict, who sent it, its stage, its group), so the row leaves that cell out */
function rowOf(list, r, searching, said) {
  said = obj(said);
  const o = { list, tick: !!LISTS[list].tick && !searching, stage: (!!LISTS[list].stage || searching) && !said.stage };
  if (searching) return ui.row(r, o);
  if (said.verdict) o.verdict = false;
  if (said.who) o.who = false;
  if (o.tick && noPick(list, r)) o.tickOff = true;
  if (list === 'decide' || list === 'build' || list === 'aside') {
    const s = startOf(list, r);
    o.button = s.button; o.more = s.more.length ? s.more : null;
    o.below = rowWords(r);
    if (r.lang) o.sub = r.lang;
    if (list === 'aside') {
      /* nothing here is built, so who would send says nothing yet. The reason leads, and under a chosen group the half every row repeats is left out. */
      o.who = false;
      const why = reasonOf(r);
      if (why) o.sub = why;
      else if (said.kind && r.found) o.sub = `Found ${P.day(r.found)}.`;
    }
  } else if (list === 'send') {
    const send = sendOf(r), sent = { label: 'I sent it', act: 'ap-sent', data: { id: r.id } };
    const how = fits('send-mode', r.id) ? [{ label: 'How this one goes out', act: 'ap-how', data: { id: r.id } }] : [];
    o.as = 'send';
    o.verdict = false;   /* built already: what differs here is who sends and where */
    o.sub = send === 'step' ? 'One step is yours.' : (r.site || '');
    if (send === 'claude') { o.button = { label: 'Send in Chrome', act: 'ap-send', key: 'send:' + r.id, mark: 'Needs Chrome' }; o.more = [sent].concat(how); }
    else if (send === 'step') { o.button = { label: 'Open the form', act: 'ap-form' }; o.more = [sent].concat(how); o.state = 'you'; }
    else { o.button = { label: 'I sent it', act: 'ap-sent', key: 'sent:' + r.id }; o.more = how.length ? how : null; if (send === 'you') o.state = 'you'; }
    o.tags = [ui.sendTag(Object.assign({}, r, { send }), 'send')];
    r = Object.assign({}, r, { send });
  } else if (list === 'waiting') {
    if (whatLabels(r.id).length) o.button = what();
    /* the second line says who sent it and when, so the cell under the dots does not say it again. A role he marked as sent here has no such line, and keeps the cell.
       Where the sender is not on record the row says the day alone, and the record says the rest. */
    if (r.stage === 'sent') { o.who = false; if (r.sub) o.sub = String(r.sub).replace(/,\s*sender not on record\.?\s*$/i, '.'); }
  } else if (list === 'heard') {
    const st = P.stageOf(r.id), room = st === 'interview' ? roomOf(r) : null;
    o.who = false;   /* who sent it says nothing once a company wrote */
    if (st === 'replied' && r.on === 'you' && !P.pressed('answered:' + r.id)) {
      /* Draft my answer opens the role's chat, so it is drawn only where this view can ask Claude, as Profile draws Ask about my search
         (old row 2224). Without the chats the row offers What happened, as a reply that waits on nobody does. */
      if (typeof P.canChat === 'function' && P.canChat()) o.button = { label: 'Draft my answer', act: 'ap-reply', mark: 'Answers now' };
      else if (whatLabels(r.id).length) o.button = what();
      o.state = 'you';
      /* the one row that is his to answer says so in the amber state word, where the other rows say Reply */
      o.stage = true; o.stageHtml = ui.stateWord('Yours to answer', 'you');
    } else if (st === 'interview' && P.roomOff(r.id)) {
      /* a round they cancelled or moved with no round after it: its short line, as the build writes it, and What happened (C2 of T27) */
      o.sub = String(obj(P.store.off(r.id)).short || '') || null;
      if (whatLabels(r.id).length) o.button = what();
    } else if (room) {
      /* the round's own press: a press of an earlier round leaves the button on for this one */
      o.button = { label: room.label, act: 'iv-' + room.action, key: room.pressed ? room.action + ':' + r.id : undefined };
      if (room.action === 'debrief' && room.day) o.sub = `Interview on ${P.weekday(room.day)}.`;
      if (!room.pressed) { o.state = 'you'; if (room.action === 'debrief') { o.stage = true; o.stageHtml = ui.stateWord('To debrief', 'you'); } }
    } else if (whatLabels(r.id).length) o.button = what();
  } else if (list === 'ended') {
    if (whatLabels(r.id).length) o.button = what();
    else o.act = true;
  }
  /* a role nobody decided on: its stored line counts days ("No decision for over 30 days."), which no line of this page does.
     The row says what Set aside calls that group. */
  if (o.sub == null && !r.why && r.stage === 'stale' && r.sub) o.sub = String(r.sub).replace(/\s*No decision for over \d+ days\.?/i, ' Never decided.').trim();
  /* a Radar role moved just now: its buttons are off until the next build, and one line says why */
  if (movedNow(r.id)) {
    if (o.button) o.button = Object.assign({}, o.button, { key: undefined, data: Object.assign({}, obj(o.button.data), { disabled: true }) });
    o.more = null; o.tickOff = true;
    o.below = (o.below || '') + `<p class="cap held-line">${esc(MOVED)}</p>`;
  }
  return ui.row(r, o);
}
P.on('ap-press', d => {
  const r = P.role(d.id);
  if (!r) return;
  /* a gambling role his values ask about is built from its record, after his yes at Build it? there */
  if (d.kind === 'build' && asksFirst(r)) { openOnAsk(r); return; }
  const i = d.kind === 'pass' ? rowAt(r.id) : -1;
  delete my.row[r.id];
  pressRole(r, d.kind);
  pruneTicks(P.at.section);
  if (i >= 0) focusOn(() => rowDoor(i));
});
P.on('ap-row-words', d => { my.row[d.id] = my.row[d.id] === d.kind ? '' : d.kind; P.render(); if (my.row[d.id]) setTimeout(() => { const el = Array.from(document.querySelectorAll('#view [data-keep]')).find(x => x.getAttribute('data-keep') === rowBox(d.id)); if (el) el.focus({ preventScroll: true }); }, 0); });
P.on('ap-row-go', d => {
  const r = P.role(d.id), kind = my.row[d.id];
  if (!r || !VERB[kind]) return;
  const w = P.kept(rowBox(r.id)).trim();
  if (kind === 'build' && asksFirst(r)) { delete my.row[d.id]; P.keep(rowBox(r.id), ''); openOnAsk(r, w); return; }
  delete my.row[d.id];
  P.keep(rowBox(r.id), '');
  pressRole(r, kind, w, w ? () => P.keep(rowBox(r.id), w) : undefined);
  pruneTicks(P.at.section);
}, { writes: true });
P.on('ap-stay', () => {});   /* a tap on the box under a row is not a tap on the row */
P.on('ap-what', d => { if (P.provided('openRole')) P.call('openRole', d.id, 'what'); else P.go(P.at.tab, P.at.section, 'role-' + d.id); });
P.on('ap-reply', d => { P.chat('role', d.id, 'Draft my answer'); });
P.on('ap-form', d => { P.call('openRole', d.id); });
P.on('ap-send', d => { const r = P.role(d.id); if (!r) return; P.press({ key: 'send:' + r.id, line: 'Send in Chrome: ' + r.co, agent: 'send', chrome: true }); pruneTicks('send'); });
P.on('ap-sent', d => { const r = P.role(d.id); if (!r) return; const i = rowAt(r.id); pressRole(r, 'sent'); pruneTicks(P.at.section); if (i >= 0) focusOn(() => rowDoor(i)); });
/* How this one goes out: the three ways, in a sheet. The choice writes send-mode, which shows at once on the row. */
P.on('ap-how', (d, el) => {
  const r = P.role(d.id);
  if (!r) return;
  P.sheet.open({ title: 'How this one goes out', sub: r.co, items: MODES.map(m => ({ label: m[1], act: 'ap-mode', data: { id: r.id, mode: m[0] } })), anchor: el });
});
P.on('ap-mode', d => {
  const r = P.role(d.id), m = MODES.find(x => x[0] === d.mode);
  if (!r || !m) return;
  P.press({ key: 'mode:' + r.id, value: m[0], line: `${r.co}: ${m[1]}`, agent: 'send', atOnce: true });
  pruneTicks('send');
});
/* The starts that are not a role (T27 session 4): Find roles now, Look in my LinkedIn saved list and Look on every channel, the presses
   Finding roles holds on Controls (PD.settings.controls findRun), by the same keys, so the same state shows in both places. Each has what
   it uses of his Claude plan under it, and each that reads in Chrome is marked Needs Chrome. A page with no such control keeps Find roles
   alone. */
const findPresses = () => {
  const l = arr(obj(arr(obj(PD.settings).controls).find(x => obj(x).key === 'findRun')).presses).filter(x => x && x.key && x.label);
  return l.length ? l : [{ key: 'run:find', label: 'Find roles', agent: 'find' }];
};
P.on('ap-find', d => { const x = findPresses().find(y => y.key === (d.key || 'run:find')); if (x) P.press({ key: x.key, line: x.label, agent: x.agent || 'find', chrome: !!x.chrome }); });
const findBlock = () => `<div class="ap-finds">${findPresses().map(x => `<div class="ap-fp">${ui.pressButton({ label: x.label, act: 'ap-find', kind: 'outline', key: x.key, mark: x.chrome ? 'Needs Chrome' : '' })}` +
  `${x.uses ? `<p class="cap ap-uses">${esc(x.uses)}</p>` : ''}${ui.howRun(x.key)}</div>`).join('')}</div>`;

/* ---------- To send: his go for each form, and how many of a pick run today, each said once by store.js (ruling 24) ---------- */

/* ---------- the bar. At rest To decide holds its one solid button, Go through. To build and To send hold one quiet word, Select,
   at the right of the line over the rows, where To decide gives each group its Select: over the first role of To build stand only
   the title, one line, the sets and Filter (L12), and To send shows its roles first (L9). Go through on To build is in More of the
   bar he gets once a row is ticked. What stands at rest keeps its place once a row is ticked, so the list does not jump under his finger.
   Then one line at the bottom holds the count, the one solid button and the quiet words: one solid button a screen. ---------- */
const WORDS_SAY = 'How Claude should judge or build these, in your words';
const PASS_SAY = 'Pass takes a role off your list.';
const BUILD_SAY = n => `One build takes ${n} roles at most.`;
const wordsKey = list => 'ap-words:' + list;
const say = t => (t ? `<span class="bar-say">${esc(t)}</span>` : '');
const under = html => (html ? `<p class="cap ap-barcap">${html}</p>` : `<span class="ap-barcap" aria-hidden="true"></span>`);
function restBar(list, out) {
  const n = P.ticks.count(list), max = P.ticks.max[list];
  /* Find roles and the saved list stand over the list at both widths (findBlock), each with what it uses, so the bar holds neither */
  if (!out.length) return '';
  const can = out.filter(r => free(list, r)), waits = out.filter(r => waitsFor(list, r)).length;
  /* after a batch it says what waits and what is left */
  const wait = waits ? `${waits} waiting for Claude. ${can.length} left.` : '';
  const solid = n ? 'outline' : 'main';
  const sel = max ? (can.length > max ? `Select ${waits ? 'next' : 'first'} ${max}` : waits ? `Select next ${can.length}` : `Select all ${can.length}`) : `Select all ${can.length}`;
  let html = '';
  if (list === 'decide') html = (can.length ? ui.button('Go through', 'ap-walk', solid, { list }) : '') + say(wait);
  else html = say(wait) + (can.length ? ui.quiet(sel, 'ap-all', { list }) : '');
  return html ? ui.bar(html, false) : '';
}
function dockBar(list) {
  const n = P.ticks.count(list), max = P.ticks.max[list];
  if (!n) return;
  const picked = P.ticks.all(list).map(P.role).filter(Boolean), phone = P.phone();
  const open = !!my.words[list] && list !== 'send';
  const agent = list === 'decide' ? 'judge' : 'build';
  const box = open ? `<div class="ap-words"><label class="field"><span class="cap">${WORDS_SAY}</span><textarea rows="2" data-keep="${esc(wordsKey(list))}" aria-label="${WORDS_SAY}"></textarea></label>` +
    `<span class="ap-words-side">${ui.teachLink(agent, wordsKey(list))}${ui.quiet('Close', 'ap-words', { list })}</span></div>` : '';
  const addWords = open ? null : { label: 'Add your words', act: 'ap-words', data: { list } };
  const clear = { label: 'Clear', act: 'ap-clear', data: { list } };
  const clearWord = ui.quiet('Clear', 'ap-clear', { list });
  let html;
  if (list === 'decide') {
    /* Judge takes the ones nobody judged. Pass takes the ones Claude would pass. So one press never passes a role nobody looked at:
       to pass those too he opens More, where the line says what Pass does. */
    const nJ = picked.filter(r => r.v == null).length, nP = n - nJ;
    if (nJ && nP) html = (phone ? '' : say(`${n} picked.`)) + ui.button(`Judge these (${nJ})`, 'ap-batch', 'main', { list, kind: 'judge' }) + ui.button(`Pass these (${nP})`, 'ap-batch', 'outline', { list, kind: 'pass', g: 'wouldPass' }) +
      ui.more([addWords, clear], { title: `${n} picked` }) + under(esc(`${nJ} not judged, ${nP} Claude would pass. ${PASS_SAY}`));
    else if (nJ) html = say(`${n} picked.`) + ui.button(`Judge these (${nJ})`, 'ap-batch', 'main', { list, kind: 'judge' }) +
      ui.more([addWords, { label: `Pass these (${nJ})`, act: 'ap-batch', data: { list, kind: 'pass' }, mark: 'Off your list' }, clear], { title: `${n} picked`, sub: PASS_SAY }) + under('');
    else html = say(`${n} picked.`) + ui.button(`Pass these (${nP})`, 'ap-batch', 'main', { list, kind: 'pass' }) + clearWord + under(esc(PASS_SAY));
  } else if (list === 'build') {
    html = say(`${n} of ${max} picked.`) + ui.button(`Build these (${n})`, 'ap-batch', 'main', { list, kind: 'build' }) +
      ui.more([addWords, { label: 'Go through', act: 'ap-walk', data: { list } }, clear], { title: `${n} of ${max} picked` }) + under(esc(BUILD_SAY(max)));
  } else {
    /* the ones Claude can send go out on one press. The rest are his to send, and he says so. Under the buttons: his go, and how many run today. */
    const k = picked.filter(canChrome).length, lines = k ? `${P.sendGoLine()} ${P.sendTodayLine(k)}`.trim() : '';
    html = (phone && k ? '' : `<span class="bar-say ap-count">${esc(`${n} picked.`)}</span>`) + (k ? ui.button(`Send in Chrome (${k})`, 'ap-batch', 'main', { list, kind: 'send' }) : '') +
      ui.button(`I sent these (${n})`, 'ap-batch', k ? 'quiet' : 'main', { list, kind: 'sent' }) + clearWord +
      (k ? `<p class="cap ap-barcap ap-barcap-under">${esc(phone ? `${n} picked. ${lines}` : lines)}</p>` : under(''));
  }
  ui.bar(box + html, true);
}
/* a key no press holds yet, so a batch never takes the place of one made on another screen */
const freeKey = stem => { let k = stem, i = 1; while (P.pressed(k)) k = stem + ':' + (++i); return k; };
/* the words of the bar that change no role: More opens a list, Clear takes the ticks off */
const SAFE = '#dock [data-act="more"], #dock [data-act="ap-clear"]';
/* Select: every free role in sight, or the free roles of one group of To decide */
P.on('ap-all', d => {
  const v = view(d.list), max = P.ticks.max[d.list];
  const rows = d.list === 'decide' && d.g ? obj(decideGroups(v.out).find(G => G.key === d.g)).rows : v.out;
  let ids = arr(rows).filter(r => free(d.list, r)).map(r => String(r.id));
  if (max != null) ids = ids.slice(0, max);
  /* what he picks is drawn: after a few batches the next free roles lie past the rows the list shows, so the list grows to hold the last
     of them, and the first one is brought into sight. One press never acts on a role he cannot see (L3). */
  const last = ids.length ? v.out.findIndex(r => String(r.id) === ids[ids.length - 1]) : -1;
  if (last >= (my.shown[d.list] || 40)) my.shown[d.list] = Math.ceil((last + 1) / 40) * 40;
  P.ticks.set(d.list, ids);
  if (ids.length) setTimeout(() => {
    const frame = document.getElementById('frame'), el = listRows().find(x => x.getAttribute('data-id') === ids[0]);
    if (!frame || !el || P.at.tab !== 'applications') return;
    const f = frame.getBoundingClientRect(), e = el.getBoundingClientRect();
    if (e.top < f.top + 150 || e.top > f.bottom - 160) frame.scrollTop += e.top - f.top - 200;
  }, 0);
  /* the bar he gets is at the bottom now, so the keyboard follows it there. It lands on More or on Clear, never on a button
     that acts, so a key held a moment too long cannot judge, pass, send or mark as sent the roles he just picked. */
  focusOn(() => document.querySelector(SAFE) || document.getElementById('view'));
});
/* the bar at the bottom leaves with its last tick, and the keyboard would be left on nothing. It goes to More or Clear while the bar
   still stands, and to the top of the list once it is gone. */
const afterBar = () => focusOn(() => { const dock = document.getElementById('dock'); return (dock && !dock.hidden && dock.querySelector(SAFE)) || document.getElementById('view'); });
P.on('ap-clear', d => { my.words[d.list] = false; P.ticks.clear(d.list); afterBar(); });
P.on('ap-words', d => {
  my.words[d.list] = !my.words[d.list];
  P.render();
  if (my.words[d.list]) setTimeout(() => { const el = Array.from(document.querySelectorAll('#dock [data-keep]')).find(x => x.getAttribute('data-keep') === wordsKey(d.list)); if (el) el.focus({ preventScroll: true }); }, 0);
});
/* One press of the bar: one document for each picked role (Judge, Pass, I sent it, Send in Chrome), or one build of the first 12 that
   can be built, whose roles left over stay picked. A gambling role his values hold back is left out with the store's line
   (P.store.leftOut, ruling 20): on Ask me first it is built from its record after his yes there. */
function batch(list, kind, g) {
  /* what he picked is held until the write is saved: a write that fails picks every one of them again, with his words back in the box */
  const had = P.ticks.all(list);
  let words = '';
  const back = () => {
    P.ticks.set(list, Array.from(new Set(had.concat(P.ticks.all(list)))));
    if (words) { my.words[list] = true; P.keep(wordsKey(list), words); }
    P.render();
  };
  let ids = liveTicks(list);
  if (kind === 'judge') ids = ids.filter(id => obj(P.role(id)).v == null);
  if (kind === 'pass' && g === 'wouldPass') ids = ids.filter(id => obj(P.role(id)).v === 'pass');
  if (kind === 'send') ids = ids.filter(id => canChrome(P.role(id)));
  ids = ids.filter(id => !P.pressed(kind + ':' + id));
  if (!ids.length) return;
  const out = kind === 'build' ? P.store.leftOut(ids) : { free: ids, line: '' };
  if (!out.free.length) { P.note(out.line); my.words[list] = false; P.ticks.clear(list); afterBar(); return; }
  ids = out.free;
  const key = freeKey(kind + ':batch'), covers = ids.map(id => kind + ':' + id);
  let p;
  if (kind === 'pass') p = P.press({ key, line: n => `${P.plural(n, 'role')} passed`, agent: 'judge', atOnce: true, covers, moves: ids.map(id => ({ id, to: 'passed' })), onFail: back });
  else if (kind === 'sent') p = P.press({ key, line: n => `${P.plural(n, 'role')} marked as sent`, agent: 'presses', atOnce: true, covers, moves: ids.map(id => ({ id, to: 'sent' })), onFail: back });
  else if (kind === 'send') p = P.press({ key, line: n => `Send in Chrome: ${P.plural(n, 'role')}`, agent: 'send', chrome: true, covers, onFail: back });
  else {
    const w = my.words[list] ? P.kept(wordsKey(list)).trim() : '';
    words = w;
    const line = n => `${VERB[kind][0]} ${P.plural(n, 'role')}${w ? ', with your words' : ''}`;
    p = P.press({ key, line, agent: VERB[kind][1], covers, words: w || undefined, undo: w ? () => P.keep(wordsKey(list), w) : undefined, onFail: back,
      note: out.line ? `${line(Math.min(ids.length, P.ticks.max.build || 12))}. Waiting for Claude. ${out.line}` : undefined });
    if (p) P.keep(wordsKey(list), '');
  }
  if (!p) return;
  /* one press on the bar ends the selection, but for the roles a build could not take, which stay picked with the note's one line.
     A role it left alone is not kept picked otherwise: a second tap there would pass or mark as sent what he never meant to. */
  my.words[list] = false;
  const went = new Set(arr(p.covers)), left = ids.filter(id => !went.has(kind + ':' + id));
  if (left.length) P.ticks.set(list, left); else P.ticks.clear(list);
  afterBar();
}
P.on('ap-batch', d => batch(d.list, d.kind, d.g));
P.on('ap-walk', d => {
  const v = view(d.list), a = v.active.find(x => /^(v|set):/.test(x.key));
  const out = d.list === 'decide' ? [].concat(...decideGroups(v.out).map(G => G.rows)) : v.out;
  if (P.provided('openWalk')) P.call('openWalk', d.list, a ? a.plain : '', out.map(r => r.id));
});

/* ---------- filters: the first group as words on the screen, the rest behind the one button Filter ---------- */
P.on('ap-f', (d, el) => {
  if (d.key === 'search') { my.search = !my.search; P.render(); if (my.search) focusBox(); return; }
  if (d.key === 'filter') { openSheet(d.list, el); return; }
  if (d.key === 'sort:new') { my.sort = 'best'; P.render(); return; }
  const g = String(d.key).split(':')[0], on = (my.f[d.list] = obj(my.f[d.list]));
  on[g] = on[g] === d.key ? '' : d.key;
  my.shown[d.list] = 40;
  P.render();
});
P.on('ap-more', d => { my.shown[d.list] = (my.shown[d.list] || 40) + 40; P.render(); });
P.on('ap-unsearch', () => { P.keep(BOX, ''); P.keep(ALLQ, ''); P.render(); });
const DOTS_SAY = "Claude's verdict on the fit. Three dots, Clean, is the closest. One dot, Stretch, is the furthest. Each row names its gap.";
const SORTS = [['best', 'Best first'], ['new', 'Newest first']];
/* the groups the button Filter holds: every group but the first, which stands on the screen */
const sheetGroups = v => v.gs.slice(1);
const hasSheet = (list, v) => sheetGroups(v).length > 0 || list === 'build';
function filterRow(list, v) {
  if (!v.rows.length || !v.gs.length) return '';
  const first = v.gs[0], phone = P.phone(), sheet = hasSheet(list, v);
  const word = it => ({ key: it.key, label: it.label, n: it.n });
  const on = v.active.map(it => it.key);
  /* what he chose behind Filter stands beside it as a pressed word, so he sees it and one tap takes it off */
  const chosen = v.active.filter(it => it.g !== first.g).map(word);
  if (list === 'build' && my.sort === 'new') { chosen.push({ key: 'sort:new', label: 'Newest first' }); on.push('sort:new'); }
  const own = first.items.map(word);
  const words = phone ? chosen.concat(chosen.length ? ['gap'] : [], own) : own.concat(chosen.length ? ['gap'] : [], chosen);
  const row = ui.filters(words, on, 'ap-f', { list });
  /* on a laptop the share of a filtered list stands beside the filters. On a phone the title carries it. */
  const share = !phone && v.active.length ? `<span class="cap ap-share">${esc(v.out.length)} of ${esc(v.rows.length)}</span>` : '';
  if (!sheet) return share ? `<div class="ap-frow">${row}${share}</div>` : row;
  const btn = ui.button('Filter', 'ap-f', 'outline', { key: 'filter', list });
  /* on a phone Filter leads, so the words that slide never push it off the screen */
  return `<div class="ap-frow">${phone ? btn + row : row + btn + share}</div>`;
}
/* what Filter opens: a sheet from the bottom on a phone, a small panel under the button on a laptop. Its choices are real checkboxes:
   a tap changes the list behind it and the number on its button, and it stays open, where a button with an act would close it. */
function sheetInner(list) {
  const v = view(list), on = new Set(v.active.map(it => it.key));
  const opt = (g, key, label, n, type, checked) => `<label class="filter ap-opt${checked ? ' chosen' : ''}"><input class="sr" type="${type}" name="ap-${esc(g)}" value="${esc(key)}" data-input="ap-sf" data-list="${esc(list)}" data-g="${esc(g)}"${checked ? ' checked' : ''}>` +
    `<span>${esc(label)}</span>${n == null ? '' : `<span class="n">${esc(n)}</span>`}</label>`;
  const group = (cap, html) => `<div class="ap-sg" role="group" aria-label="${esc(cap)}"><span class="cap">${esc(cap)}</span>${html}</div>`;
  const groups = sheetGroups(v).map(G => group(G.cap || 'Show', `<div class="ap-opts">${G.items.map(it => opt(G.g, it.key, it.label, it.n, 'checkbox', on.has(it.key))).join('')}</div>`)).join('');
  const sort = list === 'build' ? group('Sort', `<div class="ap-opts">${SORTS.map(s => opt('sort', s[0], s[1], null, 'radio', my.sort === s[0])).join('')}</div>`) : '';
  const dots = list === 'build' ? group('What the dots mean', `<p class="cap">${esc(DOTS_SAY)}</p>`) : '';
  return groups + sort + dots + `<div class="ap-sheet-foot"><button type="button" class="btn${P.phone() ? ' main' : ''}" data-act="close-sheet">Show ${esc(P.plural(v.out.length, 'role'))}</button>${ui.quiet('Clear', 'ap-sf-clear', { list })}</div>`;
}
function openSheet(list, anchor) {
  if (!LISTS[list]) return;
  P.sheet.open({ title: 'Filter ' + LISTS[list].title, html: `<div class="ap-sheet">${sheetInner(list)}</div>`, anchor });
}
P.onInput('ap-sf', (value, el) => {
  const list = el.getAttribute('data-list'), g = el.getAttribute('data-g');
  if (!LISTS[list]) return;
  if (g === 'sort') my.sort = value === 'new' ? 'new' : 'best';
  else { const on = (my.f[list] = obj(my.f[list])); on[g] = el.checked ? value : ''; my.shown[list] = 40; }
  P.render();
  const box = document.querySelector('#sheet .ap-sheet');
  if (box) P.put(box, sheetInner(list));
});
/* Clear in the sheet takes off what the sheet holds, and leaves the words on the screen as they are */
P.on('ap-sf-clear', d => {
  const on = (my.f[d.list] = obj(my.f[d.list]));
  for (const G of sheetGroups(view(d.list))) on[G.g] = '';
  if (d.list === 'build') my.sort = 'best';
  my.shown[d.list] = 40;
  P.render();
});
P.on('ap-pick', () => P.go('applications', 'build'));
P.on('ap-paste', () => { my.search = true; P.render(); focusBox(); });

/* ---------- an empty list: what it is for, and a door where one helps ---------- */
function emptyOf(list, v) {
  if (list === 'all' && allWords()) return ui.empty('No role holds these words.');
  if (v.rows.length) return ui.empty('No role fits these filters.');
  if (list === 'send') {
    const can = P.n('canSend') || 0, build = obj(P.counts()).build || 0;
    return ui.empty('Nothing to send.', { sub: 'A role you build from this page lands here.' + (can && build ? ` ${can} of your ${P.plural(build, 'role')} to build are ones Claude can send.` : ''), button: build ? { label: 'Pick roles', act: 'ap-pick' } : null });
  }
  if (list === 'decide') return ui.empty('Nothing to decide.', { sub: 'Roles Claude finds for you land here.', button: P.provided('addBox') ? { label: 'Paste a role link', act: 'ap-paste' } : null });
  if (list === 'build') return ui.empty('Nothing to build.', { sub: 'A judged role waits here until you build it.' });
  return ui.empty(LISTS[list].none);
}

/* ---------- To decide: two groups under two headings, so the state is said once and not on every row ---------- */
/* Not judged, then Judged, then Claude would pass. Select offers the first and the last by name. */
function decideGroups(rows) {
  const gs = [
    { key: 'notJudged', name: 'Not judged', rows: rows.filter(r => r.v == null), select: n => `Select the ${n} not judged` },
    { key: 'judged', name: 'Judged', rows: rows.filter(r => r.v != null && r.v !== 'pass') },
    { key: 'wouldPass', name: 'Claude would pass', rows: rows.filter(r => r.v === 'pass'), select: n => `Select the ${n} Claude would pass`, verdict: true },
  ];
  return gs.filter(G => G.rows.length);
}
function groupHtml(list, G, rows) {
  const n = G.rows.filter(r => free(list, r)).length;
  const select = G.select && n ? `<span class="ap-side">${ui.quiet(G.select(n), 'ap-all', { list, g: G.key })}</span>` : '';
  return `<div class="ap-group" data-g="${esc(G.key)}"><div class="ap-gh"><h3>${esc(`${G.name} (${G.rows.length})`)}</h3>${select}</div>` +
    `<div class="card list">${rows.map(r => rowOf(list, r, false, { verdict: !!G.verdict })).join('')}</div></div>`;
}

/* ---------- one list ---------- */
function drawList(list) {
  const L = LISTS[list], b = boxNow(), phone = P.phone(), all = list === 'all';
  const searching = !all && !b.links.length && b.words.length >= 2;
  if (L.tick) P.ticks.see(list, sightKey(list));
  const v = view(list);
  /* on a phone, with a filter on, the title carries the share */
  const share = phone && !searching && v.active.length ? `, ${v.out.length} of ${v.rows.length}` : '';
  const line = L.line ? L.line() : '';
  const find = list === 'decide' ? findBlock() : '';
  /* on a phone the box stays shut until he asks for it: the word Search stands beside the title. All is the list for finding, so its box is open. */
  const search = phone && !all && P.provided('addBox') ? `<span class="ap-side"><button type="button" class="btn quiet" data-act="ap-f" data-key="search" data-list="${esc(list)}" aria-expanded="${!!(my.search || searching)}">Search</button></span>` : '';
  const head = `<div class="sec-head ap-head"><div><div class="ap-title"><h2>${esc(L.title + share)}</h2>${search}</div>${line ? `<div class="ap-line"><p class="cap">${esc(line)}</p></div>` : ''}${find}</div>` +
    `${phone ? '' : `<div class="sec-right">${all ? drawFind() : drawBox()}</div>`}</div>`;
  const phoneBox = !phone ? '' : all ? drawFind() : (my.search || searching ? drawBox() : '');

  if (searching) {
    const found = P.find(b.words, 400).filter(r => P.visible(r.id)), cut = my.shown.search || 40;
    return `<section class="sec ap-list">${head}${phoneBox}<div class="btns"><span class="cap">${esc(P.plural(found.length, 'role'))} from every stage ${found.length === 1 ? 'holds' : 'hold'} these words.</span>${ui.quiet('Clear', 'ap-unsearch')}</div>` +
      (found.length ? `<div class="card list">${found.slice(0, cut).map(r => rowOf(list, r, true)).join('')}</div>` : ui.empty('No role holds these words.')) +
      (found.length > cut ? `<div class="btns">${ui.button(`Show ${Math.min(40, found.length - cut)} more`, 'ap-more', 'outline', { list: 'search' })}</div>` : '') + `</section>`;
  }

  /* a list that holds a role of Set aside or Ended draws its rows once the rest of those rows is in (P.oldMore), and says so while
     it loads or when it did not. Words searched draw at once from what every row holds. */
  const rest = !(all && allWords()) && v.rows.some(r => r.old) ? P.oldMore() : true;
  const cut = my.shown[list] || 40, shown = v.out.slice(0, cut), on = key => v.active.find(it => it.g === key);
  const found = all && allWords() ? `<div class="btns"><span class="cap">${esc(P.plural(v.rows.length, 'role'))} ${v.rows.length === 1 ? 'holds' : 'hold'} these words.</span>${ui.quiet('Clear', 'ap-unsearch')}</div>` : '';
  const filters = filterRow(list, v);
  const chosenSay = v.active.map(it => it.say).filter(Boolean).map(t => `<p class="cap ap-say">${esc(t)}</p>`).join('');
  if (L.tick) tidyTicks(list);
  const bar = L.tick ? restBar(list, v.out) : '';
  if (L.tick) dockBar(list);
  /* the line over the rows: the filters, and at its right the list's own word or button */
  const tools = filters || bar ? `<div class="ap-tools">${filters}${bar}</div>` : '';
  if (list === 'aside' && rest === true) askReasons(shown);
  let rows;
  if (rest !== true) rows = ui.empty(rest === false ? P.oldFailed : 'Loading the older roles.');
  else if (!shown.length) rows = emptyOf(list, v);
  else if (list === 'decide') { const keep = new Set(shown.map(r => r.id)); rows = decideGroups(v.out).map(G => [G, G.rows.filter(r => keep.has(r.id))]).filter(x => x[1].length).map(x => groupHtml(list, x[0], x[1])).join(''); }
  else {
    const said = { verdict: list === 'build' && !!on('v'), who: list === 'waiting' && !!on('send'), kind: !!on('kind'), stage: all && !!on('stage') && ONE_WORD.includes(on('stage').plain) };
    rows = `<div class="card list">${shown.map(r => rowOf(list, r, false, said)).join('')}</div>`;
  }
  const more = rest === true && v.out.length > cut ? `<div class="btns">${ui.button(`Show ${Math.min(40, v.out.length - cut)} more`, 'ap-more', 'outline', { list })}<span class="cap">${cut} of ${v.out.length}</span></div>` : '';
  return `<section class="sec ap-list ap-${list}">${head}${phoneBox}${found}${tools}${chosenSay}${rows}${more}</section>`;
}

/* ---------- what other screens open here ---------- */
P.provide('pickSet', name => {
  const ids = arr(obj(obj(PD.sets)[name]).ids).map(String).filter(id => P.role(id) && P.visible(id) && !P.pressed('build:' + id) && !noPick('build', P.role(id)));
  my.f.build = { set: 'set:' + name };
  P.ticks.see('build', sightKey('build'));   /* the set is what is in sight from here on, so the ticks set below hold */
  P.go('applications', 'build');
  P.ticks.set('build', ids);
});
/* a list with one filter chosen. On To decide the filter names one of its two groups, which is brought into sight under its heading. */
P.provide('openList', (list, filter) => {
  if (!LISTS[list]) return;
  if (filter && list !== 'decide') {
    const G = groupsOf(list, base(list)).find(g => g.items.some(it => it.plain === filter));
    my.f[list] = G ? { [G.g]: G.g + ':' + filter } : {};
  }
  my.shown[list] = 40;
  P.go('applications', list);
  if (filter && list === 'decide') {
    const frame = document.getElementById('frame'), el = frame && Array.from(frame.querySelectorAll('#view .ap-group')).find(x => x.getAttribute('data-g') === String(filter));
    if (el && el.previousElementSibling && el.previousElementSibling.classList.contains('ap-group')) frame.scrollTop += el.getBoundingClientRect().top - frame.getBoundingClientRect().top - 120;
  }
});

/* each list counts what P.counts gives, so a press that acts at once moves the count with the role. To send is grey once every row
   holds a press that waits for Claude. */
const sections = {};
for (const list of Object.keys(LISTS)) sections[list] = { draw: () => drawList(list), count: () => { const n = obj(P.counts())[list]; return typeof n === 'number' ? n : null; } };
sections.send.waits = () => base('send').some(r => !waitsFor('send', r));
P.reg('applications', sections);
})();
