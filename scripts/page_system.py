#!/usr/bin/env python3
"""The system side of the new control page's data: the agents, the settings, the insights and the profile.

A library. scripts/control_page.py imports it inside build_new() only, so its apply commands never load it.
build(data) takes the model that control_page.build() returns and gives {'pd': {...}, 'live': {...}}. pd is what
the screens draw. live is what the store layer needs to write a true document and to say a true line.
scripts/page_data.py gives the roles side in the same shape. build_new() merges the two and stops when both
write one key.

It reads the model, config/agents.toml, config/page_words.toml, the table of archive/improvements.md, his
standing rules in profile/rules.md (read only, one line each) and helper functions of the
collectors. It never reads a built page, git, tasks/ or network/, it never cuts a fact out of a sentence, and it reads no file when it is imported. Every key is of the type the fixture of tests/page_harness.py holds for it, which is the shape the
screens and the store are written against. A model with nothing in it gives empty tables, empty lists and empty
texts. Every title and sentence Claude wrote goes through page_words.reword at the day of the build. His own words,
a card's answers and default, every at and every id stay as written, since the store and the apply step compare
them letter for letter.

config/agents.toml holds the agents: the order they work in, what each does, gets and hands on, its parts of
config/parts.toml, its timer job, its Run it now action and its buttons, each with its tab and section of the page.
agents_file() reads it and stops on a field it does not know, a field missing, an agent named twice or nowhere in
the order, or a button on two agents.

The keys of pd this module writes, 8 of the 22 (PD_KEYS). PD.livePage, the link of his page, is not written: no source
of the page read it (ruling 29 of archive/tasks/T22/real/carry.md).

    agents              {order, behind, by, buttons, states}: each agent's card from config/agents.toml, its state
                        (On, Late, Off or Needs setup) from now.agents and the setup steps still open, its parts and
                        what it knows from the catalogue (each part with its edit, box or profile, where he
                        changes it), its presses, and its history: what he taught it
                        (work.part_changes) and its last runs (the ledger of presses, a run cut off reading cut),
                        and the chats it holds (chats of config/agents.toml, [] when it names none).
                        An agent whose job does not run (Pause all or its own switch, as run_job.switched_on reads
                        them) is Off.
    path, pathBeside    the order the agents work in, each with what it hands on, and the agents beside it.
    settings            {controls, setup, improvements, decisions, rules, system}: the 29 controls in the order
                        of [controls] in config/page_words.toml with their true switches, the setup steps still in
                        config/setup.toml with what each copies and opens as the model gives it (ui.setup), the
                        improvements with what each waits on and the ones that left the list, every decision card,
                        the rule files with the files of their part, his standing rules under the agent whose
                        part holds the file of each (rules.byAgent, from profile/rules.md), and the system: the last checks
                        and what Run checks uses, the open tasks, each with since when its Start runs, every switch,
                        the kit and what Make a kit uses, and every skill (system.skills).
    questions           the decision cards with no ruling, each with its two answers, or an empty list.
    insights            {counts, made, week, weekLine, weeklyUses, search, system, replies}: the last weekly read,
                        what Run the weekly read now uses, each finding with its own title, evidence and proposal,
                        its agent from its part, its press and its rows, and what got replies.
    profile             the lean part of the profile as cp.lean_profile gives it, {applied, titles}. The rest stays
                        in profile.json. The key people is never written.
    texts               {key: {name}}, one for each text of files.json, which the build keys by the text's path in
                        the folder (map_work's files, cp.page_new). The key is that path in small letters with each
                        run of other marks one hyphen (text_key), the rule of text_key in tests/page_harness.py, so
                        the page finds a text by putting each path of files.json through the same rule. The text
                        itself stays in files.json. Code cannot import a test, so the rule is written here and the
                        harness holds its own copy equal to it. Two paths that give one key stop the build with a
                        line, as none do on 11 Nov.

The keys of live this module writes, 20 (LIVE_KEYS):

    actions             for each action of work.actions: id, kind, timer_ok, args (the pattern of each), label,
                        refuse_held (true when the runner refuses a held row, read from config/actions.toml since the
                        model does not carry it), and chrome, rows and from where the action has them. Never its
                        command or its prompt.
    switches            one entry for each switch of controls.parts as map_controls.build gives it, {key, label,
                        type, value, raw, gen, limits, choices, regex, keep_one}. value is as the file writes it
                        (map_controls writes "" for a list, whose items are in raw), gen is a whole number, limits is
                        the list [low, high] or null, and choices is the list of {value, label} map_controls.choices_of
                        gives, or null. regex says a list holds patterns and keep_one that it keeps one item at
                        least, so Settings refuses a line controls.py would refuse before it saves, as the old
                        page's badList did.
    jobs, timerAt       each timed job, {job, on, made}, and the hours the press timer runs (ui.timerAt).
    used, backDays, recent
                        the Claude runs used today, the days a press is read, and the entries map_work.recent gives,
                        newest first and at most map_work.RECENT: {id, action, args, at, status, summary, finished},
                        the summary in the new words. A run cut off reads status cut with the summary
                        map_work.CUT_OFF.
    cards               each decision card: {id, at, choices, default, open}.
    sendGo              {mode, words, card} for Send in Chrome: mode is ask, press or own, words are his when it
                        is own, and card is the decision card config/agents.toml names (send_go).
    profileApplied, profileTitles
                        the applied facts with their at values, and each item's title.
    parts, partChanges  each part {id, name}, and each applied change to one {id, at, sha, note, on}.
    setup, told         the setup cards still open {id, title, job}, and {setup: the ticks a chat found not done}.
    values              {sector: {mode, label, name}}: each sector's mode (ask, flag, build or skip), its words
                        from [values] in config/page_words.toml, and the sector's name.
    words               {words: [[old, new]], files: [[name, plain name]]} of config/page_words.toml, so the page
                        puts a line that comes from the database into the new words by the rules of
                        page_words.reword.
    tasks, improvements, findings
                        every id a press names: a task with its brief, an improvement with new and press (whether
                        the model lets it be pressed today), and a finding with its rows.
"""
import copy
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS_FILE = ROOT / "config" / "agents.toml"
ARCHIVE = ROOT / "archive" / "improvements.md"  # one table line for each improvement done or refused
RULES = ROOT / "profile" / "rules.md"  # his standing rules, one line each with its home, read only
FILE_FIELDS = ("send_card", "no_button", "order", "agent")  # the closed field lists of config/agents.toml
ORDER_FIELDS = ("path", "hands", "beside", "behind")
AGENT_FIELDS = ("id", "name", "does", "gets", "hands", "parts", "job", "run", "buttons")
AGENT_OPTIONAL = ("chats",)  # a field an agent may leave out: chats, the kinds of chat it holds, none when left out
BUTTON_FIELDS = ("action", "label", "tab", "section")
AGENT_ID = re.compile(r"^[a-z][a-z0-9-]{0,30}$")

PD_KEYS = ("agents", "settings", "insights", "profile", "texts", "questions", "path", "pathBeside")
LIVE_KEYS = ("actions", "switches", "jobs", "timerAt", "used", "backDays", "recent", "cards", "sendGo", "profileApplied",
             "profileTitles", "parts", "partChanges", "setup", "told", "values", "words", "tasks", "improvements", "findings")


# ---------- config/agents.toml ----------

def _where():
    try:
        return AGENTS_FILE.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return "config/agents.toml"


def _stop(line):
    raise SystemExit(f"{_where()}: {line}")


def _unknown(got, known, where):
    extra = sorted(set(got) - set(known))
    if extra:
        _stop(f"{where} holds the field {', '.join(extra)}, which the file does not know. It takes {', '.join(known)}.")


def _text(v, where, field, empty=True):
    if not isinstance(v, str) or (not empty and not v.strip()):
        _stop(f"{where}: {field} must be {'text' if empty else 'text that is not empty'}.")
    return v.strip()


def _texts(v, where, field):
    if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
        _stop(f"{where}: {field} must be a list of texts.")
    return [x.strip() for x in v]


def agents_file():
    """config/agents.toml, checked: {send_card, no_button, order: {path, hands, beside, behind}, agents: [{id, name,
    does, gets, hands, parts, job, run, buttons: [{action, label, tab, section}], chats}]}. chats is the one field an
    agent may leave out, and it reads [] then. It stops on a field it does not
    know, a field missing or of the wrong type, an agent named twice or nowhere in the order, a button on two agents,
    and a run that is not one of the agent's own buttons. Whether a part, an action, a job and a place exist is held by
    tests/test_page_system.py against the catalogue, the list of buttons, the runner and the page, so a made up repo
    whose catalogue lacks a part still builds."""
    try:
        with open(AGENTS_FILE, "rb") as f:
            raw = tomllib.load(f)
    except FileNotFoundError:
        _stop("the file is missing. It holds the agents of the new page, restore it from git.")
    except tomllib.TOMLDecodeError as e:
        _stop(f"it does not read as TOML ({e}).")
    _unknown(raw, FILE_FIELDS, "the file")
    send_card = _text(raw.get("send_card"), "the file", "send_card", empty=False)
    no_button = _texts(raw.get("no_button", []), "the file", "no_button")
    order = raw.get("order")
    if not isinstance(order, dict):
        _stop("the table [order] is missing.")
    _unknown(order, ORDER_FIELDS, "[order]")
    order = {k: _texts(order.get(k, []), "[order]", k) for k in ORDER_FIELDS}
    if len(order["hands"]) != len(order["path"]):
        _stop(f"[order] hands holds {len(order['hands'])} lines and path {len(order['path'])} agents. Give one line for each.")
    agents, seen, owner = [], set(), {a: "no_button" for a in no_button}
    items = raw.get("agent")
    if not isinstance(items, list) or not items:
        _stop("it holds no [[agent]].")
    for n, a in enumerate(items, 1):
        if not isinstance(a, dict):
            _stop(f"agent {n} is not a table.")
        where = f"agent {n}" + (f" ({a['id']})" if isinstance(a.get("id"), str) else "")
        _unknown(a, AGENT_FIELDS + AGENT_OPTIONAL, where)
        missing = [k for k in AGENT_FIELDS if k not in a]
        if missing:
            _stop(f"{where} lacks {', '.join(missing)}.")
        aid = _text(a["id"], where, "id", empty=False)
        if not AGENT_ID.match(aid) or aid in seen:
            _stop(f"{where}: the id {aid!r} must be new, in small letters.")
        seen.add(aid)
        out = {k: _text(a[k], where, k, empty=k in ("gets", "hands", "job", "run")) for k in ("id", "name", "does", "gets", "hands", "job", "run")}
        out["parts"] = _texts(a["parts"], where, "parts")
        out["chats"] = _texts(a.get("chats", []), where, "chats")
        twice = sorted({k for k in out["chats"] if out["chats"].count(k) > 1})
        if twice:
            _stop(f"{where}: chats names {', '.join(twice)} twice. Name each chat once.")
        if not isinstance(a["buttons"], list):
            _stop(f"{where}: buttons must be a list of tables.")
        out["buttons"] = []
        for m, b in enumerate(a["buttons"], 1):
            bw = f"{where} button {m}"
            if not isinstance(b, dict):
                _stop(f"{bw} is not a table.")
            _unknown(b, BUTTON_FIELDS, bw)
            b = {k: _text(b.get(k), bw, k, empty=False) for k in BUTTON_FIELDS}
            if b["action"] in owner:
                _stop(f"{bw}: the action {b['action']} is listed already, under {owner[b['action']]}. Each action has one entry.")
            owner[b["action"]] = aid
            out["buttons"].append(b)
        if out["run"] and out["run"] not in [b["action"] for b in out["buttons"]]:
            _stop(f"{where}: run is {out['run']}, which is not one of its buttons.")
        agents.append(out)
    placed = order["path"] + order["beside"] + order["behind"]
    for aid in seen:
        if placed.count(aid) != 1:
            _stop(f"the agent {aid} stands {placed.count(aid)} times in [order]. It stands once, in path, beside or behind.")
    stray = sorted(set(placed) - seen)
    if stray:
        _stop(f"[order] names {', '.join(stray)}, which is no agent of the file.")
    return {"send_card": send_card, "no_button": no_button, "order": order, "agents": agents}


