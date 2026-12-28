# tools/fal

Every paid generation of a Blender film (3D models, paid rigs, voices, concept pictures) goes through fal.ai, with one
key. A job is priced, quoted on a card, checked against the film's € budget, and only then run; its `spend.md` row is
written when it is submitted, and its receipt is the model's `generated` provenance. Standard library only (urllib);
run from the studio folder with `.venv/bin/python`.

- `fal.py`: the commands (below).
- `fallib.py`: the client the commands and the other tools use (`tools/blender/generate.py`, path D's Meshy rigging
  `tools/blender/rig_meshy.py`, an own rig's Hyper3D rigging `tools/blender/rig_hyper3d.py`, and the voices of a
  Blender film, `tools/voices/fal_tts.py`). Its docstring lists the API.
- `endpoints.json`: the catalogue of endpoints (below).
- `standin.py`, `test_fal.py`: the tests, against a stand-in fal on 127.0.0.1; they never call fal.
  `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/fal/test_fal.py`.

## The key

`FAL_KEY` (fal.ai › API keys) lives only in `.env.local` in the harness folder: never in `.env.example`, never committed,
never printed. The app never passes it to Alma or to any program it starts; the tools read it themselves, from the
environment first (a person in a terminal), else from `$HARNESS_APP/.env.local` (the app gives Alma `HARNESS_APP`), else
from the `.env.local` of the studio's parent folder. There is no `--key`.

`fal.py settle` reads fal's billing events, which needs a key with the BILLING (or FULL) scope (fal.ai › API keys). With
an API-only key, quotes and runs work and the rows stay `about $…`.

It travels only as `Authorization: Key …`, only to fal's queue, API and upload hosts (`queue.fal.run`, `api.fal.ai`,
`rest.fal.ai`), never on an upload's PUT or a download, and never through a redirect. A status or result address fal
gives on another host is refused. Every message, record and receipt passes through `redact()` (the key's value and any
`*KEY*=` value) and `scrub()` (every link becomes `<link removed>`).

The Settings page shows whether the key is set, never its value; `fal.py status` says the same.

## Settings (`.env.local`)

Read from the app's `.env.local` at each use, as the app reads it (a change needs no restart), else from the
environment; only `FAL_KEY` is read from the environment first. `HARNESS_FAL_TEST_URL` is read from the environment
only.

| Name | Meaning | Default |
|---|---|---|
| `FAL_KEY` | the key | unset: no paid generation; Settings shows "no key" |
| `HARNESS_FAL_ENDPOINTS` | the endpoints that are on, comma-separated catalogue ids | the catalogue's `"on": true` ones |
| `HARNESS_FAL_DEFAULT_3D_TEXT` | the text-to-3D endpoint when neither the style nor the command names one | the catalogue's `default_for: "3d-text"` |
| `HARNESS_FAL_DEFAULT_3D_IMAGE` | the same for image-to-3D | the catalogue's `default_for: "3d-image"` |
| `HARNESS_FAL_DEFAULT_IMAGE` | the same for text-to-image (a concept picture) | the catalogue's `default_for: "image"` |
| `HARNESS_FAL_DEFAULT_VOICE` | the voice endpoint of a Blender film's voice candidates when the command names none | the catalogue's `default_for: "voice"` |
| `HARNESS_FAL_BUDGET_EUR` | the default cap per film, in € (a number above 0) | the catalogue's `default_budget_eur` (10) |
| `HARNESS_FAL_EUR_PER_USD` | the € per $ rate for quotes and the cap | the catalogue's `eur_per_usd.rate` |
| `HARNESS_FAL_ASK` | `uncovered`: a job a go already covers runs at once, its card a record. `always`: every fal job waits for a go on its card | the catalogue's `default_ask` (`uncovered`) |
| `HARNESS_FAL_TEST_URL` | the tests only: the stand-in's base, `http://127.0.0.1:<port>` or `http://localhost:<port>`; anything else is refused, and while it is set no request goes anywhere else | unset |

A bad value warns and the default applies: an id not in the catalogue, a blocked id, a default that is not on or not of
its kind, a value that is not a number. `fal.py status` and the Settings row say the same words.

## The catalogue, `endpoints.json`

