/* s-interviews.js: Interviews. Open now, with each invite Home holds on a role he ended before the rooms, Past interviews, and Daily
   training only when PD.interviews holds a training link, so a page with
   none (a starter kit) says nothing of a training page, as the old page did not. Contract 3.9, round 5 (iv-1), round 6 (the lead's L15
   and the look, L17), and the real page (apps-5 of wave 4).
   Reads PD.interviews (open, past, training) and PD.takes. Each interview shows its rounds as he wrote them, and the rounds he added on
   this page at once (the store's overlay). Its next step is the one PD.interviews gives (main and action, more and moreActions), then
   What happened and Add an interview wherever the role's status takes them, as the old page offered both on every interview. A step
   whose action the role's status does not take is left out. Prepare me or Debrief follows the day of the round by the reader's clock
   (P.roomStep), so a round that passed since the build offers its Debrief.
   Prepare me and Debrief are pressed with the round at the head of the notes, "Round of 6 Nov. ", and his box after it, so each round is
   a press of its own and a press of an earlier round never stands for this one. Each card has one box, kept under prep-words:<id>, the
   key Home uses. What happened opens its answers in place, only those live.whatFits lists for the role's status, and acts at once.
   Add an interview opens a box in place and writes round-add. Ask the coach is the coach chat, P.chat('coach', id), drawn only where
   this view can ask Claude (P.canChat). The line under a room's name is left out where one of its rounds says it word for word.
   Gives roundState(action, id), the state of this round's press for the row of Applications. */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const esc = P.esc, ui = P.ui, PD = P.d || {};
const obj = x => (x && typeof x === 'object' && !Array.isArray(x)) ? x : {};
const arr = x => (Array.isArray(x) ? x : []);
const IV = () => obj(PD.interviews);

/* the module's own state, in memory only: which card has What happened or Add an interview open, and the answer picked there */
let my = { what: {}, pick: {}, round: {} };
P.onReset(() => { my = { what: {}, pick: {}, round: {} }; });

const whenOf = w => { w = obj(w); return w.day ? P.cap(P.near(w.day)) + '.' : ''; };
const openOf = id => arr(IV().open).find(x => String(x.id) === String(id)) || null;
const boxKey = id => 'prep-words:' + id;
const roundKey = id => 'iv-round:' + id;
const wordsOf = id => P.kept(boxKey(id)).trim();
/* The round a step names at the head of its notes, so the store tells one round's press from another's: P.store.roundHead, the one
   rule of Home, Interviews and the record (ruling 24). A Debrief names the day its label carries (Debrief 2 Nov), and Prepare me the
   day of a round the room's step still prepares by the reader's clock (P.roomStep, in the store), so a Prepare me after the round names none. */
function headOf(id, s) {
  return s.action === 'debrief' ? P.store.roundHead(id, 'debrief', s.label) : P.store.roundHead(id, 'prep');
}
const roundArgs = (id, s, words) => { const n = (headOf(id, s) + (words || '')).trim().slice(0, 3000); return n ? { row: String(id), notes: n } : { row: String(id) }; };
/* the press of a step's round, as the store reads it: none, waiting, running, done, failed, refused or held */
const roundPress = (id, s) => obj(P.pressState(s.action, roundArgs(id, s)));
/* the step of an action on a card: the one of this label, else the first, which is the next step when it is that action */
const stepOf = (id, action, label) => { const iv = openOf(id), ss = iv ? stepsOf(iv).filter(s => s.action === action) : []; return ss.find(s => s.label === label) || ss[0] || { action, label: '' }; };
P.provide('roundState', (action, id) => roundPress(id, stepOf(id, action)).state || 'none');
/* what the one box says while it is empty: what they sent him before the round, how it went after it */
const HINT = { prep: 'Paste what they sent you', debrief: 'How did it go?', outcome: 'Paste what they sent you' };
/* what Debrief gives back, said before he presses it */
const DEBRIEF_SAY = 'Debrief gives you what went well, what to fix, and adds it to your prep.';
/* The line beside each Save while it cannot write (P.ui.save): What happened needs an answer picked, and Add an interview needs his
   words in its box. Its Save reads Add this interview, as on the record. */
