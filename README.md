# Birdn

A cosy bird-watching game. See a bird in real life, log it with a few clues, and a little animated version starts visiting your virtual garden.

This is a playable prototype with 40 birds found in Aotearoa New Zealand.

## Run it

Open `index.html` in a browser. There is nothing to install or build. It's designed for a phone held upright, and works on a computer too.

There's also an iPhone app wrapper made with Capacitor. See [BUILD-IOS.md](BUILD-IOS.md).

## What's in it

- **Logging:** four clues (size, colours, place, behaviour) give up to three matches. Clues score birds and never rule one out.
- **Garden:** drag to look around, pinch to zoom. The light follows the clock, and ruru, kiwi and kororā visit after dark.
- **Seeds:** earned by logging birds, and spent in the shop on decorations that birds perch on. The beach makes the garden bigger.
- **Bird book:** every species, with silhouettes for the ones not seen yet.
- **Import:** reads the zip or CSV from eBird's "Download my data". The file is read in the browser and never uploaded.

Progress is saved in the browser's local storage under `birdr.v1`, a key kept from the game's first name so existing gardens still load. It doesn't move between devices.

## Seed rules

| Sighting | Seeds |
| --- | --- |
| First time for a species | 20 to 120, depending on the bird |
| Again on a later day | A quarter of that |
| Again on the same day | 2 |
| First import | 100 in total |

After the first import, newly imported sightings earn seeds bird by bird. Repeats dated before that first import earn nothing.

## How the code is laid out

Everything is in `index.html`, in plain JavaScript and SVG:

- `BIRDS`: data and artwork for each species. Add a bird by adding an entry.
- `CLUES`: the questions and how matches are scored.
- `birdArt`: draws a bird from shared parts.
- `SHOP`: items, prices and the places birds can perch on them.
- `Visitor`: how a bird arrives, moves and leaves.

## Tests

The tests play the game in Chrome using Playwright.

```
pip install playwright
playwright install chrome
python tests/birds_and_import.py
```

Each file in `tests/` runs on its own and prints its results.

## Credits

Bird facts were checked against New Zealand Birds Online, the Department of Conservation and Te Ara. Birdn isn't connected with eBird, Merlin or the Cornell Lab.
