# Year in motion

A Claude skill that turns your photos and videos into an animated reel of your year.

![Preview: a title, a calendar, a 3D map flight and a person in front of big words](assets/preview.gif)

*Made with drawn demo pictures. Your reel uses your own photos.*

- Calendars that flip, spin and zoom to each date
- 3D map flights from your home to every place you visited, anywhere in the world
- People stepping in front of big words
- Festival, birthday, winter and party scenes
- Cuts on the beat of your song
- Your signature drawn at the end

The result is a vertical 1080x1920 video at 30 frames per second, made on your own computer.

## Install

You need [Claude Code](https://claude.com/claude-code), Google Chrome, Node.js 18+, Python 3.9+ and ffmpeg.

```
git clone https://github.com/mrpal5a/year-in-motion ~/.claude/skills/year-in-motion
```

Start Claude Code again. The skill checks your computer the first time and tells you what is missing.

## Use

Say something like:

> Make a year in motion reel from ~/Pictures/2026. Title: My 2026.

Claude asks for everything else in one message: song, places and dates, home city, name or signature, what to leave out, and style. Then it shows you its photo picks, a plan and a short sample before it makes the full video.

## Try it without your photos

```
cd ~/.claude/skills/year-in-motion
python3 scripts/check.py
~/.year-in-motion-venv/bin/python scripts/demo.py ~/Desktop/reel-demo
```

`check.py` tells you what is missing, and how to make that private Python. `demo.py` makes drawn photos, a simple song and a plan, and prints the commands to run.

## Good to know

- **Privacy:** your photos are never changed, and the video is made on your computer. The small preview sheets Claude looks at are sent to Anthropic as part of the chat. See [references/privacy.md](references/privacy.md).
- **Music:** use a song you have the right to use. A version without music is always saved too.
- **Tested on:** macOS with Apple silicon. The scripts also look for Chrome and fonts on Windows and Linux, but that has not been tested.
- **Cut-outs:** on a Mac they use the built-in Vision tools (needs `xcode-select --install`). Elsewhere: `pip install rembg onnxruntime`. Without either, photos stay whole and the reel still works.
- **Space:** allow about 15 GB free while it draws.
- **First run:** about 80 MB of public map data is downloaded once, which can take a few minutes.

## Credits

- Place names: [GeoNames](https://www.geonames.org), CC BY 4.0
- Maps: [Natural Earth](https://www.naturalearthdata.com), public domain
- Font: [Inter Tight](https://github.com/rsms/inter), SIL Open Font License, see `assets/OFL.txt`

## License

[MIT](LICENSE). The font and the place names keep their own licenses, listed above.
