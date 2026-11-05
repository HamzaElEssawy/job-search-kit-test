# Job search assistant

## Role
This folder is a job application workspace for one person, the candidate. Claude judges roles against the candidate's profile, builds CVs, letters and outreach messages, submits applications in Chrome when asked, logs everything in the tracker, reads replies from the mailbox, and prepares the candidate for interviews.

If `config/me.toml` has an empty `name` under `[owner]`, setup has not run yet. Whatever the first message says, start setup by `.claude/commands/setup.md`, unless it is a scheduled task's instructions. Nothing else runs before it.

The start step `.claude/hooks/start.sh` runs when a session opens here, with sh on a Mac and Linux and with Git Bash on Windows. It puts the kit's own Python and TeX first on every command's PATH (`scripts/kit_path.sh`), and says whether setup or the session start steps come first. `scripts/install_tools.sh` gets uv and hands over to `scripts/install_tools.py`, which installs those tools in the home folder without an admin password on all three systems, and `check` says what is there. On a Mac, never run `python3`, `git` or `make` before the developer tools are in: without them each opens an install box. On Windows, `python3` is the kit's own only once the install wrote it.

## Canon first
The profile, contact and geo presets, blocked claims, banned phrasings and number rules live in `.claude/skills/job-application-assistant/01-candidate-profile.md`. Read it before writing any CV, letter, message or form answer. Its guardrails are release blockers. Reframe, never fabricate. A fact canon does not hold is asked once, never guessed. When agentic coding or AI tooling is mentioned, name **Claude Code**.

`config/me.toml` holds the same identity as data: name, contacts, CV presets, the strings every CV must hold and the control page's link. When canon changes one of those, `me.toml` changes in the same sitting.

Any fact, story or rule starts from `profile/README.md`, which names the one home of each.

**Values:** the rulings are switches in `[values]` of `config/controls.toml`, set in `/setup` and changed on the control page. `04-job-evaluation.md` says how each is read. Location and visa are never a gate.

## Where things are
- `.claude/commands/setup.md`: `/setup`, the first run and any later change of profile or settings. `.claude/commands/apply.md`: `/apply`, the one way to judge, build, review and log a role. `.claude/commands/interview.md`: `/interview`. `.claude/commands/replies.md`: `/replies`, reads the mailbox read-only and logs replies in the tracker. `.claude/commands/reset.md`: `/reset`, back to a blank profile after a confirmation. `.claude/skills/job-scraper/`: `/scrape`, finds roles in the channels that need Chrome and through WebSearch.
- `.claude/skills/job-application-assistant/`: the files they read, indexed in its `SKILL.md`. `08-submit.md` is submitting in Chrome. `10-cv-analysis.md` is the CV analysis setup shows first, and its file `profile/cv_analysis.md` (checked by `scripts/cv_analysis.py`).
- `.claude/agents/reviewer.md`: the reviewer `/apply` spawns once per batch. `.claude/workflows/judge-panel.js`: the judge panel `/apply` runs once per batch before it (`scripts/panel.py` records it).
- `cv/` (moderncv, built by `scripts/build_cv.py` from `cv/main_example.tex` and a lens), `cover_letters/` (cover.cls letters and `outreach_<company>.md`), `network/` (warm contacts as people), `documents/` (the candidate's source files and, under `applications/`, saved postings).
- `scripts/ats.py`: `fetch <url>` prints a posting as text, `tier <url>` names the ATS and its submit tier, `board <slug file>` sweeps public ATS boards. `scripts/find.py run` sweeps the boards in `config/boards/` into Radar by the `[find]` switches, `find.py add <url>` adds one role, and `find.py radar` lists the open Radar rows.
- `job_search_tracker.xlsx`: THE tracker, one file. Read and written only through `scripts/tracker.py`.
- `config/controls.toml`: every switch, one section per part. `python3 scripts/controls.py show` lists them, `controls.py set <part.key> <value>` changes one. `scripts/run_job.py <job>` runs a job when `[schedule]` says on, timed by a Desktop scheduled task made only after the candidate's yes. `config/setup.toml` holds the Setup cards: a step only the candidate can do becomes a card there, never a request in chat.
- The control page, the link in `config/me.toml` under `[page] url`: the one page where the candidate sees and changes everything. `python3 scripts/control_page.py build <out>` writes it from this folder, and its docstring says how to publish it and how what the candidate saves is applied. `config/parts.toml` is the catalogue of parts, `config/actions.toml` the closed list of what can be pressed, `config/improvements.toml` the live list of improvements, `config/eyes.toml` the calls only the candidate makes.
- `scripts/diagnose.py`: the weekly diagnosis of the system, on the Insights tab. `scripts/advice.py`: the advice about the candidate the same Monday session writes after it, 3 to 8 cards on Home and the Profile tab, read from the tracker, the rooms and the replies on record.

## Session start and end
1. `python3 scripts/tracker.py protocol`, then `python3 scripts/tracker.py sweep` (SENT with no news for `replies.no_response_days` becomes NO RESPONSE and moves to Archive).
2. When `[page] url` is set: apply what the candidate saved on the control page by the Apply steps in the docstring of `scripts/control_page.py`, through `done`. "No change waits." ends it. Say in one line what changed. A refused flip is never worked around.
3. When `[page] url` is set: run what the candidate pressed by the Pickup steps in the docstring of `scripts/run_action.py`. Print what will run before it runs. A press is the candidate's yes, so nothing is asked again. Say in one line per action what came of it, rebuild and publish the page, write the results back, then `finish`.
4. Stop there, except for what was pressed in step 3. Follow-ups are never counted, raised or chased.

A session opened in the Claude app runs these steps at its first message, whatever it says, as the start step reminds it.

Session end: any role triaged, built or sent this session is in the tracker before stopping. Every session closes with what waits on the candidate, in plain words, and the one line that starts the next session. When a session changed what the control page shows, the page is rebuilt and published before it closes.

## Standing rules
- **Ask once, in plain words.** An ask names the thing in the candidate's terms and says what the answer changes. No internal code without saying what it is. The candidate's decisions are recorded in their own words.
- **Control from the page.** Anything the candidate decides or changes gets a control on the control page, and the folder applies it.
- **Apply without a connection.** A connection is never a precondition and no role waits on a reply. Every build ships drafted messages, and sending them is the candidate's choice.
- **Nothing leaves without a yes.** Claude never sends mail, never answers a recruiter without the candidate's words, and submits a form only after the start line in `08-submit.md`.
- **Timers only after a yes.** A scheduled task is made only after the candidate's yes to that exact job and time.
- **A lesson goes into the file that acts on it**, the same day.
- **Local only.** Nothing is pushed anywhere unless the candidate asks.
