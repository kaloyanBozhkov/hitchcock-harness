---
name: studio-film
description: Make, fix, finish or release a short AI film with Film Flow (the video-driven Seedance 2.5 flow on Higgsfield): characters, voices, video elements, locations, previz, scene prompts, takes and redos, the edit in Hitchcock Harness, 1080p, music, subtitles and the release. Use it whenever a film, a take, a pick-up, a prompt for Seedance or Higgsfield, a cut, a caption or a release is mentioned, even if the word "skill" is not. Loads the rules from the studio's flow/ folder.
---

# Studio film: the rules loader

This is the film skill of this studio. If a skill named plain `film` is also listed on this machine, it belongs to another setup: never load it here.

The rules live in this studio's `flow/` folder, in one place, and nowhere else. On each invocation, use Read to load, from the studio folder, these two and nothing more:

1. `flow/Flow v3.5 - Card.md`: the ten rules that hold at every moment.
2. `flow/Film Flow v3.5.md`: the index, with the session-start list, the basics, the task pages and the moment each is opened, and a row for each stage that has no task page.

Then, before doing anything:

1. Open the task page of the moment at hand (`flow/Flow v3.5 - Task - <name>.md`), or for a redo the Retake drawer with the chest, from the app's folder (`(cd .. && npm run -s chest -- retake --film <film>)`); for a stage with no task page, its row in the index. Then read the reference note the page or the row names (`flow/Flow v3.5 - 1 … 13`, the method notes `6a` to `6d`), by the section the step needs.
2. Open `flow/Flow v3.5 - 0 Standing rules.md` only by the section a card rule, a task page or a stage's row names; never read it in full.
3. Say the stage back to the user in one line.

After a compaction, open `flow/Flow v3.5 - Task - Just after a compaction.md` first.

This file is only the entry and the pointer. If a note is missing, report the missing path instead of guessing its contents. Never write a rule into this file, into the studio's `CLAUDE.md` or into memory. A correction from the user holds for the thread and goes into the film's `brief.md`; a rule of the flow changes only on the user's word, by the corrections agent described in the standing rules ("Saving corrections"): the clean rule into the note where it lives (the card, a task page or a reference note), the user's words and the source into `flow/Film Flow v3.5 - record.md`.

The scripts the notes name are in `tools/`, the templates in `templates/`, the films in `assets/films/`. The app the films are made in is Hitchcock Harness, the folder that holds this studio; its own commands run from there.
