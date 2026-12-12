# Crabby A1 · ESP32-S3 · 1S

**[Simulator prototype order and wiring instructions](BUILD.md). Keep real cells disconnected.** 1S only, 3.7 V nominal and 4.20 V charge target. Higher voltages can damage A1. The mechanical assembly and firmware still need A1 integration.

Open [crabby.kicad_pro](crabby.kicad_pro) in KiCad 10 with both local library tables and the custom rule file present. Use [pinout.csv](pinout.csv) for probing, [netlist.csv](netlist.csv) for connectivity and [bom.csv](bom.csv) for purchasing. The schematic is a single indexed sheet. Read sections 8–12 for power.

## First prototype decision

Use the A1-BENCH package for two assembled engineering samples for simulator and electronic-load tests. Battery approval, measured peak current and thermal results come after assembly. No live pack is needed for this build.

Before paying, obtain the following from the assembler.

1. Confirm the six-layer build, capped via-in-pad process, solder mask and stencil. U3 reaches the [published 0.15 mm spacing](https://jlcpcb.com/capabilities/pcb-capabilities). Review the 0.20 mm wide U4 lands, 0.225 mm sections of U5 and 0.24 mm U7 lands against the general 0.25 mm pad guidance. Evaluate the merged copper for composite pads. Keep the TI land patterns unless a reviewed alternative is agreed.
2. Have the assembler add [temporary process rails](https://jlcpcb.com/help/article/common-pcba-after-sales-issues-and-faq) for Standard assembly. Keep the finished outline at 65 × 55 mm and the ESP antenna overhang and USB edge clear. Confirm the USB shell stakes and slots.
3. Confirm stock and price for all 98 placements, review rotations and polarity in the assembly preview, and check inspection coverage for hidden joints. No unreviewed substitutions. J1 and J2 are optional after bring-up. Hardwire J4 and J6 using the [fixture BOM](bench-bom.csv).

For the bench, have a floating current-limited PSU with independent shutdown for USB-disconnected checks, an isolated source/sink simulator for charging, a variable NTC substitute and an electronic load. Record actual rail excursions, cutoff/recovery behavior and temperatures. Before a live cell test obtain the exact cell datasheet, charge temperature range, discharge pulse limits, lead protection and isolated NTC wiring. Resolve any incompatible limits before charging.

## Reference interface contract

The board files show the reference connector bodies. For this bench build, omit J4 and J6 and wire to the plated holes.

- 65 × 55 × 1.6 mm, four M2 mounts. U1 ESP32-S3-WROOM-1-N16R8, U2 PCA9685 and six direct PWM outputs, centered U3 LSM6DS3TR-C. J5 carries GND, 3V3, SCL and SDA in pin order. Check the mating cable.
- J1 left and J2 right follow robot coordinates. Pin 1 is ground. Each triplet goes from the outside edge toward the center in GND, 5 V, signal order. From the front edge, rows 1–9 are front, middle and rear legs, each coxa, femur, tibia. Rows 10–11 are yaw and pitch. Keep PWM_OE high until initialized. The servo supply can be live with outputs disabled.
- J4 pin 1 P− (CELL_NEG), pin 2 P+ (VBAT). Accept only a protected 4.20 V maximum single cell. J6 pins 1–2 accept a dry maintained contact, closed for RUN. Pins 3–4 take a cell-bonded 10 kΩ 103AT-2 NTC and ground. Mechanically key the harness before field use.
- RUN pulls U4 TS low through Q1 to inhibit charging. U8 supervises the cell at 3.08 V nominal with 200 ms nominal release delay. U7 switches battery power and gates U5 via PG. Recovery after sag can restart the system automatically. U8 is neither a latch nor pack protection.
- With RUN open, J3 supplies U4 from 5 V USB. Floating ISET2 selects the 100 mA input limit. R36 sets approximately 106 mA before limiting. At 92 mA, 750 mAh takes at least 8.15 h before taper and losses. Check termination, timer and actual USB current. USB alone is not a servo supply.

## Protection and rear debug access

J4.1 is isolated from system GND by R53 and Q2. The [BQ29700](https://www.ti.com/lit/ds/symlink/bq2970.pdf) controls one [WNMD2188](https://datasheet.lcsc.com/datasheet/pdf/ca6aa2c749d3b58e37ea12ef3668b924.pdf) common-drain pair. Both charging and load current traverse this switch. R51/C28 filter cell voltage. R52 senses the system side. U9 monitors J4.1 relative to system ground, including copper losses between the sense points. U9 trips nominally at 4.275 V overvoltage, 2.8 V undervoltage, ±100 mV current sense and 0.5 V short detection. These are backup thresholds. Normal charging remains 4.20 V. The optional gate bleeders are omitted. TI section 8.4.1 warns that first insertion can leave discharge disabled. Test recovery with RUN open and charger connected on the simulator. Do not bridge the protection switch. Verify turn-off at both Q2 gates and verify recovery from a disconnected state.

Use an isolated simulator. **Never bridge J4.1 to system ground** with an oscilloscope, USB return, thermistor, programmer or grounded supply. Use a floating two-wire NTC with no electrical connection to cell negative. All rear G pads are system GND. An external short upstream of J4 bypasses the board cutoff. Require pack-side lead protection, insulated wiring, correct polarity and a documented charge window. Do not rely on reverse-polarity tolerance.

U9 senses the drop across [R53](https://www.susumu.co.jp/common/pdf/n_catalog_partition19_en.pdf), Q2 and copper. R53 adds 5 mΩ ±1% to keep the low-resistance switch from raising the trip current excessively. At 25 °C and 2.5 V gate drive, screen with Q2 at 6.10 mΩ maximum, R53 at 5.05 mΩ and copper estimated at 5.5 mΩ. At 5 A this gives 83.25 mV, 153 mW in Q2 and 126 mW in R53. U9 discharge detection spans 85–115 mV with 16–24 ms delay. The 1.75 mV headroom at the low threshold can disappear with heating. Lower switch resistance can also let a fault exceed U7 ratings well before cutoff. Short detection can take 375 µs. Use an independent energy limit. Measure J4.1 to system GND differentially, log both gate voltages relative to their own sources, and verify resistance, cutoff and recovery across temperature before increasing load. No precision current limit or live-cell release is implied.

[Rear probe coordinates](testpoints.csv) are viewed from below, USB up, origin upper left, X right and Y down. The local quote contains a matching probe.svg. All 20 lands are 1 mm diameter with a solder mask opening and no paste. Probe with the guard removed and cell disconnected. Do not inject supply power.

- TP1–3 are GND, ESP RX and ESP TX on 2.54 mm centers. Use an isolated 3.3 V UART, cross TX/RX and leave adapter power disconnected. TP4 is EN. Hold TP5 IO0 low during reset for the bootloader.
- TP6–12 cover GND, USB VBUS, charger TS, VBAT relative to system ground, RUN, switched battery and boost enable. The USB pad carries VBUS only.
- TP13–17 are servo 5 V, GND, hold-up, 3.3 V and GND. TP18–20 are SCL, SDA and active-low PWM enable. Use high impedance probes and short local returns.

## Layout and build notes

From top down, use component routing, GND, power, power, GND, bottom routing. Both ground planes are unsplit. The center layers distribute power. Keep the antenna overhang clear of metal, wiring and batteries. Obtain the fabricator's dielectric build and check USB differential impedance and skew before approving tooling.

The filled-board audit samples trace centerlines every 0.05 mm or less, excluding each net's own via and terminal clearances. It checks one connected fill per reference layer and nearby grounded holes at signal transitions. This measures geometry only. It cannot certify EMI, plane current density, loop inductance or impedance.

- Request six-layer Standard assembly, 98 top placements and four vacant connector sites. Use filled, planarized and copper-capped vias in SMT lands. Obtain review of switch vias, exposed pads, paste apertures, solder mask webs, J3 shield stakes and shell slots. The sole custom clearance is 0.15 mm between U3 pads, pending fabricator acceptance. General clearance is 0.20 mm.
- J1/J2 need six 11-position rows. Two 40-way 2.54 mm breakaway strips cover the count. Qualify contact length, plating and current. J4 has 1.90 mm finished holes. Leave XT30UPB-M C428721 out of the bench build. Check connector reach, polarity, tail clearance and insulation against a physical sample. Some STEP models represent envelopes.
- CPL uses absolute Gerber coordinates with Y up, top view, KiCad rotations. Check assembly preview against pin 1, diode stripe and polymer polarity. Confirm every supplier code, especially U5, U7 and L2, before accepting a quote. The [JLCPCB availability snapshot](availability.csv) covers all 40 SMT lines before attrition. Prefer in-stock JLCPCB parts when revising the design. Recheck exact codes and quantities at [quotation](JLCPCB.md). No stock is reserved.

## Copper and thermal review

The revised board adds five ground vias and one LX via, local U6 input, output and ground copper, rear ground beneath U4/U5/U6, and wider copper on the protected return, switched input and LX. The inductor feed already shared a top pour and an inner supply plane. The switch node still uses a short 1.48 mm wide bottom connection in parallel with the top trace. Check ringing and radiated noise on the simulator. Q2 uses a CSP with 0.175 mm wide source lands. Confirm capped vias, paste, orientation and X-ray inspection. Verify copper weights with the fabricator before changing the current budget.

The steady-state sensitivity study uses datasheet reference boards rather than a solved 3D thermal model. At 40 °C local ambient, 1.6 A output and 90% efficiency, assigning all conversion losses to U5 gives 70 °C with TI's 33.6 °C/W evaluation-board value and 103 °C with 71.4 °C/W standard-board value. At 85% efficiency those estimates become 87 and 141 °C. These are sensitivity cases, not guaranteed bounds. The U6 SOT25 estimate at 200 mA and 5 V input is 103 °C. Measure the installed board and do not infer junction temperature directly from an IR surface reading.

## Battery and charge limits

The [MyLipo 750 mAh 25C](https://www.kjk-modellbau.de/akkus-ladetechnik-zubehoer/lipo/mylipo/16864/lipo-3-7v/750mah-25c-bec-stecker) is a size and current candidate. The CAD reserves its nominal 44 × 24 × 10 mm envelope. Check swelling, insulation and strain relief with a sample. The BEC lead and protection are unqualified. Do not use a BEC adapter for high load.

Request an insulated, protected assembly with a dedicated keyed 1S termination, rated leads, pack-mounted NTC and documented temperature limits. Require overcharge, overdischarge, short and overload protection at the cell. The [DAOKAI 18581](https://www.akkuline.de/1s-pcb-schutzelektronik-6mos-bms-12a-pcb-pcm-18581) is a candidate for pack supplier review. A 38 × 11 × 5 mm allowance above the guard clears the legacy CAD. Keep unprotected conductors confined to the pack. Confirm trip thresholds, delay, resistance, continuous current and temperature rise. The listing's 12 A name alone is insufficient.

The [BQ24040](https://www.ti.com/lit/ds/symlink/bq24040.pdf) can still charge at reduced voltage above 45 °C. Its standard hot cutoff is around 60 °C. R38 suppresses timer-disable mode on an open sensor and shifts the cold threshold. Require an independent temperature cutoff if the supplier limits are tighter. Verify both extremes with tolerance, sensor short/open, intermittent J6 contact, switch bounce and USB insertion before connecting a cell. No charging at an unverified temperature.

## Bench sequence and acceptance

1. Inspect assembly and continuity, especially U4/U5/U7 land patterns, J4 polarity and all J6 pins. Check supply resistance. Disconnect actuators and use a current-limited battery simulator with independent shutdown and sink capability for charging.
2. With USB absent, scope J4, C13, U7 PG, C22 and C25 during turn-on and brownout. Check [TPS22990](https://www.ti.com/lit/ds/symlink/tps22990.pdf) slew, initial output capacitor charging, [TLV803E](https://www.ti.com/lit/ds/symlink/tlv803e.pdf) recovery and restart chatter. Reject uncontrolled servo pulses or repeated restarts.
3. Sweep the simulator across the intended cell range. Add an electronic load in steps. Measure connector drop, boost ripple, transient overshoot, loop margin, EMI and temperatures. Verify minimum voltage at both header ends under load and braking. Stop on any component limit or ESP reset. U5 cannot be assumed to absorb regenerated energy.
4. Test USB charging separately on the simulator. Confirm inhibit in RUN, off-state current, 4.2 V regulation, termination, timer and thermal behavior against the cell specification. Check backfeed in both power sequences.
5. Start with one unloaded servo. Measure actual idle, start, reversal and stall current before adding a leg. Admit one active servo at a time until measurements justify increasing the limit. A schedule cannot prevent coincident mechanical stalls.

[Power screen](../../track-b-sim/power_1s.py) assumes 90% conversion, 0.50 A logic peak, 50 mA idle and 600 mA starting per servo. At 3.7 V open circuit and 50 mΩ total path, three starts require 5.24 A and six require 8.27 A at the battery. Nine exceed the U7 current screen. Measure the path including the PCM. The 5 A rail is a test target only.

For admission use the buffered section of power.txt. With 25% added to the total estimate, 85% efficiency, 5.19 V high rail, 3.7 V open circuit and 80 mΩ path, one start requires 2.688 A output and 4.97 A input, leaving only 3.302 V loaded. Two starts predict 3.182 V and 6.48 A. Treat the single-start case as marginal. The host function a1_grant_starts uses a 3.30 V post-step floor and a provisional 5 A input ceiling. It requires a conservative post-step voltage estimate and validated output budget. Use zero budget while unknown. The 600 mA assumption is unmeasured. Use the actual loaded peak and idle values before increasing concurrency.

Review corrections: R41 is the upper feedback resistor. Its open circuit can command excessive voltage. An open lower R42 tends to reduce the command. U5's internal 19 V overvoltage threshold cannot protect the 6.3 V capacitors. U4's 10-hour timer can slow during USB current limiting. Measure elapsed termination time and recovery with a simulator.

The [TPS61288](https://www.ti.com/lit/ds/symlink/tps61288.pdf) divider gives 4.992 V nominal and 4.807–5.182 V across PWM reference and resistor tolerances before ripple. Verify servo limits. The model uses 440 kHz and 0.8 µH for ripple. The 12 A switch threshold is a screening reference from different test conditions. Check effective capacitance, saturation, compensation and switching waveforms on hardware. D2 connects the extra C25 reservoir during conduction. At 4.6 V input, U6 dissipates 0.65 W at 500 mA. At 40 °C ambient and an assumed 184 °C/W this implies about 160 °C steady state. Treat 500 mA as a pulse only. Measure sustained consumption and reduce dissipation if needed.

## Reproduce

Run from this directory with KiCad 10 CLI and the repository review environment on PATH. Set KICAD_PYTHON to a Python interpreter with pcbnew outside the default Mac installation.

```sh
python3 verify.py
python3 ../../track-b-sim/power_1s.py
python3 quote.py
```

The first command qualifies the review tools, checks native rules, compares KiCad Monkey output to the project tables and audits actual PCB pads and filled planes. The pin table still needs independent sign-off. The last command builds .artifacts/ecad/A1-BENCH.zip for the first two simulator prototypes. It supersedes earlier A1-QUOTE files. Use the inner PCB archive, BOM and CPL only for assembly. The separate manual list is for bench wiring. No EM, thermal or battery certification follows from these checks.
