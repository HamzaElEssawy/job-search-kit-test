/* s-home.js: Home, on real stores. Section Today: the first block with the path of a role under it, his next steps as one list with
   one button each (headed Waiting on you, or When you want while nothing waits on him), the box Add or ask, what Claude is working on,
   and Advice. Section Claude's work: what waits for Claude and runs
   (P.work()), what came back, when each agent last ran, the last sends, and the block of the agents module.
   Reads PD.home (steps, advice, toPlace, cameBack, fresh, lastSent), PD.header, PD.questions, PD.advice, PD.sets and PD.interviews.
   Every press goes through P.press and every save through P.save or P.saveAfterNote, so each state is read back from the store.
   Gives addBox(o) to Applications, searchPath(o) to Profile and the act hm-prep-open to every screen that offers Prepare me.
   The block Your agents and the row of agents that need a look are the agents module's (agentBlock, agentsNeed). */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const esc = P.esc, ui = P.ui, PD = P.d || {};
const obj = x => (x && typeof x === 'object' && !Array.isArray(x)) ? x : {};
const arr = x => (Array.isArray(x) ? x : []);
const H = () => obj(PD.home);
const steps = kind => arr(H().steps).filter(s => s && (!kind || s.kind === kind));
const uniq = list => Array.from(new Set(list));
const verb = (n, one, many) => (n === 1 ? one : many);
const stop = s => { s = String(s == null ? '' : s).trim(); return !s || /[.!?]$/.test(s) ? s : s + '.'; };
const bare = s => String(s == null ? '' : s).trim().replace(/[.!?]+$/, '');
const MAX = () => (P.ticks && P.ticks.max && P.ticks.max.build) || 12;

/* the module's own state, in memory only */
const fresh = () => ({ lines: [], say: [], batch: null, adds: 0, n: 0, wordsOpen: false, why: {}, cardKey: {}, stepKey: '', change: {} });
let my = fresh();
P.onReset(() => { my = fresh(); });
const cards = () => arr(obj(PD.advice).cards).filter(c => c && c.id != null);
const cardOf = id => cards().find(c => String(c.id) === String(id)) || null;
const chat = (kind, id, first) => (typeof P.chat === 'function' ? P.chat(kind, id, first) : false);

/* ---------- the box: Add or ask ---------- */
const BOX = 'hm-box';
/* a job link is what the add actions take (live.actions), so the box never offers a link the runner refuses */
const ADD = { build: { action: 'add-build', line: n => (n === 1 ? 'Build a role from a link' : `Build ${n} roles from links`), agent: 'build' },
  judge: { action: 'add-judge', line: n => (n === 1 ? 'Judge a role from a link' : `Judge ${n} roles from links`), agent: 'judge' },
  save: { action: 'add-role', line: n => (n === 1 ? 'Save a link for later' : `Save ${n} links for later`), agent: 'find' } };
const URL_RULE = (() => {
  const a = arr(obj(window.LIVE).actions).find(x => x && x.id === 'add-build'), src = String(obj(obj(a).args).url || "https://[A-Za-z0-9.-]{3,253}(/[^\\s\"'<>\\\\]{0,500})?");
  try { return new RegExp('^(?:' + src + ')$'); } catch (e) { return /^https:\/\/[A-Za-z0-9.-]{3,253}(\/\S{0,500})?$/; }
})();
const isLink = t => URL_RULE.test(t);
const looksLikeLink = t => /^(https?:|www\.)/i.test(t) || /^[^\s/]+\.[a-z]{2,}\/\S*$/i.test(t);
function boxState() {
  const text = P.kept(BOX).trim();
  const tokens = text ? text.split(/\s+/) : [];
  const links = uniq(tokens.filter(isLink));
  const broken = uniq(tokens.filter(t => !isLink(t) && looksLikeLink(t)));
  const words = tokens.filter(t => !isLink(t) && !broken.includes(t)).join(' ');
  return { text, links, broken, words };
}
/* a link already with Claude: a press of one of the three add actions on it waits or runs */
const linkWaits = u => Object.values(ADD).some(a => ['waiting', 'running'].includes(obj(P.pressState(a.action, { url: u })).state));
/* a link as he reads it: the site, then the end of the link */
function linkParts(u) {
  try {
    const x = new URL(u), tail = (x.pathname + x.search).replace(/\/+$/, '').split('/').filter(Boolean);
    return { site: x.hostname.replace(/^www\./i, ''), end: tail.length ? tail[tail.length - 1] : '' };
  } catch (e) { return { site: String(u), end: '' }; }
}
/* a batch whose write failed after the press: the drawing is gone and the store kept its line, so the links go back in the box */
function failedBatch() {
  const b = my.batch;
  if (!b || P.pressed(b.key)) return;
  my.batch = null;
  const line = P.store && typeof P.store.line === 'function' ? String(P.store.line(b.key) || '') : '';
  if (!line) return;   /* he took it back himself */
  my.lines = my.lines.filter(l => l.batch !== b.key);
  my.say = [`${P.plural(b.n, 'link')} not saved. ${line.replace(/^Not saved\.\s*/, '')}`];
  if (!P.kept(BOX).trim()) P.keep(BOX, b.text);
}
/* o: { placeholder, hits: false for no roles under the box, side: true for the narrow column, saved: false to leave out the line of the saved list } */
function drawBox(o) {
  o = obj(o);
  failedBatch();
  const b = boxState(), hasLink = b.links.length > 0 || b.broken.length > 0, n = b.links.length;
  const ph = o.placeholder || (P.phone() ? 'Paste a role link, or ask' : 'Paste role links, or ask Claude');
  const more = [];
  let main;
  if (hasLink) {
    main = ui.button(n > 1 ? `Build all ${n}` : 'Build it', 'hm-add', 'outline', { how: 'build' });
    if (n) more.push({ label: 'Judge first', act: 'hm-add', data: { how: 'judge' } }, { label: 'Save for later', act: 'hm-add', data: { how: 'save' } });
    if (b.words) more.push({ label: 'Ask about this instead', act: 'hm-ask' });
    more.push('gap');
  } else {
    main = ui.button('Ask', 'hm-ask', 'outline');
    if (b.words) more.push({ label: 'Leave a note for Claude', act: 'hm-leave', mark: 'Becomes an improvement' }, 'gap');
  }
  const saved = P.pressed('run:saved');
  if (!saved) more.push({ label: 'Look in my LinkedIn saved list', act: 'hm-saved', mark: 'Needs Chrome' });
  const line = `<div class="hm-box-line"><input type="text" data-keep="${BOX}" data-input="${BOX}" data-slash data-enter="hm-go" aria-label="${esc(ph)}" placeholder="${esc(ph)}" autocomplete="off">` +
    `${main}${ui.more(more, { title: 'Add or ask' })}</div>`;
  const travel = n && b.words ? `<p class="cap">Your words go to Claude with the ${verb(n, 'link', 'links')}, except for Save for later.</p>` : '';
  /* as he types words: up to five roles from every stage, each with its stage */
  let hits = '';
  if (o.hits !== false && !hasLink && b.words.length >= 2) {
    const found = P.find(b.words, 5);
    if (found.length) hits = `<div class="hm-hits">${found.map(r =>
      `<button type="button" class="hm-hit" data-act="open-role" data-id="${esc(r.id)}"><span class="hm-hit-t"><strong>${esc(r.co)}</strong><span>${esc(r.role)}</span></span>${ui.tag(P.stageWord(r.stage))}</button>`).join('')}</div>`;
  }
  /* after a press: what the box did with each line, then each link with its own state and its own Undo */
  my.lines = my.lines.filter(l => P.pressed(l.key));
  const say = my.say.length ? `<p class="cap hm-say">${esc(my.say.join(' '))}</p>` : '';
  const held = my.lines.map(l => { const p = linkParts(l.url); return `<div class="hm-line hm-held"><span class="hm-line-t"><span class="hm-site">${esc(p.site)}</span>${p.end ? `<span class="hm-end">${esc(p.end)}</span>` : ''}</span>${ui.pressTag(l.key)}</div>`; }).join('');
  const savedLine = saved && o.saved !== false ? `<div class="hm-line hm-held"><span class="hm-line-t"><span class="hm-site">Look in my LinkedIn saved list</span></span>${ui.pressTag('run:saved')}</div>` : '';
  /* his note for Claude: the Note lines of the change on the part checks, the tag word stripped (P.saved reads that box alone) */
  const note = P.saved('note:claude');
  const noteLine = note ? `<div class="hm-line hm-held" data-k="hm-note"><span class="hm-line-t"><span class="hm-site">Your note for Claude</span></span>${ui.stateTag(note)}</div>` : '';
  const lines = held || savedLine || noteLine ? `<div class="hm-lines">${held}${savedLine}${noteLine}</div>` : '';
  return `<div class="hm-box${o.side ? ' hm-box-side' : ''}">${line}${travel}${hits}${say}${lines}</div>`;
}
P.onInput(BOX, () => { my.say = []; P.render(); });
P.provide('addBox', o => drawBox(o));