# ---------- what the model holds, read the same way by every part below ----------

STATES = ["On", "Late", "Off", "Needs setup"]  # the one state word of an agent
# Who can show what a part's unproven line says (config/parts.toml), as Not proven yet says it under the line: the one
# place each by is said. card and task name one, as card:<id> and task:<id>: a card of config/eyes.toml, or an open task,
# and not_proven() says that card's or task's title in place of these words.
PROVES = {"app-chat": "A chat in the Claude app can show it.",
          "timer-run": "The next timer run that does it shows it.",
          "you": "Your own use shows it.",
          "friend": "A report from someone who sets up the kit shows it.",
          "nobody": "Nothing can show it yet.",
          "card": "Your answer on a card shows it.",
          "task": "A chat that works on the task shows it."}
RUNS_KEPT = 10  # the runs of one agent its history carries, newest first. Older ones stay in the ledger
TEACH = {"box": "Say in your words what it should do differently.", "profile": "Change it on your Profile."}


def _part(data, *path):
    v = data
    for k in path:
        v = v.get(k) if isinstance(v, dict) else None
    return v if v is not None else {}


def _list(v):
    return v if isinstance(v, list) else []


def _today(data):
    import datetime as dt
    try:
        return dt.date.fromisoformat(str(data.get("as_of") or "")[:10])
    except ValueError:
        return dt.date.today()


def _say(data):
    """reword at the day of the build: a sentence the model wrote, in the new words. His own words never come here."""
    import page_words as pw
    today = _today(data)
    return lambda text, keep=(): pw.reword(str(text or "").strip(), keep, today=today) if text else ""


def _note_day(note):
    """The day a card's note opens with, as YYYY-MM-DD (map_now.note_day), or '' for no note."""
    if not str(note or "").strip():
        return ""
    import map_now
    return map_now.note_day(note)


def _cap(s):
    s = str(s or "").strip()
    return s[:1].upper() + s[1:]


def _stands(say, stands):
    """Where a task stands, as map_now.stands read it from its brief: {day, lines: [{name, text}]} in the brief's
    order, each name and text in the new words, or {} when its brief has no block, so its row shows as before."""
    stands = stands if isinstance(stands, dict) else {}
    lines = [{"name": say(x.get("name")), "text": _stop_mark(say(x.get("text")))}
             for x in _list(stands.get("lines")) if isinstance(x, dict) and str(x.get("text") or "").strip()]
    return {"day": str(stands.get("day") or ""), "lines": lines} if lines else {}


def _stop_mark(s):
    s = str(s or "").rstrip()
    return s if not s or s[-1] in ".!?" else s + "."


def _day_of(*texts):
    """The first ISO day among these texts, as YYYY-MM-DD, or ''."""
    for t in texts:
        m = re.match(r"(\d{4}-\d{2}-\d{2})", str(t or ""))
        if m:
            return m.group(1)
    return ""


def _ledger():
    import map_work
    return map_work.ledger()


def _findings(data):
    """The findings of the last weekly read that are not an improvement yet, as the system view keeps them."""
    diag = _part(data, "system", "diagnosis")
    return [f for f in _list(diag.get("findings") if isinstance(diag, dict) else None) if isinstance(f, dict) and not f.get("promoted")]


def _control_keys(data):
    """{control: [switch keys]} of the 29 controls, as the model names them (ui.controls.keys)."""
    keys = _part(data, "ui", "controls", "keys")
    return {k: list(v) for k, v in keys.items() if isinstance(v, list)} if isinstance(keys, dict) else {}


def _switch_rows(data):
    """{key: the switch as map_controls.build gives it} of every switch in the model."""
    return {s["key"]: s for p in _list(_part(data, "controls").get("parts")) for s in _list(p.get("switches")) if isinstance(s, dict)}


def _owner(file):
    """{part id: agent id} and {action id: (agent id, button)} of config/agents.toml."""
    parts = {p: a["id"] for a in file["agents"] for p in a["parts"]}
    buttons = {b["action"]: (a["id"], b) for a in file["agents"] for b in a["buttons"]}
    return parts, buttons


# ---------- the agents ----------

def _job_switch(job):
    return f"schedule.{job}.enabled"


def _due_what(say, e):
    """What a due line ran, as its name with what it said, or '' for a press of his."""
    import map_work
    name = map_work.DUE_NAMES.get(_due(e), "")
    said = say(e.get("summary"))
    return "" if not name else f"{name}: {said}" if said else f"{name}."


def _due(e):
    import map_work
    return map_work.due_of(e)


def _riding(data):
    """{job: its time} of each job that rides on the press timer: ride pickup on its row of the runner's jobs
    (run_job.jobs_state, interface 2 of T27 session 2), or in run_job.JOBS when the row does not say."""
    import map_work
    import run_job
    rows = {str(j.get("job")): j for j in _list(_part(data, "controls").get("jobs")) if isinstance(j, dict)}
    out = {}
    for job, spec in run_job.JOBS.items():
        ride = (rows.get(job) or {}).get("ride") or spec.get("ride")
        if ride == map_work.RIDE and job != map_work.RIDE:
            out[job] = str(spec.get("when") or "with the press timer")
    for job, row in rows.items():
        if row.get("ride") == map_work.RIDE and job not in out and job != map_work.RIDE:
            out[job] = "with the press timer"
    return out


def _made(data):
    """The jobs whose own timer is made: the runner's row of the job says its timer (run_job.jobs_state), else its made day
    in run_job.JOBS. Make this timer is offered only for a job that is on neither list and rides on nothing."""
    import run_job
    rows = {str(j.get("job")): j for j in _list(_part(data, "controls").get("jobs")) if isinstance(j, dict)}
    out = set()
    for job, spec in run_job.JOBS.items():
        row = rows.get(job)
        made = str(row.get("timer") or "") not in ("", run_job.NO_TIMER) if row is not None else bool(spec.get("made"))
        if made and not run_job.rides(job):
            out.add(job)
    return out


def _job_names(file):
    """{switch of a job: the name of its agent}, so a job's switch goes by one name wherever it shows. The press timer's
    switch goes by the name of its control, The press timer (map_controls.LABELS), since its agent, Run what you pressed,
    also runs what he presses in a chat (B3 of T27 session 4). The timer's row on Settings says it runs that agent, so the
    two names read as one timer (timerBy in scripts/page/s-settings.js)."""
    import map_controls
    return {_job_switch(x["job"]): (map_controls.LABELS.get(_job_switch(x["job"])) if x["job"] == "pickup" else None) or x["name"]
            for x in file["agents"] if x["job"]}


def _agent_steps(x, setup, riding, jobs, timer_card, chrome=()):
    """The setup steps one agent waits on: the cards that make its job's own timer, while the job rides on nothing,
    the card that links the mail for the mail read (map_work.MAIL_CARD, which names no job), and the press timer's own
    card while it is open for a job that is on and rides on it, since nothing runs that job until the timer is made
    (reviewer finding 4 of T27 session 2: a friend's page read On while nothing ran it). A card that makes a timer for a
    job that rides on the press timer now is no step of it (T27 session 2). With chrome, the ids of the actions that
    need Chrome, the card that adds Claude in Chrome (map_work.CHROME_CARD) is a step of each agent with such a press
    (K3 of T27 session 5: Send in Chrome read On while that card stood open)."""
    import map_work
    steps = [c for c in setup if (x["job"] and ((c.get("job") == x["job"] and x["job"] not in riding)
                                                or (x["job"] == "replies" and c.get("id") == map_work.MAIL_CARD)))
             or (c.get("id") == map_work.CHROME_CARD and any(b["action"] in chrome for b in x["buttons"]))]
    job = jobs.get(x["job"]) if x["job"] else None
    if x["job"] in riding and timer_card and job is not None and job.get("on") and timer_card not in steps:
        steps = [timer_card] + steps
    return steps


def _needed_now(data, file):
    """The ids of the setup steps needed now: a step config/setup.toml marks needed, and a step that an agent whose job
    is on waits on (_agent_steps). Any other step is optional for now, so a first day with every timer off has nothing
    to set up. One flag, read by each agent's state, by Settings, Setup and by the page's counts, so they agree (T27
    session 4: Home said agents need setup from steps the cards call optional). The card that adds Claude in Chrome
    is never needed here, since _agent_steps is given no action that needs Chrome: a press that needs it waits for a
    chat with Chrome whatever the card says, and nothing on a timer needs it (K3 of T27 session 5)."""
    import map_work
    setup = [c for c in _list(_part(data, "controls").get("setup")) if isinstance(c, dict)]
    jobs = {j["id"]: j for j in _list(_part(data, "now").get("agents")) if isinstance(j, dict) and j.get("id")}
    riding = _riding(data)
    timer_card = next((c for c in setup if c.get("job") == map_work.RIDE), None)
    out = {c.get("id") for c in setup if c.get("need") == "needed"}
    for x in file["agents"]:
        job = jobs.get(x["job"]) if x["job"] else None
        if job is not None and job.get("on"):
            out |= {c.get("id") for c in _agent_steps(x, setup, riding, jobs, timer_card)}
    return out


