# Crabby A3 · ESP32-S3 · 1S

**[Simulator prototype order and wiring instructions](BUILD.md). Keep real cells disconnected.** 1S only, 3.7 V nominal and 4.20 V charge target. Higher voltages can damage A3. Firmware target bring-up remains pending.

Open [crabby.kicad_pro](crabby.kicad_pro) in KiCad 10 with both local library tables and the custom rule file present. Use [pinout.csv](pinout.csv) for probing, [netlist.csv](netlist.csv) for connectivity and [bom.csv](bom.csv) for purchasing. The schematic is a single indexed sheet. Read sections 8–12 for power.

## First prototype decision

Use the A3 package for two assembled engineering samples for simulator and electronic-load tests. Battery approval, measured peak current and thermal results come after assembly. No live pack is needed for this build.

Follow the [JLCPCB DFM checklist](JLCPCB.md). Before paying, obtain the following from the assembler.

1. Confirm the six-layer build, capped via-in-pad process, solder mask and stencil. U3 reaches the [published 0.15 mm spacing](https://jlcpcb.com/capabilities/pcb-capabilities). Review the 0.225 mm sections of U5 and 0.24 mm U7 lands (plus merged copper) against the general 0.25 mm pad guidance. Keep the TI land patterns unless a reviewed alternative is agreed.
2. Have the assembler add [temporary process rails](https://jlcpcb.com/help/article/common-pcba-after-sales-issues-and-faq) for Standard assembly. Keep the finished outline at 65 × 55 mm and the ESP antenna overhang and USB edge clear. Confirm the USB shell stakes and slots.
3. Confirm stock and price for all 105 SMT placements (39 BOM lines), review rotations and polarity in the assembly preview, and check inspection coverage for hidden joints. No unreviewed substitutions. J1 and J2 are optional after bring-up. Hardwire J4 and J6 using the [fixture BOM](bench-bom.csv).

For the bench, have a floating current-limited PSU with independent shutdown for USB-disconnected checks, an isolated source/sink simulator for charging, a variable NTC substitute and an electronic load. Record actual rail excursions, cutoff/recovery behavior and temperatures. Before a live cell test obtain the exact cell datasheet, charge temperature range, discharge pulse limits, lead protection and isolated NTC wiring. Resolve any incompatible limits before charging.

## Reference interface contract

The board files show the reference connector bodies. For this bench build, omit J4 and J6 and wire to the plated holes.

- 65 × 55 × 1.6 mm, four M2 mounts. U1 ESP32-S3-WROOM-1-N16R8, U2 `PCA9685PW,118` and six direct PWM outputs, centered U3 LSM6DS3TR-C. J5 (4p JST-SH) carries GND, 3V3, SCL and SDA in pin order. J7 (6p JST-SH) carries GND, 3V3, TOF_SCL, TOF_SDA, TOF_INT and TOF_LPN (`GPIO18/17/15/16`) with 4.7 kΩ pull-ups (`R51/R52`) for [FACE J1](../ecad-face/README.md) with the VL53L8CX and OLED. [Rev C bench qualification](../../manufacturing/README.md) applies. Check the mating cables.
- J1 left and J2 right follow robot coordinates. Pin 1 is ground. Each triplet goes from the outside edge toward the center in GND, 5 V, signal order. From the front edge, rows 1–9 are front, middle and rear legs, each coxa, femur, tibia. Rows 10–11 are yaw and pitch. Keep PWM_OE high until initialized. The servo supply can be live with outputs disabled (`D1` SMAJ6.0A clamps 5 V_SERVO).
- J4 pin 1 P− (GND), pin 2 P+ (`VBAT_IN`, fused via `F1` S1206-FA-8.0A 8 A / 6.7 mΩ to `VBAT`). Accept only a protected 4.20 V maximum single cell. J6 pins 1–2 accept a dry maintained contact (`SW`), closed for RUN. Pins 3–4 take a cell-bonded 10 kΩ 103AT-2 NTC and ground. Mechanically key the harness before field use.
- `SW` drives active-low `~CE` directly on U4 (`BQ24074RGTR` power-path charger, removing `Q1`): closing RUN pulls `SW` high to disable charging while powering U7 (`TPS22990`). U8 supervises `VBAT` at 3.08 V nominal with 200 ms nominal release delay and gates U5 via PG. Recovery after sag can restart the system automatically. U8 is neither a latch nor pack protection. `U9` (`TPS2553DBVR` reverse-blocking current-limited load switch, `R55=33 kΩ` -> ~730 mA typ limit, `EN=VBUS` with `R56=100 kΩ` pulldown) feeds `HOLD` from `U4.OUT` (`CHG_OUT`) with soft-start and true reverse-current blocking (`< 1 µA`) so USB hot-plug avoids `230 µF` inrush and total USB draw stays within `U4`'s `ILIM` budget while keeping 3.3 V logic (`U6` `AP63200WU-7` 3.8–32 V sync buck + `L3` 4.7 µH) alive on USB when RUN is open. `D4` (`USBLC6-2SC6`) protects `USB_P`/`USB_N`/`VBUS` right behind `J3`.
- With RUN open, J3 supplies U4 (`BQ24074RGTR`) from 5 V USB (`R37=2 kΩ` -> 805 mA typical `ILIM` per TI `K_ILIM=1610 A·Ω`, `R36=2 kΩ` -> 445 mA fast charge, `R38=68 kΩ` -> `9.07 h` safety timer). At 445 mA, 2000 mAh takes at least 4.49 h ideally before taper and losses. Check termination, timer and actual USB current. USB alone is not a servo supply.

## Protection and rear debug access

J4.1 connects directly to the system GND planes. J4.2 connects through `F1` (8 A fast fuse) to `VBAT`. A3 still relies on the factory protection inside the 103450 pack for overvoltage/overdischarge/short cutoff (no onboard cell disconnect IC). Never use a bare cell. The 5 A software ceiling is a bench assumption. It cannot interrupt a fault. Use an independently limited simulator and keep USB disconnected with a source-only PSU.

[Rear probe coordinates](testpoints.csv) are viewed from below, USB up, origin upper left, X right and Y down. The local quote contains a matching probe.svg. All 20 lands are 1 mm diameter with a solder mask opening and no paste. Probe with the guard removed and cell disconnected. Do not inject supply power.

- TP1–3 are GND, ESP RX and ESP TX on 2.54 mm centers. Use an isolated 3.3 V UART, cross TX/RX and leave adapter power disconnected. TP4 is EN. Hold TP5 IO0 low during reset for the bootloader.
- TP6–12 cover GND, USB VBUS, charger TS, VBAT relative to system ground, RUN, switched battery and boost enable. The USB pad carries VBUS only.
- TP13–17 are servo 5 V, GND, hold-up, 3.3 V and GND. TP18–20 are SCL, SDA and active-low PWM enable. Use high impedance probes and short local returns.

## Layout and build notes

From top down, use component routing, GND, power, power, GND, bottom routing. Both ground planes are unsplit. The center layers distribute power. Keep the antenna overhang clear of metal, wiring and batteries. Obtain the fabricator's dielectric build and check USB differential impedance and skew before approving tooling.

The filled-board audit samples trace centerlines every 0.05 mm or less, excluding each net's own via and terminal clearances. It checks one connected fill per reference layer and nearby grounded holes at signal transitions. This measures geometry only. It cannot certify EMI, plane current density, loop inductance or impedance.

- Request six-layer Standard assembly, 105 top SMT placements across 39 BOM lines and four vacant connector sites (`J1, J2, J4, J6`). Use filled, planarized and copper-capped vias in SMT lands. Obtain review of switch vias, U4/U5/U7 exposed/composite pads, paste apertures, solder mask webs, J3 shield stakes and shell slots. The sole custom clearance is 0.15 mm between U3 pads, pending fabricator acceptance. General clearance is 0.20 mm.
- J1/J2 need six 11-position rows. Two 40-way 2.54 mm breakaway strips cover the count. Qualify contact length, plating and current. J4 has 1.90 mm finished holes. Leave XT30UPB-M C428721 out of the bench build. Check connector reach, polarity, tail clearance and insulation against a physical sample. Some STEP models represent envelopes.
- C22 and C25 use the [Panasonic D3L land pattern](https://industrial.panasonic.com/cdbs/www-data/pdf/ABE0000/ast-ind-176393.pdf#page=60) for 10TPE220ML. Body 7.3 × 4.3 × 2.8 mm, lands 2.4 × 2.9 mm with a 3.7 mm gap. The stripe marks positive pin 1. Verify capped vias under the terminals.
- CPL uses the lower-left Gerber and drill origin in mm with Y up, top view, KiCad rotations. Check assembly preview against pin 1, diode stripe (`D1, D2`) and polymer polarity (`C22, C25` 220 µF). Confirm every supplier code, especially `U2` (C2678753), `U4` (C54313), `U6` (C2071868), `U7` (C2653782), `U9` (C55266), `D4` (C7519) and `L2` (C149578), before accepting a quote. The [JLCPCB availability snapshot](availability.csv) covers all 39 SMT lines (105 placements) before attrition. Prefer in-stock JLCPCB parts when revising the design. Recheck exact codes and quantities at [quotation](JLCPCB.md). No stock is reserved.

## Copper and thermal review

The board uses local U6 input, output and ground copper, rear ground beneath U4/U5/U6, and wider copper on the switched input and LX. The inductor feed already shared a top pour and an inner supply plane. The switch node still uses a short 1.48 mm wide bottom connection in parallel with the top trace. Check ringing and radiated noise on the simulator. Confirm capped vias, paste, orientation and X-ray inspection. Verify copper weights with the fabricator before changing the current budget.

The steady-state sensitivity study uses datasheet reference boards rather than a solved 3D thermal model. At 40 °C local ambient, 1.6 A output and 90% efficiency, assigning all conversion losses to U5 gives 70 °C with TI's 33.6 °C/W evaluation-board value and 103 °C with 71.4 °C/W standard-board value. At 85% efficiency those estimates become 87 and 141 °C. These are sensitivity cases, not guaranteed bounds. With `AP63200WU-7` synchronous buck (~89% assumed efficiency, `RθJA ≈ 160 °C/W`, 35 V abs max), `U6` stays cool across 0.10–0.50 A logic screens; `U4` (`BQ24074RGTR`, `RθJA ≈ 44.5 °C/W`) runs ~84.6 °C at 445 mA charge from 5.25 V to 3.0 V. Measure the installed board and do not infer junction temperature directly from an IR surface reading.

## Battery and charge limits

The [protected 103450 candidate](https://www.aliexpress.com/item/1005008820542535.html) is specified for fit studies as 50 × 34 × 10 mm, 3.7 V, 2000 mAh. Verify dimensions, swelling allowance, mass, PH2 lead polarity and current rating, PCM limits, actual capacity and permitted charge conditions with the supplier and sample. The PH2 lead is unqualified at the modeled peak current. No pack is included in A3. Retain the captive simulator leads and existing charger configuration for these samples.

The [BQ24074RGTR](https://www.ti.com/lit/ds/symlink/bq24074.pdf) power-path charger uses a 10 kΩ 103AT-2 NTC on `J6.3–J6.4` and external `~CE` interlock (`SW`). Confirm both hot and cold cutoff thresholds with sensor tolerance, short/open, intermittent J6 contact, switch bounce and USB insertion before connecting a cell, and require an independent fail-off temperature interlock on the charger supply before live charging.

## Bench sequence and acceptance

1. Inspect assembly and continuity, especially U4/U5/U7 land patterns, J4 polarity and all J6 pins. Check supply resistance. Disconnect actuators and use a current-limited battery simulator with independent shutdown and sink capability for charging.
2. With USB absent, scope J4, C13, U7 PG, C22 and C25 during turn-on and brownout. Check [TPS22990](https://www.ti.com/lit/ds/symlink/tps22990.pdf) slew, initial output capacitor charging, [TLV803E](https://www.ti.com/lit/ds/symlink/tlv803e.pdf) recovery and restart chatter. Reject uncontrolled servo pulses or repeated restarts.
3. Sweep the simulator across the intended cell range. Add an electronic load in steps. Measure connector drop, boost ripple, transient overshoot, loop margin, EMI and temperatures. Verify minimum voltage at both header ends under load and braking. Stop on any component limit or ESP reset. U5 cannot be assumed to absorb regenerated energy.
4. Test USB charging separately on the simulator. Confirm inhibit in RUN, off-state current, 4.2 V regulation, termination, timer and thermal behavior against the cell specification. Check backfeed in both power sequences.
5. Start with one unloaded servo. Measure actual idle, start, reversal and stall current before adding a leg. Admit one active servo at a time until measurements justify increasing the limit. A schedule cannot prevent coincident mechanical stalls.

[Power screen](../../track-b-sim/power_1s.py) assumes 90% conversion, 0.50 A logic peak, 50 mA idle and 600 mA starting per servo. At 3.7 V open circuit and 50 mΩ total path, three starts require 5.24 A and six require 8.27 A at the battery. Nine exceed the U7 current screen. Measure the path including the PCM. The 5 A rail is a test target only.

For admission use the buffered section of power.txt. With 25% added to the total estimate, 85% efficiency, 5.19 V high rail, 3.7 V open circuit and 80 mΩ path, one start requires 2.688 A output and 4.97 A input, leaving only 3.302 V loaded. Two starts predict 3.182 V and 6.48 A. Treat the single-start case as marginal. The host function a1_grant_starts uses a 3.30 V post-step floor and a provisional 5 A input ceiling. It requires a conservative post-step voltage estimate and validated output budget. Use zero budget while unknown. The 600 mA assumption is unmeasured. Use the actual loaded peak and idle values before increasing concurrency.

Review corrections: R41 is the upper feedback resistor. Its open circuit can command excessive voltage. An open lower R42 tends to reduce the command. `D1` (`SMAJ6.0A`, 10.3 V clamp) limits 5 V servo transients safely within `U6`'s 35 V abs max (`AP63200WU-7`) and the 10 V rated `C22/C25` polymers and 10–16 V MLCCs (U5's internal 19 V OVP alone cannot protect 10 V caps). U4's 9.07-hour safety timer can slow during USB current limiting (`805 mA` typ `ILIM`). Measure elapsed termination time and recovery with a simulator.

The [TPS61288](https://www.ti.com/lit/ds/symlink/tps61288.pdf) divider gives 4.992 V nominal and 4.807–5.182 V across PWM reference and resistor tolerances before ripple. Verify servo limits. The model uses 440 kHz and 0.8 µH for ripple. The 12 A switch threshold is a screening reference from different test conditions. Check effective capacitance (`220 µF` 10 V `C22/C25` polymer upgrades + MLCCs), saturation, compensation and switching waveforms on hardware. `D2` (`SS54`) connects the extra `C25` reservoir during conduction, while `U9` (`TPS2553DBVR`) feeds `HOLD` from `U4.OUT` (`CHG_OUT`) with TRCB + soft-start and `U6` (`AP63200WU-7` 3.8–32 V synchronous buck with `L3` `4.7 µH` and `C30` `100 nF` bootstrap) regulates `3.273 V`. Measure sustained logic consumption and switching waveforms across both rails.

## Reproduce

Run from this directory with KiCad 10 CLI and the repository review environment on PATH. Set KICAD_PYTHON to a Python interpreter with pcbnew outside the default Mac installation.

```sh
python3 verify.py
python3 ../../track-b-sim/power_1s.py
python3 jlc_stock.py
python3 quote.py
```

The first command qualifies the review tools, checks native rules, compares KiCad Monkey output to the project tables and audits actual PCB pads and filled planes. The pin table still needs independent sign-off. The last command writes three files in [manufacturing/JLCPCB-A3](../../manufacturing/JLCPCB-A3). Upload Gerber.zip for fabrication, then BOM.csv and CPL.csv for Standard PCBA. Reports and the hand-fit list stay in the local A3-review directory under .artifacts/ecad. The placement preview and DFM exceptions require review before ordering.
