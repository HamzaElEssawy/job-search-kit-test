---
disable-model-invocation: true
---

# /reset - back to a blank profile

Destructive, so nothing changes before the candidate types the scope word again to confirm.

`$ARGUMENTS` is the scope:
- `profile`: canon, the behavioral profile, the lanes, the STAR stubs, the answer bank lines, the profile statements, `profile/own_words.md`, `profile/stories.md`, the search queries, `config/me.toml` and the personal switches go back to their blank templates. The writing rules, the scripts, the tracker and every built CV and letter stay.
- `documents`: every file the candidate put in `documents/cv`, `linkedin`, `diplomas` and `references` is deleted. The folders and `documents/README.md` stay. Saved postings in `documents/applications/` stay.
- `all`: both.

With no scope, ask which one, in one line each, and stop.

## Steps

1. List exactly what the scope clears: each file with "has content" or "already blank", and for `documents` each file by name.
2. Ask the candidate to type the scope word again to confirm. Anything else stops here with nothing changed.
3. Commit first, so the reset can be undone: `git add -A && git commit -m "Before /reset <scope>"`. Say in one line that typing undo the reset brings it all back. On those words, run `git revert --no-edit <sha of the reset commit>` yourself, and never show them the command or the id.
4. `profile`: write each file back from its blank template in `kit/templates/`, at the same path under it (`kit/templates/config/me.toml` for `config/me.toml`), keeping the headings: the "TBD - ask" skeletons that `/setup` fills. The answer bank of `08-submit.md` and the profile statement of `05-cv-templates.md` take their blank bodies from `kit/templates/sections/`. Reset the switches with `python3 scripts/controls.py set`: `find.title_patterns []`, `find.locations []`, `find.high_fit_patterns []`, `replies.mailbox "TBD - ask"`, and each `values.*` back to its default (gambling ask, crypto flag, banks_lending_insurance build, defence ask, vice ask). Keep `[page] url` in `config/me.toml`, so the control page keeps its link.
5. `documents`: delete the listed files, never a folder or a README.
6. Commit with the message "/reset <scope>" and say in one line what changed, and that saying set me up in a chat starts setup again, as at the first install.

The tracker is never reset here. The control page keeps its link and its database.
