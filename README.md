# Job search kit

Your own job search assistant, in the Claude app on your computer: a Mac, a Windows PC or a Linux computer. You give it a job link. It judges the role against your profile, tailors a two-page CV, writes the letter and the messages, checks every claim against what is true about you, and keeps every application in one list. A private page shows what is worth applying to, what waits on you and what Claude is doing. Nothing is sent, submitted or scheduled without your yes.

Four steps get you there. After step 4, Claude leads you in the chat. Each step ends with what you will see, so you know it worked.

## What you need

- **A computer**, not a phone or a tablet: a Mac with macOS 13 or later, a Windows 10 or 11 PC, or a Linux computer with Ubuntu 22.04 or Debian 12 or later. To see yours: on a Mac, open the Apple menu and choose About This Mac. On Windows, open Settings, System, About, and read Windows specifications. On Linux, open Settings, then About, or System, then About.
- **A paid Claude plan**: Pro, Max, Ultra, Team or Enterprise. The free plan does not include the Code part of the Claude app, where this kit runs. Use your own plan on your own computer: a work account would put your job search inside your employer's account. Pro, the $20 plan, includes it. The part named On the $20 plan, after step 4, says how its usage works.
- **Your CV**, as a PDF or a Word file.
- **About an hour** and an internet connection. You can stop at any point and go on later.
- **Free disk space:** about 2 GB, or about 3 GB on a Mac.

What gets installed, and why, is listed near the end, under What gets installed.

## Step 1 of 4: Get the Claude app

What you do depends on your computer.

**Mac:**

1. Open https://claude.com/download and download Claude for Mac.
2. Open the file you downloaded and drag Claude onto Applications.
3. Open Claude from your Applications folder. If your Mac asks whether to open an app from the internet, press Open.
4. Sign in.

**Windows:**

1. Open Settings, System, About. If System type says ARM-based processor, choose ARM64 wherever a download below offers it.
2. If Windows says it only allows apps from the Microsoft Store, your PC is in S mode. You can leave it for free in Settings, System, Activation. On Windows 10 it is Settings, Update and Security, Activation.
3. Install Git for Windows first. Claude runs its steps through it on Windows, and it keeps a record of every change, so anything can be undone. Open https://git-scm.com/download/win and press Click here to download.
4. Open the file. Windows asks whether an app from Johannes Schindelin may make changes. That is the name behind Git for Windows, so say Yes.
5. Press Next on every screen and leave each choice as it is. Then press Install, then Finish.
6. Open https://claude.com/download and choose Windows. Skip the Microsoft Store button.
7. Open the file you downloaded. Say Yes when Windows asks whether Anthropic may make changes.
8. Open Claude from the Start menu and sign in.
9. Was Claude open before Git went in? Then quit it fully and open it again, as the Windows line under If something goes wrong says.

**Linux:**

1. Check your system. The Claude app is a beta for Ubuntu 22.04 or later and Debian 12 or later. Fedora, Arch and other systems have no Claude app yet: use the terminal way at the end.
2. Open the Terminal app with Ctrl, Alt and T.
3. Open https://code.claude.com/docs/en/desktop-linux. Copy only the lines under its Install heading, one box at a time. The rest of that page is for updating and removing the app.
4. Paste each box into the Terminal with Ctrl, Shift and V, and press Enter.
5. When it asks for your password, type it and press Enter. Nothing shows while you type, which is normal. If it says you are not in the sudoers file, your account cannot install software: ask whoever set up the computer.
6. When it asks Do you want to continue? [Y/n], press Enter.
7. Install git the same way, with the line `sudo apt install git`, and press Enter.
8. Open Claude from your apps and sign in.

You will see the Claude app, signed in, with Code near the top of its side bar.

## Step 2 of 4: Put this folder in your home folder

Your home folder is the one with your name. Keep the kit out of the Desktop, Documents and Downloads. The Desktop and Documents may be copied to iCloud or OneDrive, which upsets the kit's record of changes, and Downloads often gets cleaned out. Do one line at a time.

Set up an older kit before? Rename its folder first, as A newer kit near the end says, so the new one never replaces it.

**Mac:**

1. Click the Finder icon in the Dock, the blue and white face. Finder's own menus now show at the top of your screen.
2. Press Downloads in the side bar of the Finder window.
3. Double-click the zip. A folder named job-search-kit appears beside it. If that folder is there already, skip this line.
4. Click job-search-kit once, then press Command and C.
5. At the top of the screen, open Go and choose Home. The window now shows your home folder.
6. Press Command, Option and V. job-search-kit moves into your home folder.
7. Double-click that job-search-kit folder.
8. Double-click Start here inside it. It opens again in your browser, from its new place.

