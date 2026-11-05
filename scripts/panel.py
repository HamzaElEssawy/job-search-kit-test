#!/usr/bin/env python3
"""The judge panel's record: check the file the panel wrote, show its picks, and log its scores.

Usage
  python3 scripts/panel.py check <panel json> <check>   the file holds exactly what the panel sent
  python3 scripts/panel.py show <panel json>            per item: scores, the winner, grafts, canon flags
  python3 scripts/panel.py record <panel json>          panel.md beside each posting, and each row's panel_scores

The panel is the saved workflow .claude/workflows/judge-panel.js, run once per /apply batch at
apply.md Step 3, and once for his LinkedIn and site (kind presence). Three lenses (six-second read,
top 1% articulation, role fit) each write a version of every part of every draft: the CV headline,
profile, competencies and first bullets, the letter's opening and the form answers. Four lenses
(those three and ATS) score the build and the three versions blind, 1 to 10. The version with the
highest total wins each artifact, the build on a tie, and the lines a lens picked from a losing
version are offered as grafts. The reviewer (.claude/agents/reviewer.md) is the fifth lens, canon
truth, and clears what ships.

The workflow's last agent writes {"check", "payload"} to the file args.out names. check runs FNV-1a
over the payload as JSON, percent-encoded as JavaScript's encodeURIComponent does, so a single
changed character fails. record never writes the tracker: it prints the panel_scores value for the
row's update in apply.md Step 4.
"""

import json
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "documents" / "applications"
ARTIFACT = {"cv": "CV", "letter": "Letter", "answers": "Form answers", "linkedin": "LinkedIn", "site": "Site"}
ORDER = ["draft", "six", "top1", "fit"]
LENSES = ["ats", "six", "top1", "fit"]


class PanelError(Exception):
    pass


