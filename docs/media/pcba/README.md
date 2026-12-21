# PCBA layouts and renders

Generated with `kicad-cli` 10.0.7 from the KiCad boards (re-run after any layout change).

| Board | Source | Layout (SVG) | 3D render |
|---|---|---|---|
| Mainboard Rev A3 | `track-c-hw-fw/ecad-1s/crabby.kicad_pcb` | `main-layout-top.svg`, `main-layout-bottom.svg` | `main-pcba-top.png`, `main-pcba-bottom.png`, `main-pcba-iso.png`, `main-pcba-iso-bottom.png` |
| Faceboard Rev C | `track-c-hw-fw/ecad-face/crabby-face.kicad_pcb` | `face-layout-top.svg`, `face-layout-bottom.svg` | `face-pcba-top.png`, `face-pcba-bottom.png`, `face-pcba-iso.png`, `face-pcba-iso-bottom.png` |

Layout SVGs show copper, silkscreen, mask and outline. The bottom views are mirrored, as seen when the board is flipped.

Note: the VL53L8CX has no 3D model in the library, so the Faceboard front shows its footprint only (pads, keep-out, passives). J2 is a simplified closed-slide envelope. The sensor body and the OLED flex are omitted from the board render.

```
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
$K pcb export svg -l "F.Cu,F.Silkscreen,F.Mask,Edge.Cuts" --exclude-drawing-sheet --page-size-mode 2 --mode-single -o out.svg board.kicad_pcb
$K pcb render --side top -w 2000 -h 1400 --quality high --floor --background opaque -o out.png board.kicad_pcb
$K pcb render --rotate "-50,0,20" --perspective ... # iso view
```