**Windows:**

1. Open File Explorer, the yellow folder on the taskbar.
2. Press Downloads on the left.
3. Right-click the zip and choose Extract All. Double-clicking it only shows what is inside.
4. In the box that opens, click at the very end of the text under Files will be extracted to this folder, such as `C:\Users\Sam\Downloads\job-search-kit`.
5. Delete `\Downloads\job-search-kit`, so the text ends at your home folder, such as `C:\Users\Sam`. That folder is often your name, or the start of your email.
6. Press Extract. A window opens on your home folder, with job-search-kit in it.
7. Double-click job-search-kit.
8. Double-click Start here inside it. It opens again in your browser, from its new place.

**Linux:**

1. Open Files and press Downloads in the side bar.
2. Right-click the zip and choose Extract. A folder named job-search-kit appears beside it. If that folder is there already, skip this line.
3. Drag the job-search-kit folder onto Home in the side bar.
4. Press Home in the side bar.
5. Double-click job-search-kit.
6. Double-click Start here inside it. It opens again in your browser, from its new place.

You will see a folder named job-search-kit in your home folder, with a file named Start here inside it. If you find one job-search-kit folder inside another, the inner one, with Start here in it, is the kit.

## Step 3 of 4: Add your CV

Copy your CV, a PDF or a Word file, into the cv folder inside documents. Do one line at a time.

**Mac:**

1. In Finder, find your CV and click it once.
2. Press Command and C.
3. Open job-search-kit in your home folder, then documents, then cv.
4. Press Command and V. A copy of your CV goes in, and your CV stays where it was.

**Windows:**

1. In File Explorer, find your CV and click it once.
2. Press Ctrl and C.
3. Open job-search-kit in your home folder, then documents, then cv.
4. Press Ctrl and V. A copy of your CV goes in, and your CV stays where it was.

**Linux:**

1. In Files, find your CV and click it once.
2. Press Ctrl and C.
3. Open job-search-kit in your home folder, then documents, then cv.
4. Press Ctrl and V. A copy of your CV goes in, and your CV stays where it was.

Use the cv folder inside documents. The cv folder at the top of job-search-kit is Claude's own. If you have them, a LinkedIn profile saved as a PDF goes into linkedin, diplomas into diplomas and reference letters into references, the same way. Only the CV is needed. If a guide page gave you a file named cv_analysis, put it into documents too.

No time for this now? Skip it. In step 4 Claude asks for your CV, and you can drop it into the chat there.

You will see your CV inside the cv folder that sits in documents. On Windows and Linux a small file named .gitkeep sits there too: the kit needs it, so leave it.

## Step 4 of 4: Open the folder in Claude and press Enter

**The quick way.** Double-click Start here in the job-search-kit folder in your home folder, near the end of its list. It opens in your browser, with a button named Open in Claude in this step. The first time, a browser may show its own welcome screens first: press Continue or close them.

1. Press Open in Claude.
2. Your browser asks whether this page may open Claude. Press Open, Allow or Open link, whichever it shows.
3. Claude asks whether to open the folder and whether you trust it. Say yes to both.
4. Claude opens with set me up already typed. Check that job-search-kit is named under the message box.
5. Press the Enter key on your keyboard.

If Claude asks you to sign in first, sign in, then press Open in Claude again.

**Nothing opened?** Or is another folder named under the message box? Then do it by hand, in the Claude app:

1. Press Code, near the top of the side bar. If you see only icons, hold the mouse over them to read their names.
2. Under the message box, press the button that says where Claude works, and choose the first entry under Local.
3. Press the folder button beside it, then Open folder, and choose job-search-kit in your home folder. On a Mac, press Command, Shift and H in the box that opens to reach your home folder. On Windows, click the bar at the top of the box, type %USERPROFILE% and press Enter.
4. The app asks whether you trust this folder. Say yes. It lists the kit's own steps, such as the ones that build your CV, and trusting them spares you most of the "Allow?" questions.
5. Type set me up and press Enter.

If those buttons sit above the message box, your app is an older version. They work the same.

You will see job-search-kit named under the message box, and Claude's first answer, which starts setup.

