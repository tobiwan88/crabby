# Crabby A2 · 1S · prototype quotation request

Please quote two assembled engineering samples, including the minimum bare PCB lot, Standard PCBA, top side only, 92 SMT components per board. Please return itemized tooling, sourcing, assembly and inspection costs and estimated lead time. This is a DFM and availability request only. Please hold fabrication until the placement preview and all exceptions have been approved.

## Upload set

- Gerber.zip contains the six copper layers, two masks, two legends, top paste, routed outline and separate PTH / NPTH drills.
- BOM.csv contains 34 lines. CPL.csv contains 92 placements, millimetres, lower-left board origin shared with Gerbers and drills with positive Y up. Use the solder-paste layer as a population cross-check. Do not populate J1, J2, J4, J6 or the 20 bare backside test pads. Include J3 shell stakes in the process review.
- Keep the 65 × 55 mm finished outline, FR-4 1.6 mm, ENIG, green solder mask, white legends and lead-free assembly. Please design a routed carrier of at least 70 × 70 mm including temporary rails, fiducials and tooling holes for Standard PCBA. Do not put tabs under the overhanging radio module or USB shell.

## Sourcing

Please confirm the listed JLCPCB inventory for two assemblies plus attrition. Flag any shortages or special handling before ordering. Do not substitute, bridge or omit components.

## Assembly review required

Please review the three footprints in DFM.txt against the [general 0.25 × 0.25 mm SMD pad guidance](https://jlcpcb.com/capabilities/Capabilities). U7 includes joined 0.125 mm extensions on pins 9 and 10. Review the merged lands. The [spacing recommendations](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components) use component extremities. DFM.txt flags nearby rectangular pad bounds using 1 mm as a conservative QFN proxy. Check actual component clearance and rework access, especially C11/U7 and C17/U5. Confirm X-ray inspection for U1 and U3.

## DFM questions

1. Confirm stack, dielectric thicknesses and USB geometry for 90 Ω differential. From top to bottom use signal, continuous GND, power, power, continuous GND, signal. Quote 1 oz copper on all six layers. Flag any copper thickness or stack changes.
2. Confirm epoxy-filled, planarized, copper-capped vias in pad. Check U4/U7 exposed pads and U5 switch lands. Do not substitute simple tenting.
3. Review mask registration, mask dams and paste reduction against the assembled pad shapes. Check U3 spacing down to 0.15 mm, U4 lead width 0.20 mm, U5 composite sections 0.225 mm and U7 lead width 0.24 mm with joined extensions. Advise on stencil and hidden-joint X-ray inspection.
4. Check J3 plated slots, USB edge clearance, J4 1.90 mm finished plated holes, mounting holes and rear probe access. Confirm module and IC orientations, diode stripe and C22/C25 polarity against the placement preview. Report any ambiguous rotations before assembly.

## Top placement approval

Use the supplied CPL once, with the USB edge at the top. Do not retain manual corrections from a previous import. Confirm physical leads against the Gerbers and return the aligned preview before production. If your library uses a different origin, register to the following features.

| Reference | Top view acceptance check |
|---|---|
| U1 | Antenna over top edge. Pin 1 upper left. Both side rows, bottom row and ground pad aligned. |
| J3 / J5 | USB opens up with both locating pegs and all four stakes centered. JST opens down, pin 1 upper left. |
| U2 | Long axis vertical. Pin 1 upper left, 14 leads on each side. |
| U3 / U4 / U6 / U8 | Pin 1 upper left. U6 has three leads on the left, U8 has two on the left. |
| U5 | FB pin 1 lower left. Pins 8–11 run down the left edge. Check alignment of the asymmetric switch lands. |
| U7 | CT pin 1 upper right, VOUT pins 8–10 on the lower row. |
| Q1 | Gate pin 1 lower right, single drain lead left. |
| D2 / C22 / C25 | D2 cathode band left. Negative stripes at bottom of C22 and right of C25. |