/* Enter: links are built, anything else is asked */
P.on('hm-go', () => { const b = boxState(); if (b.links.length || b.broken.length) addLinks('build'); else ask(b.text); });
/* one press, with one document for each link by how he pressed (store map row 13). Undo of the note takes back all, each line its own. */
function addLinks(how) {
  const b = boxState();
  if (!b.links.length && !b.broken.length) return;
  const a = ADD[how] || ADD.build, waits = b.links.filter(linkWaits), go = b.links.filter(u => !waits.includes(u));
  my.say = [];
  if (waits.length) my.say.push(`${P.plural(waits.length, 'link')} already ${verb(waits.length, 'waits', 'wait')} for Claude, so ${verb(waits.length, 'it was', 'they were')} not added again.`);
  if (b.broken.length) my.say.push(`${P.plural(b.broken.length, 'line')} did not read as a job link that starts with https, so ${verb(b.broken.length, 'it was', 'they were')} left out.`);
  if (!go.length) { P.keep(BOX, b.words); P.render(); return; }
  const key = 'hm-add:' + (++my.adds), words = a === ADD.save ? '' : b.words.slice(0, 3000);
  const docs = go.map((u, i) => ({ action: a.action, args: words ? { url: u, notes: words } : { url: u }, keys: [key + ':' + i] }));
  const p = P.press({ key, docs, covers: docs.map(d => d.keys[0]), line: a.line, agent: a.agent, words: words || undefined });
  if (!p) {
    const why = P.store && typeof P.store.line === 'function' ? String(P.store.line(key) || '') : '';
    my.say.push(`${P.plural(go.length, 'link')} not saved. ${why.replace(/^Not saved\.\s*/, '') || 'Reload the page and press again.'}`);
    P.render();
    return;
  }
  my.batch = { key, text: b.text, n: go.length };
  my.lines = go.map((u, i) => ({ url: u, key: key + ':' + i, batch: key })).concat(my.lines).slice(0, 16);
  P.keep(BOX, '');
  P.render();
}
P.on('hm-add', d => addLinks(d.how || 'build'), { writes: true });
/* Leave a note for Claude: his words as one Note line on the part checks, which a session turns into an improvement */
P.on('hm-leave', () => {
  const b = boxState(), words = b.words || b.text;
  if (!words) return;
  if (P.save({ key: 'note:claude', line: 'A note for Claude', words, agent: 'improve' })) P.keep(BOX, '');
}, { writes: true });
P.on('hm-saved', () => P.press({ key: 'run:saved', line: 'Look in my LinkedIn saved list', agent: 'find', chrome: true }), { writes: true });

/* the search chat, with his question in its box */
function ask(question) { chat('search', '', String(question || '').trim()); }
P.on('hm-ask', () => { const b = boxState(); ask(b.text); });
P.on('hm-ask-search', () => ask(''));

/* ---------- the rows of Home: what it is in one small word, the main lines, then one button and quiet words ----------
   A row that holds a state carries the 3 px edge of that state (o.state: you, claude, done, bad), and its small word takes that colour. */
const kindWord = (t, state) => (state ? ui.stateWord(t, state) : `<span class="hm-kind">${esc(t)}</span>`);
const row = o => `<li class="row${o.cls ? ' ' + o.cls : ''}${o.state ? ' ' + ui.edge(o.state) : ''}"${o.k ? ` data-k="hm-${esc(o.k)}"` : ''}>` +
  `<div class="row-kind">${o.kind || ''}</div>` +
  `<div class="row-main">${o.title ? `<div class="row-title">${o.title}</div>` : ''}${o.sub ? `<div class="row-sub">${o.sub}</div>` : ''}${o.main || ''}</div>` +
  (o.act ? `<div class="row-act">${o.act}</div>` : '') + (o.below ? `<div class="below">${o.below}</div>` : '') + `</li>`;
const count = t => `<strong class="num">${esc(t)}</strong>`;
/* the state of a press as the store reads it (P.pressState, a press of P.work()), with Undo on its own document */
const TONE = { done: 'good', failed: 'bad', refused: 'bad', cut: 'bad', running: '' };
function tagOf(st, id) {
  st = obj(st);
  if (!st.tag) return st.bad && st.line ? `<span class="state"><span class="word bad">${esc(st.line)}</span></span>` : '';
  const tone = TONE[st.state] == null ? 'muted' : TONE[st.state];
  const word = `<span class="word${tone ? ' ' + tone : ''}">${esc(st.tag)}${st.line ? '.' : ''}</span>`;
  return `<span class="state"><span class="state-say">${word}${st.line ? ` <span class="cap">${esc(stop(st.line))}</span>` : ''}</span>${st.undo && id ? ui.quiet('Undo', 'undo', { key: id }) : ''}</span>`;
}
/* the edge of a row whose own press waits for Claude, or that waits on him */
const edgeOf = key => { const p = key ? P.pressed(key) : null; return !p ? 'you' : p.state === 'failed' || p.state === 'refused' ? 'bad' : p.state === 'done' || p.state === 'applied' ? 'done' : p.state === 'told' ? 'you' : 'claude'; };
/* the filters of a stored step, with the counts as his presses left them */
function filtersOf(s, list) {
  const fs = arr(obj(s).filters).map(f => ({ key: f.key, label: f.label, n: P.n(f.key) == null ? f.n : P.n(f.key) })).filter(f => f.n > 0);
  return fs.length ? ui.filters(fs, null, 'hm-list', { list }) : '';
}
P.on('hm-list', d => { if (P.provided('openList')) P.call('openList', d.list, d.key); else P.go('applications', d.list); });
/* Go through opens the walk. Where nothing on the list is left for him it opens the list alone. */
P.on('hm-walk', d => {
  const list = d.list || 'decide';
  P.go('applications', list);
  if (d.open !== 'list' && P.provided('openWalk')) P.call('openWalk', list);
});
/* up to three companies, each named once, then how many roles are left */
function namesOf(ids) {
  const names = uniq(ids.map(id => obj(P.role(id)).co).filter(Boolean)).slice(0, 3), more = ids.length - names.length;
  if (more > 0 && names.length) return `${names.join(', ')} and ${more} more`;
  return names.length < 2 ? names.join('') : names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1];
}

