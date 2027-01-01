# Hitchcock Harness

Hitchcock Harness is an open-source, opinionated filmmaking tool, built from the ground up to streamline the process of high-quality AI filmmaking.

https://github.com/user-attachments/assets/01586e61-e8fe-4c0c-8487-438bdc019c9a

> "Once the screenplay is finished, I'd just as soon not make the film at all. … When you finish the script, the film is perfect. But in shooting it you lose perhaps 40 per cent of your original conception."
>
> [Alfred Hitchcock, to Roger Ebert, 1969](https://www.rogerebert.com/interviews/hitchcock-never-mess-about-with-a-dead-body-you-may-be-one)

Hitchcock Harness takes him at his word: you get the film right on paper, and the app does the shooting.

See films made with it: [youtube.com/@Zero_Brainy/shorts](https://www.youtube.com/@Zero_Brainy/shorts)

Hitchcock Harness is an app on your Mac for making short AI films. You talk to an AI assistant called Alma in a chat that runs the whole film: you give her an idea, she writes the story and the script with you, makes the characters, voices and places on Higgsfield, lays out every scene, and asks you before the videos are made. The app shows the film as it grows (story, characters, locations, scenes, the edit, the release) and lets you pick, say yes or give a go with buttons. Alma is Claude Code running on your own Claude login; the pictures, voices and videos are made on your own Higgsfield account. Nothing in the app holds a key or a password, unless you add the optional reserve key (below) or a remote-access key for reaching the app from another device: both sign-ins stay with Claude Code.

New here? After installing, press **New film**, tell your idea, and ask Alma to help you set up and make your first film: she guides you through each step in the app. Or read `GUIDE.md`: your first film, step by step.

## What you need

- **A Mac.** (Linux may work; it is not tested.)
- **A Claude account with Claude Code.** The Max plan is recommended: Alma and her helper agents run for a long time on a film.
- **A Higgsfield account with credits.** Every picture, voice and video is made there and paid in Higgsfield credits. If you don't have one yet, here is an affiliate link: [higgsfield.ai](https://higgsfield.ai?fpr=zero-brainy). It helps support Hitchcock Harness if you use it to subscribe.
- These free programs on your Mac (the install below gets them all):
  - **Homebrew**, which installs the others. If you do not have it, get it from [brew.sh](https://brew.sh).
  - **Node**, which runs the app itself.
  - **ffmpeg**, which cuts, joins and renders the video and sound.
  - **Python**, which runs the studio's small tools (contact sheets, checks, the film's folders).
  - **Blender**, which Alma uses to lay out the rough preview of each scene (the previz). Everything before the previz works without it.
  - **uv**, which installs and runs the two tools that work on your Mac for free: removing the music from a sound (Demucs) and timing each spoken word (Whisper).
  - Optional, on a Mac with Apple Silicon: a faster model for timing spoken words, installed by `scripts/words-setup.sh` when you run it (about 2 GB, in a folder of its own). Without it the studio's Whisper does the same job.

## Install

Open Claude Code and point it at https://github.com/tokenosopher/hitchcock-harness: Claude will set it up. Paste this:

```
Clone https://github.com/tokenosopher/hitchcock-harness and set it up for me.
```

Or do it by hand:

1. Open the Terminal app and install the programs:
   ```bash
   brew install node ffmpeg python git uv
   brew install --cask blender
   ```
2. Install Claude Code, if you have not yet, and sign in once:
   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   claude
   ```
   Follow the login in your browser, then type `/exit`.
3. Get the app and run the setup:
   ```bash
   git clone https://github.com/tokenosopher/hitchcock-harness
   cd hitchcock-harness
   ./setup.sh
   ```
   The setup checks the programs, makes the folders the films live in, installs what the app needs (the local tools for removing music and timing words included, which can take a few minutes the first time) and adds Higgsfield to Claude Code. You can run it again at any time; it only adds what is missing.
4. Sign in to Higgsfield, once:
   ```bash
   claude
   ```
   Type `/mcp`, pick **higgsfield** and sign in with your Higgsfield account. Then type `/exit`.

## Start

In the Terminal, in the app's folder:

```bash
npm run dev
```

Then open **http://localhost:8800** in your browser. Leave the Terminal window open while you work; press Ctrl-C there to stop the app.

Two ways of running it are optional and off unless you turn them on: Alma's keeper, a separate process that keeps her replies going while the app restarts (`docs/keeper.md`), and the built app, a compiled copy you can keep running all day and update in place (`docs/built-app.md`).

## Make your first film

1. Press **New film** at the top left.
2. Give it a title and paste your idea in your own words. The rest of the form (9:16, a budget of 2,000 credits, Higgsfield voices, 1080p by Seedance 2.5) is already filled in; change only what you want different. **Project** is for films that belong together; it may stay empty. The frame is upright 9:16; click it to make the film 16:9, landscape. For 21:9 or square 1:1, tell Alma when you start: she sets it in the film's brief, and the Edit page and the renders follow.
3. Press **Start the film**. Alma makes the film's folder and writes a first story. Read it on the Story page, change it yourself or ask her to, and tell her when it is settled. Then she writes the script.
4. From then on, Alma puts every choice in front of you as a card in one list, **Waiting for you**, the most important first: pick a place, a face, a voice, say yes to a script. Tap your choices, then press **Done picking** to send them all to her at once; or just write to her.
5. When every scene's previz (the rough preview of each scene, laid out in Blender) is ready, Alma puts it on the Edit page with the price of the first take of every scene. Watch it, tell her what to change, and approve it: your approval is also the go for those first takes.
6. The **Cast** row on the film's main page shows everyone and everything in the film in three boxes: the characters who speak, the ones who don't, and the objects. Its **Cast** tab has a row for each, and each person and object has a page of its own. When a character changes look in the story (wet clothes, a coat off), each look gets its own picture, listed under that person.
7. When the videos come back, the **New takes** page lists every take you have not looked at yet and plays each one in the cut, from the shot before it; the **Shots** page shows every shot of the film in order, and **Shot details** shows exactly what was sent to the video model for one of them. The app cuts every take at its picture cuts and files each piece under the scene and shot it shows, by what is said in it and what it looks like, even a piece of one scene's take that belongs to another; the Takes view on the Edit page shows them there, every layout of a scene together. Drag a shot onto a clip of the cut to put it in that clip's place. To turn this filing off for one film, run `npm run take-place:switch -- --film <film> --off` in the app's folder (`--on` turns it back on); the takes are then filed by their own scene.
8. There is no yes to give on each version of the cut: watch it on the Edit page as it changes and tell Alma when it is ready for 1080p. Subtitles can come word by word as they are spoken, with a fade if you like, instead of whole lines.
9. **Render master** on the Edit page is the last step of the picture and sound, made once you say the film is finished. It makes two files at once: the film with its subtitles and the same film without them, both with the sound already at -14 LUFS, the loudness social apps expect. Alma puts the master on a card on the Sound page; your yes there is the film's one yes at the end, and then the master, and only the master, is copied into `studio/assets/final-cuts/`.
10. At the release, Alma offers two or three texts for each part of each platform's post (the title, the description, the caption, the tags) as options you tap and then edit, and a few cover frames; you can also pick any frame of the film as the cover. She can start the texts from the film's first takes, before there is a final (**Start the texts now** on the Release page). The first title, text and tags you set are copied to the other platforms, and you change any of them there. Threads is a platform of its own; LinkedIn is not offered. A final of 60 MB or less goes out as it is; a larger one goes out as a smaller copy the app makes. You post on each platform yourself.

A few more things you will find in the app:

- **The bell** at the top of every page lists the latest events of all your films, the cards waiting for you first, so a stopped job or a question is never missed.
- **Experiments**, in the menu: when a shot will not come out right, Alma can make it again two or three ways and put the results side by side, with what each way cost, for you to choose.
- **The Workshop**, in the menu on a computer with Blender: characters for your Blender films, made with Alma outside any film. You say who it is and how it starts (by hand, from a generated model whose price you say yes to first, or from a file of yours), look at each version side by side with its checks, give notes, and approve the one your films may use. Only your click approves, unless you let an assistant of your own do it for you: a switch on that page, off until you turn it on, and you can take back each approval. A character can have a default voice too, which you hear and choose there. A Blender film's Characters page then casts it: Cast from the Workshop. If you make videos for more than one page, make a universe for each, with its own characters and its usual style, and pick one at the top to see only those. Its logo, web address, colours and outro show there too, once you have told Alma what they are. The New film form puts a film into one, and casting then shows its characters first.
- **Posts**, in the menu once there is one: finished videos ready for Instagram, by universe, each with its cover, its caption and 3 tags. On your phone you play the video, save it and the cover to Photos, copy the text with one tap, post it yourself, and say that it is posted. Alma sets one up when you tell her which video; the app publishes nothing.
- **A film from a talk.** You tell a subject in your own words, and the pictures come after: whoever directs the film from the chat finds the best moments in what you said and offers two or three ways to show them. What the film takes from it word for word is on the record page as recorded already. `recipes/talk.md` is how they go about it.
- **The attention check.** On a vertical film Alma has the script, and later the first full cut, looked at the way a stranger with a thumb on the screen would: the opening, no shot over 3 seconds, the middle, the ending. She mends what she can, leaves your words alone, and tells you the score. Ask her at any time: "Is the hook good?"
- **On the phone** the Edit page plays the working cut as one stream; pause it and write a note for Alma at that moment. On New takes, **Ask Alma to use it** puts a take in the cut from the phone.

Every step of a film opens with a few words from Alma: what you do there and why it comes at that point. **Hide**, after her last word, hides that step's intro, and **Show intro**, left in its place, brings it back. The **Step intros** switch in Settings turns all of them off, or back on.

## How spending works

- Each new film starts with a budget of **2,000 Higgsfield credits** (change it on the New film form).
- Alma quotes in **Higgsfield credits** before she spends.
- Once you lock the script, she makes the first round of pictures and voices (the places first, then faces, clothing and each character's voice, and the rough previews of each scene) without asking again, and tells you each round's size and cost.
- **There is one approval before the videos.** When the whole film's previz is ready, it goes on the Edit page with the price of the first take of every scene. Your approval of the previz is also the go for those first takes: there is no second question. You can review every scene, its prompt and what goes into it on the **Go for the video** page. A long take (a fight, a chase) keeps its own go card.
- Every video is made first as a 480p draft on Seedance 2.5, which costs far less, unless you name another model for a film or a take (Muse Video 2, for example). The 1080p is the last paid step: once you say the cut is ready for 1080p, each draft the cut uses is finalized to 1080p, the same frames at full size, on one card with its price.
- Everything after the go (another round, the 1080p, a redo Alma proposes herself) gets its own quote and waits for your yes.
- **There is one yes at the end**, on the master: the cut, the 1080p shots and the mix have no yes of their own; you check them on the Edit page as they change.
- A redo or retake you asked for and agreed to is its own go: she makes it as soon as its plan has passed its checks, tells you in one line what it costs, and reports once when it is back and checked.
- Small things are made without asking and then listed with their cost: a still a scene or a redo needs (up to 5 credits a picture, 20 for one scene's pictures together), a sound effect, and any job under 20 credits that serves something you already asked for.
- Every paid job is written down in the film's `spend.md`, and the total shows at the top of the film's pages.

**Optional: the reserve key.** If your Claude plan's limit stops Alma mid-film, she can run on API credits instead. Put an API key from your Claude Console organization in `.env.local` as `HARNESS_RESERVE_API_KEY=…` (never in `.env.example`, never committed), then turn on **Settings → Reserve: API credits**. It is off by default, and off again with the same switch; while it is on, Alma's turns are paid from your API credits and the page shows the month's spend.

## A word on safety

Alma runs Claude Code with its permission prompts turned off, because nobody sits at a terminal to answer them. She works inside the app's `studio` folder. She is told never to delete anything without your yes on that exact name, never to overwrite a picture, a video or a version of the cut, and never to spend outside the rules above. If you would rather limit her to your own Claude Code allow rules, set `HARNESS_ALMA_PERMISSIONS=ask` in `.env.local` and restart the app: she is never asked, and anything outside those rules is refused, but she can still edit files, the studio's tools included, which the app and she run later. The app only answers on this Mac.

These are instructions she follows, not locks. To lower the risk:

- Set `HARNESS_ALMA_PERMISSIONS=ask`, as above, if you would rather she ran only the commands your own Claude Code allow rules let through.
- Give your first film a small budget on the New film form, and look at the film's `spend.md` as it grows.
- Back up `studio/assets/` and anything else on the Mac you cannot afford to lose.
- Keep keys, passwords and private files out of the app's folder.
- Only open films and libraries you made or trust: a film folder or a library from someone else can carry code that runs on your Mac.
- Do not put the app on the internet. To reach it from your phone, use Tailscale (Your phone, below). Any other tunnel needs a long remote-access key (`HARNESS_TUNNEL_TOKEN`, see `.env.example`): anyone with the key and the tunnel's address can use the app, Alma included.

## Your phone

With [Tailscale](https://tailscale.com) on the Mac and on the phone, both logged in to the same account, the phone opens the app, and no other login gets into it. On a Blender film it is also how you get to the record page (`/record/<film>`), where you record the lines you speak yourself, scene by scene. In the app's folder, start the app with this instead of `npm run dev`:

```bash
npm run dev:remote
```

It prints an address like `https://my-mac.something.ts.net:8443`. Open it on the phone. It works while the Mac is awake and that Terminal window stays open; Ctrl-C stops the app and closes the address. When Tailscale is not ready (not installed, not logged in, HTTPS not switched on), it says in a sentence what to do. HTTPS and MagicDNS are switched on once, on a web page of Tailscale's; the Mac's Tailscale name then stands in a public list of certificates, and the name alone lets nobody in.

Two things to know when you run other programs of your own over Tailscale:

- **The port.** On a port it serves, Tailscale answers in place of the program that listens there. So the app never takes 443, the usual one: it takes 8443, or 10000 when 8443 is in use, or the one you name (`npm run dev:remote -- --phone-port 8444`).
- **Names of your own,** such as `something.internal`. MagicDNS changes how names are looked up on all your devices with Tailscale: after switching it on, check on each device that yours still open.

A talk (`/talk/<name>`) is a second way to begin: you tell the story first, in parts, and the scenes are found in what you said. The sound goes up in pieces while you record, so when a call comes in or the page is closed, your Mac keeps what came up to then as a part. It takes parts of up to 60 minutes and 200 MB (10 minutes are about 8.5 MB), 50 to a talk, and begins none when less than about 1 GB would stay free on its disk. `python3 studio/tools/voices/talk.py new --title "…"` makes one and prints its link. Each part is written down on your Mac as soon as it ends, by Whisper, and nothing of it is sent anywhere: in our test 10 minutes took about a minute and 1.1 GB of memory (30 minutes: 2 minutes and 2.2 GB). A word it misheard, a name mostly, you put right by tapping it; when the same was heard elsewhere, one more tap changes those, too, and Undo brings back what was heard. The recording never changes. A part in Bulgarian needs another model first, 1.6 GB, which comes by itself, once, when 5 GB are free. Its folder and address are the day and four letters, not the title, which stays on the page; `talk.py list` finds a talk by its title.

Open `/talk` on the phone to start one yourself; it can stay on the home screen. There is one big button. **Record**, and talk. **Pause** ends the part, so the phone may lock while you think, and **Go on** starts the next. The screen stays on by itself while you record; where a phone doesn’t allow that, the page says how to set Auto-Lock. If the screen goes dark all the same, the recording goes on as long as the phone leaves it the microphone. If it doesn’t, the page says when and for how long, and goes on by itself when you look at it again. After half an hour without the microphone it doesn’t: what is there is kept, and **Go on** starts the next part. A part can be heard, recorded again or left out, and stops by itself at 30 minutes. **Add a recording** makes a part of one that is there already: a voice memo (in Voice Memos: Share, then Save to Files), or any m4a, mp3 or wav of 200 MB and an hour at most. While you record, the page says up to where your Mac has it; without a connection it goes on, and sends the rest when your Mac answers. What your Mac doesn’t have yet is kept on the phone, in the browser, also when the page is closed: open `/talk` again, and it goes up by itself. Only the last seconds before the page was closed are lost. The phone deletes the sound once your Mac has it; Safari may clear what waits there after a week without a visit. If the browser stores nothing (a private window, a full phone), the page says that it has to stay open. A part that stopped in the middle in some other way says so: press **Keep what is there**, or wait ten minutes. **Record again** keeps the old recording: press **Never mind** if you didn’t mean it, and when the new one is much shorter, the page asks which one counts. At the end, press **I’m done** and say so in the chat.

On a record page, tap **Turn on the microphone**, then Allow. Safari may ask again after a minute or so without recording. To allow it for good: the page menu in the address bar, Website Settings, Microphone, Allow.

This opens the **whole app** to your phone, Alma included, and so to whoever holds it unlocked. A device with another account gets a refusal. Never use `tailscale funnel`: that is the open internet, and `npm run dev:remote` stops when it finds the app there.

While the app runs this way, a few development pages of Next.js, which it is built with, answer before the app asks who is there. They show the app's folder, its pages and its source code, not your films or keys. Whoever reaches the address gets them: in a Tailscale network with only you in it, that is nobody.

By hand, for example for the built app (`docs/built-app.md`): run `tailscale serve --bg --https=8443 8800` once (another port than 8443 if a program of yours uses it, and never 443) (`/Applications/Tailscale.app/Contents/MacOS/Tailscale` in place of `tailscale` if the command is not found), and add two lines to `.env.local`: `HARNESS_TAILNET_USERS=` with your account as Tailscale spells it, and `HARNESS_PHONE_URL=` with the address it printed. Then start the app again. If the phone says "remote access is off", the account is not spelled as Tailscale has it. `tailscale serve --https=8443 off` ends it.

## Where things are

| Where | What |
|---|---|
| `studio/assets/films/<film>/` | Each film: its story, script, pictures, voices, takes, the cut, the record of what was spent |
| `studio/assets/talks/<talk>/` | What you told your phone before there was a film: every recording as it came, never changed or deleted, also one you left out or recorded again |
| `studio/assets/library/` | Faces, voices, characters and places saved to use again in later films, and the Workshop's models (`models/`), universes (`universes/`) and posts (`posts/`) |
| `studio/moments/` | Moments: things that worked in a film (letters that pour in, a thought bubble), as cards that say what each means and how it is called. Your own ones, and every clip, are in the library (`moments/`) |
| `studio/assets/final-cuts/<date> <Title>/` | The finished films, ready to watch and post |
| `studio/flow/` | The film rules Alma follows: a card of ten rules she is given at every start, a page for each kind of task (with the retake drawer and its tools), and one note per stage |
| `studio/assets/experiments/` | The experiments: one shot made in several ways, shown on the Experiments page |
| `chest/` | The app's list of Alma's tools by drawer, which she opens with `npm run chest` |
| `studio/published-links.md` | Where each film was posted |
| `ASKS.md` | Changes to the app you asked Alma for, written down for whoever maintains your copy |
| `docs/` | Notes for whoever maintains the app: the Edit page's controls, how a take's pieces are filed, the optional keeper and built app |
| `.env.local` | The app's settings (all optional; see `.env.example`) |
| `harness/` | The app's own working files (chat sessions, thumbnails, word times heard on this Mac, where each take's pieces were filed). Safe to leave alone |

`studio/assets/` is yours: back it up the way you back up your other work.

## What Higgsfield does in this version

Every paid job goes to Higgsfield, through Claude. Alma checks the model list and the price before each kind of job, so the names below can move on as Higgsfield adds models.

| Job | Made with |
|---|---|
| Character faces | Soul Cinema, twenty at a time for you to pick from; GPT Image 2.6 when Soul Cinema does not get there |
| New pictures of places and props | GPT Image 2.6 |
| Each place seen from every camera, painted over its rough stand-in | GPT Image 2.6 first (it also repaints or relights a view); Seedream 5.5 when it will not keep the room's shape |
| Non-human characters | Nano Banana Pro |
| Every other change to an existing picture (clothes, character sheets, a character's change of look, fixes) | Seedream 5.5 |
| Each character's short reference clip, and every scene | Seedance 2.5, always as a 480p draft first |
| A film or a take on another model, when you name it | Muse Video 2 (720p, no draft, about 1 credit a second) |
| One object replaced or changed inside a finished shot | Happy Wan, at 480p, without you naming it |
| 1080p | Seedance 2.5's finalize, the last paid step, once the cut is done: each 480p draft the cut uses comes back at 1080p with the same frames. Higgsfield's upscaler (Topaz first) is only for a take that cannot be finalized (a Muse Video 2 or Happy Wan take among them), or when you ask for it. A take rendered in Blender is full size already and needs none of this |
| Voices | Three kinds of candidate to pick from: Higgsfield's ready-made voices (free), a voice made to fit the character's face (Seed Audio, about 0.3 to 1.1 credits), and style variations of a ready-made voice (about 0.07 credits each). The one you pick is written into the film. A ready-made voice is used as it is. A voice from the face or a variation is used through its own sample: the line the character speaks in their short reference clip is cut from it, and that clip carries the voice into every scene. It is saved as a voice on your Higgsfield account only when lines must be spoken in it apart from the video (the film's lines as references for the scenes, a word fixed in the edit), and each save waits for its own price and your go |
| Spoken lines outside the video | Eleven v4, on Higgsfield |
| Music | ElevenLabs Music v2 (`elevenlabs_music_v2`), on Higgsfield, from a written description of each cue: about 0.064 credits a second (1.35 for 21 s) |
| Sound effects | Higgsfield's sound-effects model (Mirelo), a few tries of each sound for you to pick from on one card; where it will not do, the sound Seedance makes with the take |

Four things run on your Mac and cost nothing: laying out each scene's rough preview (Blender), removing music from a take where you hear it (Demucs), timing each spoken word for checks, subtitles and filing the takes (Whisper, or the faster model `scripts/words-setup.sh` installs on a Mac with Apple Silicon), and cutting and rendering the film (ffmpeg).

## If something goes wrong

- **"Studio folder missing"** in the sidebar: run `./setup.sh` again, then reload the page.
- **Alma does not answer**: check you are signed in to Claude (run `claude` in a Terminal). The Settings page shows the login and whether Higgsfield is set up.
- **Higgsfield errors**: run `claude`, type `/mcp`, and sign in to higgsfield again.

## Use at your own risk

> [!WARNING]
> **Use at your own risk.** Hitchcock Harness is an early project. Expect sharp edges.
>
> - Alma is an AI agent that runs on your Mac with Claude Code's permission prompts turned off. She can read and change files and run commands as you. She is told to stay inside the app's `studio` folder; that is an instruction, not a wall.
> - She spends real money: Higgsfield credits on your account, and your Claude plan's usage. The budget and the go before the videos are rules she follows, not a lock.
> - Like any AI agent she can be wrong, and a bad prompt or something she reads along the way can lead her to do something you did not want.
> - The software comes as it is, with no warranty (see `LICENSE`). What it does on your Mac and your accounts is your responsibility.
>
> If you are not comfortable with that, do not run it. If you are: keep backups, keep keys and private files out of the app's folder, start with a small budget, and read [A word on safety](#a-word-on-safety).

## Licence

Hitchcock Harness is open source under the MIT licence: see `LICENSE`. The Poppins typeface used for subtitles (`studio/brand/fonts/`) is under the SIL Open Font License; its text is in `OFL.txt` beside it.

---

Version 0.6.0. What changed in each version is in [CHANGELOG.md](CHANGELOG.md).
