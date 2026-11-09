# Job search kit

Your own job search assistant, running in the Claude app on your computer: a Mac, a Windows PC or a Linux computer. You give it a job link. It judges the role against your profile, tailors a two-page CV, writes the letter and the messages, checks every claim against what is true about you, and keeps every application in one list. A private page shows what is worth applying to, what waits on you and what Claude is doing. Nothing is sent, submitted or scheduled without your yes.

Five short steps get you there. After step 5, Claude does the rest with you in the chat.

## Step 1 of 5: Get the Claude app

Get the Claude app for your computer, open it and sign in. You need a paid plan: Pro, Max, Ultra, Team or Enterprise. The free plan does not include the part this kit runs in.

- **Mac:** download it from https://claude.com/download and open it.
- **Windows:** download the Windows installer from https://claude.com/download (x64, or ARM64 for an ARM PC) and open it. When Windows asks whether it may make changes, say Yes. Then open Claude from the Start menu. Then install Git for Windows from https://git-scm.com/download/win, and keep every default answer it offers. It keeps a record of every change, so anything can be undone, and your private page needs it. Claude also runs its steps through it on Windows. Two things are still being checked on Windows: whether the timers run, and whether Claude asks you to allow some of its steps more often than on a Mac.
- **Linux:** the Claude app is a beta for Ubuntu 22.04 or later and Debian 12 or later. Install it from Anthropic's apt repository as https://code.claude.com/docs/en/desktop-linux says, which asks for your password once. In the same Terminal window, also install git with sudo apt install git. It keeps a record of every change, so anything can be undone, and your private page needs it. Fedora, Arch and other systems have no Claude app yet: use the terminal way at the end.

## Step 2 of 5: Put this folder in place

- **Mac:** double-click the zip you were sent. A folder named job-search-kit appears. Drag it into your Documents folder.
- **Windows:** right-click the zip and choose Extract All. Double-clicking it only shows what is inside. Extract it into your user folder, the one with your name, so you get a folder named job-search-kit there. Keep it out of a Documents folder that OneDrive syncs.
- **Linux:** extract the zip into your home folder, so you get a folder named job-search-kit there.

## Step 3 of 5: Add your CV

Open job-search-kit, then documents, then cv. Drag your CV into it, as a PDF or a Word file. If you have them, a LinkedIn profile saved as a PDF goes into linkedin, diplomas into diplomas and reference letters into references. Only the CV is needed. If a guide page gave you a file named cv_analysis, drop it into documents too.

## Step 4 of 5: Open the folder in the Claude app

In the Claude app, open the Code tab. Choose Local, then the folder button under the message box, then Open folder, and pick the job-search-kit folder from step 2. When the app asks whether you trust this folder, say yes. Trusting it lets the folder's own settings work, and they spare you most of the "Allow?" questions.

## Step 5 of 5: Type "set me up"

Type set me up and press Enter. From here Claude leads, one screen at a time:

- **It reads your CV first** and shows you what it sees: who your CV shows, your strongest kinds of role, the gap, the roles that fit and what your CV lacks. You say whether it reads you right.
- **It installs its tools by itself**, in your own user folder, with no password. On a Mac, one box says a command needs the command line developer tools: press Install, then Agree. They let the folder keep a record of every change, so anything can be undone, and your private page needs them. The box may open behind the Claude window. If you close it by mistake, tell Claude and it opens the box again. On Windows and Linux, git from step 1 does that job, so no box opens.
- **It asks only what your CV does not say**, in plain questions you answer in your own words. About 15 minutes. You can skip any question.
- **It shows one summary** and writes nothing until you say yes.
- **It builds your CV and your private page**, and gives you the page's link. When the app asks where links open, pick your usual browser. Sign in to Claude there with the same account, then bookmark the page.
- **It offers a few timers**, one yes at a time, and makes each one you say yes to. A timer runs while the Claude app is open and your computer is awake.
- **Two optional steps**, each with its why: reading the replies in your Gmail, and letting Claude fill application forms in Chrome.

## After setup

Open this folder in the Claude app and type anything. Claude picks up what you pressed on your page and says what it did. To apply, drop a job link on your page and press Build, or paste the link in the chat. Look at the CV and letter it made, then send them yourself or ask Claude to fill the form in Chrome. You always press the last send.

## How the control page works