def fnv(payload):
    """The workflow's check(): FNV-1a 32 over encodeURIComponent(JSON.stringify(payload))."""
    s = quote(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), safe="!*'()")
    h = 0x811C9DC5
    for ch in s:
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def load(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise PanelError(f"{path} does not read as JSON: {e}")
    if not isinstance(d, dict) or "payload" not in d or "check" not in d:
        raise PanelError(f"{path} needs check and payload at its top")
    return d


def name(payload, src):
    return (payload.get("names") or {}).get(src, src)


def total(row):
    return f"{row['total']}/{row['of']}" if row.get("of") else "not scored"


def summary(payload, item):
    """One line for the tracker's panel_scores: per artifact, the build's total and what won."""
    bits = []
    for a, art in item["artifacts"].items():
        build, win = art["rows"].get("draft"), art["rows"][art["winner"]]
        if art["winner"] == "draft":
            bits.append(f"{ARTIFACT.get(a, a)}: the build won at {total(win)}")
        else:
            bits.append(f"{ARTIFACT.get(a, a)}: build {total(build) if build else 'not scored'}, "
                        f"won by {name(payload, art['winner'])} at {total(win)}")
    run = payload.get("date") or "undated"
    n = len(item.get("grafts", []))
    return f"{'. '.join(bits)}. Panel of {run}, {n} graft{'' if n == 1 else 's'} offered."


def table(payload, item):
    lenses = [l for l in LENSES if l in payload.get("lenses", LENSES)]
    out = []
    for a, art in item["artifacts"].items():
        srcs = [s for s in ORDER if s in art["rows"]]
        out.append(f"| {ARTIFACT.get(a, a)} | " + " | ".join(
            name(payload, s) + (" (won)" if s == art["winner"] else "") for s in srcs) + " |")
        out.append("|---|" + "---|" * len(srcs))
        for l in lenses:
            cells = [str(art["rows"][s]["by_lens"].get(l, "")) for s in srcs]
            if any(cells):
                out.append(f"| {name(payload, l)} | " + " | ".join(cells) + " |")
        out.append("| Total | " + " | ".join(total(art["rows"][s]) for s in srcs) + " |")
        out.append("")
    return out


def page(payload, item):
    """panel.md for one item: the scores, what won, the grafts and the canon flags."""
    head = f"# Judge panel: {item.get('company') or item['slug']}, {item.get('role') or ''}".rstrip(", ")
    lines = [head, "",
             f"Run {payload.get('date') or 'undated'} by `.claude/workflows/judge-panel.js`, recorded by "
             "`scripts/panel.py record`. Four lenses scored the build and one version written by each of "
             "the six-second, top 1% and role-fit judges, blind, 1 to 10. The highest total wins each "
             "artifact and the build wins a tie. The reviewer, canon truth, clears what ships.", ""]
    lines += table(payload, item)
    for a, art in item["artifacts"].items():
        lines.append(f"## {ARTIFACT.get(a, a)}: what won ({name(payload, art['winner'])})")
        lines.append("")
        changed = [p for p in art["parts"] if p["text"] != p["current"]]
        if not changed:
            lines += ["The build as it stood.", ""]
        for p in changed:
            lines += [f"**{p['part']} {p['key']}**" + (f" (story: {p['story']})" if p.get("story") else ""), "",
                      "```", p["text"], "```", ""]
    if item.get("grafts"):
        lines += ["## Grafts offered", ""]
        for g in item["grafts"]:
            who = ", ".join(name(payload, l) for l in g["lenses"])
            lines += [f"- **{g['part']} {g['key']}**, from {name(payload, g['from'])}, picked by {who}. {g['why']}",
                      "", "  ```", "  " + g["text"].replace("\n", "\n  "), "  ```", ""]
    if item.get("flags"):
        lines += ["## Canon flags the judges raised", ""]
        for f in item["flags"]:
            lines.append(f"- {name(payload, f['lens'])}, on {name(payload, f['source'])}: {f['flag']}")
        lines.append("")
    for l, terms in (item.get("terms") or {}).items():
        lines += [f"{name(payload, l)} listed: " + ", ".join(terms) + ".", ""]
    return "\n".join(lines).rstrip() + "\n"


def cmd_check(path, expected):
    d = load(path)
    got = fnv(d["payload"])
    if got == expected and d["check"] == expected:
        print("ok")
        return 0
    print(f"mismatch: the panel sent {expected}, the file says {d['check']}, its payload hashes to {got}")
    return 1


def cmd_show(path):
    d = load(path)
    p = d["payload"]
    for item in p.get("items", []):
        print(f"== {item['slug']}: {summary(p, item)}")
        print("\n".join(table(p, item)))
        for a, art in item["artifacts"].items():
            for part in art["parts"]:
                if part["text"] != part["current"]:
                    print(f"[{a} won by {name(p, art['winner'])}] {part['part']} {part['key']}\n  now:  {part['current']}\n  wins: {part['text']}")
        for g in item.get("grafts", []):
            print(f"[graft from {name(p, g['from'])}] {g['part']} {g['key']}: {g['text']}")
        for f in item.get("flags", []):
            print(f"[canon flag, {name(p, f['lens'])} on {name(p, f['source'])}] {f['flag']}")
        print()
    return 0


def cmd_record(path):
    d = load(path)
    if fnv(d["payload"]) != d["check"]:
        raise PanelError(f"{path} does not hold what the panel sent. Run check, then the panel's record step again.")
    p = d["payload"]
    for item in p.get("items", []):
        if item.get("folder"):
            folder = APPS / item["folder"]
            if not folder.is_dir():
                raise PanelError(f"{folder} is not a folder. The batch names the application folder of each build.")
            (folder / "panel.md").write_text(page(p, item), encoding="utf-8")
            print(f"{item['slug']}: wrote {(folder / 'panel.md').relative_to(ROOT)}")
        print(f"{item['slug']}: panel_scores={summary(p, item)}")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        if len(argv) == 3 and argv[0] == "check":
            return cmd_check(argv[1], argv[2])
        if len(argv) == 2 and argv[0] == "show":
            return cmd_show(argv[1])
        if len(argv) == 2 and argv[0] == "record":
            return cmd_record(argv[1])
    except PanelError as e:
        print(e, file=sys.stderr)
        return 1
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
