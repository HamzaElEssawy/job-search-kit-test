# Job Evaluation Framework

The fit table in `/apply` Step 1 uses this file. It labels a role. It never stops one the candidate passed: the candidate builds everything they paste, except a required language they do not speak or a values ruling that says ask or skip.

## Gates

1. **Values.** The rulings are switches in `[values]` of `config/controls.toml`, asked once in /setup and changed on the Settings tab of the control page. Read them with `python3 scripts/controls.py show values`.
   - `ask`: the role waits for the candidate's yes or no before a build.
   - `flag`: the role is built, with the flag stated in the honest read and the tracker row.
   - `build`: built with no flag.
   - `skip`: logged SCOUTED with the reason and not built.
2. **Language.** A posting that requires a language the candidate does not speak (`01`, Languages) is logged SCOUTED with the language named. A preferred language is no gate.
3. **Geography and work authorization: none.** Sponsorship never lowers a verdict and is never flagged.
4. **Companies never wanted.** None yet. /setup writes each company the candidate never wants here. A role at one is logged SCOUTED with the reason and not built, and the company leaves the board lists in `config/boards/`.

## Lanes

/setup writes two to four lanes from the candidate's answers: the kinds of role wanted, in priority order.

- **Lane 1:** TBD - ask. The focus.
- **Lane 2:** TBD - ask.
- **Lane 3:** TBD - ask.

Always name the lane. A connection is never a precondition, and no role is parked for lacking one.

**Target sectors:** TBD - ask.

## Scores

Score four dimensions from 0 to 100, then weight them.

| Dimension | Weight | Strong | Moderate | Weak |
|---|---|---|---|---|
| Technical skills | 30% | TBD from `01` | TBD | TBD |
| Experience | 25% | TBD from `01` | TBD | TBD |
| Culture | 15% | TBD - ask | Mixed signals | TBD - ask |
| Career alignment | 30% | Moves toward the Lane 1 seat | Good role, partly aligned | A dead end or a step backwards |

Location always passes. Its note only picks the preset.

**Bands:** 75 and up strong, 60 to 74 good, 45 to 59 moderate, 30 to 44 weak, under 30 poor. The band is a label, never advice to skip.

**Pay:** flag a role that looks likely to pay clearly below the floor in `01` (Compensation), and any unpaid or equity-only role.

## Verdict

One vocabulary, the one the tracker holds: **clean**, **honest stretch**, **stretch**, **pass**. A stretch or a pass is still built when the candidate passed the role, with the gap named plainly in the fit table, the honest read and the tracker row. Form answers carry no gap sentence.

## Presets

The preset follows the role's geography. The table is in `01` (Contact and geo presets) and, as data, in `config/me.toml` [cv.presets].

## Output

```
| Role | Lane | Score | Verdict | Gap | Flag | Preset |
```

One table for the batch, then a line per role only where something needs saying: an earlier application at the company, a values flag, a required language, a stretch named plainly.