It has six tabs: Home, Applications, Interviews, Profile, Insights and Settings. On Home you drop a new role's link to judge or build, and see your next steps as one list, one button each, beside what Claude is working on. A call only you make is a plain question with two answers. Applications holds every role by stage, each with its whole record. Interviews holds each interview with a box for what you received or how it went, which Prepare me and Debrief take to the session. Insights says what could work better, and Settings holds the setup steps, the timers, your settings and your decisions. A press is saved on the page and waits there. The next session you open in this folder applies what you saved, runs what you pressed, and updates the page. If you said yes to the timer that runs your presses, they also run without a session. The page tells you which of the two applies to each press.

## Three ways to run it

| Way | You get | You give up |
|---|---|---|
| **Full**: the Claude app, Claude in Chrome and timers | Everything: judging, building, the judges and the reviewer, your list of applications, the control page, the job board search, forms filled in Chrome, replies read from your mail, timers | Nothing |
| **Without Chrome** | Judging, building, review, your list, the control page, timers | Claude fills no forms. You send what was built |
| **Lite**: a claude.ai Project, no install | Judging, CV tailoring, letters, messages and interview prep from one prompt: [starter-prompt.md](starter-prompt.md) | No list, no control page, no board search, no forms, no timers |

## Useful things to say

- "Apply to this" and a job link, or several links: judge, build, review and log each.
- /scrape: search LinkedIn and the boards that need your Chrome. It runs only when you type it, since it opens your Chrome.
- "Read my replies": read your Gmail, only read, and log rejections, invitations and receipts.
- "Prepare me for" and a company, once an interview is booked. "Drill me" to practise, and "Debrief" after.
- "Change my places", "change my values" or another part: change one part of your settings.
- "How am I doing": what you sent and what came back, by month.

Each has a slash command too, for those who like them: /apply, /scrape, /replies, /interview, /setup, and /reset to go back to a blank profile after you confirm.

## Privacy

Everything stays in this folder and in your own Claude account. The control page is private to you, and only you can write to it. Reading your Gmail is read only by this folder's rule: the connector could send, so Claude is told never to, and the mail step refuses to run unless its settings say read only, no sending and no drafting. Nothing is put online unless you ask. Your profile, your list and your built files are yours: keep the folder out of any public place. You can make a kit of your own for a friend, with your name, contacts and history taken out and checked: ask "make a kit for a friend".

## The terminal way, for those who prefer it

Everything above works from a terminal too, with Claude Code installed as https://code.claude.com/docs/en/quickstart says. In the folder, run `claude`, then type `/setup`. Setup installs its own tools either way. Once it has, run `. scripts/kit_path.sh` in each new terminal window you use for the kit, so `python3` is the kit's own Python. On Windows, use Git Bash, which comes with Git for Windows. Then, to make a kit for a friend: `python3 scripts/export_kit.py build <folder> --zip`. To check the install: `python3 -m unittest discover -s tests -t .`. Timers need the Claude app, since only its scheduled tasks run in this folder on your computer without a session open.

## Credits

- Built on [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) by Mads Lorentzen, MIT License: see [LICENSE](LICENSE).
- The humanize pass in [09-voice.md](.claude/skills/job-application-assistant/09-voice.md) ports rules and word lists from [humanizer](https://github.com/blader/humanizer) (MIT, Siqi Chen) and [avoid-ai-writing](https://github.com/conorbronsdon/avoid-ai-writing) (MIT, Conor Bronsdon). Their notices are kept at the top of that file.
- The interview rubric follows the mock interview of [Reactive Resume](https://github.com/AmruthPillai/Reactive-Resume) (MIT, Amruth Pillai). The ATS term report follows [Resume-Matcher](https://github.com/srbhr/Resume-Matcher) (Apache-2.0) and ResumeHQ (MIT). The Workday reader is ported from [ats-scrapers](https://github.com/kalil0321/ats-scrapers) (MIT).
- Python and TeX are installed by [uv](https://github.com/astral-sh/uv) (MIT or Apache-2.0) and [TinyTeX](https://github.com/rstudio/tinytex-releases) (GPL-2). PyMuPDF (AGPL-3.0) is installed only where pdftotext is missing.
- Letters use the Lato and Raleway fonts, both under the SIL Open Font License.
- The install shape, the tiers and the lite starter prompt were shaped by a friend's Job Hunt HQ kit.