Facts, not choices: what each endpoint takes, where its file is in the result, its list price and when it was read. Add
an endpoint here (no code), check its page on fal.ai, then name it in `HARNESS_FAL_ENDPOINTS`.

| Key | Meaning |
|---|---|
| `default_budget_eur` | the cap a film gets when nothing else says |
| `default_ask` | `uncovered` or `always`, as `HARNESS_FAL_ASK` |
| `eur_per_usd` | `{rate, checked, source}`: the € per $ rate and the day it was read |
| `endpoints.<id>` | one endpoint, its fal id (lower case, `owner/model`, more `/parts` allowed) |
| `.label` | its name on cards and rows (`service` is `fal.ai · <label>`) |
| `.kind` | `3d-text`, `3d-image`, `rig`, `image`, `voice`, `voice-clone`, `voice-change` (a person's own line in another voice), `sfx` or `list` (free: it lists, as Hyper3D's stock clips do; read by its tool, never quoted, never a default, and on whenever the endpoint its id is under is on: `hyper3d/rigging/animations` with `hyper3d/rigging`) |
| `.on` | on unless the setting says otherwise |
| `.default_for` | the default of its kind (one per kind, on and not blocked) |
| `.blocked` | why it can never be used; naming it anywhere is refused or warned with these words (Hunyuan3D: its licence does not cover the EU) |
| `.fields` | the client's role names (`prompt`, `image`, `model`, `height`, `text`, `voice`, `reference`) to the endpoint's input keys; every one is needed in an input; a dotted key is a nested one (`voice_setting.voice_id`) |
| `.style_fields` | optional: where a style's limits go, set by `tools/blender/generate.py` only for the keys named. `faces`: `{"key", "min", "max"}`, the input that takes the style's `poly_budget` (Tripo `face_limit`, TRELLIS `decimation_target`, Meshy `target_polycount`), clamped to `min` and `max` with a warning; `avoid`: the input that takes the style's avoid words (Tripo H3.1 `negative_prompt`). Unlike `fields`, these are never needed in an input |
| `.defaults` | input values put under each input |
| `.output` | the result key of the file (`{url, content_type, file_name, file_size}`); a dotted path allowed (`model_urls.glb`), a number in it a list's index (`images.0`) |
| `.ext` | the file's extension |
| `.turn` | a 3D endpoint's (`3d-text`, `3d-image`): the degrees about Z its model needs on import to face -Y, as `tools/blender/import_model.py` reads it (Tripo H3.1 text-to-3D faces +X: -90; the others 0, as the M0 spike measured) |
| `.characters` | a 3D endpoint's: `false` when its models are not for characters (TRELLIS 2: open meshes in pieces, which rigging and decimation break, as the M0 spike and #10 found). `generate.py` refuses it for a character and passes it over as a style's generator; `import_model.py` warns on its receipt. Props may still use it, through `fal.py`. Left out: true |
| `.price` | `{usd, unit, by, priced_as, also, note, checked, page}`: the list price and the day it was read on fal.ai. `unit` is `request`, or `1000 characters` with `by`, the role whose text is counted: a request then costs `usd` × its characters / 1000; or `minute` with `by`, the role whose WAV file is timed: `usd` × its seconds / 60. `priced_as`: the input values the price is for (`{"texture": "standard"}`); when fal gives no estimate, an input that sets one of them otherwise is refused, since its price is not known (a key left out takes fal's default, which these are). `also`: a list of `{usd, priced_as}`, the price for other inputs (FLUX.2's upright 1056x1888: 2 megapixels, $0.024) |
| `.keep` | result keys (dotted allowed; `*` is each item of a list, kept as a list) copied, scrubbed, into the receipt's `"result"` (`custom_voice_id`, a clone's voice; `rig_task_id`, Meshy's rigging task; `animations.*.action_id`, the clips Hyper3D put in its rigged file) |

`fal.py check-catalogue` names every problem, one line each. A price read over 90 days ago is still used, and the quote
says so.

The `image` kind (`fal-ai/flux-2`, FLUX.2 text-to-image, $0.012 a 1-megapixel picture) makes a concept picture for
image-to-3D when there is no cast pick yet (experiments, the Workshop). It has no command of its own: write the input
file with the prompt `tools/blender/prompt.py <style> "<line>"` prints, then `fal.py quote … --at sheet` and `fal.py run`,
with a card and a row like any paid job. `tools/blender/generate.py` stays 3D only.

