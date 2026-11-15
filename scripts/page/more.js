/* more.js: the chats, the files beside the page, the full records and the rest of the profile. Ported from the old page
   (archive/control_page_t16/control_page.html): the records 992, the profile 2114, Copy 2462, the PDF 2489, Download 2521 and the chats 2533 to 2735.
   P.chat(kind, id, first)   the one chat of the old page: kind role (a role's record), coach (an interview) or search (his whole search).
                             first goes in its box. It returns false, and says why in a line, when this view cannot ask Claude.
                             P.chat.open, add, close and isOpen are core.js's panel, which the chat is drawn in.
   P.canChat(), P.chatKnown()  this view can ask Claude, and the Claude app answered whether it can.
   P.record(id)              a role's full record from apps/<chunk>.json, a promise of the record or null. One file is fetched once.
   P.rec(id)                 the same for a draw: the record, null when it is not there or did not load, undefined while it loads.
   P.recFailed(id)           its file did not load, so a screen says P.recordFailed.
   P.profileMore()           the rest of the profile from profile.json, fetched when Profile first shows and kept in PD.profile:
                             true once it is in, false when it did not load (P.profileFailed says so), undefined while it loads.
   P.oldMore()               the rest of each row of Set aside and Ended from roles_old.json, fetched once a list, a row or a
                             record needs it and put in its row: true, false (P.oldFailed says so) or undefined, as above.
   P.text(key)               a text of files.json, by its path or by its key in PD.texts, for a draw: the text, null, or undefined while it loads.
   P.pdf(path)               the pages of a PDF beside the page as images, for a draw: a list, null when it cannot be drawn here, undefined while it is drawn.
   P.file(path, o)           opens a text or a PDF in the drawer, over what is open. o: { title, name } where name is the file name Download gives.
   P.download(path, name)    hands the file to the downloads capability. P.canDownload() says whether this view has it.
   P.copy(text)              puts the text on the clipboard: a promise of true, or false after a line that says the browser refused. */
