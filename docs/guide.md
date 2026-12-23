# Using Backlot

How to make a film with the skill, and how to use each page of the web app. If you haven't set Backlot up yet, start with the [README](../README.md#get-started).

- [Talking to Codex](#talking-to-codex)
- [Brief](#brief): what the film is
- [Shots](#shots): every version of every shot
- [Play all](#play-all): the whole film, at any stage
- [Notes and fixes](#notes-and-fixes): asking for changes
- [Film & sound](#film--sound): finished films and mixes
- [Feedback](#feedback): everything still to fix
- [If something goes wrong](#if-something-goes-wrong)

## Talking to Codex

Open the Backlot folder in Codex, choose GPT-6.3 Astra, and start with `$backlot`. After that, talk normally. You can start in the middle, skip a step or go back.

| You want to | Say something like |
|---|---|
| Start a film | `$backlot I have an idea for a film. Walk me through it.` |
| Come back to one | `$backlot Resume Dustwalker. Where are we?` |
| Move on | "Looks good, next step." |
| Change a picture | "Shot 2 should be closer, at road level." |
| Have your notes read | "I left some notes." |
| See what's left | "What needs fixing?" |
| Catch up after a break | "What changed since our last review?" |
| Hear it before paying | "Make a rough sound sketch against the pre-vis." |
| Add your own video | "Add this file as a new take for shot 3." |
| Edit a finished shot | "Warm up the color on shot 2, and keep the original." |

**What your yes covers.** "Looks good" approves only the step in front of you. Codex should ask separately before it uploads anything, and before each paid video, with the price.

**Finding your film.** Pick it from the menu at the top right. The **＋** beside the menu starts a new project by hand, but Codex can do that for you. Work that Codex saves appears by itself. You don't need to reload.

## Brief

![The Brief page](images/brief.jpg)

The Brief is the film's memory. Codex reads it before each step and saves what you agree, so a new conversation can carry on where you left off.

- **What's here:** your idea, the feeling you want, story, look, sound and the things that must stay the same.
- **Change anything** with the **Edit** button beside it.
- **Open questions** are choices you haven't made yet. You can leave them open.
- **Next action** is where you are in the process.
- **References** are the pictures that set the look. Pre-vis stills appear here too, before there is any motion.

**Submit for review** is optional. It keeps a numbered copy of the brief that you can approve and compare with later versions. The walkthrough doesn't need it, and approving a brief never approves spending.

## Shots

![The Shots page with a shot open](examples/dustwalker/backlot.jpg)

Every shot in order. Click one to open it.

**Choose what the grid shows** with the buttons at the top:

| Button | Shows |
|---|---|
| **My mix** | Your own choice for each shot. Set it with the menu under the shot. |
| **Boards** | Every storyboard |
| **Pre-vis** | Every pre-vis clip |
| **Film picks** | The take you chose for each shot |

**With a shot open:**

- The small pictures are its storyboard, its pre-vis and every take. Click one to watch it. The gold outline is what you're watching. The green check is the take in the film.
- **Use in film** chooses the take you're watching. It then reads **✓ In film**. Click it again to take it out.
- **Reject** marks a take you don't want and takes it out of the film. The file is kept. Click **Rejected** to undo that.
- **Undo** reverses your last choice, until you move on to something else.
- **Edit** changes the shot's title, length or direction. Length is in frames, so at 24 frames per second, 3 seconds is 72.
- **‹** and **›**, or the left and right arrow keys, move between shots. Esc closes the shot.

**Labels on a shot:** **New** means a take arrived while Backlot was open and you haven't looked at it yet. **Fix requested** means the take in the film has a fix waiting. **2 takes** is how many there are.

**Add shot** adds one to the end. To reorder, insert or remove shots, ask Codex.

## Play all

![Play all](images/play-all.jpg)

**▶ Play all** on the Shots page runs the whole film in order, using whatever the grid is showing. Storyboards are held for the shot's planned length, so you can judge the timing before anything moves. Nothing is rendered, and it costs nothing.

- To mix sources, choose **My mix** and set each shot to its storyboard, pre-vis or take.
- Click a shot in the strip to jump to it. The left and right arrow keys move a shot at a time, and the space bar pauses.
- Use the sound menu to hear each take's own sound or one of your mixes.

A shot you've cut from the final film but kept in the list still plays here.

## Notes and fixes

Open a shot, choose a take, and type in the box under the buttons.

- **Save note** is for something you noticed. Codex reads notes but doesn't treat them as work to do.
- **+ Request fix** is for something you want changed. It stays on the list until you close it.

A take can be in the film and still need a fix. Asking for one never removes it.

Then tell Codex "I left some notes." It suggests a fix or adds a new take. When you're happy, click **Mark fixed**, or **Discard** if you no longer want it. Only you can close a request. Closed ones can be reopened.

You can look at other takes while writing. Your unfinished note stays with the take you started it on, until you save it, discard it or close the page.

## Film & sound

![The Film & sound page](images/film-and-sound.jpg)

Whole films and soundtracks live here.

- **Video files** lists every film you've saved, with the selected one first. **Show in Finder** opens its folder.
- **Picture** chooses which film to watch. **Select film** marks it as the one you're going with.
- **Sound** chooses what you hear. **Embedded film audio** is the sound saved in the video. Anything else is a separate mix, played along with the picture. **Select mix** marks your choice.
- **Mix volume** controls a separate mix. The video player shows as muted then, and that's expected.
- Below that are the separate parts of the soundtrack, such as footsteps, wind or music, to play one at a time.

Choosing a mix here only changes what you hear. To put it in the finished video, ask Codex to make a new version of the film with it.

**Check the sound before you judge a finished film.** If an older mix is still selected, you'll hear that instead of the film's own sound.

## Feedback

![The Feedback page](images/feedback.jpg)

Every open request across the film. **To fix** lists takes in the film first. Requests on other takes, and closed ones, are folded away underneath, followed by your notes. Click a picture to open that shot.

## If something goes wrong

| What you see | What to do |
|---|---|
| The page won't load | Backlot isn't running. Double-click **Backlot.command**. |
| New features are missing after an update | Close Backlot and open it again. An older copy may still be running. |
| "Media unavailable" or a missing picture | The file was moved, renamed or deleted. Put it back, or ask Codex to link it again. |
| No sound with a mix | Click once on the page, then play. Safari only allows sound after a click. Check **Mix volume** too. |
| The finished film has the wrong sound | Set **Sound** to **Embedded film audio**. |
| Someone saved while you were typing | Backlot keeps your text and shows you what changed, so you can choose. |
| A paid video failed or timed out | Don't ask for it again straight away. Ask Codex to check its status first, because it may still have been charged. |

Want the commands and file details? See the [reference](reference.md). For the instructions Codex follows, see [Making a film](../.agents/skills/backlot/references/making-a-film.md).
