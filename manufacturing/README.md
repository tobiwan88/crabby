# JLCPCB review · 2026-12-18

**19 December update.** For the 0.70 mm soldered OLED use [FACE D](JLCPCB-FACE-D-HOLD) only. Its 42 placements, 132 anchor checks and bare flex lands supersede the C instructions for this variant. The combined RFQ, check_jlc.py and stock totals below cover A3 + C only. See [D checks](../track-c-hw-fw/ecad-face-d/README.md).

**Production HOLD.** Use A3 and FACE for DFM quotation only. A2 is an archived upload set without a matching current KiCad source. Never combine revisions. No purchase, placement approval, first article or battery qualification is recorded here.

| Project | Standard PCBA | Native checks | Upload verification |
|---|---|---|---|
| [A3](JLCPCB-A3) | 65 × 55 mm, 6 layers, top only | ERC, DRC, schematic parity and Monkey parity clean | 14 CAM files, 39 BOM lines, 105 placements, 371 alignment points |
| [FACE C](JLCPCB-FACE) | 36 × 24 mm, 4 layers, both sides | ERC, DRC, schematic parity and Monkey parity clean | 13 CAM files, 18 BOM lines, 7 top + 36 bottom, 164 alignment points |

Use the [quotation email](RFQ.md) with separate upload sets. On 18 December, both fresh BOM/CPL exports matched the upload files byte for byte. The independent Monkey board net inventory was empty for A3. The native pad audit passed. No approved independent pin intent was supplied.

## Release blockers

1. **Verify FACE C supplies and J2 fit.** The [Winstar connector-tail panel](https://media.digikey.com/pdf/Data%20Sheets/Winstar%20Display%20PDFs/WEO012864DWPP3N00F00.pdf) uses VDD 2.8–3.3 V and VBAT 3.3–4.2 V. Check 3V0 at J2.9 and 3V6 at J2.6. Flex width tolerances overlap only partially. Obtain lot qualification and follow the [FACE DFM and bench checklist](../track-c-hw-fw/ecad-face/JLCPCB.md).
2. **A3 power and assembly.** Follow the [DFM questions](../track-c-hw-fw/ecad-1s/JLCPCB.md) and [simulator procedure](../track-c-hw-fw/ecad-1s/BUILD.md). Obtain written stack, USB impedance, via fill/cap, mask, stencil, land and inspection acceptance. Verify load steps including FACE, USB transitions, charge inhibition, cutoff/restart and temperatures. Keep real cells disconnected. Confirm exact pack, protection, leads and NTC separately.
3. **FACE assembly.** Fit C19273955 as J2 on top, opening down. Connect the glass after reflow without soldering. Verify U1 A1, split thermal paste, X-ray, bottom J1 opening and U2/U3 orientation. Confirm fold length, exposed flex side, pin 1, optical window and crosstalk on a physical assembly. Check J7 → J1 continuity 1:1 before power, both I²C devices and rise times at each logic level.
4. **Both boards.** Request temporary carriers at least 70 × 70 mm with tooling and fiducials. Protect connector access, antenna, flex edge and notch. Obtain placement previews, inspect first articles and archive measured limits and results before releasing a lot. See [JLCPCB assembly](https://jlcpcb.com/capabilities/pcb-assembly-capabilities), [PCB limits](https://jlcpcb.com/capabilities/Capabilities) and [body spacing](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components).
5. **Supply.** The 18 December snapshots cover two boards each before attrition (296 placements across 52 shared and unique order codes). A3 U7 C2653782 (TPS22990DMLT) had exactly two units listed with no spare. Keep on hold until confirmed. The former C962990 was unavailable. Recheck total pooled demand, attrition and reservation at quotation. No automatic substitutions.

## Nominal spacing

Run [jlc_spacing.py](../scripts/jlc_spacing.py) with KiCad Python and pcbnew. Same-side 0603/0805 bodies approach the screened leadless ICs to 1.031 mm on A3 (U7/C8) and 1.050 mm on FACE (U6/C19). The 1 mm threshold applies the QFN recommendation conservatively to LGA and WSON. Check assembly tolerances separately. A3 DFM.txt checks pad bounds and can therefore flag smaller distances.

## Recheck

Run A3 [verify.py](../track-c-hw-fw/ecad-1s/verify.py) in the ECAD environment and the [FACE workflow](../track-c-hw-fw/ecad-face/README.md). After exports run `python3 scripts/check_jlc.py` from the repository root with KiCad 10 installed. It compares fresh plots and drills against both ZIPs excluding timestamp records, validates SHA256SUMS, pooled demand against stock snapshots and BOM/CPL reference sets, and checks J7/J1 against native XML. A successful exit checks file consistency only. Independent pin-level sign-off and physical measurements remain open. Upload only Gerber.zip, BOM.csv and CPL.csv for each quoted assembly.
