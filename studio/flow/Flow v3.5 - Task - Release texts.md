---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · Release texts

Open this page before you write or change any title, caption, description, first comment, reply, tag list, thumbnail text or contest entry text.

## The card rules this moment needs
Rules 1, 6 and 9 of [[Flow v3.5 - Card]].

## When to start
The texts can start from the film's first takes, with no cut or master needed: a background agent drafts them while the renders and other work run, and the user never waits for a master to work on them. Posting, the final and the cover frames still wait for the final; the thumbnails can come later ([[Flow v3.5 - 12 Release]], step 14).

## The user's text
- Mechanics are handles, typos and a link that does not resolve. Nothing else of the user's text changes: not its order, its tone or its length.
- A text the user gives in the chat (a title, a description, the tags, which text goes on which platform) is written straight into those platforms' boxes in `social/release.json`, word for word. Say what you wrote. It is never put behind a note with buttons or asked about again.
- Candidates, two or three with what each one does, are only for a field the user has not written or picked. Write them into `social/release.json`, where they show as options under the field's box on the platform's Release page. The pick is made there, and only there: a tap on an option puts its text in the box, where the user can edit it. Tell the user on one card in "Waiting for you" (`"at": "release"`, no options) that the candidates are ready, with the link to the platform's Release page; the card carries no pick of its own. To offer another candidate, add it to the field's options, not as a note with buttons. How the file is written: the app's release recipe, `recipes/release.md` in the app's folder.
- The user's first pick or own text for a title, or for the main text, is set on the other platforms by the page itself, in the same write; you do not copy it across. Each platform can then be changed on its own page.
- When a line changes, check the other platforms' texts for the same claim.

## Writing a candidate
- Keep the twist out of every hook, title and thumbnail.
- Claim only what the film shows; check every story claim against the script.
- Lead with the film or one concrete image, never with the fact that it is AI. A specific hook: a proper noun, a number, a line of dialogue.
- Every title in title case, on every platform that has one.
- The tools go last, in a flat first-person credits line. Do not argue and do not ask the audience for anything.
- Tags go in a field of their own, marked as tags (the app's release recipe), so the page shows them in its Tags box; hashtags inside a caption or a description too. Start the tag candidates from the tags the user used on the film before.
- Making-of numbers (days, hours, cost) stay facts for the user to confirm on the Release page; never write a value yourself.

## Limits, checked against the written rule
- Check every limit against the written rule, never against your summary of it: a contest's rules as saved word for word in `refs/contest-rules.md` and quoted in `brief.md` ([[Flow v3.5 - 1 Setup and story]], step 5); a platform's limits as this page and [[Flow v3.5 - 12 Release]] write them. A platform's own rules text is not saved anywhere yet: if a rule is not written down, say so and ask.
- X: under 240 characters, no hashtags, no link; the post and its first reply go out together.
- YouTube title, Shorts and long-form alike: a concrete premise of 41 to 70 characters, in title case, the premise in the first words (a phone shows only those); never "AI", "(Short Film)" or a trailer as the hook; the twist kept out. Two or three candidates, and the user picks. This is the title rule's one home. The description: [[Flow v3.5 - 12 Release]], step 19.
- A long-form description follows the same shape as the Shorts one unless the user says otherwise (the working rule until a long-form film shows otherwise).
- Reddit: the first comment goes up straight after the post and ends on one question about the story that does not give away the twist.
- No LinkedIn. Threads is its own post.

## Thumbnails
A thumbnail round is an image round: a background agent makes it and looks at the results; you write the card and `taste.md` from its report. Show the options on a card that holds the pictures. One cover frame serves every platform that takes one.

## Picks and posting
- Every release choice the user makes goes into `taste.md`, with your prediction made before the round and whether it was right.
- Every post goes out only on the user's go on that platform's Release page, one platform at a time. The user posts by hand; you write the texts, the steps by hand and the record.
- Each link goes into `published-links.md` at the studio root the moment the user shares it.

Platform by platform, and the records: [[Flow v3.5 - 12 Release]].
