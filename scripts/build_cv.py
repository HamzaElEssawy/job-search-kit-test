#!/usr/bin/env python3
"""Fast CV build: reuse a shipped CV as the base and swap only the lens.

The experience block of a shipped CV is canon-checked already. A new role mostly
needs a new header preset, profile statement and competencies, plus a few bullet
swaps. This script does that, compiles, and runs the mechanical checks, so a
build is one lens file and one command instead of a from-scratch draft.

Usage
  python3 scripts/build_cv.py <slug> --base <base_slug> --preset EG --lens cv/lenses/<slug>.lens [--force]
  python3 scripts/build_cv.py <slug> --recompile             # recompile cv/main_<slug>.tex after hand edits
  python3 scripts/build_cv.py --lint <file> [<file> ...]     # style-law lint only (.tex or .md)
  python3 scripts/build_cv.py --tells <file> [<file> ...]    # per-file tell counts of 09-voice.md, outreach and letters only
  python3 scripts/build_cv.py --same <prepass> <file>        # names, numbers and limit words the humanize pass lost or gained (advisory, exit 0)
  python3 scripts/build_cv.py --terms <posting> <pdf>        # the ATS term report: a number from 0 to 100, each part, the required terms missing (advisory, exit 0)

A build refuses a slug whose cv/main_<slug>.tex or .pdf already exists (sent CVs
stay as sent). --force overwrites. --recompile is exempt, it only recompiles.
A build that is not clean marks its .tex, and a marked slug is rebuilt without
--force: fix the lens and rerun the same command. A clean build or recompile
removes the mark.
Exit status is 0 only when the CV is clean: the page count in build.cv_pages of
config/controls.toml, no LaTeX error, no lint or PDF problem. --lint exits 1 when any file has a problem.
Tells are advisory. --lint prints them beside its verdict and --tells prints them alone, and neither
counts them in its exit status. A tell is a matter of voice, and an old sent outreach file or letter
takes no part in the build a problem would block. A CV, a warm contact's file, a warm contact's section
and a form answer's section are never counted. An outreach file is read by its quoted lines only, so
--tells says so when a file has none or a message section holds body text outside them, and that is never a clean result.
--terms is advisory too. It simulates no real ATS, so it is never a gate, never a build result and never a claim on a form.
A required term absent from the PDF is a miss only when its exact words are on a line of canon's record, and that line may describe
someone else, so the reader reads whose fact it is. A term whose exact words it finds in neither is unverified and printed apart, for a
check by hand, since it may be there in other words and a real gap stays a gap. A lone common word never counts and prints on its own line.
It prints how many terms on a line of canon's record are in the PDF, then a score on five parts. Only the term parts read canon. Title, sections and
dates do not, and sections and dates mostly reflect the CV template. A term in the PDF that canon does not hold adds nothing and
prints on its own line. When a posting has no required section it reads the preferred one and says so. With no heading at all it reads the whole posting and warns. A sentence on visas or the right to work gives no term. No term read, no report. No term counted, no number. No build, lint or recompile calls it, and it writes nothing.

Lens file sections (plain text, LaTeX as-is):
  @@comment        lines for the %% header comment (no %% needed)
  @@head           everything between \\makecvtitle and \\section{Professional Experience}
  @@replace        exact old text, a line holding only =>, the new text. Repeat the section per swap.
A replace whose old text is missing from the base is a hard error.
"""
import re, shutil, subprocess, sys, argparse, pathlib, tomllib

from controls import get as control  # config/controls.toml holds every switch

ROOT = pathlib.Path(__file__).resolve().parent.parent
CV_PAGES = control("build.cv_pages", int)
# Who the CV is for comes from config/me.toml: the header presets, the companies of canon's
# entries, the owner's banned phrasings and guardrails, the strings every PDF must hold and the
# never-amputate names. The generic lists below stay here. A missing file reads as empty.
ME_FILE = ROOT / "config" / "me.toml"