/* ----- each kind of step as its parts: { word, head, sub, main, act, under, below, key }. weight is main in the first block, else outline. ----- */
/* an interview: Prepare me or Debrief by the day of its round and the reader's clock (P.roomStep, ruling 21), else What happened on
   its record. The build's label stands while its step is the one of today. */
function interviewParts(s, weight) {
  const id = String(s.id), off = P.roomOff(id), day = off ? '' : obj(s.when).day, later = P.roomLater(id), act = P.roomStep(day, s.action, id), own = act === s.action;
  /* a round he added whose words name a day holds the step until the next build (P.roomLater), and the head names no day. A round they
     cancelled or moved holds none either: its line says so, as the build writes it, and What happened leads (C2 of T27). A room the build
     read as off that has a round added since drops that line, which no longer holds. */
  const head = later || off ? `Interview with ${s.co}.` : act === 'debrief' ? `How did ${s.co} go?` : `Interview with ${s.co}${day ? ' ' + P.near(day) : ''}.`;
  const sub = off || (later && (builtOff(id) || P.roomCancelled(id)) ? '' : s.line);
  if (!act) return { word: 'Interview', head, sub, act: `<a class="btn${weight === 'main' ? ' main' : ''}" href="${esc(P.href('interviews', 'open', 'role-' + id))}">${esc((!later && !off && s.button) || 'What happened')}</a>`,
    under: later ? `<p class="cap">${esc(later)}</p>` : '' };
  const key = act + ':' + id, p = P.pressed(key), box = 'prep-words:' + id;
  let html = ui.pressButton({ label: (own && s.button) || (act === 'debrief' ? 'Debrief' : 'Prepare me'), act: 'hm-coach', kind: weight, key, data: { id, kind: act } }), under = '';
  if (!p) {
    const open = my.wordsOpen || !!P.kept(box), ph = act === 'debrief' ? 'How did it go?' : 'Paste what they sent you';
    const name = act === 'debrief' ? 'Debrief' : 'Prepare me';
    /* the box has no Save of its own: its words go with the button above, and the box says so. News that is no debrief or prep (a
       cancelled call, a rejection) goes in What happened, one tap away, since this card holds no More (12 Nov). The two quiet words
       share one line, so on a phone neither lies over the other. */
    html += `<span class="hm-pair">${ui.quiet('Add your words', 'hm-words', { 'aria-expanded': String(open) })}${ui.quiet('What happened', 'hm-what', { id })}</span>`;
    under = (open ? `<textarea class="hm-words" data-keep="${esc(box)}" rows="2" aria-label="${esc(ph)}" placeholder="${esc(ph)}"></textarea><p class="cap">${name} takes these words. Something else happened? Press What happened.</p>` : '') +
      (act === 'debrief' ? '<p class="cap">Debrief gives you what went well, what to fix, and adds it to your prep.</p>' : '');
  } else {
    if (p.state === 'done') html += `<a class="linkbtn hm-see" href="${esc(P.href('interviews', 'open', 'role-' + id))}">${esc((own && s.buttonAfter) || 'See it')}</a>`;
    under = (p.words ? `<div class="said hm-said">${esc(p.words)}</div>` : '') + ui.howRun(key);
  }
  return { word: 'Interview', head, sub: s.line, act: html, under, key };
}
/* the room the build read as off: left with no round on once they cancelled or moved one (page_data, PD.interviews) */
const builtOff = id => !!obj(arr(obj(PD.interviews).open).find(x => x && String(x.id) === String(id))).off;
/* more: words a card gives the press, after his own in the box */
function coach(id, kind, more) {
  id = String(id);
  const s = steps('interview').find(x => String(x.id) === id), r = P.role(id), co = obj(s).co || obj(r).co;
  if (!co || P.pressed(kind + ':' + id)) return;
  my.wordsOpen = false;
  const words = [P.kept('prep-words:' + id).trim(), String(more || '').trim()].filter(Boolean).join('\n\n');
  P.press({ key: kind + ':' + id, line: (kind === 'debrief' ? 'Debrief ' : 'Prepare me for ') + co, agent: 'coach', words: words || undefined });
}
/* A card whose press takes words (its button's take) puts the card's words in the box of that press, the room's one box (prep-words:<id>,
   which Home, Interviews and the record read), and opens the room on Interviews with the box in sight. He reads them there and presses
   himself, so the tap writes nothing (old row 3184). Words he typed in that box before stay, with the card's after them. A role with no
   room on Interviews has no box in sight, so it gives false and its press goes at once, with the card's words in its notes. */
function toBox(id, words) {
  id = String(id);
  if (!arr(obj(PD.interviews).open).some(x => x && String(x.id) === id)) return false;
  const key = 'prep-words:' + id, had = P.kept(key).trim(), add = String(words || '').trim();
  if (add && !had.includes(add)) P.keep(key, had ? `${had}\n\n${add}` : add);
  P.go('interviews', 'open');
  const card = Array.from(document.querySelectorAll('#view .iv-card')).find(x => x.getAttribute('data-id') === 'iv-' + id);
  const box = card ? card.querySelector('textarea[data-keep]') : null;
  if (box) { if (box.scrollIntoView) box.scrollIntoView({ block: 'center' }); box.focus({ preventScroll: true }); }
  return true;
}
P.on('hm-coach', d => coach(d.id, d.kind === 'debrief' ? 'debrief' : 'prep'), { writes: true });
/* Prepare me from a list, a record or an advice card: the same one press, with the words the box holds. The card's own button (data card)
   reads its words and take: with take its words go into the room's box and the tap writes nothing (toBox), else they go with the press. */
P.on('hm-prep-open', d => {
  const id = d.id != null && d.id !== '' ? d.id : obj(steps('interview')[0]).id;
  if (id == null) return;
  if (P.chat && typeof P.chat.isOpen === 'function' && P.chat.isOpen()) P.chat.close();
  const b = obj(obj(d.card != null ? cardOf(d.card) : null).button);
  if (b.take && toBox(id, b.words)) return;
  coach(id, 'prep', b.words);
}, { writes: true });
/* What happened beside the box: the room's card on Interviews with its answers open and the same box, so the words he typed here go
   with the answer he picks and leave the box when he saves (review of 12 Nov: a link to the record left them in Prepare me's box, and
   the record kept What happened under More). A role with no card on Interviews opens its record at What happened. */
P.on('hm-what', d => {
  const id = String(d.id);
  my.wordsOpen = false;
  if (!(P.provided('openWhat') && P.call('openWhat', id))) P.call('openRole', id, 'what');
});
P.on('hm-words', () => {
  my.wordsOpen = !my.wordsOpen;
  P.render();
  const box = my.wordsOpen ? document.querySelector('#view .hm-words') : null;
  if (box) box.focus({ preventScroll: true });
});

