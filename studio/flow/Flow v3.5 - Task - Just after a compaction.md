---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · Just after a compaction

Open this page as the first thing after a compaction, before you answer or act. A compaction keeps a summary and drops the rules you had read; the app gives you [[Flow v3.5 - Card]] again ([[Flow v3.5 - 0 Standing rules#What the app does for you]]), and this page brings back the rest.

## The card rules this moment needs
Rules 3, 4 and 10 of [[Flow v3.5 - Card]].

## Steps
1. **Answer the user first** if a message came in during the compaction: one line that you are back and what you are doing next.
2. **Read the card** in full. It is short; read it, do not trust the summary's version of it. Do not read [[Flow v3.5 - 0 Standing rules]] again: open a section of it only when a page names one.
3. **Find where the film stands** with the app's status command, not by re-reading the record files one by one. From the app's folder, one level above the studio:
   ```sh
   (cd .. && npx tsx scripts/film-status.ts --film <film>)
   ```
   It prints what is in the cut scene by scene, the newest takes, the cards waiting for the user and the spend. Add `--scene S5` for one scene.
4. **Read the film's `brief.md`**, above all the corrections the user gave in this thread. They hold for the rest of the thread, and the summary may have dropped some.
5. **Check the agents that were running.** Read every report that came in, with its Faults line, before you open a task page or start anything new. A job submitted before the compaction is still waited on by its agent; do not start polling it yourself. A render asked for before the compaction is told by the app's note; do not wait on it.
6. **Name the task at hand** and open its task page:
   - a redo, a retake, a pick-up: [[Flow v3.5 - Drawer - Retake]], opened with the chest (`(cd .. && npm run -s chest -- retake --film <film>)`);
   - a fight, a chase, a run: [[Flow v3.5 - Task - Fight or action scene]];
   - people talking: [[Flow v3.5 - Task - Conversation scene]];
   - a paid video about to go: [[Flow v3.5 - Task - About to send paid videos]];
   - a take that came back: [[Flow v3.5 - Task - Takes just landed]];
   - a take or a piece going into the cut, or a scene missing from it: [[Flow v3.5 - Task - Putting takes into the cut]];
   - an agent to start: [[Flow v3.5 - Task - Writing a brief for a sub-agent]];
   - 1080p, the master, delivery: [[Flow v3.5 - Task - Finishing and 1080p]];
   - titles, captions, posts: [[Flow v3.5 - Task - Release texts]];
   - a change to the script, a prompt or the scenes before any take: [[Flow v3.5 - Task - A change before any take]];
   - a film or a take on Muse Video 2: [[Flow v3.5 - Task - A film or a take on Muse Video 2]];
   - a stage with no task page: its row in [[Film Flow v3.5]].
   Then read the section of the reference note of the stage at hand that the step needs, by its heading, rather than a slice by line numbers.
7. **Check "Waiting for you".** A card whose question was settled in the chat gets its answer now.
8. **Load the tools again** that the work needs and the compaction unloaded (such as `media_upload` or `SendMessage`), by the tool search, in one call.
9. **Then carry on** with the step you were on, and say it back to the user in one line.

## What the summary must not replace
The summary is a memory of decisions, not a rule set. Where the summary and a page disagree, the page wins, except for a correction the user gave in this thread, which wins over both for the rest of the thread.
