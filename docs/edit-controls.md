# The Edit page's controls, and what each does to the cut

Every button, key, drag, slider and menu entry of the Edit page, and what it does to the cut file. "The cut" is the
working cut: every change below is one step in the History tab, which ⌘Z takes back and ⇧⌘Z gives again. "Nothing"
means the cut is not changed (the control only selects, plays, opens or asks).

The sample films of sample-data mode (`MOCK=boards npm run dev`) have something for every control below:
`the-lighthouse` (the picture on V1 with its sounds on A1, effects with options, subtitle lines, several takes a scene),
`sample-cleaned-dialogue` (a cleaned dialogue track under A1, over a whole shot and over part of one),
`sample-takes-inbox` (new takes that came back) and `sample-wide-portrait` (a 16:9 brief over a 9:16 cut).

## Faults found and fixed

| What | Seen | The fix |
|---|---|---|
| The Inspector's Speed dial (the "slider") | Dragged and held still for 1.5 s, the row kept the value mid-drag, was drawn again for the new speed and dropped the drag: the dial stopped following the pointer and the speed stuck at the value of the pause. | The row keeps the value only once the dial is let go (then rests 1.5 s, as before). |
| "Keep only this one selected" (right-click on one of several selected clips) | Kept the clip clicked first, not the one right-clicked. | It keeps the clip right-clicked. |
| "Just one" (the bar, several selected) | Its hover says "Keep only the clip clicked last"; it kept the clip clicked first (a ⌘-click added a clip without making it the one clicked last). | A ⌘-click makes the added clip the one clicked last (also where a ⇧-click range starts). |
| A cleaned shot dragged onto its neighbour | Its sound went to "Dialogue 2", made between A1 and A4; the cleaned clip stayed on A4, no longer over its original: the pair came apart, and later edits left the clean behind. | The cleaned clip goes along onto a cleaned track of "Dialogue 2" ("Dialogue 2 demucsed"), and tracks made beside a track go under its cleaned tracks. |
| The new-takes stepper | The take stepped to was scrolled to the window's foot, under the floating "1 shot selected" box. | A take's row scrolled to stops above the box. |

Found later and fixed:

