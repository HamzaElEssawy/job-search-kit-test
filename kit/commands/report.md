---
description: Report a problem, or give feedback, to the person who made this kit. Use when the person says "report a problem", "send feedback", "something is wrong", "it does not work", "tell the person who sent me this", or asks how to reach the person who gave them the kit.
---

# /report - a problem report for the person who made this kit

The person who made this kit can fix what went wrong only if they hear about it. This makes a short report with nothing private in it, shows it, and with a yes opens a new email in the person's own mail app. They press Send. Claude never sends it.

## How to speak

Plain words, short sentences. Never name a file, a folder path, a command or a script to them.

## Steps

1. Ask in one line what happened, in their words, unless the chat already says it. Take for yourself, without asking, the step they were at and the last error line this chat saw, if any.
2. Run `python3 scripts/report.py make "<their words>" --step "<where it happened, in plain words>" --error "<the error line>"`. Leave out `--step` or `--error` when there is none. It runs on any Python 3. Run it only once a Python is safe to call: on a Mac, only when `xcode-select -p` prints a path, since before the developer tools are in, python3 opens an install box. On Windows, only when `sh scripts/install_tools.sh check` says the kit's Python is there. When neither holds, or the run fails, write the report in the chat yourself, with the same lines: their words, where, the error, the date, the computer as the chat shows it, and the made line of `config/report.toml` read with Read. Leave out anything private, as the script would.
3. Show them the report as it printed, above the line Saved, with the address it goes to (the to line of `config/report.toml`) beside it. Say in one line that their name, contacts, CV, profile and page are not in it, and that they may change their words. Say that the lines under Tools are for the person who made the kit, hold nothing private, and are best left in. When they change their words, run make again with the new words.
4. Ask: "Shall I open a new email with this, to the person who made your kit? You press Send yourself." On a yes, run `python3 scripts/report.py mail <the file make saved>` and say the line it prints, in your words. When it says the email holds a shortened report, show the whole report again so they can paste it in.
5. When it says there is no address, or no mail app opened, or they say an account screen or an app picker opened in place of an email: say they can copy the report into an email or a message to the person who gave them the kit, and that a photo of the screen helps too. When you wrote the report by hand in step 2, this is the way, with the address beside it.

## Rules

- Nothing leaves without their yes, and Claude never sends mail. mail only opens a new message in their own mail app.
- Never use the Gmail connector for a report, never draft it there, and never add the CV, the profile, a role, a company, a file name or the page link.
- A problem with the Claude app itself, such as a sign-in or a plan, belongs with Anthropic: say so in one line, and make the report all the same if they want it.