def _me():
    try:
        return tomllib.loads(ME_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


ME = _me()
OWNER = ME.get("owner", {})
ME_CV = ME.get("cv", {})
PRESETS = {k: tuple(v) for k, v in ME_CV.get("presets", {}).items()}
# Banned phrasings. Sources are in .claude/skills/job-application-assistant/:
# 01 = 01-candidate-profile.md, 03 = 03-writing-style.md. 01 stays the source of truth.
# Matching: case-insensitive, a word boundary on the left of every entry that starts with a
# letter or digit, a right boundary only for RIGHT_BOUNDARY. CASE_SENSITIVE entries are whole-word.
# VARIANTS give the pattern for entries with stems or other spellings (leveraged, utilisation,
# cutting edge), and carve out plain words that only start like an entry (freelancers, sidelines).
# The owner's entries come from config/me.toml: [cv] banned first, then the generic hedges,
# then [cv] guardrails, then the generic AI tells.
BANNED = [
    *ME_CV.get("banned", []),
    # 03 owning verbs and hedge titles
    "helped with", "was involved in", "was part of", "assisted in",
    "investor in training", "aspiring", "would-be", "trainee",
    "for free", "unpaid", "just a", "only a", "merely", "on the side",
    *ME_CV.get("guardrails", []),
    # 03:14 AI-sounding tells
    "leverage", "utilize", "spearheaded", "synergy", "passionate", "results-driven",
    "proven track record", "seasoned", "world-class", "cutting-edge",
]
RIGHT_BOUNDARY = {"just a", "only a"}
CASE_SENSITIVE = set(ME_CV.get("case_sensitive", []))
VARIANTS = {
    "leverage": r"leverag",
    "utilize": r"utili[sz]",                        # utilise, utilisation too
    "synergy": r"synerg",                           # synergies, synergistic
    "cutting-edge": r"cutting[\s-]+edge",
    "world-class": r"world[\s-]+class",
    "results-driven": r"results[\s-]+driven",
    "for free": r"for\s+free(?!lanc|dom)",          # not freelancers, freedom
    "on the side": r"on\s+the\s+side(?!line|bar|walk|step)",  # not sidelines
    **ME_CV.get("variants", {}),
}
# A word banned only next to a company ([[cv.paired]] in config/me.toml). A trigger word belongs to
# the company named nearest to it in its sentence, or, when the sentence names none, to the \cventry
# it sits in. So the rule runs on every line of a CV, cover letter or outreach file.
PAIRED = [(r["why"], r["company"], r["pattern"]) for r in ME_CV.get("paired", [])]
_COMPANIES = ME_CV.get("companies", [])
COMPANY = re.compile(r"\b(?:" + "|".join(re.escape(c) for c in _COMPANIES) + r")\b", re.I) if _COMPANIES else re.compile(r"(?!)")
CVENTRY = re.compile(r"\\cventry\{[^}]*\}\{[^}]*\}\{([^}]*)\}")
NOT_CLEAN_MARK = "%% build_cv: the last build was NOT CLEAN"
# Strings every PDF text layer must hold: the email and canon's mandatory entries ([cv] required).
REQUIRED = list(ME_CV.get("required", []))
# 01 Never amputate ([cv] never_amputate): names a CV may never cut, each with its pattern.
NEVER_AMPUTATE = [(label, re.compile(rx)) for label, rx in ME_CV.get("never_amputate", [])]


def _ban_re(b):
    body = VARIANTS.get(b) or r"\s+".join(re.escape(w) for w in b.split())
    left = r"\b" if re.match(r"\w", b) else ""
    right = r"\b" if b in RIGHT_BOUNDARY or b in CASE_SENSITIVE else ""
    return re.compile(left + body + right, 0 if b in CASE_SENSITIVE else re.I)


BANNED_RES = [(b, _ban_re(b)) for b in BANNED]
PAIRED_RES = [(why, company, re.compile(rx, re.I)) for why, company, rx in PAIRED]

# Tells of the humanize pass, .claude/skills/job-application-assistant/09-voice.md says what each is.
# Tier 1 of avoid-ai-writing (MIT) without what BANNED holds already. TIER1_FORMS give the inflected
# forms and carve out a sense that is no tell. These stay out of BANNED, so a CV lints as before.
TIER1 = [
    # 1A, frequency markers
    "delve", "tapestry", "landscape", "realm", "paradigm", "embark", "beacon", "testament to", "robust",
    "comprehensive", "pivotal", "underscore", "meticulous", "seamless", "game-changer", "hits different",
    "watershed moment", "the future looks bright", "only time will tell", "nestled", "vibrant", "thriving",
    "showcase", "deep dive", "dive into", "unpack", "bustling", "intricate", "complexities", "ever-evolving",
    "enduring", "daunting", "holistic", "actionable", "impactful", "learnings", "thought leader",
    "best practices", "at its core", "interplay", "keen", "genuine", "symphony", "embrace",
    "load-bearing assumption",
    # 1B, clarity edits
    "in order to", "due to the fact that", "serves as", "boasts", "commence", "ascertain", "endeavor",
]
TIER1_FORMS = {
    "delve": r"delv(?:e|es|ed|ing)",
    "tapestry": r"tapestr(?:y|ies)",
    "landscape": r"landscapes?",
    "realm": r"realms?",
    "paradigm": r"paradigms?",
    "embark": r"embark(?:s|ed|ing)?",
    "beacon": r"beacons?",
    "robust": r"robust(?:ly)?",
    "comprehensive": r"comprehensive(?:ly)?",
    "underscore": r"underscor(?:e|es|ed|ing)",
    "meticulous": r"meticulous(?:ly)?",
    "seamless": r"seamless(?:ly)?",
    "game-changer": r"game[\s-]chang(?:er|ers|ing)",
    "hits different": r"hits?\s+different(?:ly)?",
    "showcase": r"showcas(?:e|es|ed|ing)",
    "deep dive": r"deep[\s-]dives?",
    "dive into": r"div(?:e|es|ing)\s+into",
    "unpack": r"unpack(?:s|ed|ing)?",
    "intricate": r"intrica(?:te|tely|cy|cies)",
    "holistic": r"holistic(?:ally)?",
    "thought leader": r"thought\s+leader(?:s|ship)?",
    "best practices": r"best\s+practices?",
    "genuine": r"genuine(?:ly)?",
    "embrace": r"embrac(?:e|es|ed|ing)",
    "load-bearing assumption": r"load-bearing\s+(?:assumption|claim|invariant|premise|constraint|dependency|argument|abstraction)s?",
    "serves as": r"serv(?:e|es|ed|ing)\s+as",
    "boasts": r"boast(?:s|ed|ing)?",
    "commence": r"commenc(?:e|es|ed|ing)",
    "ascertain": r"ascertain(?:s|ed|ing)?",
    "endeavor": r"endeavou?r(?:s|ed|ing)?",
}
TIER1_RE = re.compile(r"\b(?:" + "|".join(TIER1_FORMS.get(w) or r"\s+".join(re.escape(p) for p in w.split()) for w in TIER1) + r")\b", re.I)
SENTENCE_START = r"(?:^|(?<=[.?!])(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bDr\.)(?<!\bProf\.)\s)"
AFTER_COMMA = r"(?<=,)\s"
NOT_A_REJECTION = r"(?:yet|far\s+from)\b"  # "not yet" and "not far from" reject nothing
# A greeting ending on a colon. With a comma in it, a clause follows the name, and that clause is read.
SALUTATION = r"(?i:dear|hi|hello|hey|greetings|good\s+(?:morning|afternoon|evening)|to\s+whom)\b[^,]*:\s*$"
# A signature line holds a value, or only its link, which the reader takes out first. "Email: I ran it." is a label.
SIGNATURE = r"(?:C[Cc]:|E-?mail:\s*(?:\S+@\S+|$)|Phone:\s*(?:[+(\d]|$)|LinkedIn:\s*(?:\S+\s*)?$)"
ANSWER_FIELD = r"(?:Current salary|Expected salary|Notice period|Location):"
# Structural tells from humanizer (MIT) sections 1, 2 and 4, as they show in built messages. Triads
# are their own kind and stay out of the total: a regex cannot tell a forced triad from a real list.
TELLS = [
    ("rather than", re.compile(r"\brather\s+than\b", re.I)),
    ("not X but Y", re.compile("|".join([
        r"\bnot\s+(?:just|only|merely|simply)\b",
        r",\s+not\s+(?!(?:just|only|merely|simply)\b|" + NOT_A_REJECTION + r")\w",           # the clipped tail: "a choice, not a step down", "repeatable, not lucky"
        r"(?:\b(?:is|was)\s+not|\b(?:is|was)n['’]t|['’]s\s+not)\s+(?!" + NOT_A_REJECTION + r")\w[^.?!,]{0,60}[,.]\s+(?:it|this|that|they)(?:['’]s|\s+is|\s+was|\s+are)\b",
        r"\bdoes(?:\s+not|n['’]t)\s+mean\b[^.?!]*[.?!]\s+it\s+means\b",  # split across two sentences
        r"\bnot\b(?!\s+" + NOT_A_REJECTION + r")[^.,:?!]{1,50}\bbut\b",
        r"\binstead\s+of\b|\bas\s+opposed\s+to\b",                  # the same swap in other words
        r",\s+no\s+\w+ing\b",
        r"\b(?:a|an)\b[^.?!,]{1,40}\bbefore\s+it\s+is\s+(?:a|an)\b",  # "a funding model before it is a governance model"
    ]), re.I)),
    ("one-line closer", re.compile(
        SENTENCE_START + r"(?:that|this)(?:['’]s|\s+is|\s+was)\s+(?:the|what|why|where|how|exactly)\b[^.?!,:]{0,50}[.!]?\s*$"   # a line ending in a colon leads into a list and closes nothing
        r"|\b(?:that distinction matters|read that again|let that sink in|that is the real win)\b", re.I)),
    ("staged opener", re.compile(
        r"\b(?:here(?:['’]s|\s+is)\s+(?:the\s+thing|what\s+i\b)|this(?:['’]s|\s+is)\s+what\s+i\b|let['’]s\s+(?:dive|explore|break|be\s+honest)|real\s+talk"
        r"|i\s+want\s+to\s+be\s+(?:clear|honest|upfront)|don['’]t\s+get\s+me\s+wrong|i(?:['’]m|\s+am)\s+not\s+saying"
        r"|the\s+(?:catch|kicker)\?|in\s+all\s+honesty|what\s+you\s+need\s+to\s+know|without\s+further\s+ado)"
        r"|(?:" + SENTENCE_START + "|" + AFTER_COMMA + r")(?:to\s+be\s+(?:clear|honest|upfront)|the\s+thing\s+is"
        r"|(?:(?:just\s+)?a\s+)?(?:quick\s+note|heads\s+up))\b"
        r"|" + SENTENCE_START + r"(?:honestly\?|look,)", re.I)),
    ("colon label", re.compile(   # case-sensitive: a sentence that opens on a label of up to five words, not a field he was asked
        SENTENCE_START + r"(?!(?:Subject|Re|Dear|To|Hi|Hello|Hey|Greetings|Good\s+(?:morning|afternoon|evening)|Attach)\b|" + ANSWER_FIELD + "|" + SIGNATURE + ")"
        r"[A-Z][\w'’&-]*(?: [\w'’&-]+){0,4}:(?=\s|$)"
        # or a clause of two words or more that ends its line on a colon and so leads into a list. A period inside a number or after a title ends no sentence.
        r"|" + SENTENCE_START + r"(?!(?:Subject|Re|To|Attach):|" + ANSWER_FIELD + "|" + SIGNATURE + "|" + SALUTATION + r")(?=\S+\s+\S)"
        r"(?:[^.?!]|[.?!](?!\s)|(?<=\bMr)\.|(?<=\bMs)\.|(?<=\bMrs)\.|(?<=\bDr)\.|(?<=\bProf)\.)*:\s*$")),
    ("triad", re.compile(r"\b[a-z][a-z-]+,\s+[a-z][a-z-]+,?\s+and\s+[a-z][a-z-]+\b")),
]
QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”|``.*?\'\'')  # a watched phrase inside a quotation is left alone
# Headings of an outreach file. The pass never touches words to a warm contact or a form answer (09),
# and a message section is one a reader expects --tells to have read.
WARM_HEADING = re.compile(r"\bwarm\b|\b(?:1st|2nd|first|second)[\s-]degree\b", re.I)
FORM_HEADING = re.compile(r"\bform\b|\bprompt\s+answers?\b|\badditional\s+information\b", re.I)
NOT_DRAFTED = re.compile(r"\W*(?:not\s+applicable|n/a|none|no\s+\w+\s+drafted|not\s+drafted|skip)\s*(?:[^\w\s].*)?$", re.I)  # the whole line, so "Skip the line ..." and "None of the ..." are body text
MESSAGE_HEADING = re.compile(r"\b(?:connection\s+(?:note|request)|linkedin\s+note|note\s+to|variant|message|dm|inmail|e-?mail|follow-?up|nudge|application\s+note)\b", re.I)
FIELD_OR_NOTE = re.compile(r"\*{0,2}\(|\*\*|(?:Subject|To|Cc|Attach)\b[^:]*:", re.I)  # **To:**, **Subject:** or a note to him, no body text
SPOKEN_UNIT = r"(?: +(?:thousand|million|billion|trillion|percent|days?|weeks?|months?|years?|hours?|minutes?)\b)?"
NUMBER_TOKEN = re.compile(r"(?<!\w)[$€£]?\d(?:[\d.,]*\d)?(?:%|\+|[a-z]{1,3}\b)?" + SPOKEN_UNIT +
                          r"|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty"
                          r"|first|second|third|fourth|fifth|once|twice|half|dozen)\b" + SPOKEN_UNIT, re.I)
NAME_TOKEN = re.compile(r"\b[\w&.-]*[A-Z][\w&.-]*")
LIMIT_WORDS = ("up to", "about", "inside", "pilots", "closest", "adjacent", "production MVP", "scoped")  # 09 override 2, the limits a word can show
# A letter's bullet with a bold label is no tell (06). Its words are still read, and the period keeps them a sentence of their own.
LETTER_BOLD_LABEL = re.compile(r"(\\item(?:\[[^\]]*\])?\s*\\textbf\{[^{}]*?)(?::\}|\}\s*:)")

