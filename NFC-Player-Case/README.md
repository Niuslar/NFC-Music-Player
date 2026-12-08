# NFC Player Case

The 3D-printed case for the NFC Album Player, and the small board behind its keys: a perfboard you wire yourself, or a printed circuit board. To print and build it, read the [3D printing guide](https://niuslar.github.io/NFC-Music-Player/NFC-Player-Case/NFC-Player-Printing.html) and the [assembly guide](https://niuslar.github.io/NFC-Music-Player/NFC-Player-Case/NFC-Player-Assembly.html). This page is for changing the design.

Every dimension is in [`case.py`](case.py). The other scripts read it, and everything else in this folder is generated from them, so a change always starts in `case.py`. Do not edit the outputs by hand: the next rebuild overwrites them.

## What is here

**Source**

| File | What it does |
|---|---|
| [`case.py`](case.py) | Every dimension and shape, in millimetres. The values marked MEASURE depend on the parts you bought. |
| [`build.py`](build.py) | Builds the STLs and the OpenSCAD copy with Blender, and checks that no two parts collide. |
| [`keycaps.py`](keycaps.py) | The key carrier: four key caps on one printed frame. `build.py` builds it too. |
| [`knob.py`](knob.py) | Optional: a printed 30 mm knob for an encoder whose shaft is too short for a bought knob. Writes `STL/knob.stl`. |
| [`adjustable_holder.py`](adjustable_holder.py) | Optional: a reader holder with five pairs of grooves, 24 to 40 mm from the card, for cards the standard distance does not suit. Writes `STL/reader-holder-adjustable.stl`. |
| [`shim.py`](shim.py) | Optional: a strip for the bottom of the card pocket that raises the card 12 mm, if some cards stop playing once fully in. Writes `STL/card-shim.stl`. |
| [`plugs.py`](plugs.py), [`build_plugs.py`](build_plugs.py) | Optional: push-in plugs and board stands that replace most of the screws. See [PLUGS.md](PLUGS.md). |
| [`wood.py`](wood.py) | Optional: carves wood grain from your own `wood-grain.png` into the sides of the chassis. |
| [`drawings.py`](drawings.py) | Draws the dimensioned SVGs. Plain Python, no Blender. |
| [`pictures.py`](pictures.py) | Draws the assembly pictures for the guides. |
| [`render.py`](render.py) | Renders the hero picture, using the scene in `NFC-Player-Render.blend`. |
| [`guide.py`](guide.py) | Writes the printing and assembly guides, and the front board's section of the [electronics guide](../docs/index.html). |
| [`NFC-Player-Render.blend`](NFC-Player-Render.blend) | The render scene: camera, lights, materials and stand-ins for the bought parts. |
| [`front-board/board.py`](front-board/board.py) | Draws, routes and checks the front board in KiCad, and writes the files to order it. |
| [`front-board/perfboard.py`](front-board/perfboard.py) | Lays out the same board on a 70 x 50 mm perfboard, checks its wiring against `board.py`'s schematic and the spacer's openings, and draws it. Plain Python. |

**Generated, and kept in the repository**

| File | Made by |
|---|---|
| [`STL/`](STL) | `build.py` and `keycaps.py`. These are the parts to print. |
| [`STL/plugs/`](STL/plugs) | `build_plugs.py`. The optional plugs and stands. |
| [`NFC-Player-Case.scad`](NFC-Player-Case.scad) | `build.py`. A copy for OpenSCAD users, not yet tried in OpenSCAD. |
| `Front-Panel.svg`, `Rear-Panel.svg`, `Board-Stack.svg`, `Controls-Section.svg`, `Key-Closeup.svg` | `drawings.py` |
| [`NFC-Player-Render.png`](NFC-Player-Render.png) | `render.py` |
| [`NFC-Player-Printing.html`](NFC-Player-Printing.html), [`NFC-Player-Assembly.html`](NFC-Player-Assembly.html) | `guide.py`. These pages are part of the project site. |
| `front-board/nfc-front-board.*` and [`front-board/fab/`](front-board/fab) | `board.py`. The KiCad project, the checks, and the Gerbers, BOM and placement files to order the board. The two `*-jlc-*.csv` files for JLCPCB's assembly service are not kept in git; run `board.py` to write them. |
| `front-board/fab/perfboard-back.svg`, `perfboard-front.svg` | `perfboard.py` |

**Generated, only on your computer** (listed in `.gitignore`): `parts.blend`, `pictures/` and the `*-wood.stl` files.

## What you need

Three free programs, on Windows, macOS or Linux:

- [Blender](https://www.blender.org/download/). The scripts were made with Blender 5.2. The commands below call it `blender`: put it on your PATH, or type the full path to the program instead.
- [KiCad](https://www.kicad.org/download/) 10 or later, only for the front board.
- Python 3 with Pillow (`pip install pillow`). Your Python may be called `python`, `python3` or `py`.

`board.py` needs the Python that comes with KiCad, because it uses KiCad's `pcbnew` module. On Windows, run it from the KiCad Command Prompt. On Linux, use the system `python3` that KiCad installs into. On macOS, use the `python3` bundled with KiCad.

## Rebuilding after a change

Edit `case.py`, then run these from this folder, in this order:

```sh
blender -b -P build.py
```

This rewrites the STLs and the OpenSCAD copy, and reports any part that collides with another.

```sh
cd front-board
python board.py
cd ..
```

Do this with KiCad's Python, whenever you move the keys, the screws or the headers. It redraws and reroutes the board, runs KiCad's electrical and design rules checks, and rewrites the files in `fab/`.

```sh
cd front-board
python perfboard.py
cd ..
```

This redraws the perfboard version and checks its wiring. Any Python 3 will do.

```sh
blender -b -P wood.py
```

This one is only needed for the wood-grain chassis.

```sh
python drawings.py
```

```sh
blender -b -P pictures.py
```

```sh
blender -b NFC-Player-Render.blend -P render.py
```

```sh
python guide.py
```

The checks in `build.py` prove that the parts fit each other and the stand-ins for the boards. They cannot check print tolerances, your exact boards, heat, or how well the NFC reader works next to stored cards. Those need a bench test.

The STLs, render and guides are large. Commit regenerated copies when a change is finished, not after every trial run: each copy stays in the repository's history for good.
