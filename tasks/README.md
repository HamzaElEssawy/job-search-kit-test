# Tasks

Open work on this system itself, one row per task. None yet.

A task runs in its own worktree, `.worktrees/<branch>`, is tested with `python3 -m unittest discover -s tests -t .`, and is merged into main only after your yes. A finished task's row leaves this list.

An agent a task spawns works in its own worktree and its brief. It never watches other Claude sessions, reads their processes or searches the Claude program, and its brief says so. What it cannot see from the folder is said as not proven.

Each row names its brief in its start line, the file that says what the task is: `Run task T1, read tasks/T1_short_name.md`. Your page shows each open task in Settings, The system, with Start, and Start runs that line in the next chat you open. A row with no brief shows with no Start.

Each brief opens with where the task stands, above its first section, so a new chat and your page read it first:

> **Where it stands, 3 Mar**
> - Done: what is built and merged.
> - Waits on you: what only you can do, or nothing.
> - Not proven: what no test or run has shown yet.
> - Next: what the next chat does.
> - Approach: how the task is done, and why.

Every chat that works on the task writes it again with that day. Your page shows these lines under the task, in their order, and a line with another name keeps its place, so each line speaks to you, in plain words, with no code, no file name and no word of Claude's work such as merge, worktree, branch, commit or suite, each in at most 60 words. The check "Each open task says where it stands" names a task with no such block, one whose files changed after its block did, one whose head keeps an old day over new lines, or a line that holds a code, names a file, uses a word of Claude's work, speaks of you as he or runs over 60 words.

| Task | What it gives you | Start line | Status |
|---|---|---|---|