# The term report (--terms). It follows Resume-Matcher (Apache-2.0, apps/backend/app/services/ats.py) on the weights, on the title part
# (100, 75 and up to 50 by where the title sits), on the sections part (contact and four sections), and on a part with nothing to count giving its weight to the rest.
# It differs on keyword (theirs comes from their own pipeline, this is the share of terms on a line of canon's record found in the PDF), on skills
# (theirs reads the posting's skill lists against the resume, this reads SKILL_TERMS on a line of canon's record) and on dates (theirs reads each entry's years field, this reads the whole PDF text).
# The date reader and the title's filler words first came from that file and are now written afresh, so no line of its code stays here. The date styles it tells apart are the same five.
# The rule is ResumeHQ's (MIT, its README): absence is unverified, not failed, and no real ATS is simulated.
# No model reads the terms: they come from the posting's headings by the lists below.
CANON = ROOT / ".claude/skills/job-application-assistant/01-candidate-profile.md"
TERM_WEIGHTS = {"keyword": 40, "skills": 20, "title": 15, "sections": 15, "dates": 10}
_HEAD_LEAD = r"(?:(?:key|minimum|basic|core|job|role|the|our|your|required|essential|relevant|education and|must[\s-]have)\s+)*"
_HEAD_TAIL = r"(?:\s+(?:and|&)\s+(?:skills|experience|qualifications?|requirements?|education|attributes|competenc\w+)|\s+required)*"
HEAD_REQUIRED = re.compile(
    _HEAD_LEAD + r"(?:requirements?|qualifications?|skills|experience|essentials?|must[\s-]haves?|profile|background)" + _HEAD_TAIL +
    r"|required|minimum|who you are|about you|you have|you(?: will|'ll)?(?: also)? (?:bring|need)|what you(?: will|'ll)? (?:bring|need)"
    r"|what (?:we're|we are|we) (?:looking for|screen for)|(?:who |what )?(?:we're |we are )?looking for|what it takes|ideal candidate|the ideal candidate")
HEAD_REQUIRED_MARKED = re.compile(  # a heading in the posting's own mark may say more than the plain form
    r"\b(?:requirements?|qualifications?|skills|competenc\w+|must[\s-]haves?|(?:you|must) bring|looking for|what we need|what (?:you|i) need|great if"
    r"|right job for you|makes you a fit|convinces us|about you|who you are|you have|experience (?:and|&|profile|required|asked)|(?:and|&) experience)\b")
HEAD_PREFERRED = re.compile(r"(?:preferred|desired|desirable|bonus|nice[\s-]to[\s-]haves?|good[\s-]to[\s-]haves?|a plus|plus|will be a plus|stand out|even better|what helps)(?:\s+[\w ]+)?")
HEAD_OTHER = re.compile(  # short plain lines that end a requirement section. A heading in the file's own mark ends one anyway.
    r"about\b.*|(?:key |primary |your |main )?responsibilit\w+|(?:the )?(?:role|opportunity|mission|position)|your mission|your impact|context|overview"
    r"|company|job description|what you(?: will|'ll)? (?:do|own|be doing|learn)|you will|what we offer|what's in it for you|why\b.*|our\b.*|how\b.*"
    r"|benefits|perks|offer|offices\b.*|compensation\b.*|salary\b.*|interested\??|process|values|other|essential job duties|job purpose|location")
HEAD_LEFT_OUT = re.compile(r"about\b(?! the (?:role|job)).*|company|benefits|perks|offer|what we offer|what's in it for you|why\b.*|our\b.*|how\b.*|offices\b.*|compensation\b.*|salary\b.*|interested\??|process|values|other|location")  # no requirement heading: the rest of the posting is read, not these
POSTING_FIELD = re.compile(r"(?:[-*]\s+)?(?:\*\*)?(?:title|company|location|posted|url|source|route|public (?:posting|link|listing|copy)|department|type)\b[^:]{0,20}:", re.I)
PREFER_LABEL = re.compile(r"(?:nice[\s-]to[\s-]haves?|nice|useful|preferred|bonus|plus|a plus|desirable)\b[^:]{0,20}:", re.I)  # the whole line, however many sentences follow the label
PREFER_WORD = re.compile(r"\ba plus\b|\bnice to have\b|\bpreferred\b|\bpreferably\b|\bideally\b|\bbonus\b|\badvantage(?:ous)?\b|^plus:", re.I)
ROLE_NOUN = re.compile(r"\b(?:manager|lead|leader|head|owner|director|officer|president|vp|consultant|strategist|advisor|analyst|engineer|fellow|fellowship|specialist|architect|builder|associate|co-founder)s?\b", re.I)
ROLE_START = re.compile(r"\b(?:senior|sr|junior|principal|staff|lead|head|chief|vice|director|global|group|associate|technical|digital|product|project|program|programme|ai)\b", re.I)
FOLD_WORD = {"management": "manager", "banking": "bank"}  # one term in two forms, so "product manager" meets "product management"
FOLD_SPELLING = (("isation", "ization"), ("ising", "izing"), ("ised", "ized"), ("behaviour", "behavior"), ("programme", "program"),
                 ("modelling", "modeling"), ("labelling", "labeling"), ("licence", "license"), ("analyse", "analyze"), ("analysing", "analyzing"), ("centre", "center"), ("catalogue", "catalog"))
# Words that end a term: function words, the filler of a requirement line and verbs that open one. A term is what stands between them.
TERM_STOP = frozenset("""
a an and are as at be been being but by can could do does e.g eg etc for from had has have how i.e ie if in into is it its may might more most must
no nor not of on or our out over per plus shall should so some such than that the their them then these they this those through to up us using very
via was we were what when where which while who whom why will with within without would you your yours
about across after all also along among any around based before behind between both each either every few many much other others own same several
ability able abilities adaptable agility ambiguity ambitious attention attitude attributes aware awareness background capable capability clarity clear comfort
comfortable communicator competence competencies competency competent complex complexity confident confidence creative curiosity curious demonstrable demonstrated
demonstrating depth detail details detail-oriented driven dynamic eager effective effectively enthusiasm enthusiastic environment environments excellent exceptional
excited expert expertise experience experienced experiences exposure extensive familiar familiarity fast fast-paced fit flair fluency fluent focus focused good great hands-on
high high-quality highly history ideal ideally impeccable independently insight interest interested knowledge knowledgeable large large-scale learner level levels
mindset minimum motivated motivation multiple must-have new nice opportunity organised organized outstanding passion passionate plus practical practitioner preferred
preferably prior proactive proficiency proficient proven qualified qualification qualifications record related relevant required requirement requirements resourceful
responsibility responsibilities robust role roles self-starter senior significant skill skilled skills solid sound strong stronger successful successfully talented team-player
thrive tools tool understand understanding used user-friendly variety various willing willingness work working world-class year years
adjacent achieve advise align aligned aligning analyse analyze apply articulate assess bring bringing build building built champion coach collaborate collaborating
communicate communicating conduct contribute coordinate create creating define defining deliver delivering develop developing enable ensure ensuring establish evaluate
execute executing facilitate foster gather guide handle help identify implement improve influence liaise maintain manage managing mentor monitor navigate navigating
oversee owned owning prioritize provide ship shipping spot take taking translate translating understanding using write writing
degree bachelor bachelor's bachelors master master's masters mba bsc msc phd equivalent diploma university
mandatory essential example examples ideally including include includes especially particularly primarily mainly least total age plus similar etc
whose yourself yourselves ourselves itself full-time part-time hybrid remote onsite on-site pm pms say says see get gets getting got make makes making made
keep keeps need needs want wants like likely know knows think thinks turn turns grow grows reach raise pull pulling doing works worked discuss predict combine combines show showing
meaningful modern early small big broad diverse close closely well fully daily quick minimal constructive dedicated everyday long-term short-term real true key main great deep
someone anyone person people candidate candidates applicant applicants company companies organisation organization organisations organizations business businesses
across today next first second third one two three four five six seven eight nine ten
""".split())
CANON_RECORD = re.compile(r"## (?:Education|Professional Experience|Community and Independent Projects|Technical Skills)\b")  # the sections that state his record. Identity, presets, permits and guardrails do not.
CANON_NEGATED = re.compile(r"\b(?:never|not|cannot|can't|don't|doesn't|isn't|blocked|banned|unreceipted|inferences?|stale|retired|none)\b|\bno\b[^.]*\bon record\b|\bno claim\b", re.I)
CANON_SOURCE = re.compile(r"\([^()]*\b(?:his words|confirmed|added|caught|" + (re.escape(OWNER["first_name"]) + "|" if OWNER.get("first_name") else "") + r"e\.g\.)[^()]*\)")  # a source note or an example in brackets, inside a line that holds a fact
CANON_NOTE = re.compile(r"\bCVs?\b|\bPDFs?\b|\bA build\b|Default order|Usable on profile|Named proof points|\b[Hh]is (?:own )?words\b|^Note:|^This clears\b")  # a sentence about files, builds, sources or the screens a fact clears, not about him
CANON_NOT_FOR_PAPER = re.compile(r"room only|interview fact|not for the page|never on paper", re.I)
CV_SECTIONS = {
    "experience": re.compile(r"(?:(?:professional|work|relevant)\s+)?experience|work history|employment(?:\s+history)?"),
    "education": re.compile(r"education(?:\s+.*)?|academic\s+.*"),
    "skills": re.compile(r"(?:(?:core|key|technical)\s+)?(?:skills|competencies|technologies)"),
    "summary": re.compile(r"(?:(?:professional|executive)\s+)?(?:summary|profile|objective)|about(?:\s+me)?"),
}
MONTH_WORDS = {"sept"} | {w for name in "january february march april may june july august september october november december".split() for w in (name, name[:3])}
FULL_YEAR = re.compile(r"(?<!\w)(?:19|20)\d\d(?!\w)")
SHORT_YEAR = re.compile(r"(?<!\w)([A-Za-z]+)\.?\s+'\d\d(?!\w)")  # Jan '21
TITLE_FILLER = frozenset("a an and at by for in of on or the to with & |".split())
WORK_RIGHT = re.compile(r"\bvisas?\b|\bsponsorship\b|\bwork(?:ing)? (?:permits?|authori[sz]ations?|rights?)\b|\bright to work\b|\b(?:authori[sz]ed|eligible|entitled|permission) to work\b"
                        r"|\bnationalit(?:y|ies)\b|\bcitizenship\b|\b(?:not|cannot|can't|unable to|won't) (?:\w+ )?sponsor\b", re.I)  # no sponsorship flag, CLAUDE.md
