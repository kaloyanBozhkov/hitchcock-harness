# Take faults

What the judge looks for in every finished Blender take, across films. The app's QC recipe says how a take is judged ("A Blender take"); this file says what counts as a fault.

- **This list comes with the app, and an update may change it. Nothing is written here by hand.** The user's own entries and corrections go into `take-faults-mine.md` beside it, which no update touches. An entry there with an id of this list takes the place of the one here, whole; one with a new id comes on top.
- **Every entry has the eight lines below,** in this order. The heading is the entry's id, small letters with hyphens, then its name. An id never changes and is never used again.
- **Redo** is the one part of a take that a new try would change: set, placing, framing, movement, talking or look. `the owner` means no new try can mend it: it goes to the user. More words may follow after a `;`.
- **Settled by** says what decides when a measured number and the picture disagree: `number (its name)` or `picture`. A number settles only what it measured: where it is missing, or is about something else than what you see, the picture decides.
- **Limits marked with a star (\*)** are the ones the studio's own checks and its kit use. The others are starting values.

## hand-through-body · A hand or a thing goes through a body
- Looks like: a hand, a sleeve or a held thing disappears into a chest, a belly, a head or another character.
- Spot it: movement strips; then, wherever the overview shows a hand near a body and no strip does, extra frames of that moment. Look for the body's surface closing over the fingers. Measured: deeper than 0.02 m on a body 1.70 m tall\*, or than 0.04 m on any body where the hand lies still on it.
- Really bad when: it can be seen on two neighbouring frames.
- Small when: only a sleeve's edge goes in, or less than a finger's width.
- Settled by: number (hand_depth, hand_rests, prop_depth); the picture when it did not run.
- Redo: movement.
- Not a fault when: the hand lies on the body (on the hips, round somebody, on a thigh) and only presses into it a little, or passes in front of it with its whole outline in sight.
- From: the user's list, 25 Dec 2026; "hand was entering body", the user at first sight of a clip, 25 Dec 2026.

## covers-the-other · One character covers the other
- Looks like: a hand, an arm or a head hides the other's face, or a hand lies on the other's body for no reason in the scene.
- Spot it: the overview, then full frames wherever two characters overlap.
- Really bad when: the face of the one who is speaking is hidden for 0.3 s or longer.
- Small when: a hand or an arm rests in front of the other's body, or the face of the one who listens is hidden for a moment.
- Settled by: picture.
- Redo: placing.
- Not a fault when: a hand passes in front during a gesture and no face is covered, or the scene asks for it (a hug, a pat on the shoulder, one behind the other on purpose).
- From: the two-character clip of the reel, 25 Dec 2026.

## hand-over-face · A hand over the face that doesn't belong there
- Looks like: one's own hand passes or stays before the face or the head and hides a part of it: a wave that swings across a cheek, a gesture held before the mouth.
- Spot it: the overview and the movement strips, wherever a hand is as high as the chin. Measured (face_covered): a hand lies over more than 0.01 of the head in the picture for half a second (12 frames) or longer.
- Really bad when: it hides the eyes or the mouth of the one who is speaking on two neighbouring frames or more, or any part of a face for half a second (12 frames) or longer.
- Small when: it only crosses the edge of the head or the hair, or is gone within half a second.
- Settled by: number (face_covered) for how long it lasts; the picture for what it hides, and when the number did not run.
- Redo: movement.
- Not a fault when: the movement belongs at the face (a facepalm, thinking, drinking, wiping an eye), the hand is beside the head with a gap, it is another one's hand (that is `covers-the-other`), or it goes into the head (that is `hand-through-body`).
- From: the wave's first clips, 26 Dec 2026.

## feet-slide-or-float · Feet slide or float
- Looks like: a foot glides along the floor while it carries the weight, or hangs above the floor.
- Spot it: movement strips, the feet against a mark on the floor; then extra frames cropped to the feet. Only when feet are in frame.
- Really bad when: it is seen in one whole step, or for longer than 0.3 s.
- Small when: a foot drifts by less than its own width, or floats by less than its sole's thickness.
- Settled by: number (foot_slide, foot_height); the picture when they did not run.
- Redo: movement.
- Not a fault when: no foot or no floor can be seen, the foot is lifted in a step, or a turn pivots on the ball of the foot.
- From: the user's list, 25 Dec 2026.