| What | Seen | The fix |
|---|---|---|
| A shot dragged over its neighbour lost its sound | Its picture went to V2 and its sound to "Dialogue 2" with nothing tying them: deleting the moved shot left its sound (and, on a cleaned shot, its cleaned voice, which is the one heard) in the cut; a nudge moved the picture and left the voice a frame behind. | The two get one `link`, so a delete, a nudge or a trim takes both, and the cleaned clip follows. |
| A drag that sticks (a slider that seemed to break now and then) | The timeline's drags (clips, ends, joins, fade dots, the level line and points, dissolve edges, the playhead, the box) listened only for the pointer's move and up. A pointerup that never came (let go outside the window, a pen or a touchscreen cancelling, the window losing focus) left the drag following the pointer until the next click, which then made the edit. The marker flags, the speed dial, the viewer's edge and the Takes view's playhead held the pointer but did not end on a lost capture, a lost focus or a lost pointerup. | A cancel, a lost capture, the window losing focus or the page hidden drops the drag (nothing changes); the first move with no button held lets it go where it was held; a new press ends any drag still open. A drag left open by a lost pointerup made the next press dead (the old drag's ending cleared the new drag too); now the old drag is ended before the new one is set up, and an ending clears only its own drag. |
| A drag held while another change landed | A timeline drag made its edit on the cut as it was when pressed, so a change that landed while it was held (the Inspector's rest, D, Alma's version) was overwritten on release. | The edit is made on the cut as it is at release. |
| "Just one" after a ⇧-click range | It kept the clip the range started from, not the clip ⇧-clicked (its hover says "the clip clicked last"); a ⌘-click taking the lead out fell back to the first clip of the list. | The ⇧-clicked clip leads, and a lead taken out falls back to the clip clicked before it. |
| A lead taken out after a ⇧-click range | ⇧-click c16 from c12, then ⌘-click c16 out: the lead went to c15, the range's last clip in track order, which nobody clicked, so "Just one" kept c15. | The range's clips go first in the list and the anchor just before the clip ⇧-clicked, so the lead falls back to the anchor (c12). |
| "Split here" said ⌘B | The menu entry splits at the frame under the pointer; its hint said ⌘B, which splits at the playhead. | Its hint says "at the pointer". |

Nothing found broken was left.

## The toolbar and the header

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| Pointer | button, A or V | nothing: the tool |
| Blade | button or B, then a click | splits the clip (and its linked picture or sound) at the frame clicked; one step |
| Undo / Redo | buttons, ⌘Z / ⇧⌘Z (Ctrl too) | the cut before / after the step; off when there is none |
| All before / All after | buttons (⌥⌘Y / ⌥Y) | nothing: selects |
| Add a file… | button | opens the file list; its Add puts the file at the playhead, one step |
| Create subtitles | button (while the cut has no lines) | nothing until Alma's drop; asks her |
| Ask Alma | button | nothing: her box with the selection |
| Hear everything | the status line, while a track is heard alone | nothing |
| Render master / Render master again | header button | saves the cut as a version first when it has edits, then renders |
| More renders | header menu (Smaller file, loudness) | renders only |
| Export FCPXML | header button | saves a version, downloads its FCPXML |
| Versions menu | the version button: a row, Open, the pencil, Name it | a row opens that version as one step |
| Save | button, ⌘S, the name field | writes a version, the cut unchanged |
| 480p pill, Render it | the save line | renders only |
| QC chip | the save line | renders the 480p and checks it |
| Update the timeline | the line under the header (planned parts pending) | brings the film's new planned parts in, one step |
| Switch to <the brief's frame> | the line under the header (brief and cut disagree) | sets the cut's width and height, one step |
| Play the final edit / Ask Alma to bring the timeline up to … | the line under the header | nothing / her box |
| Dismiss | the error banner | nothing: clears the message |
| Back to the cut | the bar while viewing an old version | nothing |

## The viewer and the notes

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| To the start, back a frame, play/pause, on a frame, to the end | the buttons under the picture | nothing: the playhead |
| Space, J K L, ← →, ⇧← ⇧→ | keys | nothing |
| Full screen | the button on the picture, F | nothing |
| Where the film is, Play | the bar along the foot of the full-screen picture (dragged, set, ← →), its Play button | nothing: the playhead; moved while playing it pauses there |
| 480p / 1080p | the switch on the picture | nothing |
| C held | key | nothing: the 480p while held |
| ↑ ↓ shot by shot | keys, in the full-size check | nothing: the next or previous shot's first frame |
| The viewer's edge | drag, ← →, a double click | nothing: the column's width; a drag ends where it was on a lost focus or a lost pointerup |
| Back to the film | the viewer, while a take is watched | nothing |
| Bookmarks: M, [ and ], a flag clicked, dragged, named, deleted, its menu | keys, the ruler | adds, moves, names or takes out a marker, one step each; a flag's drag taken away leaves it, a lost pointerup lets it go |
| + Marker here | the notes; also the menu's Marker here | adds a marker with words, one step |
| Note to Alma | the notes | nothing: her box about the playhead's moment |

## The timeline

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| Select | click, ⌘-click, ⇧-click, ⌥⌘-click, a box, ⌘A, Esc, Y ⌥Y ⌘Y ⌥⌘Y | nothing |
| Move | drag a clip: along, onto its neighbour (⌥ pressed once the drag has begun, on V1), to another track, ⌘⇧ (shuffle), several | moves the clip and its linked picture or sound; over a neighbour onto V2 / "Dialogue 2", the two keeping one link. On V1 a plain drag that would cover a neighbour without being held over another clip moves nothing and says how |
| A clip of V1 dragged onto another clip or a join (`moveShot.ts`) | drag along V1, the pointer held over another clip's middle or within 12 px of a join (dragTake's zones); a run of touching V1 clips selected moves as one | over the middle: the whole clip marked "Replace", and the drop puts the dragged clip in its place exactly as it is (trim, speed, label, its own sound, its subtitle lines and bookmarks), the clip landed on and its sound go (remembered on it), its old place closes up: "moved … in place of … at …; its old place closed, the film n f shorter"; near a join: the "Insert" line, and it goes between the two, its old place closed: "moved … between … and …"; on the join it sits at: no mark, nothing; over its own place or an empty stretch: the plain move. ⌥ pressed once the drag has begun: the old way, over the neighbour onto the track above (⌥ at the press is Option-click, which picks the clip for the message). One step each, ⌘Z; the step's words carry the lines it takes out of the film and the placement check |
| Trim | drag either end; ⌥-drag one edge alone | the clip's in or out; what follows closes up (R off: stays) |
| The join | drag a cut between two touching clips | one longer, the other shorter |
| Fade dots, level line, level points | drag; ⌥-click adds a point, a click and Delete takes it out | the clip's fades, gain, gainPoints |
| Nudge | , and . (⇧: five) | moves the selection a frame, one step when the keys rest |
| I / O | keys | trims the head / tail to the playhead |
| Split at the playhead | ⌘B | splits the selected clip (or the picture under the playhead) |
| Delete | Backspace / Delete, the bar's bin | takes the clip out; what follows closes up |
| Copy, cut, paste | ⌘C ⌘X ⌘V, the menus | copies; cut takes out; paste puts in at the playhead |
| Mute the selection | D | mutes the selected clips, or unmutes them when all are muted; one step; nothing on a subtitle line |
| Snap, ripple | N, R | nothing: how drags behave |
| Zoom and scroll | + −, ⌘/⌥-scroll, pinch, the zoom buttons, Show the whole film, a plain wheel | nothing |
| The ruler, the scene band, the film strip | click and drag | nothing: the playhead |
| A drag held at the edge | drag | scrolls on; lands where let go |
| A dissolve's or cross-fade's length | drag the band's left or right edge (a slider) | the later clip's dissolve, two frames for each frame dragged (both sides of the join); a press without a drag: nothing |
| Any drag taken away | a pen or touchscreen's cancel, the window losing focus, the page hidden, a pointerup that never came, a change landing while held | cancelled: nothing; a lost pointerup: let go where it was held; a change that landed while held is kept |
| n new take(s) | the mark on a clip | nothing: the newest take in place as shots selected |