(function () {
'use strict';
const P = window.P;
if (!P) return;
const PD = P.d || {};
const LIVE = (window.LIVE && typeof window.LIVE === 'object') ? window.LIVE : {};
const arr = v => Array.isArray(v) ? v : [];
const obj = v => (v && typeof v === 'object') ? v : {};
const esc = P.esc;
const FILE = Object.assign({ profile: 'profile.json', files: 'files.json', apps: 'apps/{n}.json', chat: 'chat.json', old: 'roles_old.json' }, obj(LIVE.files));
const getJson = path => fetch(path, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.json(); });
const draw = () => { if (typeof P.render === 'function') P.render(); };

/* ---------- what this view can do: ask Claude (sample) and save a file (downloads), each lit when its answer comes ---------- */
const OFF = 'This view cannot ask Claude, so the chats are off here.';
const K = { known: false, sample: null, tools: true, max: 262144, downloads: null, off: OFF };
(() => {
  const W = window.claude;
  if (!W || typeof W.use !== 'function') { K.known = true; return; }
  Promise.resolve().then(() => W.use('sample')).then(async s => {
    K.sample = typeof s === 'function' ? s : null;
    /* the button tool goes only where this view runs it, and the chat keeps under what Claude reads at once */
    if (K.sample && typeof K.sample.limits === 'function') {
      const l = await Promise.resolve().then(() => K.sample.limits()).catch(() => null);
      K.tools = !!(l && l.tools); K.max = Number(l && l.maxPromptBytes) || K.max;
    }
  }, () => { K.sample = null; }).then(() => { K.known = true; draw(); });
  Promise.resolve().then(() => W.use('downloads')).then(x => { K.downloads = x && typeof x.save === 'function' ? x : null; draw(); }, () => { K.downloads = null; });
})();
P.canChat = () => !!K.sample;
P.chatKnown = () => K.known;
P.canDownload = () => !!K.downloads;

/* ---------- a role's full record, apps/<chunk>.json, each file fetched once ---------- */
P.recordFailed = 'The record did not load. Reload the page.';
const CHUNKS = new Map(), RECS = new Map(), FAIL = new Set(), ASKED = new Set();
function loadChunk(n) {
  const had = CHUNKS.get(n);
  if (had && !had.failed) return had.p;
  const c = { failed: false, p: null };
  c.p = getJson(String(FILE.apps).replace('{n}', encodeURIComponent(n))).then(j => obj(obj(j).rows), e => { c.failed = true; throw e; });
  CHUNKS.set(n, c);
  return c.p;
}
/* A file that did not load is asked again by the next P.record, never by a draw (P.rec), so a page with a missing file asks once a draw */
P.record = id => {
  id = String(id);
  if (RECS.has(id) && !FAIL.has(id)) return Promise.resolve(RECS.get(id));
  const r = obj(PD.roles)[id];
  if (!r || r.chunk == null) { RECS.set(id, null); return Promise.resolve(null); }
  return loadChunk(r.chunk).then(rows => {
    for (const [k, v] of Object.entries(rows)) if (v && typeof v === 'object') { RECS.set(k, v); FAIL.delete(k); }
    if (!RECS.has(id) || FAIL.has(id)) { RECS.set(id, null); FAIL.delete(id); }
    return RECS.get(id);
  }, () => { FAIL.add(id); RECS.set(id, null); return null; });
};
P.rec = id => {
  id = String(id);
  if (RECS.has(id)) return RECS.get(id);
  if (!ASKED.has(id)) { ASKED.add(id); P.record(id).then(() => { ASKED.delete(id); draw(); }); }
  return undefined;
};
P.recFailed = id => FAIL.has(String(id));

/* ---------- the rest of the profile, profile.json, when Profile first shows ---------- */
P.profileFailed = 'The rest of your profile did not load. Reload the page.';
const PF = { state: undefined, p: null };
P.profileMore = () => {
  if (PF.state !== undefined || PF.p) return PF.state;
  PF.p = getJson(FILE.profile).then(j => {
    if (!PD.profile || typeof PD.profile !== 'object') PD.profile = {};
    /* the build writes the short parts in the page and the rest in the file: what the page holds stays */
    for (const [k, v] of Object.entries(obj(j))) if (!(k in PD.profile)) PD.profile[k] = v;
    PF.state = true;
  }, () => { PF.state = false; if (P.at.tab === 'profile') P.note(P.profileFailed); }).then(draw);
  return undefined;
};
P.hook('render', () => { if (P.at.tab === 'profile' && !PF.p) P.profileMore(); });

/* ---------- the rest of the older rows, roles_old.json ----------
   A row of Set aside or Ended comes with the fields every count, search, press and What happened reads, marked old. The rest of
   every such row is in one file keyed as PD.roles is, fetched once, put in each row, and the page draws again. A page whose rows
   came whole never asks. */
P.oldFailed = 'The older roles did not load. Reload the page.';
const OLD = { state: undefined, p: null };
P.oldMore = () => {
  if (OLD.state !== undefined || OLD.p) return OLD.state;
  const short = Object.entries(obj(PD.roles)).filter(([, r]) => r && r.old);
  if (!short.length) return (OLD.state = true);
  OLD.p = getJson(FILE.old).then(j => {
    for (const [id, r] of short) { Object.assign(r, obj(obj(j)[id])); r.old = false; }
    OLD.state = true;
  }, () => { OLD.state = false; }).then(draw);
  return undefined;
};

/* ---------- the texts beside the page, files.json, and the PDFs ---------- */
const TEXT_FAIL = 'The text did not load. Reload the page.', TEXT_NONE = 'This text is not on this page.';
const PDF_OFF = 'This page cannot draw the PDF here. Download shows it.';
const T = { p: null, all: null, failed: false };
const keyOfPath = p => String(p).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
function loadTexts() {
  if (!T.p) T.p = getJson(FILE.files).then(j => { T.all = obj(j); T.failed = false; }, () => { T.failed = true; }).then(draw);
  return T.p;
}
P.text = key => {
  key = String(key == null ? '' : key);
  if (T.all) {
    if (typeof T.all[key] === 'string') return T.all[key];
    const path = Object.keys(T.all).find(p => keyOfPath(p) === key);
    return path == null || typeof T.all[path] !== 'string' ? null : T.all[path];
  }
  if (T.failed) return null;
  loadTexts();
  return undefined;
};
P.textFailed = () => T.failed;
/* A PDF is drawn on the page by pdf.js from cdnjs, the host the page rules let a script come from, at the address and version of the old
   page. Its worker starts from a blob, which pdf.js makes itself for a worker on another host. Each page is kept as an image, up to six. */
const PDFJS = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/';
const PDFS = new Map();
let pdfjsP = null;
const loadPdfjs = () => (pdfjsP = pdfjsP || new Promise((ok, no) => {
  const sc = document.createElement('script');
  sc.src = PDFJS + 'pdf.min.js';
  sc.onload = () => { const lib = window.pdfjsLib; if (!lib) { no(new Error('no pdf.js')); return; } lib.GlobalWorkerOptions.workerSrc = PDFJS + 'pdf.worker.min.js'; ok(lib); };
  sc.onerror = () => no(new Error('pdf.js blocked'));
  document.head.appendChild(sc);
}).catch(e => { pdfjsP = null; throw e; }));
async function drawPdf(path) {
  try {
    const lib = await loadPdfjs();
    const r = await fetch(path, { cache: 'no-cache' });
    if (!r.ok) throw new Error(String(r.status));
    const doc = await lib.getDocument({ data: new Uint8Array(await r.arrayBuffer()), verbosity: 0 }).promise, out = [];
    for (let n = 1; n <= Math.min(doc.numPages, 6); n++) {
      const pg = await doc.getPage(n), vp = pg.getViewport({ scale: 1.6 }), c = document.createElement('canvas');
      c.width = Math.ceil(vp.width); c.height = Math.ceil(vp.height);
      await pg.render({ canvasContext: c.getContext('2d'), viewport: vp }).promise;
      out.push(c.toDataURL('image/png'));
    }
    PDFS.set(path, out);
  } catch (e) { PDFS.set(path, null); }
  draw();
}
P.pdf = path => {
  path = String(path || '');
  if (PDFS.has(path)) return PDFS.get(path);
  PDFS.set(path, undefined);
  drawPdf(path);
  return undefined;
};
const isPdf = path => /\.pdf$/i.test(String(path));
const baseOf = path => String(path).split('/').pop();
const nameOf = path => String(obj(obj(PD.texts)[keyOfPath(path)]).name || baseOf(path));
function fileView(path, o) {
  const title = o.title || nameOf(path);
  let body, acts = '';
  if (isPdf(path)) {
    const pages = P.pdf(path);
    body = pages === undefined ? '<p class="cap">Drawing the PDF.</p>' : !pages || !pages.length ? `<p class="empty">${esc(PDF_OFF)}</p>`
      : pages.map((src, i) => `<img class="pdf-page" alt="${esc(`Page ${i + 1} of ${title}`)}" src="${esc(src)}">`).join('');
    if (K.downloads) acts = P.ui.button('Download', 'file-download', 'main', { path, name: o.name || '' });
  } else {
    const t = P.text(path);
    body = t === undefined ? '<p class="cap">Opening it.</p>' : t === null ? `<p class="empty">${esc(T.failed ? TEXT_FAIL : TEXT_NONE)}</p>` : `<div class="filetext">${esc(t)}</div>`;
    if (typeof t === 'string') acts = P.ui.copy(t);
  }
  return { title, body: (acts ? `<div class="btns file-acts">${acts}</div>` : '') + `<div class="file-view">${body}</div>` };
}
P.file = (path, o) => {
  path = String(path || '');
  if (!path) return;
  o = obj(o);
  /* a text that did not load is asked again when he opens one */
  if (!isPdf(path) && T.failed) { T.p = null; T.failed = false; }
  if (isPdf(path) && PDFS.has(path) && PDFS.get(path) === null) PDFS.delete(path);
  P.drawer.open({ key: 'file-' + path, draw: () => fileView(path, o) });
};
P.opener('file', path => P.file(path));
/* A file's name for Download: the name given, else the file's own, in letters, digits, dots, hyphens and underscores */
const fileName = (name, path) => {
  const ext = (/\.[A-Za-z0-9]{1,5}$/.exec(baseOf(path)) || [''])[0];
  const n = String(name || '').replace(/[^A-Za-z0-9 ._-]+/g, '').trim().replace(/\s+/g, '_');
  return n ? (ext && !n.toLowerCase().endsWith(ext.toLowerCase()) ? n + ext : n) : baseOf(path);
};
const DL_OFF = 'This view cannot save a file here.', DL_GONE = 'The file is not beside this page, so it did not download. Say it in a chat.', DL_FAIL = 'The download did not work. Press Download again.';
P.download = (path, name) => {
  path = String(path || '');
  if (!K.downloads || !path) { P.note(DL_OFF); return Promise.resolve(false); }
  return fetch(path, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.blob(); })
    .then(blob => Promise.resolve().then(() => K.downloads.save({ filename: fileName(name, path), data: blob })).then(() => true,
      e => { if (!(e && e.code === 'declined')) P.note(DL_FAIL); return false; }),   /* he said no: nothing to say */
    () => { P.note(DL_GONE); return false; });
};
P.on('file-download', d => { P.download(d.path, d.name); });
const COPY_NO = 'Your browser refused the copy. Open the text and select it to copy it yourself.';
P.copy = text => {
  text = String(text == null ? '' : text);
  const old = () => {
    const t = document.createElement('textarea');
    t.value = text; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
    document.body.appendChild(t); t.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    t.remove();
    return ok;
  };
  return Promise.resolve().then(() => (navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText(text).then(() => true, old) : old()))
    .catch(old).then(ok => { if (!ok) P.note(COPY_NO); return !!ok; });
};