const PICK_FIRST = 'Pick what happened above, then Save.', ROUND_FIRST = 'Write the interview in your words first.';
const ACT = { prep: 'iv-prep', debrief: 'iv-debrief', 'round-add': 'iv-round', outcome: 'iv-what' };
const KIND = { prep: 'prep', debrief: 'debrief', 'round-add': 'round', outcome: 'what' };
/* the plan's words for two steps, whatever label the model gives them (store map rows 9 and 10) */
const OWN = { 'round-add': 'Add an interview', outcome: 'What happened' };
/* the answers of What happened this role's status takes: the labels of its stage, by live.whatFits through the store */
const whatLabels = id => arr(obj(PD.takes)[P.stageOf(id)]).filter(l => P.store.fitsFrom('what', String(id), l));
const labelOf = value => P.store.whatWord(value);
/* They cancelled or moved it is a press of its own key, so a later answer in the same sitting never takes its place (store one) */
const whatKey = (id, what) => (what === 'CANCELLED' ? 'cancel:' : 'what:') + id;
/* the steps of an interview: the model's next step first, its other steps, then What happened and Add an interview, each once and each
   kept only where the role's status takes its action. The reader's clock wins for the round (P.roomStep, ruling 21): a round the build
   saw ahead and whose day has passed since leads with its Debrief, named by its day as the model names a Debrief of a round gone, and
   Prepare me goes behind it. */
function stepsOf(iv) {
  const id = String(iv.id), day = obj(iv.when).day, now = P.roomStep(day, iv.action, id), seen = new Set();
  let acts = [iv.action].concat(arr(iv.moreActions)), labels = [iv.main].concat(arr(iv.more));
  /* a round they cancelled or moved with no round after it: What happened leads and Add an interview is in More, with no Prepare me
     and no Debrief, as the build gives it (C2 of T27) */
  if (P.roomOff(id)) {
    acts = ['outcome', 'round-add'];
    labels = ['', ''];
  } else if (P.roomLater(id)) {
    /* a round he added whose words name a day, or one after a cancel: the room waits for the next build, so What happened leads and its
       presses stay in More */
    acts = ['outcome', 'round-add', 'prep', 'debrief'];
    labels = ['', '', 'Prepare me', 'Debrief'];
  } else if (now && now !== iv.action) {
    const rest = acts.map((a, i) => [a, labels[i]]).filter(x => x[0] !== now);
    acts = [now].concat(rest.map(x => x[0]));
    labels = [now === 'debrief' ? `Debrief ${P.day(day)}` : 'Prepare me'].concat(rest.map(x => x[1]));
  }
  acts = acts.concat('outcome', 'round-add');
  return acts.map((a, i) => ({ action: String(a || ''), label: OWN[a] || String(labels[i] || '') }))
    .filter(s => ACT[s.action] && s.label && !seen.has(s.label) && seen.add(s.label) && P.store.fitsFrom(KIND[s.action], id) && (s.action !== 'outcome' || whatLabels(id).length));
}
const ROUND = new Set(['prep', 'debrief']);
const STATE_EDGE = { waiting: 'claude', running: 'claude', held: 'claude', done: 'done', failed: 'bad', refused: 'bad' };

