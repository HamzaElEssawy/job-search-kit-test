/* s-settings.js: Settings (Controls, Setup, Improvements, Your decisions, Your rules, The system) and Insights (Findings, What got replies).
   Agents is in s-agents.js. Reads PD.settings, PD.insights and PD.agents, and of window.LIVE: switches, cards, sendGo, setup, improvements,
   tasks, parts and actions. Every write is one of the store's:
   a switch     P.save('switch', key, { value }) with the value as its file writes it (P.store.fileOf), its state P.saveState('switch', key)
   Titles, Places and Teach it   P.save('part', id, { words, tag }): the lines of the part find tagged Titles or Places, or a part's own words
   a decision   P.save('ruling', id, { choice, words }): the first answer is choice default, the other and his own words are choice words
   a setup tick P.save('setup', id, { done }), which writes his local day as on
   a press      P.press of core.js with a key the store maps (P.store.docsOf): improve:<id>, task:<id> start-task, do:<finding> do-finding,
                build:<role>, run:checks, run:kit, run:mail and run:diagnose, so its tag and its Undo are core.js's. Set it up for me is
                the store's own P.press('make-timer', { job }), read back with P.pressState. */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const esc = P.esc, ui = P.ui, PD = P.d || {};
const obj = x => (x && typeof x === 'object' && !Array.isArray(x)) ? x : {};
const arr = x => (Array.isArray(x) ? x : []);
const LIVE = obj(window.LIVE);
const ST = () => obj(PD.settings);
const byId = (list, id) => arr(list).find(x => x && String(x.id) === String(id)) || null;

const fresh = () => ({ open: {}, box: {}, more: {}, text: {}, change: {}, step: '', n: 0, set: {} });
let my = fresh();
P.onReset(() => { my = fresh(); });
P.on('st-box', d => { my.box[d.k] = !my.box[d.k]; P.render(); });
P.on('st-text', d => { my.text[d.k] = !my.text[d.k]; P.render(); });
P.on('st-more', d => { my.more[d.k] = true; P.render(); });
P.on('st-change', d => { my.change[d.id] = !my.change[d.id]; P.render(); });
/* one press of core.js's form, by a key the store maps, with the line its note and Claude's work show */
P.on('st-press', d => { if (d.key) P.press({ key: d.key, line: d.line || 'Run it', agent: d.agent || '', chrome: d.chrome === 'true' }); });
const press = (label, key, line, agent, o) => ui.pressButton(Object.assign({ label, act: 'st-press', key, data: { line: line || label, agent: agent || '', chrome: !!(o && o.chrome), disabled: !!(o && o.off) } }, o));
const canPress = key => !!(P.store && typeof P.store.docsOf === 'function' && arr(P.store.docsOf({ key })).length);

/* ---------- the state of a saved change, in the words of P.saveState ---------- */
const SAY = { waiting: 'saved', applied: 'applied', unchanged: 'unchanged', refused: 'refused', told: 'told' };
function stateLine(kind, id, box, extra) {
  const st = obj(P.saveState(kind, id, box)), s = SAY[st.state];
  const h = st.bad ? (st.line ? `<span class="word bad">${esc(st.line)}</span>` : '') : s ? ui.stateTag({ state: s, kind: 'save', kept: true, undo: false, said: st.line, word: st.tag, reason: st.line }) : '';
  return h ? `<p class="st-state">${h}${extra || ''}</p>` : '';
}

/* ---------- a switch: the value he sees, its control by its type, the check of a value, its state ---------- */
const SW = new Map(arr(LIVE.switches).filter(s => s && s.key).map(s => [String(s.key), s]));
const sw = k => SW.get(String(k)) || null;
const fileOf = k => (P.store && typeof P.store.fileOf === 'function' ? P.store.fileOf(k) : null);
/* the value a change still asks for, else the one its file holds */
function now(k) {
  const d = obj(P.store && typeof P.store.saved === 'function' ? P.store.saved('switch', k) : null);
  return obj(P.saveState('switch', k)).state === 'waiting' && typeof d.value === 'string' ? d.value : fileOf(k);
}
/* a switch with no value yet (unset, K1 of T27 session 5) while no change asks for another reads Not set yet, and its box opens empty
   with that hint. Its file's text stays in raw, which a change is checked against. The words are P.notSet of core.js, one text with
   the line of a save in store.js and the value a screen gives a switch. */
const NOT_SET = P.notSet, blank = k => !!obj(sw(k)).unset && now(k) === fileOf(k);
/* the line beside a press that needs the box of switch k first, while that box reads Not set yet, else '': Read my mail now with no
   address wrote a press no run can do (the breaker of T27 session 5). The runner says the same words (run_action.box_first). */