/* ---------- the chats ---------- */
/* Ask about this role on a record, Ask the coach on an interview, Ask about my search on Home and Profile. Each turn sends the
   instructions of its kind from chat.json, the record as JSON and the chat so far. The one tool puts a button in the chat for a press
   of the closed list, and he presses it himself: it writes the document the real button writes (P.press). A chat lives until the page
   reloads. Nothing of it is saved. */
const LINE = {
  rules: 'The chat did not load its rules, so nothing was sent. Reload the page and send it again.',
  record: 'The full record did not load, so nothing was sent. Reload the page and send it again.',
  cut: 'The answer was cut short. Ask for the rest.', none: 'Claude did not answer. Send it again.', stopped: 'Stopped.',
  busy: 'Claude is busy right now. Wait a minute, then send it again.', sign: 'Sign in to Claude again, then send it again.',
  long: 'This is too long for Claude to read at once. Ask it shorter.', refused: 'Claude did not answer that. Ask it another way.',
  denied: 'Claude is not allowed to answer on this page, so the chats are off.',
};
/* what each answer uses, usage_facts.CHATS: Claude answers as the one who views the page, so it counts toward their plan */
const CHAT_USES = 'Each answer uses your Claude plan.';
const KIND = {
  role: { title: 'Ask about this role', box: 'Ask about this role', cap: `Claude answers from this record and your rules. A draft here is not checked by the reviewer. ${CHAT_USES} Nothing here is kept.` },
  coach: { title: 'Ask the coach', box: 'Ask the coach about this interview', cap: `Claude answers from this record and your rules. ${CHAT_USES} Nothing here is kept.` },
  search: { title: 'Ask about my search', box: 'Ask about your search', cap: `Claude answers from your advice, your roles and your rules. ${CHAT_USES} Nothing here is kept.` },
};
/* the closed lists of what each chat may offer, as on the old page (2540) */
const OFFER = { role: ['radar-pass', 'pass-row', 'mark-sent', 'outcome', 'round-add', 'send-mode', 'judge', 'judge-row', 'build', 'build-part', 'change', 'send-chrome', 'prep', 'debrief'], coach: ['outcome', 'round-add', 'prep', 'debrief'],
  search: ['judge', 'judge-row', 'build', 'build-part', 'send-chrome', 'prep', 'debrief', 'replies-read', 'advise'] };