## frozen · Nobody moves
- Looks like: a still picture: only a mouth moves, and heads, hands and bodies stay where they are. Or the one who speaks stands like a statue while only the other moves. A breath or a blink alone is no movement.
- Spot it: the strip of the still stretch; its first tile against its last. The list of pictures says how far heads and hands move there, and for how many frames nobody moves. The list also names a stretch in which the one who speaks doesn't move. No still stretch on the list: fine, but where the list says that the camera moves in a shot: there it can't measure a still body, so go by that shot's movement strips.
- Really bad when: for 24 frames or more in a row nothing but a mouth or an eyelid moves by more than 0.5 % of the picture's height (10 px of 1920, 3 px on a strip's tile), and it isn't only the take's last second; or for as long the one who speaks doesn't move while speaking. A starting value: it rests on one clip.
- Small when: it lasts 18 to 23 frames, or it is longer and only in the take's last second.
- Settled by: number (nobody_moves, talks_still); the picture when it was not measured.
- Redo: movement.
- Not a fault when: it is shorter than 18 frames (0.75 s), as when one waits before the first word; the scene asks for a freeze; or one who listens is still while the other moves.
- From: the user's list, 25 Dec 2026.

## jerky · A jump in a movement
- Looks like: a limb or a head is somewhere else from one frame to the next, with no cut between.
- Spot it: movement strips at the largest changes inside a shot; for the frame the list names, and for the next largest changes it names, ask for the frames right before and after. Measured (jump): a hand's or a head's speed against the body changes by more than 0.055 m from one frame to the next, on a body 1.70 m tall\*.
- Really bad when: the jump would be seen at normal speed.
- Small when: a movement only starts or stops a little hard.
- Settled by: picture.
- Redo: movement.
- Not a fault when: there is a cut between the two frames, or a quick gesture goes the whole way in even steps, or only the outline changes, drawn anew every few frames as the list of pictures says, and the body under it moves evenly.
- From: the user's list, 25 Dec 2026.

## arm-twisted · An arm is twisted
- Looks like: an arm that hangs at rest is turned about its own length: its blocks stand askew on one another, in a zigzag, with torn corners; a sleeve is wrung like a cloth.
- Spot it: full frames and movement strips, the shoulders and the elbows of arms at rest; the two arms against each other. Measured (arm_twist): more than 45 degrees for half a second or longer.
- Really bad when: the arm looks broken: a corner sticks out at the shoulder or the elbow, or the inside of a block shows, in a close or a medium shot.
- Small when: one has to look twice, or the character is small in the frame.
- Settled by: number (arm_twist); the picture when it did not run.
- Redo: movement.
- Not a fault when: it stands out to the side without being turned (that is `arms-held-out`), it is making a gesture, is folded or holds something, or only one frame of a swing shows it.
- From: the review of the blocky baker's talk, 25 Dec 2026.

## arms-held-out · The arms stand out from the body
- Looks like: an arm at rest stands out to the side like a scarecrow's, the upper arm's corner up beside the neck or the head, though it makes no gesture.
- Spot it: full frames, close shots most of all, where the hands are out of the picture: both shoulders and upper arms. Measured (arm_out): an upper arm at rest more than 33 degrees from straight down on a body made of blocks, 40 on a round one, for 0.75 s or longer.
- Really bad when: an arm keeps it for a second or longer in a close or a medium shot, and it looks stiff or broken at the shoulder.
- Small when: one has to look twice, it lasts less than a second, or the character is small in the frame.
- Settled by: number (arm_out); the picture when it did not run.
- Redo: movement.
- Not a fault when: the arm makes a gesture, the hand lies on the hip, the arms are folded or hold something, or the scene asks for the pose.
- From: the blocky baker's close shots, 26 Dec 2026.

