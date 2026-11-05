# Voice: the humanize pass

Source: ported 2026-10-30 from github.com/blader/humanizer SKILL.md v3.1.0 (MIT License, Copyright (c) 2025 Siqi Chen) and github.com/conorbronsdon/avoid-ai-writing (MIT License, Copyright (c) 2026 Conor Bronsdon). Rules and word lists only.

This file holds the tells the style law in `03-writing-style.md` never names, and the pass that takes them out. `/apply` Step 3 runs it in this order: panel, grafts, humanize, reviewer, so the release blocker reads final text.

## What it touches

- The quoted messages in `cover_letters/outreach_<company>.md` and the letter `cover_letters/cover_<company>_<role>.tex`.
- Sendable text goes in `>` lines. `--tells` and `--lint` read an outreach file by those lines alone. "No quoted lines, nothing read" and a message section counted as not read are never clean results.
- Form answers stay with the answer bank in `08-submit.md`. `--tells` leaves their sections out.
- **Never the CV.** A parser rewards its literal keywords.
- **No drafted words to a warm contact.** People in `network/` get no words from anything. A warm section left in an old outreach file is out of the pass too.

## Overrides

These win over the two sources.

1. **The style law wins.** No pass brings back a dash, a double hyphen or a semicolon. The candidate's 16 Sep design says a carve-out may follow if real messages break the style law. A sample alone never makes one, and any carve-out is the candidate's call on that day.
2. **Cadence only: no new opinion, no new fact, no number or name moved.** Word order and joins change. Every claim stays with its limits, such as up to, about, inside, pilots, closest, adjacent, production MVP, scoped, the team did it. If a label carries a limit, the limit moves into the sentence. A label that names what the posting asks is no claim of the candidate's. Cut it. It becomes a verb of the candidate's only when the text after it already says the candidate did that. Every number, name, date and company reads the same after the pass, or the edit is undone. The pass edits only a sentence that holds a tell, plus contractions under override 6. A sentence with no tell stays as it is. A message with no tell stays whole. A cut removes only the rejected half of a contrast, the run-up of an opener, a label or lead-in with its limit kept, or a sentence that restates the one before it. A cut never removes a clause that carries a claim, a limit, a date or the reader's problem.
3. **A hedge the candidate would not say does not come in through "sound human".** "Maybe" and "I think" sit in the candidate's notes to Claude and stay out of a message to a stranger.
4. **Canon guardrails stay release blockers.** A rewrite never loses a split that canon keeps, such as "made the call" and "the team shipped it". Truth-ledger wording stays as `01` holds it.
5. **The rest of `03` stands.** A stretch still names its gap once and turns it.
6. **Contractions match the fingerprint below.** Messages contract the forms the candidate contracts and keep open the forms the candidate keeps open. The candidate's rate is 77 of 89 on the forms the candidate contracts, and 79 of 117 across all forms, counting those the candidate keeps open. The pass stops at the candidate's rate. An application email and a letter under a salutation like "Dear Hiring Manager" stay open (I am, I have). Only a DM, a connection note and a follow-up contract. A contraction the draft already has in a DM is never opened.

## The pass

1. Save the text as it stands: `documents/applications/<folder>/prepass_<file name>`. The reviewer compares against it. Then run `python3 scripts/build_cv.py --tells <outreach file> <letter>`. Tells are advisory there and in `--lint`.
2. Read the whole message once. Recast the sentence around its main point, so the tell goes with the sentence and no new one takes its place. Start on the fact. A rewording that only gets past the count ("The gap is that...") still carries the tell.
3. Compare before and after: the same numbers, names, dates and claims, and every limit on a claim (override 2). `python3 scripts/build_cv.py --same <prepass file> <file>` prints the names and numbers lost or gained. It also prints a lost limit word of override 2, all but "the team did it". It cannot see any other lost limit or a number moved between two claims, so the hand read stays. Check every word you cut against the saved posting, and a word the posting uses goes back, unless the candidate has no receipt for it (override 2). Bring the NEEDS YOUR EYES list in line with any wording it names, and recount the connection note.
4. Run `--lint` and `--tells` again, and recompile an edited letter (1 page, `06`). A tell that stays is one "When a tell stays" keeps.