**A background picture** (#16) is the same kind, upright. Three to choose from cost about €0.07:

```
.venv/bin/python tools/blender/prompt.py --film $FILM "a small bakery in the morning" --kind backdrop --json
.venv/bin/python tools/fal/fal.py quote $FILM --endpoint fal-ai/flux-2 --input <file> --for L01 --kind picture --what "Three backgrounds, the bakery" --stage "4 Locations and props" --at loc
.venv/bin/python tools/fal/fal.py run $FILM --quote <QID> --out locations/L01-bakery/r1 --name L01-r1
```

The input file is a list of three times the `"input"` that `prompt.py` prints (one request each, each its own picture). The card
shows the price and waits for the go. The three appear on the Locations page as round r1, and the pick made there
(`L01-bakery-pick-r1-2.png`) is the file for the scene script's `backdrop(picture=...)`. `prompt.py` asks for 1056x1888, the
upright size the catalogue has a price for; without a FAL_KEY any other size has no known price and is refused.

Two endpoints of kind `rig` rig a model. `fal-ai/meshy/rigging` (Meshy, $0.20) is path D's, for a humanoid
(`tools/blender/rig_meshy.py`): fal's schema says its model must be a humanoid. `hyper3d/rigging` (Hyper3D, $0.20 a
request) is an own rig's, for an animal or a creature (#76, `tools/blender/rig_hyper3d.py`). It takes any skeleton
(`bone_template` `quadruped`, `bird`, `dragon`, `kaiju`, `auto`) and up to 10 stock clips (`animation_presets`, ids).
The catalogue pins a GLB out (`geometry_file_format`), `shell` skinning, and `in_place` (a looping stock clip comes
without root motion). Its file is `model_mesh`, the rigged model with every clip, and the receipt keeps each clip's
action name (`animations.*.action_id`). Hyper3D's stock clip ids come from a second endpoint,
`hyper3d/rigging/animations` (kind `list`, $0), which is free: `rig_hyper3d.py clips [--category canine]` lists them. Its page shows
$0.20 a request with no add-on for clips. fal's estimate does not price it yet ("not supported", 2026-12-24), so its
quote uses the catalogue's price, and `settle` reads what fal billed.

## The film's cap

- The brief's line `- fal budget: €<n>` (also `€ <n>`, `<n> €`, `<n> EUR`; bold allowed), the first that reads. A line
  that starts "fal budget" but does not read is a warning, and the setting applies.
- Else `HARNESS_FAL_BUDGET_EUR`, else the catalogue's. The quote says where it came from: `brief`, `setting` or `default`.
- `new_film.py --video blender` writes `- fal budget: €<cap> (the setup default)` under `- Budget:`. A Higgsfield film
  gets no line.
- Spent: the film's `spend.md` rows whose service starts `fal.ai`, each counting its bracketed `(€x)`; a row with none
  counts its `$` at today's rate, and the quote says how many did.

## The quote and its card

```
python tools/fal/fal.py quote <film> --endpoint <id> --input FILE --for <C01|S3|film> --kind <model|rig|voice|…>
                              --what "<words>" --stage "<stage>" [--label "<version or take>"] [--go "<words>"] [--at <place>] [--dry-run]
```

- `--input` is a JSON file: one input object, or a list of 1 to 20 (a batch: one request, one row each), with the
  endpoint's own keys. A film file is `{"file": "<path in the film>"}`, uploaded at run time; a file outside the film, a
  missing one, or a link anywhere is refused. An endpoint that is off, blocked or unknown is refused. A `voice`,
  `voice-clone` or `voice-change` endpoint is refused too: voices are quoted by `tools/voices/fal_tts.py`, which keeps the clone rule
  (studio-made voices only) and sends no raw recording. A `voice-change` job tells fal to delete its files after an hour and to
  keep no copy of the request (`X-Fal-Object-Lifecycle-Preference`, on an upload `X-Fal-Object-Lifecycle` too, `X-Fal-Store-IO: 0`),
  and `fal.py run` leaves it to `fal_tts.py run`, which checks what goes out.
