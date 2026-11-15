---
framework_version: 1.0.0
---

# CV Templates and Tailoring Guide

<!-- SETUP: Profile statements and section ordering are personalized by running /setup -->

## Template: LaTeX moderncv (Banking Style)

All CVs use the moderncv LaTeX package with the "banking" style and "blue" color scheme.

**Output file:** `cv/main_<company>.tex`
**Compile with:** **lualatex** on MiKTeX/TeX Live. pdflatex often fails on modern MiKTeX installs with `fontawesome5` font-expansion errors; lualatex handles the same sources cleanly.
**Master reference:** `cv/main_example.tex` (comprehensive CV with all competencies, experience, and achievements - use as source when building targeted CVs)

### Compile command

```bash
cd cv && lualatex -interaction=nonstopmode main_<company>.tex
```

Expected output: `Output written on main_<company>.pdf (2 pages, ...)`. Any page count other than 2 is a failure that must be fixed before presenting to the user.

## Document Structure

```latex
\documentclass[11pt,a4paper,sans]{moderncv}
\moderncvstyle{banking}
\moderncvcolor{blue}

% Force both first and last name AND section headings to render in moderncv
% blue (color1). Default banking on lualatex+MiKTeX leaves these black, which
% looks inconsistent with the rest of the blue accent scheme.
\renewcommand*{\firstnamestyle}[1]{{\fontsize{34}{36}\bfseries\upshape\color{color1}#1}}
\renewcommand*{\lastnamestyle}[1]{{\fontsize{34}{36}\bfseries\upshape\color{color1}#1}}
\renewcommand*{\sectionstyle}[1]{{\sectionfont\color{color1}#1}}

\usepackage[utf8]{inputenc}
\usepackage{hyperref}
\hypersetup{
    colorlinks=true,
    linkcolor=blue,
    filecolor=magenta,
    urlcolor=blue,
    pdftitle={Your Name CV},
    pdfpagemode=FullScreen,
}
\usepackage[scale=0.77]{geometry}
\usepackage{import}

% Personal data
\name{Your}{Name}
\address{City, Country}{}{}   % geo preset, see 01-candidate-profile.md
\phone[mobile]{+00 000 000 000}          % EU preset number
\email{you@example.com}
\homepage{example.com}
\extrainfo{\href{https://linkedin.com/in/your-name}{linkedin.com/in/your-name}}

\begin{document}
\makecvtitle

% 1. Profile statement (1-3 sentences, tailored per role)
% 2. Skills section
% 3. Education section
% 4. Professional Experience section
% 5. Selected Publications (if applicable)
% 6. Honors and Awards (if applicable)
% 7. References

\end{document}
```

### Color overrides

