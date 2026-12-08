# Push-in plugs instead of screws

These are optional printed parts that replace most of the case's screws. They fit the holes the case already has, so you can mix them with screws or switch back at any time. No other part changes. The STLs are in [`STL/plugs/`](STL/plugs).

## How they hold

Each plug has a smooth shank that passes through the clearance hole, then a grip pin that you push into the screw pilot. The grip pin has four thin crush ribs that are 0.3 mm bigger than the pilot. They squash as the pin goes in, so the pin holds by friction. The plug's head clamps the part in the same way a screw head did.

To take a part off, pull its plugs straight out. A small flat screwdriver fits the slot across each head, so you can twist the plug and lever it out. Each removal wears the ribs a little. Plugs are cheap to reprint, so print spares.

## What to print

| File | How many | Replaces |
|---|---|---|
| `front-plug.stl` | 4 | the front panel's M3 × 10 screws |
| `rear-plug.stl` | 4 | the rear panel's M3 × 8 screws |
| `lid-plug.stl` | 4 | the lid's low-profile M3 × 6 screws. The head sits in the screw recess, 0.2 mm below the top |
| `floor-plug.stl` | 4 | the M3 × 6 screws and washers of the reader holder (2) and the screen bracket (2) |
| `board-plug.stl` | 4 | the front board's M2 × 6 screws |
| `pi-stand-front.stl` | 2 | with the next three, the Pi's standoffs and all eight M2.5 screws |
| `pi-stand-rear.stl` | 2 | |
| `pi-dac-spacer.stl` | 4 | |
| `dac-stand.stl` | 2 | nothing: these are new supports under the DAC's sockets |
| `plug-gauge.stl` | 1 | print this first |

**All in one print:** `plug-sheet.stl` has every part in the table above except the gauge, as many as the case takes, plus two spare board plugs. The parts stand on a 94 × 53 mm sheet in the same orientation as the single files. They hang from a ladder of runners like a model kit. Each part's tab is a short two-layer bridge, a layer above the bed, that narrows to a 0.5 mm neck where it meets the part. Snip each neck with flush cutters next to the part and trim off the nub: on the stands, the tab meets the end of the bar that sits mid-slot, so any nub left there touches nothing. To change the number of spares, edit `SPARES` in `plugs.py`. The single files are still there if you only need a few plugs.

The plugs still need the bought parts that are not screws: the nuts on the encoder and the power key, and the four M2.5 screws that hold the screen on its brass standoffs. The Fermion EC11 encoder module, if you use it, keeps its two M3 screws: no plug replaces them.

## Printing

- **Print `plug-gauge.stl` first**, with the settings you will use for the plugs. Its holes are made the same way as the case's: from left to right, an M3 pilot, the front board's M2 pilot, an upper spacer's socket, and a floor slot. A plug should go in with a firm push and should not turn by hand. If a plug is too tight or too loose, change `SQUEEZE` (or `SQUEEZE_M2` for the board plugs) in `plugs.py` and rebuild.
- Every file is already oriented for printing, so print it as it loads, with no supports. Plugs print head down, so the face of each head comes off the bed smooth.
- Use PETG if you can: it bends where PLA snaps. Use 100% infill, or enough walls that the pins come out solid.
- Print several plugs at once, or turn on your slicer's minimum layer time, so each small layer has time to cool.
- `board-plug.stl` is the most delicate part: its pin is only 1.3 mm across between the ribs. Print a few extra.

## Fitting

- **Panels, lid, reader holder, screen bracket:** put each plug through its hole and push it home with your thumb until the head seats. Do not hammer the plugs in. If a horizontal pilot in a corner tower sagged when the chassis printed, clear it by turning a 2.5 mm drill by hand. Do not run a screw into the pilot first: the thread it cuts leaves less plastic for the ribs to grip.
- **Screen bracket:** a plug does not clamp as hard as a screw and washer. Push the bracket forward until the glass touches the panel, then press the two plugs home. The foam pad under the lid keeps the bracket in place.
- **Front board:** lay the panel, carrier, spacer and board together as the assembly guide describes. Then push a board plug through each corner hole from the back of the board, until it reaches the panel.
- **Pi and DAC:**
  1. Press a `pi-stand-front` into the front of each floor slot, with its long bar pointing forward, and a `pi-stand-rear` into the back of each slot. Each bar runs to the end of its slot. This holds the stack where it belongs, with the DAC's rear edge just short of the rear panel, and an RCA plug pushed in cannot slide the stack forward.
  2. Lay the Pi on the stands so their pins go through its four holes.
  3. Press a `pi-dac-spacer` onto each pin that sticks up through the Pi.
  4. Push a `dac-stand`'s pin up into each of the DAC's two rear holes. The ribs hold it there.
  5. Plug the DAC onto the Pi. The spacers' pins go through its front holes. The rear stands rest on the floor under the RCA sockets, so plugging in a cable does not bend the DAC on its header.

## Changing them

Every size comes from `case.py`, so the plugs still fit after you change the case and rebuild it. `plugs.py` holds the plugs' own sizes. To rebuild them, run this from this folder:

```sh
blender -b -P build_plugs.py
```

This rewrites `STL/plugs/`, including the sheet, and changes no other file. It checks that every plug is a closed solid that sits flat on the bed. It also puts each plug in its place in the case and checks it against the printed parts and the stand-ins for the boards, and reports anything else in its way. For the sheet, it checks that it is one piece, that every tab merged into its part, and that no two parts touch.
