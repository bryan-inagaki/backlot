# Making a film, step by step

Walk the filmmaker through these steps in order. You do the making. They look, react and decide. Backlot is where they look.

## How to guide

- Say which step they are on and what comes next, in one or two short sentences. Use plain language, with no file paths, JSON, revision numbers or full prompts unless asked.
- Do the whole step, then stop once. At each stop say what is ready, which Backlot page to open, the one or two things worth checking, and what to say to move on.
- Never present results as chat links, file paths or separate preview pages. Save them to Backlot. If Backlot is not running, start `python3 backlot.py serve --open` and leave it running. Name the project to pick in its project menu.
- "Looks good" approves only the step being shown. It never approves an upload or a paid video.
- When they want a change, ask what they want instead if it is unclear, remake only the affected shots, replace them in Backlot and stop again. When they say they left notes, run `python3 backlot.py review show <slug>`.
- They may start in the middle, skip a step or go back. Say in one sentence what skipping costs, then do as they ask.
- After each step save the next action to the brief, so a new conversation can resume. On resume run `shots show`, `brief show` and `review show`, then say which step they are on.

Keep everything made for a film under `projects/<slug>/media/`, which Git ignores. Give each new version a new filename (`boards/04-v2.jpg`). Never overwrite an earlier one.

## 1. Idea

Ask for the film in a sentence or two, how long it is, and any photos of real people, cars or places that must look right. A rough idea is enough. Ask at most three questions, offer suggestions where they are unsure, then create the project and save their own words to the brief.

If they already have timed beats, use those rather than inventing new ones.

## 2. Shots and storyboard

Turn the idea into timed shots. Each shot needs one main thing happening, what we see, what moves, what the camera does, and its length. The lengths must add up to the film.

```sh
python3 backlot.py shots show night-race
python3 backlot.py shots set night-race --revision 1 --seconds 15 <<'JSON'
[{"id":"01","title":"Grid","seconds":5,"direction":"Rain beads on the hood. The car idles. Slow push in from bumper height."},
 {"id":"02","title":"Launch","seconds":10,"direction":"The car leaves the line and passes camera left. Pan to follow."}]
JSON
python3 backlot.py link night-race storyboard 01 projects/night-race/media/boards/01-v1.jpg
python3 backlot.py link night-race storyboard 01 projects/night-race/media/boards/01-v2.jpg --replace
```

`shots set` takes the complete list in order. It keeps the pictures, takes and notes of every ID that stays. Keep an ID when a shot moves or changes, and use an ID such as `02b` for one added between others. Shots with takes or notes cannot be left out.

Draw one 16:9 picture per shot with the built-in image tool, keeping the subject consistent across them. Look at every picture yourself before linking it.

**Stop.** Shots page, Boards. Suggest pressing **Play all**, which holds each picture for its planned length, so they can feel the timing before anything moves. Ask whether the story reads in order, whether any shot feels too long or short, and whether any picture is wrong.

## 3. Pre-vis

This step has two parts, and the filmmaker must always know which one they are in. Before starting, tell them: "Pre-vis happens in two parts. First **pre-vis stills**, one picture per shot, where nothing moves. Once you approve those, **pre-vis motion**, the animated version." Use those two names every time. Never call the stills "the pre-vis" or say the pre-vis is ready when only the stills are.

Build a simple colour-blocked 3D version of the shots by writing a small C++ renderer for this film and compiling it on this computer. It writes the frames, and FFmpeg turns them into video. Always use C++. Do not open, install or script Blender, Three.js or any other 3D tool, even if it is already installed or seems faster, unless the filmmaker asks for it by name. If C++ cannot work here, for example because no compiler is installed, stop and say why instead of switching.

Use 24 fps, 16:9, believable scale, real lens lengths and the exact shot lengths. It settles where things are, how they move, and the camera. It does not need to look real. Keep the source under `projects/<slug>/media/previs/`.

### Part 1 of 2: Pre-vis stills