On a Mac, a box may open now or later in setup, saying that a command needs the command line developer tools. Press Install, never Get Xcode, then Agree. It takes a few minutes. These tools keep the record of every change. The box can hide behind the Claude window: press Command and Tab to find it.

**What happens next.** From here Claude leads, one screen at a time. It takes about 45 minutes, most of it your answers.

- **It reads your CV first** and shows you what it sees: who your CV shows, the kinds of role you are strongest in, the gap, the roles that fit and what your CV lacks. You say whether it reads you right. If you set up an older copy of this kit before, say so when it greets you, and it moves your things over instead.
- **It installs its tools by itself** while you talk, in your own home folder, with no password, except one line on some Linux computers, which Claude gives you. On a Mac, this is when the developer tools box above opens, if it has not yet.
- **It asks only what your CV does not say**, in plain questions you answer in your own words. About 15 minutes. You can skip any question.
- **It shows one summary** and writes nothing to your profile until you say yes.
- **It asks before some of its steps.** The app may ask "Allow?" before a step. Claude says first what each one is for. For its own steps in this folder, choose the answer that allows it. Once, just before it writes your profile, the app asks to allow changes to this folder's settings: choose the answer that allows it for this chat.
- **It builds your CV and your private page**, and gives you the page's link. When the app asks where links open, choose your usual browser. Sign in to Claude there with the same account, then bookmark the page.
- **It offers one timer**, the press timer, twice a day or every three hours, and makes it only after your yes. The other jobs ride on it. Each run uses some of your plan. A short Claude run when nothing waits. A run that carries a press, Read my mail or the weekly read lasts as long as that work.
- **Two optional steps**, each with its why: reading the replies in your Gmail, and letting Claude fill application forms in Chrome.

If Claude says you have reached a usage limit, wait until the time it names, then type go on in the same chat. A new chat in the folder goes on where setup stopped too, and asks nothing you already answered. The part named On the $20 plan, just below, says more.

You will see one line at the end: what waits on you, as Home on your page says it, and your page's link.

## On the $20 plan

Pro costs $20 a month and includes the Code part of the Claude app, where the kit runs. Setup and your daily chats share one usage limit with everything else you do in Claude, in the app and on the web. No one has measured yet how much of the plan setup takes.

- **Where you see it:** in Claude, open Settings, then Usage. One bar shows the current five hours. One shows the week.
- **Two limits you can see:** the five-hour one starts with your first message and resets five hours later. The weekly one resets at a fixed time each week.
- **When a limit is reached:** setup pauses. Wait until the time Claude names. Then type go on in the same chat, and setup goes on where it stopped. A new chat in the folder does the same, and asks nothing you already answered. If you turned on usage credits, Claude goes on at paid rates instead of pausing.
- **Paid extra usage:** if Claude offers to go on with usage credits or API credits, say no. Both are paid, on top of your plan. Waiting costs nothing.
- **To use less:** start a new chat for each day's work, as Every day after setup says. A long chat sends more with each message.

## Every day after setup

Open the Claude app and press Code. Start a new chat with + New in the side bar, check that job-search-kit is named under the message box, and type anything. Claude first applies what you saved on your page and runs what you pressed, then says what it did. An old chat in the folder works too, but a new one uses less of your plan.

To apply to a job, drop its link in the box on Home and press Build it, or paste the link in the chat. Look at the CV and the letter it made, then send them yourself or ask Claude to fill the form in Chrome. You always press the last send.

Your page has a daily cap on Claude's runs. It counts the Claude runs you press, Read my mail and the weekly read. A press over the cap waits for the next day. See it or change it in Settings, then Controls, as Claude runs a day.

## Change anything after setup

