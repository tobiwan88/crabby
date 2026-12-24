# Crabby A4 · protected-pack engineering sample

**Two assembled boards for isolated simulator testing.** This is the build instruction for this iteration. It supersedes the reference assembly for J4 and J6. No battery, XT30, J6 plug or actuator is part of the assembly order.

## Assembly order

The order form values are in `ORDER.txt`, written by [order.py](../../scripts/order.py). JLCPCB.md holds the notes for the factory. The dated availability.csv covers the SMT BOM only. Prefer exact MPNs stocked by JLCPCB. Recheck stock including assembly losses before payment.

1. Submit `Gerber.zip` for board manufacture. Use `BOM.csv` and `CPL.csv` for **116 top placements per board** across 42 BOM lines. Request two assembled samples, accepting the supplier's minimum bare-board quantity if appropriate. Leave J1, J2, J4 and J6 unpopulated. The 20 back-side probe pads are bare ENIG, without paste. The KiCad images show the nominal connectors for orientation only.
2. Quote Standard PCBA, 65 × 55 mm finished, 1.6 mm FR-4, six layers, 1 oz finished outer copper and 1 oz inner copper requested. Confirm the proposed stack and price. Keep GND on layers 2 and 5. ENIG, green solder mask, white legends, lead-free assembly. Use epoxy-filled, planarized, copper-capped vias in pad on both sides. No open or tent-only via-in-pad substitutions.
3. Provide a carrier at least 70 × 70 mm with temporary assembly rails, tooling and fiducials. Review DFM.txt and obtain explicit confirmation for all flagged land patterns. Keep tooling clear of module overhang, USB opening, mounting holes and rear probes. Confirm the 0.15 mm U3 spacing, U5/U7 composite lands (`0.225` / `0.24` mm sections), U4/U5/U7 QFN neighbor clearances and J3 shell slots. Confirm USB shield stake soldering. Inspect hidden joints by X-ray. Return any exceptions before tooling.
4. Verify MPN availability including `C2678753` (`PCA9685PW,118`), `C54313` (`BQ24074RGTR`), `C2071868` (`AP63200WU-7`), `C55266` (`TPS2553DBVR`), `C7519` (`USBLC6-2SC6`), `C48427` (`SWPA4020S4R7MT`), `C5219223`, `C2150113`, `C149578` and `C147767` (`220 µF` polymers). Return shortages for engineering review. No unattended substitutions. Check pin 1, diode polarity (`D1, D2, D5, D6`) and `C22/C25/C31` polarity against the top view. Use the Gerber frame for CPL coordinates. Confirm the preview before paying.

The rear legend carries `REV A4` and the commit the Gerbers were built from. Commit the design first, then run `quote.py`. A trailing `+` means the design files had uncommitted changes. Do not order a `+` build.

## First article

Use [bench-bom.csv](bench-bom.csv) for both fixtures. Have the assembler leave all hand fittings out. Secure the leads to the fixture before use. Verify continuity and polarity on every connection. J4.1 is system ground, shared with USB. `F1` protects `VBAT_IN -> VBAT` (8 A fast blow), while factory pack protection remains required for overvoltage/overdischarge/short events. Keep the simulator floating with independent current limiting, overvoltage shutdown and sink capability during charger tests.

- **Board 1** — inspect and check unpowered rails first. With RUN open and USB absent, a floating 3.8 V current-limited PSU with independent shutdown is sufficient. Switch to an isolated source/sink simulator before connecting USB. Start with a low current limit, verify off-state behavior, then raise the limit deliberately for measured startup. Confirm RUN inhibits charging before testing logic. Check the probe map. Stop for unexpected current, repeated resets, excessive heat or incorrect rail voltages.
- **Board 2** — repeat the baseline before load testing. Use a protected electronic load and verify the external cutoff before increasing current. Log J4 differential voltage, TP11, TP13, TP16, input current, ambient and U5/U6/L2 temperatures. Begin with brief low loads. Increase only after checking thermal drift. Measure actual logic duty cycle. Do not apply a hard short or test a fault with a real cell.
- Reserve 25% over the estimated total demand. In the first servo experiment connect one unloaded, mechanically supported servo only after rail verification and approval for motion. Measure idle, start, reversal and loaded current. The host limiter is unflashed and cannot interrupt fault current. No automatic re-arm after a trip.

## Temperature and live-cell boundary

Solder the isolated 103AT-2 leads to J6.3 TS and J6.4 system ground. Use a temperature-controlled coupon and reference thermometer first. Check sensor open, short and detachment. For a future approved cell attach the insulated sensor to the broad pouch face with thin insulating tape and strain relief, away from leads and board heat. Never solder onto the cell or connect the sensor to cell negative.

For a **provisional** 0–45 °C cell charging range, subtract 5 °C at each end. Require charge off outside 5–40 °C, including measurement error and thermal lag. Tighten this to the actual cell limits when selected. Verify an independent, fail-off temperature interlock on the charger supply before live charging, and test `BQ24074RGTR` TS open/short and `~CE` inhibit behavior on the simulator first. A detached sensor can read room temperature.

Before any live pack, provide a physically incompatible 1S connection, upstream lead protection and fast hardware current limiting validated for the boost pass-through fault. U7 is a load switch. An output short can conduct through the boost even with switching stopped. Also validate output overvoltage protection, input ringing, low-voltage restart, pack protection recovery and lead current limits. No deliberate short on this prototype.

## Quote and placement controls

Select **2 assembled boards** (`232` total SMT placements before attrition across 42 unique BOM lines) independently of the bare-board lot. Confirm selected quantity, feeder fees and actual attrition in checkout before paying. Retain the specified parts and check X-ray inspection line items for `U1`, `U3` and `U4` QFN-16.

Reimport the generated CPL without previous manual rotations. Review the [top placement checklist](JLCPCB.md#top-placement-approval) before payment. The original KiCad position export uses different origins and orientations.

The quote script checks the emitted CPL with KiCad Python. The [anchor table](jlc_anchors.csv) records projected points from EasyEDA's public product footprints (2026-12-12, e.g. [C92206](https://easyeda.com/api/products/C92206/components?version=6.4.19.5)). Coordinates are in mm relative to the library origin, X right and Y down. Each label is the corresponding KiCad pad number. D2, D5 and D6 map by cathode and anode, J3 includes paired USB contacts, shield slots and unnumbered pegs, and J5, J7 and J8 include mounting tabs. U7 uses the 11 terminal centers. Its supplier drawing also includes a common VOUT copper polygon across pins 8–10, not a separate terminal. Keep the TI layout for the joined lands. Recheck anchors and corrections for any sourcing or library change. Point containment tests orientation and registration only. The live assembler model, solder coverage and DFM exceptions still require review.
