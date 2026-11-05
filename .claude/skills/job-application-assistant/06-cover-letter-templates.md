---
framework_version: 1.0.0
---

# Cover Letter Templates and Tailoring Guide

## Template: Custom cover.cls (XeLaTeX)

Cover letters use a custom LaTeX document class (`cover.cls`) with Lato/Raleway fonts.

**Output file:** `cover_letters/cover_<company>_<role>.tex`
**Compile with:** XeLaTeX (cover.cls requires fontspec)
**Font directory:** `cover_letters/OpenFonts/fonts/`

### Compile command

```bash
cd cover_letters && xelatex -interaction=nonstopmode cover_<company>_<role>.tex
```

Expected output: `Output written on cover_<company>_<role>.pdf (1 page, ...)`. Any page count other than 1 is a failure that must be fixed before presenting to the user.

## Compile-and-Inspect Loop (MANDATORY)

After writing the cover letter and before presenting to the user, always compile and visually inspect the PDF. Iterate until the layout is clean:

1. Run `xelatex -interaction=nonstopmode cover_<company>_<role>.tex`
2. Confirm page count is exactly 1 and compile succeeded
3. Read the PDF via the Read tool and visually check: signature fits at the bottom, no text cut off, bullet font matches body

### Known template pitfall: itemize inside `\lettercontent{}`

The `\lettercontent{}` macro appends `\\` to its argument. This breaks when the argument ends in `\end{itemize}` because `\\` has no line to break after the environment closes, producing `! LaTeX Error: There's no line here to end.` and no PDF output.

**Wrong (breaks compile):**
```latex
\lettercontent{Here is how my experience maps:
\begin{itemize}
    \item ...
\end{itemize}}
```

**Correct — close `\lettercontent{}` before the list and wrap the list in the matching Raleway-Medium font so typography stays consistent:**
```latex
\lettercontent{Here is how my experience maps:}

{\raggedright\fontspec[Path = OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont
\begin{itemize}
    \item ...
\end{itemize}\par}
\vspace{6pt}

\lettercontent{[next paragraph]}
```

The font wrapper is mandatory — if you just move `\begin{itemize}` outside `\lettercontent{}` without the `\fontspec` block, bullets render in the default body font (Lato) and visually mismatch the rest of the letter.

## Document Structure

```latex
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Cover Letter - [Company], [Role]
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\documentclass[]{cover}
\usepackage{fancyhdr}

\pagestyle{fancy}
\fancyhf{}

\rfoot{Page \thepage \hspace{0pt}}
\thispagestyle{empty}
\renewcommand{\headrulewidth}{0pt}
\begin{document}

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%     TITLE NAME
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Phone and location follow the role's geo preset in 01-candidate-profile.md.
% Shown: the first preset of config/me.toml [cv.presets]. Another preset swaps the place and the phone.
\namesection{}{\Huge{Your Name}}{  \href{mailto:the email in config/me.toml}{the email in config/me.toml} | +00 000 000 000 | \urlstyle{same}\href{https://example.com}{your website} | \href{https://linkedin.com/in/your-name}{linkedin.com/in/your-name}
}

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%     MAIN COVER LETTER CONTENT
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\currentdate{\today}
\lettercontent{Dear [Name/Team],}

\lettercontent{[Opening paragraph - role, connection to background, 2-3 sentences]}

\lettercontent{[Body paragraph - most relevant experience, then bullet list]

\begin{itemize}
    \item [Concrete achievement/skill 1]
    \item [Concrete achievement/skill 2]
    \item [Concrete achievement/skill 3]
\end{itemize}

[Connection to company - why this role, why this company specifically]}

\lettercontent{[Personal fit paragraph - behavioral strengths, team contribution, 2-3 sentences]}

\lettercontent{I look forward to hearing from you.}

\begin{flushright}
% No trailing \\ inside \closing{} - cover.cls appends its own \\, and a
% doubled break triggers "! LaTeX Error: There's no line here to end."
\closing{Kind regards,}

\signature{Your Name}
\end{flushright}
\end{document}
```

## Key Commands Reference

| Command | Purpose |
|---------|---------|
| `\namesection{}{Name}{contact info}` | Header with name and contact |
| `\currentdate{date}` | Date field (use `\today` or explicit date) |
| `\lettercontent{text}` | Body paragraph (adds spacing after) |
| `\closing{text}` | Closing line |
| `\signature{name}` | Printed name below signature |

## Tailoring Guidelines

### Salutation
- A person the posting or research names: "Dear [First Last],"
- Otherwise: "Dear Hiring Manager,"