/* a reply that is his to answer: Draft my answer opens the chat of the role, I answered already writes What happened */
const shortCo = co => String(co || '').replace(/\s*\(.*$/, '') || String(co || '');
function replyParts(s, weight) {
  const id = String(s.id), r = obj(P.role(id)), co = s.co || r.co || '';
  const key = ['answered:' + id, 'what:' + id].find(k => P.pressed(k)) || '';
  const act = key ? ''
    : ui.button(s.button || 'Draft my answer', 'hm-reply', weight, { id }) + ui.quiet('I answered already', 'hm-replied', { id, how: 'answered' }) +
      ui.more([{ label: 'I will not answer', act: 'hm-replied', data: { id, how: 'closed' } }], { title: shortCo(co), sub: s.role || r.role || '' });
  return { word: 'Reply', head: `<strong>${esc(co)}</strong>`, headHtml: true, lead: 'A reply to answer.', fsub: [co, s.line].filter(Boolean).map(stop).join(' '), sub: s.line, act,
    tag: key ? ui.pressTag(key) : '', key: key || 'answered:' + id, wide: true };
}
P.on('hm-reply', d => { if (!chat('role', d.id, 'Draft my answer') && P.provided('openReply')) P.call('openReply', d.id); });
P.on('hm-replied', d => {
  const r = P.role(d.id);
  if (!r) return;
  if (d.how === 'closed') P.press({ key: 'what:' + r.id, what: 'WITHDRAWN', line: `What happened at ${shortCo(r.co)}: ${P.store.whatWord('WITHDRAWN')}` });
  else P.press({ key: 'answered:' + r.id, line: `What happened at ${shortCo(r.co)}: ${P.store.whatWord('ANSWERED')}` });
}, { writes: true });

/* an open decision: the plain question with its two answers and a box for his own words (core.js draws it and saves answer:<id>).
   An answer saved before this sitting shows the question with its tag and the quiet word Change. A decision that holds an answer
   no longer waits on him (ruling 23, P.decisionOpen): it waits for Claude while its answer waits, and is done once applied, so it is
   never the first block and its row takes that edge. */
function decisionParts(s) {
  const id = String(s.id), q = arr(PD.questions).find(x => x && String(x.id) === id) || { id, question: s.line, answers: s.answers };
  const key = 'answer:' + id, now = P.presses().some(p => p.key === key), before = !now && !my.change[id] ? P.saved(key) : null;
  const main = before
    ? `<div class="ask answered"><p class="ask-q"><strong>${esc(q.question || s.line)}</strong></p><p class="ask-drawn">${ui.stateTag(before)}${ui.quiet('Change', 'hm-call-change', { id })}</p></div>`
    : ui.ask(q, { changes: true });
  const state = P.decisionOpen(id) ? 'you' : obj(P.saved(key)).state === 'saved' ? 'claude' : 'done';
  return { word: 'Your decision', main, key, wide: true, state };
}
P.on('hm-call-change', d => { my.change[String(d.id)] = true; P.render(); });

/* a mail to place: Which role is this?, one button for each likely role, labelled with its company (store map row 14), and one more
   answer always, None of these, or Not about a role of mine when the page holds none of its roles: the press mail-none (day-4 of the
   check of T27 session 5). The head is the model's plain clause, and the subject with no address and the mail's own sentence stand
   under it (day-2 of T27 session 4) */
function mailParts(s, weight) {
  const m = obj(arr(H().toPlace).find(x => x && String(x.id) === String(s.id))), mail = String(s.id);
  const states = P.mailPicks(s), ids = states.map(x => x.id).filter(Boolean), placed = P.mailPicked(s);
  const twice = co => ids.filter(i => obj(P.role(i)).co === co).length > 1;
  let pick;
  if (placed) pick = `<div class="hm-pick"><span>${esc(placed.id ? obj(P.role(placed.id)).co : 'Not about one of your roles')}</span>${tagOf(placed.st, placed.st.id)}</div>`;
  else pick = (ids.length ? '' : `<p class="cap">${esc('None of your roles reads as the one this mail is about.')}</p>`) +
    `<div class="btns hm-pick">${ids.map(id => { const r = obj(P.role(id)); return ui.act(twice(r.co) ? `${r.co}, ${r.role}` : r.co, s.action || 'mail-row', { mail, row: id }, 'outline'); }).join('')}` +
    `${ui.act(ids.length ? 'None of these' : 'Not about a role of mine', 'mail-none', { mail }, 'outline')}</div>` +
    states.filter(x => x.st.bad).map(x => `<p class="cap">${esc(x.st.line)}</p>`).slice(0, 1).join('');
  return { word: 'Mail', head: esc(s.line || m.line || 'A mail to place'), headHtml: true, lead: stop(s.line || 'A mail to place'), sub: [stop(m.subject || ''), m.said ? `"${m.said}"` : ''].filter(Boolean).join(' '),
    main: `<p class="hm-q">${esc(s.button || 'Which role is this?')}</p>${pick}`, state: placed ? 'claude' : 'you', wide: true };
}

/* a mail held on a role they talk with him about, a cancel, a move or what may be a no (reviewer finding 5 of T27 session 2, and the
   recheck of 13 Nov), or on a role he ended after it went out, an invite, a cancel or a note that may bring it back (T27 session 3): the
   mail read writes nothing, so Home names it, and its one button opens the role's record, where he says what happened.
   A cancel on a room the tracker takes it on has pick, the answer They cancelled or moved it, and an invite on a role he ended has pick
   An interview invite: its button What happened opens What happened with that answer picked, on the room's card on Interviews or else on
   its record, and nothing is written until he presses Save. Where the role no longer takes it, as after his cancel of this sitting or on a
   role closed before it went out, the button opens the role as before. Once he said what happened here the
   step shows that press with its Undo, and P.mailOpen, the header's rule, no longer reads it his. Its subject, with no address, stands
   under its clause (day-2 of T27 session 4). Its kind is heldmail, since the class hm-held already marks a link he pressed in the box */
const heldKey = id => P.heldKey(id);
function heldParts(s, weight) {
  const id = String(s.id);
  if (!P.role(id)) return null;
  const key = heldKey(id), pick = s.pick && s.pickLabel && P.store.fitsFrom('what', id, s.pickLabel) ? String(s.pickLabel) : '';
  const act = key ? '' : pick ? ui.button('What happened', 'hm-held-what', weight, { id, pick }) : ui.button((!s.pick && s.button) || 'Open the role', 'open-role', weight, { id });
  return { word: s.tag || 'Mail', head: esc(s.line || ''), headHtml: true, lead: stop(s.line || ''), sub: [stop(s.subject || ''), s.role ? stop(`${s.co}, ${s.role}`) : ''].filter(Boolean).join(' '),
    act, tag: key ? ui.pressTag(key) : '', key, wide: true, state: P.mailOpen(s) ? 'you' : edgeOf(key) };
}
P.on('hm-held-what', d => {
  const id = String(d.id), pick = String(d.pick || '');
  my.wordsOpen = false;
  if (!(P.provided('openWhat') && P.call('openWhat', id, pick))) P.call('openRole', id, 'what', '', pick);
});

/* roles to send: the built roles of the data that can go in (a held role is not among them), while his presses leave them on To send */
function sendParts(s, weight) {
  const ids = arr(s.ids).map(String), n = ids.length ? ids.filter(id => P.stageNow(id) === 'send').length : (s.n || 0);
  if (!n) return null;
  return { word: 'To send', head: `${count(P.plural(n, 'role'))} ready to send`, headHtml: true, lead: `${P.plural(n, 'built role')} ${verb(n, 'is', 'are')} ready to send.`,
    act: ui.go(s.button || 'Open To send', 'applications', 'send', weight) };
}
/* roles to decide: the ones that hold no press are his, the others wait for Claude to judge. When all of them wait the row is Claude's. */
function decideParts(s, weight) {
  const d = P.waits().find(w => w.kind === 'decide'), n = d ? d.n : P.n('decide') == null ? (s.n || 0) : 0, left = d ? (d.left == null ? d.n : d.left) : n, wait = n - left;
  if (!n) return null;
  const shown = left || n;
  return { word: 'To decide', head: `${count(P.plural(shown, 'role'))} to decide`, headHtml: true, lead: `${P.plural(shown, 'role')} to decide.`,
    sub: !left ? `${n === 1 ? 'It waits' : `All ${n} wait`} for Claude to judge.` : wait > 0 ? `The other ${wait} ${verb(wait, 'waits', 'wait')} for Claude to judge.` : '',
    act: left ? ui.button(s.button || 'Go through', 'hm-walk', weight, { list: 'decide' }) : ui.button('Open To decide', 'hm-walk', 'quiet', { list: 'decide', open: 'list' }),
    below: filtersOf(s, 'decide'), state: left ? 'you' : 'claude' };
}
/* roles to pick for a build: Build these builds Claude's picks that can still be built, at most 12 in one build.
   A gambling role his values hold back is left out with the one line of the store (P.store.leftOut, ruling 20): on ask it is built
   from its record after his yes there, on never the runner refuses it, and on Go ahead but tell me it goes in like any role. */
function buildable(ids) {
  ids = uniq(arr(ids).map(String)).filter(id => P.role(id));
  const fit = ids.filter(id => !!(P.store && typeof P.store.fits === 'function' && P.store.fits('build', id)));
  const out = P.store.leftOut(fit);
  return { ids, free: out.free, gamble: out.held, line: out.line };
}
function pressBuild(key, b) {
  const n = Math.min(b.free.length, MAX());
  return P.press({ key, covers: b.free.map(id => 'build:' + id), agent: 'build', line: k => `Build ${P.plural(k, 'role')}`,
    note: b.line ? `Build ${P.plural(n, 'role')}. Waiting for Claude. ${b.line}` : undefined });
}
function buildParts(s, weight) {
  const n = P.n('build') == null ? (s.n || 0) : P.n('build');
  if (!n) return null;
  const b = buildable(s.ids), own = my.stepKey && P.pressed(my.stepKey) ? my.stepKey : '';
  const wait = P.pending('build', 'build');
  let act = '';
  if (b.free.length) act = ui.button(`Build these ${Math.min(b.free.length, MAX())}`, 'hm-build-step', weight);
  if (!b.free.length && !own && b.ids.length && wait) act += `<span class="state">${ui.stateWord('Waiting for Claude', 'claude')}</span>`;
  act += ui.go(s.button || 'Pick roles', 'applications', 'build');
  const picks = b.free.length ? `Claude's picks: ${namesOf(b.free)}.` : '';
  return { word: 'To build', head: `${count(P.plural(n, 'role'))} to build`, headHtml: true, lead: `${P.plural(n, 'role')} to build.`,
    sub: [picks, wait ? `${wait} ${verb(wait, 'waits', 'wait')} for Claude to build.` : ''].filter(Boolean).join(' '), act, below: filtersOf(s, 'build'),
    tag: own ? ui.pressTag(own) : '', state: own ? 'claude' : '', key: own, wide: true };
}
P.on('hm-build-step', () => {
  const s = steps('build')[0], b = buildable(obj(s).ids);
  if (!b.free.length) { P.note(b.line || 'Nothing new to build. Claude already has these roles.'); return; }
  const key = 'build:step:' + (++my.n);
  if (pressBuild(key, b)) my.stepKey = key;
}, { writes: true });

/* a setup step: Set it up for me where its card has a timer job, else I did it. The label follows what hm-setup does, so a timer step
   with no job, which no timer can be made from, says I did it. A card that names a press offers that press as its one button, under
   the key Settings, Setup gives it, so the two show one state, with the box of the switch it needs (K5 of T27 session 5). While that
   box is Not set yet and no change of his asks for a value, the press stays off with the line of what it waits for (boxFirst of
   s-settings.js), since no run can do it (the breaker of T27 session 5). */
const timerOf = s => s.action === 'make-timer' && !!s.job;
function setupParts(s, weight) {
  const id = String(s.id), key = 'setup:' + id, p = P.pressed(key), again = !p || p.state === 'told' || p.state === 'unchanged';
  const pr = obj(s.press), pk = String(pr.key || '');
  if (pk && P.store && typeof P.store.docsOf === 'function' && P.store.docsOf({ key: pk })) {
    const wait = P.provided('boxFirst') ? P.call('boxFirst', s.box) : '';
    return { word: s.tag || 'Setup', head: esc(s.line || ''), headHtml: true, lead: stop(s.line || ''), key: P.pressed(pk) ? pk : '', wide: true,
      act: ui.pressButton({ label: pr.label, act: 'hm-step-press', kind: weight, key: pk, data: { line: pr.label, agent: pr.agent || '', disabled: !!wait } }),
      under: wait ? `<p class="cap">${esc(wait)}</p>` : ui.howRun(pk), below: P.provided('switchBox') ? P.call('switchBox', s.box, 'hm-' + id) : '' };
  }
  const label = timerOf(s) ? s.button || 'Set it up for me' : s.action === 'make-timer' ? 'I did it' : s.button || 'I did it';
  const act = ui.button(label, 'hm-setup', weight, again ? { id } : { id, disabled: true });
  return { word: s.tag || 'Setup', head: esc(s.line || ''), headHtml: true, lead: stop(s.line || ''), act, tag: p ? ui.stateTag(p) : '', key: p ? key : '',
    state: again ? 'you' : edgeOf(key), wide: !!p };
}
P.on('hm-step-press', d => P.press({ key: d.key, line: d.line, agent: d.agent }), { writes: true });
P.on('hm-setup', d => {
  const s = steps('setup').find(x => String(x.id) === String(d.id));
  if (!s) return;
  const key = 'setup:' + s.id;
  if (timerOf(s)) P.press({ key, line: `Set it up for me: ${bare(s.line)}` });
  else P.save({ key, value: 'did', line: bare(s.line) || 'A setup step' });
}, { writes: true });

/* facts a form asked for, from P.waits() */
function factsParts(f, weight) {
  return { word: 'Facts', head: `${count(P.plural(f.n, 'fact'))} to fill in`, headHtml: true, lead: `${P.plural(f.n, 'fact')} to fill in.`, act: ui.go('Fill in', 'profile', 'questions', weight) };
}

/* the first step of a page with no role yet (page_data START_LINE, K4 of T27 session 5): a button that takes him to Add or ask, and Find
   roles now, the press Finding roles holds on Controls (PD.settings.controls findRun), under the same key, so both show one state */
const findNow = () => arr(obj(arr(obj(PD.settings).controls).find(x => obj(x).key === 'findRun')).presses).find(x => x && x.key === 'run:find')
  || { key: 'run:find', label: 'Find roles now', agent: 'find' };
function startParts(s, weight) {
  const f = findNow(), p = P.pressed(f.key);
  const act = ui.button(s.button || 'Paste a job link', 'hm-start-box', weight) + ui.pressButton({ label: f.label, act: 'hm-start-find', kind: 'outline', key: f.key });
  return { word: s.tag || 'Start', head: esc(s.line || ''), headHtml: true, lead: stop(s.line || ''), act, under: ui.howRun(f.key), key: p ? f.key : '', state: 'you' };
}
P.on('hm-start-box', () => {
  const box = document.querySelector(`#view .hm-box input[data-keep="${BOX}"]`);
  if (box) { box.focus(); box.scrollIntoView({ block: 'center' }); }
});
P.on('hm-start-find', () => { const f = findNow(); P.press({ key: f.key, line: f.label, agent: f.agent || 'find' }); });

const PARTS = { start: startParts, interview: interviewParts, heldmail: heldParts, reply: replyParts, decision: decisionParts, mail: mailParts, send: sendParts, decide: decideParts, build: buildParts, setup: setupParts };
/* the kinds that wait on him and so may be the first block. Roles to build, a setup step and the agents row are his when he wants. */
const FIRST = ['start', 'interview', 'heldmail', 'reply', 'decision', 'mail', 'send', 'decide', 'facts'];
/* every step of PD.home with its parts, in the order the data gives, and the facts after the roles to decide */
function allSteps(weightOf) {
  const out = [];
  for (const s of steps()) {
    const f = PARTS[s.kind];
    const x = f ? f(s, weightOf(s)) : null;
    if (x) out.push(Object.assign({ kind: s.kind, id: stepId(s) }, x));
    if (s.kind === 'decide' || s.kind === 'build') {
      const facts = P.waits().find(w => w.kind === 'questions');
      if (facts && !out.some(o => o.kind === 'facts')) out.push(Object.assign({ kind: 'facts', id: 'facts' }, factsParts(facts, weightOf({ kind: 'facts' }))));
    }
  }
  const facts = P.waits().find(w => w.kind === 'questions');
  if (facts && !out.some(o => o.kind === 'facts')) out.push(Object.assign({ kind: 'facts', id: 'facts' }, factsParts(facts, weightOf({ kind: 'facts' }))));
  return out;
}

/* ---------- the first block: the one thing to land on, with the one solid button of Home ---------- */
const lead = t => `<p class="lead-line">${esc(t)}</p>`;
const firstSub = t => (t ? `<p class="hm-first-sub">${esc(t)}</p>` : '');
const firstAct = html => (html ? `<div class="hm-first-act">${html}</div>` : '');
function firstBlock(x) {
  if (!x) return `<section class="hm-first" aria-label="First">${lead(obj(PD.header).none || 'Nothing waits on you.')}</section>`;
  const head = x.kind === 'decision' ? lead('Your decision') + `<div class="card hm-first-ask ${ui.edge('you')}">${x.main}</div>`
    : lead(x.lead || x.head) + firstSub(x.fsub != null ? x.fsub : x.sub) + (x.kind === 'mail' ? x.main : '');
  return `<section class="hm-first" aria-label="First">${head}${firstAct((x.act || '') + (x.tag || ''))}${x.under || ''}${x.below || ''}</section>`;
}
const stepRow = x => row({ k: `${x.kind}-${x.id}`, cls: `hm-step hm-${x.kind}${x.wide ? ' hm-wide' : ''}`, state: x.state != null ? x.state : edgeOf(x.key),
  kind: kindWord(x.word, x.state != null ? x.state : edgeOf(x.key)), title: x.kind === 'decision' ? '' : x.headHtml ? x.head : esc(x.head || ''),
  sub: x.sub ? esc(x.sub) : '', main: (x.kind === 'decision' || x.kind === 'mail' ? x.main : '') + (x.tag ? `<div class="hm-tag">${x.tag}</div>` : '') + (x.under || ''),
  act: x.act, below: x.below });

/* ---------- his agents, as one row: who is late and who needs setup, with the door to Claude's work ---------- */
const listAnd = l => (l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' and ' + l[l.length - 1]);
function agentsRow() {
  const a = P.provided('agentsNeed') ? obj(P.call('agentsNeed')) : {}, n = a.n || 0;
  if (!n) return '';
  const late = arr(a.late), setup = arr(a.setup);
  const say = [late.length ? `${listAnd(late)} ${verb(late.length, 'is', 'are')} late.` : '', setup.length ? `${listAnd(setup)} ${verb(setup.length, 'needs', 'need')} setup.` : ''].filter(Boolean).join(' ');
  return row({ k: 'agents', state: 'you', kind: kindWord('Agents', 'you'), title: `<span>${count(P.plural(n, 'agent'))} ${verb(n, 'needs', 'need')} a look</span>`, sub: esc(say),
    act: ui.go('Open', 'home', 'work', 'outline') });
}

/* ---------- the path of a role with his counts, each a door to its list ---------- */
const homePath = o => ui.path({ cap: o && o.cap != null ? o.cap : 'Where your search stands', label: 'Where your search stands', steps: P.pathSteps() });
P.provide('searchPath', o => homePath(o));

/* ---------- Advice: up to three cards, each with its one button and Hide for good ---------- */
/* hidden: his tap of this sitting, while its save is not refused, or a save that waits or went in */
function hidden(id) {
  const st = obj(P.saveState('advice', id));
  return (P.kept('hide:' + id) === '1' && !st.bad) || st.state === 'waiting' || st.state === 'applied';
}
const ADV_KEY = { prepare: b => 'prep:' + b.id, debrief: b => 'debrief:' + b.id, judge: b => 'judge:' + b.id, 'build-part': b => 'part:' + b.id, send: b => 'send:' + b.id, 'read-mail': () => 'run:mail' };
function adviceButton(c) {
  const b = obj(c.button), id = String(c.id);
  if (b.kind === 'build') {
    const s = buildable(arr(obj(obj(PD.sets)[b.set || id]).ids)), own = my.cardKey[id] && P.pressed(my.cardKey[id]) ? my.cardKey[id] : '';
    const n = Math.min(s.free.length, MAX());
    const btn = s.free.length ? ui.button(s.free.length < s.ids.length ? `Build the ${n} left` : b.label || `Build these ${n}`, 'hm-build-set', 'outline', { set: b.set || '', card: id }) : '';
    if (own) return btn + ui.pressTag(own);
    if (btn) return btn;
    return s.ids.some(x => obj(P.pressed('build:' + x)).state === 'waiting') ? `<span class="state">${ui.stateWord('Waiting for Claude', 'claude')}</span>${ui.go('See them', 'home', 'work')}` : '';
  }
  if (b.kind === 'goes' && b.tab) return ui.go(b.label || 'Open', b.tab, b.section, 'outline');
  const k = ADV_KEY[b.kind];
  if (!k || (b.kind !== 'read-mail' && b.id == null)) return '';
  if (b.kind === 'read-mail' && P.mailWaits()) return '';   /* the mail read cannot run yet: the card says why in place of the button */
  const key = k(b);
  if (b.kind === 'prepare') {
    const st = steps('interview').find(x => String(x.id) === String(b.id));
    if (st && P.roomStep(obj(st.when).day, st.action, st.id) !== 'prep' && !P.pressed(key)) return '';
    return ui.pressButton({ label: b.label || 'Prepare me', act: 'hm-prep-open', kind: 'outline', key, data: { id: b.id, card: id } });
  }
  return ui.pressButton({ label: b.label || 'Do it', act: 'hm-adv', kind: 'outline', key, data: { card: id }, mark: b.kind === 'send' ? 'Needs Chrome' : '' });
}
/* a card's words are Claude's free text (ruling 3 of the page lead): the plain steps only, never the word pairs, so they keep
   the words Claude wrote, as his profile does (13 Nov) */
const freeText = t => (typeof P.reword === 'function' && typeof P.reword.plain === 'function' ? P.reword.plain(String(t == null ? '' : t)) : String(t == null ? '' : t));
function adviceCard(c, o) {
  const open = !!my.why[c.id], w = obj(c.why), b = obj(c.button), btn = adviceButton(c);
  const key = b.kind === 'build' ? my.cardKey[c.id] || '' : ADV_KEY[b.kind] ? ADV_KEY[b.kind](b) : '';
  const over = [obj(o).topic === false ? '' : c.topic].filter(Boolean).map(t => `<span>${esc(t)}</span>`).join('');
  return `<div class="${obj(o).card === false ? '' : 'card '}hm-adv" data-k="adv-${esc(c.id)}">${over ? `<p class="cap hm-adv-over">${over}</p>` : ''}<h3>${esc(freeText(c.title))}</h3>` +
    (btn ? `<div class="btns">${btn}</div>${key ? ui.howRun(key) : ''}` : b.kind === 'read-mail' && P.mailWaits() ? `<p class="cap mail-wait">${esc(P.mailWaits())}</p>` : '') +
    `<div class="hm-adv-foot">${ui.quiet('Why', 'hm-why', { id: c.id, 'aria-expanded': String(open) })}${ui.quiet('Hide for good', 'hm-hide', { id: c.id })}</div>` +
    (open ? `<div class="quote"><p>${esc(freeText(w.figures || ''))}</p>${w.source ? `<p>From: ${esc(freeText(w.source))}</p>` : ''}</div>` : '') + `</div>`;
}
function drawAdvice() {
  const a = obj(H().advice);
  const show = arr(a.show).map(cardOf).filter(c => c && !hidden(c.id)).slice(0, 3);
  if (!show.length) return '';
  const n = cards().filter(c => !hidden(c.id)).length || show.length;
  return ui.sec('Advice', `<div class="card list hm-advice">${show.map(c => adviceCard(c, { card: false })).join('')}</div>`,
    { cap: a.made ? `Made ${P.day(a.made)}.` : '', right: ui.quiet('Ask about my search', 'hm-ask-search') + ui.go(`All ${n} advice cards`, 'profile', 'advice') });
}
P.provide('adviceCard', (c, o) => adviceCard(c, o));
P.on('hm-why', d => { my.why[d.id] = !my.why[d.id]; P.render(); });
/* Hide for good: the card leaves at once, and the save is written when its note leaves. Undo in the note brings it back and writes nothing. */
P.on('hm-hide', d => {
  const id = String(d.id || '');
  if (!id) return;
  P.keep('hide:' + id, '1');
  P.saveAfterNote('advice', id, {}, { note: 'Hidden for good. It does not come back.', onUndo: () => { P.keep('hide:' + id, ''); P.render(); } });
  P.render();
}, { writes: true });
P.on('hm-build-set', d => {
  const id = String(d.card || d.set || ''), set = obj(obj(PD.sets)[d.set || id]), b = buildable(set.ids);
  if (!b.free.length) { P.note(b.line || 'Nothing new to build. Claude already has these roles.'); return; }
  const key = 'build:set:' + id + ':' + (++my.n);
  if (pressBuild(key, b)) my.cardKey[id] = key;
}, { writes: true });
/* the one button of any other card: the press its key stands for */
P.on('hm-adv', d => {
  const c = cardOf(d.card), b = obj(obj(c).button), k = ADV_KEY[b.kind];
  if (!c || !k) return;
  if (b.kind === 'debrief' && b.take && toBox(b.id, b.words)) return;   /* a Debrief that takes words: into the room's box, as Prepare me */
  P.press({ key: k(b), line: b.label || c.title, part: b.part, words: b.words || undefined, chrome: b.kind === 'send' });
}, { writes: true });

/* ---------- what Claude is working on: each press that waits or runs, grouped by its button, a fold over three ---------- */
const pressLine = p => `<div class="row plain hm-wl ${ui.edge(p.state === 'running' || p.state === 'waiting' ? 'claude' : TONE[p.state] === 'bad' ? 'bad' : '')}" data-k="hm-p-${esc(p.id)}">` +
  `<div class="hm-wl-top"><div class="hm-wl-words">${esc(p.title)}</div><div class="hm-wl-state">${tagOf(p, p.id)}</div></div></div>`;
function groupsHtml(w, k) {
  return w.groups.map(g => {
    const lines = `<div class="card list hm-work">${g.presses.map(pressLine).join('')}</div>`;
    return g.fold ? ui.fold(`${g.label} (${g.n})`, lines, { k: `${k}-${g.action}` }) : `<div class="hm-group"><p class="cap hm-gh">${esc(g.label)} (${g.n})</p>${lines}</div>`;
  }).join('');
}
const work = () => { const w = obj(typeof P.work === 'function' ? P.work() : null); return { saves: arr(w.saves), groups: arr(w.groups), open: w.open || 0, done: arr(w.done) }; };
function drawWorking() {
  const w = work();
  if (!w.open && !w.saves.length) return '';
  const saves = w.saves.length ? `<p class="cap hm-saves">${esc(`${P.plural(w.saves.length, 'saved change')} ${verb(w.saves.length, 'waits', 'wait')} for Claude.`)}</p>` : '';
  return ui.sec('Claude is working on', `<div class="hm-block">${groupsHtml(w, 'hm-tg')}${saves}</div>`, { cap: w.open ? P.howRun(false, false, P.timerShare()) : '', right: ui.go("All of Claude's work", 'home', 'work') });
}

/* ---------- section Today ---------- */
/* from 1100 px the view is two columns: the first block and the lists at the left, the box and Advice at the right */
function wide() {
  if (P.phone()) return '';
  const st = document.getElementById('stage'), w = st ? st.clientWidth : window.innerWidth;
  return w >= 1250 ? 'wide' : w >= 1100 ? 'tight' : '';
}
const boxSec = side => ui.sec('Add or ask', `<div class="hm-boxplain">${drawBox({ side })}</div>`);
/* the id a step goes by in the list: its own, else its kind */
const stepId = s => String(s.id == null ? s.kind : s.id);
function drawToday() {
  const cols = wide(), two = !!cols;
  /* the first block: the first step that waits on him, in the order of the data. One that waits for Claude alone is not his. */
  const pick = allSteps(() => 'outline').find(x => FIRST.includes(x.kind) && x.state !== 'claude' && x.state !== 'done') || null;
  const list = allSteps(s => (pick && s.kind === pick.kind && stepId(s) === pick.id ? 'main' : 'outline'));
  const head = pick ? list.find(x => x.kind === pick.kind && x.id === pick.id) : null;
  const rows = list.filter(x => x !== head).map(stepRow).concat([agentsRow()]).filter(Boolean);
  /* with nothing in the first block it says Nothing waits on you., as the header does, so what is left is his when he wants */
  const next = rows.length ? ui.sec(head ? 'Waiting on you' : 'When you want', `<ol class="card list hm-rows">${rows.join('')}</ol>`) : '';
  const top = `<div class="hm-top">${firstBlock(head)}${homePath()}</div>`;
  const advice = drawAdvice(), box = boxSec(two), working = drawWorking();
  const left = top + next + (two ? '' : box) + working + (two ? '' : advice);
  return `<div class="hm-today${two ? ' hm-cols' : ''}${cols === 'tight' ? ' hm-tight' : ''}"><div class="hm-left">${left}</div>${two ? `<div class="hm-right">${box}${advice}</div>` : ''}</div>`;
}

/* ---------- section Claude's work ---------- */
function saveLine(s) {
  return `<div class="row plain hm-wl ${ui.edge('claude')}" data-k="hm-s-${esc(s.kind)}-${esc(s.id)}"><div class="hm-wl-top"><div class="hm-wl-words">${esc([s.what, s.title].filter(Boolean).join(': '))}</div>` +
    `<div class="hm-wl-state">${tagOf({ state: 'waiting', tag: s.tag, line: s.line })}</div></div></div>`;
}
function doneLine(p) {
  return `<li><span>${esc(P.day(String(p.finished || '').slice(0, 10)))}</span><div class="hm-back-main"><span>${esc(p.title)}</span><span class="hm-back-sub">${tagOf(p)}</span></div></li>`;
}
function backLine(b) {
  const w = obj(b.where), bad = b.state === 'failed';
  const where = !w.tab ? '' : w.tab === 'applications' && w.filter ? ui.quiet(w.label || 'See it', 'hm-list', { list: w.section, key: w.filter }) : ui.go(w.label || 'See it', w.tab, w.section);
  return `<li><span>${esc(P.day(b.day))}</span><div class="hm-back-main"><span>${bad ? `${ui.stateWord('Failed.', 'bad')} ` : ''}${esc(b.what)}</span>` +
    (b.how ? `<span class="cap">${esc(b.how)}</span>` : '') +
    `<span class="hm-back-sub">${where}${b.from ? `<span class="mark">${esc(b.from)}</span>` : ''}${b.agent && P.agents[b.agent] ? ui.agentLink(b.agent) : ''}</span></div></li>`;
}
/* when each agent last ran, by the data of the build: the day, Late where it is, and whether a timer runs it */
function freshHtml() {
  const f = obj(H().fresh), keys = Object.keys(f).filter(k => k !== 'late' && obj(f[k]).day);
  const sent = obj(H().lastSent), names = arr(sent.names);
  const lines = keys.map(k => { const a = obj(f[k]); return `<li class="row plain hm-fr"><div class="row-main"><div class="row-title">${ui.agentName(k)}<span class="cap">${esc(`Last ran ${P.day(a.day)}.${a.timer ? ' On a timer.' : ''}`)}</span></div></div>` +
    `${a.late ? `<div class="row-act">${ui.tag('Late', 'warning')}</div>` : ''}</li>`; }).join('');
  const last = sent.day ? `<p class="cap hm-sent">${esc(`Your last application went out on ${P.day(sent.day)}${names.length ? ': ' + listAnd(names) : ''}.`)}</p>` : '';
  return lines || last ? ui.sec('When each agent last ran', (lines ? `<ul class="card list hm-fresh">${lines}</ul>` : '') + last) : '';
}
/* when his saved changes are applied: by the press timer while Apply what you saved rides on it and runs (P.store.applyRuns), else in his next chat */
const savesWhen = () => (P.store && typeof P.store.applyRuns === 'function' && P.store.applyRuns()
  ? `The press timer applies each one at its next run, or your next chat does. ${P.store.chatWaits}` : 'Claude applies each one in your next chat.');
/* Not done yet and Not proven yet (PD.home.notDone and notProven, page_system.not_done and not_proven): what is still open, each with
   where it comes from and its one press, and what no test or run has shown yet, with who can show it. A press that runs says since
   when in place of its button, and one no timer runs says why a chat runs it once it waits (why_chat of live.actions). The first
   FEW of each show and the rest fold behind one line that says how many more, so Home stays short on his rows. */
const FEW = 3, ND_WORD = { task: 'Task', improvement: 'Improvement', again: 'Press' };
const actOf = id => arr(obj(window.LIVE).actions).find(a => a && a.id === id) || {};
const ndOf = k => arr(H().notDone).find(x => x && x.key === k) || null;
function ndLine(x) {
  const a = actOf(x.act), key = String(x.key), press = x.running ? '' : x.button ? ui.pressButton({ label: x.button, act: 'hm-nd', kind: 'outline', key,
    data: { k: key }, mark: a.chrome ? 'Needs Chrome' : '' }) : '';
  const how = ui.howRun(key), why = how && a.why_chat ? `<p class="cap">${esc(a.why_chat)}</p>` : '';
  return row({ k: 'nd-' + key, kind: kindWord(ND_WORD[x.kind] || 'Open'), title: esc(x.title), sub: esc([x.line, x.from].filter(Boolean).map(stop).join(' ')),
    main: `${x.running ? `<p>${ui.stateWord(stop(x.running), 'claude')}</p>` : ''}${x.agent && P.agents[x.agent] ? ui.agentLink(x.agent) : ''}`, act: press, below: how + why });
}
P.on('hm-nd', d => {
  const x = ndOf(d.k);
  if (!x || !x.button) return;
  /* an again line's title names its press already, so its line is that title alone */
  const line = x.kind === 'again' ? x.title : `${x.button}: ${x.title}`;
  P.press(x.kind === 'again' ? { key: x.key, docs: [{ action: x.act, args: obj(x.args), keys: [x.key] }], line, agent: x.agent } : { key: x.key, line, agent: x.agent });
});
const npLine = (x, i) => row({ k: 'np-' + i, kind: kindWord(x.partName || 'A part'), title: esc(stop(x.what)), sub: esc(stop(x.proves)),
  main: x.agent && P.agents[x.agent] ? ui.agentLink(x.agent) : '',
  act: x.card ? ui.go('Open the card', 'settings', 'decisions') : x.task ? ui.go('Open the task', 'settings', 'system') : '' });
function fewSec(title, lines, none, k, cap) {
  if (!lines.length) return ui.sec(title, ui.empty(none));
  const top = lines.slice(0, FEW), rest = lines.slice(FEW);
  return ui.sec(title, `<ol class="card list hm-rows">${top.join('')}</ol>` + (rest.length ? ui.fold(`${rest.length} more`, `<ol class="card list hm-rows">${rest.join('')}</ol>`, { k }) : ''), { cap });
}
/* what Not proven yet is, under its heading while it lists any: a kit's new page read it with no word on what it is (the recheck of T27 session 4) */
const NP_SAYS = 'What no test or run has shown yet about how this system works. None of it is about your search.';
const drawOpen = () => fewSec('Not done yet', arr(H().notDone).filter(x => x && x.key).map(ndLine), 'Nothing is left open.', 'hm-more-nd') +
  fewSec('Not proven yet', arr(H().notProven).filter(x => x && x.what).map(npLine), 'No line of your parts waits to be shown by a test or a run.', 'hm-more-np', NP_SAYS);
/* With nothing waiting, its line says Nothing else waits while a line of Not done yet runs below it, such as a task a chat claimed,
   which has no press here */
function drawWork() {
  const w = work();
  let one;
  if (!w.open && !w.saves.length) one = ui.empty(arr(H().notDone).some(x => x && x.running) ? 'Nothing else waits for Claude.' : 'Nothing waits for Claude.');
  else one = (w.open ? `<div class="hm-block"><div class="hm-head"><h3 class="hm-h">Waiting for Claude (${w.open})</h3><p class="cap">${esc(P.howRun(false, false, P.timerShare()))}</p></div>${groupsHtml(w, 'hm-g')}</div>` : '') +
    (w.saves.length ? `<div class="hm-block"><div class="hm-head"><h3 class="hm-h">Your saved changes (${w.saves.length})</h3><p class="cap">${esc(savesWhen())}</p></div>` +
      `<div class="card list hm-work">${w.saves.map(saveLine).join('')}</div></div>` : '');
  let html = ui.sec("Claude's work", one, { cap: P.phone() ? P.updated() : '' }) + drawOpen();
  /* what came back: what ended since the page was built, then the results of the last 14 days the build read */
  const back = arr(H().cameBack);
  if (w.done.length || back.length) {
    const items = w.done.map(doneLine).concat(back.map(backLine)), top = items.slice(0, 5), rest = items.slice(5);
    html += ui.sec('Done lately', `<div class="card"><ol class="tl hm-back">${top.join('')}</ol>` +
      (rest.length ? ui.fold('Earlier', `<ol class="tl hm-back">${rest.join('')}</ol>`, { k: 'hm-earlier' }) : '') + `</div>`);
  }
  html += freshHtml();
  if (P.provided('agentBlock')) html += `<div class="hm-agents">${P.call('agentBlock') || ''}</div>`;
  return html;
}

P.reg('home', {
  today: drawToday,
  work: { draw: drawWork, count: () => work().open || null },
});
})();
