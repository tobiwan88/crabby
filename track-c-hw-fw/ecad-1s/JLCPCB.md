# Crabby A4 · 1S · prototype assembly notes

Please build two assembled engineering samples, including the minimum bare PCB lot, Standard PCBA, top side only, 122 SMT components per board. Start production only after we have approved the production file and the placement preview.

## Upload set

- Gerber.zip contains the six copper layers, two masks, two legends, top paste, routed outline and separate PTH / NPTH drills.
- BOM.csv contains 47 SMT lines. CPL.csv contains 122 placements, millimetres, lower-left board origin shared with Gerbers and drills with positive Y up. Use the solder-paste layer as a population cross-check. Do not populate J1, J2, J4, J6 or the 20 bare backside test pads. Include J3 shell stakes in the process review.
- Keep the 65 × 55 mm finished outline, FR-4 1.6 mm, ENIG, green solder mask, white legends and lead-free assembly. Please design a routed carrier of at least 70 × 70 mm including temporary rails, fiducials and tooling holes for Standard PCBA. Do not put tabs under the overhanging radio module or USB shell.

## Sourcing

U7 is [TPS22990NDMLT, C2150113](https://jlcpcb.com/partdetail/C2150113). C2653782 and C962990 sold out in December 2026. The N variant has the same pins, lands and on-resistance but no output discharge. PG empties `VBAT_SW` through R50 instead, in about a second. [pcba_spice.py](../../track-b-sim/pcba_spice.py) covers this. Do not substitute, bridge or omit components.

## Assembly review required

Please review the footprints in DFM.txt against the [general 0.25 × 0.25 mm SMD pad guidance](https://jlcpcb.com/capabilities/Capabilities). U7 includes joined 0.125 mm extensions on pins 9 and 10; U5 has 0.225 mm switch pad sections. Review the merged lands. The [spacing recommendations](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components) use component extremities. DFM.txt flags nearby rectangular pad bounds using 1 mm as a conservative QFN proxy (`C9/C28/R37/R38 near U4`, `C11/C12/U7`, `C16/C17/U5`, `C34/U11`, `R63/R64/D4/U11 near Q1`). The nearest nominal chip-to-body gap in the U3/U4/U5/U7 screen is 1.031 mm (U7 to C8). U11 and Q1 are placed at 1.0 mm or more from every chip. Check actual component clearance and rework access. Confirm X-ray inspection for `U1`, `U3`, `U4`, `U5`, `U7` and `Q1`.

## DFM questions

1. Any standard 6-layer 1.6 mm build is fine. No impedance control: USB runs at 12 Mbit/s over 30 mm. From top to bottom use signal, continuous GND, power, power, continuous GND, signal. Use 1 oz copper on all six layers. Flag any copper thickness or stack changes.
2. Confirm epoxy-filled, planarized, copper-capped vias in pad. Check U4/U7 exposed pads, U5 switch lands and vias at C22 positive, C25 negative, both C31 lands and the four lands of F1 and Q1. Inspect both lands of each polymer capacitor for planar surfaces. Do not substitute simple tenting.
3. Review mask registration, mask dams and paste reduction against the assembled pad shapes. Check U3 spacing down to 0.15 mm, U4 QFN-16 0.5 mm pitch thermal pad, U5 composite sections 0.225 mm and U7 lead width 0.24 mm with joined extensions. Advise on stencil and hidden-joint X-ray inspection.
4. Check J3 plated slots, USB edge clearance, J4 1.90 mm finished plated holes, mounting holes and rear probe access. Confirm module and IC orientations (`U1–U11`, `Q1`, `D4`), diode stripes (`D1, D2, D5, D6`) and `C22/C25/C31` (EIA-7343-28) polarity against the placement preview. Report any ambiguous rotations before assembly.

## Top placement approval

Use the supplied CPL once, with the USB edge at the top. Do not retain manual corrections from a previous import. Confirm physical leads against the Gerbers and return the aligned preview before production. If your library uses a different origin, register to the following features.

| Reference | Top view acceptance check |
|---|---|
| U1 | Antenna over top edge. Pin 1 upper left. Both side rows, bottom row and ground pad aligned. |
| J3 / J5 / J7 / J8 | USB opens up with both locating pegs and all four stakes centered. The two JST-SH sockets and the JST-GH socket J8 open down, pin 1 upper left. |
| U2 | Long axis vertical (`PCA9685PW,118`). Pin 1 upper left, 14 leads on each side. |
| U3 / U4 / U6 / U8 / U9 / D4 | `U3` / `U4` / `U6` / `U8` / `U9`: pin 1 upper left (`U4` QFN-16 `BQ24074RGTR` with 4 leads per side and exposed center pad; `U6` `AP63200WU-7` and `U9` `TPS2553DBVR` SOT-23-6 have 3 leads per side; `U8` SOT-23 has 2 on left / 1 on right). `D4` (`USBLC6-2SC6`, 180°): SOT-23-6 pin 1 lower right. |
| U10 | `TPS2553DBVR` at 90°. Pin 1 lower left, 3 leads on the lower and 3 on the upper side. |
| U5 | FB pin 1 lower left. Pins 8–11 run down the left edge. Check alignment of the asymmetric switch lands. |
| U7 | CT pin 1 upper right, VOUT pins 8–10 on the lower row. |
| U11 | `BQ29700DSER`, WSON-6 1.5 × 1.5 mm at 0°. Pin 1 upper left, 3 leads on each side. |
| Q1 | `CSD87313DMS`, WSON-8 3.3 × 3.3 mm. Four separate leads on the right, pin 1 lower right. The two large pads on the left. |
| F1 / L3 | `F1` (`S1206-FA-8.0A`) vertical at 270°. `L3` (`SWPA4020S4R7MT`) vertical at 90° aligned over pads. |
| D1 / D2 / D5 / D6 | `D_SMA` cathode bars: `D1` and `D6` left (0°), `D2` left (0°, pad 1 cathode to `HOLD`), `D5` top (270°, pad 1 cathode to `VBAT`). |
| C22 / C25 / C31 | 220 µF 7343 polymers (`10TPE220ML`): pin 1 (`+` bar) at top of `C22` left of `C25` and right of `C31`; pin 2 (`−`) at bottom of `C22` right of `C25` and left of `C31`. |