/* Ask about my search offers a press on the roles it names, or one that names none */
const NO_ROW = { 'replies-read': { key: 'run:mail', line: 'Read my mail', agent: 'mail' }, advise: { key: 'run:advise', line: 'Write new advice', agent: 'weekly' } };
/* a press that needs the box of a switch first, as page_model.PRESS_BOX names it for Home and Settings, Setup (a test holds the two the
   same). While that box reads Not set yet, its button stays off with the line of what it waits for (boxFirst of s-settings.js), the
   tool tells Claude so, and it is on once he saves the box. Read my mail wrote a press no run can do (F2 of the check of T27 session 5). */
const BOX = { 'replies-read': 'replies.mailbox' };
const waitOf = o => (BOX[o.action] && P.provided('boxFirst') && P.call('boxFirst', BOX[o.action])) || '';
const WORDS_OF = new Set(['judge', 'judge-row', 'build', 'build-part', 'change', 'prep', 'debrief', 'outcome', 'round-add']);
const PART_WORD = { cv: 'CV', letter: 'letter', outreach: 'messages' };
/* the label of an answer of What happened and every answer the page knows, as the store reads them from the page's own words */
const whatWord = v => (P.store && typeof P.store.whatWord === 'function' ? P.store.whatWord(v) : '');
const whatValues = () => (P.store && typeof P.store.whatValues === 'function' ? P.store.whatValues() : []);
const MODE_WORD = { chrome: 'Claude sends it in Chrome', 'chrome-step': 'Claude fills the form and you send it', you: 'You send it', email: 'You send it by mail', check: 'Claude checks how it goes in' };
const ACT = id => arr(LIVE.actions).find(a => a && a.id === id) || null;
/* the values an argument takes, from the pattern of config/actions.toml when it is a plain list such as chrome|you|email */
const valuesOf = (id, arg, or) => { const p = String(obj(obj(ACT(id)).args)[arg] || ''); return /^[a-z-]+(\|[a-z-]+)+$/i.test(p) ? p.split('|') : or; };
const isRadar = id => /^R\d+$/.test(String(id));
/* whether a press of this action fits this role now: the store's own test (its from list, the answer of What happened, a hold, a build
   that waits), the kind of row it takes, and what the old page checked beside it: no build of a role whose posting needs a language he
   does not speak, and no build nor one part of it from a chat of a gambling role while his switch says ask (he answers Build it? on its
   record, and the engine takes no part before that, canPart of the old page 1166), nor while it says never (P.store.never). At flag or build
   the engine builds it and states the flag. His switch is read by the store alone (P.store.asks, ruling 20). */