## A clip's right-click menu, and its panels

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| Speed of this shot / of all of S# / of these n clips | menu, then the panel | the clips' speed; what follows moves on |
| Level… | menu, then the panel: − +, typed, the slider, presets, Done, Enter, a click away, Esc | the sound's gain (Esc: none) |
| Fade in and out… | menu, then the panel: presets, typed, − +, Done, Enter, Esc | the clip's fadeIn / fadeOut, on that clip alone |
| Smooth the change | menu, on a sound after another piece at another level | fadeIn and fadeInFrom from the level before |
| Mute this clip / Unmute this clip | menu | the clip's muted, that clip only |
| Mute these n clips / Unmute these n clips | menu, several selected | muted on all of them, one step |
| Play the original here / Play the cleaned here | menu, on a cleaned pair | unmutes one of the pair, mutes the other |
| Mirror this shot / Stop mirroring | menu | the picture's flip |
| Retype… / Split into lines to edit | menu, on a subtitle line / an .srt; Enter on a selected line | the line's words / one line a cue |
| Unlink / Link again | menu | unlinked on the pair; linked again: the sound back to its picture |
| Move to another track › | menu | the clip alone to that track, same time |
| Replace with another take › | menu | the shot and its sound on the other take, same place and length; a clean comes off, marked |
| Replace with another file… | menu, on a sound | the sound's file, same place, level and fades |
| Split here | menu (its hint: "at the pointer") | splits at the frame under the pointer |
| Delete this shot / this clip | menu | as Delete |
| Delete these n clips | menu, several selected | takes them all out, one step |
| Keep only this one selected | menu, several selected | nothing: keeps the clip right-clicked |
| Shot details… | menu | nothing: opens the shot's page |
| Retake this shot… | menu | nothing: her box |
| Ask Alma about this clip… / Add to what Alma sees / Add them to what Alma sees | menu | nothing: her box, a chip |
| Say something about it… / Another option for this effect… | menu, on an effect | nothing: her box |
| Redo in Seedance / Do not redo in Seedance | menu, the bar | nothing: marks the take for Alma |
| Upscale on Higgsfield… | menu, the bar, on a 480p shot in the 1080p check | nothing: her box |
| Details… | menu | nothing: opens the Inspector |
| Add an effect here… / Tell Alma about this point… / About the sound across this join… | menu, the point under the pointer | nothing: her box |
| Add a file here… | menu | nothing: opens the file list for that track |
| Carry the sound over this join… › | menu, at a join | the sound runs on past the cut, both heard |
| Dissolve between these two shots… › | menu, at a join | the later shot's dissolve |
| Cross-fade their sound too / Cut the sound hard | the dissolve's sub-menu | the later sound's dissolve / none |
| Play from here | menu | nothing: plays |
| Save this frame… | menu | nothing: downloads a PNG |
| Paste "…" here | menu | as ⌘V at that point |
| Select from here on… › | menu | nothing: selects |

