/* s-profile.js: Profile. Contract 3.19 and the plan's package profile.
   Reads PD.advice, PD.interviews.past and PD.n from the page, and the rest from profile.json beside it, as personal_page.build writes
   it (stands, answers, open, salary, facts, presence, best). P.profileMore fetches the file the first time Profile shows: until it is
   in, each section that reads it says Loading your profile, and P.profileFailed when it did not load.
   Text from his profile goes through the plain steps only (P.reword.plain): his words, never the word pairs.
   The address profile/interviews stays, and draws one line that leads to Interviews, Past interviews. Its entry in the side list is
   hidden in s-profile.css. */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const esc = P.esc, ui = P.ui, PD = P.d || {};
const obj = x => (x && typeof x === 'object' && !Array.isArray(x)) ? x : {};
const arr = x => (Array.isArray(x) ? x : []);
const part = k => obj(obj(PD.profile)[k]);
const items = (k, list) => arr(part(k)[list || 'items']).filter(x => x && x.id != null);
/* his text in the plain steps, each line worked out once */
const PLAIN = new Map();
const pl = t => {
  t = String(t == null ? '' : t);
  if (!PLAIN.has(t)) PLAIN.set(t, typeof P.reword === 'function' && typeof P.reword.plain === 'function' ? P.reword.plain(t) : t);
  return PLAIN.get(t);
};
/* ** in a text marks bold, as on his live page */
const md = t => esc(pl(t)).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
const ul = lines => (arr(lines).length ? `<ul class="pf-ul">${arr(lines).map(l => `<li>${md(l)}</li>`).join('')}</ul>` : '');
const quiet = (label, act, data) => ui.quiet(label, act, data);

const fresh = () => ({ box: {}, more: {} });
let my = fresh();
P.onReset(() => { my = fresh(); });
P.on('pf-more', d => { my.more[d.k] = true; P.render(); });

/* ---------- a change of an item: changes/profile.<item id> {choice, words}, store map rows 32 and 33 ---------- */
/* what became of it, from P.saveState: Saved, waiting for Claude with what he said (a choice with no words says the choice), Applied
   with its day, or the line of a save that did not go through */
function stateOf(id) {
  const s = obj(P.saveState('profile', id));
  if (s.bad) return `<p class="pf-state"><span class="word bad">${esc(s.line)}</span></p>`;
  const state = { waiting: 'saved', applied: 'applied' }[s.state];
  return state ? `<p class="pf-state">${ui.stateTag({ state, kept: true, word: s.tag, said: s.line, undo: false })}</p>` : '';
}
const saidOn = id => !P.factOpen(id);   /* the one rule of core.js, which the header's count reads too */
/* Correct this, Fill this in and Reword: one quiet word that opens one box under the item, and Close in the box shuts it */
const boxLink = (id, label) => quiet(label, 'pf-box', { id, 'aria-expanded': String(!!my.box[id]) });
/* the line beside a Save while its box is empty: a box of his words, a fact to fill in, a fact that asks for a date */
const WORDS_FIRST = 'Write your words first.', ANSWER_FIRST = 'Write your answer first.', DATE_FIRST = 'Write the month and the year first.';
const boxPanel = (id, say) => (my.box[id] ? `<div class="panel pf-box"><textarea rows="2" data-keep="${esc('pf-w-' + id)}" aria-label="${esc(say)}" placeholder="In your words"></textarea>` +
  `<div class="btns">${ui.save({ act: 'pf-save', data: { id }, box: 'pf-w-' + id, empty: WORDS_FIRST, also: quiet('Close', 'pf-box', { id }) })}</div></div>` : '');
const areaOf = id => Array.from(document.querySelectorAll('#view [data-keep]')).find(el => el.dataset.keep === 'pf-w-' + id);
const focusBox = id => { const b = areaOf(id); if (b) b.focus({ preventScroll: true }); };
/* Close drops the words in the box, so they never come back in an empty one */
P.on('pf-box', d => { my.box[d.id] = !my.box[d.id]; if (!my.box[d.id]) P.keep('pf-w-' + d.id, ''); P.render(); if (my.box[d.id]) focusBox(d.id); });
/* Save is off while its box is empty, with the line of why beside it (P.ui.save), so a press of it writes nothing and moves nothing */
P.on('pf-save', d => {
  const w = P.kept('pf-w-' + d.id).trim();
  if (!w) return;
  if (!P.save('profile', d.id, { choice: 'words', words: w })) return;
  my.box[d.id] = false;
  P.keep('pf-w-' + d.id, '');
  P.note(P.keptSay + '.');
  P.render();
});
P.on('pf-choice', d => { if (P.save('profile', d.id, { choice: d.choice, words: '' })) { P.note(P.keptSay + '.'); P.render(); } });
/* Change on a fact he filled in opens its box again with his words, and Save writes the same document again */
P.on('pf-change', d => { my.box[d.id] = true; P.keep('pf-w-' + d.id, obj(P.store.saved('profile', d.id)).words || ''); P.render(); focusBox(d.id); });

