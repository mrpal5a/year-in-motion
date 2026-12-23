# The plan file

`plan.json` holds the whole reel. `build.py --dry` checks it and says in plain words what is wrong.

The opening calendar, the title, the year map, the photo wall and the ending are added for you. You write the chapters.

- The year map appears with two or more different places.
- The photo wall appears with eight or more photos.

## Settings

| Key | Meaning | Default |
|---|---|---|
| `title`, `year` | Title and year. If the title contains the year, its digits roll in | required |
| `chapters` | The story, in order | required |
| `home` | `{name, lat, lon, country}`. Flights start here. `country` (two letters) also picks the version of disputed borders used in that country | needed for trips |
| `name` | Written at the end | none |
| `signature` | Path to a photo or scan of a signature on plain paper. It is drawn stroke by stroke | none |
| `signature_turn` | Degrees to rotate the signature picture | 0 |
| `ending` | Closing lines | `["See you", "next year"]` |
| `leave_out` | Ids that must never appear. The build stops if one is used | `[]` |
| `units` | `km` or `mi` | `km` |
| `pace` | Scene length: 0.8 is quicker, 1.2 is calmer | 1 |
| `week_starts` | `monday` or `sunday` | `sunday` |
| `locale` | Number style, such as `en-US` or `de` | `en` |
| `style` | `{accent, paper, ink, palette: [colours]}` as `#rrggbb` | red, near-white, near-black |
| `words` | Translate or change built-in words: `months` (12), `months_short` (12), `weekdays` (7, from Sunday), `days_with_a_photo`, `places`, `one_year`, `date` (such as `"d M Y"` or `"M d, Y"`) | English |

Titles in any script work if the computer has a font for it.

## Chapters

```json
{"type": "month", "month": 3, "shots": ["img_0008", "img_0009"]}
```
The month name over photos. Use `title` for other words, or `"title": ""` for none.

```json
{"type": "trip", "date": "2026-05-09",
 "place": {"name": "San Carlos de Bariloche", "sub": "Patagonia", "lat": -41.1335, "lon": -71.3103},
 "shots": ["img_0010", "img_0011", "vid_0002"], "decor": "hill"}
```
A calendar finds the date, the map flies from home, then the photos. `calendar` can be `wall`, `wheel`, `yearzoom` or `hop`; without it they take turns. A second trip in the same month hops from the first date to the next.

```json
{"type": "moment", "title": "Dance night", "date": "2026-08-21", "look": "party", "shots": ["img_0018", "vid_0001"]}
```
A celebration or one special day, without a map.

Photos without a sure date use the date of their chapter, and show no date card.

## Shots

A shot is an id, or an id with settings:

```json
{"id": "vid_0003", "start": 4.5}
{"id": "img_0012", "focus": [0.6, 0.3], "zoom": 1.2, "cut": false}
```

- `start`: second of the video to begin at.
- `focus`: what must stay in view, from 0,0 (top left) to 1,1 (bottom right). Faces are found for you.
- `zoom`: 1 or more.
- `cut: false`: do not cut this person out. Use it when the cut-out looks bad.

## Choosing scenes yourself

With `shots`, looks are chosen for you and rotate. For control, use `scenes`:

```json
{"type": "month", "month": 1, "scenes": [
  {"shots": ["img_0003"], "look": "counter", "text": "Summit", "number": 5160, "unit": "metres"},
  {"shots": ["img_0001", "img_0002"], "look": "duo", "beats": 4}
]}
```

A scene can have `look`, `text`, `sub` (smaller line), `beats` (length), `decor`, `number` and `unit`. A chapter may have both `scenes` and `shots`; the shots follow.

| Look | Shots | What it does |
|---|---|---|
| `full` | 1 | Whole screen, slow move, words on top |
| `depth` | 1 | Person stands in front of huge words. Needs a clear cut-out and space above the head |
| `card` | 1 to 3 | Cards that flip on the beat over running text |
| `split` | 2 | Two halves with a banner |
| `trio` | 3 | Three strips that take turns opening |
| `prints` | 1 to 3 | Instant prints that develop |
| `popout` | 1 | Person steps out of the picture. Best for wide photos |
| `sticker` | 1 to 4 | Cut-out person on colour, one per beat group |
| `duo` | 2 | Two cut-outs side by side |
| `film` | 3 to 5 | Film strip |
| `windows` | 2 to 4 | Train windows passing. Good for journeys |
| `counter` | 1 | A number counts up: height, distance, steps. Needs `number` |
| `colour`, `blob` | 1, 1 to 3 | Clouds of colour powder. Holi, festivals |
| `lights` | 1 to 3 | Fireworks and lights. Diwali, New Year |
| `mandala` | 1 | Turning pattern. Navratri, weddings |
| `confetti` | 1 | Birthdays, graduations, wins |
| `snow` | 1 | Winter, Christmas |
| `party` | 1 to 6 | Quick cuts and bars that move with the music |

`decor` adds drawn scenery: `sea`, `hill`, `sun`, `road` or `lamps`.

If a photo has no usable cut-out, `depth` and `popout` switch to a plain look, and `sticker` shows a small framed photo.

## What makes it good

- Start with a strong month and end on the best moment.
- 25 to 45 photos suit 60 to 100 seconds. Fewer, better photos beat more.
- Do not use the same celebration look twice.
- Keep words short. One to three words read well at this speed.
- Use at least one video clip every 20 seconds if there are any.
