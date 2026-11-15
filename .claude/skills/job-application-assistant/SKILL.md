---
name: job-application-assistant
description: >
  Index of the candidate's job application files: the profile, the writing rules, how a role is judged, CV and
  letter templates, interview prep and Chrome submit. Use when judging a job posting, building a CV, letter or
  outreach message, filling an application form, or preparing for an interview.
allowed-tools: Read, Glob, Grep, WebFetch, WebSearch, Edit, Write
framework_version: 1.0.0
---

# Job Application Assistant

Applications run through `/apply` (`.claude/commands/apply.md`): judge, build, judge panel and review, log. Interview prep runs through `/interview` (`.claude/commands/interview.md`). Replies from the candidate's mailbox reach the tracker through `/replies` (`.claude/commands/replies.md`), read-only. This folder holds the files they read.

Any fact, story, rule, decision or piece of history starts from `profile/README.md`, which names the one home of each.

| File | Holds |
|------|-------|
| `01-candidate-profile.md` | Canon: profile, contact and geo presets, guardrails, truth ledger, named proof points. Read before writing anything |
| `02-behavioral-profile.md` | Inferred behavioral profile and the rooms the candidate thrives in |
| `03-writing-style.md` | The style law, message and form-answer rules |
| `04-job-evaluation.md` | Gates, lanes, scores, the verdict vocabulary, presets |
| `05-cv-templates.md` | moderncv layout, profile templates per lane, page-break fixes |
| `06-cover-letter-templates.md` | cover.cls layout and letter structure, word budget, compile fixes |
| `07-interview-prep.md` | Stories, tough questions, the two leadership stories, the rubric |
| `08-submit.md` | Submitting in Chrome: start line, stop rules, answer bank, recipes by ATS. Read only at the submit step |
| `09-voice.md` | The tells the style law never names, the humanize pass on messages and letters, the candidate's fingerprint as read so far. Never the CV |