Make one still per shot and join them into a single labelled contact sheet image, numbered by shot. Link it with `link <slug> reference previs-stills-v1 <path> --label "Pre-vis stills v1 (no motion yet)"`. Do not make any video yet.

**Stop.** Open with "Pre-vis stills are ready. Nothing moves yet, and the motion comes next." Send them to the Brief page, References, Pre-vis stills v1, and say that Shots → Pre-vis stays empty until the motion is made. Ask whether each camera angle and position is right. Then ask to render the pre-vis motion, stating what makes it, its length, resolution, that it is silent, that it costs $0, and that it will also be cut into one clip per shot. Wait for a clear yes.

### Part 2 of 2: Pre-vis motion

Render that one film as H.264 and cut it into one clip per shot. Link both, so it can be watched shot by shot or from start to end. Use `--replace` for a shot that already has a pre-vis.

```sh
python3 backlot.py link night-race previs 01 projects/night-race/media/previs/01-v1.mp4
python3 backlot.py link night-race film previs-v1 projects/night-race/media/previs/film-v1.mp4 --label "Pre-vis motion v1"
```

**Stop.** Open with "Pre-vis motion is ready." Send them to Shots → Pre-vis for single shots and Film & sound for the whole film. Name the version to pick in the PICTURE menu, because the page does not switch to a new one by itself. Tell them this is the cheapest time to change anything, because the video model copies the pre-vis, mistakes included. Collect their changes, then ask again with the length, quality and $0 cost before each new render. Link it as the next version (`previs-v2`).

## 4. The look and sound

This step has two parts. Tell the filmmaker both are coming, and do not move on to Generate until both are settled.

### Part 1 of 2: The look

The pre-vis sets the movement. Pictures set the look. For anything real, use the filmmaker's photos. For the rest, turn the best pre-vis frame of a shot into a realistic still with the built-in image tool, keeping the same things in the same places.

Compare the photos, stills, storyboard and pre-vis yourself. Name every disagreement in plain words, such as a bumper that is white in the storyboard and purple in the photo, and ask which is right. Save each answer to the brief's constraints. Link the chosen pictures with `link <slug> reference <id> <path> --label "<what it shows>"`.

**Stop.** Brief page, References. Ask whether these look like the film, and say that sound comes next.

### Part 2 of 2: The sound

Always bring this up yourself, even if the filmmaker has not mentioned sound. Suggest a simple sound plan that fits the film, and let them react to it:

- **Place:** what we hear around us, such as wind, rain or a crowd.
- **Action:** the sounds that matter in each shot, such as footsteps or an engine, and any moment that should go quiet.
- **Voice:** dialogue or narration, or none.
- **Music:** the mood and where it starts and ends, or none.

Explain the choice that affects the paid videos: sound can be generated with each shot, or added afterwards. Recommend generating place and action sounds with the shots when the model supports it, and adding music at the end, because music made separately for each shot will not join up across cuts. Silence is a fine answer, but it must be their choice.

Save the plan to the brief's `sound`, `music` and `dialogue`, writing "None" where they chose none.

**Stop.** Brief page, Sound. Ask whether this is how the film should sound. Then offer the sound sketch below. Recommend it when sound carries the story, and say it is easy to skip.

### Optional: Sound sketch

A rough soundtrack played against the pre-vis motion, so the filmmaker can hear the timing and character before paying for any video. Make it on this computer with local code at $0. Never use a paid sound service without showing the price and getting a yes.

Make separate layers the length of the film, usually action, place and music, plus one mix of them all. Time each sound to the pre-vis motion. Keep the source and files under `projects/<slug>/media/sound/`.

```sh
python3 backlot.py link night-race stem action-v1 projects/night-race/media/sound/action-v1.wav --label "Car v1"
python3 backlot.py link night-race stem place-v1 projects/night-race/media/sound/place-v1.wav --label "Rain and crowd v1"
python3 backlot.py link night-race stem music-v1 projects/night-race/media/sound/music-v1.wav --label "Music v1"
python3 backlot.py link night-race mix sound-v1 projects/night-race/media/sound/mix-v1.wav --label "Sound sketch v1"
```