- Your page has a Profile tab and a Settings tab. Most changes start there.
- **A fact about you, your name and contacts among them:** open Profile, find the line, press Correct this, type the right words and press Save.
- **What Claude looks for:** open Settings, then Controls. Titles, Places and Values are there. Titles and Places change what Find roles brings in, from the press Find roles now or from the press timer's first run each day.
- **Where Claude looks:** Settings, then Controls, then Finding roles. Company job boards are the public job pages of the companies on Claude's list, read with no sign-in, from the press Find roles now or from the press timer's first run each day. Workday boards are the job pages of companies that hire through Workday, often large ones. Their roles come to your page only while that switch is on. Boards you sign in to are the job boards you use that need you signed in, such as the job search of LinkedIn. They need your Chrome, so Claude searches them only when you press Look on every channel there, which reads your LinkedIn saved list too and runs the web search. The saved list also has its own press there.
- **Every other setting:** Settings, then The system, then Every switch.
- **When it takes effect:** a change you save shows Saved, waiting for Claude. The next chat you open in the folder applies it, and a change to your facts waits for your yes in that chat. Reload your page after that chat: the change shows Applied, with its day.
- **Your CV header:** open Profile, then Where you stand, then CV headers. Press Fill this in beside the one to change, or Correct this once it is filled in, write the place, then the phone, and press Save. Your facts hold your CV headers too, so the next chat you open in the folder shows the change and asks your yes once.
- **A new story or a writing sample:** open Profile, then Facts and stories, press Add one beside A new story or Writing samples, write it and press Save. It goes in as you wrote it. A CV or a letter tells a new story once your facts hold it.
- **The kinds of role you want and their order:** open Settings, then Agents, then Judge, and open Teach it. Pick Gates, kinds of role and scores. Gates are what holds a role back from a build: a sector your values set to Ask me first or Never, and a language the posting requires that you do not speak. Say in your words what should change and press Save. The next chat you open in the folder makes the change and shows it to you. The Titles box under Controls changes which new roles Claude finds.
- **When a timer runs:** in the Claude app, press Code, then Scheduled in the side bar. If you do not see Scheduled, look under More, or for Routines, the older name of Scheduled. Open the timer to change its time or pause it.

## If something goes wrong

| What you see | What to do |
|---|---|
| The app asks you to upgrade when you press Code | The kit needs a paid plan, Pro or higher. |
| Claude answers, but does not start setup | Another folder is named under the message box. Open job-search-kit, as step 4 says, and type set me up again. |
| On Windows, Claude says it cannot run its steps, or that sh is missing | Install Git for Windows, as step 1 says. Then quit Claude fully: press the small up arrow near the clock, right-click the Claude icon and choose Quit. Open Claude again, press Code, open job-search-kit again and type go on. |
| On a Mac, a box about developer tools | Press Install, never Get Xcode, then Agree. Press Command and Tab if you cannot see it. |
| A usage limit is reached | Wait until the time Claude names, then type go on in the same chat. The part named On the $20 plan says more. |
| "Allow?" again and again | Claude says first what each step is for. For its own steps in this folder, choose the answer that always allows it. |
| Your page opens inside the Claude app | In the browser pane inside the app, open its menu, the three dots, and turn off Open links in built-in browser. Or hold Command on a Mac, or Ctrl on Windows, when you click the link. Then sign in to Claude in your browser and bookmark the page. |
| A timer did not run | Timers run only while the Claude app is open and the computer is awake, and closing a laptop puts it to sleep. Turn on Keep computer awake in the app's Settings. Code, then Scheduled, lists each run, and a run that waits on an "Allow?" waits for you to open it and allow it. A missed run comes once when the app opens or the computer wakes. On Windows and Linux, timers have not been tried with this kit yet. If one never runs there, press the same job on your page, or open a chat in the folder and type anything, and Claude does it then. Then type report a problem, so the person who made this kit hears of it. |
| Anything else | Type report a problem in the chat. |

## Report a problem

In a chat in this folder, type report a problem. Claude asks what happened, then writes a short report: your words, your kind of computer, the day the kit was made and what is installed. Your name, your contacts, your CV, your profile and your page stay out of it. Claude shows it to you first. With your yes, it opens a new email to the person who made this kit, in your own mail app, and you press Send. Claude never sends it.

Stuck before Claude works at all? Send the person who made this kit a message, with a photo of the screen.

## How the control page works

It has six tabs: Home, Applications, Interviews, Profile, Insights and Settings. On Home you drop a new role's link to judge or build, and see your next steps as one list, one button each, beside what Claude is working on. A call only you make is a plain question with two answers. Applications holds every role by stage, each with its whole record. Interviews holds each interview with a box for what you received or how it went, which Prepare me and Debrief take to your next chat. Insights holds the weekly findings, each with its own step, and what got replies. Settings holds your controls, the agents and their timers, the setup steps, the improvements, your decisions, your rules and the system. A press is saved on the page and waits there. The next chat you open in this folder applies what you saved, runs what you pressed, and updates the page. If you said yes to the press timer, your presses also run with no chat open. The page tells you which of the two applies to each press.

## What works where

Your page says the same in Settings, The system, What works where.

