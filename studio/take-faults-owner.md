# Take faults: the user's own

The user's own entries for the judge of a finished Blender take, on top of `take-faults.md`, whose first lines say what each line of an entry means. The app ships this file empty and never changes it again: what stands here stays through every update.

- **Who writes here:** Alma, on the user's word; never the judge or another sub-agent.
- **A new fault** gets a new id. **A correction** of an entry in `take-faults.md` is that whole entry, copied here under the same id and changed: it takes the place of the one there. **To switch an entry off**, copy it and write `never` for both "Really bad when" and "Small when".
- **"From"** holds the user's words, the date, the film, the take and the second.
- After a change, `.venv/bin/python tools/blender/judge_report.py --faults`, from the studio folder, names an entry that is not whole, and says which ones take the place of another.

The entries, from here on:
