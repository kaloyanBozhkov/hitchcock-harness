# Release · the recipe

Alma reads this file before she first touches a film's release in a session: when the release starts (with a final, or before one), when the user names the final, when she writes the platforms' texts, when the user asks to post, and when she records a post. It says where the release lives, its exact shape, which parts are hers and which are the user's, and how the pages read it. It holds no film rule: the stage notes say how the texts are written and when to post.

## The file

`<film>/social/release.json`, one per film. The Release page (`page:release`) and one page per platform (`page:release/<id>`, for example `[TikTok](page:release/tiktok)`) are drawn from it, a moment after it is written. The harness checks it after every change (`src/components/release/file.ts`, `validateRelease`); a file that does not check out is shown with its problems and nothing on the pages can change it until it does. A film with only the old `social/kit.md` keeps the old read-only page until this file exists.

The shape (version 1):

- `v`: `1`. `day`: the release day, `"2026-11-14"`: what "today" means for the waves. A release started before its final starts with the day it was started; when the first final is named, a day already past moves to that day (a day still ahead, the release day you planned, is kept). You may set it to the planned release day.
- `final`: absent while no final is named (a release started before it: "Before the final", below). The master named as the final. `path` (relative to the film folder), `version` (the cut version it is a master of), `namedAt`, `name` (the file name it goes out as, `"<Title> - FINAL captioned.mp4"`), `companions`: `clean` (the copy without subtitles; its `path` is the final's own when the final has no subtitles; for a master made in the sharing set it is that master's `v<n>-master.no-subtitles.mp4`, made in the same run, with no `options` and nothing rendered on naming; for a master made before it is rendered as a leave-out of the subtitles track, as ever), `phone` (the 480p preview; naming the final does not make it, the user makes it with "Make it" on the Release page, and one already on disk is used), `srt` (the subtitle file), `post` (the smaller file of the final, the file that goes out; it counts only when it was made from the final itself, and a smaller file is made again when the master it came from is no longer the newest, so a final named for a master made again waits for its own; the final itself when the final is a smaller file already; absent on finals named before 14 Nov), each `{path, options?}`; `before`: the finals named before it; `posts`: which file goes out, `"final"` (the final itself; its smaller file is neither made nor sent) or `"smaller"` (the smaller file, `companions.post`); absent means the smaller file when there is a `post`; with `postsBy` (`"size"`: the harness, on naming, because the final is 60 MB or less, small enough to post as it is, and then it makes no smaller file; `"user"`: the user's tap on the Release page, "Post the final" or "Post the smaller file", which makes the smaller file then when it is not made yet) and `postsWhy` (why, in plain words). Written by the harness only. A smaller file of a master (`cut/renders/v<n>-master-…-small.mp4`, the render option `small`, recipes/edit.md) is on offer as a final like any other whole master, its title and length row with both sizes ("60 MB, from 101 MB"); named, its copy without subtitles is made smaller too (the same options), and its 480p preview takes the other options. The master's −14 LUFS goes to every companion still to render (the 480p preview, a smaller final's copy without subtitles), so they all sound as the final does; there is no loudness step to ask for. The user names the final on the Release page (or from a master's row in the Renders tab); you never write `final.path`, a smaller final included: when the user wants the smaller file to go out, tell them to name it there.
- `facts`: what only the user can confirm before it appears in any text. `{id, label, many?, sentence, value?, confirmedAt?}`. `label` is how a sentence names it ("the days it took", `many: true` when it takes "are"); `sentence` has one blank, `___` ("Cost about ___ Higgsfield credits"). A text uses a fact as `{id}` ("Made alone in {days} days."); every place shows the one value.
- `platforms`: in posting order. `{id, kind, name, account, route, routeBy?, also?, wave, fields, upload, send}`.
  - `kind`: one of `reddit`, `youtube-shorts`, `tiktok`, `instagram-reels`, `facebook`, `threads`, `x`, and `linkedin` only as read in old files, never added (the harness knows each one's hard limits from it). `id`: small letters, digits and dashes; the page's address.
  - `route`: always `"hand"`. Every post is made by hand by the user in this copy: you write the texts and the steps, the user posts, and you record the link. The harness reads any other route, or none, as `"hand"`, and refuses to set another. `routeBy` (`{by: "user" | "alma", at}`) is only in older files; do not write it. `also`: other apps the post goes to (`["Facebook", "Threads"]`).
  - `wave`: `{day: "today" | "tomorrow", about: "19:00"}`.
  - `fields`: `{id, label, part?, tags?, text, own?, pick?, candidates, aim?, sharedWith?, readByAlma?, notes?}`. `part` is the posted piece it goes into (`caption`, `title`, `description`, `tags`, `comment`, `text`, `reply` on X and Threads, by kind; a field without one goes into the platform's first); fields of one part are joined in their order. A part may be one field or several; both are fine. `tags: true` marks a field of tags: it is counted in tags and shown in the page's Tags box. Write it on every tags field, including hashtags that go inside a caption or a description. `text` is the text in use (`""` while nothing is picked; `""` with `own: true` when the user emptied it by writing its box whole, below); `pick` the candidate in use; `own: true` the user's own words. `candidates`: `{id, text, does}` ("does" is a few words: "the premise", "a line from the film"). `aim`: `{min?, max?, words}`, said in your words ("aim under 90, so the feed shows it whole"); outside it is amber and never blocks. `sharedWith`: the other platforms whose field of the same `id` is this very text, written on both sides with the same text. `readByAlma`: `{at, text}`, the text as you last read it: write it with every field whose text you write or read. The page counts a field whose `text` differs from `readByAlma.text` as changed since you read it: it names the box it is in at the top of the text column ("Since Alma last read it: the caption"), puts one chip per platform in "Alma sees" ("Edited: TikTok caption", with the box's whole text before and now, and the ids of the fields that changed), and its button "Ask Alma to read it" sends the user's message with that chip. After you read them, set each one's `readByAlma` to the text you read. A field with no `readByAlma` is never counted as changed. `notes`: below.
  - `thumbnail` (optional, a platform where a cover frame is picked): `{options: [{id, at, does}], pick?, where?, own?}`. `at` is the frame's time in the final, in seconds (left out of an option of yours written before there is a final: it is shown as its words and cannot be picked until you give it its time); `does` what it shows ("his face, looking up"); `where` where it is set ("the frame to pick in YouTube"). The page shows the frames and the user's pick (`pick`). Give a `thumbnail` to every platform that can take a cover frame (YouTube Shorts, TikTok, Instagram Reels) and offer the same frames on each, with the same ids and times. A pick on one is the pick on all of them: the page sets it on every platform with a `thumbnail` that is not locked and not `own`. `own: true` marks a platform that keeps its own cover frame (its picks stay there, picks elsewhere leave it alone); never set `own` unless the user asked for that platform to differ.
    - The user may pick any frame, not only yours: "Pick any frame" on a platform page opens the final to scrub through frame by frame. Your `options` are suggestions. The page shows the Thumbnail row on every platform that takes a cover frame once there is a `final`, even with no `thumbnail` written: "Pick any frame" is then its only tile. The user's frame is written by the page as one more option marked `by: "user"` (`{id: "mine", at, does: "your own frame", by: "user"}`, at most one per platform; a new one replaces it) and becomes `pick`; on a platform with no `thumbnail` yet the page writes it whole, the user's frame its only option: `{"options": [{"id": "mine", "at": 41.5, "does": "your own frame", "by": "user"}], "pick": "mine"}`. It spreads as any pick does, and "Use for the other platforms too" puts it on every platform that takes a cover frame and is not locked (writing a `thumbnail` where there is none), removing their `own`. Its `at` is the start of that frame rounded up to the millisecond. The pick reaches you as a chip in "Alma sees" with the time and the offset. Never change or remove a `by: "user"` option, and do not offer it again among yours; when you rewrite `options`, keep it as it is. The cover in use, whoever picked it, is answered per platform under `derived.thumbnails` by `curl -s "$HARNESS_URL/api/films/<film>/release"` (its time, and its offset in milliseconds for an app that asks for one).
  - `upload`: `bufferSets`, `after` and `hand`, all three always there. `bufferSets` stays `[]`. `after` stays `[]` too: what the user does in the app right after posting goes into `hand`, after the `link` step (the page shows only `hand` for a post by hand). `hand` is the steps by hand, worded as actions, each step `{id, text, done?}` with `done` the time it was ticked (below, "By hand").
  - `send`: the posting record, `{}` until it is posted. `posted: {at, link?}` (and `postedIn: {<place id>: {at, link?}}` for Reddit's second subreddit, below): when the user posted it, and the post's own link once they give it. The file's shape also has `asked`, `go`, `scheduled` (with `bufferPostId`), `sending`, `failed` and `requested`, from a posting service this copy does not have: a post by hand never uses them, so never write them.

Times are ISO with an offset or `Z`.

A full example (three platforms of the release on the day, all by hand: TikTok ready, Instagram posted with its link, X ready with a note from you):

```json
{
 "v": 1,
 "day": "2026-11-14",
 "final": {
  "path": "cut/renders/v236-master.mp4",
  "version": "v236",
  "namedAt": "2026-11-14T17:02:00.000Z",
  "name": "The Lighthouse - FINAL captioned.mp4",
  "companions": {
   "clean": {
    "path": "cut/renders/v236-master.no-subtitles.mp4"
   },
   "phone": {
    "path": "cut/renders/v236-proxy-lufs-14.mp4",
    "options": {
     "loudness": {
      "lufs": -14,
      "truePeak": -1
     }
    }
   },
   "srt": {
    "path": "cut/renders/v236.srt"
   }
  }
 },
 "facts": [
  {
   "id": "days",
   "label": "the days it took",
   "many": true,
   "sentence": "Days it took ___",
   "value": "6",
   "confirmedAt": "2026-11-14T18:12:00.000Z"
  },
  {
   "id": "cost",
   "label": "the cost",
   "sentence": "Cost about ___ Higgsfield credits"
  }
 ],
 "platforms": [
  {
   "id": "tiktok",
   "kind": "tiktok",
   "name": "TikTok",
   "account": "sample_studio",
   "route": "hand",
   "wave": {
    "day": "today",
    "about": "19:00"
   },
   "fields": [
    {
     "id": "first",
     "label": "First line",
     "text": "A lighthouse keeper finds a letter in a bottle. It asks her to flash the lamp twice.",
     "pick": "a",
     "candidates": [
      {
       "id": "a",
       "text": "A lighthouse keeper finds a letter in a bottle. It asks her to flash the lamp twice.",
       "does": "the premise"
      },
      {
       "id": "b",
       "text": "A letter washes up at the lighthouse. Someone across the water is waiting.",
       "does": "who she is"
      }
     ],
     "sharedWith": [
      "instagram-reels"
     ],
     "aim": {
      "max": 90,
      "words": "aim under 90, so the feed shows it whole"
     }
    },
    {
     "id": "credit",
     "label": "Credit line",
     "text": "An original story. Voices and pictures made on Higgsfield.",
     "pick": "a",
     "candidates": [
      {
       "id": "a",
       "text": "An original story. Voices and pictures made on Higgsfield.",
       "does": "the source"
      },
      {
       "id": "b",
       "text": "An original story.",
       "does": "shorter"
      }
     ],
     "sharedWith": [
      "instagram-reels"
     ]
    }
   ],
   "upload": {
    "bufferSets": [],
    "after": [],
    "hand": [
     {
      "id": "save",
      "text": "Save the video to this phone"
     },
     {
      "id": "copy",
      "text": "Copy the caption"
     },
     {
      "id": "open",
      "text": "Open TikTok"
     },
     {
      "id": "settings",
      "text": "I turned on AI-generated content and turned off auto-captions"
     },
     {
      "id": "link",
      "text": "Paste the post's link"
     }
    ]
   },
   "send": {}
  },
  {
   "id": "instagram-reels",
   "kind": "instagram-reels",
   "name": "Instagram Reels",
   "account": "sample_studio",
   "also": [
    "Facebook",
    "Threads"
   ],
   "route": "hand",
   "wave": {
    "day": "today",
    "about": "19:00"
   },
   "fields": [
    {
     "id": "first",
     "label": "First line",
     "text": "A lighthouse keeper finds a letter in a bottle. It asks her to flash the lamp twice.",
     "pick": "a",
     "candidates": [
      {
       "id": "a",
       "text": "A lighthouse keeper finds a letter in a bottle. It asks her to flash the lamp twice.",
       "does": "the premise"
      },
      {
       "id": "b",
       "text": "A letter washes up at the lighthouse. Someone across the water is waiting.",
       "does": "who she is"
      }
     ],
     "sharedWith": [
      "tiktok"
     ]
    },
    {
     "id": "credit",
     "label": "Credit line",
     "text": "An original story. Voices and pictures made on Higgsfield.",
     "pick": "a",
     "candidates": [
      {
       "id": "a",
       "text": "An original story. Voices and pictures made on Higgsfield.",
       "does": "the source"
      },
      {
       "id": "b",
       "text": "An original story.",
       "does": "shorter"
      }
     ],
     "sharedWith": [
      "tiktok"
     ]
    }
   ],
   "upload": {
    "bufferSets": [],
    "after": [],
    "hand": [
     {
      "id": "save",
      "text": "Save the video to this phone",
      "done": "2026-11-14T19:02:00.000Z"
     },
     {
      "id": "copy",
      "text": "Copy the caption",
      "done": "2026-11-14T19:03:00.000Z"
     },
     {
      "id": "open",
      "text": "Open Instagram",
      "done": "2026-11-14T19:03:00.000Z"
     },
     {
      "id": "settings",
      "text": "I posted it as a reel shared to the feed, with AI info on, and checked the cover frame",
      "done": "2026-11-14T19:09:00.000Z"
     },
     {
      "id": "link",
      "text": "Paste the post's link"
     }
    ]
   },
   "send": {
    "posted": {
     "at": "2026-11-14T19:10:00.000Z",
     "link": "https://www.instagram.com/reel/DCx1a2b3c4d/"
    }
   }
  },
  {
   "id": "x",
   "kind": "x",
   "name": "X",
   "account": "sample_x",
   "route": "hand",
   "wave": {
    "day": "today",
    "about": "21:00"
   },
   "fields": [
    {
     "id": "text",
     "label": "Post",
     "text": "A lighthouse keeper finds a letter in a bottle.",
     "pick": "a",
     "aim": {
      "max": 120,
      "words": "aim under 120, room for the video card"
     },
     "candidates": [
      {
       "id": "a",
       "text": "A lighthouse keeper finds a letter in a bottle.",
       "does": "the premise"
      },
      {
       "id": "b",
       "text": "\"Somebody has to keep the light.\" A short film.",
       "does": "a line from the film"
      }
     ],
     "notes": [
      {
       "id": "n1",
       "at": "2026-11-14T18:30:00.000Z",
       "text": "X shows the whole post. A question at the end gets more replies here than a plain line.",
       "proposal": "A lighthouse keeper finds a letter in a bottle. Would you answer it?",
       "actions": [
        {
         "id": "use",
         "label": "Use it on X",
         "effect": [
          {
           "kind": "set",
           "field": "text",
           "platforms": [
            "x"
           ],
           "text": "A lighthouse keeper finds a letter in a bottle. Would you answer it?"
          }
         ]
        },
        {
         "id": "keep",
         "label": "Keep yours",
         "effect": [],
         "small": "nothing changes"
        }
       ]
      }
     ]
    }
   ],
   "upload": {
    "bufferSets": [],
    "after": [],
    "hand": [
     {
      "id": "save",
      "text": "Save the video to this Mac"
     },
     {
      "id": "copy",
      "text": "Copy the post"
     },
     {
      "id": "open",
      "text": "Open X"
     },
     {
      "id": "link",
      "text": "Paste the post's link"
     }
    ]
   },
   "send": {}
  }
 ]
}
```

## Before the final

The release may start before there is a final: the user can go into the Release page and work on it at any point. When in the film's flow the texts are written is the stage notes' to say; the harness only no longer needs a final for them.

- **Starting it.** On a film with no `social/release.json`, once the film has its first take with a video (cut or no cut), the Release page offers "Start the texts now" beside naming the final: the harness writes the file with no `final` and sends you the user's ask (the chip "Release texts · no final yet"). To start it yourself, never write the file's skeleton by hand; run:

  `curl -s -X POST "$HARNESS_URL/api/films/<film>/release" -H 'content-type: application/json' -d '{"op":"start"}'`

  It answers `{"ok": true, "file": …}` with `{"v": 1, "day": "<today>", "facts": [], "platforms": []}`; on a film with a release file already it changes nothing ("The release has started already"); on a film with no landed take it is refused. Then re-read the file and write the platforms as "Starting the platforms" says, drafting from the cut, the script and the story; with no cut yet, from the takes so far (the takes' videos and their prompts), the script and the story, and the ask says so.
- **What you may write before a final**: everything under `platforms` that is yours in the table below, in the shapes this file gives: each platform's `id`, `kind`, `name`, `account`, `route`, `also`, `wave`, its `fields` (with `part`, `tags`, two or three `candidates` each, `aim`, `sharedWith`, `readByAlma`, `notes`), `upload` (`bufferSets` and `after` as `[]`, `hand`, no step `done`), `send: {}`; `facts` (new ones, used as `{id}`); `day`. A `thumbnail` with `options` and `where`, each option `{id, does}` with its time `at` when you already know it in the cut, or with `at` left out (`{"id": "buyer", "does": "the buyer laughing"}`): the page shows them as their words until there is a final. Never `pick` on a thumbnail.
- **What you must not write before a final**: `final` (the harness's, always); anything under `send` (`asked`, `go`, `scheduled`, `sending`, `posted`, `postedIn`, `failed`, `requested`, `wentOut`): the check refuses a file that has any of them with no final, and the page then changes nothing. Never post anything.
- **The page meanwhile**: the user picks, writes, links and edits the texts and answers your notes as ever; each platform says "waits for the final"; the steps by hand, a pasted link and the cover frames wait, each saying "No final yet: name the final first." The preview takes its still from the newest cut's 480p preview or master.

### When the final is named

The user names the final on the Release page (the line at its top, "Name the final…") or in the Renders tab, as ever. The harness adds `final` and keeps everything else as it was: every platform, text, pick, own text, link and note. When the file already had platforms and this is its first final, the harness sends you once the user's ask, with the chip "Re-read the texts · cut vN": read the texts again against the final (its length, anything the cut changed since you drafted), give every thumbnail option its `at` in the final (keep `id` and `does`; keep the user's own options and picks), and set `readByAlma` on what you read. Propose a change to the user's own text or pick in a note; never rewrite it. You are not asked to draft from nothing.

## Starting the platforms

When the user names the final and `platforms` is empty, the harness sends you their ask at once (the chip "Release texts · cut vN"): draft every platform's text then, without waiting to be asked twice. The user posts from the Release page; in What's next the last step is theirs until every platform is posted, and they can tick it Done themselves (posted by hand, or the rest skipped).

When the user asks you to draft the texts (that chip, or the Release page's "Ask Alma to draft them", once a final is named and `platforms` is empty), add the platforms to the file the page already has (it holds `final`, or no final yet when the texts start before it: "Before the final"; re-read it, keep `final` and `facts`, write `platforms`):

- **From the film before**: when an earlier film has a `social/release.json`, take the newest one (by its `day`) and copy, per platform, its `id`, `kind`, `name`, `account`, `also`, `wave` and order, with `route: "hand"`. Copy its `hand` steps (and any `after` steps, moved into `hand` after the `link` step) only as a starting point you check against this film and the user's release notes: a step the user has since said they do not want is not carried over. `bufferSets` and `after` start as `[]`. The tags the user used there (its `tags: true` fields) are their usual tags: start this film's tag candidates from them. Never copy its other texts, `send`, notes or `readByAlma`. When there is no earlier release file but an earlier `social/kit.md`, read the accounts, the order, the times and the tags from it the same way.
- **Never LinkedIn, and Threads on its own.** Never add a platform of kind `linkedin`, and leave it out when you copy the platforms from the film before (an unsent LinkedIn in a release file is left out by the app and kept on disk). Add Threads as its own platform (`id` and `kind` `threads`, in Instagram's wave, right after Instagram, `route: "hand"`), and do not list Threads in Instagram's `also` (Facebook stays there). In a film whose platforms are already written: remove an unsent LinkedIn and add Threads the same way, on the user's word for that film.
- **From nothing**: one platform per place the user posts, in the order and with the accounts the user's stage notes give; ask the user for what they do not say.
- Then each platform's `fields` with their candidates and aims (the stage notes say how the texts are written), every field's `readByAlma` set to the text you wrote, its `upload` (`{"bufferSets": [], "after": [], "hand": [...]}`, the steps by hand), `send: {}`.

## What the page shows, and what an edit writes

The platform page shows one box per part the platform has, named with the platform's word and in its order ("Title", "Description"; "Caption"; "First comment"; "Post"), and a "Tags" box. A box holds the whole text of its part as it will be posted: its fields joined as the part joins them, empty fields left out, the tags left out of it and shown in the Tags box. Under each box its fields' candidates (below), then your notes.

Candidates show under their box as radio options, one under the other, each with its `does` and its whole text: two or three for each field, as the release note asks (the flow note 12 Release, step 14). A tap puts the option's text in the box (`pick`, on every platform sharing the field), where the user can edit it; an edit keeps that option selected (`own: true` with `from`, its id), and before switching away the page asks whether to save the edit to that option. Saving replaces that candidate's `text` with the user's words and marks it `edited: true`: from then on it is the user's, so never rewrite or drop an edited candidate. The user's own words that are no candidate's show as one more option, "Your text" (`ownWas` keeps them when a candidate replaces them). So do not write a note with "Use it" buttons that only sets a candidate: the options are the way to choose, and such a note's sentence only shows as a line under the option it recommends. A note is for a reason or a question, or for a change that is not a plain candidate (a new text, an unlink). The text that is posted is only what the user picked or wrote. A field is in the Tags box when its part is `tags`, or it has `tags: true`; in a file written before 14 Nov 2026 also when its id is `tags` or `hashtags` or its text is only hashtags. While the words in a box of one field are none of its options', the page offers "Add to list" under the box: it adds them as the field's FIRST candidate, `{id: "mine-<n>", text, does: "your title" (the field's label), edited: true}`, and picks it, on every platform sharing the field; so the user's own options sit at the top of the list, the newest first. Keep them there: add your candidates after them, and never rewrite, drop or reorder them.

The user can put any of these into their message by Option-clicking it (a platform, a box, an option, your note, a step, the final): it reaches you as a `<harness-ref kind="platform|field|option|note|step|final" …/>` tag carrying the platform's, field's, candidate's, note's or step's id in this file and its words then. Find the thing by those ids, re-read its text here before you change it (the user may have typed since), and say which option you mean by its letter as the chip does ("option b"). The recipe show.md, under "References in the user's words", lists every attribute.

What an edit of a box writes:

- A box of one field: that field's `text`, with `own: true` and no `pick`.
- A box of several fields: the box's first field holds the whole text as the user wrote it, with `own: true` and no `pick`; the box's other fields get `text: ""` with `own: true` and no `pick`. Their candidates stay. On a shared box the same is written on every platform it is shared with. Do not refill the emptied fields or split the user's text back into fields unless the user asks: the posted text is exactly what they wrote.
- The user's Command-Z back to the text the box started from puts every field back as it was (its text, `own` and `pick`).
- An edit in the Tags box writes the tags field's `text` with `own: true` and sets `tags: true` on it.
- "Only here" unlinks every field of the box; "Link again" links them all again.

**The user's first title and first text go to the other platforms.** The page does it, in the same write as the choice (`src/components/release/spread.ts`); you do not. Two things spread, each on its own: the title (Reddit's and YouTube's Title; on TikTok and Instagram the caption's first field, the first line; X and Threads have none, so a title goes nowhere there) and the text (Reddit's First comment, YouTube's Description without its tags, the rest of TikTok's and Instagram's caption, X's and Threads' Post; never tags, X's reply or a first comment elsewhere). When the user picks, writes or keeps an option for one of them on a platform, every other platform that has it, is not locked and has no `pick` or `own` for it yet gets the same words as its `pick`: its own candidate with exactly those words when it has one, else one candidate added `{id: "from-<platform>", text, does: "your title on Reddit" (or "your first comment on Reddit"), edited: true}`. A text of several fields is written as a box written whole (the first field holds it, the others `""` with `own: true`). The receiving field carries `spread: {from: "<platform id>", added?: true}`. The text goes to every platform exactly as chosen. Limits are not applied: an over-long text is added whole and shown red. While a receiving field still holds it untouched it follows later choices on the platform it came from; anything the user does to it there drops `spread`, and it is that platform's own. So after the first choice a choice elsewhere spreads nothing. The user's page says it in one line under the box ("Also set on YouTube Shorts, TikTok and Instagram Reels."), and a chip in "Alma sees" names each platform, field and option. These picks and added candidates are the user's: never rewrite or drop them, and never write or remove `spread`.

## Notes under a field

A note is your advice about one field, shown under it: `{id, at, text, proposal?, actions}`. `actions` are one or two buttons, the one you recommend first: `{id, label, effect, small?}`, the label saying what each platform ends up with ("Use it on both", "Only on Instagram"), `small` a line under it ("unlinks the first line"). `effect` is a list the page applies without knowing why:

- `{"kind": "set", "field": "first", "platforms": ["tiktok", "instagram-reels"], "text": "…"}`: that text on those platforms (a platform sharing the field that the list leaves out keeps its own text and is unlinked);
- `{"kind": "unlink", "field": "first", "platform": "instagram-reels"}`;
- `{"kind": "link", "field": "tags", "platforms": ["tiktok", "instagram-reels"]}`: the first one's text on all of them, shared;
- `[]`: nothing changes ("Keep yours").

A pressed button writes `answered: {action, at, before}` on the note (`before` is the fields as they were, for its undo). An answered note is no longer counted. Advice is never a state: an open note shows as "1 note from Alma".

## Who writes what

| Part | Who |
|---|---|
| `final` and its companions | the harness, when the user names the final (the Release page, or a master's row in the Edit page's Renders tab) |
| `final.posts`, `postsBy`, `postsWhy` | the harness on naming (a final small enough already), and the page on the user's tap ("Post the final / Post the smaller file") |
| the file itself, started with no final | the harness: the Release page's "Start the texts now", or your `{"op":"start"}` ("Before the final") |
| facts: `value`, `confirmedAt` | the user. You may add a fact (`id`, `label`, `sentence`) and use it in candidates |
| `pick`, `text` with `own` and `from`, `ownWas`, a candidate's `text` with `edited: true`, a candidate the user added to the top of the list (`mine-<n>`) (the emptied fields of a box written whole too), `tags: true` on a field written in the Tags box, `sharedWith` changes, ticks of `hand`, a pasted `posted.link` or `postedIn.<place>.link`, `posted` or `postedIn.<place>` without a link ("I posted it, link later"), a link taken out, a note's `answered`, `thumbnail.pick`, `thumbnail.own`, a `thumbnail` option with `by: "user"` | the user, through the page (you set `own` only when the user asks for a platform to differ) |
| `platforms` (new ones, accounts, waves, `route: "hand"`), `candidates`, `aim`, `part`, `tags`, `notes`, `readByAlma`, `thumbnail.options` and `where`, `upload.hand` (with `bufferSets` and `after` left `[]`) | you |
| `send.posted` and its `link` when the user tells you in the chat that it is posted, or sends the link there | you |

Re-read the file right before every write and change only your parts: the page writes one small change at a time and never the whole file, so a write of yours made from an old reading would take back the user's. Write a temp file and rename it over, as the harness does. Never a sub-agent.

A candidate's text, an aim or a note is yours to rewrite at any time, except on a locked platform (below) and a candidate with `edited: true` (the user's words). The user's own text (`own: true`) and their picks are theirs: propose a change in a note, never write it.

## The states, and how each comes about

The page works out each platform's state from the file and the clock; nothing stores it.

- **Text to pick**: a field's `text` is empty and it is not the user's own, or a posted part has no text at all. Its candidates may use an unconfirmed fact; it is said quietly then.
- **Ready**: every field has a text and nothing below applies. Part-way through its `hand` steps it says "By hand, step n of m".
- **Posted**: `send.posted`. Without a link it says "Posted, link to add". Reddit is Posted only when both its subreddits are in (below); with one of the two it is Ready, "Posted in 1 of 2", "r/aivideos to come", its text locked.
- **Needs you**: a text in use uses a fact not confirmed, or a posted part is over the platform's hard limit.

A posted platform's text is **locked**: nothing rewrites it, not you, not a note's button, not a shared edit. The page refuses an edit of a field shared with a posted platform until the user keeps the change on this platform only (unlinking it). To change a post that is up, the user edits or deletes it in the app.

**A go for one platform is a go for that platform only.** "Post TikTok" says nothing about Instagram, even when they share text. You never post anything yourself: the user posts by hand, and you record it (below).

## Posting it by hand (stage 3)

Mechanics only. When to post, and how a text is written, are in the stage notes. Every post is made by hand by the user; you write the texts and the steps, show the user exactly what goes out, and record the post.

### The file that goes out

**The file is the one the page names, never another**: the final's smaller file (`companions.post`) once the harness has made it and it passed its checks, else the final (a final named before 14 Nov has no `post`: the final, as before; a smaller file that failed or came out no smaller: the final, and the page says why). When `final.posts` is `"final"` (a final of 60 MB or less, as named, or the user's choice) the final itself goes out and no smaller file is waited for. The page's `save` step downloads it. Never pick, swap or make a file yourself, and never write `final.posts`: when the user wants the other file to go out, tell them to tap it on the Release page ("Post the final" or "Post the smaller file", in the final's column); the chip "Posts the final itself" or "Posts the smaller file" tells you they did. While the smaller file is still being made, nothing is posted.

### The go card

The user's go is given one platform at a time: on the platform page by working through its steps, or in the chat ("Post TikTok", "go for TikTok"). On a go in the chat, answer with one card that asks, in `review/cards.json`, the same turn, and nothing else for that platform until it is answered. Its shape (the show recipe's card that asks, with the fields the harness reads for a post):

```
{
  "type": "card", "id": "GO-release-tiktok-1", "at": "release", "for": "tiktok", "updated": "<now, ISO>",
  "title": "TikTok, from sample_studio, by hand.",
  "sub": "Only TikTok. Instagram gets its own go.",
  "quote": "<the text exactly as it will be posted>",
  "fileLine": {"name": "The Lighthouse - FINAL captioned.mp4", "sub": "1:09, 60 MB", "path": "cut/renders/v236-master-small.mp4"},
  "text": ["Save the video to your phone, copy the caption, open TikTok, turn on AI-generated content and turn off auto-captions, post it, then paste its link on the TikTok page."],
  "note": "<any note of yours, one or two sentences; leave the key out when there is none>",
  "ask": "yes", "yesLabel": "I posted it", "noLabel": "Not now"
}
```

- `id`: `GO-release-<platform id>-<n>`, `n` counting up per platform (a new card for the same platform closes the old one with `"answer": {"note": "replaced by GO-release-tiktok-2"}`). `at` is `release`, `for` the platform's id: the card shows at the gate.
- `title`: platform, account, "by hand".
- `sub`: "Only <platform>. <the platforms sharing a text with it> get their own go." ("The others get their own go." when it shares nothing.)
- `quote`: each posted part exactly as it will be posted, facts filled, joined as the platform joins them. Several parts: `Title:\n…\n\nDescription:\n…`. With a reply on X or Threads, the reply last, as `Reply:`. The harness shows it as written, line breaks kept, nothing removed.
- `fileLine`: the file that goes out (above) by its name, its length and size, and its path. Never the 480p preview.
- `text`: the platform's steps by hand, in order, in one or two sentences.
- `yesLabel` is "I posted it", `noLabel` "Not now".

On the yes, set `"answer": true` on the card; if `send.posted` is not there yet, write `send.posted` `{at}` (the page then shows "Posted, link to add"), open its row in `published-links.md` as `add (posted by hand)`, and ask the user for the link. On the no, set `"answer": {"option": "no", "at": "<now>"}` and do nothing else for it.

### Recording the post

- When the user pastes the link on the platform page, or presses "I posted it, link later", the page writes `send.posted` and puts a chip in "Alma sees" that goes with their next message. Take it from there: write the platform's row in `published-links.md` at the studio root, as the flow note 12 Release says (the link with tracking parameters stripped, the date and time beside it; `add (posted by hand)` while the link is still to come).
- When the user tells you in the chat that it is posted, or sends the link there, write it yourself: `send.posted` `{at, link?}` in `social/release.json` (the link on the platform's own site, tracking parameters stripped), then the row in `published-links.md`. Never guess whether a post went up.
- A file written before this copy may still hold `send.asked`, `go`, `scheduled`, `sending` or `failed` for a platform. Nothing in this copy acts on them: ask the user whether that post went up, and once they say, write `send.posted` (with the link when they give it) or clear `send` to `{}`.

### By hand

**Reddit goes to two subreddits every time**: r/aivideo and r/aivideos, the same title and the same first comment in each. Write the account as "r/aivideo and r/aivideos" and your `hand` steps for r/aivideo (`open` opens r/aivideo); the page itself adds, after your `link` step, one step to post the same in r/aivideos (its Open and the copy buttons) and a second link box, and says above the steps that it goes to both. The two links: r/aivideo's is `send.posted.link`, as before (a file with one link reads as r/aivideo posted); r/aivideos' is `send.postedIn.aivideos` `{at, link?}`. A pasted link goes in the box of the subreddit it names; a link from any other subreddit is refused. Each can be replaced or taken out on the page. Reddit is posted only when both are in; the chip of a pasted link names the subreddit and says which one is still to come. The places are data in the harness (`platforms.ts`, `places`), so a third subreddit is added there, not in your steps.

`upload.hand` is the list the page shows as numbered steps, in your order. The page knows a step by its `id`: `save` (a download of the final, full size), `copy` (copies the first posted part) or a posted part's id (`title`, `caption`, `comment`, `description`, `tags`, `text`) or `copy-<part>` (copies that part's exact text, shown on the step), `open` (opens the app's site), `link` (the user pastes the post's link, or says "I posted it, link later"). Any other id is a check the user ticks; word it as what the user did ("I turned on AI-generated content"). Ticks are written as `done` on the step; a pasted link is `send.posted.link`, checked to be on the platform's own site. X's reply by hand is a step of its own, `copy-reply`, right after the post's: the page adds it when your steps have none for it (worded "Copy the reply and post it as a reply to your post.") and writes it into `upload.hand` when it is ticked; write your own `copy-reply` step only to word it otherwise.