/* solid: this card holds the one solid button of the screen */
function cardOf(iv, solid) {
  const id = String(iv.id), phone = P.phone(), asking = !!my.what[id], adding = !!my.round[id];
  const steps = stepsOf(iv), main = steps[0] || null, more = steps.slice(1);
  const mode = main ? main.action : 'outcome', st = main && ROUND.has(mode) ? roundPress(id, main) : {};
  const ov = P.store.overlay(id), logged = ov.what && ov.what.what !== 'ANSWERED' ? ov.what : null;
  /* a room they cancelled or moved: its line is the off line, with no day, and the word Waiting, as the build draws it. A room the build
     read as off that has a round added since drops that line, which no longer holds. */
  const off = P.roomOff(id), tagWord = off && !iv.off ? 'Waiting' : iv.tag;
  /* The state of the card, as an edge and one word. Prepare me and Debrief are his until he pressed them for this round, then Claude's. */
  const state = STATE_EDGE[st.state] || (mode === 'prep' || mode === 'debrief' ? 'you' : logged ? 'done' : '');
  const word = tagWord ? ui.tag(tagWord, state === 'you' ? 'you' : 'muted') : '';
  const door = ui.quiet('Open the record', 'open-role', { id });
  /* on a phone the door to the record shares the company's line only, and the role runs the full width under it */
  const role = esc([iv.role, iv.place].filter(Boolean).join(', '));
  const top = phone ? `<div class="iv-top"><h3>${esc(iv.co)}</h3><span class="iv-corner">${door}</span></div><p class="cap iv-role">${role}</p>`
    : `<div class="iv-top"><div><h3>${esc(iv.co)}</h3><p class="cap">${role}</p></div><span class="iv-corner">${word}${door}</span></div>`;
  /* the rounds as he wrote them, and the ones added here since the build, each round they cancelled or moved with its mark and his words */
  const rounds = P.store.roundsOf(id);
  /* the line under the name says it once: the model's line is left out where a round already shows it word for word (old row 2168) */
  const bare = t => String(t || '').replace(/[.\s]+$/, '').trim();
  /* a cancel saved here takes the build's day and line, which name the round it marks (P.roomCancelled) */
  const gone = P.roomCancelled(id), when = off || gone ? '' : whenOf(iv.when), own = off || (iv.off || gone ? '' : String(iv.line || '').trim()),
    said = own && rounds.some(x => bare(x.said) === bare(own)) ? '' : own;
  const line = `<p class="iv-line">${phone && word ? word + ' ' : ''}${when ? `<strong>${esc(when)}</strong> ` : ''}${esc(said)}${iv.logged ? ` <span class="cap">Logged ${esc(P.day(iv.logged))}.</span>` : ''}</p>`;
  const mark = m => (m ? `<span class="cap iv-mark">${esc(P.store.cancelLine('mark', m.day))}</span>${m.said ? `<span class="said">${esc(m.said)}</span>` : ''}` : '');
  const roundList = rounds.length ? `<ol class="tl">${rounds.map(x => `<li><span>${esc(P.day(x.day))}</span><span>${esc(x.said || '')}${mark(x.mark)}</span></li>`).join('')}</ol>` : '';
  /* what he logged here: the answer and his words, with its tag and Undo. The words of a cancel show once, under the round it marks. */
  const cut = logged && logged.what === 'CANCELLED';
  const loggedHtml = logged && !asking ? `<div class="iv-logged"><p><strong>${esc(labelOf(logged.what) || logged.what)}.</strong></p>${logged.words && !cut ? `<p class="said">${esc(logged.words)}</p>` : ''}<div class="iv-also">${ui.pressTag(whatKey(id, logged.what))}</div></div>` : '';
  /* the one box, with no line above it: its words are its placeholder. It stands open only on a card that waits on him.
     A card that waits on the company ends after its sentence, and the quiet word What happened opens the box. Words he already typed keep it open. */
  const quietCard = mode === 'outcome';
  const hint = asking ? HINT.outcome : HINT[mode];
  const box = quietCard && !asking && !wordsOf(id) ? ''
    : `<textarea class="iv-box" rows="1" data-keep="${esc(boxKey(id))}" placeholder="${esc(hint)}" aria-label="${esc(hint)}"></textarea>`;
  let acts;
  if (asking) {
    acts = `<div class="iv-what"><div class="picks">${whatLabels(id).map(t => `<button type="button" class="btn" aria-pressed="${my.pick[id] === t}" data-act="iv-pick" data-id="${esc(id)}" data-key="${esc(t)}">${esc(t)}</button>`).join('')}</div>` +
      `<div class="btns">${ui.save({ act: 'iv-what-save', data: { id }, need: my.pick[id] ? '' : PICK_FIRST, also: ui.quiet('Close', 'iv-what', { id }) })}</div></div>`;
  } else if (adding) {
    acts = `<div class="panel iv-add"><label class="field"><span class="cap">The interview, in your words. The day, who, and how.</span><textarea rows="2" data-keep="${esc(roundKey(id))}" aria-label="The interview, in your words"></textarea></label>` +
      `<div class="btns">${ui.save({ label: 'Add this interview', act: 'iv-round-save', data: { id }, box: roundKey(id), empty: ROUND_FIRST, also: ui.quiet('Close', 'iv-round', { id }) })}</div></div>`;
  } else {
    const kind = solid && !quietCard ? 'main' : 'outline';
    /* a Prepare me or a Debrief in More whose round he pressed says so, and stays off while its press waits or runs */
    const item = s => { const p = ROUND.has(s.action) ? roundPress(id, s) : {}, on = p.state && p.state !== 'none';
      return { label: s.label, act: ACT[s.action], data: { id, label: s.label, disabled: on && STATE_EDGE[p.state] === 'claude' }, mark: on ? p.tag : '' }; };
    /* the main step: a button until he pressed it for this round, then its state with Undo while it waits */
    let first = '';
    if (main && st.state && st.state !== 'none') first = ui.stateTag({ state: st.state === 'held' ? 'held' : st.state, key: st.id, undo: st.undo, said: st.line, result: st.line, reason: st.line });
    else if (main) first = quietCard ? ui.quiet(main.label, ACT[mode], { id }) : `<span class="press">${ui.button(main.label, ACT[mode], kind, { id, label: main.label })}</span>`;
    const gives = mode === 'debrief' && st.state === 'none' ? `<p class="cap">${esc(DEBRIEF_SAY)}</p>` : '';
    const how = st.state === 'waiting' && st.line ? `<p class="cap how-run">${esc(st.line)}</p>` : '';
    /* Ask the coach only where this view can ask Claude, as Profile draws Ask about my search (old row 2224) */
    const coach = typeof P.canChat === 'function' && P.canChat() ? ui.quiet('Ask the coach', 'iv-coach', { id }) : '';
    const later = P.roomLater(id) ? `<p class="cap">${esc(P.roomLater(id))}</p>` : '';
    acts = `<div class="btns iv-btns${quietCard ? ' iv-quiet' : ''}">${first}${coach}${ui.more(more.map(item), { title: iv.co, sub: iv.role })}</div>${gives}${how}${later}`;
  }
  return `<div class="card iv-card${state ? ' ' + ui.edge(state) : ''}" data-id="${esc('iv-' + id)}">${top}${line}${roundList}${loggedHtml}${box}${acts}</div>`;
}
/* whose move it is, in one line: the interviews whose next step is his, the ones that wait for Claude, the rest wait on the company */
function countLine(open) {
  let mine = 0, claude = 0, them = 0;
  for (const iv of open) {
    const s = stepsOf(iv)[0], st = s && ROUND.has(s.action) ? roundPress(iv.id, s).state : '';
    if (STATE_EDGE[st] === 'claude') claude++; else if (st === 'none') mine++; else if (!s || s.action === 'outcome') them++;
  }
  return [mine ? `${P.plural(mine, 'interview')} with a step for you.` : '', claude ? `${claude} ${claude === 1 ? 'waits' : 'wait'} for Claude.` : '',
    them ? `${them} ${them === 1 ? 'waits' : 'wait'} on the company.` : ''].filter(Boolean).join(' ');
}
/* an invite on a role he ended, which Home holds as a mail (finding day-1 of the check of T27 session 4): the mail read writes nothing, so
   Open now shows it too, with its clause, its subject and Home's own button, What happened with An interview invite picked, and once he
   said what happened, that press with its state. It goes before the rooms, and its button is solid when no room's step is his. */
