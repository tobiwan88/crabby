# Crabby Faceboard · Rev A (schematic stage)

Small rigid board behind the front canopy that carries the **Winstar WEO012864D** bare OLED glass with every SSD1306 drive passive, plus an **ST VL53L8CX** 8×8 time-of-flight sensor. One **JST-SH 6-pin** cable goes to the [Crabby mainboard](../ecad-1s/README.md). No external OLED carrier is needed. `ecad-1s/` and `manufacturing/JLCPCB-A2/` are untouched.

Status: schematic, symbols, footprints, BOM, pinout and stock check are done and `kicad-cli sch erc` reports **0 errors, 0 warnings** ([erc.rpt](erc.rpt)). **No PCB layout yet.** Mechanical numbers below are an envelope proposal from `config/crabby.json`, not a verified fit.

| File | Content |
|---|---|
| [crabby-face.kicad_sch](crabby-face.kicad_sch), [.kicad_pro](crabby-face.kicad_pro) | Schematic (A3, one sheet) |
| [CRABBYFACE.kicad_sym](CRABBYFACE.kicad_sym), [CRABBYFACE.pretty](CRABBYFACE.pretty) | Project libraries. VL53L8CX LGA16 and the 30 × 0.7 mm FPC pad row are custom, the rest are copied KiCad stock footprints |
| [bom.csv](bom.csv), [pinout.csv](pinout.csv), [netlist.csv](netlist.csv) | Generated from the KiCad netlist, so they match the schematic |
| [availability.csv](availability.csv) | JLCPCB stock snapshot, 2026-12-13 |
| `build_face.py`, `export_tables.py`, `jlc_stock.py` | `python3 build_face.py && python3 export_tables.py && python3 jlc_stock.py` regenerates everything |

## Findings that change the brief