- **Joins.** A join adds no link. Use "so" only where the sentence already gave the cause. Otherwise use "and", or two sentences.
- **Endings.** Availability, a date or a location stays beside the ask. Only a restating closer is cut.

## Structural patterns

The script counts the first five and prints triads apart, to read.

**Not X but Y, with "X rather than Y" first.** The negative half names something no one claimed, so the positive half sounds larger. State the point directly.

- "What drew me is the timing rather than the title." becomes "What drew me is the timing."

**One-line closers.** A sentence that restates what the one before it showed: "That is the work I want to own." Cut it. A short line stays when it carries a new fact or the ask.

**Staged openers.** "Here's the thing", "To be clear", "Honestly?", "Look,", "I want to be upfront", "so here is what I would bring", "this is what I". Remove the run-up and start on the first receipt.

**Colon-label openers.** A sentence that opens on a label: "The closest receipt: at Acme I scoped...". Start on the fact and keep the label's limit: "The closest I have is Acme, where I scoped...". A label that names what the posting asks is no claim of the candidate's. Cut it (override 2). A label with no receipt in its own sentence is cut and never turned into a claim. A letter's bullet with a bold label is no tell (`06`, `03`). A full clause before the colon ("Growth has two sides:") also counts, and it is read by hand. A lead-in before a list is deleted and its list starts on the fact, and a limit it carries moves into the sentence. It is never reworded into another run-up.

**Tier 1 words.** The list below.

**Triads.** Keep three when the meaning has three: a team, client or market list is a fact, and no named item ever leaves. Merge only when no noun is a posting keyword or a separate claim. When in doubt, keep three.

By hand, since no count sees them: a contrast split across two sentences, three parallel examples in a row, every paragraph the same length, the same closer after each paragraph, uniform sentence length, and every sentence landing hard.

## Tier 1 words

From avoid-ai-writing's table, without what BANNED in `scripts/build_cv.py` holds. They are counted and not banned.

Frequency markers: delve, tapestry, landscape, realm, paradigm, embark, beacon, testament to, robust, comprehensive, pivotal, underscore, meticulous, seamless, game-changer, hits different, watershed moment, the future looks bright, only time will tell, nestled, vibrant, thriving, showcase, deep dive, dive into, unpack, bustling, intricate, complexities, ever-evolving, enduring, daunting, holistic, actionable, impactful, learnings, thought leader, best practices, at its core, interplay, keen, genuine, symphony, embrace, load-bearing assumption.

Clarity edits: in order to, due to the fact that, serves as, boasts, commence, ascertain, endeavor.

By hand, since their sense decides: "features" and "presents" as inflated verbs, and "crucial", "enhance", "highlight" as a verb, "key" and "valuable" in messages.

## When a tell stays

- A quotation, which the script leaves alone. A name or a job title, which it cannot always see ("Keen Labs hired me.", "I served as Product Owner."), so the reader keeps them.
- A line canon holds in that form. A contrast canon holds word for word stays, when the rejected half was the candidate's own call.
- A posting's literal keyword, counted or read by hand.
- An answer field the reader asked for: the script skips "Current salary:", "Expected salary:", "Notice period:" and "Location:". Form answers stay too.
- When the negative half corrects a belief the reader really holds, or is a fact the reader needs and cannot infer, such as a design call.
- A contrast whose rejected half names the reader's real problem: "one governed path to models and agents rather than one per team".
- When taking it out would move a fact.
- A salutation and a sign-off are never tells.

## The candidate's fingerprint

Not read yet. Once `profile/own_words.md` holds ten or more excerpts in the candidate's own typed or spoken words, count how often they contract (don't, I'm, it's) against how often the built messages do, and write the two numbers here with the date. Contractions are the one measure typing to a tool does not distort. No rule comes from a thin count.

## Where the candidate's real words are

A Sent folder is not read for the candidate's voice when an AI assistant wrote much of it. Ask once.

- **Typed:** the candidate's messages to Claude in this repo's sessions.
- **Spoken:** what the candidate says in interview records, never the interviewer's words.
- **Excerpts** of both, each with its source and date, are in `profile/own_words.md`, and reviewer check 5 reads them.