/* profile.json: in (true), did not load (false), or on its way. The draw asks for it, so it is fetched when Profile shows. */
const LOADING = 'Loading your profile.';
const fileLine = () => { const s = P.profileMore(); return s === false ? P.profileFailed : s === true ? '' : LOADING; };
/* a section with nothing in it: the line of the file while it is not in, else its own empty line */
const none = (title, text) => ui.sec(title, ui.empty(fileLine() || text));
const pastCount = () => arr(obj(PD.interviews).past).length;
const pastSay = n => (n === 1 ? 'Your past interview is' : `Your ${n} past interviews are`);

/* the word of an item's box: Fill this in on an item his profile does not hold yet (open, from personal_page.unfilled: it reads
   Not filled in yet), else Correct this */
const boxWord = open => (open ? 'Fill this in' : 'Correct this');
/* one item of his profile: its name, what it says with its state and box under it, and at the right its box word, or a word
   of its own with the act it presses */
function item(id, title, body, open, word, act) {
  word = word || boxWord(open);
  return `<div class="pf-fact pf-row" data-item="${esc(id)}"><strong class="pf-row-name">${esc(pl(title))}</strong>` +
    `<div class="pf-row-val">${body || ''}${stateOf(id)}${boxPanel(id, word + ': ' + pl(title))}</div><span class="btns pf-row-acts">${act ? quiet(word, act, { id }) : boxLink(id, word)}</span></div>`;
}
/* the same at the foot of a card or a fold that already names the item */
const foot = (id, title, open) => `${stateOf(id)}<div class="pf-foot"><span></span><span class="btns">${boxLink(id, boxWord(open))}</span></div>${boxPanel(id, boxWord(open) + ': ' + pl(title))}`;

/* ---------- Where you stand ---------- */
function drawStand() {
  /* the search is drawn as the one picture of this page, the path Home draws, with the same counts and doors */
  const path = (P.provided('searchPath') && P.call('searchPath', { cap: '' })) || ui.path({ label: 'Where your search stands' });
  const n = k => P.n(k);
  const more = [n('sentAll') == null ? '' : `${n('sentAll')} sent in all.`, n('interviews') == null ? '' : `${P.plural(n('interviews'), 'interview')} open now.`].filter(Boolean).join(' ');
  const stand = items('stands');
  const rows = stand.length ? `<div class="card pf-rows">${stand.map(s => item(s.id, s.title, `<p>${md(s.text)}</p>`, s.open)).join('')}</div>`
    : ui.empty(fileLine() || 'Your base, your status and how to reach you show here once your profile holds them.');
  /* the CV headers, one item each (improvement i22): what he saves there waits for his yes in a chat, since his facts hold them too */
  const heads = items('stands', 'headers');
  const cv = heads.length ? ui.fold(`CV headers (${heads.length})`, '<p class="cap">The place and the phone at the top of each CV, by where the role is. To change one, write the place, then the phone. The next chat asks your yes first, since your facts hold them too.</p>' +
    `<div class="pf-rows">${heads.map(h => item(h.id, h.title, `<p>${md(h.text)}</p>`, h.open)).join('')}</div>`, { k: 'pf-cv', card: true }) : '';
  const past = pastCount();
  const door = past ? `<p class="cap">${pastSay(past)} under <a class="linkbtn" href="${esc(P.href('interviews', 'past'))}">Interviews, Past interviews</a>.</p>` : '';
  return ui.sec('Where you stand', `<div class="pf-search">${path}${more ? `<p class="cap">${esc(more)}</p>` : ''}</div>` + rows + cv + door);
}

/* ---------- Advice ---------- */
/* Every open card as Home draws it (P.provide adviceCard): its one press, Why and Hide for good, so both tabs show the same button, the
   same state and the same hide. Over them Write new advice (the press advise, the same key as the search chat's) and Ask about my
   search. Under them what came of each card: the ones he hid here, the ones the build carries as done, and a count of the cards hidden
   before whose names the build does not hold. */