const invites = () => arr(obj(PD.home).steps).filter(s => s && s.kind === 'heldmail' && s.pick === 'INTERVIEW' && P.role(String(s.id)));
function inviteOf(s, solid) {
  const id = String(s.id), key = P.heldKey(id), pick = s.pickLabel && P.store.fitsFrom('what', id, s.pickLabel) ? String(s.pickLabel) : '';
  const act = key ? ui.pressTag(key) : pick ? ui.button('What happened', 'hm-held-what', solid ? 'main' : 'outline', { id, pick }) : ui.button('Open the role', 'open-role', 'outline', { id });
  const edge = key ? STATE_EDGE[obj(P.pressed(key)).state] || '' : 'you';
  return `<div class="card iv-card iv-invite${edge ? ' ' + ui.edge(edge) : ''}" data-id="${esc('iv-invite-' + id)}"><div class="iv-top"><div><h3>${esc(s.co || '')}</h3><p class="cap">${esc(s.role || '')}</p></div>` +
    `<span class="iv-corner">${ui.tag('Invite', key ? 'muted' : 'you')}${ui.quiet('Open the record', 'open-role', { id })}</span></div><p class="iv-line">${esc(s.line || '')}</p>` +
    `${s.subject ? `<p class="said">${esc(s.subject)}</p>` : ''}<div class="btns iv-btns">${act}</div></div>`;
}
function drawOpen() {
  const open = arr(IV().open), inv = invites();
  /* with past interviews beside it, none is open now: No interview yet would read as if he never had one (the check of T27 session 3) */
  if (!open.length && !inv.length) return ui.sec('Open now', ui.empty(`${arr(IV().past).length ? 'No interview open now.' : 'No interview yet.'} When a company invites you, it shows here with its day and one button.`));
  /* one solid button a screen: the first interview whose next step is his */
  const lead = open.find(iv => { const s = stepsOf(iv)[0]; return s && s.action !== 'outcome'; });
  const cap = [inv.length ? `${P.plural(inv.length, 'invite')} on ${inv.length === 1 ? 'a role' : 'roles'} you ended.` : '', countLine(open)].filter(Boolean).join(' ');
  return ui.sec('Open now', inv.map((s, k) => inviteOf(s, !lead && !k)).join('') + open.map(iv => cardOf(iv, iv === lead)).join(''), { cap });
}
function drawPast() {
  const past = arr(IV().past);
  if (!past.length) return ui.sec('Past interviews', ui.empty('None yet.'));
  /* the one list of past interviews. Profile leads here and no longer repeats it. */
  return ui.sec('Past interviews', `<div class="card"><ol class="tl iv-past">${past.map(p => `<li><span>${esc(p.date || '')}</span><span><strong>${esc(p.who || '')}</strong><span class="iv-out">${esc(p.outcome || '')}</span></span></li>`).join('')}</ol></div>`,
    { cap: P.plural(past.length, 'interview') + ', newest first.' });
}
/* Daily training: the link to his training page, the one button of this screen. With no link the section is not shown (shown below). */
const trainingUrl = () => String(obj(IV().training).url || '');
function drawTraining() {
  const t = obj(IV().training);
  if (!trainingUrl()) return '';
  const say = arr(t.lines).filter(Boolean).slice(0, 2).map(l => `<p>${esc(l)}</p>`).join('');
  return ui.sec('Daily training', `<div class="card iv-train">${say}<div class="btns"><a class="btn main" href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.label || 'Open my training')}</a></div></div>`);
}