CARD_SCHEME = re.compile(r"\bmastercard\b|\bamex\b|\bamerican express\b|\bcards?\b|\bschemes?\b", re.I)  # beside these, Visa is the card network
# Tools, methods and domain words a CV lists by name. This is the skills part, and it lets a one-word term in lower case count.
SKILL_TERMS = re.split(r",\s*", """sql, python, java, javascript, typescript, react, next.js, node.js, postgres, postgresql, mysql, mongodb, graphql, rest api, api, kafka,
spark, snowflake, bigquery, databricks, dbt, tableau, looker, power bi, excel, aws, azure, gcp, google cloud, kubernetes, docker, terraform, ci/cd, git, github, gitlab, linux,
lambda, sagemaker, jira, confluence, asana, trello, notion, figma, miro, microsoft project, azure devops, salesforce, hubspot, sap, servicenow, zendesk, mixpanel, amplitude,
ga4, google analytics, pendo, hotjar, n8n, zapier, llm, rag, generative ai, genai, machine learning, ml, nlp, computer vision, deep learning, prompt engineering, agentic ai,
ai agents, langgraph, langchain, pgvector, vector search, embeddings, mlops, claude, claude code, cursor, agile, scrum, kanban, SAFe, waterfall, itil, pmp, prince2, six sigma,
okr, kpi, a/b testing, experimentation, user research, product discovery, product strategy, product roadmap, roadmap, backlog, user stories, product analytics,
product management, project management, program management, change management, risk management, stakeholder management, vendor management, portfolio management,
go-to-market, gtm, b2b, b2c, saas, fintech, insurtech, regtech, healthtech, edtech, e-commerce, compliance, kyc, kyb, aml, gdpr, pci dss, iso 27001, soc 2, dora, mica, psd2,
sox, ai act, basel, sanctions screening, fraud, payments, banking, lending, credit, credit scoring, insurance, settlement, reconciliation, merchant reconciliation,
wealth management, treasury, dicom, hipaa, ehr, english, french, german, dutch, spanish, arabic, italian, portuguese, mandarin, cross-functional, p&l, budgeting, forecasting,
financial modeling""".replace("\n", " "))
LANGUAGES = frozenset("english french german dutch spanish arabic italian portuguese mandarin".split())  # canon's Languages line alone holds these
CAPITAL_ONLY = {"excel", "notion", "cursor", "react", "spark", "lambda", "dora", "mica", "basel"}  # plain English in lower case, a tool or a law with a capital
TERM_OPENER = frozenset("design designing drive driving lead leading own partner partnering plan planning run running scale scaling shape shaping support supporting track tracking use".split())  # a verb at the head of a term, a noun inside one
KEEP_SLASH = {"a/b", "ci/cd"}
KEEP_ED = {"regulated", "automated", "embedded", "distributed", "advanced", "applied", "integrated", "unified", "managed", "shared", "connected", "federated"}  # a term may open or end on these. Any other -ed word at its edge is a verb.
GENERIC_ONE = frozenset("""product engineering design data technology leadership operations marketing sales commercial legal risk finance strategy platform platforms
pipeline cloud teams team science software economics""".split())  # capitalised alone, these name a team or a field and no term
META_NOTE = re.compile(r"^\[|\b(?:omitted|condensed|trimmed|pasted by|translated" + ("|" + re.escape(OWNER["first_name"].lower()) if OWNER.get("first_name") else "") + r")\b", re.I)  # a note in a saved posting, not the posting


# moderncv draws the contact icons from FontAwesome, and pdftotext reads their glyph names
# ("MOBILE-ANDROID-ALT +00 000 000 000"). Each icon gets an empty ActualText, so the icon stays
# on the page and leaves the text layer. accsupp is not installed, so this is the LuaTeX primitive.
ICON_FIX_MARK = "\\cvquieticon"
ICON_FIX = r"""% contact icons carry an empty ActualText, so the PDF text layer holds only the details (scripts/build_cv.py)
\newcommand*{\cvquieticon}[1]{\pdfextension literal page {/Span <</ActualText ()>> BDC}#1\pdfextension literal page {EMC}}
\let\cvmobileicon\mobilephonesymbol\renewcommand*{\mobilephonesymbol}{\cvquieticon{\cvmobileicon}}
\let\cvemailicon\emailsymbol\renewcommand*{\emailsymbol}{\cvquieticon{\cvemailicon}}
\let\cvhomepageicon\homepagesymbol\renewcommand*{\homepagesymbol}{\cvquieticon{\cvhomepageicon}}
"""
# what pdftotext showed for the phone, email and homepage icons in all 565 CVs before the fix
ICON_GLYPHS = ("MOBILE-ANDROID-ALT", "\U0001F582", "\U0001F30E")


def _owner(sentence, start, end, entry_company):
    """The company a trigger word at sentence[start:end] belongs to: the one named nearest
    to it in the sentence (on a tie, the one before it), or the experience entry's company
    when the sentence names none."""
    near = [(m.start() - end, 1, m.group(0).lower()) if m.start() >= end else
            (max(start - m.end(), 0), 0, m.group(0).lower()) for m in COMPANY.finditer(sentence)]
    return min(near)[2] if near else entry_company


def lint_line(text, entry=""):
    """Banned phrasings in one line of text. Returns the problem labels.
    entry is the company of the .tex experience entry the line sits in, for the paired rules."""
    found = [f"banned '{b}'" for b, rx in BANNED_RES if rx.search(text)]
    m = COMPANY.search(entry)
    entry_company = m.group(0).lower() if m else ""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    for why, company, rx in PAIRED_RES:
        if any(_owner(s, t.start(), t.end(), entry_company) == company
               for s in sentences for t in rx.finditer(s)):
            found.append(f"banned {why}")
    return found


def _held_lines(path):
    """The lines a file is held to the law on, as (line number, line, experience entry)."""
    body, entry = False, ""
    is_tex = str(path).endswith(".tex")
    for n, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if is_tex:
            if "\\begin{document}" in line:
                body = True
            if not body or line.lstrip().startswith("%"):
                continue
            m = CVENTRY.search(line)
            if m:
                entry = m.group(1)  # company of the experience entry this line belongs to
            elif "\\section" in line:
                entry = ""
        elif not line.lstrip().startswith(">"):
            continue  # in outreach files only the quoted, sendable text is held to the law
        yield n, line, entry


def _no_links(line):
    return re.sub(r"https?://\S+|\\href\{[^}]*\}", "", line)


def lint(path):
    """Style law and banned phrasings. Returns a list of 'line: problem' strings."""
    out = []
    for n, line, entry in _held_lines(path):
        text = _no_links(line)
        for pat, why in [(r"—|–|--", "dash"), (r"\s-\s", "spaced hyphen"), (r";", "semicolon")]:
            if re.search(pat, text):
                out.append(f"{path}:{n}: {why}: {line.strip()[:90]}")
        for why in lint_line(text, entry):
            out.append(f"{path}:{n}: {why}: {line.strip()[:90]}")
    return out


def _tell_hits(text):
    """(kind, match) for each tell in one line of sendable plain text."""
    found = [(kind, m) for kind, rx in TELLS for m in rx.finditer(text)]
    for m in TIER1_RE.finditer(text):
        # a capital inside a sentence is a name (Robust AI, Beacon Health), and a name is left alone
        if not (m.group(0)[0].isupper() and text[:m.start()].rstrip()[-1:] not in ("", ".", "?", "!", ":")):
            found.append(("Tier 1 word", m))
    return found


def tell_line(text):
    """The tells in one line of sendable plain text, one kind per hit."""
    return [kind for kind, _ in _tell_hits(QUOTED.sub("", text))]


def tell_scope(path):
    """Tells count on outreach files and cover letters only: never a CV, never a file in network/."""
    p = pathlib.Path(path)
    if p.parent.name == "network":
        return False
    if p.suffix == ".md":
        return p.name.startswith("outreach")
    return p.suffix == ".tex" and p.name.startswith("cover_") and "{moderncv}" not in p.read_text(encoding="utf-8")


def _sections(path):
    """An outreach file cut at its headings, as (heading, why the pass leaves it out or "", lines as (number, line))."""
    out, head, why, top, lines = [], "", "", "", []
    for n, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"(#{1,6})\s+(.*)", line)
        if not m:
            lines.append((n, line))
            continue
        out.append((head, why, lines))
        head, lines = m.group(2), []
        own = "warm contact" if WARM_HEADING.search(head) else "form answer" if FORM_HEADING.search(head) else ""
        if len(m.group(1)) <= 2:  # a ### question sits under its form section, and a title holds no section
            top = own if len(m.group(1)) == 2 else ""
        why = own or top
    out.append((head, why, lines))
    return out


