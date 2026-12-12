# Crabby A1 · 1S · prototype quotation request

Please quote two assembled engineering samples, including the minimum bare PCB lot, Standard PCBA, top side only, 98 SMT components per board. Please return itemized tooling, sourcing, assembly and inspection costs and estimated lead time. This is a DFM and availability request only. Please hold fabrication until the placement preview and all exceptions have been approved.

## Upload set

- A1-PCB.zip contains the six copper layers, two masks, two legends, top paste, routed outline and separate PTH / NPTH drills.
- BOM.csv contains 39 lines. CPL.csv contains 98 placements, millimetres, absolute Gerber frame with positive Y up. Use the solder-paste layer as a population cross-check. Do not populate J1, J2, J4, J6 or the 20 bare backside test pads. Include J3 shell stakes in the process review.
- Keep the 65 × 55 mm finished outline, FR-4 1.6 mm, ENIG, green solder mask, white legends and lead-free assembly. Add temporary rails and tooling for Standard PCBA. Do not put tabs under the overhanging radio module or USB shell.

## Sourcing exception

Please quote Global Sourcing for TI CSD83325L, YJE-6, Q2 and Q3, C2860700. Four fitted pieces are needed for two boards plus your specified assembly attrition. Please confirm procurement minimum, approved source, package orientation and delivery date. The exact MPN is listed at [DigiKey](https://www.digikey.de/en/products/detail/texas-instruments/CSD83325L/5039318). The TI small reel CSD83325LT, C2859735, also showed zero JLC stock at review. Please return any suggested alternative for engineering review. Do not omit, bridge or substitute these parts.

## DFM questions

1. Confirm stack, dielectric thicknesses and USB geometry for 90 Ω differential. From top to bottom use signal, continuous GND, power, power, continuous GND, signal. Quote 1 oz copper on all six layers. Flag any copper thickness or stack changes.
2. Confirm epoxy-filled, planarized, copper-capped vias in pad. Check Q2/Q3 source lands and adjacent vias, U4/U7 exposed pads and U5 switch lands. Do not substitute simple tenting.
3. Review mask registration, mask dams and paste reduction against the assembled pad shapes. Check U3 spacing down to 0.15 mm, U4 lead width 0.20 mm, U5 composite sections 0.225 mm, U7 lead width 0.24 mm and joined extensions, and Q2/Q3 round lands 0.30 mm on 0.65 mm pitch. Advise on stencil and hidden-joint X-ray inspection.
4. Check J3 plated slots, USB edge clearance, J4 1.90 mm finished plated holes, mounting holes and rear probe access. Confirm module and IC orientations, diode stripe and C22/C25 polarity against the placement preview. Report any ambiguous rotations before assembly.