const boxFirst = k => { const s = sw(k), n = String(obj(s).label || ''); return s && blank(k) ? `It waits until you save ${n.charAt(0).toLowerCase()}${n.slice(1)}.` : ''; };
P.provide('boxFirst', boxFirst);
const choices = s => arr(s && s.choices).map(c => (Object(c) === c ? c : { value: c })).map(c => ({ value: String(c.value == null ? '' : c.value), label: String(c.label || c.value || '') })).filter(c => c.value);
const items = t => { try { const v = JSON.parse(t); return Array.isArray(v) ? v.map(String) : []; } catch (e) { return []; } };
/* the old page's check of a value before anything is saved (read, BAD): [the text the file takes] or [null, why] */
const BAD = { int: 'A whole number of 0 or more.', float: 'A number of 0 or more.', str: 'One line of text.', list: 'One item a line.' };
function read(s, t) {
  t = String(t == null ? '' : t);
  const ch = choices(s), only = vals => (ch.length && vals.some(v => !ch.some(c => c.value === v)) ? `Only these can be picked: ${ch.map(c => c.label).join(', ')}.` : '');
  if (s.type === 'int') {
    const x = t.trim(), l = s.limits;
    if (!/^[0-9]{1,15}$/.test(x)) return [null, BAD.int];
    return Array.isArray(l) && (+x < l[0] || +x > l[1]) ? [null, `A number from ${l[0]} to ${l[1]}.`] : [String(+x)];
  }
  if (s.type === 'float') return /^[0-9]+(\.[0-9]+)?$/.test(t.trim()) ? [String(+t.trim())] : [null, BAD.float];
  if (s.type === 'str') return /[\r\n]/.test(t) ? [null, BAD.str] : only([t]) ? [null, only([t])] : [t];
  if (s.type === 'list') {
    const ls = t.split('\n').map(x => x.trim()).filter(Boolean), nums = arr(s.raw).length > 0 && arr(s.raw).every(x => typeof x === 'number');
    if (only(ls)) return [null, only(ls)];
    if (nums && !ls.every(x => /^[0-9]+(\.[0-9]+)?$/.test(x))) return [null, BAD.list];
    const why = badList(s, ls);
    return why ? [null, why] : [JSON.stringify(nums ? ls.map(Number) : ls)];
  }
  return [null, 'That value does not fit this switch.'];
}
/* a list of patterns (live.switches regex, keep_one), as the old page's badList. Claude reads a pattern by Python's rules. */
/* A flag such as (?i) at the start is fine, a look-behind of a length that changes is not. */
function badList(s, ls) {
  if (s.keep_one && !ls.length) return s.key === 'replies.cancel_patterns' ? 'This list keeps at least one line, since with none a cancel reads as a rejection.' : 'This list keeps at least one line, since your Gambling and betting value acts on what it marks.';
  for (const x of s.regex ? ls : []) {
    if (/\(\?<[=!](?:[^()\\]|\\.)*[*+?{]/.test(x)) return `This line looks behind by a length that can change, which Claude cannot read: ${x}`;
    try { new RegExp(x.replace(/^\(\?[aiLmsux]+\)/, '')); } catch (e) { return `Claude cannot read this line as words to look for: ${x}`; }
  }
  return '';
}
/* words: [on, off]. inv: the switch reads the other way round, as Pause all, where on means paused. */
/* A switch whose control has its own words keeps them under Show all, as the store says its value. Pause all reads the same way round
   in both places (T27 session 4): drawn on while it pauses, reading Paused, and off, reading Off, while the timers run (INV). */
const OWN = { 'schedule.enabled': ['Paused', 'Off'], 'find.board_location_filter': ['Only my places', 'Everywhere'] };
const INV = new Set(['schedule.enabled']);
const flip = (k, name, words, inv) => { const on = (now(k) === 'true') !== (inv == null ? INV.has(k) : !!inv); return ui.sw((words || OWN[k] || ['On', 'Off'])[on ? 0 : 1], on, 'st-flip', { key: k, 'aria-label': name }); };
const seg = (s, name) => {
  const v = now(s.key), l = s.type === 'list' ? items(v) : [v];
  return `<div class="picks seg" role="group" aria-label="${esc(name)}">${choices(s).map(c => `<button type="button" class="btn" aria-pressed="${l.includes(c.value)}" data-act="st-value" data-key="${esc(s.key)}" data-choice="${esc(c.label)}">${esc(c.label)}</button>`).join('')}</div>`;
};
/* The line beside the Save of a switch's box while it cannot write (P.ui.save): the check's own line while the box does not read as a
   value the switch takes, and an ask for a new one while it holds the value the switch has now, which saves nothing. Nothing once it can
   save, so the line follows his typing in place. */
const NO_CHANGE = { list: 'Change the list, then Save.', one: 'Type a new value, then Save.' };
function valueNeed(s, t) {
  const r = read(s, t);
  return r[0] == null ? r[1] : r[0] === now(s.key) || (blank(s.key) && !t.trim()) ? NO_CHANGE[s.type === 'list' ? 'list' : 'one'] : '';
}
/* the line beside the Save of a box of his words while it is empty: words on a part, and his own answer to a decision */
const WORDS_FIRST = 'Write your words first.', ANSWER_FIRST = 'Write your answer first.';
/* A switch's own control: a flip, its choices, or its value with Change, which opens a box with Save. pk names the place, so a switch
   shown twice (Controls and Show all) opens and checks in each place on its own. */
function editor(s, pk, name) {
  const k = s.key, v = now(k), list = s.type === 'list';
  name = name || s.label || k;
  if (s.type === 'bool') return flip(k, name);
  if (choices(s).length && (s.type === 'str' || list)) return seg(s, name);
  if (!my.open[pk]) return `<span class="btns"><span>${esc(list ? (items(v).length ? P.plural(items(v).length, 'item') : 'None') : blank(k) ? NOT_SET : v == null ? '' : v)}</span>${ui.quiet('Change', 'st-ed', { pk, key: k })}</span>`;
  const box = list ? `<textarea rows="6" data-keep="st-v-${esc(pk)}" aria-label="${esc(name)}, one a line"></textarea><p class="cap">One a line.</p>`
    : `<input type="text"${s.type === 'str' ? '' : ' inputmode="decimal"'}${blank(k) ? ` placeholder="${NOT_SET}"` : ''} data-keep="st-v-${esc(pk)}" data-enter="st-sw-save" data-pk="${esc(pk)}" data-key="${esc(k)}" aria-label="${esc(name)}">`;
  return `<div class="panel st-ed">${box}<div class="btns">${ui.save({ act: 'st-sw-save', data: { pk, key: k }, box: 'st-v-' + pk, check: t => valueNeed(s, t),
    also: ui.quiet('Close', 'st-ed', { pk, key: k }) })}</div></div>`;
}
/* the state under a switch: the line of P.saveState, with Undo while a change asks for another value. A value the check refuses is said
   beside the Save of its box, as he types it (valueNeed). */
function swState(k) {
  const back = obj(P.saveState('switch', k)).state === 'waiting' && now(k) !== fileOf(k) ? ui.quiet('Undo', 'st-back', { key: k }) : '';
  return stateLine('switch', k, undefined, back);
}
const put = (k, v) => { const s = sw(k); return !!s && v != null && P.save('switch', s.key, { value: String(v) }); };
P.on('st-flip', d => put(d.key, now(d.key) === 'true' ? 'false' : 'true'), { writes: true });
P.on('st-back', d => put(d.key, fileOf(d.key)), { writes: true });
/* a choice: the value its label names. A list of choices takes it in or out. A tap on the value it holds now changes nothing. */
P.on('st-value', d => {
  const s = sw(d.key), c = choices(s).find(x => x.label === d.choice || x.value === d.choice);
  if (!c) return;
  const l = items(now(s.key)), v = s.type === 'list' ? JSON.stringify(l.includes(c.value) ? l.filter(x => x !== c.value) : l.concat(c.value)) : c.value;
  if (v !== now(s.key)) put(s.key, v);
}, { writes: true });
P.on('st-ed', d => {
  const o = my.open[d.pk] = !my.open[d.pk], s = sw(d.key);
  if (o && s) P.keep('st-v-' + d.pk, s.type === 'list' ? items(now(d.key)).join('\n') : blank(d.key) ? '' : now(d.key) || '');
  P.render();
});
/* Save of a switch's box: on only while the box reads as a new value the switch takes (valueNeed), so a press writes that value */
P.on('st-sw-save', d => {
  const s = sw(d.key);
  if (!s || valueNeed(s, P.kept('st-v-' + d.pk))) return;
  if (put(s.key, read(s, P.kept('st-v-' + d.pk))[0]) || !obj(P.saveState('switch', s.key)).bad) my.open[d.pk] = false;
  P.render();
}, { writes: true });
/* one row of a switch: its name, what it does, its control and its state. x: a switch of the system list, or { key, name } */
function swRow(x, pk) {
  const s = sw(x.key), name = x.name || (s && s.label) || x.key;
  const ctl = !s || x.locked ? `<span class="btns"><span>${esc(x.value == null ? '' : x.value)}</span>${x.locked ? ui.tag('Fixed', 'quiet') : ''}</span>` : editor(s, pk, name);
  return `<div class="swrow st-sw" data-id="${esc('st-sw-' + pk)}"><div><strong>${esc(name)}</strong>${x.what ? `<span class="cap">${esc(x.what)}</span>` : ''}</div>${ctl}${s && !x.locked ? swState(x.key) : ''}</div>`;
}
/* the box of a switch as Controls draws it, for Home's step of a Setup card that needs one (K5 of T27 session 5) */
P.provide('switchBox', (k, pk) => (sw(k) ? swRow({ key: k }, pk) : ''));

/* ---------- a box of his words on a part: Titles and Places on the part find, Teach it on any part ---------- */
/* The box shows only its own lines (ruling 15): the words P.store.boxWords reads for its tag, with their state. */
function wordsBox(k, part, tag, label, cap) {
  const words = P.store && typeof P.store.boxWords === 'function' ? P.store.boxWords(tag ? 'ctl:' + tag.toLowerCase() : 'teach:part:' + part) || '' : '';
  const line = words || obj(P.saveState('part', part, words)).bad ? stateLine('part', part, words) : '';
  if (!my.box[k]) return `${line}<div class="btns">${ui.quiet(label, 'st-box', { k })}</div>`;
  return `${line}<div class="panel"><label class="field"><span class="cap">${esc(cap)}</span><textarea rows="2" maxlength="4000" data-keep="${esc('st-w-' + k)}" aria-label="${esc(label)}"></textarea></label>` +
    `<div class="btns">${ui.save({ act: 'st-save', data: { k, part, tag: tag || '' }, box: 'st-w-' + k, empty: WORDS_FIRST, also: ui.quiet('Close', 'st-box', { k }) })}</div></div>`;
}
P.on('st-save', d => {
  const w = P.kept('st-w-' + d.k).trim();
  if (w && P.save('part', d.part, { words: w, tag: d.tag || '' })) { my.box[d.k] = false; P.keep('st-w-' + d.k, ''); }
}, { writes: true });

/* ---------- Controls ---------- */
const head = (c, right) => `<div class="st-head st-mid"><div class="st-head-main"><h3>${esc(c.name)}</h3>${c.what ? `<span class="cap">${esc(c.what)}</span>` : ''}${c.note ? `<span class="cap">${esc(c.note)}</span>` : ''}</div>${right ? `<span class="btns">${right}</span>` : ''}</div>`;
const tagList = (l, k, n) => { l = arr(l); const cut = my.more[k] ? l.length : n; return l.length ? `<div class="tags st-tags">${l.slice(0, cut).map(t => ui.tag(t)).join('')}${l.length > cut ? ui.quiet(`${l.length - cut} more`, 'st-more', { k }) : ''}</div>` : '<p class="cap">None.</p>'; };
/* the list switches of a control, each with its own box, under one fold */
const patterns = (c, title) => { const l = arr(c.switches).map(sw).filter(s => s && s.type === 'list'); return l.length ? ui.fold(title, l.map(s => swRow({ key: s.key, name: s.label }, 'p-' + s.key)).join(''), { k: 'st-pat-' + c.key }) : ''; };
function valuesCard(c) {
  const rows = arr(c.sectors).map(x => { const s = sw(x.key); return `<div class="st-sector"><strong>${esc(x.name)}</strong>${s ? seg(s, x.name) + swState(x.key) : ui.tag(x.choice || '', 'quiet')}</div>`; }).join('');
  return `<div class="card" data-id="st-values">${head(c)}${rows}<div class="st-by">${ui.agentLink(['judge', 'build'])}</div></div>`;
}
function titlesCard(c) {
  return `<div class="card" data-id="st-titles">${head(c)}<span class="cap">Keeps</span>${tagList(c.keep, 'keep', 8)}<span class="cap">Drops</span>${tagList(c.drop, 'drop', 8)}` +
    wordsBox('titles', 'find', 'Titles', 'Change, in your words', 'Which title to add or drop, in your words.') + patterns(c, 'Change the words one by one') + `</div>`;
}
function placesCard(c) {
  const f = arr(c.switches).find(k => obj(sw(k)).type === 'bool'), only = c.onlyLabel || 'Only my places', list = arr(c.list);
  return `<div class="card" data-id="st-places">${head(c, f ? flip(f, only, [only, 'Everywhere']) : '')}${f ? swState(f) : ''}` +
    (c.short ? `<p>${esc(c.short)}</p>` : '') + (list.length ? ui.fold(`Every place (${list.length})`, `<div class="tags">${list.map(t => ui.tag(t)).join('')}</div>`, { k: 'st-places' }) : '') +
    [c.remote, c.placesNote].filter(Boolean).map(t => `<p class="cap">${esc(t)}</p>`).join('') +
    (arr(c.usOnly).length ? ui.fold(`Words that mean the US only (${c.usOnly.length})`, `<div class="tags">${c.usOnly.map(t => ui.tag(t)).join('')}</div>`, { k: 'st-us' }) : '') +
    wordsBox('places', 'find', 'Places', 'Change, in your words', 'Which place to add or drop, in your words.') + patterns(c, 'Change the words one by one') + `</div>`;
}
function numberCard(c) {
  const k = arr(c.switches)[0], s = sw(k);
  /* How often the press timer runs offers Set it up for me while the timer waits for its new time (retime), with the line of how */
  const re = obj(c.retime), again = re.job ? `<div class="btns">${timerBtn(re.label, re.job)}</div><p class="cap">${esc(re.line)}</p>` : '';
  return `<div class="card" data-id="${esc('st-' + c.key)}">${head(c, s ? editor(s, 'c-' + c.key, c.name) : esc(c.value || ''))}${s ? swState(k) : ''}${again}</div>`;
}
/* the timers are one card: Pause all first, then a row for each switch of a timer. One rule for every timer switch (T27 session 2): drawn
   on, it reads its on word, and drawn off, Off or Paused. Pause all is drawn on while it pauses, so on it reads Paused and off it reads
   Off, as each timer's own switch reads On and Off, and under Show all its true switch, schedule.enabled, reads the same (OWN, INV).
   Under each timer that runs a job (T27 session 4): its last run (its note), then the missed days, the keep line and what it uses, each
   only when its data holds one: the days and the keep line stand under The press timer once (A5). Pause all has none of these. */
const capLine = (t, cls) => (t ? `<p class="cap ${cls}">${esc(t)}</p>` : '');
/* A card of one press, Run checks, Make a kit or Run the weekly read now, left open for what follows: its name, its press with the line
   of what it uses under it, as each press of Controls has (newcomer-4 of T27 session 5), and how it runs once it waits. No press, no line. */
const pressCard = (id, h, label, key, agent, uses, o) => { const can = canPress(key);
  return `<div class="card" data-id="${id}">${head(h, can ? press(label, key, label, agent, o) : '')}${can ? capLine(uses, 'st-uses') : ''}${ui.howRun(key)}`; };
/* The press timer's agent keeps its own name, since it also runs his presses in a chat, so the link under the timer says the timer
   runs it. One timer read as two before (the check before the merge of T27 session 4). */
const timerBy = c => (c.key === 'presses' ? `<span class="agent-link"><span class="agent-word">${esc(c.name)} runs the agent</span> ${ui.agentName(c.agent)}</span>` : ui.agentLink(c.agent));
function timerRow(c) {
  const k = arr(c.switches)[0], pause = c.key === 'pause';
  const under = pause ? '' : capLine(c.missed, 'st-missed') + capLine(c.keepLine, 'st-keep') + capLine(c.uses, 'st-uses');
  return `<div class="st-trow" data-id="${esc('st-' + c.key)}">${head(c, sw(k) ? flip(k, c.name, null, pause) : '')}${under}${sw(k) ? swState(k) : ''}${c.agent ? `<div class="st-by">${timerBy(c)}</div>` : ''}</div>`;
}
/* a control is drawn on the timers card when its data says it is a timer (page_system TIMERS), never by a guess from its switch */
const isTimer = c => c.timer === true;
/* the foot of the timers card, said once: the facts on his Claude plan, what the daily cap counts, and the press timer's idle runs */
const onceFoot = cs => { const ls = cs.flatMap(c => arr(c.once).concat(c.idle || [])).filter(Boolean); return ls.length ? `<div class="st-once">${ls.map(t => `<p class="cap">${esc(t)}</p>`).join('')}</div>` : ''; };
/* Finding roles: when Find roles runs on its own, then its presses, each with what it uses, and the saved list marked Needs Chrome */
function pressesCard(c) {
  const rows = arr(c.presses).filter(x => x && x.key && canPress(x.key)).map(x => `<div class="st-pr">${ui.pressButton({ label: x.label, act: 'st-press', kind: 'outline', key: x.key,
    data: { line: x.label, agent: x.agent || '', chrome: !!x.chrome }, mark: x.chrome ? 'Needs Chrome' : '' })}${capLine(x.uses, 'st-uses')}${ui.howRun(x.key)}</div>`).join('');
  return `<div class="card" data-id="${esc('st-' + c.key)}">${head(c)}${rows}</div>`;
}
/* Read only: its lines with the value each holds, fixed, with nothing to change */
const fixedCard = c => `<div class="card" data-id="${esc('st-' + c.key)}">${head(c)}${arr(c.switches).map(sw).filter(Boolean).map(s =>
  swRow({ key: s.key, name: s.label, locked: true, value: s.type === 'bool' ? (now(s.key) === 'true' ? 'On' : 'Off') : now(s.key) }, 'f-' + s.key)).join('')}</div>`;
/* Before each form: his answer on the card of Send in Chrome (live.sendGo), as the press reads it */
const answers = (id, ch, said) => `<div class="btns ask-a">${ch.map((t, i) => `<button type="button" class="btn" aria-pressed="${said === t}" data-act="st-rule" data-id="${esc(id)}" data-i="${i}">${esc(t)}</button>`).join('')}</div>`;
/* what he said to a decision: his answer that waits or went in, else the one his card holds. */
/* The card of Send in Chrome reads as live.sendGo reads it, since its ruling may be the card's default text, which is neither answer. */
function saidOf(id, his) {
  const st = obj(P.saveState('ruling', id)).state, d = obj(P.store && P.store.saved('ruling', id)), ch = arr(obj(byId(LIVE.cards, id)).choices).map(String), g = obj(LIVE.sendGo);
  if ((st === 'waiting' || st === 'applied') && d.choice) return d.choice === 'words' ? String(d.words || '') : ch[0] || '';
  return his && String(id) === String(g.card) && ch.length === 2 ? goSaid(g, ch) : String(his || '');
}
const goSaid = (g, ch) => (g.mode === 'press' ? ch[1] : g.mode === 'own' ? String(g.words || '') : ch[0]);
function goCard() {
  const g = obj(LIVE.sendGo), c = byId(LIVE.cards, g.card), ch = arr(c && c.choices).map(String), x = obj(byId(obj(ST().decisions).all, g.card));
  if (ch.length !== 2) return '';
  const said = saidOf(g.card, x.his) || goSaid(g, ch);
  return `<div class="card" data-id="st-go">${head({ name: 'Before each form', what: x.what || x.ask || '' })}${answers(g.card, ch, said)}` +
    `${ch.includes(said) || obj(P.saveState('ruling', g.card)).state !== 'none' ? '' : `<p class="st-said">You said: ${esc(said)}</p>`}${stateLine('ruling', g.card)}<div class="st-by">${ui.agentLink('send')}</div></div>`;
}
const CONTROLS_SAY = 'What Claude may find, build and run for you. Claude applies a change when you start a new chat in your job search folder.';
/* Apply what you saved rides on the press timer (T27 session 2): while it, the press timer and Pause all let it run, a change applies at the
   press timer's next run, so the line says so. A change to his facts or to a part still waits for a chat, which its own row says. */
const applyRuns = () => !!(P.store && typeof P.store.applyRuns === 'function' && P.store.applyRuns());
const controlsSay = () => (applyRuns() ? `What Claude may find, build and run for you. Claude applies a change at the press timer's next run, or when you start a new chat in your job search folder. ${P.store.chatWaits}` : CONTROLS_SAY);
/* Controls in its groups (T27 session 4), in the order the data gives, each under its name: folded on a phone, and on a laptop open while
   the data says so (groupOpen). The timers are one card. Before each form is his answer to a decision, not a switch, so it stands after
   the groups in no fold, in sight at both widths as it was. */
function cardOf(c, timed) {
  if (isTimer(c)) return c === timed[0] ? `<div class="card st-timers">${timed.filter(x => x.key === 'pause').concat(timed.filter(x => x.key !== 'pause')).map(timerRow).join('')}${onceFoot(timed)}</div>` : '';
  if (arr(c.presses).length) return pressesCard(c);
  if (c.fixed) return fixedCard(c);
  return c.key === 'values' ? valuesCard(c) : c.key === 'titles' ? titlesCard(c) : c.key === 'places' ? placesCard(c) : numberCard(c);
}
function drawControls() {
  const all = arr(ST().controls), timed = all.filter(isTimer), groups = [];
  for (const c of all) { const g = String(c.group || ''); let x = groups.find(y => y.key === g); if (!x) groups.push(x = { key: g, name: c.groupName || '', open: !!c.groupOpen, html: '' }); x.html += cardOf(c, timed); }
  const body = groups.map(g => g.key && g.name ? `<div class="st-grp" data-group="${esc(g.key)}">${ui.fold(g.name, g.html, { open: !P.phone() && g.open, k: 'st-g-' + g.key })}</div>` : g.html).join('') + goCard();
  return ui.sec('Controls', body || ui.empty('No control yet.'), { cap: controlsSay() });
}

/* ---------- Setup ---------- */
const steps = () => arr(obj(ST().setup).steps).filter(s => s && s.id != null);
/* a step is his to do while its card is open (live.setup) and no tick of his waits. A tick Claude found not done is his again. */
const stepState = s => { const st = obj(P.saveState('setup', s.id)).state; return !byId(LIVE.setup, s.id) || st === 'applied' ? 'done' : st === 'waiting' ? 'ticked' : 'open'; };
function stepCard(s) {
  const id = String(s.id), lv = obj(byId(LIVE.setup, id)), state = stepState(s), st = obj(s.step), lines = arr(s.steps);
  const word = state === 'done' ? ui.tag('Done', 'done') : state === 'ticked' ? '' : s.optional ? ui.tag('Optional', 'quiet') : ui.stateWord('Not done', 'you');
  const edge = state === 'open' && !s.optional ? ' ' + ui.edge('you') : state === 'ticked' ? ' ' + ui.edge('claude') : '';
  let body = '';
  if (state === 'open') {
    const how = (lines.length ? `<ol class="st-steps">${lines.map(t => `<li>${esc(t)}</li>`).join('')}</ol>` : st.how ? `<p>${esc(st.how)}</p>` : '') +
      (st.switch ? `<p class="st-switch">The switch to turn on: <strong>${esc(st.switch)}</strong></p>` : '');   /* a switch is turned on, never pasted */
    const timer = s.button && lv.job ? timerBtn(s.button, String(lv.job)) : '';
    /* the press the card names (piece 5 of T27 session 5), by its action's own label and under the key of its agent's Run it now,
       so the two show one state, with the line of how it runs once it waits. The box of the switch it needs first stands above the
       buttons, drawn by the editor Controls draws that switch with, so the card asks nothing in a chat. */
    const pr = obj(s.press), pk = pr.key ? String(pr.key) : '', wait = s.box ? boxFirst(s.box) : '';
    const run = pk && canPress(pk) ? press(pr.label || 'Run it', pk, pr.label, pr.agent || '', { kind: 'outline', off: !!wait }) : '';
    const box = s.box && sw(s.box) ? swRow({ key: s.box }, 'su-' + id) : '';
    /* a text to copy stands in sight as a line too, so a card that says below has something below (K5 and K7 of T27 session 5) */
    const line = st.copy ? `<div class="line st-copy">${esc(st.copy)}</div>` : '';
    const copy = st.copy ? ui.copy(st.copy, { label: st.copyLabel || 'Copy' }) : '';
    const out = /^https:\/\//.test(st.link || '') ? `<a class="btn quiet" href="${esc(st.link)}" target="_blank" rel="noopener noreferrer">Open its page</a>` : '';
    body = `${how}${box}${line}<div class="btns">${timer}${run}${copy}${ui.button('I did it', 'st-did', timer || run || copy ? 'quiet' : 'outline', { id, done: 'true' })}${out}</div>` +
      `${lv.job ? timerLine(String(lv.job)) : ''}${run && wait ? `<p class="cap">${esc(wait)}</p>` : pk ? ui.howRun(pk) : ''}`;
  } else if (state === 'ticked') body = `<div class="btns">${ui.quiet('Not done yet', 'st-did', { id, done: 'false' })}</div>`;
  return `<div class="card st-step${my.step === id ? ' st-here' : ''}${edge}" data-id="${esc('st-step-' + id)}" data-step="${esc(id)}"><div class="st-head"><h3>${esc(s.title)}</h3>${word}</div>` +
    `${s.gives ? `<p>${esc(s.gives)}</p>` : ''}${body}${state === 'done' ? '' : stateLine('setup', id)}${arr(s.agents).length ? `<div class="st-by">${ui.agentLink(s.agents)}</div>` : ''}</div>`;
}
/* Set it up for me presses make-timer through the store itself: the key setup:<id> of core.js also names his tick, so its tag would read the tick */
const timerSt = job => obj(P.pressState('make-timer', { job }));
const busy = st => ['waiting', 'running', 'held'].includes(st.state);
/* A job that rides on the press timer needs no timer of its own, so its card offers no Set it up for me, only the line why. Else the press
   has one line under it: what it waits for, a chat in the Claude app, or the line of its state while it waits or runs. */
const RIDES_LINE = 'No longer needed. The press timer runs it now.';
const APP_LINE = 'It waits for a chat in the Claude app.';
const ridesJob = j => !!(P.store && typeof P.store.rides === 'function' && P.store.rides(j));
function timerBtn(label, job) {
  if (ridesJob(job)) return '';
  const st = timerSt(job), tag = st.state === 'none' ? '' : ui.stateTag({ kind: 'press', state: st.state, key: st.id, undo: st.undo ? undefined : false, result: st.line, reason: st.line, chrome: st.chrome, over: st.over, again: { act: 'st-timer', data: { job } } });
  return `<span class="press">${ui.button(label, 'st-timer', 'outline', { job, disabled: busy(st) })}${tag}</span>`;
}
P.provide('timerBtn', timerBtn);  /* the same press on the row of the press timer while it waits for its new time */
const timerLine = job => { const st = timerSt(job); return `<p class="cap how-run">${esc(ridesJob(job) ? RIDES_LINE : (busy(st) || st.bad) && st.line ? st.line : APP_LINE)}</p>`; };
P.on('st-timer', d => P.press('make-timer', { job: d.job }), { writes: true });
P.on('st-did', d => { if (byId(LIVE.setup, d.id)) P.save('setup', d.id, { done: d.done !== 'false' }); });
/* the screen drawn last, so an agent's link to a step marks that step until he comes to Setup another way */
let was = '';
P.hook('render', () => { was = P.at.tab + '/' + P.at.section; });
P.onReset(() => { was = ''; });
function drawSetup() {
  const all = steps(), want = P.kept('st-step');
  if (!all.length) return ui.sec('Setup', ui.empty('Your setup steps show here, one at a time, each saying what it gives you.'));
  my.step = want && all.some(s => String(s.id) === want) ? want : (want || was !== 'settings/setup' ? '' : my.step);
  const need = all.filter(s => !s.optional), done = need.filter(s => stepState(s) === 'done').length, ticked = need.filter(s => stepState(s) === 'ticked').length;
  /* with no step that is needed, as a starter kit's first day has, the line says so in words, never 0 of 0 done */
  const head = need.length ? `${done} of ${need.length} done.` : 'Each step here is optional. Do the ones you want.';
  return ui.sec('Setup', need.concat(all.filter(s => s.optional)).map(stepCard).join(''),
    { cap: `${head}${ticked ? ` Claude checks the ones you ticked ${applyRuns() ? "at the press timer's next run, or " : ''}when you start a new chat in your job search folder.` : ''}` });
}
/* after the screen is on the page: the step an agent's link named comes into view, once. #frame is the one element that scrolls. */
function showStep(view) {
  const want = P.kept('st-step');
  if (!want) return;
  P.keep('st-step', '');
  setTimeout(() => {
    const frame = document.getElementById('frame'), card = Array.from(view.querySelectorAll('.st-step')).find(el => el.dataset.step === want);
    if (frame && card) frame.scrollTop += card.getBoundingClientRect().top - frame.getBoundingClientRect().top - (parseFloat(getComputedStyle(frame).scrollPaddingTop) || 0);
  }, 0);
}

/* ---------- Improvements ---------- */
const imps = () => arr(obj(ST().improvements).items).filter(i => i && i.id != null);
/* one he can press: live.improvements says it can, it is not new today, and nothing of it waits or runs */
const pressable = i => { const lv = byId(LIVE.improvements, i.id); return !!lv && lv.press && !lv.new && canPress('improve:' + i.id); };
const impLeft = () => imps().filter(i => pressable(i) && !P.pressed('improve:' + i.id));
function impCard(i) {
  const lv = obj(byId(LIVE.improvements, i.id)), k = 'improve:' + i.id;
  const act = pressable(i) ? press(i.button || 'Build this', k, 'Build this: ' + i.title, 'improve') : lv.new ? ui.button(i.button || 'Build this', 'st-press', 'outline', { key: k, disabled: true }) : '';
  /* new today: its line in place of how it runs. Else what it waits on (its line in config/improvements.toml), then how it runs
     and, once it waits, why a chat runs it (why_chat of live.actions), as Home and Agents say it */
  const w = obj(i.waits), how = ui.howRun(k), why = how && obj(byId(LIVE.actions, 'improve')).why_chat;
  const under = lv.new ? `<p class="cap">${esc(w.line || "Press it on tomorrow's page.")}</p>` : (w.kind === 'on' && w.line ? `<p class="cap">${esc(w.line)}</p>` : '') + how + (why ? `<p class="cap">${esc(why)}</p>` : '');
  const record = `${i.part ? `<p>It changes ${esc(i.part)}.</p>` : ''}${i.test ? `<p class="cap">Its test: ${esc(i.test)}</p>` : ''}`;
  return `<div class="card st-imp${P.pressed(k) ? ' ' + ui.edge('claude') : ''}" data-id="${esc('st-imp-' + i.id)}"><div class="st-head-main"><h3>${esc(i.title)}</h3>${i.changes ? `<p>${esc(i.changes)}</p>` : ''}</div>` +
    `${act ? `<div class="btns">${act}</div>` : ''}${under}<div class="st-foot">${record ? ui.fold('How it is tested', record, { k: 'st-imp-' + i.id }) : ''}${i.agent ? ui.agentLink(i.agent) : ''}</div></div>`;
}
/* one press for every one he can still start, in the order of the list, with one Undo for all */
P.on('st-improve-all', () => {
  const ids = impLeft().map(i => 'improve:' + i.id);
  if (ids.length > 1) P.press({ key: 'improve:all', line: n => `Build ${n} improvements in order`, agent: 'improve', covers: ids });
});
function drawImprovements() {
  const items = imps(), done = arr(obj(ST().improvements).done), left = impLeft().length;
  if (!items.length && !done.length) return ui.sec('Improvements', ui.empty('What you ask Claude to change shows here, one line each, with its button.'));
  const all = left > 1 ? ui.button(left === 2 ? 'Build both in order' : `Build all ${left} in order`, 'st-improve-all', 'outline') : '';
  const young = items.filter(i => obj(byId(LIVE.improvements, i.id)).new).length;
  const cap = [done.length ? `${done.length} done.` : '', left ? `${left} ${left === 1 ? 'is' : 'are'} yours to start.` : '', young ? `${young} new today, to press tomorrow.` : ''].filter(Boolean).join(' ');
  const list = done.map(x => `<li><span>${esc(P.day(x.day))}</span><span>${esc(x.title)}${x.state === 'refused' ? ' ' + ui.tag('Refused', 'quiet') : ''}</span></li>`).join('');
  return ui.sec('Improvements', items.map(impCard).join('') + (list ? ui.fold(`Done (${done.length})`, `<ol class="tl">${list}</ol>`, { k: 'st-imp-done', card: true }) : ''), { cap, right: all });
}

/* ---------- Your decisions ---------- */
/* An open one: its question, its two answers, In my own words and what holds if he says nothing. An answered one: his answer, its
   state, and Change my answer, which brings the answers back. Each answer is saved as his ruling on that card. */
const decs = () => arr(obj(ST().decisions).all).filter(x => x && x.id != null);
/* a ruled card's later note (config/eyes.toml note), which opens with its day and year: a fact the card states moved on since he
   answered, so it shows beside the what, marked as later (G4, T27 session 2) */
/* and corrected, the words of the what that note corrects, struck through: inside the what when it shows and holds them, else on a
   line of their own under the note (T27 session 4) */
const fixedIn = x => !!x.corrected && String(x.what || '').includes(x.corrected);
const whatOf = x => { const w = String(x.what || ''), i = fixedIn(x) ? w.indexOf(x.corrected) : -1;
  return i < 0 ? esc(w) : `${esc(w.slice(0, i))}<s>${esc(x.corrected)}</s>${esc(w.slice(i + x.corrected.length))}`; };
const noteOf = (x, inWhat) => (x.note ? `<p class="cap st-note">${esc('Later note, ' + x.note)}</p>` + (x.corrected ? `<p class="cap">${inWhat && fixedIn(x)
  ? 'The later note corrects the words struck through above.' : `It corrects these words of the card: <s>${esc(x.corrected)}</s>`}</p>` : '') : '');
function ask(x, c) {
  const id = String(x.id), ch = arr(c.choices).map(String), said = saidOf(id, x.his), k = 'r-' + id;
  const box = my.box[k] ? `<div class="panel"><textarea rows="2" maxlength="4000" data-keep="${esc('st-w-' + k)}" aria-label="In my own words"></textarea>` +
    `<div class="btns">${ui.save({ act: 'st-rule-save', data: { id }, box: 'st-w-' + k, empty: ANSWER_FIRST, also: ui.quiet('Close', 'st-box', { k }) })}</div></div>` : '';
  return `<p class="st-q"><strong>${esc(x.ask || x.title)}</strong></p>${x.what && x.ask ? `<p class="cap">${whatOf(x)}</p>` : ''}${noteOf(x, !!(x.what && x.ask))}${answers(id, ch, said)}` +
    `<div class="btns">${my.box[k] ? '' : ui.quiet('In my own words', 'st-box', { k })}${my.change[id] ? ui.quiet('Close', 'st-change', { id }) : ''}</div>${box}` +
    `<p class="cap">If you say nothing: ${esc(c.default || x.default || ch[0] || '')}</p>`;
}
/* his ruling on a card: one of its two answers (st-rule, by its place i), or his own words in its box (st-rule-save, the Save of the box) */
function ruleOn(d, own) {
  const c = byId(LIVE.cards, d.id), ch = arr(c && c.choices).map(String), t = own ? P.kept('st-w-r-' + d.id).trim() : ch[+d.i];
  if (!c || !t) return;
  if (!own && t === saidOf(d.id, obj(byId(decs(), d.id)).his)) { my.change[d.id] = false; P.render(); return; }
  if (P.save('ruling', d.id, !own && t === ch[0] ? { choice: 'default' } : { choice: 'words', words: t })) { my.change[d.id] = false; my.box['r-' + d.id] = false; P.keep('st-w-r-' + d.id, ''); }
}
P.on('st-rule', d => ruleOn(d, false), { writes: true });
P.on('st-rule-save', d => ruleOn(d, true), { writes: true });
const isOpen = x => !saidOf(x.id, x.his);
function drawDecisions() {
  const all = decs(), open = all.filter(isOpen), rest = all.filter(x => !isOpen(x)).sort((a, b) => String(b.day).localeCompare(String(a.day)));
  if (!all.length) return ui.sec('Your decisions', ui.empty('A decision only you can make shows here, with its two answers.'));
  const cards = open.map(x => { const c = byId(LIVE.cards, x.id); return `<div class="card st-dec ${ui.edge('you')}" data-id="${esc('st-dec-' + x.id)}"><div class="st-head"><h3>${esc(x.title)}</h3>${ui.stateWord('Open', 'you')}</div>${c ? ask(x, c) : `<p>${esc(x.ask || '')}</p>`}</div>`; }).join('');
  const cut = my.more.dec ? rest.length : 10;
  const row = x => {
    const id = String(x.id), c = byId(LIVE.cards, id);
    return `<div class="st-old" data-id="${esc('st-dec-' + id)}"><span class="cap st-old-day">${esc(P.day(x.day))}</span><div class="st-old-in"><strong>${esc(x.title)}</strong>` +
      (my.change[id] && c ? ask(x, c) : `${stateLine('ruling', id) || `<p class="st-said">You said: ${esc(saidOf(id, x.his))}</p>`}${noteOf(x)}${c ? `<div class="btns">${ui.quiet('Change my answer', 'st-change', { id })}</div>` : ''}`) + `</div></div>`;
  };
  const past = rest.length ? `<div class="st-group"><h3 class="st-h">Answered (${rest.length})</h3><div class="card st-olds">${rest.slice(0, cut).map(row).join('')}</div>` +
    `${rest.length > cut ? `<div class="btns">${ui.button(`Show ${rest.length - cut} earlier`, 'st-more', 'outline', { k: 'dec' })}</div>` : ''}</div>` : '';
  const cap = open.length ? `${open.length} open. Each has a default, and the default holds if you say nothing.` : obj(ST().decisions).none || 'No decision waits on you.';
  return ui.sec('Your decisions', cards + past, { cap });
}

/* ---------- Your rules ---------- */
const partOf = name => arr(LIVE.parts).find(p => p && p.name === name) || null;
/* a text beside the page, from files.json: written for Claude, so it opens under one grey line that says so */
function textBody(key) {
  const t = P.text(key);
  if (t === undefined) return '<p class="cap">Loading the text.</p>';
  if (t == null) return `<p class="cap">${P.textFailed() ? 'The text did not load. Reload the page.' : 'This text is not on this page.'}</p>`;
  return `<p class="cap">Written for Claude, so it holds codes and file names.</p><div class="filetext st-text">${esc(t)}</div>`;
}
function drawRules() {
  const ru = obj(ST().rules), files = arr(ru.files), groups = arr(ru.byAgent).filter(g => arr(g.rules).length), n = groups.reduce((k, g) => k + g.rules.length, 0);
  if (!files.length && !groups.length) return ui.sec('Your rules', ui.empty('The rules you give Claude show here, grouped by the agent that keeps them.'));
  const fcards = files.map((f, i) => {
    const k = 'rule-' + i, part = partOf(f.part);
    return `<div class="card" data-id="${esc('st-' + k)}">${head(f, f.text ? ui.quiet(my.text[k] ? 'Close it' : 'Read it', 'st-text', { k }) : '')}${my.text[k] && f.text ? textBody(f.text) : ''}` +
      `${part ? wordsBox(k, part.id, '', 'Teach it', `Tell Claude what to change, in your words. It may change: ${arr(f.covers).join(', ')}.`) : ''}</div>`;
  }).join('');
  const rule = r => `<li><span>${esc(P.day(r.since))}</span><span>${esc(r.rule)}${r.his ? `<span class="said st-his">You said: ${esc(r.his)}</span>` : ''}</span></li>`;
  const gcards = groups.map(g => ui.fold(`${g.name} (${arr(g.rules).length})`, `<ol class="tl st-rules">${arr(g.rules).map(rule).join('')}</ol>`, { k: 'st-rules-' + g.agent, card: true })).join('');
  return ui.sec('Your rules', fcards + (n ? `<div class="st-group"><h3 class="st-h">Your standing rules (${n})</h3><p class="cap">Read only. To change one, teach the agent that keeps it.</p>${gcards}</div>` : ''));
}

/* ---------- The system ---------- */
function drawSystem() {
  const sy = obj(ST().system), checks = arr(sy.checks), tasks = arr(sy.tasks), sws = arr(sy.switches), kit = obj(sy.kit), parts = arr(LIVE.parts).filter(p => p && p.id);
  const skills = arr(sy.skills).filter(k => k && k.name);
  /* what works where (system_view.where): what any chat runs, and what needs the Code tab, Chrome or a timer. First, one point a line */
  const where = obj(sy.where), wl = arr(where.lines).filter(Boolean);
  const c0 = wl.length ? `<div class="card" data-id="st-where">${head({ name: where.name || 'What works where' })}<ul>${wl.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>` : '';
  const c1 = pressCard('st-checks', { name: 'Checks', what: sy.checksLine || '' }, 'Run checks', 'run:checks', 'checks', sy.checksUses) +
    (checks.length ? ui.fold(`Every check (${checks.length})`, `<table class="t"><tbody>${checks.map(c => `<tr><td>${esc(c.name)}</td><td>${esc(c.detail || '')}</td><td class="n">${ui.tag(c.result === 'pass' ? 'Pass' : P.cap(c.result || ''), c.result === 'pass' ? 'good' : 'bad')}</td></tr>`).join('')}</tbody></table>`, { k: 'st-checks' }) : '') + `</div>`;
  /* where a task stands, as the block that opens its brief says: every line in the brief's order, under the name and Start. None, no block. */
  const stands = t => { const s = obj(t.stands), ls = arr(s.lines).filter(x => x && x.text);
    return ls.length ? `<div class="st-stands"><p><strong>Where it stands${s.day ? ', ' + esc(P.day(s.day)) : ''}</strong></p>` +
      `${ls.map(x => `<p>${x.name ? `<strong>${esc(x.name)}:</strong> ` : ''}${esc(x.text)}</p>`).join('')}</div>` : ''; };
  /* while its Start runs (page_system._running_of), a task says since when in place of Start, as Not done yet says it (day-1, T27 session 5) */
  const task = t => { const k = 'task:' + t.id; return `<div class="swrow st-task" data-id="${esc('st-task-' + t.id)}"><div><strong>${esc(t.title)}</strong>${t.what ? `<span class="cap">${esc(t.what)}</span>` : ''}${t.line ? `<span class="cap">${esc(t.line)}</span>` : ''}${ui.howRun(k)}</div><span class="btns">${t.running ? ui.stateWord(t.running, 'claude') : t.button && canPress(k) ? press(t.button, k, 'Start: ' + t.title, 'improve') : ''}</span>${stands(t)}</div>`; };
  const c2 = tasks.length ? `<div class="card">${head({ name: 'Open tasks', what: 'Larger work on this system. Each task says where it stands, and its button starts its next step in your next chat.' })}${tasks.map(task).join('')}</div>` : '';
  const part = p => `<div class="st-part" data-id="${esc('st-part-' + p.id)}"><strong>${esc(p.name || p.id)}</strong>${wordsBox('part-' + p.id, p.id, '', 'Teach it', 'Tell Claude what to change in this part, in your words.')}</div>`;
  const c3 = parts.length ? `<div class="card">${head({ name: 'Every part', what: 'Each part of the system, with a box to teach it in your words.' })}${ui.fold(`Show all ${parts.length}`, parts.map(part).join(''), { k: 'st-parts' })}</div>` : '';
  const c4 = sws.length ? `<div class="card">${head({ name: 'Every switch', what: 'Every setting of the system with its value today. Change any of them here.' })}${ui.fold(`Show all ${sws.length}`, sws.map(x => swRow(x, 'a-' + x.key)).join(''), { k: 'st-switches' })}</div>` : '';
  const c5 = kit.what ? pressCard('st-kit', { name: 'The kit', what: kit.what }, kit.button || 'Make a kit', 'run:kit', 'improve', kit.uses) + '</div>' : '';
  /* every skill, command, agent and workflow, with what it does and what starts it (the old page's S.skills) */
  const skill = k => `<div class="st-part st-skill"><span><strong>${esc(k.name)}</strong> ${ui.tag(KIND[k.kind] || P.cap(k.kind || ''), 'quiet')}</span>` +
    `${k.does ? `<span class="cap">${esc(k.does)}</span>` : ''}${arr(k.starts).length ? `<span class="cap">${esc(k.starts.join('. '))}.</span>` : ''}</div>`;
  const c6 = skills.length ? ui.fold(`Skills and agents (${skills.length})`, skills.map(skill).join(''), { k: 'st-skills', card: true }) : '';
  return ui.sec('The system', c0 + c1 + c2 + c3 + c4 + c5 + c6);
}
const KIND = { skill: 'Skill', command: 'Command', agent: 'Agent', workflow: 'Workflow' };

P.reg('settings', {
  controls: drawControls,
  setup: { draw: drawSetup, after: showStep, count: () => steps().filter(s => !s.optional && stepState(s) === 'open').length || null },
  improvements: { draw: drawImprovements, count: () => impLeft().length || null },
  decisions: { draw: drawDecisions, count: () => decs().filter(isOpen).length || null },
  rules: drawRules,
  system: drawSystem,
});

/* ---------- Insights ---------- */
const IN = () => obj(PD.insights);
const actLabel = (id, d) => String(obj(byId(LIVE.actions, id)).label || d);
/* Build these, as Home builds a set (s-home.js buildable): the roles of its set a build can take now (P.store.fits), at most 12 in one
   build, and a gambling role his values hold back left out with the one line of the store (P.store.leftOut, ruling 20). Each press
   has a key of its own, so Build the N left can follow while the first build waits. */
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
const findingKey = f => { const b = obj(f.button); return !b.label ? '' : b.kind === 'build' ? ownSet(f) : b.kind === 'mail' ? 'run:mail' : 'do:' + f.id; };
function findingBtn(f, kind) {
  const b = obj(f.button);
  if (!b.label) return '';
  if (b.kind === 'build') {
    const s = setOf(f), own = ownSet(f), n = Math.min(s.free.length, MAX());
    const btn = n ? ui.button(s.free.length < s.ids.length ? `Build the ${n} left` : b.label, 'in-build', kind, { id: f.id }) : '';
    if (own) return btn + ui.pressTag(own);
    if (btn) return btn;
    return s.ids.some(x => obj(P.pressed('build:' + x)).state === 'waiting') ? `<span class="state">${ui.stateWord('Waiting for Claude', 'claude')}</span>${ui.go('See them', 'home', 'work')}` : '';
  }
  if (b.kind === 'mail' && P.mailWaits()) return `<span class="cap mail-wait">${esc(P.mailWaits())}</span>`;
  return b.kind === 'mail' ? press(b.label, 'run:mail', b.label, 'mail', { kind }) : press(b.label, 'do:' + f.id, `${b.label}: ${f.title}`, 'improve', { kind });
}
const allFindings = () => arr(IN().search).concat(arr(IN().system));
P.on('in-build', d => {
  const f = allFindings().find(x => x.id === d.id);
  if (!f) return;
  const b = obj(f.button), s = setOf(f), n = Math.min(s.free.length, MAX());
  if (!n) { P.note(s.line || 'Nothing new to build. Claude already has these roles.'); return; }
  const key = `build:set:${b.set || f.id}:${++my.n}`;
  if (P.press({ key, covers: s.free.map(id => 'build:' + id), agent: 'build', line: k => `Build ${P.plural(k, 'role')}`,
    note: s.line ? `Build ${P.plural(n, 'role')}. Waiting for Claude. ${s.line}` : undefined })) my.set[f.id] = key;
}, { writes: true });
/* a finding: its own title and what it shows, its one button, then what Claude would do, under one fold */
const record = f => (f.todo ? ui.fold('What Claude would do', `<p>${esc(f.todo)}</p>`, { k: 'in-f-' + f.id }) : '');
/* one figure: the number in the serif, its name under it, and a door to its list where one list holds it */
const fig = (v, name, tab, section) => (v == null ? '' : tab ? `<a class="fig" href="${esc(P.href(tab, section))}"><span>${esc(v)}</span><span>${esc(name)}</span></a>` : `<div class="fig"><span>${esc(v)}</span><span>${esc(name)}</span></div>`);
/* the line of an empty Findings, which follows the switches as the page was built: whether the weekly read runs on its own each Monday
   (its job's switch, Pause all and the press timer it rides on, live.jobs), else why not and the press below that runs it once */
function weeklyLine(label) {
  const job = id => obj(arr(LIVE.jobs).find(j => j && j.job === id)), d = job('diagnose'), host = d.ride ? job('pickup') : d;
  if (!d.job) return 'Once the weekly read runs, what it finds shows here, each with one button.';
  const why = !d.on ? (String(P.store.fileOf('schedule.enabled')) === 'false' ? 'Pause all is on, so the weekly read' : 'The weekly read is off, so it')
    : !host.made ? 'The press timer is not made yet, so the weekly read' : !host.on ? 'The press timer is off, so the weekly read' : '';
  return !why ? 'Each Monday Claude reads your week, and what it finds shows here, each with one button.'
    : `${why} does not run on its own. ${canPress('run:diagnose') ? `Press ${label} below to run it once, and` : 'Once it runs,'} what it finds shows here.`;
}
/* With no role at all, as a fresh kit has, the weekly read has nothing to read: its press is no main button, and the empty line says so
   in place of when it runs (newcomer-4 of T27 session 5) */
const NOTHING_YET = 'Nothing to read yet. Once you add roles, the weekly read has something to read, and what it finds shows here.';
function drawFindings() {
  const ins = IN(), search = arr(ins.search), system = arr(ins.system), c = obj(ins.counts), none = !Object.keys(obj(PD.roles)).length;
  const label = actLabel('diagnose', 'Run the weekly read now');
  const again = canPress('run:diagnose') ? pressCard('in-weekly', { name: label, what: 'Claude reads your week again and writes what it finds here.' }, label, 'run:diagnose', 'weekly',
    ins.weeklyUses, { kind: search.length || none ? 'outline' : 'main' }) + '</div>' : '';
  if (!search.length && !system.length) return ui.sec('Findings', ui.empty(none ? NOTHING_YET : weeklyLine(label)) + again);
  const figs = `<div class="figs">${fig(c.sentAll, 'Sent in all')}${fig(c.heard, 'Heard back', 'applications', 'heard')}${fig(c.interviews, 'Interviews', 'interviews', 'open')}</div>`;
  const cards = search.map((f, i) => `<div class="card st-find" data-id="${esc('in-' + f.id)}"><h3>${esc(f.title)}</h3>${f.shows ? `<p>${esc(f.shows)}</p>` : ''}<div class="btns">${findingBtn(f, i === 0 ? 'main' : 'outline')}</div>${findingKey(f) ? ui.howRun(findingKey(f)) : ''}${record(f)}</div>`).join('');
  const sys = system.length ? ui.fold(`${P.plural(system.length, 'finding')} about the system`, system.map(f => `<div class="st-in-sys" data-id="${esc('in-' + f.id)}"><strong>${esc(f.title)}</strong>${f.shows ? `<p>${esc(f.shows)}</p>` : ''}` +
    `${arr(f.agents).length ? `<span class="cap">It would change ${arr(f.agents).map((a, i) => ui.agentName(a, arr(f.agentNames)[i])).join(' and ')}.</span>` : ''}<div class="btns">${findingBtn(f, 'outline')}</div>${record(f)}</div>`).join(''), { k: 'st-in-system', card: true }) : '';
  return ui.sec(ins.made ? `Findings of ${P.day(ins.made)}` : 'Findings', `<p class="st-in-by">${ui.agentLink('weekly')}</p>` + figs + cards + sys + again, { cap: ins.weekLine ? `${ins.week ? ins.week + '. ' : ''}${ins.weekLine}` : '' });
}
function drawReplies() {
  const r = obj(IN().replies), tables = arr(r.tables);
  if (!r.sentence) return ui.sec('What got replies', ui.empty('Once roles are sent and answers come back, this shows what got replies.'));
  const who = arr(r.who).length ? `<div class="btns"><span>Who replied:</span>${r.who.map(w => ui.quiet(w.co, 'open-role', { id: w.id })).join('')}</div>` : '';
  const table = t => {
    const known = arr(t.rows).filter(x => !x.unknown), unk = arr(t.rows).filter(x => x.unknown);
    const tr = x => `<tr><td>${esc(x.name)}</td><td class="n">${esc(x.sends)}</td><td class="n">${esc(x.positive)}</td><td class="n">${esc(x.rate || '')}</td><td class="n">${esc(x.rejected)}</td></tr>`;
    const tab = rows => `<div class="slide"><div class="slide-in"><table class="t"><thead><tr><th>${esc(t.col || '')}</th><th class="n">Sent</th><th class="n">Positive</th><th class="n">Rate</th><th class="n">Rejected</th></tr></thead><tbody>${rows.map(tr).join('')}</tbody></table></div></div>`;
    return `<div class="card"><h3>${esc(t.title)}</h3>${t.note ? `<p class="cap">${esc(t.note)}</p>` : ''}${known.length ? tab(known) : ''}` +
      (unk.length ? ui.fold(`${P.plural(unk.length, 'row')} where nothing is on record`, tab(unk), { k: 'in-unk-' + t.title }) : '') + `</div>`;
  };
  return ui.sec('What got replies', `<p><strong>${esc(r.sentence)}</strong></p>${who}${r.note ? `<p class="cap">${esc(r.note)}</p>` : ''}` + tables.map(table).join(''));
}
P.reg('insights', {
  findings: { draw: drawFindings, count: () => arr(IN().search).length || null },
  replies: drawReplies,
});
})();