## The bar under the timeline

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| Unlink sound / Link the sound again | buttons, a shot selected | as the menu's |
| Retake this shot | button | nothing: her box |
| Details | button | nothing: the Inspector |
| The bin | button | as Delete |
| Just one | button, several selected | nothing: keeps the clip clicked last (⌘- or ⇧-clicked) |
| Retype / Split into lines | buttons, a line or an .srt selected | as the menu's |
| Hear it again / Use in the film / Cancel | the listening bar (an effect's option heard in place) | nothing / the option's file in the effect's place, one step / nothing |

## The Inspector

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| Speed row | typed and Enter, presets, − +, the dial, left to rest 1.5 s | the clip's speed |
| Gain | typed, Enter or leaving the field; Esc puts it back | the clip's gain |
| Picture / Sound fade in and out | typed | the clip's fades (0 takes one off) |
| Fades in from / Fades out to | the choice, a level typed | fadeInFrom / fadeOutTo |
| Smooth the change | button | as the menu's |
| Mirrored | checkbox | flip |
| Clip muted | checkbox | muted |
| Replace with take | the choice | as the menu's |
| Play the original / Play the cleaned | button, on a cleaned pair | as the menu's |
| Confirm | button, on a placement "to confirm" | takes "(to confirm)" off the label of the shot and its sound |
| Words | the field, on a line | the line's words |
| Ask Alma / Add to Alma sees | buttons | nothing: her box |
| Open S# | link | nothing: the scene's page |
| Close | × | nothing |

## The tracks

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| M | the track's head | the track's muted (one step when the presses rest) |
| S on a sound track | the head | nothing: heard alone while the page is open |
| S on a picture track | the head | the track's solo |
| Lock | the head | the track's locked; its clips refuse every change |
| The paste mark | the track's id | nothing: where ⌘V lands |
| Add track: Video / Audio / × | the foot of the heads | a new empty track, one step / nothing |
| Rename… | the head's menu; Enter, a click away, Esc | the track's name (Esc or an empty name: none) |
| Move up / Move down | the head's menu | swaps the track with its neighbour of its kind; the ends and the subtitles refused |
| Delete track | the head's menu | the track and its clips |
| Delete empty tracks | the head's menu | the empty tracks, never V1 or A1 |
| Save as an .srt file / Create subtitles again… | a subtitles track's menu | nothing: a download / her box |

## The tabs under the timeline

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| Takes, What's next, Upscale, Renders, History | the tabs | nothing |
| A shot of a take | click, a second click, ×, the column | nothing until Use in the film |
| The playhead across the takes: its handle, the line, the names row | drag, click | nothing: the film's playhead, on into the next scene past an edge; a drag taken away stops following |
| The floating box: Use in the film, Back to the film, fold | buttons | the shots selected in the film, one step / nothing / nothing |
| A take's or shot's menu: Edit this video, Watch it, Copy its path, Shot details, Take it out, Use in the film, In place of shot n of Layout m | right-click | Take it out and Use in the film change the cut, one step; the rest nothing |
| Take the scene out, its hatched mark | button, the strip | every shot of the scene out, one step |
| A take dragged onto the timeline | drag | its shot in at the line, with its sound |
| A take or shot dragged onto a clip of the picture track | drag; held over a clip's middle, or within 12 px of a join (a quarter of a narrow clip, at least 4 px, never more than a third of it) | over the middle: the whole clip marked "Replace", and the drop replaces it (its sound with it, its edit remembered, what follows moves by the difference: "replaced … with …"); near a join: an "Insert" line at the join, and the drop puts it between the two (what follows moves later: "put … between … and …"); one step each, ⌘Z; Esc: nothing. An empty stretch and every other track: at the line, as before |
| The layouts bar | its buttons | nothing until a layout's shot is used |
| Variations | the rows under a take | as any take |
| A take filed by the placing engine (`docs/place-engine.md`) | a click, a drag, the menu, as any shot | as any shot: each piece is under the scene and planned shot its record names. A piece of another scene is drawn in that scene with a small "from S2 take 4", and its own scene's row says "in S7 shot 1" under it, a link that opens that scene. A continuous piece over several planned shots is offered as parts between its moment marks, one under each shot, a dotted edge where two parts meet (a solid edge is a change of picture); laid in, a part is a trim of the same take (never split at the mark, its trim runs on across it). A piece the engine is not sure of stays where the take's own order puts it, marked "4?", the two candidates in its tooltip, and is not laid by its number. A take with a hand record (under.json, a stands record or shots file) keeps it; a piece the engine would file elsewhere has its label in amber with the sentence why. The cut itself is never changed by the engine |
| New takes: Shift+N, Shift+P, ‹ › | keys, buttons beside the tabs | nothing: the take in place as shots selected |
| New takes · n | link | nothing: the New takes page |
| An effect's options: click, ↑ ↓, Enter, Esc | the list | Enter: the option's file in the effect's place |
| Another option… | the options list | nothing: her box |
| What's next: the rows, a tick, Take back | the tab | nothing (the tick is kept beside the cut) |
| Renders: a row played, Render it, Make this the final, Render again | the tab | renders only |
| Esc on a render played | key | nothing: back to the timeline |
| Renders: Cancel | a running render's row | nothing: the render stops, Render it again offered |
| History: a step, a version, Show them | the tab | goes to that step or version, one step |
| History: Why?, Keep, change, Take it away, Cancel | a step's row | nothing: the reason beside the step |

## Before the takes

The timeline from day one (Tell Alma the idea, the go for the first takes, Put the boards back) is not listed here.

## The phone

The phone's Edit page is view only: nothing on it changes the cut.

| Control | How it is pressed | What it does to the cut |
|---|---|---|
| To the start, back a frame, play and pause, forward a frame, to the end | the buttons under the picture | nothing: the playhead |
| A clip of the strip | tap | nothing: the playhead on its first frame |
| Full screen | the button on the picture | nothing |
| Where the film is, Play | the full-screen bar | nothing: the playhead; moved while playing it pauses there |
| Note at <time> | button | nothing: a chip about that moment in Alma's box, the box focused |
| Render this cut | the quiet line, when the cut has edits | renders only |
| The strip scrolled | swipe | nothing |

Not listed: Export FCPXML, Play the final edit and its ask, Dismiss, Back to the cut, Upscale on Higgsfield, the Open
S# link and the New takes link, which open or ask and never change the cut.
