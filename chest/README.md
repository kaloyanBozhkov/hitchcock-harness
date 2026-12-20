# The chest

One short list of everything Alma can do, so she finds the right way to do a thing without knowing which page names it. Her abilities live in six places (the flow's notes in studio/flow, the app's `recipes/`, each film's files, the kit's Python tools, the app's `scripts/`, outside services); those places stay as they are. The chest is built each time from small pages that describe the tools, and is never written by hand twice.

Three levels, two hops at most: the **chest** (its drawers, one line each), a **drawer** (its few common rules, then its tools one line each, the default first), a **tool** (one page).

## Where the pages are

- Every `*.md` directly in the live flow folder (studio/flow, or the folder the flow setting names): tools about making films.
- Every `*.md` in this folder and its subfolders: tools about the app itself (its scripts, its actions).

A file is a chest page only when its front matter (the YAML between `---` lines at the top) has `chest_drawer:` (a drawer) or both `chest:` and `tool:` (a tool). Every other note is ignored, whatever else its front matter says (a flow note's `status: live` means something else).

## A drawer page

```
---
chest_drawer: retake
name: Retake
when: The user asks to redo, fix or change a shot or a word that already has a take
order: 60
default: continue-4s
---
(the few rules that hold for every tool of the drawer; short)
```

- `chest_drawer` (required): the drawer's id, lowercase letters, digits and hyphens.
- `name` (required): the drawer's name as shown.
- `when` (required): the asks it is for, in one line; the chest shows it beside the name.
- `order`: a number; the chest lists drawers by it, then by name.
- `default`: the id of the tool used when nothing else fits; it must name a tool of the drawer.
- `uses`: the sections of other notes the drawer pulls in (see "Pulling in a section" below).

## A tool page

```
---
chest: retake
tool: continue-4s
name: Continue from the last 4 seconds
kind: method
does: Remakes a shot from the 4 seconds before it, cut to cut
good_for:
  - A shot whose acting or staging is wrong
not_for:
  - A single wrong word
needs:
  - The take's file
cost: About 15 credits for a 4 s shot at 480p
go: A redo go
status: default
seen_on: Seedance 2.5, The Lighthouse, 2026
models: [seedance-2.5]
---
## Steps
## How to check
## Evidence
```

- `chest` (required): the id of the drawer it belongs to (that drawer needs its own page).
- `tool` (required): the tool's id, unique in its drawer.
- `name` (required): the tool's name as shown.
- `kind` (required): `method` (a way of working), `script` (a command) or `app-action` (something done in the app).
- `does` (required): what it does, in one line.
- `good_for` (required, at least one): what it is good for, a list.
- `not_for`: what it is not for, a list.
- `needs`: what must be there before it is used, a list.
- `cost`: what it costs (credits, money, time).
- `go`: whose yes it needs before it runs.
- `status` (required): `default` (the one to use when nothing else fits), `proven` (worked on a real film), `tried` (used on a real film, not yet proven), `untried` (an idea not yet tried) or `from-guide` (taken from a model maker's guide, not tried here).
- `experiment` (optional): `yes` when each use of the tool runs as an experiment, as the flow's own rule says for that method; the flag is the page's, never worked out from the status.
- `seen_on`: where it was used and worked.
- `models`: the video models it applies to (`[seedance-2.5]`); left out, it applies to all.
- `uses`: the sections of other notes the tool pulls in (see below).

The body is the tool's page: `## Steps`, `## How to check`, `## Evidence`. Keep it short and point to the page that holds the full rules (a recipe section, a flow note) rather than copying them: one rule, one home.

## Pulling in a section (`uses`)

A rule a tool depends on often lives in a long note. Rather than copy it (one rule, one home) or send the reader to read the whole note, a drawer or a tool page names the exact sections it needs, and the chest prints them in at print time:

```
uses:
  - "Flow v3.5 - 8 Redos#The build: frames from the film"
  - "Flow v3.5 - 0 Standing rules#A redo the user asked for"
  - "recipes/edit.md#The one rule"
```

- A reference is `<Note name>#<Heading text>`: the note's file name without `.md` (looked up in the flow folder, also from a page of this folder), then the text of one of its headings without the `#` marks. Case, surrounding spaces and trailing punctuation are ignored (`#the build: frames from the film.` finds `## The build: frames from the film`).
- A file of this repo is named by its path from the repo root, with `.md`: `recipes/edit.md#The one rule`.
- A reference always names a section: one without `#` (a whole note) is a problem.
- The section runs from its heading line to just before the next heading of the same or a higher level, so its sub-headings come with it. Its own heading line is dropped; nothing inside it is changed. Headings inside fenced code do not count.
- When a heading's text appears more than once in the note, the first is pulled in, and it is a problem ("heading is not unique").

A tool's view prints, after its body and before its `Page:` line, one block per reference, in order:

```
--- Pulled in from <Note name> › <Heading> ---
<the section's text, without its heading line>
--- end ---
```

A reference that did not resolve prints one line, `--- Not pulled in: <ref> (<why>) ---`. A drawer's view prints the drawer's own blocks after its body and before its tools. A tool's view prints only the tool's own; its first lines after the fields name the command for the drawer's common rules, so a reader who came straight to the tool knows they exist.

The guards (in `--check` only; printing is never blocked): one section over 600 words ("give it sub-headings", and name the sub-heading instead), and a page's sections over 1,500 words together.

Lists may be written as `- item` lines or `[a, b]`; put a value in quotes when it holds `: ` (a colon and a space).

## Adding a page

1. Write the file in the place its rules live (the flow folder for film work, here for the app's tools), with the front matter above. A tool needs its drawer's page.
2. Run `npm run chest -- --check`: it lists every page with a missing field, an unknown kind or status, a duplicate id, a tool without its drawer, a drawer's default that names no tool, a drawer with no tools, a `[[link]]` to no note of the flow folder, a backticked `scripts/…` or `recipes/…` path of this repo that is not there, or a `uses` reference that is wrong (no `#`, no such note or file, no such heading, a heading that is not unique, a section over 600 words, over 1,500 words in all), each with the page's file and the reference.
3. Run `npm run chest -- <drawer>` and `npm run chest -- <drawer> <tool>` to read it as Alma will.

## The commands

```
npm run chest                                 # the chest: its drawers
npm run chest -- <drawer>                     # a drawer: its rules, its sections, its tools (head, does, good for)
npm run chest -- <drawer> --full              # the same, with each tool's not for and cost
npm run chest -- <drawer> --model <id>        # the tools not for that video model listed last
npm run chest -- <drawer> <tool>              # a tool's page, its sections and its file
npm run chest -- <drawer> <tool> --no-uses    # the same without the pulled-in sections
npm run chest -- <drawer> <tool> --film <f>   # the same, and one line in the film's harness/chest-log.jsonl
npm run chest -- --check                      # every page's problems; exit 1 if any
```

A drawer or a tool is named by its id or name, or by a unique start of either; `--json` gives the same as JSON (each drawer and tool carries `uses: [{ref, note, heading, file, words, text}]`; `text` is left out and `problem` says why when a reference did not resolve). Each run writes the build to `harness/chest.json` (a cache, never read as input).