/* Prepare me and Debrief: one press of the round of the step he tapped (its label), with his box after the round. The store form, so a
   press of another round stays as it is. */
function pressRound(action, id, label) {
  const r = P.role(id);
  if (!r) return;
  const w = wordsOf(id), key = action + ':' + id, line = action === 'prep' ? `Prepare me for ${r.co}` : `Debrief ${r.co}`;
  const b = P.press(action, roundArgs(id, stepOf(id, action, label), w), [id], { key });
  if (!b) return;
  P.keep(boxKey(id), '');
  P.note(`${line}. Waiting for Claude.`, { undo: () => { P.undo(b.id); if (w) P.keep(boxKey(id), w); }, sub: P.howRunOf([action]) });
}
P.on('iv-prep', d => pressRound('prep', String(d.id), d.label));
P.on('iv-debrief', d => pressRound('debrief', String(d.id), d.label));
/* Where the keyboard stands after What happened opens, shuts or saves. Its answers, Save and Close are buttons the draw before did not hold,
   so the shell cannot find the pressed one again and would put focus on the first link of the screen, on another card.
   The card says where it goes: the first choice in the list that fits. */
function focusCard(id, sels) {
  const card = Array.from(document.querySelectorAll('#view .iv-card')).find(x => x.getAttribute('data-id') === 'iv-' + id) || null;
  if (!card) return;
  for (const s of sels) { const el = Array.from(card.querySelectorAll(s)).find(x => !x.disabled); if (el) { el.focus({ preventScroll: true }); return; } }
}
/* What happened: the box and the answers open in place. On a card that waits on him the box is already there. */
P.on('iv-what', d => {
  const id = String(d.id); if (!openOf(id)) return;
  my.what[id] = !my.what[id]; my.round[id] = false; if (!my.what[id]) my.pick[id] = '';
  P.render();
  focusCard(id, my.what[id] ? ['[data-act="iv-pick"]'] : ['[data-act="iv-what"]', '[data-act="more"]']);
});
/* What happened opened from Home's interview step: this card with its answers open and the one box under them, which holds the words
   he typed on Home, since both read prep-words:<id>. pick, a label, comes picked where the room still takes it, so Save is on at once and
   nothing is written until he presses it (a held cancel mail on Home). false when the role has no card here, so Home opens the record. */