def _chrome_acts(data):
    """The ids of the actions of the model that need Chrome (chrome = true in config/actions.toml)."""
    return {a["id"] for a in _list(_part(data, "work").get("actions")) if isinstance(a, dict) and a.get("id") and a.get("chrome")}


def _checks_line(data):
    """(the one line of the last checks, its day): from the newest checks file, logs/checks/last.json, as the model
    carries it (system.checks), so the agent Checks and The system say one count. A press of Run checks writes that
    file, so its own summary is no second count. NO_CHECK and '' when no check has run."""
    ran = [r for r in _list(_part(data, "system").get("checks")) if isinstance(r, dict)]
    if not ran:
        return NO_CHECK, ""
    passed = sum(1 for r in ran if r.get("result") == "pass")
    return f"{passed} of {len(ran)} checks pass.", max(_day_of(r.get("ran_at")) for r in ran)


def _uses(data, action):
    """What a press of the action uses of his Claude plan, in the closed words of usage_facts.USES by what it does, as
    Controls says it under each press, or '' when the model has no such action. Run checks, Make a kit and Run the
    weekly read now say it too (newcomer-4 of the check before the merge of T27 session 5)."""
    import usage_facts
    a = next((a for a in _list(_part(data, "work").get("actions")) if isinstance(a, dict) and a.get("id") == action), {})
    return _say(data)(usage_facts.USES.get(str(a.get("uses")), ""))


