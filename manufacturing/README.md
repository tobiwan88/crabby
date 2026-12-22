# Manufacturing

**Production hold.** Quotation and DFM review only. Never combine revisions.

## Build the packages

Only this documentation is in git. From the repository root, with `$PY` set to KiCad Python:

```sh
(cd track-c-hw-fw/ecad-1s && python3 jlc_stock.py && python3 quote.py)   # A4
(cd track-c-hw-fw/ecad-face && $PY export_jlc.py)                          # FACE C
(cd track-c-hw-fw/ecad-face-d && $PY export_jlc.py)                        # FACE D
python3 scripts/check_jlc.py
```

## Release blockers

1. **Verify FACE C supplies and J2 fit.** The [Winstar connector-tail panel](https://media.digikey.com/pdf/Data%20Sheets/Winstar%20Display%20PDFs/WEO012864DWPP3N00F00.pdf) uses VDD 2.8–3.3 V and VBAT 3.3–4.2 V. Check 3V0 at J2.9 and 3V6 at J2.6. Flex width tolerances overlap only partially. Obtain lot qualification and follow the [FACE DFM and bench checklist](../track-c-hw-fw/ecad-face/JLCPCB.md).
2. **A4 power and assembly.** Follow the [DFM questions](../track-c-hw-fw/ecad-1s/JLCPCB.md) and [simulator procedure](../track-c-hw-fw/ecad-1s/BUILD.md). Obtain written stack, USB impedance, via fill/cap, mask, stencil, land and inspection acceptance. Verify load steps including FACE, USB transitions, charge inhibition, cutoff/restart and temperatures. Keep real cells disconnected. Confirm exact pack, protection, leads and NTC separately.
3. **FACE assembly.** Fit C19273955 as J2 on top, opening down. Connect the glass after reflow without soldering. Verify U1 A1, split thermal paste, X-ray, bottom J1 opening and U2/U3 orientation. Confirm fold length, exposed flex side, pin 1, optical window and crosstalk on a physical assembly. Check J7 → J1 continuity 1:1 before power, both I²C devices and rise times at each logic level.
4. **Both boards.** Request temporary carriers at least 70 × 70 mm with tooling and fiducials. Protect connector access, antenna, flex edge and notch. Obtain placement previews, inspect first articles and archive measured limits and results before releasing a lot. See [JLCPCB assembly](https://jlcpcb.com/capabilities/pcb-assembly-capabilities), [PCB limits](https://jlcpcb.com/capabilities/Capabilities) and [body spacing](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components).
5. **Supply.** A4 U7 C2653782 (TPS22990DMLT) had only two units listed on 2026-12-22, no spare. Keep on hold until confirmed. The former C962990 was unavailable. Recheck total pooled demand, attrition and reservation at quotation. No automatic substitutions.