P.provide('openWhat', (id, pick) => {
  id = String(id); if (!openOf(id)) return false;
  my.what[id] = true; my.round[id] = false; my.pick[id] = pick && whatLabels(id).includes(String(pick)) ? String(pick) : '';
  P.go('interviews', 'open');
  const card = Array.from(document.querySelectorAll('#view .iv-card')).find(x => x.getAttribute('data-id') === 'iv-' + id);
  if (card && card.scrollIntoView) card.scrollIntoView({ block: 'center' });
  focusCard(id, ['[data-act="iv-pick"][aria-pressed="true"]', '[data-act="iv-pick"]']);
  return true;
});
P.on('iv-pick', d => { my.pick[String(d.id)] = d.key; P.render(); });
P.on('iv-what-save', d => {
  const id = String(d.id), iv = openOf(id), choice = my.pick[id], what = P.store.whatOf(choice);
  if (!iv || !choice || !what) return;
  const w = wordsOf(id);
  /* the box's words go with the answer, and Undo puts them back in the box */
  const p = P.press({ key: whatKey(id, what), line: `What happened at ${iv.co}: ${choice}`, agent: 'presses', atOnce: true, what, words: w || undefined, undo: w ? () => P.keep(boxKey(id), w) : undefined });
  if (!p) return;
  my.what[id] = false; my.pick[id] = '';
  P.keep(boxKey(id), '');
  focusCard(id, ['[data-act="undo"]', '[data-act="more"]']);
});
/* Add an interview: a box in place under the card. Add this interview writes round-add, and the round shows on the card at once. */
P.on('iv-round', d => { const id = String(d.id); my.round[id] = !my.round[id]; my.what[id] = false; P.render(); focusCard(id, my.round[id] ? ['textarea[data-keep]'] : ['[data-act="more"]']); });
P.on('iv-round-save', d => {
  const id = String(d.id), r = P.role(id), w = P.kept(roundKey(id)).trim();
  if (!r || !w) return;
  const b = P.press('round-add', { row: id, words: w.slice(0, 3000) }, [id], { key: 'round:' + id });
  if (!b) return;
  my.round[id] = false;
  P.keep(roundKey(id), '');
  P.note(`An interview added at ${r.co}. Done at once.`, { undo: () => { P.undo(b.id); P.keep(roundKey(id), w); } });
}, { writes: true });
/* Ask the coach: the coach chat of this interview */
P.on('iv-coach', d => { P.chat('coach', String(d.id)); });

P.reg('interviews', {
  open: { draw: drawOpen, count: () => { const v = obj(obj(PD.side).interviews).open, n = invites().length; return typeof v === 'number' ? v + n : n || null; } },
  past: { draw: drawPast, count: () => arr(IV().past).length || null },
  training: { draw: drawTraining, shown: () => !!trainingUrl() },
});
})();