**Stop.** Film & sound. Name the pre-vis motion to pick under PICTURE and the sketch to pick under SOUND. Say that the player shows as muted because the picture has no sound of its own, and that Mix volume controls the sketch. Point out two or three moments to listen for. Link each new version under a new ID.

When they are happy, ask whether the sketch is a guide or the start of the real soundtrack, and save the answer to the brief's `sound`:

- **A guide:** describe its sounds in each video prompt and generate the shots with sound.
- **The real soundtrack:** generate the shots without sound, so nothing is heard twice, and use these layers when finishing.

## 5. Generate

AGENTS.md governs this whole step. One video at a time. Never retry on your own.

1. Start with one demanding shot as a test. Do not price the rest until the filmmaker has seen it.
2. Ask before uploading, naming the exact photos, stills and pre-vis clip that will leave this computer. Then run `node fal.mjs upload <file>` for each. Reuse the returned URLs, and keep them out of chat and the project record.
3. Write the prompt. Say that the pre-vis clip is a guide for camera, timing and positions and must never appear on screen, what each picture is authoritative for, what happens second by second, the look, and that shot's sounds from the saved sound plan. If the sound sketch is the real soundtrack, turn audio off instead. If music is being added later, say there is no music. Reuse the same look and background sound wording for every shot. Check it against the saved constraints.
4. Check the current model details with `node fal.mjs schema <model>`. Save `{model,input,seconds,quality}` to `projects/<slug>/media/requests/<shot>-v1.private.json` and run `node fal.mjs quote <request.json>`. Quoting sends the request for pricing and generates nothing.
5. **Stop.** Show the shot, exact model and version, seconds, resolution, audio and total USD. Wait for a clear yes to that one video.
6. Run `node fal.mjs submit <request.json> <approval id>` once. Check `node fal.mjs status <request id>` until it finishes. On an error or an unclear result, stop and report it.
7. Save the result and put it in Backlot.

```sh
node fal.mjs download REQUEST_ID projects/night-race/media/takes/01-v1.mp4
python3 backlot.py attach night-race 01 v1 projects/night-race/media/takes/01-v1.mp4
```

8. Watch the take against its pre-vis yourself and list what does not match, or say that everything does.

**Stop.** Shots page, the new take. They choose **Use in film** or **Request fix**. Suggest **Play all** to see it among the other shots, with storyboards and pre-vis standing in for shots not made yet. Do not build a video just to preview the cut. Then offer the next shot with its own price.

For HappyWan with a pre-vis clip, an earlier film used `alibaba/happy-wan/reference-to-video` with `prompt`, `reference_image_urls`, `reference_video_urls`, `resolution`, `aspect_ratio`, `duration` and `audio`. Confirm these against the current schema.

## 6. Finish

Decide with the filmmaker how to handle each fix.

- Colour, wording, an effect or a few extra frames: change the finished video locally. Test a short piece first. This costs nothing.
- The movement, timing or camera is wrong: go back to the pre-vis, fix it, and generate that shot again with a new price and a new yes.

Before each local render state the length, resolution, sound and $0 cost, and wait for an OK. Attach a repaired shot as a new take.

To cut a shot that already has a take, leave it in the shot list and out of the joined film. Tell the filmmaker it stays in Backlot as a record, and that **Play all** still plays it. `check` will then report that shot and the length difference, which is expected.

When every shot staying in the film has a chosen take, have them watch **Play all** on the Shots page and settle the order, timing and sound. If a shot has been cut, Play all still includes it and everything after it runs late, so judge timing and sound on the joined film instead. Then ask to join them and add whatever the saved sound plan still needs, such as music, and link the result with `link <slug> film final-v1 <path> --label "Final v1"`.

**Stop.** Film & sound. Ask them to pick the final version in the PICTURE menu, watch it start to end and press **Select film** if they are happy. **Show in Finder** under Video files opens the folder it is in, so do not give them a path. Then run `python3 backlot.py check <slug>` and explain anything it reports.
