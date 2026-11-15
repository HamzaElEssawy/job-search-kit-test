# Candidate Profile

<!-- Canon. Written by /setup on <YYYY-MM-DD> from <sources: the CV file, the documents folder, the interview>.
Changes only on the candidate's word, each with its date in brackets, for example (confirmed 2026-11-03).
"TBD - ask" means not on record: ask once, write the answer here, and never fill it with a guess. -->

**Identity, one line:** TBD - ask. Who the candidate is, in one sentence a stranger remembers.

## Identity
- **Name:** TBD - ask
- **Where you live:** TBD - ask (city, country)
- **Email:** TBD - ask (the only address on any CV, letter or form)
- **Website:** TBD - ask, or none
- **LinkedIn:** TBD - ask
- **GitHub:** TBD - ask, or none
- **Phones:** TBD - ask (one for each CV header you use, where you live and remote)
- **Languages:** TBD - ask, each with a level: native, fluent, or A1 to C2 on the European scale
- **Nationality:** TBD - ask. Given only when a form asks directly.
- **Status:** TBD - ask (employed, studying, between roles, independent)
- **Limits on where you work:** TBD - ask (places, relocation, family, commute)
- **Availability:** TBD - ask (from when, notice period)

### Contact and geo presets (pick by the ROLE's geography)

The same table, as data, is `[cv.presets]` in `config/me.toml`. `scripts/build_cv.py --preset <NAME>` sets the CV header from it. Exactly one phone number per document.

| Preset | Header location | Phone |
|---|---|---|
| `HOME` (default) | TBD - ask | TBD - ask |
| `REMOTE` | TBD - ask | TBD - ask |

### Work authorization
- **Never a gate.** It never decides whether the candidate applies and never lowers a fit verdict.
- Where the candidate can work with no sponsorship: TBD - ask.
- Everywhere else: answer truthfully and briefly, only when a form asks directly.

## Education

| Degree | Period | Institution | Key Topics |
|--------|--------|-------------|------------|
| TBD - ask | TBD | TBD | TBD |

### Certifications and programs
- TBD - ask, or none

## Professional Experience

Default order: TBD - ask (most recent first unless the candidate says otherwise).
**Mandatory in every CV:** TBD - ask. These names go in `config/me.toml` [cv] required too, and bullets marked (core) are the floor. Tailoring may reorder and re-lens, never amputate them.

### <Title> - <Company> (<Mon YYYY> to <Mon YYYY or Present>)
<City>. One line on what the company is.
- (core) What the candidate did, the decision or diagnosis first, then the number that proves it.
- (optional, <lens>) A bullet that serves one kind of role.

(Repeat per role. Write only what the candidate gave or the CV holds.)

## Community and Independent Projects
- TBD - ask, or none

## Technical Skills
- TBD - ask. Group them: tools, methods, domains. Only what the candidate can discuss in an interview.

## Publications
None on record.

## Awards
None on record.

## References
None on record. Use "Available upon request."

---

## CANON GUARDRAILS (release blockers for every CV, letter, blurb and form answer)

### Blocked claims (never ship until the candidate confirms in writing)
- TBD. A claim goes here when a build or a reviewer finds one canon does not hold.

### Banned phrasings
- Hedge verbs: "helped with", "was involved in", "was part of", "assisted in"
- Hedge titles: "investor in training", "aspiring", "would-be", "trainee"
- Underselling: "for free", "unpaid", "just a", "only a", "merely", "on the side"
- The candidate's own, as they come up. Each also goes in `config/me.toml` [cv] banned, so the lint catches it.

### Number rules
- Every number on a page is one canon holds, with its scope. No rounding up.
- TBD. A rule goes here when a number was used wrongly once.

### Truth ledger (usable, but listed under NEEDS YOUR EYES before sending)
- TBD

### Named proof points
Names of clients, partners and programs: use a name only where it gives an edge for that role, and the anonymized form everywhere else.

| Name | Use it for | Otherwise write |
|---|---|---|
| TBD | TBD | TBD |

### Never amputate
- TBD. Each also goes in `config/me.toml` [cv] never_amputate, so the build checks it.

### Gaps, named and turned

What roles in the first lane ask that the record does not show yet, each with its turn: the closest real proof, and what would close it. From part 3 of `profile/cv_analysis.md` and the candidate's answers. A letter names a gap once and turns it with a story, never apologises, and never ends on it.

- TBD - ask

### Overlapping dates (be interview-ready)
- TBD, or none.

## Compensation
- **Last paid salary:** TBD - ask. Never on a CV, letter or form unless a form requires it.
- **Expected:** TBD - ask, set per role.