The three `\renewcommand*` lines in the preamble are required on lualatex+MiKTeX. Without them the firstname, lastname, and section headings render in black even though `\moderncvcolor{blue}` is set, which looks inconsistent with the rest of the blue accent scheme (links, bullet markers, contact icons). The override forces all three to use `color1` (moderncv's accent colour, which becomes blue under `\moderncvcolor{blue}`). Both names render bold; if you prefer the firstname in regular weight, change the firstnamestyle override from `\bfseries` to `\mdseries`. Don't drop the override - on most modern installs the defaults render visibly wrong.

### Spacing inside itemize lists (important)

**Do not place `\vspace{...}` between `\item` entries in an `itemize` list.** Even though the source looks symmetric, this pattern occasionally produces a noticeably oversized gap before a single item: the inter-item `\vspace` creates a paragraph break that interacts unpredictably with the list's internal `\itemsep`, so LaTeX renders one of the gaps wider than the rest. Remove the inter-item `\vspace` and let `itemize` use its native uniform spacing.

```latex
% WRONG - intermittently produces an oversized gap before one bullet
\begin{itemize}
\item \textbf{Foo}: ...
\vspace{1pt}
\item \textbf{Bar}: ...
\vspace{1pt}
\item \textbf{Baz}: ...
\end{itemize}

% RIGHT - uniform spacing using the list's native itemsep
\begin{itemize}
\item \textbf{Foo}: ...
\item \textbf{Bar}: ...
\item \textbf{Baz}: ...
\end{itemize}
```

Two related patterns are fine and should be kept:
- `\vspace{1pt}` immediately after `\section{...}` (between section heading and first item) - this is between the heading and the list, not between list items.
- `\vspace{3pt}` between top-level `\cventry` blocks in Professional Experience or Education - this gives breathing room between roles and renders consistently.

## Section-by-Section Tailoring

### Profile Statement / Elevator Pitch (Best Practice)

This is the most important section to customize. It appears right after `\makecvtitle`.

**Two to four sentences.** Who the candidate is for this role comes first, and the jobs are the evidence. Focus on what the employer gains.

**One profile statement per lane** (`04-job-evaluation.md`). /setup writes the first ones from canon, and each build tailors one to the posting with its literal keywords:

**For Lane 1:** TBD - ask.

**For Lane 2:** TBD - ask.

**For Lane 3:** TBD - ask.

Every claim in a statement is in `01`. Swap bracketed terms for the posting's literal keywords.

### CV conventions for the candidate

- **Header:** pick the preset from `config/me.toml` [cv.presets] (place and ONE phone). Always show the email, website and LinkedIn of `config/me.toml` as printed text, for the ATS.
- **Dates:** "Feb 2023 to Jul 2024" style in `\cventry`. Never `--`.
- **Experience order and mandatory entries:** as `01` says. The strings every PDF must hold are in `config/me.toml` [cv] required, and `scripts/build_cv.py` checks them.
- **Languages line:** as `01` lists them.

### Core Competencies / Skills Section (Best Practice)
Reorder and emphasize based on the role. Use bold category labels.

List **5-7 key competencies** in bullet format, tailored to the specific job. For each competency, briefly explain how it adds value to the position.

### Education
- Always include your highest degrees
- For senior roles, keep education brief (dates and titles only)
- Include thesis topics when relevant to the target role

### Professional Experience
- Rewrite bullet points to emphasize aspects most relevant to the target role
- Use 4-6 bullets for most recent role, 3-4 for previous, 2-3 for older
- **Emphasize measurable results** where possible: "Reduced processing time by X%", "Model adopted by the team"

### Handling Employment Gaps (Best Practice)
If there is a gap in your employment history:
- The gap should be explained matter-of-factly if needed
- Describe how professional development continued during the gap
- Frame as deliberate skill-building and career repositioning

### Publications
- Include Google Scholar link if applicable
- Select 3-4 most relevant publications (not always all of them)
- For non-academic roles, keep brief

### Honors and Awards
- Keep format brief, one line each

### References
- List 2-4 references with name, title, company, and contact
- End with: "More references are available upon request."
- **Do not attach reference letters** - employers typically contact references directly

## Compile-and-Inspect Loop (MANDATORY)

After writing the CV and before presenting to the user, always compile and visually inspect the PDF. Iterate until the layout is clean. Workflow:

1. Run `lualatex -interaction=nonstopmode main_<company>.tex`
2. Check the output page count: must be exactly 2
3. Read the PDF via the Read tool and visually inspect both pages
4. Check for **orphaned entries**: a `\cventry` title line must never sit alone at the bottom of page 1 with its bullets on page 2
5. Check that no section heading sits alone at the top of page 2 with only one or two lines below it

### Fixing common page-break problems

**Problem: entry title on page 1, bullets orphaned to page 2**
Add `\needspace{5\baselineskip}` immediately before the problematic `\cventry`:
```latex
\needspace{5\baselineskip}
\item{\cventry{YEAR--YEAR}{Role Title}{Organization}{Location}{}{...}}
```
Include `\usepackage{needspace}` in the preamble.

**Problem: one trailing section spills to page 3 (e.g., References alone on page 3)**
Add `\enlargethispage{2-3\baselineskip}` before a late section (e.g., before `\section{Honors and Awards}`) to stretch page 2 by a few lines. This is the standard LaTeX rescue for near-miss overflows.

**Problem: 3 pages with significant content on page 3**
Cut content — do not compress geometry or `\vspace`. See "Relevance-weighted cutting" below for the rule.

**Problem: content finishes early on page 2 (feels thin)**
Restore the highest-relevance item that was previously cut — a CV that ends mid-page 2 looks incomplete.

### Long text in a `\cventry` silently runs off the page (added 2026-09-12)

`\cventry{years}{title}{employer}{location}{grade}{description}`. Arguments 3 and 4 render on a
single right-aligned line and **do not wrap**. A long string placed there is truncated at the page
edge with no LaTeX warning and no error. The page count stays correct, so the compile-and-inspect
page-count check does not catch it.

This bit the stock "Certifications, programs, and languages" row, which had been carrying its content
in the employer slot. It rendered as `... the last certification. Language (n` and stopped.

```latex
% WRONG - the long string is in the employer slot and gets cut off at the page edge
\item{\cventry{}{Certifications and languages}{SAFe Agile, ITIL Foundation v4, ... English (fluent)}{}{}{}}

% RIGHT - put it in the description slot (argument 6), which wraps
\item{\cventry{}{Certifications and languages}{}{}{}{\vspace{1pt}
A certification, a program (2026). Language (native), Language (fluent).}}
```

**Detection:** page count alone will not find it. Either Read the PDF (the truncation is obvious
visually) or extract and diff:

```bash
pdftotext -layout main_<company>.pdf - | grep -A2 -i "certifications\|systems and tools"
```

If the last line ends mid-word, the text is in a non-wrapping slot.

### A `\cventry` bullet block does not split across pages

The nested `itemize` inside a `\cventry` description behaves as one unbreakable box. So an entry either fits whole on page 1 or leaves its title orphaned, and trimming a line or two rarely changes which. **The fix that works is reordering**: move a short entry (3 to 4 lines) to the page break, let the long entry sit fully on page 1, and put `\needspace{5\baselineskip}` before the short entry. Reordering two entries that have both ended is acceptable tailoring, since canon allows reorder, never amputation.

### Never overwrite an existing build slug (added 2026-09-25)

Before writing `cv/main_<slug>.tex` or `cover_letters/cover_<slug>_*.tex`, check the file does not already exist. A second role at the same company reuses the obvious slug. A batch generator once overwrote a sent CV this way, and with no git history it could not be recovered. If the slug exists, suffix it with the role (`main_acme_pm.tex`).

```bash
for s in <slug1> <slug2>; do ls cv/main_$s.tex cover_letters/cover_${s}_*.tex 2>/dev/null; done   # must print nothing
```

### Check the mandatory entries before you compile

Canon names the entries every CV must keep (`01`, Professional Experience) and the names it may never cut (`01`, Never amputate). Tailoring may reorder and re-lens them, never amputate. An entry that feels cuttable for one role is often the only one carrying the early dates that answer a seniority screen.

`build_cv.py` checks both in the PDF text layer on every build: the strings in `config/me.toml` [cv] required and the patterns in [cv] never_amputate. A build that lacks one is not clean.

When a posting screens on years (`8+ years`), the style law bans writing a count, so **the date range is the only instrument you have**. Cutting an early entry makes the CV read shorter than the candidate is. A start year ("delivering for enterprise clients since 2016") is a fact, not a year-count, and is allowed.

### Compile twice: the page-number footer needs two passes (added 2026-09-13)

moderncv's `n/m` footer resolves against a last-page reference, so a **single** `lualatex` run
produces a PDF with no footers at all. That looks identical to the overflow symptom described
below and will send you hunting a layout bug that does not exist. Always run the compile twice
before judging the footer:

```bash
cd cv && lualatex -interaction=nonstopmode main_<company>.tex && lualatex -interaction=nonstopmode main_<company>.tex
```

Check the footer with an anchored pattern, not a bare `[0-9]/[0-9]`: strings like "24/7 support" in
the body match the loose pattern and give a false pass.

```bash
pdftotext -layout -f 1 -l 1 main_<company>.pdf - | grep -cE '^[[:space:]]+1/[0-9][[:space:]]*$'   # expect 1
```

Also note: in zsh an unquoted `$FILES` variable does **not** word-split, so `grep -l "$p" $FILES`
silently scans nothing and every guardrail check reports clean. Use `set -- file1 file2 ...` and
`"$@"` when sweeping the built documents for banned phrasings.

### Missing footer with visible room on page 2: the lastpage label fell off the end (added 2026-09-25)

If the PDF reads clean, page 2 has visible space, and `grep lastpage main_<slug>.aux` finds nothing, the
end-of-document `lastpage` label was written after the final page shipped, so `n/m` never resolves. It is
not an overflow and cutting content will not fix it. Put the label inside the last entry's text instead:
`...English (fluent).\label{lastpage}}}`, delete the `.aux`, and compile twice (seen on a real CV).

### A missing page-number footer (after two passes) means the text block overflowed

moderncv prints `n/m` in the footer. If `pdftotext -layout -f 1 -l 1` shows no `1/2`, page 1 has been
pushed past its text block, usually by an `\enlargethispage` that was too aggressive or by a
`\needspace` forcing an entry to the next page and leaving the first one over-full. Check it as part
of the compile loop:

```bash
pdftotext -layout main_<company>.pdf - | grep -cE '[0-9]/[0-9]'   # expect 2 for a 2-page CV
```

Also note `\needspace` can over-correct: pushing a whole `\cventry` to page 2 can leave page 1
visibly short while page 2 runs to the very bottom. If page 1 ends with a large white gap, remove the
`\needspace` and re-check for orphans instead of assuming it helped.

## ATS Parseability

Most employers run CVs through an ATS before a human sees them, and the ATS reads the PDF's embedded **text layer**, not the rendered page. A CV can pass visual inspection and still extract as garbage. After the layout passes the compile-and-inspect loop, verify the text layer:

```bash
cd cv && pdftotext -layout main_<company>.pdf main_<company>.txt
```

`pdftotext` comes from [poppler](https://poppler.freedesktop.org/), not the TeX distribution - it is an **optional** dependency. If it is not installed, skip the mechanical check with a warning and rely on the visual PDF read for keyword coverage.

What to check in the extraction:

- **Contact details as literal text.** The stock template's fontawesome contact icons extract as glyph names (`MOBILE-ALT`, `Envelope`) - harmless noise, because the actual address and number are printed beside them. The failure mode is a contact detail carried *only* by an icon or a hyperlink (like the `LinkedIn` link text, whose URL is not in the text layer): invisible to an ATS. The email address must always appear as printed text.
- **No garbled output.** `(cid:NNN)` markers or replacement characters (U+FFFD, a question mark in a black diamond) mean a font is embedded without a Unicode mapping - an ATS sees the same garbage. This shows up with unusual fonts in custom templates, not with the stock moderncv setup under lualatex.
- **Reading order.** The stock banking style is single-column, so extraction order matches visual order. Custom templates with sidebars or multi-column layouts can interleave unrelated lines; if extraction order is scrambled, the user is trading ATS compatibility for looks and should be told.
- **Keyword coverage.** Match the posting's required/preferred terms against the extracted text, in the posting's language. Prefer the posting's exact term over a synonym when it is truthfully applicable - ATS matching is often literal. Never add a keyword the profile does not support.

## The Human Read After the ATS

Passing the parser only buys a human look. A strong recruiter or hiring manager then reads in two passes, and each pass has its own job.

**Pass 1, about 7 seconds (the screen).** Eye-tracking work (Ladders, 2018) puts the first look at roughly 7 seconds, in an F-shape down the left and across the top third. The reader takes in: name and headline, current title and company, the one before it, the dates beside them, and the education line. The question is only "is this the level and shape on the req?". So:
- The headline line under the name mirrors the posting's title in the posting's own words (`\begin{center}{\color{color1}\bfseries <Title> \textperiodcentered{} ...}\end{center}`). It is a positioning line, never a claim to have held that title.
- The first sentence of the profile names the job the role exists to do, in the JD's verbs. The scale proof (the largest team, the markets, the best-known client) sits in sentences two and three, never in a later paragraph.
- Brand names a recruiter recognises in one glance (a known company, a known client, a known program) belong on page 1.

**Pass 2, about 60 to 120 seconds (the shortlist read).** Only CVs that cleared pass 1. The reader goes down the first bullet of each role and looks for:
- **Numbers with a unit of scale:** people led, markets, sites per day, months to profit. A bullet without one reads as a duty, not a result.
- **Ownership verbs** (built, ran, shipped, led, owned) against participation verbs. One "helped with" undoes three good bullets.
- **Level fit:** title progression and scope against the band on the req. Too junior and too senior both get cut, which is why Lane 2 builds state the level choice once.
- **Red flags:** unexplained gaps, short tenures, overlapping dates, a jumbled date order, title inflation, buzzwords without evidence. Concurrent roles that are true get a clean date column, never a hidden one.

**Applied to the candidate's CVs.** The competencies block uses the JD's nouns as bold labels, because the pass-2 reader scans labels before sentences. Each label is followed by a receipt, never an adjective. At least four of those receipts carry a number with a unit of scale. When the posting screens on a credential the candidate holds, one of the four names it.

**Date order.** Order the experience by end date, the most recent first, so a pass-1 reader scanning the date column never sees it jump back and forth, which reads as careless or arranged. When a lens cuts lines to fit two pages, cut its own head text or optional lines first, never a (core) bullet from `01-candidate-profile.md`.

**Lens pitfall (2026-10-23):** deleting a whole bullet with an empty `@@replace` leaves a blank line inside the `\cventry` argument, which LaTeX reads as a paragraph break ("Paragraph ended before \cventry was complete", then "Lonely \item"). Replace the bullet with a line holding only `    %` instead.

## Page Budget - Hard 2-Page Limit

The CV **must** fit on exactly 2 pages when compiled. Use these content limits as a guide:

| Section | Max budget |
|---------|-----------|
| Profile statement | 3-4 lines |
| Skills | 5 items, each 1-2 lines |
| Most recent role | 4-5 bullets |
| Previous role | 2-3 bullets |
| Older roles | 2 bullets (1 line each) |
| Education | 2-3 entries |
| Publications | 2-3 entries |
| Awards | 3 entries, single line each |
| References | "Available upon request." (single line) |

**If in doubt, cut rather than squeeze.** Reducing `\vspace` or geometry scale to force-fit content makes the CV look cramped.

## Relevance-weighted cutting (the right way to shrink a CV)

**Cut by signal, not by section.** Static priority lists ("remove oldest education first, then shorten the earliest role...") are wrong when a relevant "lower-priority" item is competing with an irrelevant "higher-priority" item. An older-role bullet that speaks directly to the posting is worth more than a recent-role bullet that does not.

For every candidate line, score three things:

1. **Relevance to THIS posting** — does the line hit a named tool, keyword, or stated responsibility in the job ad?
2. **Uniqueness** — is it the only place this claim appears, or is it duplicated elsewhere in the CV?
3. **Narrative load** — does the cover letter depend on it? If cutting the line would force you to rewrite a cover-letter paragraph, it is load-bearing.

Cut the lowest-total-score line first, regardless of which section it sits in.

### Practical order of cuts (easiest → last resort)

1. **Redundancy.** If an achievement appears in both Core Competencies AND a role bullet, the Core Competencies version is usually the cleaner cut (the experience bullet is more concrete evidence).
2. **Profile-statement fluff.** A sentence that just restates what Publications or Skills will show. ("Peer-reviewed publications on X..." is already a Publications entry — profile can claim it once and stop.)
3. **Low-relevance experience bullets.** A bullet about work that does not touch posting keywords, wherever it sits. This cuts across sections before touching the structural list.
4. **Low-relevance supporting content.** An older-role bullet that does not speak to the target role. A certification that does not touch the posting's stack. A language entry that can be condensed to one line.
5. **Low-relevance publications.** Keep 1-2 publications that best match the posting. Cut the rest before touching experience bullets.
6. **Last-resort structural cuts.** Oldest education entry, tightening an older role to 2 bullets, collapsing Certifications into a single line. These only happen if the relevance-weighted cuts above have already been exhausted.

### Pitfalls to avoid

- Do not mechanically cut from the bottom of a static section list without checking relevance. "Cut the oldest role first" is wrong if that role is literally about the skill the posting asks for.
- Do not cut the one concrete example the cover letter leans on. Relevance is measured against the cover letter you wrote, not just the job posting — interviewers will have read both.
- Do not cut to fit if the fit is borderline (2.02 pages). Prefer `\enlargethispage{2-3\baselineskip}` on a late section for near-misses; reserve content cuts for genuine overflow (content on page 3 that is more than a single trailing section).

## Recommended Section Order

The section order varies by role type:

**For technical / data science / ML roles:**
1. Profile statement / elevator pitch
2. Core competencies / Skills
3. Professional Experience (reverse chronological)
4. Education (reverse chronological)
5. Languages
6. Publications & Awards
7. References

**For domain-specific / specialist roles:**
1. Profile statement / elevator pitch
2. Core competencies / Skills
3. Education (reverse chronological) - credentials are a key qualifier
4. Professional Experience (reverse chronological)
5. Publications & Awards
6. References