## mouth-off-the-words · The mouth doesn't follow the words
- Looks like: shut on an open vowel, flapping in a pause, or late by more than two frames.
- Spot it: the speaker's mouth strips beside the words and their times.
- Really bad when: three words or more of one line are off, or the mouth stays shut through a line and nobody else's says it. A word is off when its open vowel is shut, or the mouth is open in a pause, for three frames or more.
- Small when: one or two words of a line are off.
- Settled by: picture.
- Redo: talking.
- Not a fault when: the mouth is shut on m, b or p, rests in a pause, or is out by two frames or less. Or a mood named over the tile asks for it: teeth in a pause of an angry or a laughing line, a small round open mouth in a pause of a surprised one. Another's mouth says the line: that is `wrong-mouth`, and only that.
- From: the user's list, 25 Dec 2026.

## wrong-mouth · The wrong one speaks
- Looks like: the listener's mouth moves with the line, or the speaker's does not move while the other's does.
- Spot it: everybody's mouth strips beside who has the line.
- Really bad when: always; one line is enough.
- Small when: never.
- Settled by: picture.
- Redo: talking.
- Not a fault when: both have a line at that moment, the listener's mouth only changes with the face (a smile, a gasp), or it looks open but keeps one shape: that is its mouth at rest.
- From: the user's list, 25 Dec 2026.

## words-wrong · A line is missing, cut off or said twice
- Looks like: not to be seen; to be heard.
- Spot it: the transcript against the lines, and the time after the last word: under 0.45 s is short\*.
- Really bad when: a word of the script is not heard, or a line is heard twice.
- Small when: every word is there and the time after the last one is short.
- Settled by: number (the transcript).
- Redo: talking; a new recording is asked for first, since it may cost something.
- Not a fault when: the transcript only spells a word or a name another way.
- From: the flow's checks of a take, 25 Dec 2026.

## eyes-at-nothing · Eyes at nothing
- Looks like: the eyes look past the lens, or past the one they talk to.
- Spot it: full frames of every shot. Measured: more than 26 degrees off the lens alone, 30 with others in the shot\*.
- Really bad when: it lasts for most of a line.
- Small when: it is a glance, or between two lines.
- Settled by: picture.
- Redo: movement.
- Not a fault when: the scene gives them something to look at there, or they look away to think.
- From: the user's list, 25 Dec 2026.

## face-dark · The face is too dark
- Looks like: the face lies in shadow, or is the darkest thing in the frame.
- Spot it: full frames, then the same frame as small as on a phone; the face against the rest.
- Really bad when: the face is so dark that its skin has lost its own colour, as if no light fell on it; or the mouth or the eyes can't be read at the size of a phone.
- Small when: the skin keeps its colour, but one has to look twice to read the mouth or the eyes.
- Settled by: picture.
- Redo: look.
- Not a fault when: the character's skin is dark by design and light falls on it, the face reads well and is only darker than a light wall behind it, or the scene is a silhouette or a dark place on purpose and the eyes can still be read.
- From: the user's list, 25 Dec 2026.

## face-blown-out · The face is burnt out
- Looks like: skin burnt to flat white or yellow, with no shape left in it.
- Spot it: full frames, the side of the face the light comes from. Measured: more than 1 % of the skin at full white\*.
- Really bad when: the patch is the size of an eye or larger.
- Small when: the patch is smaller.
- Settled by: number (blown); the picture when it did not run.
- Redo: look.
- Not a fault when: it is a small shine on an eye, a nose or a wet lip, or the skin is that pale by its model.
- From: the look's own check, 25 Dec 2026.

## melts-into-background · The head melts into the background
- Looks like: the edge of the head is lost in what is behind it.
- Spot it: full frames; follow the outline of the head and the hair all round. Measured: an edge under 0.085\*.
- Really bad when: half of the head's outline is lost.
- Small when: a shorter stretch of it is lost.
- Settled by: picture.
- Redo: look.
- Not a fault when: only the clothes are close to the background, and the head stands clear.
- From: the user's list, 25 Dec 2026.