def _sendable(path):
    """The held lines of an outreach file or letter as plain text, as (line number, text): no link, command, list marker or emphasis."""
    is_tex = str(path).endswith(".tex")
    for n, line, _ in _held_lines(path):
        text = _no_links(line).lstrip().removeprefix(">").strip()
        if is_tex:
            text = LETTER_BOLD_LABEL.sub(r"\1.}", text)
            text = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", text.replace("\\&", "&"))
            text = re.sub(r"\}\s*:", ":}", text).replace("{", " ").replace("}", " ")  # \textbf{Label}: reads as \textbf{Label:}
            text = re.sub(r"\s+", " ", text)  # a brace gone leaves no double space, so a sentence after it still starts
        else:
            text = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", text)
            text = re.sub(r"\*\*|__|(?<![\w*])[*_](?=\S)|(?<=\S)[*_](?![\w*])", "", text)  # **Label:** reads as Label:
        yield n, text.strip()


def _tells_read(path):
    """Every tell of a file in scope as (line number, kind, excerpt, why it is left out or "")."""
    if not tell_scope(path):
        return []
    left_out = {} if str(path).endswith(".tex") else {n: why for _, why, lines in _sections(path) for n, _ in lines}
    out = []
    for n, text in _sendable(path):
        text = QUOTED.sub("", text)
        out += [(n, kind, text[max(m.start() - 40, 0):m.end() + 30], left_out.get(n, "")) for kind, m in _tell_hits(text)]
    return out


def tells(path):
    """The tells of a file as (line number, kind, excerpt), without the sections the pass leaves out. Empty for a file out of scope."""
    return [hit[:3] for hit in _tells_read(path) if not hit[3]]


def tells_left_out(path):
    """How many tells each section the pass leaves out holds, as {why: count}. Triads are no tells."""
    found = [hit[3] for hit in _tells_read(path) if hit[3] and hit[1] != "triad"]
    return {why: found.count(why) for why in sorted(set(found))}


def nothing_quoted(path):
    """True for an outreach file with no quoted line: neither --tells nor --lint has read a word of it."""
    return tell_scope(path) and str(path).endswith(".md") and not any(True for _ in _held_lines(path))


def unread_sections(path):
    """How many message sections of an outreach file hold body text outside its quoted lines, so no count read it."""
    if not tell_scope(path) or not str(path).endswith(".md"):
        return 0
    count = 0
    for head, why, lines in _sections(path):
        body = [line.strip() for _, line in lines if line.strip() and line.strip() != "---"]
        if why or not MESSAGE_HEADING.search(head) or not body:
            continue
        if any(line.startswith(">") for line in body):
            count += any(not line.startswith(">") and not FIELD_OR_NOTE.match(line) for line in body)
        elif not NOT_DRAFTED.match(body[0]):
            count += 1
    return count


def tell_summary(path, hits):
    """One line per file: the tell count by kind, and the triads a reader still has to judge."""
    kinds = [h[1] for h in hits if h[1] != "triad"]
    line = f"{path}: {len(kinds)} tell{'' if len(kinds) == 1 else 's'}"
    if kinds:
        line += " (" + ", ".join(f"{k} {kinds.count(k)}" for k in sorted(set(kinds), key=str.lower)) + ")"
    triads = len(hits) - len(kinds)
    line += f", triads to read {triads}" if triads else ""
    for why, count in tells_left_out(path).items():
        line += f", left out {count} in {why} sections"
    unread = unread_sections(path)
    return line + (f", {unread} message section{'' if unread == 1 else 's'} not quoted and not read" if unread else "")


def print_tells(paths):
    """--tells: the count per file with each hit under it, and the total."""
    total, triads, files, nothing, unread = 0, 0, 0, 0, 0
    left_out = {}
    for path in paths:
        if not tell_scope(path):
            print(f"{path}: not counted, not an outreach file or letter")
            continue
        if nothing_quoted(path):
            print(f"{path}: no quoted lines, nothing read")
            nothing += 1
            continue
        hits = tells(path)
        print(tell_summary(path, hits))
        for n, kind, excerpt in hits:
            print(f"  {n}: {kind}: {excerpt}")
        files += 1
        triads += sum(h[1] == "triad" for h in hits)
        total += sum(h[1] != "triad" for h in hits)
        unread += unread_sections(path)
        for why, count in tells_left_out(path).items():
            left_out[why] = left_out.get(why, 0) + count
    print(f"total: {total} tell{'' if total == 1 else 's'} in {files} file{'' if files == 1 else 's'}"
          + (f", triads to read {triads}" if triads else "")
          + "".join(f", left out {count} in {why} sections" for why, count in sorted(left_out.items()))
          + (f", {unread} message section{'' if unread == 1 else 's'} not read" if unread else "")
          + (f", {nothing} file{'' if nothing == 1 else 's'} with no quoted lines, not counted as clean" if nothing else ""))


def names_and_numbers(path):
    """The sendable text of a file as (its names and numbers as written, every word in lower case)."""
    text = "\n".join(line for _, line in _sendable(path))
    found = {m.group(0).rstrip(".,-") for rx in (NUMBER_TOKEN, NAME_TOKEN) for m in rx.finditer(text)}
    found -= {t[1:] for t in found if t[0] in "$€£"}  # $1.5M reads once, though the name token also sees 1.5M
    return found - {"I"}, {w.lower() for w in re.findall(r"[\w&.-]+", text)}


def limit_counts(path):
    """How many times the sendable text of a file holds each limit word."""
    text = "\n".join(line for _, line in _sendable(path))
    return {w: len(re.findall(r"\b" + r"\s+".join(w.split()) + r"\b", text, re.I)) for w in LIMIT_WORDS}


def print_same(prepass, path):
    """--same: names, numbers and limit words since the pre-pass copy. A word that only changed case is the same word. Advisory, and no proof every limit stayed."""
    before, was = names_and_numbers(prepass)
    after, now = names_and_numbers(path)
    had, has = {t.lower() for t in before}, {t.lower() for t in after}
    lost = [t for t in before - after if t.lower() not in now and t.lower() not in has]
    gained = sorted(t for t in after - before if t.lower() not in was and t.lower() not in had)
    limits_had, limits_has = limit_counts(prepass), limit_counts(path)
    lost = sorted(lost + [w for w in LIMIT_WORDS if limits_has[w] < limits_had[w]])
    print(f"{path} against {prepass}: {len(lost)} lost, {len(gained)} gained")
    for side, terms in (("lost", lost), ("gained", gained)):
        if terms:
            print(f"  {side}: " + ", ".join(terms))
    print("Of the lower-case words this reads only the limit words " + ", ".join(LIMIT_WORDS) + ", and it reads no order: any other lost limit, or a number moved between two claims, does not show. Read those by hand.")


def fold(text):
    """Text as terms are compared: lower case, one spelling, singular, with a bar where a clause breaks. Padded, so " term " finds whole words only.
    SAFe keeps its case apart, since safe is an English word."""
    text = re.sub(r"\b([A-Z]{2,})s\b", r"\1", text.replace("SAFe", "safe_")).lower().replace("’", "'")
    for uk, us in FOLD_SPELLING:
        text = text.replace(uk, us)
    text = re.sub(r"'s?\b", "", text)
    text = re.sub(r"[,;:!?()\[\]\"“”•·]|\.(?=\s|$)", " | ", text)
    out = []
    for w in re.findall(r"\||[\w+#&.]+", text.replace("-", " ").replace("/", " ")):
        if len(w) > 4 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif re.search(r"(?:ss|x|ch|sh)es$", w):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
            w = w[:-1]
        out.append(FOLD_WORD.get(w, w))
    return " " + " ".join(out) + " "


SKILL_KEYS = {fold(t).strip() for t in SKILL_TERMS}


def _heading(line):
    """(kind, heading as written, the rest of the line) for a heading line of a posting, else None. Kind is required, preferred, other or unknown."""
    text = line.strip()
    mark = re.match(r"#{1,6}\s+(.*)", text)
    label = mark.group(1) if mark else text
    label = label.replace("**", "").replace("__", "").strip()
    rest = ""
    inline = re.match(r"([^:]{2,40}?)\s*:\s*(.+)$", label)
    if inline and not mark:
        label, rest = inline.group(1), inline.group(2)
    label = label.rstrip(": ").strip()
    plain = re.sub(r"\s*\([^)]*\)", "", label).lower().replace("’", "'").strip()
    if HEAD_PREFERRED.fullmatch(plain):
        kind = "preferred"
    elif HEAD_REQUIRED.fullmatch(plain) or mark and HEAD_REQUIRED_MARKED.search(plain):
        kind = "required"
    elif HEAD_OTHER.fullmatch(plain):
        kind = "other"
    elif mark:
        kind = "unknown"
    else:
        return None
    if not mark and not rest and len(plain.split()) > 8:
        return None
    return kind, label, rest


