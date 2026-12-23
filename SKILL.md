---
name: year-in-motion
description: Turn a folder of photos and videos into an animated vertical "my year" reel (1080x1920 MP4) with moving calendars, 3D map flights from home to every place visited, people stepping in front of big text, cuts on the beat of a song, and the person's own signature drawn at the end. Use it whenever someone wants a year recap, "my 2026" video, travel or trip reel, birthday or anniversary recap, or memories video made from their own photos with dates, places, maps, calendars or motion graphics, even if they only say "make a video from my photos". It asks for everything it needs in one message at the start. Everything is drawn on the user's own computer.
---

# Year in motion

Make a reel people want to watch twice: every date arrives on a moving calendar, every trip flies across a real map, every cut lands on the beat.

`SKILL` below is this folder. `PROJECT` is a new folder for this reel, by default `~/Movies/<title>`, never inside the user's photo folder. The photo folder is only read, never changed.

## 1. Ask once, first

Before running anything, send ONE short plain message with these questions. Say that only the first is required and that "use defaults" is a fine answer. Skip what they already told you.

1. **Photos and videos:** which folder, and which year?
2. **Song:** a music file they have the right to use, or silent? (Do not download songs for them.)
3. **Places:** which trips, with dates, and which city is home? ("Not sure" is fine: photo GPS can suggest them.)
4. **Title and ending:** the title, and a name or a photo of their signature for the end?
5. **Leave out:** any people, days, places or kinds of photo that must not appear?
6. **Style:** length (default 60 to 90 seconds), main colour (default red), km or miles?

In the same message, tell them about privacy in two sentences: the video is made on their computer, but the contact sheets and preview frames you look at are sent to Anthropic as part of the chat. If they do not want some photos seen, they should move those out of the folder first. Details are in `references/privacy.md`.

Then wait for the answer.

## 2. Check the computer

```
python3 SKILL/scripts/check.py
```

If it says MISSING, show the user the fix it prints and run it once they agree. If `~/.year-in-motion-venv` exists, use its Python for every script below, this check included (written here as `PY`).

The first reel with trips also downloads about 80 MB of public map data, once. On a slow connection that takes several minutes, so tell the user and run it in the background.

## 3. Read the photos

```
PY SKILL/scripts/prep.py PROJECT --year 2026 FOLDER [FOLDER ...]
PY SKILL/scripts/places.py trips PROJECT [--home LAT,LON]
```

Look at every sheet it lists in `PROJECT/sheets/`. Each picture has an id such as `img_0012`.

Choose about 1 photo per 1.5 seconds of reel. Prefer sharp faces, real moments, variety and one clear subject. Then screen every pick:

- Put everything the user asked to leave out into `leave_out`, including near-identical shots of it. This also keeps it out of the opening thumbnails and the photo wall.
- Drop screenshots, documents, tickets, cards, number plates, screens with messages, and anything flagged `text`, `code` or `copy`, unless the user wants it.
- You cannot know who is family, a friend or a stranger. Ask, do not guess.

Show the user your picks as a short list by month, with trips and dates, and get a yes. If a place name has several matches, or a date is marked uncertain, ask in the same message.

```
PY SKILL/scripts/places.py find "Cusco" [--country PE]
```

Use coordinates from this command, never from memory. A pin in the wrong town is the mistake people notice first.

## 4. Find the beat

```
PY SKILL/scripts/beats.py PROJECT SONG [--start 41.2] [--bpm 108]
PY SKILL/scripts/beats.py PROJECT --silent
```

It suggests start points where the music lifts just as the title lands. It also writes `beat-check.m4a`, the song with ticks on top. Ask the user to listen for ten seconds: the ticks must sit on the beat. If not, run it again with `--bpm` and one of the other readings it printed.

## 5. Write the plan

Write `PROJECT/plan.json`. Read `references/plan.md` for the format and the list of looks. A small one:

```json
{
  "title": "My 2026", "year": 2026, "name": "Asha",
  "home": {"name": "Lima", "lat": -12.0432, "lon": -77.0282, "country": "PE"},
  "leave_out": ["img_0031"],
  "chapters": [
    {"type": "month", "month": 1, "shots": ["img_0002", "img_0005"]},
    {"type": "trip", "date": "2026-02-18", "place": {"name": "Cusco", "sub": "Peru", "lat": -13.5319, "lon": -71.967}, "shots": ["img_0011", "img_0014", "vid_0003"]},
    {"type": "moment", "title": "Sam turns 30", "date": "2026-06-11", "look": "confetti", "shots": ["img_0040"]}
  ]
}
```

```
PY SKILL/scripts/build.py PROJECT --dry
```

This checks the plan and prints the timeline. Change photos, `beats` or `pace` until the length is right.

## 6. Build and look

```
PY SKILL/scripts/build.py PROJECT
PY SKILL/scripts/look.py PROJECT
```

Look at every sheet in `PROJECT/look/`. Check each scene for: a face cut off or covered by words, a badly cut-out person, a wrong date or place, text that is hard to read, the same photo twice in a row. Fix with `focus`, `zoom`, `cut: false`, or another `look`, then build and look again. `look.py PROJECT 20-36 --every 0.5` shows one part closely.

For something the looks cannot do, write it in `PROJECT/custom.js` (it loads last and can replace or add a `LOOK`). Leave the skill's own files alone.

## 7. Show a sample

Render 15 to 20 seconds that include the opening and one trip, and get a yes before the full render:

```
node SKILL/scripts/render.mjs PROJECT 0-32
PY SKILL/scripts/finish.py PROJECT --beats 0-32
```

## 8. Render everything

```
node SKILL/scripts/render.mjs PROJECT
PY SKILL/scripts/finish.py PROJECT
```

Rendering draws only frames that changed, so small edits are quick. Run it in the background and tell the user as soon as it is done.

`finish.py` checks its own result: frame count, clean playback, empty frames, beat against cuts, loudness. If it prints PROBLEMS, fix them before you say it is ready. When it lists frames that "may be empty", look at them: the moment between two scenes is fine, a blank scene is not. Open the stills sheet it saves and look through it once.

It never overwrites an earlier video, so a file the user has open stays safe.

## 9. Hand over

Tell the user, in a few plain lines: where the video is, how long it is, that a version without music is next to it, and what you checked. Offer small changes. Add these two notes:

- To post it publicly, use the version without music and add the song inside the app, unless they own the rights to the song.
- The maps use GeoNames data (CC BY 4.0). If they publish the video, "Place data: GeoNames" in the caption is enough.

The project folder is large because of the drawn frames. Do not delete anything without asking.
