# Crabby FACE D · soldered SSD1315 OLED

For the 0.96" 128 × 64 **SSD1315** panel with a 30-contact solder tail at 0.70 mm pitch and 24.74 × 16.90 mm glass. FACE C, its ZIF socket and the Winstar panel do not mix with D. The A4 cable and mounting pattern are the same.

## Match with the controller

| Panel | FACE D | [SSD1315](https://cursedhardware.github.io/epd-driver-ic/SSD1315.pdf) |
|---|---|---|
| VDD, pin 9 | 3.0 V, up first | 1.65–3.5 V |
| VBAT, pin 6 | 3.6 V, enabled by 3V0 | 3.0–4.5 V |
| BS2 BS1 BS0 | 0 1 0 | I²C, address 0x3C with D/C# low |
| IREF, pin 26 | open, R14 not fitted | internal 30 µA by `AD 30`, sent by [face_init](../motion/face.c) |
| VCC, VCOMH | C15, C14 2.2 µF 16 V | 2.2 µF, VCC 7.5 V by `8D 14` |
| Flying capacitors | C10, C11 2.2 µF | ≥1 µF |
| RES# | 10 kΩ and 1 µF from 3V0 | ≥3 µs low. The advised 20 ms wait before it is not met, so test cold starts |

All 30 pins follow the panel listing. They also match the [DLO12864PK-096B](https://www.display-zone.com/wp-content/uploads/sites/22/2026/04/DLO12864PK-096B-01-manual.pdf), an SSD1315 module with the same tail.

## Check on the real panel

1. **Before ordering:** hold the screen towards you with the tail down. Pin 1 is on the left and bare contacts are visible on this side.
2. **Before soldering:** fold the tail back under the glass without a twist. Pin 1 lands at X 7.85, pin 30 at X 28.15, the tip at about Y 3.10. The lands are 0.45 × 2.50 mm, Y 0.85–3.35 from the lower edge. The fold assumes a 1.65 mm centreline radius, 1.26 mm glass and 0.13 mm film. Do not crease the tail.
3. **Before power:** inspect all 30 joints for shorts. Check 3.0 V at C13 and 3.6 V at C12 before fitting the panel.

## Build

KiCad 10 with kicad-cli on PATH and KiCad Python as PY, in this directory:

    python3 build_face.py && python3 export_tables.py && "$PY" build_pcb.py
    python3 ../ecad-face/jlc_stock.py .
    "$PY" export_jlc.py

The SES is a partial route completed by build_pcb.py. Retain the matching pair. Export checks parity, pin order, pad positions, unfitted parts, stencil contents, placement anchors and via clearance.

The printed parts differ from FACE C. In track-a-cad, `../.venv/bin/python assembly.py --face-d` raises the panel 1.15 mm, changes the bezel and relieves the canopy into out/face-d. It is a fit study, not a print release.