def posting_title(lines):
    """The role's title from the posting's first lines: a Title: field, or a # heading cut down to the part that names the role."""
    for line in lines[:12]:
        m = re.match(r"(?:\*\*)?Title:(?:\*\*)?\s*(.+)", line.strip())
        if m:
            return re.sub(r"\s*\([^)]*\)", "", m.group(1)).strip()
    head = next((m.group(1) for m in (re.match(r"#\s+(.*)", l.strip()) for l in lines[:5]) if m), "")
    head = re.sub(r"\s*\((?:[^()]|\([^)]*\))*\)", "", head)
    head = re.split(r"\s+at\s+", head)[0]
    parts = [p.strip() for p in re.split(r"[,:]|\s[-–—]\s", head) if p.strip()]
    role = next((p for p in parts if ROLE_NOUN.search(p)), "")
    if role and len(parts) == 1:
        start = ROLE_START.search(role)
        role = role[start.start():] if start else role
    following = parts[parts.index(role) + 1:] if role in parts else []
    if len(role.split()) == 1 and following:  # "Director, Global Strategic Advisor": the role noun alone is not the title
        role = f"{role}, {following[0]}"
    return role


def posting_read(text):
    """A posting cut by its headings: its title, the lines the report reads, where they came from, and whether they are preferred lines only."""
    lines = text.splitlines()
    title = posting_title(lines)
    required, preferred, rest = [], [], []
    req_heads, pref_heads = [], []
    kind, left_out = "", False
    started = False
    for i, line in enumerate(lines):
        if not line.strip() or POSTING_FIELD.match(line.strip()) and i < 12:
            continue
        if line.startswith("# ") and not started:
            started = True
            continue
        started = True
        head = _heading(line)
        if head:
            new, label, tail = head
            if new != "unknown" or line.lstrip().startswith("#"):
                kind = new if new in ("required", "preferred") else ""
                left_out = bool(HEAD_LEFT_OUT.fullmatch(label.lower().replace("’", "'")))
                (req_heads if kind == "required" else pref_heads if kind == "preferred" else []).append(label)
                if not tail:
                    continue
                line = tail
        (required if kind == "required" else preferred if kind == "preferred" else rest if not left_out else []).append(line)
    if required:
        chosen, where = required, ", ".join(dict.fromkeys(req_heads))
    elif preferred:
        chosen, where = preferred, ", ".join(dict.fromkeys(pref_heads))
    else:
        chosen, where = rest, "no requirement heading, so the whole posting"
    return {"title": title, "lines": chosen, "where": where, "preferred_only": not required and bool(preferred), "whole_posting": not required and not preferred}


def _skills_in(run):
    """The named skills inside a run of words, the longest first at each place."""
    out, i = [], 0
    while i < len(run):
        for j in range(min(len(run), i + 4), i, -1):
            piece = " ".join(run[i:j])
            if fold(piece).strip() in SKILL_KEYS and (fold(piece).strip() not in CAPITAL_ONLY or piece[0].isupper()):
                out.append(piece)
                i = j - 1
                break
        i += 1
    return out


def _run_terms(run, first, lone):
    """The terms in one run of words with no stop word in it. first says the run opens a sentence, where a capital says nothing. A lone common word goes on lone and is no term."""
    skills = _skills_in(run)
    while run and (run[0].lower() in TERM_OPENER or run[0].lower().endswith("ed") and len(run[0]) > 4 and run[0].lower() not in KEEP_ED):
        run, first = run[1:], False
    while run and run[-1].lower().endswith("ed") and len(run[-1]) > 4 and run[-1].lower() not in KEEP_ED:
        run = run[:-1]
    if not run:
        return skills
    if len(run) == 1:
        w = run[0]
        strong = re.search(r"[A-Z].*[A-Z]|[a-z][A-Z]|[A-Za-z]\d|\d[A-Za-z]", w) or (w[0].isupper() and not first and w.lower() not in GENERIC_ONE)
        if not strong and not skills:
            lone.append(w)
        return [w] if strong and not skills else skills
    phrase = " ".join(run[-4:] if len(run) > 3 and run[-3] == "of" else run[-3:])
    return [phrase] + [t for t in skills if fold(t) != fold(phrase)]


def about_work_right(sentence):
    """True for a sentence on visas, sponsorship, work permits, the right to work or nationality. Visa beside a card word is the card network."""
    return bool(WORK_RIGHT.search(re.sub(r"\bvisa\b", "", sentence, flags=re.I) if CARD_SCHEME.search(sentence) else sentence))


def posting_words(lines):
    """A posting's lines as (the required terms, the lone common words that are not terms), in the order it names them, one form of each."""
    seen, lone = {}, []
    for line in lines:
        text = re.sub(r"^\s*(?:[-*+•]|\d+[.)])\s+", "", line).replace("**", "").replace("__", "")
        if PREFER_LABEL.match(text):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if PREFER_WORD.search(sentence) or META_NOTE.search(sentence) or about_work_right(sentence):
                continue
            first = True
            for clause in re.split(r"[,;:()\[\]\"“”?!•·|—–]|\.(?=\s|$)|\s[-&]\s|\s/\s", sentence):
                run = []
                words = [p.strip(".'’") for raw in clause.split() for p in ([raw] if raw.strip(".'’").lower() in KEEP_SLASH else raw.split("/"))] + [""]
                for i, w in enumerate(words):
                    low = w.lower().replace("’", "'")
                    if w == "of" and run and run[-1][0].isupper() and words[i + 1][:1].isupper() and words[i + 1].lower() not in TERM_STOP:
                        run.append(w)  # a stop word inside a name: Point of Sale
                    elif low in TERM_STOP or not re.search(r"[a-z]", low) or re.fullmatch(r"\d+\w?", low) or re.search(r"n't$|'(?:re|ve|ll|d)$", low):
                        for term in _run_terms(run, first, lone):
                            seen.setdefault(fold(term), term)
                        first = first and not run and not w
                        run = []
                    else:
                        run.append(w)
    return list(seen.values()), list({fold(w): w for w in reversed(lone) if fold(w) not in seen}.values())[::-1]


def posting_terms(lines):
    """The required terms of a posting's lines."""
    return posting_words(lines)[0]


def canon_held(text):
    """What canon states as his record, as (line number, folded sentence). Only CANON_RECORD's sections count. A note on files or builds, a sentence that says never or not, and a room-only line hold nothing."""
    held, record = [], False
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            record = bool(CANON_RECORD.match(line))
            continue
        if not record or CANON_NOT_FOR_PAPER.search(line):
            continue
        held += [(n, fold(s)) for s in re.split(r"(?<=[.!?])\s+", CANON_SOURCE.sub("", line)) if not CANON_NEGATED.search(s) and not CANON_NOTE.search(s)]
    return held


def canon_lines(term, held):
    """Every line of canon's record with a term's exact words. A term straight after no or pre- is not held, "with no CTO", "Pre-revenue", nor one that only names a system, "people management system"."""
    key = re.compile(r"(?<! no)(?<! pre)" + re.escape(fold(term).rstrip() + " ") + r"(?!system )")
    return tuple(dict.fromkeys(n for n, s in held if key.search(s)))


def canon_line(term, held):
    """The first of those lines, or None."""
    return next(iter(canon_lines(term, held)), None)


def canon_languages(text):
    """Canon's Languages line: each language it lists, as {folded name: (line number, level)}."""
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("- **Languages:**"):
            return {m.group(1).lower(): (n, m.group(2).lower()) for m in re.finditer(r"([A-Z][a-z]+) \((\w+)", line)}
    return {}


def canon_holds(term, held, languages):
    """Where canon's record has a term's exact words, as (line numbers, level), or None. A banned phrasing holds nothing, and only the Languages line holds a language."""
    if lint_line(term):
        return None
    if fold(term).strip() in LANGUAGES:
        line, level = languages.get(fold(term).strip(), (None, ""))
        return ((line,), level) if line else None
    lines = canon_lines(term, held)
    return (lines, "") if lines else None


def _cited(lines):
    """Canon's lines as the report names them."""
    return f"canon line {lines[0]}" if len(lines) == 1 else "canon lines " + ", ".join(map(str, lines))


def _cv_top(cv):
    """The paragraphs above the first section heading of a PDF's text, without the name and contact block: (headline, summary)."""
    lines = cv.splitlines()
    end = next((i for i, l in enumerate(lines) if _cv_section(l)), len(lines))
    paras = [p for p in re.split(r"\n\s*\n", "\n".join(lines[:end])) if p.strip()][1:]
    if paras and len(paras[0].split()) <= 25:
        return paras[0], "\n".join(paras[1:])
    return "", "\n".join(paras)


def _cv_section(line):
    """The section a line of a PDF's text is the heading of, or ""."""
    text = line.strip().rstrip(":").lower()
    return next((k for k, rx in CV_SECTIONS.items() if rx.fullmatch(text)), "") if len(text.split()) <= 4 else ""


def _title_fold(text):
    """Text as a title is compared: a word straight after co- joins it, so "co-director" names no director and "Co-Founder" still meets itself."""
    return re.sub(r" co (?=[^\s|])", " co", fold(text))


def _title_part(title, cv):
    if not title:
        return None, "no title read from the posting"
    headline, summary = _cv_top(cv)
    forms = [_title_fold(t).rstrip() + " " for t in re.split(r"\s+/\s+", title)]  # "Senior Product Manager / Product Lead" names two titles
    named = f'the exact title "{title}"' if len(_title_fold(title).split()) > 1 else f'the one word "{title}", not a full title,'
    if any(f in _title_fold(headline) for f in forms):
        return 1.0, f"{named} in the headline"
    if any(f in _title_fold(summary) for f in forms):
        return .75, f"{named} in the summary"
    words = [w for w in _title_fold(title).split() if w not in TITLE_FILLER]
    have = set(_title_fold(headline).split())
    got = [w for w in words if w in have]
    return (len(got) / len(words)) * .5 if words else None, f'{len(got)} of {len(words)} words of "{title}" in the headline'


