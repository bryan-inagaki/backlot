<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/wordmark-dark.svg">
    <img src="docs/images/wordmark-light.svg" width="400" alt="Backlot: an outline, a solid block and a finished gold frame, stacked">
  </picture>
</p>

<p align="center">
  <strong>Make short films with Astra, and see everything you've made.</strong><br>
  A Codex skill that walks you from idea to finished film, and a web app that shows you every shot along the way.
</p>

<p align="center">
  <a href="https://github.com/bryan-inagaki/backlot/releases/latest"><img src="https://img.shields.io/github/v/release/bryan-inagaki/backlot?color=FFBE54" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/platform-macOS-FFBE54" alt="Runs on macOS">
  <img src="https://img.shields.io/badge/built%20for-GPT--6.3%20Astra-8492A6" alt="Built for GPT-6.3 Astra">
  <img src="https://img.shields.io/badge/Codex-skill-8492A6" alt="Codex skill">
  <img src="https://img.shields.io/badge/pre--vis-local%20C%2B%2B-8492A6" alt="Pre-vis made locally in C++">
  <img src="https://img.shields.io/badge/video-fal.ai-8492A6" alt="Video generated through fal.ai">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-59636E" alt="License: MIT"></a>
</p>

<p align="center">
  <a href="#get-started"><strong>Get started</strong></a> ·
  <a href="#why-it-exists"><strong>Why it exists</strong></a> ·
  <a href="#what-the-pre-vis-is-for"><strong>The pre-vis</strong></a> ·
  <a href="docs/guide.md"><strong>User guide</strong></a> ·
  <a href="#credits"><strong>Credits</strong></a>
</p>

---

![Backlot with a shot open: the finished take, its storyboard and pre-vis, and buttons to use it in the film or request a fix](docs/examples/dustwalker/backlot.jpg)

## Why it exists

The first time I made a film this way, I did it all by hand, and ran into two problems.

1. **Keeping it consistent.** Every step depended on me remembering what to ask for and what we had already decided. **The skill fixes that.** It takes you through the same steps each time and carries your decisions from one to the next.
2. **Seeing what I had.** I was constantly asking for links to files. There was no easy way to see what had been built, or to manage the takes that piled up as I made edits with Astra. **The web app fixes that.** Everything is in one place, shot by shot.

## The skill

Tell it your idea. [GPT-6.3 Astra](https://openai.com/index/introducing-gpt-6-3-astra/) does the making, and stops after each step so you can look and decide.

1. **Idea.** Say what the film is in a sentence or two.
2. **Storyboard.** One picture per shot, timed to the length of the film.
3. **Pre-vis.** A simple 3D version of the film that settles how everything moves.
4. **Look and sound.** Choose the style and plan what we hear.
5. **Generate.** A paid AI video model makes each finished shot. You see the price and say yes before each one.
6. **Finish.** Make final edits, join the shots, add music and save the film.

The process is based on [this video](https://www.youtube.com/watch?v=UYVDOcW9WvE) by RoboNuggets.

## The web app

- **See every version of a shot.** Storyboard, pre-vis and every take sit side by side. Click one to watch it.
- **Manage your takes.** Each edit or new version is kept as its own take. Choose the one you want in the film, and change your mind later.
- **Play the whole film at any stage.** Play all runs your shots in order, using pre-vis or storyboards where there's no finished take yet.
- **Ask for changes.** Leave a note or request a fix on the take you're watching, then ask Codex to read your notes.
- **Try different sound.** Play the film with any of your saved mixes.

It runs in your browser, from your own computer. New work appears while it's open.

**There's more to it than this.** The [user guide](docs/guide.md) covers every page, with things to say to Codex.

## What the pre-vis is for

The pre-vis directs the film. It settles **where characters are, how they move, what the camera does and how long each shot lasts**, before you pay for any video.

Astra makes it on your computer by writing a small C++ program, so there's no 3D software to learn and no video cost. Change it as often as you like.

**It works for any style of film.** The pre-vis is always plain, colored shapes, because it only guides movement and timing. The look comes later. Here are three shots from *Dustwalker*, a 12-second film:

| Storyboard | Pre-vis | Finished shot |
|---|---|---|
| ![Storyboard: the robot walks under a broken freeway](docs/examples/dustwalker/01-storyboard.jpg) | ![Pre-vis: the robot walks under a broken freeway](docs/examples/dustwalker/01-previs.jpg) | ![Finished shot: the robot walks under a broken freeway](docs/examples/dustwalker/01-final.jpg) |
| ![Storyboard: a boot stops above a seedling](docs/examples/dustwalker/02-storyboard.jpg) | ![Pre-vis: a boot stops above a seedling](docs/examples/dustwalker/02-previs.jpg) | ![Finished shot: a boot stops above a seedling](docs/examples/dustwalker/02-final.jpg) |
| ![Storyboard: the robot shelters the seedling](docs/examples/dustwalker/03-storyboard.jpg) | ![Pre-vis: the robot shelters the seedling](docs/examples/dustwalker/03-previs.jpg) | ![Finished shot: the robot shelters the seedling](docs/examples/dustwalker/03-final.jpg) |

## Do you still need AI video?

**Yes, for finished shots like these.** The storyboard and pre-vis don't replace the AI video model. They give it something to follow, so shots come out more consistent and you spend less on guesses.

Afterwards, Astra can make many changes to the finished video itself, such as color, wording, effects, sound or a few extra frames, without paying for a new one. If the movement or camera is wrong, fix the pre-vis and generate that shot again.

## Get started

You need a Mac, [Codex](https://developers.openai.com/codex), Python 3.10 or newer, and [FFmpeg](https://ffmpeg.org). Pre-vis also needs Apple's command line tools. With [Homebrew](https://brew.sh), this installs everything except Codex, including Node for generating video:

```sh
xcode-select --install
brew install python ffmpeg node
```

Then download Backlot:

```sh
git clone https://github.com/bryan-inagaki/backlot.git ~/Movies/Backlot
```

Open that folder in Codex, choose **GPT-6.3 Astra** as the model, and say:

> $backlot I have an idea for a film. Walk me through it.

Backlot was built and tested with Astra. Other models may struggle with the pre-vis and video edits.

Codex opens the web app when there is something to see. To open it yourself, double-click **Backlot.command**.

## Generating video

You can go from idea to pre-vis without a video account, using only your Codex plan. Finished shots are made with [fal.ai](https://fal.ai), which charges for each video. Backlot supports its HappyWan, Seedance 2.5 and Kling models.

1. Install [Node](https://nodejs.org), if you haven't already, and fal's [genmedia tool](https://github.com/fal-ai-community/genmedia-cli).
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

- [User guide](docs/guide.md): how to use the skill and each page of the web app
- [Making a film, step by step](.agents/skills/backlot/references/making-a-film.md): the guide Codex follows
- [Reference](docs/reference.md): commands and file details
- [Report a problem or suggest something](https://github.com/bryan-inagaki/backlot/issues)

## Credits

Backlot's filmmaking process comes from **RoboNuggets** and the video [Astra GPT-6.3 & C++ Just Unlocked a New Era for AI Video](https://www.youtube.com/watch?v=UYVDOcW9WvE): storyboard first, then a simple C++ pre-vis, then use that pre-vis to guide the finished video. Backlot turns that process into a Codex skill and adds the web app. If the process helps you, go and see their work.

Backlot is an independent project and is not affiliated with RoboNuggets.

## License

[MIT](LICENSE). Free to use, change and share. Maintenance is best effort.
