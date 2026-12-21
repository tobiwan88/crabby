# Sideways Sunset · A3 rear legend study

![Proposed rear artwork on the mirrored KiCad legend and mask](sideways-sunset.png)

[Transparent vector artwork](sideways-sunset.svg) · 65 × 55 mm artboard, viewed from the back with USB at upper right. Use the full canvas for registration. The six legs, two mittens and OLED face use the seven colours in [crabby.json](../../../config/crabby.json). The cream background and dark technical lettering in this mockup simulate a light board. The actual A3 quotation retains green mask and white silk.

Replace only the central line crab, retaining the small revision logo. The preview uses mirrored KiCad 10 B.Silkscreen and B.Mask plots fitted to the board. The old icon was cleared in the preview at x 24–34, y 26–32 mm from top left. At 40 pixels/mm the artwork did not intersect either the remaining legend or mask openings expanded by 8 pixels (0.20 mm). This raster screen excludes process registration tolerances. Confirm orientation, minimum detail, pad clearance and colour with a physical proof before any transfer.

**Concept only.** [JLCPCB's colour process](https://jlcpcb.com/help/article/how-to-design-multi-color-silkscreen-using-easyeda) lists white 2/4-layer boards, EasyEDA Pro exports and tented, untented or plugged vias. A3 uses six layers with filled and copper-capped vias in pad. Keep the stack and via process. A separate UV print would need supplier qualification including reflow compatibility and probe access.

## Review on 2026-12-17

KiCad 10.0.7 ERC, DRC, schematic parity and KiCad Monkey netlist comparison passed on A3 and FACE C under existing project settings. No independent approved pin intent was supplied. The upload check matched 105 and 43 placements respectively, plus both CAM archives and J7/J1 connectivity. Nominal leadless IC to chip minima were 1.031 mm (U7/C8) and 1.050 mm (U6/C19). Check actual tolerances against the [spacing guidance](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components).

Keep the [production hold](../../../manufacturing/README.md). U7 had no attrition margin in the December 16 snapshot. FACE J2 and the OLED tail share only 15.41–15.51 mm of their specified width ranges. Confirm actual mating, supply rails, A3 power tests and factory DFM before release.
