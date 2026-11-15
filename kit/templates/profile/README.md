# Profile index

Start here for any fact, story, rule or decision about your job search. Each kind of thing has one home. This page points to it and never copies it.

| Kind | Its one home | How to read it |
|---|---|---|
| Facts about you | `.claude/skills/job-application-assistant/01-candidate-profile.md` | Canon. Changes only on your word. Its guardrails are release blockers |
| Who you are, as data | `config/me.toml` | Name, contacts, CV presets, the strings every CV must hold, your control page link |
| What your CV shows | `profile/cv_analysis.md` | The analysis setup showed first: lanes, the gap, roles that fit, what the CV lacks. A reading of the CV, not canon |
| How you work | `.claude/skills/job-application-assistant/02-behavioral-profile.md` | Inferred unless you took an assessment |
| Your real words | `profile/own_words.md` | What you typed and said, each excerpt with its source and date. Read for your register. Never copied into a message. You add one on the Profile tab of the control page, Facts and stories, Writing samples, and it is written as you typed it |
| Your stories | `profile/stories.md` | One entry per story, with its source. A story you add on the Profile tab, Facts and stories, A new story, goes under Added on the page as you wrote it. A CV or a letter tells it once `01` holds it |
| Your CV headers | `.claude/skills/job-application-assistant/01-candidate-profile.md`, Contact and geo presets | The place and the phone at the top of each CV. `config/me.toml` [cv.presets] holds the same table as data. You change one on the Profile tab, Where you stand, CV headers, and the next chat shows the change, asks your yes and writes both |
| Live state of each role | `job_search_tracker.xlsx` | Only through `scripts/tracker.py` (`find`, `show <id>`, `count`, `yours`) |
| Warm contacts | `network/` | One file per person, `network/README.md` says how |
| Postings and sent files | `documents/applications/<company>_<role>/`, `cv/`, `cover_letters/` | The posting as saved, the CV, letter and outreach file as built |
| Your calls | `config/eyes.toml` | Cards on the Home tab of the control page, each with its default |
| Switches | `config/controls.toml` | The Settings tab of the control page |
| What you can press | `config/actions.toml` | The Home and Applications tabs of the control page |
| When each timer was made | `config/timers.toml` | The day each timer was made in the Claude app and the time it was made with. Empty until setup makes the press timer |

## How it stays right

- A new fact goes into `01` on your word, then into `config/me.toml` when it is a contact, a preset or a guardrail.
- A new rule goes into the file that acts on it, the same day.
- A conflict between two homes becomes a card in `config/eyes.toml`, never resolved by Claude alone.
