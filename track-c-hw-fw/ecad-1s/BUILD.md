# Crabby A1 · engineering sample 01

**Two assembled boards for isolated simulator testing.** This is the build instruction for this iteration. It supersedes the reference assembly for J4 and J6. No battery, XT30, J6 plug or actuator is part of the assembly order.

## Assembly order

Use JLCPCB.md for the DFM request. The dated availability.csv covers the SMT BOM only. Prefer exact MPNs stocked by JLCPCB. Recheck stock including assembly losses before payment.

1. Submit only the inner PCB archive for board manufacture. Use BOM.csv and CPL.csv for **98 top placements per board**. Request two assembled samples, accepting the supplier's minimum bare-board quantity if appropriate. Leave J1, J2, J4 and J6 unpopulated. The 20 back-side probe pads are bare ENIG, without paste. The KiCad images show the nominal connectors for orientation only.
2. Quote Standard PCBA, 65 × 55 mm finished, 1.6 mm FR-4, six layers, 1 oz finished outer copper and 1 oz inner copper requested. Confirm the proposed stack and price. Keep GND on layers 2 and 5. ENIG, green solder mask, white legends, lead-free assembly. Use epoxy-filled, planarized, copper-capped vias in pad on both sides. No open or tent-only via-in-pad substitutions.
3. Provide a carrier at least 70 × 70 mm with temporary assembly rails, tooling and fiducials. Review DFM.txt and obtain explicit confirmation for the 0.325 mm Q2 CSP pitch and all flagged land patterns. Keep tooling clear of module overhang, USB opening, mounting holes and rear probes. Confirm the 0.15 mm U3 spacing, U4 0.20 mm lands, U5/U7 composite lands, Q2 0.175 mm source lands and 0.25 mm gate lands, R53 wide terminals and J3 shell slots. Confirm USB shield stake soldering. Inspect hidden joints by X-ray. Return any exceptions before tooling.
4. Verify MPN availability including C5290311, C2073455, C183096, C5219223, C962990 and C149578. Return shortages for engineering review. No unattended substitutions. Check pin 1, Q2 orientation, D2 stripe and C22/C25 polarity against the top view. Use the Gerber frame for CPL coordinates. Confirm the preview before paying.

## First article

Use Manual.csv for both fixtures. Have the assembler leave all hand fittings out. Secure the leads to the fixture before use. Verify continuity and polarity on every connection. Never join J4.1 to a G pad, USB ground or an earth-referenced instrument. That bypasses Q2. Keep the simulator floating with independent current limiting, overvoltage shutdown and sink capability during charger tests.

- **Board 1** — inspect and check unpowered rails first. With RUN open and USB absent, a floating 3.8 V current-limited PSU with independent shutdown is sufficient. Switch to an isolated source/sink simulator before connecting USB. Start with a low current limit, verify off-state behavior, then raise the limit deliberately for measured startup. Test charger recovery on the simulator if discharge starts disabled. Confirm RUN inhibits charging before testing logic. Check the probe map. Stop for unexpected current, repeated resets, excessive heat or incorrect rail voltages.
- **Board 2** — repeat the baseline before load testing. Use a protected electronic load and verify the external cutoff before increasing current. Log J4 differential voltage, TP11, TP13, TP16, input current, ambient and U5/U6/L2 temperatures. Begin with brief low loads. Increase only after checking thermal drift. Measure actual logic duty cycle. Do not apply a hard short or test a fault with a real cell.
- Reserve 25% over the estimated total demand. In the first servo experiment connect one unloaded, mechanically supported servo only after rail verification and approval for motion. Measure idle, start, reversal and loaded current. The host limiter is unflashed and cannot interrupt fault current. No automatic re-arm after a trip.

## Temperature and live-cell boundary

Solder the isolated 103AT-2 leads to J6.3 TS and J6.4 system ground. Use a temperature-controlled coupon and reference thermometer first. Check sensor open, short and detachment. For a future approved cell attach the insulated sensor to the broad pouch face with thin insulating tape and strain relief, away from leads and board heat. Never solder onto the cell or connect the sensor to cell negative.

For a **provisional** 0–45 °C cell charging range, subtract 5 °C at each end. Require charge off outside 5–40 °C, including measurement error and thermal lag. Tighten this to the actual cell limits when selected. The BQ24040 can still charge above 45 °C and the ESP32 is off during charging. A wired probe alone cannot enforce the window. Verify an independent, fail-off temperature interlock on the charger supply before live charging. A detached sensor can read room temperature.

Before any live pack, provide a physically incompatible 1S connection, upstream lead protection and fast hardware current limiting validated for the boost pass-through fault. U7 is a load switch. An output short can conduct through the boost even with switching stopped. U9 can react too slowly. Also validate output overvoltage protection, input ringing, low-voltage restart, gate recovery and pack limits. Retain the current protection threshold until tested. No deliberate short on this prototype.