## cut-off · Something is cut off by the frame
- Looks like: a head, or a hand that is making a gesture, is cut by the edge of the picture.
- Spot it: full frames; every shot's first, middle and last. Measured: the top of the head above 8 % of the frame's height, or the chin below 65 %, on a close shot\*, or more than 15 % of the head's width past the side. Outside these limits with nothing cut: fine.
- Really bad when: a face is cut, or a hand while its gesture is the point of the moment.
- Small when: a good part of the hat or of the hair is cut, or a hand during a gesture that isn't the point of the moment.
- Settled by: picture.
- Redo: framing.
- Not a fault when: arms or hands at rest leave the frame or are cut by its edge in a close or medium shot, on any body, an ear or the hat's edge touches it, the shot is an extreme close-up on purpose, or somebody walks in or out of the frame.
- From: the user's list, 25 Dec 2026.

## wrong-size · Something is the wrong size
- Looks like: a character is too big or too small against the set, a prop or the other one.
- Spot it: the overview, then full frames; the heights in `previz/film.json`.
- Really bad when: anybody would notice it at once.
- Small when: it is only seen when the two are compared.
- Settled by: picture.
- Redo: placing; a height is asked about first, since it holds for the whole film.
- Not a fault when: the film gives them those heights, or one simply stands nearer the camera.
- From: the user's list, 25 Dec 2026.

## jump-at-cut · Somebody jumps at a cut
- Looks like: someone has another place, side or pose after a cut, or a held thing appears or is gone.
- Spot it: the last frame before each cut against the first frame after it.
- Really bad when: two have swapped sides, or something held appears or goes.
- Small when: a hand or a head is a little elsewhere.
- Settled by: picture.
- Redo: placing.
- Not a fault when: the scene jumps in time or place at that cut, only the camera changed its side of one person alone, or a closer shot of one leaves the other out of the picture.
- From: the flow's checks of a take, 25 Dec 2026.

## flicker · Flicker
- Looks like: light, a shadow or a texture blinks while nothing moves.
- Spot it: the frames the list calls unlike the one before and the one after; ask for one of them and its two neighbours. Then the edges and the shadows on the movement strips.
- Really bad when: it is seen on a face, or over a quarter of the frame.
- Small when: it is a thin edge, or a small spot in the background.
- Settled by: picture.
- Redo: look.
- Not a fault when: the scene has a light that flickers (a fire, a broken lamp), or it is the outline, drawn anew every few frames as the list of pictures says.
- From: the reel's first renders, 25 Dec 2026.

## stand-in-left · A stand-in is left in the picture
- Looks like: grey, pink or untextured parts: a grey figure, a plain box where a prop should be, one flat colour behind everybody where the scene names a place.
- Spot it: full frames of every shot, the background and the edges too.
- Really bad when: always; one frame is enough.
- Small when: never.
- Settled by: picture.
- Redo: set.
- Not a fault when: the thing is grey or plain by its own design, or the scene names no place, or its script asks for a plain colour: then a plain background is right, whatever its colour.
- From: the user's list, 25 Dec 2026.

## broken-body · A broken body
- Looks like: a gap at the neck or an elbow, torn skin, pale patches round closed eyes, the inside of a head.
- Spot it: full frames where a limb is bent most, and at a blink.
- Really bad when: there is a hole one can see through, or a part has come off.
- Small when: a seam, a crease, a pale patch or a tear one can't see through, and a viewer would see it on a phone at normal speed: it shows on the full frames as they are, not only enlarged. One miss for each character, at its worst place, however many spots and shots show it.
- Settled by: picture.
- Redo: the owner; it is in the model, and no new take can mend it: they can ask for a new version in the Workshop.
- Not a fault when: it is found only on an enlarged picture or a single frame; or the character is made of separate blocks, and the gap between two of them is its design. A tear across one block is a fault.
- From: the reel's first characters, 25 Dec 2026.