1. **The OLED FPC is 0.7 mm pitch, not 0.5 mm.** Winstar spec WEO012864DWPP3N00006 (version H) draws `P0.7*(30-1)=20.3`, 0.4 mm fingers, 22 mm wide tail, 12 mm tail below the glass (31.26 mm overall), 0.1 mm thick. No 0.7 mm 30-pin FPC connector is stocked at JLCPCB (JLCPCB's own parts library lists the module only as a `P=0.7mm` placeholder with zero stock), and 0.5 mm connectors do not fit. The Faceboard therefore uses a **30-finger pad row** (`WEO012864D_FPC_30P_0.7mm`, 0.45 × 2.0 mm pads, ENIG recommended) for hot-bar or hand soldering of the glass FPC. The OLED is a manual step and is not a JLCPCB SMT part. A 0.7 mm ZIF would also fit the same pad pitch if you source one outside JLCPCB.
2. **The VL53L8CX is not a 3.3 V logic part.** AVDD 3.3 V, CORE_1V8 1.8 V, IOVDD 1.2 or 1.8 V, absolute maximum 1.98 V (ST DS14161 Rev 12). The Faceboard therefore has a **1.8 V LDO and a 4-channel level translator** between the sensor and the 3.3 V connector. Its I²C address is 0x29.
3. **VBAT of the OLED is specified 3.3 to 4.2 V** and the cable only brings 3V3. VBAT and VDD both sit on 3V3. If the mainboard 3V3 dips below 3.3 V the on-glass charge pump may not reach 7.5 V. Check 3V3 at the connector under load. If it is marginal, add a VBAT conductor (a 7th cable pin) later.
4. **The CAD assumes the panel is centred.** The active area is 1.76 mm *above* the glass centre (2.441 mm from the top edge on a 19.26 mm glass). In the 24 × 13 window, which leaves only ±1.07 mm around the 10.858 mm active area, that offset clips the picture. See mechanical open items.

## Block diagram

```
Mainboard J5' ── JST-SH 6P ── J1 ┬─ 3V3 ─┬─ OLED U4: VBAT, VDD (+ C1…C6 charge pump caps, R10 IREF, R11/C16 reset)
                                 │       ├─ FB1 → AVDD ──────────────────────────┐
                                 │       ├─ U2 AP2112K-1.8 ── 1V8 ─┬─ CORE_1V8 ───┤
                                 │       └─ U3 Vref_B               ├─ IOVDD       ├─ U1 VL53L8CX
                                 ├─ SDA/SCL ── OLED D0/D1/D2 (3.3 V), U3 B1/B2 ◄► A1/A2 ── 1.8 V I²C ─┤
                                 ├─ TOF_INT ◄── U3 B3 ◄ A3 ◄── GPIO1 (open drain)                    │
                                 └─ TOF_LPN ──► U3 B4 ► A4 ──► LPn                                   ┘
```

## Connector J1 (SM06B-SRSS-TB, JST SH 1.0 mm, LCSC C160405)

Straight 1:1 cable, same orientation at both ends. Pins 1 to 4 keep the order of the existing mainboard J5 (GND, 3V3, SCL, SDA), so J5 only grows from 4 to 6 pins and the first four conductors keep their meaning. All logic is 3.3 V.

| Pin | Net | Direction (seen from Faceboard) | Notes |
|---|---|---|---|
| 1 | GND | | |
| 2 | 3V3 | in | 3V3_LOGIC from the mainboard. Draw about 110 mA typical, 165 mA max, 185 mA peak (see Power) |
| 3 | SCL | in | 3.3 V, OLED + translator. Mainboard R30 4k7 is the only pull-up |
| 4 | SDA | bidirectional | 3.3 V, mainboard R29 4k7 |
| 5 | TOF_INT | out | Active low, translated GPIO1 of the sensor, 10k pull-up to 3V3 on the Faceboard |
| 6 | TOF_LPN | in | Low disables the sensor I²C and puts it in low power. Defaults high (enabled), 10k pull-up |
| MP | GND | | Shield tabs |

**Mainboard follow-up (not done here, `ecad-1s/` is frozen):** replace J5 SM04B-SRSS-TB with SM06B-SRSS-TB (C160405, same footprint family) and wire TOF_INT and TOF_LPN to two currently unused GPIOs. U1 pins 7 and 8 (IO7, IO15) are NC today and are not strap pins: IO7 for TOF_INT (input, falling-edge interrupt) and IO15 for TOF_LPN (output). Address map after that: ToF 0x29, OLED 0x3C, PCA9685 0x40, IMU 0x6A, no conflicts.

## Circuit summary

* **OLED (U4).** Built-in DC/DC per Winstar fig. 3.1: C1/C2 flying caps 2.2 µF (C10, C11), VBAT 1 µF (C12), VDD 1 µF (C13), VCOMH 1 µF (C14), VCC 1 µF 50 V (C15), IREF 150 kΩ 1 % (R10, 30 µA, the Winstar value for 7.5 V), RES# 10 kΩ / 1 µF power-on reset (R11, C16). I²C mode: BS0 = 0, BS1 = 1, BS2 = 0, D0 = SCL, D1 and D2 tied to SDA, D/C# = SA0 = 0 (address 0x3C), CS#, R/W#, E/RD# low, D3 to D7 low. Pins 1 and 30 are mechanical support pins and are grounded as Winstar requires. Init code is in the Winstar spec (0x8D, 0x14 enables the charge pump, contrast 0x2F). The reset is only an RC. Firmware must not rely on a GPIO reset, and a brown-out shorter than about 30 ms may not reset the panel.
* **ToF (U1).** I²C mode per ST fig. 5: AVDD 4.7 µF (10 µF used) plus 100 nF, CORE_1V8 100 nF, IOVDD 100 nF, 2.2 kΩ pull-ups on SDA and SCL, 47 kΩ pull-ups on INT, SYNC and LPn, 47 kΩ pull-downs on SPI_I2C_N and NCS, RSVD1 to RSVD3, ground and thermal pad to GND, MISO open. SYNC (GPIO2) is left unconnected on the connector.
* **AVDD filter.** FB1 (600 Ω at 100 MHz, 200 mA, 0.45 Ω) with C4/C5 keeps OLED charge-pump ripple out of AVDD and VCSEL pulses out of 3V3. Drop at 60 mA is about 27 mV, so AVDD stays above its 3.13 V minimum if 3V3 ≥ 3.2 V.
* **1.8 V (U2, AP2112K-1.8).** Feeds CORE_1V8, IOVDD and the translator low side. The 1.8 V rail must rise at ≥ 0.012 V/µs (ST Table 5) so check it on a scope at bring-up (TP2).
* **Level translator (U3, LSF0204).** Pass-gate type, EN tied to Vref_A (always on), Vref_A = 1.8 V, Vref_B = 3.3 V (needs Vref_B ≥ Vref_A + 0.8 V). SDA, SCL and INT are open drain. LPn is driven push-pull by the host, which TI allows because the channel is unidirectional. A BSS138 shifter was rejected because at 1.8 V its gate drive is marginal. Keep the I²C clock at 400 kHz or below with the 2.2 kΩ pull-ups.
* **Test points.** TP1 3V3, TP2 1V8, TP3 GND, TP4 SDA_1V8, TP5 SCL_1V8 (1.0 mm bare pads, not in the BOM).

## Parts and JLCPCB stock (2026-12-13)

Every SMT part is in stock and listed for JLCPCB assembly. Details in [availability.csv](availability.csv).

| Ref | Part | LCSC | JLC stock | Class | PCBA service |
|---|---|---|---:|---|---|
| U1 | ST VL53L8CXV0GC/1, LGA-16 | C7386355 | 3 374 | Extended | **Standard only, X-ray listed as required** |
| U2 | AP2112K-1.8TRG1 | C176944 | 30 753 | Extended | Economic and Standard |
| U3 | TI LSF0204PWR, TSSOP-14 | C202288 | 16 297 | Extended | Economic and Standard |
| J1 | JST SM06B-SRSS-TB(LF)(SN) | C160405 | 58 831 | Extended | Economic and Standard |
| FB1 | GZ1608D601TF | C1002 | 939 965 | Basic | Economic and Standard |
| R1 R2 R3…R11 | 0603 1 %: 2.2k C4190, 47k C25819, 10k C25804, 150k C22807 | | > 1 M each | Basic | Economic and Standard |
| C1…C16 | 0603: 10 µF C19702, 1 µF 50 V C15849, 2.2 µF 16 V C23630, 100 nF C14663 | | > 3 M each | Basic | Economic and Standard |
| U4 | Winstar WEO012864DWPP3N00006 | not stocked | n/a | Customer supplied | Manual hot-bar or hand solder |

Four Extended parts. Bill of materials cost at quantity 1 is roughly US$10 for SMT parts, dominated by U1 at US$8.29. The board needs two-sided assembly: U1, C4 to C7 and FB1 on the front (sensor side), everything else on the back (J1 is 3 mm tall and cannot sit between the board and the front wall). Because the sensor listing is Standard-only, order Standard PCBA, two-sided. Check stock again with `jlc_stock.py` at quotation, including attrition, and keep the usual rule that a catalog listing does not approve a land pattern. The VL53L8CX pads follow ST DS14161 fig. 33 (14 pads 0.5 × 0.515 at 0.75 pitch, B1/B7 0.535 × 0.515, thermal pad 2.316 × 1.2). Confirm paste stencil, X-ray coverage and pin 1 orientation against the JLCPCB DFM before ordering.

## Mechanical envelope (proposal, from `config/crabby.json` and `track-a-cad/assembly.py`)

CAD facts used: canopy 96 × 76, Z 53 to 86, flat front wall at y = −38 (outer) and −36.8 (inner, 1.2 wall). Bezel 38 × 3 × 22 at y −41 to −38, Z 53 to 75, centre Z 64, pocket 27.3 × 19.86 for the 26.7 × 19.26 × 1.26 glass, canopy Display window 24 × 13 at Z 57.5 to 70.5. Mainboard front edge at y = −30, top at Z 55.6.

| Item | Proposal |
|---|---|
| Outline | **36.0 (X) × 28.0 (Z) × 1.0 mm** FR-4, 2-layer to start, narrower than the 38 mm bezel and the 44 mm flat inner wall |
| Position | x −18 to +18, Z 56 to 84, standing vertical just behind the front wall |
| Front face | y ≈ −34.75: the 1.75 mm VL53L8CX top then sits 0.3 mm from the inner wall |
| Back face | y ≈ −33.75, back parts ≤ 3.0 mm tall (J1 is the tallest), leaving about 0.75 mm to the mainboard edge |
| ToF window | Centre x = 0, Z 80.5, in the 11 mm of flat canopy wall *above* the bezel (Z 75 to 86). Sensor long axis along X (6.4 mm). Needs a new rectangular opening in the canopy that clears ST's 57.6° exclusion zone from the 1.5 mm window depth, chamfered on the inside. Take dimensions from the ST DS14161 outline drawing |
| FPC pad row | Centre x = 0, 20.7 mm wide, nominal Z ≈ 59.3 (about 3.3 mm above the board's bottom edge), pads on the *front* face with pin 1 at −X (the tail folds back around the glass bottom so the fingers face the board) |
| FPC keep-out | 22 × 8 mm below the pad row stays free of parts because the tail lies on the board |
| J1 | Back face, mouth toward ±X, cable runs along the canopy wall to the mainboard |
| Mounting | Two Ø1.7 holes near the top corners, decided in layout. No PCB file yet |

**Open items for CAD and layout (not verified):**

1. The bezel pocket leaves only 0.3 mm below the glass, which is not enough for the FPC fold (about 2 mm). Pocket bottom or bezel needs relief and a slot for the 22 mm tail. The 24 × 13 canopy window can pass the tail but the glass bottom edge sits below the window bottom (3.1 mm), so the tail wraps around the glass bottom edge and enters the window from below.
2. Tail length budget (12 mm minus a fold of about 3.5 mm) leaves only about 8 mm to the finger tip, so the pad Z in the table is nominal. Confirm with a physical panel before routing.
3. Shift the panel 1.76 mm down (or re-centre bezel and window) so the active area is centred, and recheck the bezel bottom wall.
4. Confirm which side of the FPC carries the fingers. The Winstar drawing labels "Contact Side" on both views. If the sample is the other way round, flip the pad row to the back layer.
5. The 0.3 mm gap to the inner wall assumes the sensor sits directly behind the window with a printed baffle. Confirm optical crosstalk and cover (no glass is modelled).

## Power budget

| Rail | Typical | Maximum |
|---|---:|---:|
| ToF AVDD 3.3 V (ranging) | 43 mA | 50 mA (+10 mA peak) |
| ToF CORE_1V8 via LDO (from 3V3) | 50 mA | 80 mA (+10 mA peak) |
| OLED VBAT charge pump (50 % pixels) | 15 mA | 25 mA |
| **From mainboard 3V3** | **about 108 mA** | **about 165 mA (185 mA peak)** |

That is within the mainboard AP2112K (600 mA) and the 1 A SH contact rating, but it is added load on 3V3_LOGIC: recheck the rail budget in the mainboard README.

## ERC

`kicad-cli sch erc --severity-all` on `crabby-face.kicad_sch`: **0 errors, 0 warnings**. Mutation check (renamed one 1V8 label and removed the GND power flag) produced 2 errors and 2 warnings, so the check is live. Unconnected pins left on purpose: U1 MISO, U2 NC, U3 NC × 2, U4 pin 7 (pin type `no_connect`). Symbol pins were cross-checked against footprint pads for every part (0 missing). ERC does not verify electrical suitability. The items under "Findings" and "Open items" remain the review list.
