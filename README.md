# Jev logo hunt

Find the TypeSafe AI logo among the pink glyphs in Zach’s puzzle. OpenCV scans the board at multiple scales and picks five distinct locations. Jev sees the official reference plus five enlarged crops in reading order. Its visual choice selects the final coordinates.

![Original challenge image from @prodnotgod showing pink glyphs on a black background](puzzle.png)

## Run

Create a key in the [TypeSafe console](https://console.typesafe.ai/) and set `TYPESAFE_API_KEY` in your shell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python find_logo.py puzzle.png --mark result.png
```

The command makes one Jev request. It prints the center, bounding box, template correlation and Jev’s answer as JSON, and circles the selected glyph in `result.png`. Coordinates are pixels from the upper-left corner. The bounding box is given as `[left, top, width, height]`.

On the 1671 × 941 challenge image, Jev chose **D** from the five crops with reported confidence **1.0**. The selected logo is centered at **(1186, 614)**, with a **21 × 30** pixel box starting at **(1176, 599)**. See the [JSON output from the live run](challenge-result.json).

By default the solver downloads the [TypeSafe site icon](https://framerusercontent.com/images/kcuF2BEp5XaVfkmFB634IPRKQH0.png). Use `--reference icon.png` to supply a local copy. See the [Jev image API documentation](https://docs.typesafe.ai/images) for the visual choice format.
