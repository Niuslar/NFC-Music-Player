# Contributing

Thanks for taking a look. Bug reports, fixes and ideas are all welcome. For anything bigger than a small fix, open an issue first so we can agree on the approach.

## Running the player without hardware

The simulator stands in for the screen, knob, buttons, cards, USB port and Wi-Fi, so you can work on almost everything without a Pi.

macOS and Linux:

```sh
python3 -m venv .venv
.venv/bin/pip install pillow numpy python-mpd2 qrcode
.venv/bin/python -m player.demo_library demo/music
.venv/bin/python -m player.main --sim
```

Windows:

```bat
py -m venv .venv
.venv\Scripts\pip install pillow numpy python-mpd2 qrcode
.venv\Scripts\python -m player.demo_library demo/music
.venv\Scripts\python -m player.main --sim
```

Open `http://localhost:8137` for the simulated device and `http://localhost:8080` for the web remote. Add `--display ssd1306` to see the small OLED layout. To try your own tagged music with `--music`, also install `mutagen`.

Try a change in the simulator before sending it, and say in the pull request what you tried.

## Where things are

The [README](README.md#how-it-is-put-together) has a short map of the code. In brief:

- `player/` is the software that runs on the Pi.
- `system/` is the Pi's setup script and services.
- `NFC-Player-Case/` is the case and front board.
- `docs/` and the root `index.html` are the project site.

## Changing the case or the front board

The STLs, drawings, guides and board files are generated from design scripts that are not part of this repository, so please don't edit them by hand. If a part doesn't fit yours, or you'd like a change, open an issue with what you measured or what you have in mind. The front board's KiCad project is in [`NFC-Player-Case/front-board/`](NFC-Player-Case/front-board) if you want to change the board yourself.

## The project site

GitHub Pages serves the site from the root of the repository. [`index.html`](index.html) is the home page, the user manual and electronics guide are in [`docs/`](docs), and the printing and assembly guides are in `NFC-Player-Case/`. Keep the empty `.nojekyll` file: without it, Pages runs the site through Jekyll. Moving any of these pages breaks links people have already shared.