const adviceCards = () => arr(obj(PD.advice).cards).filter(c => c && c.id != null);
/* hidden: Home's rule. Tapped on either tab while its note shows (Home's kept key hide:<id>), or saved (waiting or applied), or set
   aside before this page. A save that did not go through shows the card again, and the note says why. */
function hidden(id) {
  const s = obj(P.saveState('advice', id));
  return (P.kept('hide:' + id) === '1' && !s.bad) || s.state === 'waiting' || s.state === 'applied';
}
const ADVISE = { key: 'run:advise', line: 'Write new advice', agent: 'weekly' };
const dot = t => { t = String(t == null ? '' : t).trim().replace(/\.+$/, ''); return t ? t + '.' : ''; };
/* what came of each card: one row each, its title, what became of it, and its day */
function adviceCame(a, cards) {
  const done = arr(a.done).filter(x => x && x.id != null), told = new Set(done.map(x => String(x.id)));
  const row = (id, title, what, day) => `<li class="pf-came-row" data-came="${esc(id)}"><div><strong>${esc(title)}</strong>${what}</div>${day ? `<span class="cap">${esc(P.day(day))}</span>` : ''}</li>`;
  const here = cards.filter(c => hidden(String(c.id)) && !told.has(String(c.id))).map(c => {
    /* waiting: Saved with its line. applied: Hidden for good. Held while its note shows: Hidden now. */
    const s = obj(P.saveState('advice', String(c.id)));
    const state = { waiting: 'saved', applied: 'applied' }[s.state];
    const what = state ? `<p class="pf-state">${ui.stateTag({ state, kept: true, word: s.tag, said: s.line, undo: false })}</p>` : '<p class="cap">Hidden now.</p>';
    return row(c.id, c.title, what, '');
  });
  const before = done.map(x => row(x.id, x.title, x.what ? `<p class="cap">${esc(dot(x.what))}</p>` : '', x.on));
  const known = new Set([...told, ...cards.map(c => String(c.id))]);
  const unnamed = arr(a.hiddenForGood).map(String).filter(id => !known.has(id)).length;
  const more = unnamed ? `<p class="cap">${unnamed === 1 ? 'One more card you hid before stays hidden.' : `${unnamed} more cards you hid before stay hidden.`}</p>` : '';
  const n = here.length + before.length;
  if (!n && !more) return '';
  return ui.fold(n ? `What came of ${P.plural(n, 'card')}` : 'Cards you hid before', (n ? `<ul class="pf-came">${here.concat(before).join('')}</ul>` : '') + more, { k: 'pf-came' });
}
/* the weekly read writes new cards on its own only while it runs on a timer: its job on (live.jobs, which folds Pause all in) and, as it
   rides on the press timer, that timer on and made. Else the empty line never promises a Monday, and says what asks for new cards. */
function weeklyRuns() {
  const jobs = arr(obj(window.LIVE).jobs), j = jobs.find(x => x && x.job === 'diagnose');
  return !!j && j.on === true && (!j.ride || jobs.some(x => x && x.job === 'pickup' && x.on === true && x.made === true));
}
const NO_ADVICE = () => (weeklyRuns() ? 'Each Monday Claude reads your search and writes up to eight cards here, each with one button.'
  : `The weekly read is not running on a timer now, so no card comes here on its own. ${ADVISE.line} asks Claude for new ones.`);
function drawAdvice() {
  const a = obj(PD.advice), cards = adviceCards(), open = cards.filter(c => !hidden(String(c.id)));
  const ask = P.canChat() ? quiet('Ask about my search', 'pf-ask') : '';
  const top = `<div class="btns pf-adv-top">${ui.pressButton({ label: ADVISE.line, act: 'pf-advise', kind: 'outline', key: ADVISE.key })}${ask}</div>${ui.howRun(ADVISE.key)}`;
  const card = c => P.call('adviceCard', c, { topic: false }) || '';
  const topics = arr(a.topics).concat(open.some(c => !arr(a.topics).includes(c.topic)) ? [''] : []);
  const groups = topics.map(t => { const l = open.filter(c => (t ? c.topic === t : !arr(a.topics).includes(c.topic))); return l.length ? `<div class="pf-group">${t ? `<h3 class="pf-h">${esc(t)}</h3>` : ''}<div class="two">${l.map(card).join('')}</div></div>` : ''; }).join('');
  const body = groups || ui.empty(cards.length ? 'You hid every card. Write new advice asks Claude for new ones.' : NO_ADVICE());
  return ui.sec('Advice', top + body + adviceCame(a, cards), { cap: a.made ? 'Made ' + P.day(a.made) + '.' : '' });
}
P.on('pf-advise', () => { P.press(ADVISE); });
P.on('pf-ask', () => { P.chat('search', ''); });

