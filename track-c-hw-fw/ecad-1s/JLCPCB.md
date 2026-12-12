# Crabby A1 · 1S · prototype quotation request

Please quote two assembled engineering samples, including the minimum bare PCB lot, Standard PCBA, top side only, 98 SMT components per board. Please return itemized tooling, sourcing, assembly and inspection costs and estimated lead time. This is a DFM and availability request only. Please hold fabrication until the placement preview and all exceptions have been approved.

## Upload set

- A1-PCB.zip contains the six copper layers, two masks, two legends, top paste, routed outline and separate PTH / NPTH drills.
- BOM.csv contains 40 lines. CPL.csv contains 98 placements, millimetres, absolute Gerber frame with positive Y up. Use the solder-paste layer as a population cross-check. Do not populate J1, J2, J4, J6 or the 20 bare backside test pads. Include J3 shell stakes in the process review.
- Keep the 65 × 55 mm finished outline, FR-4 1.6 mm, ENIG, green solder mask, white legends and lead-free assembly. Please design a routed carrier of at least 70 × 70 mm including temporary rails, fiducials and tooling holes for Standard PCBA. Do not put tabs under the overhanging radio module or USB shell.

## Sourcing

Please confirm the listed JLCPCB inventory for two assemblies plus attrition, including Q2 C5290311 and R53 C2073455. Flag any shortages or special handling before ordering. Do not substitute, bridge or omit components.

## Assembly review required

The [Standard process](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) lists 0.35 mm IC pitch and 0.30 mm BGA pitch. [Q2 C5290311](https://jlcpcb.com/partdetail/C5290311) is listed for assembly. Its CSP has 0.325 mm minimum terminal pitch. Please confirm the applicable placement process and stencil for the exact Gerbers. Do not assume BGA capability applies to these oblong lands.

Please review the four footprints in DFM.txt against the [general 0.25 × 0.25 mm SMD pad guidance](https://jlcpcb.com/capabilities/Capabilities). U7 includes joined 0.125 mm extensions on pins 9 and 10. Review the merged lands. The [spacing recommendations](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components) use component extremities. DFM.txt flags nearby rectangular pad bounds using 1 mm as a conservative QFN proxy. Check actual component clearance and rework access, especially C11/U7 and Q2/R53. Confirm X-ray inspection for U1 and U3.

## DFM questions

1. Confirm stack, dielectric thicknesses and USB geometry for 90 Ω differential. From top to bottom use signal, continuous GND, power, power, continuous GND, signal. Quote 1 oz copper on all six layers. Flag any copper thickness or stack changes.
2. Confirm epoxy-filled, planarized, copper-capped vias in pad. Check Q2 source lands and adjacent vias, U4/U7 exposed pads and U5 switch lands. Do not substitute simple tenting.
3. Review mask registration, mask dams and paste reduction against the assembled pad shapes. Check U3 spacing down to 0.15 mm, U4 lead width 0.20 mm, U5 composite sections 0.225 mm, U7 lead width 0.24 mm and joined extensions, and Q2 oblong 1.04 × 0.175 mm lands with 0.15 mm same-net gaps and 0.25 mm round gates. Check the Q2 dot against pin 1 at the upper right in board top view, the 0.13 mm maximum package thickness and the R53 0508 long-side terminals. Advise on stencil and hidden-joint X-ray inspection.
4. Check J3 plated slots, USB edge clearance, J4 1.90 mm finished plated holes, mounting holes and rear probe access. Confirm module and IC orientations, diode stripe and C22/C25 polarity against the placement preview. Report any ambiguous rotations before assembly.
