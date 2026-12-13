# Servo shortlist for Germany · 11 December 2026

**First sample choice — AFRC D1708MG, JR lead.** No confirmed drop-in equivalent. The manufacturer resolves the gear and torque discrepancies in reseller listings. The D1708 without MG is a different product. Deadband, starting and blocked current, PWM range, actual wired weight and 3.3 V input thresholds still need sample measurements.

| Source | Evidence | Purchase decision |
|---|---|---|
| [AFRC direct](https://www.hk-afrc.com/products/afrc-d1708mg-metal-gear-43g-micro-digital) | 994 JR shown, $5.90 each at 1–4, $5.50 at 10+. Digital coreless, metal, 0.80 kg·cm and 0.080 s/60° at 5 V. 4.3 g **without** 150 mm lead. | Three samples $17.70. 24 × $5.50 = $132 before shipping, tax and duty. Confirm per-piece vs page's “4PCS” text and delivery to Germany at checkout. No verified AliExpress listing. |
| [Premium-Modellbau Germany](https://www.premium-modellbau.de/emax-es9052md-digital-metall-servo-5-5g-1-3kg-0-09sec-3-8v-6v) | EMAX ES9052MD PM-5940, listed €16.90, 1–3 working days within Germany. | German backup sample. Larger, 5.5 g, requiring another mechanical revision. |
| [Zeller Modellbau](https://zeller-modellbau.com/servos/digital-servos/emax-es9052md-digital-servo-55g-89-mm-009sec-13kg-38-60v/) | Same EMAX, in stock, 2–5 working days to Germany, €13.90 or €12.90 for 4+. 19.9 × 8.8 × 23.1 mm, 1.0 kg·cm at 4.8 V. | 24 would cost €309.60 before delivery if quantity available. 22 installed = 121 g. |
| [ES9251 II](https://elektronicavoorjou.nl/en/product/emax-es9251-%E2%85%B1-mini-servo/) | Lightweight hybrid lead only. Seller access limited. Plastic gearing, reported torque roughly 0.25–0.30 kg·cm. | Exclude from leg load axes. Test arm/hip loads before any hybrid choice. |

All stock is a public page snapshot. No purchase, address entry or reservation. Confirm the JR pin order and housing pitch. AFRC identifies brown ground, red supply and orange signal.

## Interface drawing and gauge

[AFRC drawing](https://ueeshop.ly200-cdn.com/u_file/UPAX/UPAX834/2411/photo/92eff524c4.jpg) gives case 20 × 8.4 × 19.1 mm, 27.4 across ears, 24.8 overall to shaft tip, two Ø2 holes at 23.7 pitch, 14.3 mm ear datum, Ø3.8 28T output. Use the vendor horn. Shaft offset, spline profile, ear thickness, fastening screw and cable exit need measurement. Do not machine a mating spline from OD and tooth count alone.

The AFRCGauge is a tab test piece. Measure its 20.5 × 8.9 opening and Ø2.2 holes before inserting an unpowered sample. Check ear seating, head clearance, horn screw, lead bend and full rotation. The 0.50 mm ligament at each mount is for gauging only. The old 19 mm pitch-axis gap could not fit the 19.1 mm case. The revised 30 mm gap reserves space for the 24.8 mm assembly, two 1.5 mm blades and axial gaps. The CAD assumes 4.5 mm shaft offset, 0.8 mm ear stock and an Ø8.4 × 3 mm boss. Check those assumptions, horn and adapter space before releasing a leg.

## Exclusions

* [AGFRC B13DLM V2](https://www.agfrc.com/index.php?id=2516) weighs 17 g and uses 25T Ø4.94. AGFRC and AFRC are different suppliers.
* [Power HD 1711MG data sheet](https://www.robotgear.com.au/Cache/Files/Files/179_1711MG.pdf) specifies analog, 17.5 g and 24T.
* [GDW DS031MG](https://gdwservo.com/product/gdw-ds031mg/) is 11.9 × 32.3 × 25.4 mm and DC motor. Use this manufacturer entry over conflicting retail listings.

## Compact knee and arm servos

Both smaller servos now use manufacturer drawings. The build is no longer one SKU. Hips and yaw (12) stay on the AFRC D1708MG. Knees (6) and arms (4) use smaller drives, which narrowed `leg.gap` from 30 to 26.4 mm. Bare-drive mass: 12 × 4.3 + 6 × 4.4 + 4 × 3.8 = 93.2 g. Assembly estimate 336.6 g.

| Axes | Servo | Source | Envelope in CAD | Notes |
|---|---|---|---|---|
| 4 arms | [EMAX ES9251 II](https://www.hyperflight.co.uk/products.asp?code=EMAX-ES9251&name=emax-es9251-ii-submicro-servo-0-9kg-cm-0-08s-3-8g-8mm) | Manufacturer drawing (user-supplied) plus listing | Body 18.40 × 8.25 × 17.15, 20.25 overall to spline tip, ears 25.49 across, Ø1.80 holes at 21.95 pitch, ear top 11.35 above the back, ear 0.95 thick, shaft 5.90 from the nearer hole (4.13 from the body end), Ø3.87 15T spline | Digital coreless, **nylon gears**, 4.0–5.5 V. 0.66 / 0.80 / 0.92 kgf·cm at 4.0 / 4.8 / 5.5 V and 0.11 / 0.09 / 0.08 s per 60°. 3.8 g (listing does not say whether the lead is included). 180 mm lead, connector not listed. Boss Ø5.6 is scaled from the drawing, not dimensioned. Arms carry no walking load. Nylon gears are acceptable there but will not survive a hard snag. |
| 6 knees | [BlueBird BMS-101DMG](https://www.blue-bird-model.com/products_detail/65.htm) | Manufacturer drawing (user-supplied) | Body 18.6 × 7.6 × 15.7, 19.05 overall to spline tip, ears 26.6 across, 2 × Ø2 holes at 22.6 pitch, ear plane 11.95 above the back, spline tip 7.1 above the ear plane, shaft 7.7 from the ear end (3.7 from the body end) | Metal gears, digital. 4.4 ± 0.5 g wired (CAD uses 4.4 g and adds lead mass again, so it is conservative). 4.8–6.0 V. Ear thickness (1.0 mm) and boss Ø6.6 are scaled from the drawing, not dimensioned. Spline size and tooth count are not on the drawing; `spline` 3.4 and `teeth` 19 are still placeholders. |

Open items: order one sample of each. Measure bare mass, ear dimensions, shaft offset, lead and connector, and confirm 3.3 V PWM at the 5 V rail (about 4.8–5.2 V, inside both ratings). The knee calculation in the MuJoCo models gives 0.14–0.29 kgf·cm, so 0.8 kgf·cm leaves about 2.8×. Do not use 1.7 g plastic-gear servos at the knees.
