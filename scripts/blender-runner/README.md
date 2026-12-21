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

`install.sh` writes `~/Library/LaunchAgents/com.hitchcock-harness.blender-runner.plist` (with this folder's path in it)
and loads it into launchd. The runner runs as you, with the studio's Python (`studio/.venv`), else `python3`. Run it
again after you move the repo folder. Both scripts are safe to run again. Uninstalling keeps the job history
(`harness/blender-jobs/` and `harness/blender-runner.log`).

Settings › Services › **Blender runner** says whether it is running and what its last job was.

If `install.sh` says the runner wrote no heartbeat, read `harness/blender-runner.out.log`. When the repo folder is in
Documents, Desktop or iCloud Drive, macOS may keep the runner's Python out of it: allow that Python under System
Settings › Privacy & Security › Full Disk Access, or keep the repo somewhere else.

## Sending a job (from the sandbox)

```sh
python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/<script>.py -- --film <film> --res 540
python3 scripts/blender-runner/submit.py rhubarb -- -f json -o out.json line.wav
python3 scripts/blender-runner/submit.py ffprobe -- -v error -show_format clip.mp4
```

It waits for the result, prints the job's output and exits with the job's exit code. Jobs run in the repo folder, so a
relative path is from the repo folder; `submit.py` makes an absolute path under its own copy of the repo relative. When
the runner has written no heartbeat for 60 seconds, `submit.py` stops at once and says
`the Mac runner isn't running (scripts/blender-runner/install.sh)`. `submit.py -h` lists its exit codes.

## What a job may do

A job is a JSON file. The runner refuses, and never runs, anything outside these rules:

- **Three programs only:** Blender, Rhubarb and ffprobe. Blender always runs through `studio/tools/previz/blender_run.py`,
  with its slots, its memory check and its beauty lane.
- **Blender scripts must be repo files** under `studio/tools/`, checked with every link followed, so a script is always
  a file you can see in git.
- **Paths stay in the repo.** An argument that looks like a path out of the folder (it starts with `/` or `~`, or has
  `..` in it) must land inside the repo, or inside `studio/assets` (which may be a link to another disk).
- **No shell, ever.** Each job is one program and its list of arguments.
- **A time limit:** 15 minutes unless the job asks for another, an hour at most. Past it, the job and everything it
  started are stopped.
- **One job at a time**, in the order they were sent.
- **Every job is logged**, one line each in `harness/blender-runner.log`. Each job's folder in
  `harness/blender-jobs/done/` keeps the job, its result and its whole output.

## The risk, plainly

A Blender script is Python, and Python can do anything you can do on this Mac: read and change your files, and reach
the network. The rules above narrow **which** scripts run. They do not narrow **what** a script does once it runs. The
sandbox can write a new script under `studio/tools/` and then run it. Git shows that file, but only if you look.

Install the runner only while you want the sandbox to run Blender on your Mac. Check `git status` and
`harness/blender-runner.log` now and then, and run `uninstall.sh` when you are done.

## For developers

- `runner.py -h` describes the queue (`inbox/` → `running/` → `done/`, the `heartbeat` file), the job format and
  `result.json`.
- The tests are in `scripts/blender-runner-test.ts`. They use stand-in programs, a temp HOME and a stand-in `launchctl`,
  so they never touch your launchd or your home folder.