### The gap
- A stretch letter names the gap plainly, once, and converts it in the same breath (`03`, Protocol PEDIGREE GAP). Form answers carry no gap sentence (`08`).

### Length - Hard 1-Page Limit
- Target: 1 page including signature block
- Maximum: **never exceed 1 page**
- **Word budget: 250 to 300 words** of body text, the target for every letter. The block table below is the ceiling where a letter still fits one page, never a target.
- **Always count**: opening paragraph + bullet list paragraph + closing paragraph = 3 blocks. Add a 4th only if the others are short.
- When adding company-specific content, trim other content to compensate rather than adding net length

### Count before you compile (added 2026-09-12)

The 250-300 word budget is real and easy to blow past when applying reviewer feedback, because every good suggestion adds length. Count first:

```bash
grep -oE '\\lettercontent\{[^}]*' <file>.tex | wc -w   # rough body count, excludes bullets
pdftotext <file>.pdf - | awk -v RS='\f' 'NR==1' | tail -n +5 | wc -w   # true rendered body count
```

Hard-won calibration from the six-role session of 2026-09-12: **four blocks plus a four-bullet list overflows.** A letter that renders at 400+ body words will spill the signature block to page 2 even though the visible text ends mid-page 1, because `\closing` and `\signature` need roughly four lines of headroom. Symptoms and the fix:

- **Only your name and "Page 2" appear on page 2.** You are 2 to 4 lines over. Nibbling 5 words at a time wastes compile cycles.
- **The reliable fix is structural, not lexical:** merge two bullets into one (removes the bullet's own vertical padding), or merge the final two `\lettercontent{}` paragraphs into one (removes an inter-paragraph gap). Each move buys about 2 lines. Trimming individual words rarely does.
- When reviewer feedback adds a company paragraph AND a forward-looking close AND a gap paragraph, drop to **three bullets**, not four.

### Block budget, recalibrated on the four-role batch of 2026-09-13

Rendered **total** body words (`pdftotext file.pdf - | tail -n +5 | wc -w`, all pages, not just page 1) against structure:

| Structure | Ceiling that fits 1 page |
|---|---|
| 2 blocks + 3 bullets | ~470 |
| 2 blocks + 4 bullets | ~420 |
| 3 blocks + 3 bullets | ~440 |

**Measure total body words, not page-1 words.** Page-1 count is misleading: removing a bullet lets *more* text flow onto page 1, so the page-1 number can rise while the document gets shorter. All four letters in that batch first drafted at 530 to 635 and needed 15 to 25 percent cut.

**Merging two bullets is the single reliable fix** and buys about 2 lines every time. Word-nibbling repeatedly failed: on one letter, five separate passes cutting 5 to 15 words each moved nothing, and one bullet merge fixed it immediately. When only the name or `Kind regards` appears on page 2, go straight to a merge.


### When it spills
- Merge two bullets first (above). Then cut sentences that restate what a bullet already said, then a bullet that misses the posting's keywords, and a bullet that hits them only as a last resort.
- Never reduce geometry or line spacing to make it fit.

### Line Spacing
- Use `\vspace{.5cm}` between major sections for readability (only if space permits)

### Bullet Lists
- Place `\begin{itemize}...\end{itemize}` **outside** a `\lettercontent{}` block (see "Known template pitfall" above), wrapped in the matching Raleway-Medium `\fontspec` so the bullet font matches the body
- 3-5 bullets is ideal
- Start each bullet with bold label or action verb
- Use `\textbf{Label:}` for category-style bullets

### LaTeX Special Characters
- Underscore: `\_`
- Ampersand: `\&`

## Checklist Before Finalizing
- [ ] No em-dashes (use commas or periods instead)
- [ ] No cliches or empty filler
- [ ] Every claim backed by specific example
- [ ] Every body paragraph carries an owning verb (built, ran, turned, led, shipped, owned). The old engine flagged any paragraph without one. (from job-search-os v1.3, its resume engine line 679, ported 2026-10-29)
- [ ] Forward-looking framing: focuses on tasks you'll solve, not just past duties
- [ ] The connection to the company references this specific company's mission/values
- [ ] Company name and role are correct throughout
- [ ] Date is current
- [ ] Fits on one page
- [ ] Salutation is appropriate (named person if possible)
- [ ] Headline is engaging and specific, not generic

## Submission Guidelines (Best Practice)
- Submit only the documents the employer requests
- Export as PDF to preserve formatting
- Name files clearly: "[Your Name] CV" and "[Your Name] Cover Letter"
- Follow all employer instructions regarding anonymity or specific materials
