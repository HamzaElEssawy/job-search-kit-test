# Making a guide page for the kit

For the owner who sends this kit to a friend and wants to give them an interactive guide, built with Claude's design tools. The kit works without one: its README walks the same way. A guide makes it friendlier, and it can do the first reading of the CV before the friend installs anything.

## The screens

One screen per step of README.md, "Step 1 of 5" to "Step 5 of 5", in its words. Each screen says what to do, what the friend will see, and one line on what to do when it looks different. Then one screen for what setup does next (the list under step 5), and one for after setup.

## The CV analysis, before the install

A guide can take the CV as an upload and show the friend the analysis at once: who their CV shows, their strongest lanes, the gap, the roles that fit and what the CV lacks. Use the method and the file shape in [10-cv-analysis.md](templates/.claude/skills/job-application-assistant/10-cv-analysis.md), with `Made by: guide` in the header and the CV's text under `## The CV as read` at the end.

The guide hands the file over as a download named `cv_analysis.md`. The friend drops it into the kit's `documents` folder, as step 3 of the README says. Setup finds it by its shape line, whatever the browser named it. It shows the analysis, checks every quote against the CV and every number against the quotes on its line as soon as its tools are in, drops any line that fails and says so, and then asks only what the analysis left open. A file in another shape is ignored and setup makes its own.

What a page can do here, from the artifacts runtime: it can ask Claude with text and images, and it can hand a file to the viewer, who sees a confirmation first. Whether a page can read a PDF upload itself is not documented, so the guide may need the friend to paste the CV's text, or read a Word or text file. Test it in the guide before relying on it.

## What stays the friend's

The guide never asks for passwords, never installs anything and never sends anything. It keeps no CV text in the page's own data: the CV lives only in the file the friend downloads. The one install by hand (the developer tools box on a Mac, Git for Windows on Windows, git on Linux), the sign-ins and every send are the friend's, and setup names each one when it comes. A guide shows the screen for the friend's own system where a step differs: README.md has one line for each.