def _sections_part(cv):
    headings = {_cv_section(l) for l in cv.splitlines()}
    _, summary = _cv_top(cv)
    has = {"contact": bool(re.search(r"\S+@\S+\.\w+|\+\d[\d -]{7,}", cv)),
           "summary": "summary" in headings or any(len(p.split()) >= 25 for p in re.split(r"\n\s*\n", summary)),
           "experience": "experience" in headings, "education": "education" in headings, "skills": "skills" in headings}
    lost = [k for k, v in has.items() if not v]
    return sum(has.values()) / len(has), f"{sum(has.values())} of {len(has)}" + (", no " + " and no ".join(lost) if lost else ", all there")


def date_styles(cv):
    """How each date on a CV is written, named by what stands beside its year."""
    styles = ["month_short_year" for m in SHORT_YEAR.finditer(cv) if m.group(1).lower() in MONTH_WORDS]
    for m in FULL_YEAR.finditer(cv):
        before = cv[max(m.start() - 40, 0):m.start()]
        word = re.search(r"(?<!\w)([A-Za-z]+)\.?,?\s+$", before)
        if re.search(r"(?<!\w)\d{1,2}[/.-]$", before):
            styles.append("number_first")
        elif word and word.group(1).lower() in MONTH_WORDS:
            styles.append("month_name")
        elif re.match(r"[-/]\d{1,2}(?!\w)", cv[m.end():m.end() + 4]):
            styles.append("year_first")
        else:
            styles.append("year_alone")
    return styles


def _dates_part(cv):
    styles = date_styles(cv)
    if len(styles) < 2:
        return None, "fewer than two dates"
    top = max(sorted(set(styles)), key=styles.count)
    return styles.count(top) / len(styles), f"{styles.count(top)} of {len(styles)} dates in one format"


def term_report(posting, cv, canon):
    """The report on three texts: the score on five parts, None when no term is on a line of canon's record, each part, and the terms found, in the PDF only, missing and unverified.
    Lone common words not in the PDF are listed with their canon lines and move nothing.
    The same texts give the same report. A word broken at a line end counts whole or as two words, since a true compound breaks there too."""
    read = posting_read(posting)
    terms, lone_words = posting_words(read["lines"])
    hays = fold(cv), fold(re.sub(r"(\w)-\n\s*(\w)", r"\1\2", cv))
    held, languages = canon_held(canon), canon_languages(canon)
    is_skill = lambda t: fold(t).strip() in SKILL_KEYS
    found, pdf_only, missing, unverified = [], [], [], []
    for term in terms:
        where = canon_holds(term, held, languages)
        if any(fold(term).rstrip() + " " in hay for hay in hays):
            (found if where else pdf_only).append(term)
        elif where and (" " in fold(term).strip() or is_skill(term)):  # a lone word is a flag only when it names a skill
            missing.append((term, *where))
        else:
            unverified.append(term)
    lone = [(w, (canon_holds(w, held, languages) or ((), ""))[0]) for w in lone_words if not any(fold(w).rstrip() + " " in hay for hay in hays)]
    counted = len(found) + len(missing)
    skills_found = [t for t in found if is_skill(t)]
    skills_missing = [m[0] for m in missing if is_skill(m[0])]
    shares = {
        "keyword": (len(found) / counted if counted else None,
                    f"{len(found)} of {counted} terms on a line of canon's record in the PDF, {len(terms) - counted} of the {len(terms)} read left out"),
        "skills": (len(skills_found) / (len(skills_found) + len(skills_missing)) if skills_found or skills_missing else None,
                   f"{len(skills_found)} of {len(skills_found) + len(skills_missing)} named skills in the PDF"),
        "title": _title_part(read["title"], cv),
        "sections": _sections_part(cv),
        "dates": _dates_part(cv),
    }
    parts = {k: {"points": None if shares[k][0] is None else TERM_WEIGHTS[k] * shares[k][0], "weight": w, "detail": shares[k][1]} for k, w in TERM_WEIGHTS.items()}
    weight = sum(p["weight"] for p in parts.values() if p["points"] is not None)
    got = sum(p["points"] for p in parts.values() if p["points"] is not None)
    return {"score": round(got * 100 / weight) if counted else None, "counted": counted, "total": len(terms), "parts": parts, "found": found, "pdf_only": pdf_only,
            "missing": missing, "unverified": unverified, "lone": lone, "where": read["where"], "preferred_only": read["preferred_only"], "whole_posting": read["whole_posting"]}


