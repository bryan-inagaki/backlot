# Backlot

**See the film you're making with Astra.** [GPT-6.3 Astra](https://openai.com/index/introducing-gpt-6-3-astra/), working in Codex, can draw storyboards, animate a pre-vis, build sound and edit video. But it all ends up as files and links scattered through a chat. Backlot puts them all in one place, shot by shot, so you can watch your film take shape and decide what stays.

![Backlot with a shot open: the finished take, its storyboard and pre-vis, and buttons to use it in the film or request a fix](docs/examples/dustwalker/backlot.jpg)

- **See every version of a shot.** Storyboard, pre-vis and every take sit side by side. Click one to watch it.
- **Play the whole film at any stage.** Play all runs your shots in order, filling in with pre-vis or storyboards where there's no finished take yet.
- **Choose what's in the film.** Pick the take you want for each shot, and change your mind later.
- **Tell Codex what to fix.** Leave a note or request a fix on the take you're watching. Then ask Codex to read your notes.
- **Try different sound.** Play the film with any of your saved mixes.

New work appears while Backlot is open. It runs in your browser, from your own computer.

## Do you still need AI video?

**Yes, for finished shots like the ones here.** They come from a paid AI video model. What Astra makes before and after is what gives you control over them:

- **Before:** the storyboard and pre-vis settle the framing, movement and timing. The video model gets them to follow, so shots come out more consistent and you spend less on guesses.
- **After:** Astra can make many changes to the finished video itself, such as colour, wording, effects, sound or a few extra frames, without paying for a new one. If the movement or camera is wrong, you fix the pre-vis and generate that shot again.

## From idea to finished film

Backlot comes with a Codex skill that walks you through making the film. Astra does the making, and stops after every step so you can look at the result in Backlot. The process is based on the Cinema guide by [RoboNuggets](https://www.skool.com/robonuggets).

1. **Idea.** Say what the film is in a sentence or two.
2. **Storyboard.** One picture per shot, timed to the length of the film.
3. **Pre-vis.** A simple 3D version that settles camera and movement while changes are still free.
4. **Look and sound.** Choose the style and plan what we hear.
5. **Generate.** A paid AI video model turns each shot into finished video, one at a time. You see the price and say yes before each one.
6. **Finish.** Make final edits, join the shots, add music and save the film.

| Storyboard | Pre-vis | Finished shot |
|---|---|---|
| ![Storyboard: the robot walks under a broken freeway](docs/examples/dustwalker/01-storyboard.jpg) | ![Pre-vis: the robot walks under a broken freeway](docs/examples/dustwalker/01-previs.jpg) | ![Finished shot: the robot walks under a broken freeway](docs/examples/dustwalker/01-final.jpg) |
| ![Storyboard: a boot stops above a seedling](docs/examples/dustwalker/02-storyboard.jpg) | ![Pre-vis: a boot stops above a seedling](docs/examples/dustwalker/02-previs.jpg) | ![Finished shot: a boot stops above a seedling](docs/examples/dustwalker/02-final.jpg) |
| ![Storyboard: the robot shelters the seedling](docs/examples/dustwalker/03-storyboard.jpg) | ![Pre-vis: the robot shelters the seedling](docs/examples/dustwalker/03-previs.jpg) | ![Finished shot: the robot shelters the seedling](docs/examples/dustwalker/03-final.jpg) |

*Dustwalker, a 12-second film. It began as "a robot walking through a post-apocalyptic wasteland."*

## Get started

You need a Mac, [Codex](https://developers.openai.com/codex), Python 3.10 or newer, and [FFmpeg](https://ffmpeg.org). Pre-vis also needs Apple's command line tools (`xcode-select --install`).

```sh
git clone https://github.com/bryan-inagaki/backlot.git ~/Movies/Backlot
```

Open that folder in Codex, choose **GPT-6.3 Astra** as the model, and say:

> $backlot I have an idea for a film. Walk me through it.

Backlot was built and tested with Astra. Other models may struggle with the pre-vis and video edits.

Codex opens Backlot in your browser when there is something to see. To open it yourself, double-click **Backlot.command**.

## Generating video

You can go from idea to pre-vis without a video account, using only your Codex plan. Finished shots are made with [fal.ai](https://fal.ai), which charges for each video. Backlot supports its HappyWan, Seedance 2.5 and Kling models.

1. Install [Node](https://nodejs.org) and fal's [genmedia tool](https://github.com/fal-ai-community/genmedia-cli).
2. Create a key in your [fal dashboard](https://fal.ai/dashboard/keys).
3. Run this, paste the key into the file that opens, and save. Never paste it into a chat.

```sh
mkdir -p ~/.config/fal
touch ~/.config/fal/api-key
chmod 600 ~/.config/fal/api-key
open -e ~/.config/fal/api-key
```

**Codex is told to show you the exact price and wait for your yes before every video**, and to ask before uploading any of your pictures or clips. It is also told never to retry a failed video by itself.

### Using another service

fal.ai is the only service built in, but you have two other options:

- **Ask Codex to use a different one.** Name the service and point Codex to its instructions. This is untested, and Backlot's built-in price check and one-time approval only cover fal.ai, so check the price yourself before you say yes.
- **Bring your own video.** Make a shot anywhere, or film it, then ask Codex to add the file to Backlot as a take.

## Your films

Films are saved in the `projects` folder on your computer. Codex looks at them as it works, and your pictures and clips go to fal.ai only when you agree. Updating Backlot leaves your films alone. Nothing backs them up for you, so keep a copy somewhere safe.

To update, run `git pull` in the Backlot folder, then close and reopen Backlot.

## More

- [Making a film, step by step](.agents/skills/backlot/references/making-a-film.md): the guide Codex follows
- [Reference](docs/reference.md): every page and command
- [Report a problem or suggest something](https://github.com/bryan-inagaki/backlot/issues)

## Credits

Backlot's filmmaking process comes from the **Cinema guide by [RoboNuggets](https://www.skool.com/robonuggets)**: storyboard first, then a simple C++ pre-vis, then use that pre-vis to guide the finished video. Backlot adds the visual place to review your film, and a Codex skill that walks you through the steps. If the process helps you, go and see their work.

Backlot is an independent project and is not affiliated with RoboNuggets.

Backlot is free to use. Maintenance is best effort.
