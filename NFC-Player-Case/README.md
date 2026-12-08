# NFC Player Case

The 3D-printed case for the NFC Album Player, and the small board behind its keys: a printed circuit board you order, or a perfboard you wire yourself. It has been printed, built and tested.

To build it, follow the guides in this order:

1. [Electronics guide](https://niuslar.github.io/NFC-Music-Player/docs/): wire and test everything on the bench, and build the front board.
2. [3D printing guide](https://niuslar.github.io/NFC-Music-Player/NFC-Player-Case/NFC-Player-Printing.html): which filament each part takes, settings and finishing.
3. [Assembly guide](https://niuslar.github.io/NFC-Music-Player/NFC-Player-Case/NFC-Player-Assembly.html): putting it all together.

## What is here

| File | What it is |
|---|---|
| [`STL/`](STL) | The parts to print. The printing guide lists them, with which ones are optional. |
| [`STL/plugs/`](STL/plugs) | Optional push-in plugs that replace most of the screws. See [PLUGS.md](PLUGS.md). |
| [`NFC-Player-Printing.html`](NFC-Player-Printing.html), [`NFC-Player-Assembly.html`](NFC-Player-Assembly.html) | The two case guides, also on the project site. |
| `Front-Panel.svg`, `Rear-Panel.svg`, `Board-Stack.svg`, `Controls-Section.svg`, `Key-Closeup.svg` | Dimensioned drawings, in millimetres. |
| [`NFC-Player-Render.png`](NFC-Player-Render.png), [`NFC-Player-Render-Orange.png`](NFC-Player-Render-Orange.png) | Renders of the finished case. |
| [`front-board/fab/`](front-board/fab) | Everything to order the front board: the Gerbers (`nfc-front-board-gerbers.zip`), the parts list, the two JLCPCB assembly files (`*-jlc-bom.csv` and `*-jlc-cpl.csv`) and the schematic. The perfboard drawings are here too. |
| [`front-board/`](front-board) | The board's KiCad project, if you want to change it. It opens in KiCad 10 or later. |

## Ordering the front board

Upload the Gerbers zip to any board maker. To have the small parts fitted at JLCPCB, choose assembly on the **bottom** side and upload `nfc-front-board-jlc-bom.csv` as the BOM and `nfc-front-board-jlc-cpl.csv` as the placement file. The [electronics guide](https://niuslar.github.io/NFC-Music-Player/docs/#pcb) has the details, including what to check in the placement preview.

## Something doesn't fit?

The parts are generated from design scripts that are not in this repository, so please don't edit the STLs or guides by hand. If a part doesn't fit yours, [open an issue](https://github.com/Niuslar/NFC-Music-Player/issues) with what you measured.