def _since(e, today):
    """Running since <time>, as the page says it of a press that runs (sinceText of store.js): its hour on the day of the
    build, else its hour and its day. The time is the runner's start, local. '' when the entry holds none that reads."""
    import datetime as dt
    try:
        t = dt.datetime.strptime(str(e.get("started") or "")[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return ""
    return f"Running since {t:%H:%M}." if t.date() == today else f"Running since {t:%H:%M} on {t.day} {t:%b}."


def _running_of(today):
    """running(act, arg, i): Running since <time> while a press of the action act whose argument arg is i still runs, a
    ledger entry running and not cut off (map_work.is_cut), the newest first, else ''. Not done yet and the rows of Open
    tasks read this one state, so a task that runs offers no Start in either place (day-1 of the check before the merge
    of T27 session 5)."""
    import map_work
    runs = [e for e in _ledger() if e.get("status") == "running" and not map_work.is_cut(e)]

    def running(act, arg, i):
        e = next((e for e in reversed(runs) if e.get("action") == act and str((e.get("args") or {}).get(arg) or "") == i), None)
        return _since(e, today) if e else ""
    return running


RUNNING = re.compile(r"^(\d{1,2} [A-Z][a-z]{2}) (\d{2}:\d{2}), running\.?$")  # run_job.last_run of a timer run that still runs


def _running(last, today):
    """Running since <time> for a timer's run that still ran at the build (run_job.last_run: '14 Nov 17:09, running'),
    as _since says it of a press: its time on the build's day, else its time and its day. '' for any other last run
    (F1 of T27 session 5)."""
    import portable
    m = RUNNING.match(str(last or "").strip())
    if not m:
        return ""
    return f"Running since {m.group(2)}." if m.group(1) == portable.day(today) else f"Running since {m.group(2)} on {m.group(1)}."


# The plain name of each skill and tool config/parts.toml names, as What it uses shows it. The catalogue keeps the ids,
# which system_view matches to a skill of the folder, and a test holds every id it names to a name here (K2 of T27
# session 5: a friend's page read claude-artifacts).
TOOL_NAMES = {"job-application-assistant": "The job application files", "scrape": "The role search",
              "live-case": "The live case partner", "claude-artifacts": "Publishing this page",
              "Workflow": "Claude agents working side by side", "WebSearch": "Web search", "WebFetch": "Reading a web page",
              "Claude in Chrome": "Claude in Chrome", "Firecrawl": "Firecrawl", "Gmail": "Gmail", "Granola": "Granola"}
CHECKS_RUN = "checks"  # the run action of the agent Checks, whose last line is the newest checks file (_checks_line)
EACH_PRESS_RUN = "apply"  # the job each run of the press timer does first (run_action.py, Pickup step 0), with no log of its own
NO_RUN_YET = "never ran"  # what run_job.last_run says of a job whose own log holds no run, in small letters


# the line beside Set it up for me on the card of the press timer while its switch asks a new time (run_job.retime)
RETIME_LINE = "Your new time reaches the press timer once a chat in the Claude app runs it."


def _retime(data, say, file):
    """Set it up for me while the switch of the press timer asks a time its task does not hold yet (run_job.retime, read
    from controls.jobs), as {label, job, line}, else None. A new time reaches the timer only when that press runs again,
    so the card of the press timer and the card of its switch on Controls offer it (interface 3 of T27 session 5)."""
    import map_work
    jobs = [j for j in _list(_part(data, "controls").get("jobs")) if isinstance(j, dict)]
    if not any(j.get("job") == map_work.RIDE and j.get("retime") for j in jobs):
        return None
    b = next((b for x in file["agents"] if x["job"] == map_work.RIDE for b in x["buttons"] if b["action"] == "make-timer"), None)
    return {"label": say(b["label"]), "job": map_work.RIDE, "line": RETIME_LINE} if b else None


def agents(data, file=None):
    """(PD.agents, PD.path, PD.pathBeside). Each agent's card comes from config/agents.toml, its state from now.agents
    (the runner's jobs) and the setup steps still open, its parts and what it knows from the catalogue, its buttons
    from the list of buttons, and its history from the ledger of presses (map_work.ledger) and the teachings applied
    to its parts (work.part_changes). No line is keyed by a role or a day."""
    import map_work
    file = agents_file() if file is None else file
    say = _say(data)
    work = _part(data, "work")
    catalogue = {p["id"]: p for p in _list(work.get("parts")) if isinstance(p, dict) and p.get("id")}
    acts = {a["id"]: a for a in _list(work.get("actions")) if isinstance(a, dict) and a.get("id")}
    texts = work.get("files") if isinstance(work.get("files"), dict) else {}
    jobs = {j["id"]: j for j in _list(_part(data, "now").get("agents")) if isinstance(j, dict) and j.get("id")}
    setup = [c for c in _list(_part(data, "controls").get("setup")) if isinstance(c, dict)]
    keys = _control_keys(data)
    controls = _controls(data, file)
    imps = [m for m in _list(work.get("improvements")) if isinstance(m, dict)]
    findings = _findings(data)
    changes = [c for c in _list(work.get("part_changes")) if isinstance(c, dict)]
    ledger = _ledger()
    behind = set(file["order"]["behind"])
    timed = {t["job"]: t for t in _list(work.get("timers")) if isinstance(t, dict) and t.get("job")}
    retime = _retime(data, say, file)
    riding = _riding(data)
    mail_waits = str(work.get("mail_waits") or "")
    # the press timer's own Setup card while it is open: nothing runs a job that rides on it until it is made
    timer_card = next((c for c in setup if c.get("job") == map_work.RIDE), None)
    press_timer = jobs.get(map_work.RIDE) or {}
    chrome = _chrome_acts(data)  # the presses that need Chrome, whose agents take the card that adds it as a step
    now_ids = _needed_now(data, file)  # one flag for a step, so an optional step never makes an agent need setup
    checks_line, checks_day = _checks_line(data)
    today = _today(data)

    def press(b):
        # uses in the closed words of usage_facts.USES, by what the press does, and whyChat on a press no timer runs
        import usage_facts
        a = acts.get(b["action"], {})
        return {"id": b["action"], "label": b["label"], "sits": "", "tab": b["tab"], "section": b["section"],
                "chrome": bool(a.get("chrome")), "does": say(a.get("does")),
                "uses": usage_facts.USES.get(a.get("uses"), ""), "whyChat": say(a.get("why_chat"))}

    def card(x):
        parts = [catalogue[p] for p in x["parts"] if p in catalogue]
        mine = {p["id"] for p in parts}
        job = jobs.get(x["job"]) if x["job"] else None
        steps = _agent_steps(x, setup, riding, jobs, timer_card, chrome)
        ride = x["job"] in riding
        needed = [c for c in steps if c.get("id") in now_ids]  # the steps it waits on now: an optional one is shown, not counted
        # its own press (its Run it now, else its first button) needs Chrome while the card that adds Chrome is open: it
        # cannot work yet, so it never reads On (K3 of T27 session 5). The card stays optional, so it needs no look.
        own = x["run"] or (x["buttons"][0]["action"] if x["buttons"] else "")
        no_chrome = own in chrome and any(c.get("id") == map_work.CHROME_CARD for c in steps)
        row = timed.get(x["job"]) or {}
        control = next((k for k, v in keys.items() if x["job"] and v == [_job_switch(x["job"])]), None)
        ctl = next((c for c in controls if c["key"] == control), None)
        # on is run_job.switched_on as the runner reads it: Pause all and the job's own switch, for every job. The
        # agent's own control decides only when the model names no job of that id.
        holds = ""  # the optional card that holds it, which its row names, since only a step it waits on is named
        if needed:
            state = "Needs setup"
        elif job and job.get("late"):
            state = "Late"
        elif (job is not None and not job.get("on")) or (job is None and ctl is not None and not ctl.get("on")):
            state = "Off"
        elif row.get("waits"):  # nothing runs it (map_work.timers), so it never reads On
            state = "Off" if ride and press_timer.get("timer") and not press_timer.get("on") else "Needs setup"
        elif no_chrome:
            state, holds = "Needs setup", map_work.CHROME_CARD
        else:
            state = "On"
        acts_of = {b["action"] for b in x["buttons"]}
        runs = [e for e in reversed(ledger) if e.get("action") in acts_of][:RUNS_KEPT]
        # a run that never closed reads cut, with the line map_work.recent gives it, so the history and live.recent agree
        # a due line (T27 session 2) ran on its own, with the press timer, for the work his yes asked for: it reads so
        # a run that still runs says since when, as Claude's work says it (T27 session 4: Start read as the last run)
        runs = [{"day": _day_of(e.get("finished"), e.get("at")),
                 "what": say(map_work.CUT_OFF) if cut else (e.get("status") == "running" and _since(e, today)) or _due_what(say, e)
                 or say(e.get("summary")) or say(acts.get(e.get("action"), {}).get("label")),
                 "from": "The press timer" if map_work.due_of(e) else "A button", "state": "cut" if cut else str(e.get("status") or "")}
                for e, cut in ((e, map_work.is_cut(e)) for e in runs)]
        taught = [{"day": _day_of(c.get("on"), c.get("at")), "title": say(catalogue[c["id"]].get("name")), "his": str(c.get("note") or ""),
                   "kind": "teach"} for c in reversed(changes) if c.get("id") in mine]
        when = say(job.get("when")) if job and job.get("timer") else ""
        if ride:  # it runs inside the press timer and needs no timer of its own (interface 1 of T27 session 2)
            when = say(riding[x["job"]])
            if row.get("waits") and not (x["job"] == "replies" and mail_waits):
                when = f"{_stop_mark(_cap(when))} {_stop_mark(_cap(say(row.get('line'))))}"
        run = next((b for b in x["buttons"] if b["action"] == x["run"]), None) if x["run"] else None
        switches = {k for p in parts for k in _list(p.get("switches"))}
        fact, last = ((_running(job.get("last"), today) or _stop_mark(say(job.get("last")))) if job
                      else (runs[0]["what"] if runs else "")), (runs[0]["day"] if runs else "")
        if x["run"] == CHECKS_RUN and checks_day:  # one count of the checks: the newest file, as The system says it
            fact, last = checks_line, checks_day
        elif x["job"] == EACH_PRESS_RUN and ride and job and job.get("on") and str(job.get("last") or "").strip().lower() == NO_RUN_YET:
            # it keeps no log of its own: each run of the press timer that ran did it first, so that run is its last
            ran = map_work.press_runs()
            if ran:
                t = max(ran)
                fact, last = f"{t.day} {t:%b} {t:%H:%M}, with the press timer.", t.date().isoformat()
        plan = _cap(when) or ("Starts when you press one of its buttons." if not x["job"] and x["buttons"] else "")
        return ({"retime": retime} if retime and x["job"] == map_work.RIDE else {}) | {
            "key": x["id"], "name": x["name"], "does": x["does"], "behind": x["id"] in behind,
            "plan": plan, "fact": fact, "last": last, "state": state,
            # it needs a look from him: late, or a setup step it waits on now. The page reads this one flag (T27 session 4)
            "look": state == "Late" or (state == "Needs setup" and bool(needed)),
            "starts": "The press timer starts it." if ride else f"Its timer starts it, {when}." if when else ("A button you press starts it." if x["buttons"] else ""),
            # what the mail read needs before it can run, said where Run it now would be (map_work.mail_waits), else ''
            "waits": f"{x['name']} {mail_waits}." if x["job"] == "replies" and mail_waits else "",
            "switch": ("on" if ctl.get("on") else "off") if ctl is not None else None, "switchControl": control,
            "button": {"label": run["label"], "act": run["action"]} if run else None,
            "chrome": any(acts.get(b["action"], {}).get("chrome") for b in x["buttons"]),
            "inside": [],
            "parts": [{"key": p["id"], "name": say(p.get("name")), "does": say(p.get("does")), "reads": say(p.get("in")),
                       "writes": say(p.get("out")), "teach": TEACH.get(p.get("edit"), ""), "edit": str(p.get("edit") or ""),
                       "covers": _covers(p)} for p in parts],
            "teachFirst": next((p["id"] for p in parts if p.get("edit") == "box"), ""),
            "knows": {"you": [], "notKnown": "",
                      "instructions": [{"name": _text_name(f), "text": text_key(f)} for p in parts for f in _list(p.get("files")) if f in texts],
                      "tools": sorted({TOOL_NAMES.get(str(s), str(s)) for p in parts for s in _list(p.get("skills")) if s}),
                      "limits": [], "gets": [], "hands": [], "calls": []},
            "press": [press(b) for b in x["buttons"]],
            "controls": [{"control": c["key"], "name": c["name"], "value": c["value"], "change": True}
                         for c in controls if set(c["switches"]) & switches],
            "setup": [{"name": say(c.get("title")), "tag": "Not done" if c.get("id") in now_ids else "Optional", "step": c.get("id", ""),
                       "button": "Set it up for me" if c.get("job") else ""} | ({"holds": True} if c.get("id") == holds else {}) for c in steps],
            "setupFirst": bool(needed),
            "updates": [{"id": m.get("id", ""), "title": say(m.get("title")), "changes": say(m.get("gains")), "test": say(m.get("test"))}
                        for m in imps if m.get("part") in mine],
            "findings": [{"id": f.get("id", ""), "title": say(f.get("title"))} for f in findings if f.get("part") in mine],
            "history": {"taught": taught, "runs": runs},
            "how": [s for s in (x["does"], x["gets"], x["hands"]) if s],
            "gets": x["gets"], "hands": x["hands"],
            "chats": list(x["chats"]),  # the kinds of chat it holds, as config/agents.toml names them (CHAT of s-agents.js)
        }

    by = {x["id"]: card(x) for x in file["agents"]}
    names = {x["id"]: x["name"] for x in file["agents"]}
    pd_agents = {"order": [x["id"] for x in file["agents"] if x["id"] not in behind],
                 "behind": [x["id"] for x in file["agents"] if x["id"] in behind],
                 "by": by,
                 "buttons": [dict(press(b), agent=x["id"], agentName=x["name"]) for x in file["agents"] for b in x["buttons"]],
                 "states": list(STATES)}
    path = [{"agent": k, "name": names[k], "hands": h} for k, h in zip(file["order"]["path"], file["order"]["hands"])]
    return pd_agents, path, list(file["order"]["beside"])


def _covers(part):
    """The plain names of a part's files, each once, in its order. A file with no plain name is left out."""
    import page_words as pw
    out = []
    for f in _list(part.get("files")):
        name = pw.file_name(f)
        if name and name not in out:
            out.append(_cap(name))
    return out


def _text_name(path):
    import page_words as pw
    return _cap(pw.file_name(path)) or "A text of the system"


def text_key(path):
    """The key of a text in PD.texts: its path in small letters, each run of other marks one hyphen."""
    return re.sub(r"[^a-z0-9]+", "-", str(path).lower()).strip("-")


# ---------- the controls ----------

NOT_SET = "Not set yet"  # a switch with no value yet, which map_controls marks unset (K1 of T27 session 5)


def _shown(row):
    """A switch's value as he reads it: Not set yet while it holds none, On or Off, the number, the count of patterns of
    a list, or the text."""
    if row.get("unset"):
        return NOT_SET
    raw = row.get("raw")
    if isinstance(raw, bool):
        return "On" if raw else "Off"
    if isinstance(raw, list):
        return str(len(raw))
    return str(raw if raw is not None else row.get("value", "")).strip('"')


TIMER_SWITCH = re.compile(r"schedule\.[a-z_-]+\.enabled")  # the switch of one timed job
TIMERS = ("pause", "find", "sweep", "replies", "diagnose", "apply", "presses")  # the controls drawn on the timers card
# The groups of Controls that stand open on a laptop, and on a phone every group folds. A group left out of this list folds
# on a laptop too. Their names are the group.<key> lines of [controls] in config/page_words.toml. Every group stood open
# by the settled approach of T27 session 4 (B3) until Controls stood 5,014 px tall at 1440 on his rows on 14 Nov, over the
# 3,600 line of a Settings screen, so only Finding roles and What runs on its own stand open (lane SC). With the timers
# card said once (fix A), Controls stood at 3,154 px, and at 3,576 px with Your values open too, short of 200 px to spare,
# so Your values stays folded.
GROUPS_OPEN = ("finding", "timers")
# The presses a control holds in place of a switch, each (the key the page presses it by, the action), as the page's
# store maps run:find, run:saved and run:scrape-all (store.js one, RUN_ALIAS and an action's own id): Finding roles' Find
# roles now, the saved list and the whole look on every channel (improvement i25, 14 Nov).
PRESSES = {"findRun": (("run:find", "find-now"), ("run:saved", "scrape-saved"), ("run:scrape-all", "scrape-all"))}


def _controls(data, file=None):
    """The 29 controls of Settings since 14 Nov, in the order of [controls] in config/page_words.toml. Each is {key, name, what,
    note, switches, value, on, agent, timer, group, groupName, groupOpen} and what its card needs: timer says it is drawn
    on the timers card, so the page never guesses it from its switch, and a timer has missed, the days it did not run in
    plain words, and keepLine, the line on what keeps a timer running, both said once under The press timer since every
    job rides on it (ui.<key>Missed and ui.<key>Keep), so a job that rides has only its own. group is the key of the
    group.<key> line above it in [controls], groupName that line, and groupOpen whether the group stands open on a laptop
    (GROUPS_OPEN). A control of PRESSES holds no switch: presses is {key, action, label, agent, chrome, uses} of each, uses
    the words of what it uses of his Claude plan (usage_facts.USES), and what the model's line on when it runs. A timer
    has uses too, the line under it (usage_facts.timer_line), and the press timer has once and idle, the lines said once
    on the timers card. Read only holds the three locks of the mail and has fixed. key is the model's (ui.controls.keys), switches are the
    true keys of config/controls.toml it holds. Where the model has its own line on the control (Values, No response,
    Pause all), what is that line's first sentence and note the rest. A timer's line from the model is its plan and
    its last run, so a timer's what is the line of its switch and its note the model's line. Titles and Places have
    no line of the model, so their what is the line of their first switch. A timer whose switch's line names a job
    (Mark no response, Read my mail, Apply what you saved) has the model's own line on what it is, ui.<key>What. All in the new words. A switch that is on or off (a timer, Pause all) has on and no value, so the screen draws it
    as a switch. Pause all also has paused. A number has its value as text. Values has choices, the four words of
    [values], and sectors, {key, name, mode, choice} for each switch of values. Titles has keep and drop, Places has
    list, short, only, onlyLabel, remote, usOnly and placesNote, each the model's own words for the patterns of
    config/controls.toml. A control whose switches the model does not hold is left out."""
    import page_words as pw
    import usage_facts
    say = _say(data)
    keys = _control_keys(data)
    rows = _switch_rows(data)
    ui = _part(data, "ui", "controls")
    file = agents_file() if file is None else file
    parts, _ = _owner(file)
    holder = {k: p["id"] for p in _list(_part(data, "work").get("parts")) if isinstance(p, dict) for k in _list(p.get("switches"))}
    words = pw.table("values")
    texts = lambda k: [str(x) for x in _list(ui.get(k))]
    acts = {a["id"]: a for a in _list(_part(data, "work").get("actions")) if isinstance(a, dict) and a.get("id")}
    out, group = [], ("", "")
    for key, name in pw.table("controls").items():
        if key.startswith("group."):
            group = (key.split(".", 1)[1], name)
            continue
        if key in PRESSES:  # a control of presses holds no switch: its presses, and the model's line on when it runs
            presses = [{"key": k, "action": a, "label": say(acts[a].get("label")), "agent": parts.get(acts[a].get("part"), "find"),
                        "chrome": bool(acts[a].get("chrome")), "uses": say(usage_facts.USES.get(str(acts[a].get("uses")), ""))}
                       for k, a in PRESSES[key] if a in acts]
            if presses:
                out.append({"key": key, "name": name, "what": say(ui.get(key)) if isinstance(ui.get(key), str) else "", "note": "",
                            "switches": [], "value": None, "on": None, "agent": presses[0]["agent"], "timer": False,
                            "group": group[0], "groupName": group[1], "groupOpen": group[0] in GROUPS_OPEN, "presses": presses})
            continue
        switches = [k for k in keys.get(key, []) if k in rows]
        if not switches:
            continue
        first = rows[switches[0]]
        note = say(ui.get(key)) if isinstance(ui.get(key), str) else ""
        if key == "readOnly":  # the three locks: the model's line says what they hold, and they read as fixed
            what, note = note, ""
        elif note and not (len(switches) == 1 and TIMER_SWITCH.fullmatch(switches[0])):
            what, _, note = note.partition(". ")  # the model's own line on the control: its first sentence says what it is
            what = what.rstrip(".") + "."
        elif isinstance(ui.get(key + "What"), str) and ui.get(key + "What"):  # the model's own line on what the timer is
            what = say(ui[key + "What"])
        else:  # a timer's line from the model is its plan and last run, so the timer's switch says what it is
            what = say(first.get("what"))
        c = {"key": key, "name": name, "what": what, "note": note,
             "switches": switches, "value": None, "on": None, "agent": parts.get(holder.get(switches[0]), ""),
             "timer": key in TIMERS, "group": group[0], "groupName": group[1], "groupOpen": group[0] in GROUPS_OPEN}
        if c["timer"]:  # under each timer: the days it missed and what keeps it running, each said once (A5 of T27 session 4)
            c.update(missed=say(ui.get(key + "Missed")) if isinstance(ui.get(key + "Missed"), str) else "",
                     keepLine=say(ui.get(key + "Keep")) if isinstance(ui.get(key + "Keep"), str) else "",
                     uses=say(ui.get(key + "Uses")) if isinstance(ui.get(key + "Uses"), str) else "")
        if key == "presses":  # the lines said once on the timers card, on the press timer's row: the facts and the idle runs
            c.update(once=[say(x) for x in texts("usesOnce")], idle=say(ui.get("usesIdle")) if isinstance(ui.get("usesIdle"), str) else "")
        raw = first.get("raw")
        if key == "readOnly":
            c.update(value="", fixed=True)
        elif key == "values":
            c["value"] = ""
            c["choices"] = list(words.values())
            c["sectors"] = [{"key": k, "name": say(rows[k].get("label")), "mode": str(rows[k].get("raw") or ""),
                             "choice": words.get(str(rows[k].get("raw") or ""), str(rows[k].get("raw") or ""))} for k in switches]
        elif key == "titles":
            c.update(value="", keep=texts("titles"), drop=texts("titlesNot"))
        elif key == "places":
            c.update(value="", list=texts("places"), short=str(ui.get("placesShort") or ""), only=bool(ui.get("placesOn")),
                     onlyLabel="Only my places", remote=say(ui.get("remote")), usOnly=texts("usOnly"), placesNote=say(ui.get("placesNote")))
        elif isinstance(raw, bool):
            c["on"] = raw
            if key == "pause":
                c["paused"] = not raw
        else:
            c["value"] = _shown(first)
        if switches[0] == "schedule.pickup.every" and (again := _retime(data, say, file)):  # its line names the press
            c["retime"] = again
        out.append(c)
    return out


# ---------- the settings ----------

PAGE_LINK = re.compile(r"\s*(?:The page:\s*)?(https://[^\s]+?)[.,]?(?=\s|$)")


def _how(note):
    """The how of a setup step: its note less the first https link, with the words The page: before it. The link is
    the one the step opens, which the model gives (ui.setup)."""
    note = str(note or "").strip()
    m = PAGE_LINK.search(note)
    return re.sub(r"\s{2,}", " ", (note[:m.start()] + note[m.end():]).strip()) if m else note


NO_CHECK = "No check has run yet."
LEFT = re.compile(r"^\|\s*(i\d{2,3})\s*\|\s*(.+?)\s*\|\s*(done|refused)\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|")


def _left(say):
    """The improvements that left the list, newest first: {id, title, state, day} of each table line of
    archive/improvements.md. What came of each stays there, since it names files. No file gives an empty list."""
    try:
        text = ARCHIVE.read_text(encoding="utf-8")
    except OSError:
        return []
    rows = [m.groups() for m in map(LEFT.match, text.splitlines()) if m]
    return [{"id": i, "title": say(t), "state": s, "day": d} for i, t, s, d in sorted(rows, key=lambda r: r[3], reverse=True)]


RULE_LINE = re.compile(r"^- \*\*(.+?)\*\*(.*)$")  # one standing rule of profile/rules.md: its title in bold, then the rest
NOT_STANDING = ("conflicts", "retired")  # the headings of profile/rules.md under which a line is no standing rule
ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _home_file(rest, files):
    """The file of the catalogue the home of a rule names: the first name in code marks after Home: that is a file of
    a part, by its path, by its name, or by its number as 03 for 03-writing-style.md. None when the home names none,
    as the Protocol or the project instructions, which no part holds."""
    home = re.split(r"\.\s+(?:Also in|Since)\b", rest.partition("Home:")[2], maxsplit=1)[0]
    for name in re.findall(r"`([^`]+)`", home):
        name = name.strip().rstrip("/")
        for f in files:
            base = f.rsplit("/", 1)[-1]
            if name in (f, base) or f.endswith("/" + name) or (re.fullmatch(r"\d{2}", name) and base.startswith(name + "-")):
                return f
    return None


def _standing(say, file, catalogue):
    """(byAgent, retired) of his standing rules, profile/rules.md: each rule under the agent whose part holds the file
    its home names, the agents in the order of config/agents.toml. A file two agents hold goes to the first of them,
    so a rule of the apply steps reads under Judge. A home no part holds stays with the agent whose part holds the
    rules file itself, the one he would teach. Each rule is {rule, since, his, group}: its title in the new words,
    the day after Since (or the first day on its line), his words as he typed them, and its heading. Conflicts and
    Retired hold no standing rule, and the retired titles are listed apart. No file gives ([], [])."""
    try:
        text = RULES.read_text(encoding="utf-8")
    except OSError:
        return [], []
    parts, _ = _owner(file)
    order = [x["id"] for x in file["agents"]]
    holders = {}  # file -> the agents whose parts hold it
    for pid, p in catalogue.items():
        for f in _list(p.get("files")):
            if pid in parts:
                holders.setdefault(str(f), set()).add(parts[pid])
    first = lambda f: min(holders[f], key=order.index) if holders.get(f) else ""
    try:
        own = first(RULES.resolve().relative_to(ROOT.resolve()).as_posix())
    except ValueError:
        own = first("profile/rules.md")
    groups, retired, heading = {}, [], ""
    for line in text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
            continue
        m = RULE_LINE.match(line.strip())
        if not m or not heading:
            continue
        title, rest = m.group(1).strip(), m.group(2)
        if heading.lower() == "retired":
            retired.append(say(title))
        if heading.lower() in NOT_STANDING:
            continue
        since = re.search(r"Since (\d{4}-\d{2}-\d{2})", rest)
        day = since.group(1) if since else next(iter(ISO.findall(rest)), "")
        _, said, after = rest.partition("His words")
        his = re.match(r'[^"“]{0,40}["“]([^"”]+)["”]', after) if said else None
        agent = first(_home_file(rest, list(holders))) or own
        groups.setdefault(agent, []).append({"rule": say(title), "since": day, "his": his.group(1).strip() if his else "",
                                             "group": say(heading)})
    names = {x["id"]: x["name"] for x in file["agents"]}
    by_agent = [{"agent": a, "name": names[a], "rules": groups[a]} for a in order if a in groups]
    if "" in groups:  # no part holds the rules file: its rules still show, under the file's own name
        by_agent.append({"agent": "rules", "name": _cap(say("Your standing rules")), "rules": groups[""]})
    return by_agent, retired


def step_press(say, file, pr):
    """The press a Setup card names (piece 5 of T27 session 5), as {act, label, key, agent}, or None for none or for a
    timer's press, which is the step's own button. Its label is the model's, and its key is that of the agent whose Run
    it now it is, so the two show one state, else its own. Settings, Setup and Home's step read it by this one rule."""
    pr = pr if isinstance(pr, dict) else {}
    act = "" if pr.get("action") == "make-timer" else str(pr.get("action") or "")
    if not act:
        return None
    owner = _owner(file)[1].get(act, ("", {}))[0]
    runs = bool(owner) and any(x["id"] == owner and x["run"] == act for x in file["agents"])
    return {"act": act, "label": say(pr.get("label")), "key": f"run:{owner if runs else act}", "agent": owner}


def settings(data, file=None):
    """(PD.settings, PD.questions): the controls with their true keys, the setup steps still in
    config/setup.toml, the improvements with what each waits on, his decisions, the rule files, his standing rules by
    agent, and the system: the last checks, the open tasks, every switch, the kit and every skill. Every title and sentence Claude wrote is in the new words.
    His own words (a ruling) are as he gave them. questions are the cards with no ruling."""
    import map_work
    file = agents_file() if file is None else file
    say = _say(data)
    parts, buttons = _owner(file)
    names = {x["id"]: x["name"] for x in file["agents"]}
    work = _part(data, "work")
    catalogue = {p["id"]: p for p in _list(work.get("parts")) if isinstance(p, dict) and p.get("id")}
    texts = work.get("files") if isinstance(work.get("files"), dict) else {}
    label = lambda act, default: buttons[act][1]["label"] if act in buttons else default
    riding = _riding(data)
    made = _made(data)
    now_ids = _needed_now(data, file)
    # Each step names the agents whose own cards list it, by the one rule of _agent_steps, so the two never disagree: the
    # card that links Gmail names Read my mail, and the card that adds Chrome each agent with a press that needs it (K3
    # and K5 of T27 session 5). The agent of the card's own job comes first, then the rest in the order of the file.
    cards = [c for c in _list(_part(data, "controls").get("setup")) if isinstance(c, dict)]
    jobs_now = {j["id"]: j for j in _list(_part(data, "now").get("agents")) if isinstance(j, dict) and j.get("id")}
    timer_card = next((c for c in cards if c.get("job") == map_work.RIDE), None)
    chrome = _chrome_acts(data)
    card_agents = {}
    for x in file["agents"]:
        for c in _agent_steps(x, cards, riding, jobs_now, timer_card, chrome):
            card_agents.setdefault(c.get("id"), []).append(x)
    agents_of = lambda c: [x["id"] for x in sorted(card_agents.get(c.get("id"), []), key=lambda x: not (c.get("job") and x["job"] == c.get("job")))]

    # What a step copies and what it opens are the model's (ui.setup, page_model._setup), so the two never disagree.
    # The card's own fields give the rest: its title, what it gives, where, and its note as the how.
    shown = {u.get("id"): u for u in _list(_part(data, "ui").get("setup")) if isinstance(u, dict)}
    steps = []
    for c in _list(_part(data, "controls").get("setup")):
        if not isinstance(c, dict):
            continue
        job = str(c.get("job") or "")
        how = _how(c.get("note"))
        u = shown.get(c.get("id"), {})
        link = u.get("link") if isinstance(u.get("link"), dict) else {}
        lines = [x.strip() for x in re.split(r"\s(?=\d\.\s)", how)] if re.match(r"1\.\s", how) else []
        steps.append({"id": c.get("id", ""), "title": say(c.get("title")), "gives": say(c.get("gives")),
                      "optional": c.get("id") not in now_ids, "where": say(c.get("where")),
                      "step": {"how": say(how), "copy": str(u.get("copy") or ""),
                               "copyLabel": say(u.get("copyLabel")) if u.get("copy") else "", "link": str(link.get("href") or ""),
                               "switch": str(u.get("switch") or "")},
                      "steps": [say(x) for x in lines],
                      "button": label("make-timer", "") if job and job not in riding and job not in made else "", "agents": agents_of(c),
                      "press": step_press(say, file, u.get("press")),  # the press the card names, as Home's step reads it
                      "box": str(u.get("box") or ""),  # the switch the press needs first, drawn on the card as its box
                      "added": str(c.get("added") or "")})

    items = []
    for m in _list(work.get("improvements")):
        if not isinstance(m, dict):
            continue
        new = map_work.too_new(m, data.get("as_of"))
        part = catalogue.get(m.get("part"), {})
        items.append({"id": m.get("id", ""), "title": say(m.get("title")), "changes": say(m.get("gains")), "test": say(m.get("test")),
                      "button": "" if new else label("improve", "Build this"), "agent": parts.get(m.get("part"), ""),
                      "part": say(part.get("name")),
                      # what it waits on: new today first, else the line of config/improvements.toml (B2 of T27)
                      "waits": {"kind": "new", "line": "Press it on tomorrow's page."} if new
                      else {"kind": "on", "line": _stop_mark(say(m.get("waits")))} if str(m.get("waits") or "").strip() else None})

    # A card's answers and default stay as the card writes them: the answer he takes is saved as his ruling, and
    # sendGo and the apply step compare a ruling with the card's own text, letter for letter.
    cards = [c for c in _list(_part(data, "now").get("rulings")) if isinstance(c, dict)]
    decisions = [{"id": c.get("id", ""), "day": str(c.get("ruled_on") or c.get("added") or ""), "title": say(c.get("title")),
                  "what": say(c.get("what")), "ask": say(c.get("question") or c.get("ask")), "choices": [str(x) for x in _list(c.get("choices"))],
                  "default": str(c.get("default") or ""), "his": str(c.get("ruling") or ""), "open": not c.get("ruled_on"),
                  # a ruled card's later note, which opens with its day and year: shown beside the what (G4, T27 session 2),
                  # and corrected, the words of the what that note corrects, which the page strikes through (T27 session 4)
                  "note": say(c.get("note")), "noteDay": _note_day(c.get("note")), "corrected": say(c.get("corrected"))} for c in cards]
    open_cards = [c for c in cards if not c.get("ruled_on")]
    questions = [{"id": c.get("id", ""), "n": n, "of": len(open_cards), "question": say(c.get("question") or c.get("title")),
                  "answers": [str(x) for x in _list(c.get("choices"))], "changes": say(c.get("what")), "his": ""}
                 for n, c in enumerate(open_cards, 1)]

    rules = []
    for r in _list(_part(data, "ui").get("rules")):
        if isinstance(r, dict):
            rules.append({"name": say(r.get("t")), "what": say(r.get("s")), "text": text_key(r["path"]) if r.get("path") in texts else "",
                          "part": say(catalogue.get(r.get("part"), {}).get("name")), "agent": parts.get(r.get("part"), ""),
                          "covers": _covers(catalogue.get(r.get("part"), {}))})  # the files of its part, as a part's card says
    by_agent, retired = _standing(say, file, catalogue)  # his standing rules, by the agent whose part holds the file of each
    standing = sum(len(g["rules"]) for g in by_agent)

    ran = [r for r in _list(_part(data, "system").get("checks")) if isinstance(r, dict)]
    holder = {k: p["id"] for p in catalogue.values() for k in _list(p.get("switches"))}
    job_names = _job_names(file)
    switches = []
    for p in _list(_part(data, "controls").get("parts")):
        for s in _list(p.get("switches")):
            if not isinstance(s, dict) or s.get("shape") in ("note", "hidden"):
                continue
            agent = parts.get(holder.get(s.get("key")), "")
            switches.append({"key": s["key"], "name": job_names.get(s["key"]) or say(s.get("label")), "value": _shown(s), "what": say(s.get("what")),
                             "locked": s.get("shape") == "lock", "agent": agent, "agentName": names.get(agent, "")})
    # Start only on an open task with a brief, as run_action.task_problem takes it: a built task shows with no Start (old row 1841).
    # Each thing once (13 Nov, the check before the merge of session 1 of T27): a task with where it stands drops its status
    # cell, since the block says it again, and a status cell that is the state drops the state line. running is Running
    # since <time> while a Start of the task runs, as Not done yet says it (_running_of), which the page draws in place
    # of Start, and run_action refuses a second Start then (day-1 of the check before the merge of T27 session 5).
    running = _running_of(_today(data))

    def task(t):
        stands, what, line = _stands(say, t.get("stands")), say(t.get("text")), _cap(say(t.get("state")))
        if stands:
            what = ""
        elif what.rstrip(". ").lower() == line.lower():
            line = ""
        return {"id": t.get("id", ""), "title": say(t.get("what")), "what": what, "line": line,
                "button": label("start-task", "Start this task") if t.get("brief") and t.get("state") == "open" else "",
                "running": running("start-task", "task", str(t.get("id") or "")), "stands": stands}
    tasks = [task(t) for t in _list(_part(data, "now").get("tasks")) if isinstance(t, dict)]
    kit = catalogue.get("kit", {})
    # what works where, system_view.where: a chat, the Code tab, Chrome or a timer, drawn first on The system (T27 session 4)
    where = _part(data, "system").get("where") if isinstance(_part(data, "system").get("where"), dict) else {}
    pd_settings = {
        "controls": _controls(data, file),
        "setup": {"steps": steps, "done": 0, "of": len(steps)},
        "improvements": {"items": items, "done": _left(say)},
        "decisions": {"open": [d for d in decisions if d["open"]], "all": decisions, "none": "No decision waits on you."},
        "rules": {"files": rules, "n": standing, "live": standing, "retired": retired, "byAgent": by_agent},
        "system": {"where": {"name": say(where.get("name")), "lines": [say(x) for x in _list(where.get("lines")) if str(x or "").strip()]},
                   "checks": [{"name": say(r.get("check")), "result": str(r.get("result") or ""), "detail": say(r.get("detail")),
                               "day": _day_of(r.get("ran_at"))} for r in ran],
                   "checksLine": _checks_line(data)[0], "checksUses": _uses(data, "checks"),
                   "tasks": tasks, "switches": switches,
                   "kit": {"what": say(kit.get("does")), "button": label("make-kit", "Make a kit"), "uses": _uses(data, "make-kit")},
                   # every skill, command, agent and workflow under .claude, as system_view.skills reads them (the old page's S.skills)
                   "skills": [{"name": str(k.get("name") or ""), "kind": str(k.get("kind") or ""), "does": say(k.get("does")),
                               "starts": [say(x) for x in _list(k.get("starts"))]}
                              for k in _list(_part(data, "system").get("skills")) if isinstance(k, dict) and k.get("name")]},
    }
    return pd_settings, questions


# ---------- Not done yet and Not proven yet, on Home's Claude's work (B2 of T27, session 4) ----------

NOT_DONE_SKIP = ("improve", "start-task")  # presses whose task or improvement has its own line in Not done yet
PRESS_AGAIN = "Press again"
PART_WORD = {"cv": "CV", "letter": "letter", "outreach": "messages"}  # a part as pressTitle of store.js says it, its PART_WORD


def not_done(data, file=None):
    """PD.home.notDone: what is still open, each with where it comes from and its one press, in this order: each open
    task with a brief (Start), each improvement with what it waits on (its press as on Settings, none on the day it is
    added), then each press that failed or was cut in the last 14 days and that no later press overtook
    (map_work.not_pressed_again), with Press again. [{key, kind, title, line, from, button, act, args, agent, running}].
    kind is task, improvement or again. key is the store's key of its press, task:<id> or improve:<id>, which the store
    turns into its press, or again:<ledger id>. act and args are the press, so Press again makes the same press. agent is the agent whose
    button it is. running is Running since <time> while a press of it runs, else ''. While a task's Start or an
    improvement's Build this runs, its line is '', so Running since stands alone, since a chat may write the brief's Next
    line before it closes, and what an improvement waits on is under way. A press of
    Start or of an improvement never shows as a press again, since its task or its improvement has its own line. A
    press again is offered only while the page would take it on its rows as they stand now (whyNot of store.js): each
    role still on the page, a Pipeline row in the from list of its action, and an answer of What happened its row takes
    now. Its title names it as pressTitle of store.js does, with the role it acts on. Every sentence Claude wrote is in
    the new words, and every name of the tracker is kept whole. Read from the homes that exist, so no record is written
    for it."""
    import map_work
    file = agents_file() if file is None else file
    say = _say(data)
    today = _today(data)
    parts, buttons = _owner(file)
    work = _part(data, "work")
    catalogue = {p["id"]: p for p in _list(work.get("parts")) if isinstance(p, dict) and p.get("id")}
    acts = {a["id"]: a for a in _list(work.get("actions")) if isinstance(a, dict) and a.get("id")}
    label = lambda act, default: buttons[act][1]["label"] if act in buttons else default
    agent = lambda act: buttons[act][0] if act in buttons else ""
    running = _running_of(today)

    out = []
    for t in _list(_part(data, "now").get("tasks")):
        if not isinstance(t, dict) or t.get("state") != "open" or not t.get("brief"):
            continue
        stands = _stands(say, t.get("stands"))
        nxt = next((x["text"] for x in stands.get("lines", []) if x["name"].lower() == "next"), "")
        run = running("start-task", "task", str(t.get("id") or ""))
        out.append({"key": f"task:{t.get('id', '')}", "kind": "task", "title": _cap(say(t.get("what"))),
                    "line": "" if run else _cap(nxt) or _stop_mark(_cap(say(t.get("text")))), "from": "An open task",
                    "button": label("start-task", "Start this task"), "act": "start-task",
                    "args": {"task": str(t.get("id") or "")},  # the store adds its brief from live.tasks, by the key
                    "agent": agent("start-task"), "running": run})
    for m in _list(work.get("improvements")):
        if not isinstance(m, dict) or not m.get("id"):
            continue
        new = map_work.too_new(m, data.get("as_of"))
        part = say(catalogue.get(m.get("part"), {}).get("name"))
        run = running("improve", "improvement", str(m["id"]))
        out.append({"key": f"improve:{m['id']}", "kind": "improvement", "title": say(m.get("title")),
                    "line": "" if run else "Press it on tomorrow's page." if new else _stop_mark(say(m.get("waits"))),
                    "from": f"An improvement to {part}" if part else "An improvement",
                    "button": "" if new else label("improve", "Build this"), "act": "improve", "args": {"improvement": str(m["id"])},
                    "agent": agent("improve"), "running": run})
    import page_data
    import page_words as pw
    apps, takes = _part(data, "ui", "apps"), _part(data, "ui", "whatFits")

    def rows_of(a, args):
        """The rows a press names, as rowsOf of store.js reads them."""
        if a.get("rows") == "rows":
            return str(args.get("rows") or "").split()
        return [str(args[k]) for k in ("row", "radar_id") if a.get("rows") and args.get(k)]

    def fits_now(a, args, ids):
        """Whether the page would take this press on its rows as they stand now, as whyNot of store.js reads them."""
        for i in ids:
            r, radar = apps.get(i), bool(re.fullmatch(r"R\d+", i))
            if not isinstance(r, dict):
                return False  # the role is no longer on the page
            status = "" if radar else str(r.get("status") or "")
            if not radar and isinstance(a.get("from"), list) and status not in a["from"]:
                return False
            off = [] if radar else _list(r.get("whatOff"))
            if a["id"] == "outcome" and takes and (args.get("what") not in _list(takes.get(status)) or args.get("what") in off):
                return False
        return True

    def title_of(a, args, ids):
        """The name of a press as pressTitle and aboutOf of store.js put it: the button in the new words with its round or
        its answer, or the part it builds, then the role, the roles, the link, or the mail and its role."""
        what, rd = str(args.get("what") or ""), map_work.AGAIN_ROUND.match(str(args.get("notes") or ""))
        if a["id"] in ("build-part", "change"):
            head = f"{'Build only the' if a['id'] == 'build-part' else 'Change the'} {PART_WORD.get(what, 'file')}"
        else:
            head = (say(a.get("label")) + (f" {rd.group(1)}" if rd else "")
                    + (f" ({pw.table('outcomes').get(what, what)})" if a["id"] == "outcome" and what else ""))
        known = [apps[i] for i in ids if isinstance(apps.get(i), dict)]
        cos = [page_data.tidy(r.get("company")) for r in known]
        if args.get("url"):
            import urllib.parse
            try:
                u = urllib.parse.urlsplit(str(args["url"]))
                s = (u.hostname or "").removeprefix("www.") + u.path.rstrip("/")
                about = s if len(s) <= 70 else s[:69] + "…"
            except ValueError:
                about = "a posting link"
        elif args.get("mail"):
            m = next((m for m in page_data.mails(data) if m["id"] == str(args["mail"])), {})
            who = str(m.get("from") or "").strip()  # as he reads it, never an address (page_data.mails)
            about = (f"the mail from {who}" if who else "a mail") + (f" for {cos[0]}" if cos else "")
        elif len(known) == 1:
            about = f"{cos[0]}, {page_data.tidy(known[0].get('role'))}"
        else:
            about = re.sub(r", (?=[^,]*$)", " and ", ", ".join(cos)) if len(cos) <= 3 else f"{', '.join(cos[:2])} and {len(cos) - 2} more roles"
        return f"{head}: {about}" if about else head

    for e in map_work.not_pressed_again(today):
        a = acts.get(e["action"])
        if e["action"] in NOT_DONE_SKIP or not a:  # its item has its own line, or the press is no longer on the list
            continue
        ids = rows_of(a, e["args"])
        if not fits_now(a, e["args"], ids):  # the page would refuse it on its rows as they stand now
            continue
        d = _day_of(e["day"])
        when = f"{int(d[8:10])} {MONTHS[int(d[5:7]) - 1]}" if d else ""
        out.append({"key": f"again:{e['id']}", "kind": "again", "title": title_of(a, e["args"], ids),
                    "line": _stop_mark(say(e["summary"])) if e["summary"] else "",
                    "from": f"{'Cut off' if e['status'] == 'cut' else 'Failed'}{f' on {when}' if when else ''}, a press of yours",
                    "button": PRESS_AGAIN, "act": e["action"], "args": dict(e["args"]), "agent": agent(e["action"]),
                    "running": ""})
    return out


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def not_proven(data, file=None):
    """PD.home.notProven: what no test or run has shown yet, from the unproven lines of the parts (config/parts.toml), in
    the order of the agents and of each agent's parts, then any part no agent holds: [{what, proves, part, partName,
    agent, card, task}]. proves says who can show it (PROVES), and names a card or a task by its title, never its id.
    card and task are the id a line names, else ''. A line whose card is not in config/eyes.toml or whose task is not
    open is left out, so a kit, which has neither, shows only the lines that are its own. A line the next timer run shows
    is left out while no timer is made (_made), as on a friend's first day, and so is a line marked timer, which is
    about a timer already made. The check before the merge of T27 session 4 and its recheck found them."""
    file = agents_file() if file is None else file
    say = _say(data)
    work = _part(data, "work")
    catalogue = [p for p in _list(work.get("parts")) if isinstance(p, dict) and p.get("id")]
    cards = {str(c.get("id")): c for c in _list(_part(data, "now").get("rulings")) if isinstance(c, dict)}
    tasks = {str(t.get("id")): t for t in _list(_part(data, "now").get("tasks")) if isinstance(t, dict) and t.get("state") == "open"}
    parts, _ = _owner(file)
    order = [p for x in file["agents"] for p in x["parts"]]
    rank = lambda p: (order.index(p["id"]) if p["id"] in order else len(order))
    made = _made(data)
    out = []
    for p in sorted(catalogue, key=rank):
        for u in _list(p.get("unproven")):
            if not isinstance(u, dict) or not str(u.get("what") or "").strip():
                continue
            kind, _, ref = str(u.get("by") or "").partition(":")
            if not made and (kind == "timer-run" or u.get("timer") is True):  # about a timer, while none is made
                continue
            if kind == "card":
                if ref not in cards:
                    continue
                proves = f"Your answer on the card {say(cards[ref].get('title')).rstrip(' .')} shows it."
            elif kind == "task":
                if ref not in tasks:
                    continue
                proves = f"A chat that works on the task {say(tasks[ref].get('what')).rstrip(' .')} shows it."
            elif kind in PROVES:
                proves = PROVES[kind]
            else:
                continue
            out.append({"what": _stop_mark(say(u["what"])), "proves": proves, "part": p["id"], "partName": say(p.get("name")),
                        "agent": parts.get(p["id"], ""), "card": ref if kind == "card" else "", "task": ref if kind == "task" else ""})
    return out


# ---------- the insights, the profile and the texts ----------

WENT_OUT = ("sent", "replied", "interview", "rejected", "noresponse")  # the stages of a role that went out, as page_data counts them
NOT_ON_RECORD = ("Not on record", "Not known", "No link on record")  # a row of a replies table where nothing is known


def _n(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def _finding_button(act, buttons):
    """A finding's one press, from the model's own (page_model._finding_act): Build these with its rows, Read my mail,
    or the press that turns it into an improvement."""
    act = act if isinstance(act, dict) else {}
    if act.get("p") == "build-rows":
        rows = [str(x) for x in str((act.get("args") or {}).get("rows") or "").split()]
        return {"label": f"Build these {len(rows)}", "kind": "build", "ids": rows, "set": ""}, rows
    if act.get("p") == "read-mail":  # the model's own words, since the mail agent's button of that action is its Run it now
        return {"label": str(act.get("label") or "Read my mail"), "kind": "mail"}, []
    return {"label": buttons["do-finding"][1]["label"] if "do-finding" in buttons else "Build this", "kind": "do"}, []


def insights(data, file=None):
    """PD.insights: the counts of the figures, the last weekly read and its findings, what a press of the weekly read
    uses (weeklyUses, _uses), and what got replies. A finding
    shows its own title, evidence and proposal as the model wrote them for his page, in the new words, its agent from
    its part, and its rows where its press names any. A work finding goes under search, a system one under system.
    The sentence of what got replies counts the roles that went out as the figure Sent in all does, and the tables
    under it keep the tracker's count by send date, with its note."""
    file = agents_file() if file is None else file
    say = _say(data)
    parts, buttons = _owner(file)
    names = {x["id"]: x["name"] for x in file["agents"]}
    ui = _part(data, "ui")
    c = ui.get("counts") if isinstance(ui.get("counts"), dict) else {}
    at = lambda s: int(c.get(s) or 0)
    diag = _part(data, "system", "diagnosis")
    raw = {f.get("id"): f for f in _findings(data)}
    search, system = [], []
    for f in _list(_part(data, "ui", "insights").get("findings")):
        if not isinstance(f, dict) or f.get("id") not in raw:
            continue
        agent = parts.get(raw[f["id"]].get("part"), "")
        button, rows = _finding_button(f.get("act"), buttons)
        one = {"id": f["id"], "area": str(f.get("area") or ""), "title": say(f.get("title")), "shows": say(f.get("shows")),
               "todo": say(f.get("todo")), "button": button, "rows": rows,
               "agents": [agent] if agent else [], "agentNames": [names[agent]] if agent else []}
        (system if one["area"] == "system" else search).append(one)
    facts = diag.get("facts") if isinstance(diag.get("facts"), dict) else {}
    moved = [f"{facts[k]} to {say(k.rsplit(', ', 1)[-1])}" for k in facts if k.startswith("rows moved this week") and facts[k]]
    week_line = (f"{_n(int(facts.get('sends') or 0), 'send')} and {_n(int(facts.get('builds') or 0), 'build')}."
                 + (f" Roles moved: {', '.join(moved)}." if moved else "")) if diag else ""
    out_t = _part(data, "system", "outcomes")
    # one count of sent on the whole page: the stages that went out, as page_data counts them, and of them the ones that
    # heard back. The tracker's total counts rows with a send date, and a role can go out with none on record.
    sends, positive, rejected = sum(at(s) for s in WENT_OUT), at("replied") + at("interview"), at("rejected")
    apps = ui.get("apps") if isinstance(ui.get("apps"), dict) else {}
    who = [{"id": str(i), "co": str((apps.get(str(i)) or {}).get("company") or ""), "stage": s}
           for s in ("interview", "replied") for i in _list(_part(data, "ui", "order").get(s))]
    tables = []
    for t in _list(_part(data, "ui", "insights", "replies").get("tables")):
        if not isinstance(t, dict):
            continue
        rows = []
        for r in _list(t.get("rows")):
            name, s, p, rj = (list(r) + ["", 0, 0, 0])[:4]
            rows.append({"name": say(name), "sends": int(s or 0), "positive": int(p or 0), "rejected": int(rj or 0),
                         "rate": f"{int(p or 0)} of {int(s or 0)}" if s else "No sends yet", "unknown": name in NOT_ON_RECORD})
        tables.append({"title": say(t.get("title")), "col": say(t.get("col")), "note": say(t.get("note")), "rows": rows})
    return {"counts": {"sentAll": sends, "heard": positive, "interviews": at("interview")},
            "made": str(diag.get("made") or "")[:10], "week": re.sub(r"^\d{4}-W0?", "Week ", str(diag.get("week") or "")),
            "weekLine": week_line, "weeklyUses": _uses(data, "diagnose"), "search": search, "system": system,
            # with no role sent the section shows its empty line, as a first day does (walk-1), not 0 of 0 sent roles
            "replies": {"sentence": f"{positive} of {_n(sends, 'sent role')} got a reply, an interview or an offer." if out_t and sends else "",
                        "note": say(out_t.get("note")), "sends": sends, "positive": positive, "rejected": rejected,
                        "who": who if out_t else [], "tables": tables}}


def profile(data):
    """PD.profile: the lean part of the profile, as cp.lean_profile gives it: the applied facts and each item's
    title. The rest stays in profile.json beside the page. The key people is never written."""
    import control_page as cp
    lean = cp.lean_profile(data.get("profile") if isinstance(data.get("profile"), dict) else {})
    return {k: v for k, v in lean.items() if k != "people"}


def texts(data):
    """PD.texts: {key: {name}} for each text of files.json, keyed by text_key of its path. The text stays in
    files.json. Two paths that give one key stop the build."""
    files = _part(data, "work", "files")
    out, seen = {}, {}
    for path in (files if isinstance(files, dict) else {}):
        key = text_key(path)
        if key in seen:
            raise SystemExit(f"scripts/page_system.py: two texts give the key {key}, {seen[key]} and {path}. Rename one.")
        seen[key] = path
        out[key] = {"name": _text_name(path)}
    return out


# ---------- the system half of live ----------

ACTION_LIVE = ("id", "kind", "timer_ok", "chrome", "rows", "from", "args", "uses", "why_chat")  # what the store checks a press against, and what it uses and why a chat runs it
SWITCH_LIVE = ("key", "label", "type", "value", "raw", "gen", "limits", "choices", "regex", "keep_one", "unset")  # the last three as map_controls gives them


def send_go(data, file=None):
    """{mode, words, card} for Send in Chrome, from his ruling on the card config/agents.toml names, compared with that
    card's own text letter for letter: press when it is the card's second answer, ask when it is empty, the default or
    the first answer, else own, with his words. A card the model does not hold reads ask."""
    file = agents_file() if file is None else file
    card = next((c for c in _list(_part(data, "now").get("rulings")) if isinstance(c, dict) and c.get("id") == file["send_card"]), {})
    ruling = str(card.get("ruling") or "").strip()
    choices = [str(x).strip() for x in _list(card.get("choices"))]
    if len(choices) == 2 and ruling == choices[1]:
        mode = "press"
    elif not ruling or ruling == str(card.get("default") or "").strip() or (choices and ruling == choices[0]):
        mode = "ask"
    else:
        mode = "own"
    return {"mode": mode, "words": ruling if mode == "own" else "", "card": file["send_card"]}


def live(data, file=None, ins=None, lean=None):
    """The keys of live this module writes (LIVE_KEYS), each from the source the plan's table of live names. No action
    carries its command or its prompt. An action's label is its own name in the new words, one for each action, where
    a button of config/agents.toml may share one, as each agent's Run it now does. A card's answers and default, his
    words and every at stay as written, since the store and the apply step compare them letter for letter. ins and
    lean are PD.insights and PD.profile when the build has them already."""
    import map_work
    import page_words as pw
    import run_job
    file = agents_file() if file is None else file
    say = _say(data)
    work, controls, now = _part(data, "work"), _part(data, "controls"), _part(data, "now")
    lean = profile(data) if lean is None else lean
    ins = insights(data, file) if ins is None else ins
    # refuse_held is not among the fields the model carries (map_work.PAGE_ACTION), so it is read from the list of
    # buttons itself, only when the model has actions to say it of
    held = {a["id"] for a in map_work.actions() if a.get("refuse_held")} if _list(work.get("actions")) else set()
    actions = []
    for a in _list(work.get("actions")):
        if not isinstance(a, dict) or not a.get("id"):
            continue
        one = {k: a[k] for k in ACTION_LIVE if a.get(k)}  # chrome, rows and from only where the action has them
        one.update(timer_ok=bool(a.get("timer_ok")), args=dict(a.get("args") or {}), label=say(a.get("label")),
                   refuse_held=a["id"] in held)
        actions.append(one)
    switches = []
    job_names = _job_names(file)
    for p in _list(controls.get("parts")):
        for s in _list(p.get("switches")):
            if isinstance(s, dict) and s.get("key"):
                one = {k: s.get(k) for k in SWITCH_LIVE}
                one["label"] = job_names.get(s["key"]) or say(s.get("label"))
                one["unset"] = bool(s.get("unset"))  # the page shows Not set yet, and raw stays for the check of a change
                if isinstance(one["limits"], (tuple, list)):  # map_controls gives a tuple, the page reads a list
                    one["limits"] = list(one["limits"])
                switches.append(one)
    words = pw.table("values")
    values = {}
    for s in switches:
        if s["key"].startswith("values."):
            mode = str(s["raw"] or "")
            values[s["key"].split(".", 1)[1]] = {"mode": mode, "label": words.get(mode, mode), "name": s["label"]}
    timer_at = _part(data, "ui").get("timerAt")
    used = work.get("used")
    told = data.get("told") if isinstance(data.get("told"), dict) else {}
    improvements = []
    for m in _list(work.get("improvements")):
        if isinstance(m, dict):
            new = map_work.too_new(m, data.get("as_of"))
            improvements.append({"id": m.get("id", ""), "title": say(m.get("title")), "new": bool(new), "press": not new})
    return {
        "actions": actions, "switches": switches,
        "jobs": [{"job": str(j.get("job") or ""), "on": j.get("runs") == "yes", "made": bool(j.get("timer")) and j.get("timer") != run_job.NO_TIMER,
                  "ride": j.get("ride") == map_work.RIDE}
                 for j in _list(controls.get("jobs")) if isinstance(j, dict)],
        "timerAt": [str(t) for t in _list(timer_at)],
        "used": dict(used) if isinstance(used, dict) else {},
        "backDays": work.get("back_days") if isinstance(work.get("back_days"), int) else None,
        "recent": [dict(e, summary=say(e.get("summary")), **({"title": map_work.DUE_NAMES[_due(e)]} if _due(e) else {}))
                   for e in _list(work.get("recent")) if isinstance(e, dict)],
        "cards": [{"id": c.get("id", ""), "at": str(c.get("at") or ""), "choices": [str(x) for x in _list(c.get("choices"))],
                   "default": str(c.get("default") or ""), "open": not c.get("ruled_on")}
                  for c in _list(now.get("rulings")) if isinstance(c, dict)],
        "sendGo": send_go(data, file),
        "profileApplied": copy.deepcopy(lean.get("applied") or {}), "profileTitles": dict(lean.get("titles") or {}),
        "parts": [{"id": p["id"], "name": say(p.get("name"))} for p in _list(work.get("parts")) if isinstance(p, dict) and p.get("id")],
        "partChanges": [dict(c) for c in _list(work.get("part_changes")) if isinstance(c, dict)],
        "setup": [{"id": c.get("id", ""), "title": say(c.get("title")), "job": str(c.get("job") or "")}
                  for c in _list(controls.get("setup")) if isinstance(c, dict)],
        "told": {"setup": dict(told.get("setup") or {}) if isinstance(told.get("setup"), dict) else {}},
        "values": values,
        "words": {"words": [[o, n] for o, n in pw.pairs()], "files": [[k, v] for k, v in pw.table("files").items()]},
        "tasks": [{"id": t.get("id", ""), "title": say(t.get("what")), "brief": str(t.get("brief") or "")}
                  for t in _list(now.get("tasks")) if isinstance(t, dict)],
        "improvements": improvements,
        "findings": [{"id": f["id"], "title": f["title"], "rows": list(f["rows"])} for f in ins["search"] + ins["system"]],
    }


# ---------- the build ----------

def build(data):
    """The system side of pd and live: the keys of PD_KEYS and LIVE_KEYS, each filled from the model and
    config/agents.toml, and no other key. A new shape is made at each call, so no two pages share one."""
    file = agents_file()
    pd_agents, path, beside = agents(data, file)
    pd_settings, questions = settings(data, file)
    ins, lean = insights(data, file), profile(data)
    pd = {"agents": pd_agents, "settings": pd_settings, "insights": ins, "profile": lean, "texts": texts(data),
          "questions": questions, "path": path, "pathBeside": beside}
    return {"pd": pd, "live": live(data, file, ins, lean)}
