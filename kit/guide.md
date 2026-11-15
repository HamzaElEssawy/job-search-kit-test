# Sending this kit to someone

For you, when you pass this kit to a friend. It says which file to send, how to send it, a message you can paste, what your friend needs, how a problem report reaches you, and how to make a guide page if you want one. Your friend never needs this file: README.md and Start here walk them through four steps.

## The file to send

Send one file: `job-search-kit.zip`, in the `dist` folder of your job search folder. It holds none of your data. Each time it is made, a check reads every file in it for your name, contacts and the private words in `config/me.toml` under `[kit]`, and stops if one is left.

Make it fresh before you send it: press Make a kit on your control page (Settings, The system, The kit). It runs at your press timer's next run, or in the next chat you open in your folder. The zip is replaced only when the new one passes its check, so a failed run keeps the last good kit.

Never send your own folder, or a copy of it. It holds your tracker, your profile and your messages.

## How to send it

Send it as a link, not as an email attachment. Gmail and many work mail systems refuse a zip that holds program files, and this one does. Put the zip in Google Drive, iCloud Drive, OneDrive or Dropbox, share it with "anyone with the link", and send the link. WeTransfer works too.

Your friend downloads the zip to their computer, not their phone.

## A message you can paste

> Here is the job search kit I told you about: [link]. It runs in the Claude app on a computer, not a phone, and it needs a paid Claude plan (Pro or above). Give it about an hour the first time.
>
> 1. Download the zip.
> 2. Open it. On a Mac, double-click the zip, then open the job-search-kit folder that appears beside it. On Windows, double-click the zip to look inside it, then open the job-search-kit folder in it. On Linux, right-click the zip, choose Extract, then open the job-search-kit folder that appears beside it.
> 3. Double-click Start here. It walks you through four steps, one at a time: the Claude app, putting the folder in your home folder, your CV, and opening the folder in Claude.
>
> On Windows, install Git for Windows before the Claude app: step 1 of Start here shows how. If you get stuck, type report a problem in the chat, or send me a photo of the screen.

## What your friend needs

- A Mac with macOS 13 or later, a Windows 10 or 11 PC, or a Linux computer with Ubuntu 22.04 or later or Debian 12 or later.
- A paid Claude plan of their own: Pro, Max, Ultra, Team or Enterprise. The free plan has no Code part, where the kit runs. A work account would put their job search inside their employer's account.
- About 3 GB free on a Mac and 2 GB on Windows or Linux, an internet connection, and about an hour.
- Claude installs its own tools with no password, into their home folder. The installs by hand may ask for one. On Linux, the Claude app and git need their password and an account allowed to install software. On a Mac, one box from Apple installs the developer tools: they press Install, never Get Xcode, and it may ask the Mac's password. On Windows, two installers ask a Yes, or an administrator's password on a PC they do not run.
- A work computer may block downloads from the sites the kit needs. README.md lists them under What gets installed. A personal computer is the safe choice.

## How a problem reaches you

Your friend types report a problem in a chat in the kit folder. Claude asks what happened and writes a short report: their words, their kind of computer, the day the kit was made and what is installed. Their name, contacts, home folder name, CV and profile are taken out. Claude shows it to them first. With their yes, it opens a new email in their own mail app, addressed to you, and they press Send. Nothing goes on its own.

The address is `report_to` under `[kit]` in your `config/me.toml`, written into each kit you make. It is the one place your address goes into a kit, and the private-word check lets it through only on that one line. Leave it empty and Claude shows the report for them to copy into a message to you.

A report you get names the step, what they saw, the error and the day their kit was made. When your own kit is newer than theirs, the problem may already be fixed in it.

Before Claude works at all, the report command cannot run. Then a photo of the screen is the way.

## A newer kit

A friend who set up an older kit moves into a newer one without starting again. Make the kit and send it as before. Each kit carries a list of how its files came, so the newer one tells your friend's own changes from its own. Start here says what they do, in its part A newer kit: quit the Claude app, rename the old folder job-search-kit-old, put the new kit where the old one was and open it. Setup's first screen tells them to say so if they set up an older kit, and when they do it moves their profile, applications, settings, cards, record of changes and page link into the new folder. A file they changed and the newer kit changed too keeps both changes when each changed other lines. When both changed the same line, a file of the kit's own takes the newer kit's copy, so its parts work together, and their copy waits in a folder named kept from your older kit, while one of their records stays theirs with the newer copy beside it. Claude says so once. A kit made before the list came in carries none, so its first record of changes stands in for it. The old folder is never written, and they delete it once the new one works.

A message you can paste:

> Here is a newer copy of the job search kit. Your profile, applications and page come with you, so you set nothing up again. Open Start here in the new folder and follow A newer kit, near the end. Keep your old folder until the new one works.

## Stop, or start again

README.md, under Stop, or start again, tells your friend how to stop the timers, remove their page and delete the folder. Typing /reset in their kit takes it back to a blank profile after a yes.

## A guide page, if you want one

The kit works without one: README.md and Start here walk the same four steps. A guide page built with Claude's design tools can make it friendlier.

**The screens.** One screen per step of README.md, "Step 1 of 4" to "Step 4 of 4", in its words. Each screen says what to do, what your friend will see, and one line on what to do when it looks different. Show the screen for their own system where a step differs: README.md has numbered lines for Mac, Windows and Linux in steps 1, 2 and 3, and a Mac line in step 4. Then one screen for what setup does next, the list under What happens next in step 4, and one for after setup.

**The CV analysis, before the install.** A guide page can read the CV only where its Claude parts work for your friend, and mostly they do not. On Pro, Max and Ultra, a page you share lets no one but you use its Claude parts, whether you share it by link or invite your friend by email. The exceptions: a legacy chat artifact shared with Publish, where your friend signs up and the reading counts against their own limits, and a page shared inside a Team or Enterprise organization, for the people in it. Whether a new legacy Publish artifact can still be made is not known. Otherwise the guide shows the steps only, and setup reads the CV. Where the Claude parts do work, a guide can take the CV and show the analysis at once: who their CV shows, the kinds of role they are strongest in, the gap, the roles that fit and what the CV lacks. Use the method and the file shape in [10-cv-analysis.md](templates/.claude/skills/job-application-assistant/10-cv-analysis.md), with `Made by: guide` in the header and the CV's text under `## The CV as read` at the end.

The guide hands the file over as a download named `cv_analysis.md`. Your friend drops it into the kit's `documents` folder, as step 3 of the README says. Setup finds it by its shape line, whatever the browser named it. It shows the analysis, checks every quote against the CV and every number against the quotes on its line as soon as its tools are in, drops any line that fails and says so, and then asks only what the analysis left open. A file in another shape is ignored and setup makes its own.

What a page can do here, where its Claude parts work for the viewer: it can ask Claude with text and images, and it can hand a file to the viewer, who sees a confirmation first. Whether a page can read a PDF upload itself is not documented, so the guide may need your friend to paste the CV's text, or read a Word or text file. Test it in the guide, opened by someone other than you, before relying on it.

**What stays your friend's.** The guide never asks for passwords, never installs anything and never sends anything. It keeps no CV text in the page's own data: the CV lives only in the file your friend downloads. The one install by hand (the developer tools box on a Mac, Git for Windows on Windows, git on Linux), the sign-ins and every send are theirs, and setup names each one when it comes.