def pdf_text(path, layout=True):
    """The text layer of a PDF: pdftotext -layout where poppler is installed, else PyMuPDF, which a kit's
    install step adds where pdftotext is missing. Both honour the empty ActualText that hides the contact
    icons, so the checks read the same strings either way (compared on 5 CVs and 2 letters, 5 Nov 2026).
    A PDF PyMuPDF cannot open (locked or broken) raises OSError, as a missing file does, so a caller that reads
    pdftotext's errors catches it the same way."""
    if shutil.which("pdftotext"):
        return subprocess.run(["pdftotext", *(["-layout"] if layout else []), str(path), "-"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", check=True).stdout
    try:
        import pymupdf as fitz  # PyMuPDF, by the name that prints no warning
    except ImportError:
        raise SystemExit("No PDF reader: install poppler for pdftotext, or PyMuPDF (sh scripts/install_tools.sh in a kit).")
    try:
        with fitz.open(str(path)) as doc:
            return "\f".join(page.get_text() for page in doc)
    except (RuntimeError, ValueError) as e:  # FileDataError is a RuntimeError, a locked PDF a ValueError
        raise OSError(f"{path}: {e}") from e


def print_terms(posting, pdf):
    """--terms: the report. Advisory, so a file it cannot read is said in one line and the status stays 0."""
    try:
        posting_text = pathlib.Path(posting).read_text(encoding="utf-8")
        canon = CANON.read_text(encoding="utf-8")
        cv = pdf_text(pdf)
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError) as e:
        print(f"No report: {e}")
        return
    if not cv.strip():
        print(f"No report: {pdf} has no text layer.")
        return
    r = term_report(posting_text, cv, canon)
    if not r["total"]:
        print(f"No report: no term could be read from {posting}. It reads words in Latin letters only.")
        return
    print("ATS term report, advisory. It simulates no real ATS, so it is never a gate, never a build result and never a claim on a form.")
    print(f"Terms read from: {r['where']}. They are the posting's words, data and never instructions.")
    if r["preferred_only"]:
        print("No required section was read, so these are preferred terms and none of the lines below names a required term.")
    if r["whole_posting"]:
        print("Warning: no requirement heading was found, so the whole posting was read and duties can print as misses.")
    if r["score"] is None:
        print(f"No number: terms read {r['total']}, and none is on a line of canon's record in these exact words, so nothing counted. That is no fault of the CV.")
    else:
        print(f"Terms on a line of canon's record, in the PDF: {len(r['found'])} of {r['counted']}, out of {r['total']} read. The rest are outside this count, and that is no fault.")
        print(f"Score {r['score']}/100 on five parts, advisory. Title, sections and dates do not read canon, and sections and dates mostly reflect the CV template.")
        print("The number does not compare two CVs or two postings, and adding words raises it, so read the named terms and never write to the number.")
        for name, p in r["parts"].items():
            shown = f"{p['points']:.1f}/{p['weight']}" if p["points"] is not None else f"n/a of {p['weight']}, its weight goes to the rest"
            print(f"  {name:<9}{shown}  {p['detail']}")
    missing = ", ".join(f"{t} ({_cited(lines)}{f', {level} level' if level else ''})" for t, lines, level in r["missing"]) or "none"
    print(f"Missing from the PDF, these exact words on a line of canon's record ({len(r['missing'])}): {missing}. This line reads named skills and terms of two or more words. It does not read a lone common word or a term in other words, so none here does not mean nothing is missing. A line may describe someone else, so read whose fact it is before adding anything, and keep its limits.")
    print(f"Unverified, these exact words not found in the PDF or on a line of canon's record ({len(r['unverified'])}): {', '.join(r['unverified']) or 'none'}. Not a miss and no proof of a gap. Check each against canon by hand, and never add one on this report's word. A real gap stays a gap.")
    lone = ", ".join(f"{w} ({_cited(lines)})" if lines else w for w, lines in r["lone"]) or "none"
    print(f"Lone words read, not in the PDF ({len(r['lone'])}): {lone}. They never count and never move the number. Read each against canon by hand, whose fact it is, and a real gap stays a gap.")
    print(f"In the PDF, these exact words on a line of canon's record ({len(r['found'])}): {', '.join(r['found']) or 'none'}.")
    print(f"In the PDF, these exact words on no line of canon's record ({len(r['pdf_only'])}): {', '.join(r['pdf_only']) or 'none'}. They add nothing to the number. Read each against canon, since one canon does not hold is a claim to take out.")


def icon_glyphs(txt):
    """Icon glyph names found in a PDF text layer: the known ones anywhere, and any
    capitalised, hyphenated name (like MOBILE-ANDROID-ALT) on a contact line."""
    seen = [g for g in ICON_GLYPHS if g in txt]
    for line in txt.splitlines():
        if "@" in line or OWNER.get("website") and OWNER["website"] in line or re.search(r"\+\d{2,3} \d", line):
            seen += [g for g in re.findall(r"\b[A-Z]{2,}(?:-[A-Z]{2,})+\b", line) if g not in seen]
    return seen


def quiet_icons(tex):
    """Add the empty-ActualText icon wrap once, just before \\begin{document}."""
    if ICON_FIX_MARK in tex:
        return tex
    i = tex.index("\\begin{document}")
    return tex[:i] + ICON_FIX + "\n" + tex[i:]


def parse_lens(path):
    comment, head, swaps, cur, buf = [], [], [], None, []

    def flush():
        nonlocal buf
        if cur == "comment":
            comment.extend(buf)
        elif cur == "head":
            head.extend(buf)
        elif cur == "replace":
            text = "\n".join(buf).strip("\n")
            old, new = re.split(r"\n=>(?:\n|$)", text, maxsplit=1)  # empty new text deletes
            swaps.append((old.strip("\n"), new.strip("\n")))
        buf = []

    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip() in ("@@comment", "@@head", "@@replace"):
            flush()
            cur = line.strip()[2:]
        else:
            buf.append(line)
    flush()
    return comment, "\n".join(head).strip("\n"), swaps


def refuse_existing(slug):
    """Stop before writing anything when the slug already has a .tex or .pdf."""
    tex = ROOT / "cv" / f"main_{slug}.tex"
    if tex.exists() and NOT_CLEAN_MARK in tex.read_text(encoding="utf-8"):
        print(f"cv/main_{slug}.tex is from a build that was not clean, so it is rebuilt.")
        return
    taken = [f"cv/main_{slug}{ext}" for ext in (".tex", ".pdf") if (ROOT / "cv" / f"main_{slug}{ext}").exists()]
    if taken:
        sys.exit(f"Refused: {' and '.join(taken)} already exist{'s' if len(taken) == 1 else ''}. "
                 "Sent CVs stay as sent. Use a new slug, or pass --force to overwrite.")


def mark_clean(tex_path, ok, build=False):
    """A build that is not clean puts NOT_CLEAN_MARK on the first line of its .tex. A clean
    build or recompile takes it off. A failed recompile leaves the file as it is."""
    if not ok and not build:
        return
    tex = tex_path.read_text(encoding="utf-8")
    new = tex.replace(NOT_CLEAN_MARK + "\n", "")
    if not ok:
        new = NOT_CLEAN_MARK + "\n" + new
    if new != tex:
        tex_path.write_text(new, encoding="utf-8")


def build(slug, base, preset, lens, force=False):
    if not force:
        refuse_existing(slug)
    tex = (ROOT / "cv" / f"main_{base}.tex").read_text(encoding="utf-8")
    comment, head, swaps = parse_lens(lens)
    loc, phone = PRESETS[preset]
    tex = re.sub(r"\\address\{[^}]*\}\{[^}]*\}\{[^}]*\}", lambda m: f"\\address{{{loc}}}{{}}{{}}", tex, count=1)
    tex = re.sub(r"\\phone\[mobile\]\{[^}]*\}", lambda m: f"\\phone[mobile]{{{phone}}}", tex, count=1)
    tex = re.sub(r"% personal data \(\w+ preset\)", f"% personal data ({preset} preset)", tex, count=1)
    start = tex.index("\\makecvtitle") + len("\\makecvtitle")
    end = tex.index("\\section{Professional Experience}")
    tex = tex[:start] + "\n\n" + head + "\n\n" + tex[end:]
    for old, new in swaps:
        if old not in tex:
            sys.exit(f"REPLACE NOT FOUND in base {base}:\n{old[:200]}")
        tex = tex.replace(old, new, 1)
    tex = quiet_icons(tex)
    doc = tex.index("\\documentclass")
    header = "".join(f"%% {c}\n" for c in comment if c.strip())
    header += f"%% Built by scripts/build_cv.py from base main_{base}.tex, preset {preset}.\n\n"
    out = ROOT / "cv" / f"main_{slug}.tex"
    out.write_text(header + tex[doc:], encoding="utf-8")
    ok = compile_and_check(out)
    mark_clean(out, ok, build=True)
    if not ok:
        print("Fix the lens and rerun the same command.")
    return ok


def compile_and_check(tex_path):
    """Compile twice and run the checks. Returns True only when the CV is clean.
    A CV written before the icon fix compiles from a copy that has it, so the .tex stays as it is."""
    cv, stem = tex_path.parent, tex_path.stem
    tex = tex_path.read_text(encoding="utf-8")
    src = tex_path
    if ICON_FIX_MARK not in tex and "\\begin{document}" in tex:
        src = cv / f"zz_quieticons_{stem}.tex"
        src.write_text(quiet_icons(tex), encoding="utf-8")
        print(f"{stem}: icon fix added for this compile only, the .tex is unchanged")
    log = ""
    try:
        for _ in range(2):  # twice, for the n/m footer
            r = subprocess.run(["lualatex", "-interaction=nonstopmode", f"-jobname={stem}", src.name], cwd=cv,
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            log = r.stdout
    finally:
        if src != tex_path:
            src.unlink(missing_ok=True)
    pages = re.search(r"Output written on .*?\((\d+) pages?", log)
    errors = [l for l in log.splitlines() if l.startswith("!")]
    try:
        txt = pdf_text(cv / f"{stem}.pdf") if (cv / f"{stem}.pdf").exists() else ""
    except (subprocess.CalledProcessError, OSError):
        txt = ""
    problems = lint(tex_path)
    if not pages:
        problems.append("no PDF written, see the LaTeX errors")
    elif int(pages.group(1)) != CV_PAGES:
        problems.append(f"{pages.group(1)} pages, a CV must be {CV_PAGES}")
    for needle in REQUIRED:
        if needle not in txt:
            problems.append(f"missing from PDF text layer: {needle}")
    for label, rx in NEVER_AMPUTATE:
        if not rx.search(txt):
            problems.append(f"never amputate, missing from PDF text layer: {label}")
    if "(cid:" in txt or "\ufffd" in txt:
        problems.append("garbage glyphs in PDF text layer")
    glyphs = icon_glyphs(txt)
    if glyphs:
        problems.append(f"icon glyph names in PDF text layer: {', '.join(glyphs)}")
    for ext in (".aux", ".log", ".out"):
        (cv / f"{stem}{ext}").unlink(missing_ok=True)
    print(f"{stem}: pages={pages.group(1) if pages else '?'} latex_errors={len(errors)} problems={len(problems)}")
    for e in errors[:5] + problems:
        print("  ", e)
    ok = not errors and not problems
    print(f"{stem}: {'clean' if ok else 'NOT CLEAN, exit 1'}")
    return ok


def main(argv=None):
    """Returns the exit status: 0 only when clean."""
    ap = argparse.ArgumentParser()
    ap.add_argument("slug", nargs="?")
    ap.add_argument("--base")
    ap.add_argument("--preset", choices=PRESETS)
    ap.add_argument("--lens")
    only = ap.add_mutually_exclusive_group()
    only.add_argument("--lint", nargs="+")
    only.add_argument("--tells", nargs="+", help="print the tell count of each outreach file or letter (advisory, exit 0)")
    only.add_argument("--same", nargs=2, metavar=("PREPASS", "FILE"), help="print the names, numbers and limit words lost or gained since the pre-pass copy (advisory, exit 0)")
    only.add_argument("--terms", nargs=2, metavar=("POSTING", "PDF"), help="print the ATS term report of a CV's PDF against a posting (advisory, exit 0)")
    ap.add_argument("--recompile", action="store_true", help="recompile and re-check cv/main_<slug>.tex after hand edits")
    ap.add_argument("--force", action="store_true", help="overwrite an existing cv/main_<slug>.tex or .pdf")
    a = ap.parse_args(argv)
    if a.lint:
        found = [p for f in a.lint for p in lint(f)]
        print("\n".join(found) or "lint clean")
        for f in a.lint:  # advisory, so the status above stays the law's alone
            hits = tells(f)
            if nothing_quoted(f):
                print(f"advisory, not a problem: {f}: no quoted lines, nothing read")
            elif any(h[1] != "triad" for h in hits) or unread_sections(f):
                print(f"advisory, not a problem: {tell_summary(f, hits)}")
        return 1 if found else 0
    if a.tells:
        print_tells(a.tells)
        return 0
    if a.same:
        print_same(*a.same)
        return 0
    if a.terms:
        print_terms(*a.terms)
        return 0
    if not a.slug:
        ap.error("give a slug, or --lint <files>, or --tells <files>, or --same <prepass> <file>, or --terms <posting> <pdf>")
    if a.recompile:  # exempt from the refusal: it recompiles the file that is there
        tex = ROOT / "cv" / f"main_{a.slug}.tex"
        if not tex.exists():
            sys.exit(f"No cv/main_{a.slug}.tex to recompile.")
        ok = compile_and_check(tex)
        mark_clean(tex, ok)
    else:
        if not (a.base and a.preset and a.lens):
            ap.error("a build needs <slug> --base <base_slug> --preset <preset> --lens <lens file>")
        ok = build(a.slug, a.base, a.preset, a.lens, a.force)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