const asksFirst = r => !!(P.store && typeof P.store.asks === 'function' && P.store.asks(r.id));
function fitsRole(aid, id, extra) {
  const a = ACT(aid), r = P.role(id);
  if (!a || !r || (P.visible && !P.visible(id))) return false;
  const want = obj(a.args);
  if (a.rows !== 'rows' && !(isRadar(id) ? 'radar_id' in want : 'row' in want)) return false;
  if ((aid === 'build' || aid === 'build-part') && (r.lang || asksFirst(r) || (P.store && P.store.never && P.store.never(aid, id)))) return false;
  /* a room whose round they cancelled or moved, with no round after it, has no Prepare me and no Debrief to offer (C2 of T27) */
  if ((aid === 'prep' || aid === 'debrief') && typeof P.roomOff === 'function' && P.roomOff(id)) return false;
  return !P.store || typeof P.store.fits !== 'function' || P.store.fits(aid, id, extra);
}
/* why an offer shows no button, as the tool tells Claude, or '' when it shows one */
function offerWhy(c, o) {
  if (!OFFER[c.kind].includes(o.action)) return 'That press is not one this chat offers, so no button is shown.';
  if ((o.action === 'build-part' || o.action === 'change') && !PART_WORD[o.part]) return 'Name the part, cv, letter or outreach, so no button is shown yet.';
  if (o.action === 'outcome' && !whatWord(o.what)) return `Name what happened, one of ${valuesOf('outcome', 'what', whatValues()).join(', ')}, so no button is shown yet.`;
  if (o.action === 'send-mode' && !MODE_WORD[o.mode]) return `Name how it goes in, one of ${Object.keys(MODE_WORD).join(', ')}, so no button is shown yet.`;
  if (o.action === 'round-add' && !o.words) return 'Say in his words what the round was, so no button is shown yet.';
  if (NO_ROW[o.action]) return c.kind === 'search' && ACT(o.action) ? '' : 'That press does not fit here, so no button is shown.';
  const extra = o.action === 'outcome' ? { what: o.what } : o.action === 'send-mode' ? { mode: o.mode } : o.part ? { what: o.part } : {};
  if (c.kind !== 'search') return fitsRole(o.action, c.id, extra) ? '' : 'That press does not fit this role now, so no button is shown.';
  const ok = o.rows.length > 0 && (o.action === 'build' ? o.rows.length <= 12 : o.rows.length === 1) && o.rows.every(r => fitsRole(o.action, r, extra));
  return ok ? '' : 'That press does not fit those roles now, so no button is shown.';
}
/* the press an offer stands for, in the form a screen's button gives P.press, so its documents are the real button's */
function specOf(c, o) {
  if (NO_ROW[o.action]) return Object.assign({}, NO_ROW[o.action]);
  const rows = c.kind === 'search' ? o.rows : [c.id], id = rows[0], co = obj(P.role(id)).co || 'this role', words = o.words || undefined;
  if (rows.length > 1) return { key: 'build:chat-' + rows.join('-'), covers: rows.map(r => 'build:' + r), line: n => `Build ${P.plural(n, 'role')}`, agent: 'build', words };
  switch (o.action) {
    case 'radar-pass': case 'pass-row': return { key: 'pass:' + id, line: `${co} passed`, agent: 'judge', atOnce: true };
    case 'mark-sent': return { key: 'sent:' + id, line: `${co} marked as sent`, agent: 'presses', atOnce: true };
    /* They cancelled or moved it is a press of its own key, as on Interviews and the record, so a later answer never takes its place */
    case 'outcome': return { key: (o.what === 'CANCELLED' ? 'cancel:' : 'what:') + id, line: `What happened at ${co}: ${whatWord(o.what)}`, agent: 'presses', atOnce: true, what: o.what, words };
    case 'round-add': return { key: 'round:' + id, line: `A round at ${co}`, agent: 'presses', atOnce: true, words };
    case 'send-mode': return { key: 'mode:' + id, line: `How ${co} goes in: ${MODE_WORD[o.mode]}`, agent: 'presses', atOnce: true, value: o.mode };
    case 'judge': case 'judge-row': return { key: 'judge:' + id, line: 'Judge ' + co, agent: 'judge', words };
    case 'build': return { key: 'build:' + id, line: 'Build ' + co, agent: 'build', words };
    case 'build-part': return { key: 'part:' + id, line: `Build only the ${PART_WORD[o.part]} for ${co}`, agent: 'build', part: o.part, words };
    case 'change': return { key: 'part:' + id, line: `Change the ${PART_WORD[o.part]} for ${co}`, agent: 'build', part: o.part, words };
    case 'send-chrome': return { key: 'send:' + id, line: 'Send in Chrome: ' + co, agent: 'send', chrome: true };
    case 'prep': return { key: 'prep:' + id, line: 'Prepare me for ' + co, agent: 'coach', words };
    case 'debrief': return { key: 'debrief:' + id, line: 'Debrief ' + co, agent: 'coach', words };
  }
  return null;
}
let chatP = null;
const chatJson = () => (chatP = chatP || getJson(FILE.chat).catch(e => { chatP = null; throw e; }));
/* What a chat of a role reads: the row, its whole record without the PDFs, and what he pressed since the build */
function recordForChat(id) {
  const r = Object.assign({}, obj(RECS.get(id)));
  r.files = arr(r.files).map(f => { const { download, ...rest } = obj(f); return rest; });
  const o = P.store && typeof P.store.overlay === 'function' ? obj(P.store.overlay(id)) : {};
  return { row: P.role(id) || null, record: r, since_the_build: { stage: P.stageNow(id), passed: o.passed || '', sent_by_you: o.sentOn || '', what_happened: o.what || null, rounds: arr(o.rounds), how_it_goes_in: o.mode || '' } };
}
/* What Ask about my search reads: the open advice, what he set aside, the counts by list and the roles in play */
function searchRecord() {
  const A = obj(PD.advice), hid = new Set(arr(A.hiddenForGood).map(String));
  const off = id => hid.has(String(id)) || !!(P.store && typeof P.store.saved === 'function' && P.store.saved('advice', id));
  const row = id => { const r = obj(P.role(id)); return { id, company: r.co || '', role: r.role || '', stage: P.stageNow(id), next: obj(r.next).day || '', verdict: r.v || '' }; };
  const ids = (list, most) => P.ids(list).slice(0, most || 30).map(row);
  return { advice: arr(A.cards).filter(c => c && !off(c.id)).map(c => ({ id: c.id, topic: c.topic || '', title: c.title || '', why: c.why || null, press: obj(c.button).label || '' })),
    set_aside: arr(A.done).filter(d => d && d.state === 'aside').map(d => d.title), came_of_pressed: arr(A.done), counts: obj(PD.n),
    interviews: arr(obj(PD.interviews).open).map(x => row(String(obj(x).id))), replies: ids('replied'), to_send: ids('send'), to_decide: ids('decide'), to_build: ids('build') };
}
/* the one chat: { kind, id, log: [{ who, text, offers }], busy, ctrl, line } */
let CH = null;
const chips = c => { if (c.log.length) return []; if (c.kind === 'search') return arr(obj(PD.advice).chips); const r = obj(RECS.get(c.id)); return arr(c.kind === 'coach' ? r.coachChips : r.chatChips); };
const offerKey = (c, o) => { const s = specOf(c, o); return s ? s.key : ''; };
function offersHtml(c, n, m) {
  if (!arr(m.offers).length) return '';
  return `<div class="offers"><p class="cap">Press it yourself if you want it.</p>${m.offers.map((o, k) => { const w = waitOf(o); return (
    `<div class="offer">${P.ui.pressButton({ label: o.label, act: 'chat-offer', key: offerKey(c, o), data: { m: n, k, disabled: !!w } })}${o.words ? `<p class="offer-words">${esc(o.words)}</p>` : ''}${o.why ? `<p class="cap">${esc(o.why)}</p>` : ''}${w ? `<p class="cap">${esc(w)}</p>` : ''}</div>`); }).join('')}</div>`;
}
function live() {
  const c = CH;
  if (!c) return {};
  const last = c.log[c.log.length - 1];
  return { line: c.line, busy: c.busy, chips: chips(c), messages: c.log.map((m, n) => ({ who: m.who, text: m.text || (m.who === 'claude' && c.busy && m === last ? '...' : ''), copy: !(c.busy && m === last), more: offersHtml(c, n, m) })) };
}
const toEnd = () => { const log = document.querySelector('#chat .chat-log'); if (log) log.scrollTop = log.scrollHeight; };
function chatsOff(line) {
  K.sample = null; K.off = line; CH = null;
  if (P.chat.isOpen()) P.chat.close();
  P.note(line);
}
/* Codes that mean this view cannot ask Claude at all, so the chats go off, as the sample contract says */
const OFF_CODES = ['not_granted', 'sampling_disabled', 'not_declared', 'capability_disabled', 'capability_removed'];
async function send(text) {
  const c = CH;
  text = String(text || '').trim();
  if (!c || c.busy || !K.sample || !text) return;
  /* nothing was sent, so his question goes back in the box */
  const back = line => { c.line = line; if (!P.kept('chat-box')) P.keep('chat-box', text); draw(); };
  let ins = null;
  try { ins = await chatJson(); } catch (e) { back(LINE.rules); return; }
  if (c.kind !== 'search' && (!RECS.has(c.id) || FAIL.has(c.id))) await P.record(c.id);
  if (c.kind !== 'search' && FAIL.has(c.id)) { back(LINE.record); return; }
  if (CH !== c || c.busy) return;
  const instructions = String(obj(obj(ins)[c.kind]).instructions || '');
  c.log.push({ who: 'you', text });
  const msg = { who: 'claude', text: '', offers: [] };
  const turns = c.log.filter(m => m.text).map((m, i) => ({ role: m.who === 'you' ? 'user' : 'assistant', content: (i === 0 ? `${instructions}\n\n# The record, as JSON\n\n${JSON.stringify(c.kind === 'search' ? searchRecord() : recordForChat(c.id))}\n\n# His question\n\n` : '') + m.text }));
  /* the chat fits what Claude reads at once: the oldest answer and question after the first turn, which holds the rules and the record, leave first */
  const size = t => new TextEncoder().encode(t.map(m => m.content).join('')).length;
  while (turns.length > 3 && size(turns) > K.max - 8192) turns.splice(1, 2);
  c.log.push(msg);
  c.busy = true; c.line = ''; c.ctrl = typeof AbortController === 'function' ? new AbortController() : null;
  draw(); toEnd();
  const tool = {
    name: 'offer_press',
    description: `Put one button in the chat for a press of the closed list, ${c.kind === 'search' ? 'on the roles row names' : 'for this row only'}. They press it themselves. Use it only when they ask for the step or it is clearly their next step.`,
    inputSchema: { type: 'object', properties: { action: { type: 'string', enum: OFFER[c.kind] },
      ...(c.kind === 'search' ? { row: { type: 'string', description: 'The id of the role from the record, or several with spaces for build. None for replies-read and advise.' } } : {}),
      label: { type: 'string', description: 'The button text, a short verb phrase in plain words.' }, why: { type: 'string', description: 'One short sentence on why.' },
      words: { type: 'string', description: 'For judge, judge-row, build, build-part, change, prep and debrief: what he and you agreed the press should do, in his terms, in a few short sentences. For outcome and round-add: his words for what happened. He reads them under the button before he presses.' },
      part: { type: 'string', enum: Object.keys(PART_WORD), description: 'For build-part and change: the part, cv, letter or outreach (the messages).' },
      what: { type: 'string', enum: valuesOf('outcome', 'what', whatValues()), description: 'For outcome: what happened.' },
      mode: { type: 'string', enum: valuesOf('send-mode', 'mode', Object.keys(MODE_WORD)), description: 'For send-mode: how the application goes in.' } }, required: ['action', 'label'] },
    execute(input) {
      input = obj(input);
      const o = { action: String(input.action || ''), label: String(input.label || obj(ACT(input.action)).label || 'Press it').slice(0, 60), why: String(input.why || '').slice(0, 200),
        words: String(input.words || '').trim().slice(0, 3000), part: String(input.part || ''), what: String(input.what || ''), mode: String(input.mode || ''),
        rows: String(input.row || '').split(/\s+/).filter(Boolean) };
      const why = offerWhy(c, o);
      if (why) return why;
      msg.offers.push(o);
      draw();
      return waitOf(o) ? `The button is shown, off for now, with the line: ${waitOf(o)}` : 'The button is shown. They press it themselves if they want it.';
    },
  };
  try {
    const out = await K.sample(turns, Object.assign({ onText: e => { msg.text = String((e && e.text) || ''); draw(); }, signal: c.ctrl ? c.ctrl.signal : undefined, modelTier: 'default', cache: false }, K.tools ? { tools: [tool] } : {}));
    if (out && typeof out.text === 'string') msg.text = out.text;
    if (out && out.truncated) c.line = LINE.cut;
    /* a turn that ends with no words keeps its buttons under a fixed line. With no button either, it leaves, as a failed turn does */
    if (!msg.text.trim() && msg.offers.length) msg.text = msg.offers.length === 1 ? 'Here is the step.' : 'Here are the steps.';
    else if (!msg.text.trim()) { c.log.splice(c.log.indexOf(msg) - 1, 2); c.retry = text; c.line = LINE.none; }
  } catch (e) {
    const code = e && e.code;
    if (OFF_CODES.includes(code)) { c.busy = false; chatsOff(code === 'not_granted' ? LINE.denied : OFF); return; }
    /* a refused answer is withdrawn, so what streamed and any button leave. Any other keeps what Claude wrote */
    if (code === 'refused') { msg.text = ''; msg.offers = []; }
    else if (e && typeof e.text === 'string' && e.text) msg.text = e.text;
    if ((c.ctrl && c.ctrl.signal.aborted) || code === 'cancelled' || code === 'aborted' || (e && e.name === 'AbortError')) c.line = LINE.stopped;
    else if (code === 'rate_limited') c.line = LINE.busy;
    else if (code === 'session_expired') c.line = LINE.sign;
    else if (code === 'prompt_too_large') c.line = LINE.long;
    else if (code === 'refused' || (code === 'empty_completion' && !msg.offers.length)) c.line = LINE.refused;
    else if (code === 'tools_unavailable') { K.tools = false; c.line = LINE.none; }   /* the next turn goes without the button tool */
    else if (code !== 'empty_completion') c.line = LINE.none;
    if (!msg.text && msg.offers.length) msg.text = msg.offers.length === 1 ? 'Here is the step.' : 'Here are the steps.';
    if (!msg.text) { c.log.splice(c.log.indexOf(msg) - 1, 2); c.retry = text; }   /* no empty answer stays, so the next turn sends none */
  }
  c.busy = false; c.ctrl = null;
  if (c.retry) { if (!P.kept('chat-box')) P.keep('chat-box', c.retry); c.retry = ''; }
  draw(); toEnd();
}
const stopChat = () => { if (CH && CH.ctrl) CH.ctrl.abort(); };
function openChat(kind, id, first) {
  kind = String(kind || '');
  id = kind === 'search' ? '' : String(id == null ? '' : id);
  if (!KIND[kind] || (kind !== 'search' && !P.role(id))) return false;
  if (!K.sample) { P.note(K.off); return false; }
  if (!CH || CH.kind !== kind || CH.id !== id) { stopChat(); CH = { kind, id, log: [], busy: false, ctrl: null, line: '' }; }
  if (kind !== 'search' && !RECS.has(id)) P.record(id).then(draw);
  const r = obj(P.role(id)), k = KIND[kind];
  P.chat.open({ title: k.title, sub: kind === 'search' ? 'Your whole search' : [r.co, r.role].filter(Boolean).join(', '), cap: k.cap, placeholder: k.box, live, send, stop: stopChat, onClose: stopChat });
  if (first) P.keep('chat-box', String(first));
  toEnd();
  return true;
}
/* A button a chat offered: the press its real button makes. The chat stays open and the button shows the state of the press. */
P.on('chat-offer', d => {
  const c = CH, m = c && c.log[+d.m], o = m && arr(m.offers)[+d.k];
  if (!o || waitOf(o)) return;
  const s = specOf(c, o);
  if (s) P.press(s);
});
P.chat = Object.assign(openChat, P.chat);
})();
