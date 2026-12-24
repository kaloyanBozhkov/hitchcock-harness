# The Mac's job runner

A small program on your Mac that runs Blender, Rhubarb and ffprobe jobs for an agent working in a sandbox, so you do not
have to carry runs between the sandbox and the Mac. The sandbox and the Mac share this repo folder live: the sandbox
writes a job into `harness/blender-jobs/`, the runner runs it on the Mac, and writes the result back beside it.

It is **off until you install it**, and it runs **every job automatically**: nobody confirms a batch.

## Install and uninstall

On the Mac, from the repo folder:

```sh
scripts/blender-runner/install.sh     # on: starts now and at every login
scripts/blender-runner/uninstall.sh   # off again
```

`install.sh` does these things:

- refuses unless `scripts/blender-runner/` is exactly what the last commit has, and prints that commit;
- copies the commit's `runner.py` to `~/Library/Application Support/hitchcock-harness/blender-runner/`, out of the folder
  the sandbox can write, and shows what changed against the copy installed before;
- prints the programs the runner will use. `BLENDER_BIN`, `RHUBARB_BIN` and `HARNESS_FFPROBE` are read once, now, from
  your environment or `.env.local`, and written into the plist. The runner never reads `.env.local` itself;
- when `studio/assets` is a link to another disk, shows where it leads and asks you to type `y` before jobs may use files
  there. It never allows a folder that is or holds your home folder or a system folder (`/Users`, `/Volumes`,
  `/private`, `/System`, `/Library`, `/Applications`, `/usr`, `/opt`), nor one inside `~/Library` or a hidden folder of
  your home;
- writes `~/Library/LaunchAgents/com.hitchcock-harness.blender-runner.plist` and loads it into launchd.

The runner runs as you, from your home folder, with the real program behind the `python3` on your PATH (never a pyenv
shim, never `studio/.venv`).

To reinstall after a change to `runner.py`, run this one line on the Mac, in the main checkout (the repo folder itself,
not a folder under `.claude/worktrees/`):

```sh
git switch main && git pull --ff-only && scripts/blender-runner/install.sh
```

`install.sh` installs the `runner.py` of whatever branch is checked out there, so that branch must have the new one:
`main`, once the change is merged. It prints the commit and what changed. You can switch back to another branch after,
because the runner is a copy; do not run `install.sh` again on an older branch, since that would put the older runner back.

Run `install.sh` again after you change one of those settings, move the repo folder, pull a new `runner.py` or upgrade
that Python. Both scripts are safe to run again. Uninstalling keeps the job history: `harness/blender-jobs/`, `harness/blender-runner.log`
and `~/Library/Logs/hitchcock-harness/`.

Settings › Services › **Blender runner** says whether it is running and what its last job was.

If `install.sh` says the runner wrote no heartbeat, read `~/Library/Logs/hitchcock-harness/blender-runner.out.log`.
When the repo folder is in Documents, Desktop or iCloud Drive, macOS keeps background programs out of it. **Move the
repo folder somewhere else** (for example `~/Code/`), then run `install.sh` again. Do not give Python Full Disk Access
for this: every job would then be able to read your Mail, Messages, Photos and the rest of your home folder.

## Sending a job (from the sandbox)

```sh
python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/<script>.py -- --film <film> --res 540
python3 scripts/blender-runner/submit.py rhubarb -- -f json -d line.txt line.wav
python3 scripts/blender-runner/submit.py ffprobe -- -v error -show_format clip.mp4
```

`submit.py` waits for the result, prints the job's output and exits with the job's exit code. It uses its own codes
(200 and up) for its own outcomes, each on a line starting `submit: [2xx]`. Jobs run in the repo folder, so a relative
path is from the repo folder. `submit.py` makes an absolute path under its own copy of the repo relative.

When the runner has written no heartbeat for 60 seconds, `submit.py` stops at once and says
`the Mac runner isn't running (scripts/blender-runner/install.sh)`. `submit.py -h` lists its codes.

### From a git worktree

Stories that run in parallel each have a git worktree of their own in `.claude/worktrees/<name>/`. Run the worktree's own
`submit.py`, the same way:

- It finds the main checkout's queue. There is one runner and one queue, so jobs of all the worktrees and of the main
  checkout run one at a time, in the order they were sent. With several stories at work, give a longer `--wait`.
- The job runs in the worktree, with the worktree's last commit. Commit `studio/tools/` there first. Relative paths are
  from the worktree's folder.
- The worktree's branch needs this `submit.py`. An older one finds no heartbeat and exits 200: merge `main` into the branch.
- The folder's name may have only letters, digits and `. _ -`, at most 64 of them (so not `feature+foo`).
- Do not rename one with `git worktree move`: git keeps its record under the old name, and the runner then refuses its
  jobs ("the repo's .git has no such worktree"). Make a new worktree instead.
- When the worktree has no branch checked out, its commit must be on some branch or tag of the repo.
- Only worktrees directly in the main checkout's `.claude/worktrees/` count. In one anywhere else, `submit.py` exits 200.
- When the runner on the Mac is from before worktrees, `submit.py` sends nothing, exits 206 and says to run `install.sh`
  again. An older runner refuses such a job too, as an unknown tool: it never runs it on the main checkout instead.

What a worktree does not have, because git ignores it:

| only in the main checkout | in a worktree's job |
|---|---|
| `studio/assets/` (films, the library) | Not there, and the main checkout's is refused. Copy the film the job needs into the worktree's `studio/scratch.nosync/`. Library styles and models are not found, only the shipped ones. When `studio/assets` is a link to another disk you allowed at install, a job may name files there by their path on the Mac. |
| `studio/.venv/`, `node_modules/`, `.env.local` | Not needed: a job uses Blender's own Python and the runner's. |
| `studio/scratch.nosync/previz-blender/` (render slots, the memory check, `blender-runs.log`) | The main checkout's are used, so every checkout shares the same slots, beauty lane and memory check. |

Do not run `git worktree prune` on the Mac. The worktrees are made in the sandbox, where the repo has another path, so
git on the Mac takes them for deleted ones and would drop its record of every one that is not locked.

## What a job may do

A job is a JSON file. The runner refuses, and never runs, anything outside these rules. A refusal names the rule it
broke, never the job's value.

- **Three programs only:** Blender, Rhubarb and ffprobe. They come from the settings `install.sh` fixed, or the PATH
  it set. A program inside the repo, or one not named after its tool, is refused.
- **Blender always runs through `studio/tools/previz/blender_run.py`,** with its slots, its memory check and its beauty
  lane. A job may not pick the fast lane: its flags and `build_location.py` are refused.
- **Everything under `studio/tools/` must be the last commit's,** byte for byte, before any Blender job runs: the
  script, `blender_run.py` and every module they can import. A changed, added or missing file, or one git is told to
  skip (`assume-unchanged`, `skip-worktree`), refuses the job. This is a tripwire, not a wall: it makes an
  ordinary change show up in `git log`, but a determined sandbox can swap a file after the check and back again, or
  rewrite history, because it can write the repo and `.git`. The runner reads the commit's id once, checks against that id and logs it, so
  a branch moved for a moment still leaves the id that ran in `harness/blender-runner.log`. `.git` must be a real folder
  with no `commondir` file (that sends git to another repo). Git runs with every setting off that could start a program
  (its fsmonitor, hooks, credential and signature programs, and fetching). The runner hashes the commit, its folders and
  its files itself, so replaced or rewritten objects in `.git` are refused. Blender keeps
  its compiled Python files in `~/Library/Caches/hitchcock-harness/pycache`, so a `.pyc` in a `__pycache__` folder is
  never loaded; any other file in one refuses the job.
- **ffprobe and Rhubarb take only the flags on their lists.** No output file (`-o`), no forced format (ffprobe's
  `-f`), no `-report` or `-protocol_whitelist`, and nothing that names `lavfi`. ffprobe always runs with
  `-protocol_whitelist file` and a `-format_whitelist` of the formats a film uses.
- **Files stay in the repo.** Each file argument is resolved, with every link followed, and must land inside the repo,
  or inside the real place of `studio/assets` you allowed at install. The program gets the resolved path. A URL or
  protocol (`file:`, `concat:` and the like) is refused. A program inside either place is refused.
- **A worktree's job obeys all of these rules in its own worktree.** The worktree must be a real folder in
  `.claude/worktrees/`, with no link on the way, and the repo's `.git` must have it on record for that place. The runner
  does not follow the paths git wrote (they are the sandbox's): it finds both folders by the worktree's name, reads the
  worktree's branch itself, and looks that up in the repo's own `.git`. `studio/tools/` must be that worktree's last commit, and file arguments must stay in that worktree,
  or in the `studio/assets` you allowed when that is a place of its own. The main checkout and the other worktrees are
  refused.
- **No shell, ever.** Each job is one program and its list of arguments.
- **Limits:**
  - A job file is at most 256 KB, with at most 256 arguments of 4096 characters each.
  - A job gets 15 minutes unless it asks for another time limit, and an hour at most.
  - Past its limit, the job's process group is stopped. This is best effort: a process that starts a group of its own
    escapes it.
  - At most 50 jobs wait; more are refused.
  - `done/` keeps the newest 200 jobs.
- **One job at a time**, in the order they were sent.
- **Every job is logged**, one line each in `harness/blender-runner.log`: a Blender job with the `commit` it ran, and a
  worktree's job with its `worktree`.
- **The queue never follows a link.** Its files are created anew and read only when they are regular files. Its
  folders must be real folders; when they are not, the runner says so in its own log and waits.

## The risk, plainly

A Blender script is Python, and Python can do anything you can do on this Mac: read and change your files, and reach
the network. The rules above narrow **which** files run. They do not narrow **what** they do once they run.

The sandbox can change any file in the repo, `.git` included, so it can also commit a change to `blender_run.py`, a
scene script or the kit they import. Requiring the last commit makes that change show up in `git log`. It does not
stop it.

ffprobe reads media files from the repo; its whitelists keep it to local files of the usual formats.

Install the runner only while you want the sandbox to run Blender on your Mac, and run `uninstall.sh` when you are done.
Now and then, look at what it ran:

- `harness/blender-runner.log` names each Blender job's `commit`, and the `worktree` a job came from (a line without one is
  the main checkout's). `git show <commit>` shows that commit.
- `git log --all` shows the commits of every branch, the worktrees' too. A `commit` of the log that is not in it was
  taken away after it ran: ask why.
- `git status` shows changes in the main checkout only, never those in a worktree.

## For developers

- `runner.py -h` describes the queue (`inbox/` → `running/` → `done/`, the `heartbeat` file), the job format,
  `result.json` and the rules.
- The tests are in `scripts/blender-runner-test.ts`. They use stand-in programs, a temp HOME and a stand-in `launchctl`,
  so they never touch your launchd or your home folder.