- Any chat you open in your job search folder runs what you press and save, except what the next two lines name.
- Needs a chat in the Code tab of the Claude app: making a timer, with Set it up for me. Whether a chat there can change or pause a timer is not proven yet.
- Needs Chrome open: Look in my LinkedIn saved list, Look on every channel and Send in Chrome.
- A timer runs only while the Claude app is open and the computer awake.
- A task or an improvement runs in the next chat you open, never on a timer, since it changes the files of your system.
- A change to your facts or to a part waits for your yes in a chat.

## What gets installed

| What | Why | Who puts it there | Asks for |
|---|---|---|---|
| The Claude app | Where the kit runs | You, in step 1 | A Yes on Windows. Your password on Linux |
| Git for Windows, on Windows only | Claude runs its steps through it, and it keeps the record of changes | You, in step 1. About 65 MB | A Yes |
| The command line developer tools, on a Mac only | They keep the record of changes, so anything can be undone | You press Install in a box. About 1.3 GB on disk | Maybe your Mac's password |
| git, on Linux only | It keeps the record of changes | You, in step 1 | Your password |
| uv, Python 3.12 and two Python libraries | They run the kit's own programs, keep your list of applications and read PDFs | Claude, by itself | Nothing |
| TinyTeX | It turns your CV and letters into PDFs | Claude, by itself | Nothing |
| perl, on Linux only, when it is missing | TinyTeX needs it | You, with one line Claude gives you | Your password |
| Chrome and Claude in Chrome, optional | Claude fills application forms you approve | You, later, if you want it | A sign-in |
| The link to your Gmail, optional | Claude reads the replies to your applications, and only reads | You, later, if you want it | A Google sign-in |

What Claude installs by itself goes into one folder inside your home folder, with no password and no change to the rest of your computer. On a Windows PC whose user folder name has a space or an accent, TeX goes into a shared folder of the PC instead, as TeX's own installer does. That is about 180 MB to download and half a gigabyte on disk on a Mac or Linux, and about 350 MB and 700 MB on Windows. It downloads from astral.sh, github.com and githubusercontent.com, pypi.org and files.pythonhosted.org, yihui.org, and ctan.org, which passes each download to a nearby mirror. A work laptop may block some of these or ask for an administrator: use your own computer.

## Three ways to run it

| Way | You get | You give up |
|---|---|---|
| **Full**: the Claude app, Claude in Chrome and timers | Everything: judging, building, Claude's checks on each CV and letter, your list of applications, the control page, the job board search, forms filled in Chrome, replies read from your mail, timers | Nothing |
| **Without Chrome** | Judging, building, review, your list, the control page, timers | Claude fills no forms. You send what was built |
| **Lite**: a claude.ai Project, no install, on any plan | Judging, CV tailoring, letters, messages and interview prep from one prompt: [starter-prompt.md](starter-prompt.md) | No list, no control page, no board search, no forms, no timers |

## Useful things to say

Most of these are a press on your page. The press comes first, then the words that do the same in a chat.

- **Apply to a role:** drop its link in the box on Home and press Build it. Or paste the link in a chat and say apply to this. Several links build several roles.
- **New roles from your LinkedIn saved list:** press Look in my LinkedIn saved list. It sits under Finding roles in Settings, then Controls, over the list in Applications, To decide, and under More in the box on Home. It needs Chrome open.
- **New roles from every channel:** press Look on every channel. It sits under Finding roles in Settings, then Controls, and over the list in Applications, To decide. It needs Chrome open. It reads your LinkedIn saved list and the boards you sign in to, and runs the web search. It only reads, and changes nothing you saved on a site.
- **Read your mail:** press Read my mail now on the Gmail card while that card is open, or Run it now under Read my mail in Settings, then Agents. Claude only reads, and logs rejections, invitations and receipts.
- **An interview:** once it is booked, press Prepare me on it in Interviews, and Debrief after it. Or say prepare me for, and the company, and drill me to practise.
- **Change one part of your settings:** Settings, then Controls. Or say change my places, change my values, or another part.
- **How you are doing:** Insights holds what got replies. Or say how am I doing, for what you sent and what came back, by month.
- **A problem:** say report a problem in a chat, as Report a problem above says.

## Privacy

Everything stays in this folder and in your own Claude account. The control page is private to you, and only you can write to it. Reading your Gmail is read only by this folder's rule: the link to Gmail could send, so Claude is told never to, and the mail step refuses to run unless its settings say read only, no sending and no drafting. A problem report holds none of your details, and you send it yourself. Nothing is put online unless you ask. Your profile, your list and your built files are yours: keep the folder out of any public place. You can make a kit of your own for a friend, with your name, contacts and history taken out and checked: ask "make a kit for a friend".

## A newer kit

When the person who sent you this kit sends you a newer one, you move into it and keep everything: your profile, your applications, your settings and your page at its same link. Nothing is set up again.

1. Quit the Claude app, so nothing runs in your kit while it moves.
2. Rename your job-search-kit folder to job-search-kit-old. Click it once, then press Enter on a Mac or F2 on Windows, or right-click it and choose Rename on Linux. Write the new name and press Enter.
3. Put the newer kit where the old one was, as Step 2 says. It is a new job-search-kit folder in the same place.
4. Open it in Claude and press Enter, as Step 4 says. Claude's first screen says to tell it if you set up an older kit before. Say so. Claude finds job-search-kit-old beside it, moves your records into the new folder, puts your page up again at its same link and says in a line what came over. A file that you changed, and that the newer kit changed too, keeps both changes when you each changed other lines, and Claude names it. When you both changed the same line, a file of the kit's own takes the newer kit's copy, so its parts work together, and your copy waits in a folder named kept from your older kit. One of your records stays yours, and the newer copy waits beside it. Claude says so.
5. Keep job-search-kit-old until the new folder has worked for a few days. Then delete it.

## Stop, or start again

- **Start your profile over:** type /reset. Claude asks what to clear, your profile, your documents or both, lists it, and asks you to type that word again.
- **Stop a timer:** in the Claude app, press Code, then Scheduled, or More, then Scheduled, or Routines in an older app. Open the timer and pause or delete it.
- **Remove it all:** first take out of documents anything you want to keep. Then type remove it all in a chat in the folder: Claude lists what goes, asks once, deletes your page and removes the tools it installed. Then stop your timers, as above, and delete the job-search-kit folder. The Mac's developer tools stay, and are harmless. On Linux, the app goes with the line `sudo apt remove claude-desktop`.

## The terminal way, for those who prefer it

Everything above works from a terminal too, with Claude Code installed as https://code.claude.com/docs/en/quickstart says. In the folder, run `claude`, then type `/setup`. Setup installs its own tools either way. Once it has, run `. scripts/kit_path.sh` in each new terminal window you use for the kit, so `python3` is the kit's own Python. On Windows, use Git Bash, which comes with Git for Windows. Then, to make a kit for a friend: `python3 scripts/export_kit.py build <folder> --zip`. To check the install: `python3 -m unittest discover -s tests -t .`, which takes about four minutes. Timers need the Claude app, since only its scheduled tasks run in this folder on your computer without a session open. Each of the useful things to say has a slash command too: /apply, /scrape, /replies, /interview, /setup, /report, and /reset to go back to a blank profile after you confirm. /scrape is the search Look on every channel runs, and it opens your Chrome.

## Credits

- Built on [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) by Mads Lorentzen, MIT License: see [LICENSE](LICENSE).
- The humanize pass in [09-voice.md](.claude/skills/job-application-assistant/09-voice.md) ports rules and word lists from [humanizer](https://github.com/blader/humanizer) (MIT, Siqi Chen) and [avoid-ai-writing](https://github.com/conorbronsdon/avoid-ai-writing) (MIT, Conor Bronsdon). Their notices are kept at the top of that file.
- The interview rubric follows the mock interview of [Reactive Resume](https://github.com/AmruthPillai/Reactive-Resume) (MIT, Amruth Pillai). The report of the words a job site's filter looks for follows [Resume-Matcher](https://github.com/srbhr/Resume-Matcher) (Apache-2.0) and ResumeHQ (MIT). The Workday reader is ported from [ats-scrapers](https://github.com/kalil0321/ats-scrapers) (MIT).
- Python and TeX, which makes the PDFs, are installed by [uv](https://github.com/astral-sh/uv) (MIT or Apache-2.0) and [TinyTeX](https://github.com/rstudio/tinytex-releases) (GPL-2). PyMuPDF (AGPL-3.0) is installed only on a computer with no other PDF reader for it.
- Letters use the Lato and Raleway fonts, both under the SIL Open Font License.
- The install shape, the tiers and the lite starter prompt were shaped by a friend's Job Hunt HQ kit.