- It writes `$FILM/fal/quotes/<QID>.json` (`<for>-<kind>-<n>`; the tool's, never written by hand) and the card
  `GO-FAL-<QID>` at the top of the section "Paid jobs on fal.ai" in `review/cards.json`: the title, the € price, about
  how many dollars and where the price came from, the film's budget after it, and the input files as the card's items.
  `at` is `sheet` for a model or a rig, `voices` for a voice or a sound, or `--at`.
- **Every paid call gets a card.** The card asks for the go (`"ask": "go"`), unless `--go` names what already covers the
  job (the script lock for a character's first model, the owner's standing word, a redo they asked for) and
  `HARNESS_FAL_ASK` is `uncovered`: then the card is written without `ask`, as a record ending "Covered by: <words>.
  Runs now.", and the job runs.
- **Over the cap, the card always asks**, whatever `--go` says, and says by how much.
- **In a library model's bench the card always asks too** (`fallib.is_bench`: the folder it really is, whatever link or
  spelling led there, lies beside a model's `meta.json`): a model has no script lock that could cover a job. The app shows the
  card on the model's page, and only the user's press there answers it. A go there is for the job as it was quoted and for
  nothing else (`_bench_gate`), so `run` also asks that
  - the quote is the card's own, and its words, its files, its service and its price are what they were. `quote` keeps them as
    one text in the quote (`sealed`) and that text's sum on the card (`sum`), which the page shows from and the press sends back;
  - the press is in the app's log of the user's clicks (`<HARNESS_DIR or harness>/workshop-approvals.jsonl`) with that sum. An
    answer on the card with no press behind it is exit 3, and so is no log;
  - `spend.md` has no more rows for the quote than its jobs were sent;
  - the model is still within its cap, looked at again before each request, unless the card itself said that it goes over.

  This keeps a job from being paid for by habit or by mistake. It is no wall. What gets past it: a copy of the bench made
  somewhere else, which counts as an ordinary film; a log of one's own, by running a tool with another `HARNESS_DIR` or
  `HARNESS_APP`; and Python that replaces the gate or calls fal itself. Alma's hook refuses the plain ways to write these files
  or to set those two (`scripts/workshop-approve-hook.py`).
- **After a job that may have been lost, the card asks as well.** When a command is killed right after sending, all that is left
  is its file in `fal/sent/`. The next quote of the film, or the same run again, finds it after five minutes: the item becomes
  `unknown`, with a `spend.md` row that counts against the cap. Until the user says yes to a later quote for the same character
  (or scene) and kind, nothing covers one: its card says that the earlier job may have been paid for.
- **A character who speaks with a person's own recordings** (`tools/voices/pick.py --own`): `fallib.own_voice` is asked before
  each item is sent, so nothing of a voice quote made for them before goes out any more, whatever its card says; what was sent
  already still lands. The mark closes their voice cards of which nothing was sent (`close_voices`).
- **Open quotes** (`fallib.open_eur`: the film's quotes not run yet, their cards not closed without a go) count against
  the cap as if spent, and the card says "in open quotes not run yet". For now only the paid rigs count them (path D's
  `tools/blender/rig_meshy.py`, an own rig's `tools/blender/rig_hyper3d.py`); the other tools count a batch's own earlier quotes ("more quoted in this
  batch").

## Run, after the go

```
python tools/fal/fal.py run <film> --quote <QID> --out <film-relative dir> --name <stem> [--timeout SECONDS]
```

1. The gate: the card's `"answer"` is `true`, or the card does not ask and the film is still within its cap (otherwise
   "the film's fal budget changed since the quote; quote again"). A card that still asks: exit 3, "waiting for the go on
   …"; one closed otherwise: exit 3, "… was closed without a go (<its note>)". No card: refused.
2. The key: none, exit 4.
3. Per item: upload its files, submit (the job id goes into the quote and its `spend.md` row before any polling), poll
   (every 2 s for 30 s, then every 5 s), fetch the result, download the file to `<out>/<name><ext>` (`<name>-<k><ext>` in
   a batch) through a `.part` file (at most 500 MB) and write the receipt `<name>.fal.json` beside it.
4. Exit 0 when every item is done; 1 when one failed (its row becomes `about $0 (failed: <error_type>, refund unconfirmed)`, no file; `settle` writes what fal billed for it, since whether fal refunds a failed job is not confirmed); 5 at
   `--timeout` (default 900 s): "still running at fal: run the same command again to keep waiting".

When fal answers that the account is locked for an exhausted balance, the step stops with exit 6, "fal balance is used
up: top up at fal.ai › Billing", and nothing is sent again: the key is fine, the balance is not.

Run the same command again at any time: an item with a job id is polled again and **never sent again**; one done is
skipped. Two commands at once on one quote do not pay twice: the second says so and stops (exit 5), by a lock in
`/tmp/hh-fal-<uid>/`; and whatever the disk, a request goes out only for the command that made its file in the film's
`fal/sent/`. The file stays, and goes only when fal is known not to have the request. When a command was killed between
sending and writing the job id down, that item is not sent again either, and is written down as `unknown`: check fal.ai › Requests. A submission is retried only when fal answered 429 or 5xx, or the connection was refused before anything was
sent (three tries, at 1, 2 and 4 s). When the answer to a submission is lost after sending, the item is marked
`unknown` and never sent again: check fal.ai › Requests before quoting again. An output that is there with other bytes
is refused.

The receipt (`generated` provenance plus run facts):

```json
{"service": "fal.ai · Tripo v2.5 image-to-3D", "endpoint": "tripo3d/tripo/v2.5/image-to-3d", "job_id": "<request id>",
 "cost": {"amount": 0.3, "currency": "USD"}, "cost_eur": 0.2803, "cost_from": "about (fal estimate)", "quote": "C01-model-1",
 "submitted": "<UTC>", "finished": "<UTC>", "inference_s": 41.2, "file": "C01-tripo-v2-5-image-to-3d-1.glb",
 "inputs": ["cast/C01-anna/pick.png"]}
```

## The price

`fal.py price <endpoint> [--input FILE]` and every quote: fal's estimate for the inputs (with a key), else the
catalogue's price with its date. The estimate sees each film file as a placeholder link with the file's extension
(`https://example.com/placeholder.png`), since fal's estimators need the field there; the placeholder goes only to the
estimate, never to a job, a card, a quote, a receipt or a row. fal's unit price is used only for a voice, when its unit
is characters: its other units ("units", "credits", "generations") are not a request's price. With no key only the
catalogue's is there, and the quote says so. Every € is kept to four places (a $0.30 model is €0.2803, a $0.012
picture €0.0112), so that parts of a cent add up against the cap. A voice is priced by its characters: the catalogue's (or fal's unit) price
per 1000 characters × each request's characters; its row's units cell reads `<n> characters` and its rate
`$0.08 a 1000 characters`. Any other row's units are fal's billing unit in words (`1 generation`, `1 rig`; `1 request`
from the catalogue) and its rate `$0.30 a request`. Prices are fal's list prices in dollars; the € is at the dated rate.

## The spend row and settle

One row per fal request, after the last row of the film's spend table, at submission:

```
| 2026-12-21 | 2 Characters | fal.ai · Tripo v2.5 image-to-3D | <request id> | 1 request | $0.30 a request | about $0.30 (€0.2803) | C01 model v1 source | C01 Anna model | go on GO-FAL-C01-model-1 |
```

A covered job's go cell is `<the --go words> (card GO-FAL-…)`. `fal.py settle <film>` looks every `about $` fal.ai row up
in fal's billing events and rewrites its cost cell to what fal billed, `$0.28 (€0.2616)`; a row fal has not billed yet is
left as it is (run it again later). Only that cell of that row is ever rewritten. It needs a key with the BILLING (or
FULL) scope (The key, above). The app reads these rows as fal.ai
dollars (`src/server/films/read/spend.ts`); the `(€…)` is the film's own record of the € at the day's rate.

A row whose job cell reads `unknown: check fal.ai › Requests` (the connection broke after sending) is never settled:
it keeps counting its `about $…` against the cap. Look the job up in fal.ai › Requests and fix that row by hand: put
the request id and the billed cost in if it ran, or remove the row if it did not.

## Status

`fal.py status [--json]`: `FAL_KEY: set` or `FAL_KEY: not set (…)`, the endpoints that are on with their prices and
dates, the defaults, the cap, the rate and whether a covered job asks; a warning per bad setting. Exit 1 when the
catalogue has problems.