/* ---------- Form answers ---------- */
/* Two parts. Answers to paste: one row for a value he pastes into a form himself, with Copy of that value and nothing else.
   How Claude fills forms: every heading with its lines, under one fold.
   The data holds whole lines and no field or value, so a row is read from a line of six headings by the shapes below.
   A line that does not fit its shape gives no row and stays with its heading, so no row ever holds a guess.
   A line that gave a row and still holds a rule (the contact lines) stays with its heading too. */
const EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/;
const SITE = /(?:^|[\s(])((?:[a-z0-9-]+\.)+[a-z]{2,}(?:\/[A-Za-z0-9._\/-]*[A-Za-z0-9\/])?)/g;
const tidy = s => String(s == null ? '' : s).trim().replace(/\s+/g, ' ');
const sentence = s => { s = tidy(s).replace(/\.+$/, ''); return s ? s.charAt(0).toUpperCase() + s.slice(1) + '.' : ''; };
const lowerFirst = s => (/^[A-Z][a-z]/.test(s) ? s.charAt(0).toLowerCase() + s.slice(1) : s);
/* "the value (a note)." gives the value and the note */
const tail = s => { s = tidy(s); const m = /^(.*?)\s*\(([^()]*)\)\.?$/.exec(s); return m && m[1] ? { value: m[1], note: sentence(m[2]) } : { value: s.replace(/\.$/, ''), note: '' }; };
/* the first comma that stands outside brackets cuts a line in two */
function cutTwo(s) {
  let depth = 0;
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (c === '(') depth++;
    else if (c === ')') depth = Math.max(0, depth - 1);
    else if (c === ',' && !depth && s[i + 1] === ' ') return [s.slice(0, i), s.slice(i + 2)];
  }
  return null;
}
const gated = (t, g) => {
  const m = /^(When required|Only when asked): (.+)$/.exec(t);
  if (!m) return null;
  const v = tail(m[2]);
  return { rows: [{ field: g.title, value: v.value, note: tidy(m[1] + '. ' + v.note) }], whole: true };
};
const READ = {
  'ans-contact': t => {
    const rows = [], mail = EMAIL.exec(t);
    if (mail) {
      const name = /^([A-Z][\w'-]+(?: [A-Z][\w'-]+){1,3})\. /.exec(t), note = /\(([^()]*)\)\.?$/.exec(t);
      if (name) rows.push({ field: 'Full name', value: name[1] });
      rows.push({ field: 'Email', value: mail[0], note: note ? sentence(note[1]) : '' });
      return { rows };
    }
    const at = t.lastIndexOf(': ');
    if (/^Phone\b/.test(t) && at > 0) {
      const parts = t.slice(at + 2).replace(/\.$/, '').split(/,\s+/).map(p => /^(.+?)\s+(\+\d[\d -]{6,}\d)(?:\s*\([^()]*\))?$/.exec(p));
      return parts.length && parts.every(Boolean) ? { rows: parts.map(m => ({ field: 'Phone, ' + m[1], value: m[2] })) } : null;
    }
    let m;
    SITE.lastIndex = 0;
    while ((m = SITE.exec(t))) rows.push({ field: /^linkedin\.com\//i.test(m[1]) ? 'LinkedIn' : 'Website', value: m[1] });
    return rows.length ? { rows } : null;
  },
  'ans-address': gated,
  'ans-nationality': gated,
  'ans-current-location': (t, g, i) => {
    const m = i === 0 ? /^(.+?), plus (.+)$/.exec(t) : null;
    return m ? { rows: [{ field: g.title, value: m[1], note: sentence('plus ' + m[2]) }], whole: true } : null;
  },
  'ans-current-company-and-title': (t, g, i) => {
    const names = /^Current (\S+) and (\S+)$/.exec(g.title), two = i === 0 ? cutTwo(t.replace(/\.$/, '')) : null;
    return names && two ? { rows: [{ field: 'Current ' + names[1], value: two[0] }, { field: 'Current ' + names[2], value: two[1] }], whole: true } : null;
  },
  'ans-education': (t, g) => {
    const m = /^([A-Z][^:.()]{2,40}): (.+)$/.exec(t);
    if (!m) return null;
    const v = tail(m[2]);
    return { rows: [{ field: g.title + ', ' + lowerFirst(m[1]), value: v.value, note: v.note }], whole: true };
  },
};
function readAnswers(groups) {
  const rows = [], whole = new Set();
  for (const g of groups) {
    const read = READ[g.id];
    if (!read) continue;
    arr(g.lines).forEach((x, i) => {
      if (typeof x !== 'string' || !x) return;
      let got = null;
      try { got = read(tidy(x), g, i); } catch (e) { got = null; }
      const ok = got ? arr(got.rows).filter(r => r && r.field && r.value && r.value.length <= 120) : [];
      if (!ok.length || ok.length !== arr(got.rows).length) return;
      rows.push(...ok);
      if (got.whole) whole.add(g.id + ':' + i);
    });
  }
  return { rows, whole };
}
function drawAnswers() {
  const groups = items('answers');
  if (!groups.length) return none('Form answers', 'What you answer on a form shows here once, so the next form fills itself.');
  const read = readAnswers(groups);
  const row = r => `<div class="row plain"><div class="row-main"><div class="row-title"><strong>${esc(r.field)}</strong><span>${esc(r.value)}</span></div>${r.note ? `<span class="row-sub">${esc(pl(r.note))}</span>` : ''}</div>` +
    `<div class="row-act">${ui.copy(r.value)}</div></div>`;
  const paste = read.rows.length ? `<div class="pf-group"><h3 class="pf-h">Answers to paste (${read.rows.length})</h3><div class="card list pf-copy">${read.rows.map(row).join('')}</div></div>` : '';
  const heads = groups.map(g => item(g.id, g.title, ul(arr(g.lines).filter((x, i) => typeof x === 'string' && x && !read.whole.has(g.id + ':' + i))), g.open)).join('');
  return ui.sec('Form answers', paste + ui.fold('How Claude fills forms', `<div class="pf-rows">${heads}</div>`, { k: 'pf-rules', card: true, open: !paste }),
    { cap: paste ? 'What you paste into a form yourself, each with Copy. Under them, how Claude fills a form.' : 'How Claude fills a form.' });
}

/* ---------- Facts to fill in (the address stays profile/questions) ---------- */
/* Each open card holds its box, with Save under it. Once he saved, the card closes to its title, the state of his answer and the quiet
   word Change. A fact that asks for a date keeps a short one line box. The count beside the list, in the header and on Home follows. */
const qItems = () => items('open');
function questionCard(x) {
  const done = saidOn(x.id) && !my.box[x.id], at = `data-item="${esc(x.id)}"`;
  if (done) return `<div class="card pf-q ${ui.edge('claude')}" ${at}><h3>${esc(pl(x.title))}</h3>${stateOf(x.id)}<div class="pf-q-foot"><span></span>${quiet('Change', 'pf-change', { id: x.id })}</div></div>`;
  const box = `data-keep="${esc('pf-w-' + x.id)}" aria-label="${esc('Fill in: ' + pl(x.title))}"`;
  const field = x.date ? `<input type="text" ${box} data-enter="pf-save" data-id="${esc(x.id)}" placeholder="The month and the year" autocomplete="off">` : `<textarea rows="2" ${box} placeholder="In your words"></textarea>`;
  return `<div class="card pf-q ${ui.edge('you')}" ${at}><div class="pf-q-head"><h3>${esc(pl(x.title))}</h3>${ui.stateWord('To fill in', 'you')}</div>${ul(x.lines)}${stateOf(x.id)}` +
    `<div class="pf-abox${x.date ? ' pf-short' : ''}">${field}<span class="btns">${ui.save({ act: 'pf-save', data: { id: x.id }, box: 'pf-w-' + x.id,
      empty: x.date ? DATE_FIRST : ANSWER_FIRST, also: my.box[x.id] ? quiet('Close', 'pf-box', { id: x.id }) : '' })}</span></div></div>`;
}
const leftOf = list => list.filter(x => !saidOn(x.id)).length;
function drawQuestions() {
  const list = qItems();
  if (!list.length) return none('Facts to fill in', 'When a form asks for a fact Claude does not hold, it waits here with a box for your answer.');
  return ui.sec('Facts to fill in', list.map(questionCard).join(''), { cap: `${leftOf(list)} of ${list.length} to fill in. A form asked for each, and your profile does not hold it. Claude asks your yes before your profile holds an answer.` });
}
/* the count beside the list: the file's own facts with no answer once it is in, else the count the build wrote, with no fetch of the file */
const questionsLeft = () => ('open' in obj(PD.profile) ? leftOf(qItems()) : Number(obj(obj(PD.side).profile).questions) || 0);

/* ---------- Salary ---------- */
/* the figures first, the rule folded under them (contract 3.19). With no figures the fold stands open, as Form answers does, unless
   nothing in it is filled in yet: a part only he fills stays shut until it holds something (improvement i22). */
function drawSalary() {
  const list = items('salary'), figs = items('salary', 'figures');
  if (!list.length && !figs.length) return none('Salary', 'The figures you gave on forms show here, and the rule Claude follows.');
  const figures = figs.length ? `<div class="pf-group"><h3 class="pf-h">The figures you gave</h3><div class="card pf-rows">${figs.map(f => item(f.id, f.title, `<p>${md(f.text)}</p>`, f.open)).join('')}</div></div>` : '';
  const blank = list.every(it => it.open === true);
  const rules = list.length ? ui.fold('What your profile says', `<div class="pf-rows">${list.map(it => item(it.id, it.title, it.lines ? ul(it.lines) : `<p>${md(it.text)}</p>`, it.open)).join('')}</div>`,
    { k: 'pf-salary-rule', card: true, open: !figures && !blank, right: blank ? '<span class="cap">Not filled in yet</span>' : '' }) : '';
  return ui.sec('Salary', figures + rules);
}

/* ---------- Facts and stories ---------- */
const VERDICT = { contradicted: ['Your words say otherwise', 'bad'], no_evidence: ['Not in your words', 'warning'], partly: ['Partly in your words', 'warning'], backed: ['In your words', 'good'] };
const CHOICES = [['true', 'True'], ['false', 'False'], ['keep', 'Keep']];
function drawFacts() {
  const f = part('facts'), roles = items('facts', 'roles'), stories = items('facts', 'stories'), claims = items('facts', 'claims'), adds = items('facts', 'adds');
  if (!roles.length && !stories.length && !claims.length && !adds.length) return none('Facts and stories', 'Your past work, fact by fact, and the stories you tell from it.');
  /* a role is one item: Correct this at its foot changes the role */
  const role = r => ui.fold(pl(r.title), `<div data-item="${esc(r.id)}">${r.lead ? `<p class="cap">${md(r.lead)}</p>` : ''}` +
    arr(r.facts).map((x, i) => `<div class="pf-fact"><p>${md(obj(x).text)}</p>${arr(obj(x).more).length ? ui.fold(P.plural(x.more.length, 'more line'), ul(x.more), { k: `pf-more-${r.id}-${i}` }) : ''}</div>`).join('') +
    foot(r.id, r.title, r.open) + '</div>', { k: 'pf-role-' + r.id, card: true, right: `<span class="num">${esc(P.plural(arr(r.facts).length, 'fact'))}</span>` });
  const groups = [];
  for (const s of stories) { let g = groups.find(x => x.name === s.group); if (!g) groups.push(g = { name: s.group, list: [] }); g.list.push(s); }
  const story = s => `<div class="pf-fact" data-item="${esc(s.id)}"><strong>${esc(pl(s.title))}</strong><p class="said">${md(s.quote)}</p>${foot(s.id, s.title)}</div>`;
  const st = stories.length ? `<h3 class="pf-h">Stories (${stories.length})</h3>` + groups.map(g => ui.fold(pl(g.name), g.list.map(story).join(''), { k: 'pf-story-' + g.name, card: true, right: `<span class="num">${g.list.length}</span>` })).join('') : '';
  /* a claim: what was said, what his profile says and his own words on it, with True, False and Keep, and Reword for his words */
  const claim = c => {
    const v = VERDICT[c.verdict] || ['Not checked yet', 'muted'];
    const words = arr(c.words).map(w => `<p class="said">${md(obj(w).quote)}</p>`).join('') + (c.note ? `<p class="cap">${md(c.note)}</p>` : '');
    const acts = CHOICES.map(([choice, label]) => ui.button(label, 'pf-choice', 'outline', { id: c.id, choice })).join('') + boxLink(c.id, 'Reword');
    return `<div class="pf-fact pf-claim" data-item="${esc(c.id)}"><div class="pf-q-head"><strong>${esc(pl(c.title))}</strong>${ui.tag(v[0], v[1])}</div>` +
      `<p>${md(c.claim)}</p><p class="cap">Your profile says: ${md(c.canon)}</p>${words ? ui.fold('Your own words on it', words, { k: 'pf-words-' + c.id }) : ''}` +
      `<div class="btns">${acts}</div>${stateOf(c.id)}${boxPanel(c.id, 'Reword: ' + pl(c.title))}</div>`;
  };
  const cl = claims.length ? ui.fold(`Claims checked against your own words (${claims.length})`, `${f.claims_from ? `<p class="cap">From ${esc(pl(f.claims_from))}.</p>` : ''}${claims.map(claim).join('')}`, { k: 'pf-claims', card: true }) : '';
  /* a box that adds to a file (i22): Add one opens it empty, and while its save waits Change opens it with those words, since a
     newer save on it replaces the one that waits */
  const add = adds.length ? `<div class="card pf-rows">${adds.map(a => { const w = obj(P.saveState('profile', a.id)).state === 'waiting';
    return item(a.id, a.title, `<p>${md(a.text)}</p>`, false, w ? 'Change' : 'Add one', w ? 'pf-change' : ''); }).join('')}</div>` : '';
  return ui.sec('Facts and stories', roles.map(role).join('') + st + add + cl);
}

/* ---------- Interviews: no list of its own. The address stays and leads to the one list. ---------- */
function drawInterviews() {
  const past = pastCount();
  if (!past) return ui.sec('Interviews', ui.empty('Your interviews show under Interviews, once there is one.'));
  return ui.sec('Interviews', `<div class="card"><p>${pastSay(past)} under Interviews, Past interviews.</p><div class="btns">${ui.go('Open Past interviews', 'interviews', 'past', 'outline')}</div></div>`);
}

/* ---------- Social presence ---------- */
/* The changes to make, grouped by place, each group one card with a row a change: the first five, then Show all.
   A row says what is wrong, what it shows today, and what to change. A change that carries a text to paste shows that text with
   Copy the text. One that is an instruction has no Copy: there is nothing to paste. Done saves the choice fixed (store map row 33), and
   the row closes to its name and its state, which moves the count. */
const PLACE = { Website: 'Your site' };
/* "Replace the About with this version:", an empty line, then the text: the words of the change and the text he pastes */
const pasteOf = i => { const m = /^([^\n]{1,160}):\n\n([\s\S]+)$/.exec(String(i.change || '')); return m ? { say: m[1] + ':', text: m[2] } : null; };
function presRow(i) {
  const at = `data-item="${esc(i.id)}"`;
  if (saidOn(i.id)) return `<div class="row plain quiet pf-pres" ${at}><div class="row-main"><div class="row-title"><span>${esc(pl(i.title))}</span></div>${stateOf(i.id)}</div></div>`;
  const p = pasteOf(i);
  const what = p ? `<p>${md(p.say)}</p><div class="line pf-paste">${esc(p.text)}</div>` : `<p>${md(i.change)}</p>`;
  return `<div class="row plain pf-pres" ${at}><div class="row-main"><div class="row-title"><strong>${esc(pl(i.title))}</strong></div>${i.shows ? `<span class="row-sub">Today: ${esc(pl(i.shows))}</span>` : ''}${stateOf(i.id)}</div>` +
    `<div class="row-act">${p ? ui.copy(p.text, { label: 'Copy the text' }) : ''}${quiet('Done', 'pf-choice', { id: i.id, choice: 'fixed' })}</div>` +
    `<div class="below pf-what">${what}${i.canon ? ui.fold('What your profile says', `<p>${md(i.canon)}</p>`, { k: 'pf-pres-' + i.id }) : ''}</div></div>`;
}
const presLeft = () => items('presence').filter(i => !saidOn(i.id)).length;
/* Social presence is a part only he fills (improvement i22): with no change on record and no read of his LinkedIn and his site it is
   not shown at all, as Daily training with no link. Before profile.json is in, the titles the page carries say whether it holds a
   change (control_page.lean_profile names each item, a change pres-<id>). */
function presenceShown() {
  if ('presence' in obj(PD.profile)) return items('presence').length > 0 || !!part('presence').read_on;
  return Object.keys(obj(obj(PD.profile).titles)).some(id => id.startsWith('pres-'));
}
function drawPresence() {
  const pr = part('presence'), list = items('presence');
  if (!list.length && pr.read_on) return ui.sec('Social presence', ui.empty(`Claude read your LinkedIn and your site on ${P.day(pr.read_on)} and found nothing to change.`));
  if (!list.length) return none('Social presence', 'Once Claude reads your LinkedIn and your site, the changes to make show here, each with Done.');
  const places = [];
  for (const i of list) if (!places.includes(i.where)) places.push(i.where);
  const group = w => {
    const l = list.filter(i => i.where === w), done = l.filter(i => saidOn(i.id)).length;
    /* five changes still to make stay in sight: a done one keeps its quiet row, and the next change comes up under it */
    let cut = l.length;
    if (!my.more['pres-' + w]) { let open = 0; cut = 0; while (cut < l.length && open < 5) { if (!saidOn(l[cut].id)) open += 1; cut += 1; } }
    return `<div class="pf-group"><div class="pf-q-head"><h3 class="pf-h">${esc(PLACE[w] || w || 'Other')} (${l.length})</h3>${done ? `<span class="cap">${done} done</span>` : ''}</div>` +
      `<div class="card list">${l.slice(0, cut).map(presRow).join('')}</div>` +
      (l.length > cut ? `<div class="btns pf-all">${quiet(`Show all ${l.length}`, 'pf-more', { k: 'pres-' + w })}</div>` : '') + `</div>`;
  };
  const scores = arr(pr.angles).map(s => `<div class="pf-fact"><strong>${esc(pl(s.title))}</strong><p class="cap">${md(s.read)}</p><div class="tags">${arr(s.scores).map(x => ui.tag(`${x.where}: ${x.now} of 10 today${x.best ? `, ${x.best} with the rewrite` : ''}`)).join('')}</div></div>`).join('');
  return ui.sec('Social presence', places.map(group).join('') +
    (scores ? ui.fold('The scores and the method', `${pr.panel ? `<p class="cap">${esc(pl(pr.panel))}</p>` : ''}${scores}`, { k: 'pf-scores', card: true }) : ''),
  { cap: `${presLeft()} of ${list.length} to make.${pr.read_on ? ` Claude read your LinkedIn and your site on ${P.day(pr.read_on)}.` : ''}` });
}

/* ---------- Applications that got answers ---------- */
const STATUS_WORD = { REPLIED: 'They replied', INTERVIEW: 'An interview', OFFER: 'An offer', HIRED: 'Hired', 'OFFER DECLINED': 'An offer you declined', REJECTED: 'Rejected after an interview' };
const FILE_WORD = { CV: 'CV', letter: 'letter', messages: 'messages' };
function drawBest() {
  const best = items('best');
  if (!best.length) return none('Applications that got answers', 'When a company answers, its CV and letter show here to build from.');
  const files = b => { const k = arr(b.files).map(f => FILE_WORD[obj(f).kind]).filter(Boolean); return k.length ? ` Its ${k.join(', ').replace(/, (?=[^,]*$)/, ' and ')} ${k.length === 1 ? 'is' : 'are'} in the record.` : ''; };
  const rows = best.map(b => `<div class="row plain" data-item="${esc(b.id)}"><div class="row-main"><div class="row-title"><strong>${esc(b.company)}</strong><span>${esc(b.role || '')}</span></div>` +
    `<span class="row-sub">${esc(STATUS_WORD[b.status] || '')}${b.status && STATUS_WORD[b.status] ? '. ' : ''}${b.sent ? 'Sent ' + esc(P.day(b.sent)) + '.' : ''}${esc(files(b))}</span></div>` +
    `<div class="row-act">${P.role(b.row) ? ui.button('Open', 'open-role', 'outline', { id: b.row }) : ''}</div></div>`).join('');
  return ui.sec('Applications that got answers', `<div class="card list">${rows}</div>`, { cap: `${best.length} on record. Open shows the role's record, with its files.` });
}

const cnt = f => () => { const v = f(); return v || null; };
P.reg('profile', {
  stand: drawStand,
  advice: { draw: drawAdvice, count: cnt(() => adviceCards().filter(c => !hidden(String(c.id))).length) },
  answers: drawAnswers,
  questions: { draw: drawQuestions, count: cnt(questionsLeft) },
  salary: drawSalary,
  facts: drawFacts,
  interviews: drawInterviews,
  presence: { draw: drawPresence, count: cnt(presLeft), shown: presenceShown },
  best: drawBest,
});
})();
