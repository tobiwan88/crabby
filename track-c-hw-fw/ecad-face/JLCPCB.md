# FACE C · JLCPCB quotation and first article

**Production HOLD.** Quote [this set](../../manufacturing/JLCPCB-FACE) together with the [A3 review](../../manufacturing/README.md). Archive the factory responses, placement view and measurements against the checksums before releasing a lot.

## Display interface

Order the [Winstar WEO012864DWPP3N00F00](https://www.digikey.com/en/products/detail/winstar-display/WEO012864DWPP3N00F00/20533249) separately. Its [outline and built-in DC/DC circuit](https://media.digikey.com/pdf/Data%20Sheets/Winstar%20Display%20PDFs/WEO012864DWPP3N00F00.pdf) define the tail and pinout. Reject the 0.7 mm solder-tail variant ending in 00006. JLC fits [Hong Cheng HC-FPC-0.5-30P-CSH20, C19273955](https://jlcpcb.com/partdetail/HongCheng-HC_FPC_0_5_30PCSH20/C19273955) as J2. The glass connects by opening and closing its slide lock. Neither cable needs soldering.

**Mating qualification is open.** Compare an actual panel lot with the [HC drawing](https://datasheet.lcsc.com/datasheet/pdf/fc6681e3f56962a1c6b4e3df83ea1f1c.pdf?productCode=C19273955) before a PCBA order.

| Feature | Winstar | HC mating drawing | Acceptance |
|---|---|---|---|
| Contacts | 30 at 0.50 mm | 30 at 0.50 mm | 14.50 mm span. Check centring and all 30 contact marks |
| End thickness | 0.30 ±0.03 mm | 0.30 ±0.03 mm | Measure the reinforced end |
| Exposed / reinforced length | Exposed length unconfirmed / 4 mm nominal | ≥3 / ≥4 mm | Measure both. The general ±0.3 mm tolerance allows 3.7 mm reinforcement unless otherwise guaranteed |
| Width | 15.50 ±0.10 mm | B − 0.10 ±0.05, B = 15.56 mm | Common interval 15.41–15.51 mm only. Require controlled dimensions or written qualification for the supplied lot |
| Fingers | nominal 0.30 mm | drawing shows 0.35 mm | Inspect contact marks and lateral play on samples |

### Mechanical recheck · 2026-12-18

Winstar drawing p. 5 and handling diagram p. 25 (PDF pages 7 and 27), HC applicable flat cable detail, 30-way row. The 14.50 ±0.03 mm contact span fits HC’s 14.50 ±0.05 mm span. Check first contact centre to edge at 0.50 ±0.05 mm separately. Do not infer exposed length from drawing scale. Check the narrower 0.30 ±0.03 mm fingers on samples.

The CAD starts at Z 54.37 mm and returns to the mouth at Z 56.26 mm. With 3.90 mm insertion the external path is 36.10 mm. Straight runs are 13.66 and 15.55 mm around a 2.19 mm centreline radius. The inside radius is 2.125 mm with the assumed 0.13 mm film. This clears the illustrated R 1.5 mm and 2 mm straight section nominally. Check the real film exit, insertion stop and assembled clearance. The model omits the reinforced tip profile.

Record panel and connector lot IDs, measured dimensions above, slide travel, retention and a photo of the installed loop. On a disconnected test fixture check all 30 contacts individually before and after fitting. Common nets on FACE can hide an open contact. Require supplier acceptance for deviations before release.

### Static tolerance simulation

Run [face_fit.py](../../track-b-sim/face_fit.py) with Python 3. Dimensions in mm. The HC front view gives B = 15.56 (+0.10/−0.05). Treat B as available guide width, subject to checking the actual slide and internal stops. The applicable cable specification is a separate limit.

- Sweeping 15.40–15.60 against 15.51–15.66 in 0.01 steps gives total clearance −0.09 to +0.26, nominal +0.06. Negative means interference. Even within HC cable limits the minimum is zero. For initial sample selection target 15.41–15.50 measured width including uncertainty. This leaves only 0.01 minimum theoretical clearance. Never force insertion.
- With all 30 ideal contact centres at 0.50 pitch, minimum finger width 0.27 and linear span error ±0.03, an outer finger loses 0.015 margin. At maximum play, sliding against a wall can put a centre 0.010 outside a finger even with a centred copper pattern. At ±0.05 additional pattern offset the worst miss is 0.060. This is a geometric warning, not an electrical failure prediction.
- Target total array misalignment ≤0.05 at the contact line after locking, including guide play and pattern offset. The model then leaves 0.070 centre-to-edge margin, falling to 0.020 at 0.10 offset and zero at 0.12. Inspect actual marks on a sacrificial sample. Unknown spring geometry, local errors, skew, slide force and contact pressure preclude a yield estimate.
- Sixteen bend cases combine 40 ±0.2 length with assumed insertion ±0.3, film exit Y ±0.3 and contact height ±0.2 about CAD. Inside radius 1.875–2.375, glass straight ≥13.02, lowest outside Z 38.06–38.84. Static geometry only. Check actual reinforcement ≥4, exposed length ≥3, retention and continuity on samples before release.

1. Keep power off. Seat the glass face out, tail down. Keep the first 2 mm at the bond straight. Make a smooth U below the bezel without twisting. The 40 mm tail returns upward into J2 on the front of the loose board. The nominal CAD loop reaches Z ≈ 38.5 mm. Check the actual minimum bend radius, abrasion, retention and protection from snagging. The model assumes a 2.19 mm centreline radius, 3.9 mm insertion and 1.05 mm contact height. These are fit estimates.
2. With the ToF at the top, glass pin 1 stays on the left. Release both ends of the slider evenly, insert straight with the exposed contacts **away from the PCB**, then press both ends of the slider home. Stop if resistance is felt. Inspect the alignment and clearance before mounting the board. Never trim, crease or solder the tail.
3. Use a pre-crimped JST-SH 6-way 1.0 mm cable between A3 J7 and FACE J1. Check 1→1 through 6→6 and absence of shorts. Pin 1 is GND, 2 is 3V3, 3 SCL, 4 SDA, 5 INT, 6 LPn. J5 is a different connector.

## Questions for JLC engineering

- Fit the specified J2 only. Supply close-up photos of the slide and connector alignment after reflow. Leave the OLED disconnected. We will qualify the flex on samples.

- Confirm Standard double-sided assembly, four layers, 1.6 mm ENIG, 36 × 24 mm finished. Provide a temporary carrier ≥70 × 70 mm with tooling and fiducials. Keep tabs away from J2, J1, the key and mounting seats. Review the 0.26 mm nominal closed slide setback and free travel beyond the edge after depaneling.
- Confirm 7 top and 36 bottom placements. J2 belongs on **top**, origin (18.000, 4.050) mm, CPL 0°. Mouth faces the lower edge. The row at Y = 5.00 runs from X = 10.75 to 25.25. We label by Winstar pin. EasyEDA numbers the same row right to left, so its contact 30 corresponds to glass pin 1. Anchor tabs 31/32 retain their catalog numbers. Check the mouth in the preview before accepting placement.
- Confirm J2 0.30 × 1.80 mm lands at the lower end of HC's 0.35 ±0.05 mm recommendation, 0.20 mm gaps, mask webs, paste and 2.50 × 2.80 mm hold-downs. Reject unintended bridges even between adjacent straps. Check the slide after reflow. No automatic alternate or bottom-contact substitution.
- Verify U1 A1 at lower right in front view, split thermal stencil and X-ray. Protect both optical ports. Check J1 entry down on the rear, U2/U3 rotations, U5 marking, Q1 orientation and U6 exposed ground pad. Check the nominal 1.05 mm body gap to C19 for assembly tolerance. Inspect L1 and both output capacitors C20/C21. No via-in-pad process assumed.

## Bench record required

- Start on a current-limited fixture. Verify GND and isolation first. Measure J1 input and TP1 under startup and load. Capture TP2 1V8, sensor AVDD and U1 reset timing. Verify U5 output at C13 (2.8–3.3 V) and U6 output at C12 (3.3–4.2 V) through light load, full display, ranging and radio load. Capture startup, ripple and brownout recovery.
- Verify R11/C16 reset at J2.14. After supply and reset settle, use [face_init](../motion/face.c) at 0x3C. Charge pump 8D 14 and internal IREF AD 30 are required. J2.7 and J2.26 stay open. Check C15 near 7.5 V, pixel test, contrast and repeated power cycles. The callback has host tests only. A hardware bus driver and measured timing remain open.
- Start at 100 kHz. Verify 0x29, 0x3C, LPn and INT. Measure rise times, lows and backfeed at 3V3, 3V0 and 1V8 before testing 400 kHz. Verify the 24 × 13 mm aperture, optical crosstalk and flex retention during motion. Attach measurements, photos and independent pin-level approval to the release record.
