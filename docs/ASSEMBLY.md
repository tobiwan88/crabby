# Crabby assembly: glue-free design (v2)

A German step-by-step version is in [assembly-manual/index.html](assembly-manual/index.html). Its pictures are rendered locally with [render_manual.py](../scripts/render_manual.py). It is partly stale (heat-set inserts, bearings, old part numbers), so this page wins.

**FACE D** uses a soldered 0.70 mm flex and revised printed parts. Follow the [FACE D instructions](../track-c-hw-fw/ecad-face-d/README.md) instead of any ZIF steps for this variant.

Design rule: **thread-forming screws and pegs, not glue, nuts or inserts.** Merge parts that never move relative to each other into one print. Small M1.6 and M2 hardware only. This page describes the powered robot. `track-a-cad/BUILD.md` still describes the older A0 static rig and uses the old part names.

## What changed

| Before | Now |
|---|---|
| Thigh tie bonded between two cheek plates (18 loose pieces per leg pair) | Tie column printed on the **Cheek** plate. Its tenon sits in a pocket of the **Drive** plate. One thread-forming M2 × 6 screw from outside into the column end. |
| Bridge plate + cleat, two parts, one screw and a glued face | **Bridge** is one L-shaped print with the cleat. Same for the two arm **Shoulders** with their hangers. Prints upside down, no supports. |
| Foot, two blades and a lower cleat, 4 glue joints per leg | **Foot** is one print: sole, knee-ear cleat and fixed blade. The second blade (**Blade1**) sits on a peg and takes one M1.6 screw. The servo ear screw is installed before that blade goes on. |
| 4 shell tabs bonded inside the canopy, 4 spacers, 4 M2 × 40 bolts and nuts | Four hollow columns on the **Chassis** and four blind bosses in the **Canopy**. One M2 × 10 screw goes up each column from below and clamps the mainboard. |
| 8 rails, 6 risers, 8 saddles, pack seat, frame: 24 glued pieces | One **Chassis** print (about 126 × 94 × 36 mm): belly, frame, saddles and pack seat fused. The belly underside is lowered 1.6 mm to the rail level, so it has a flat bed face. Each saddle floor is carried down to the bed. |
| 4 guard legs bonded to the frame and guard | **PackGuard** is one print with four legs and four locating pegs into the frame. |
| Feelers, blush pads and bezel bonded to the shell | Feelers and blush pads have friction pegs into drilled holes. The bezel takes two M1.6 screws from inside. |

Printed parts: **56**. Screws, without the servo horn screws: **58** (38 M1.6 × 4, 2 M1.6 × 3, 8 + 6 M2 × 6, 4 M2 × 10). No nuts, spacers or heat-set inserts. Estimated mass **about 336 g**, of which 117 g is sliced PETG and PLA. `track-b-sim/budget.py` uses the sliced grams after `track-a-cad/plates.py` has run and volume × 1.10 before.

## Still glued or open

1. **Wrist:** each mitten is still bonded to its forearm (2 joints). The strap is only 1.5 mm thick, so a screw needs a redesign: extend the arm 5 mm into a slot in the mitten and cross-pin it with one M1.6 × 6 screw.
2. **ToF hood:** one bond. Planned: two M1.6 × 4 screws from inside the canopy into thickened side flanges.
3. **Print support:** none, `plates.py` fails if the slicer adds any. The canopy prints upside down on its flat top with a two-line wall and a 45° crown, so its top shows the plate texture. The feelers print ball-down on a flat spot.
4. **Chassis stiffness is unproven.** It is cored from above to a closed 1.2 mm skin with 1.6 mm ribs (1.6 mm skin under the servos, `print.core`) and slices to about 38 g. Only static calculations exist. Print one yaw station and check the ear pilots before printing the whole part. Outer ear pilot walls are now 1.5 mm (lead end) and 2.6 mm (plain end). The inner wall (toward the servo case) stays 0.93 mm because the datasheet ear pitch leaves no more room, so use thread-forming screws and do not over-tighten.

## Parts and hardware (estimated, verify before ordering)

Part numbers and quantities are not kept in this page. [`config/parts.csv`](../config/parts.csv) holds one permanent ERP number per part and [`config/build.json`](../config/build.json) says which step uses it. After `track-a-cad/assembly.py`, run `python3 scripts/parts.py`: it fails if the CAD and the register disagree and writes `BOM.csv` and `ASSEMBLY-LIST.md` to `track-a-cad/out/erp/`.

Ear pilots in the chassis are 3.5 mm deep, kept 0.6 mm clear of the lead tunnels. Each lead tunnel is 8.1 mm wide and 3.05 mm high with a 50° gabled roof, so the servo plug (about 7.5 × 2.45 mm) passes flat. Thread-forming pilots: 1.35 mm for M1.6, 1.65 mm for M2 (`print.pilot`, `print.m2_pilot`). Holes that print lying down are 0.1 mm larger in the CAD (`print.pilot_side`), because the slicer only widens upright holes.

**Material:** PETG for every part that touches a servo, holds an ear screw or stands on the floor: chassis, guard, bridges, shoulders, forearms, shins and both pivot pins. PLA for the rest: canopy, cheek and drive plates, face, claws and feelers. PETG softens later (69 °C against 57 °C at 0.45 MPa), PLA is stiffer. The PETG pins run in PLA bores. Material, walls, infill and brim per plate are in `print.profiles`, shrinkage and hole compensation per material in `print.materials`. The two compensations are start values, correct them with the coupons. Do not leave the robot in a hot car.

The M2 × 10 deck screws need a **countersunk 90° head** of at most 3.8 mm and a driver shank under 4.2 mm that is longer than 40 mm. The horn M2 × 6 screws follow the thread of the sampled horn and are not the tie screws.

Optional: shortening the yaw, hip and arm servo leads saves an estimated 3 to 5 g. Do it only after a routed dry fit and leave the knee leads alone.

## Build order with early wins

1. **Fit coupons and gauges** (plate 00A in PETG and 00B in PLA, about 30 minutes together). [BUILD.md](../track-a-cad/BUILD.md#first-plate-decision) says how to read them.
2. **One complete leg**, then wiggle it with a servo tester. All six legs are identical, no left/right mirror.
3. **Bezel**, then power the bare board so the face smiles before the robot has a body.
4. The other five legs.
5. **Chassis.** Print one yaw station first and load it by hand.
6. **Canopy last**, the longest print.

Colours: mint for legs and arms, cream for chassis and canopy, peach for face, claws and feelers, dark for servos.

## Assembly

0. **Prepare all 22 servos first** (see [POKA-YOKE](POKA-YOKE.md)): centre each servo to 90° with the tester, put the station flag on its lead, then bag by type. Horns go on only after this, at the index angle.
1. **Cheek:** test-fit the Drive plate on the tenon and form the thread once with the M2 × 6 tie screw. Stop when the head touches.
2. **Shin:** push KneePin through the fixed blade from the servo side until its flange sits in the seat. It cannot be added later. Drop the knee servo sideways between the blades, fix the ear screw to the cleat, then set Blade1 on the peg and fix it with one M1.6 screw. A blade turned over does not seat on the peg.
3. **Bracket:** screw the horn to the bridge end, then the hip servo ear to the cleat. Push the servo case against the end of the cleat while you tighten the ear screw, so the joint cannot rock. Do the same at the knees and arms.
4. **Leg:** slip HipCap over the closed end of the hip servo, lead slot at the lower end. Set the Cheek plate on both printed pins, then add the Drive plate and tie screw. The Cheek plate holds the cap, so the pivots need no bearing, screw or glue.
5. **Chassis:** match the servo to the saddle label (L1–L3 and R1–R3 front to rear, AL and AR; raised H = D1708MG, A = ES9251). Thread the plug flat through the tunnel at the arrow end, then drop the servo in with its lead at that end. Turned 180°, the lead hits the plain pillar and the servo will not seat. The ears sit between the two fences. If the second ear screw will not start, it is the wrong servo type. Then fit the legs.
   * Pack: the foam pad goes under the pouch, on the ribbed seat. The clipped seat corner and "+" mark the lead end. Check polarity with a meter first. The pack guard has one fat peg, so it fits one way only.
   * Leg: the Cheek tie column has one rounded corner, and the Drive plate only seats with its filled pocket corner over it. Blush pads have different peg spacings left and right. Shoulders are marked L / R underneath.
6. **Cover:** push in the feelers and blush pads, put the bezel on from the front and secure it from inside, then fit the Faceboard. Lay the mainboard on the four columns, set the canopy on it and drive the four M2 × 10 screws up through the columns from below.

## Head and battery leads

* **Head (optional):** a 4-way JST-GH cable from A4 J8 (GND, 5V, TX, RX) to the XIAO, wired as in the [head README](../track-c-hw-fw/head-s3/README.md#wiring). J8 has power only while the 5 V servo rail runs, not from USB.
* **Pack:** buy a protected pack until the [on-board protection](../track-c-hw-fw/ecad-1s/README.md#cell-protection) has passed its bench test. The pack negative on J4.1 is `CELL_NEG`, not ground. Never connect it to `GND`, the chassis wiring or a grounded clip.

## Bring-up and play

1. Servos are already centred (assembly step 0). Re-check one leg at 90° before running the others.
2. Board alone: face, IMU, distance sensor.
3. One leg on battery power. USB alone does not power the servos.
4. All legs with the body on a stand, no weight.
5. Stand up, then walk.
6. First play tests: claw wave, blink and smile, boop a feeler.

## Checks

`bash scripts/check.sh --plates` runs every digital check. No part has been printed or fit-tested yet.

## Antenna LEDs (beginning version, wired)

Each feeler carries one warm-amber 0805 LED in its bud. The LED drops into a Ø3.1 × 3.0 pocket from the flat top (the face that prints on the bed), lens flush. Two 30 AWG wires run down a Ø1.8 bore in the stem and out of the Ø3.4 base peg (hole Ø3.5 in the canopy), then to the mainboard. The peg is wider than before because the bore needs wall. The bud prints face down, so the pocket opens at the bed. Print the feelers in natural or translucent PLA so the stem glows too.

* **Drive (proposal, not built):** one spare GPIO per LED, for example IO38 and IO47 (both NC on the A4 [pinout](../track-c-hw-fw/ecad-1s/pinout.csv), neither a strap pin; IO21 is `CHG_N` and IO41/IO42 feed the head), each through 330 Ω to the LED, about 4 mA at 3.3 V. Amber (Vf about 2.0 V) works at 3.3 V, white (Vf about 2.9 V) does not. Use LEDC PWM for a breathing glow. The mainboard is frozen, so hand-wire from the module pads first and add a 4-pin header on the next board revision.
* **Fit steps:** thread the wires down the bore from the top, solder them to the LED, pull the slack down and seat the LED. Press the peg into the canopy and dress both pairs along the canopy wall to the mainboard.
* **Not verified:** wall around the bore is 1.1 mm in the stem and 0.8 mm around the peg. Print one feeler first and check that the wires pass.

## Faceboard (two-board design, as-built PCB)

The display and the VL53L8CX sit on one 36 × 24 × 1.6 mm Faceboard Rev C ([design and CAD handoff table](../track-c-hw-fw/ecad-face/README.md), JLCPCB package in `manufacturing/JLCPCB-FACE`). It replaces the Pololu ToF breakout and the glued ToF hood. The CAD uses the as-built numbers: board Z 56 to 80, front face y −33.5, back face y −31.9, VL53L8CX centre Z 77.5 (tip y −35.25, 1.55 mm from the inner wall), J1 on the back at x −11.4, Z 69.55 with the cable exiting downward.

* **Crown:** a 7.5 mm × 45° chamfer with a blended lower edge keeps the front wall near-vertical to about Z 78.
* **Mounting:** four printed posts (Ø4.4, pilot Ø1.35 × 3.0 deep) hold the 1.6 mm board. Two take M1.6×4 screws (2.4 mm thread engagement): x −16 at Z 58 and x +12 at Z 77.5. The other two are plain rests. Holes at x −16 / +16 at Z 58 and x −16 / **+12** at Z 77.5. The pattern is not mirror-symmetric, so the board fits one way only.
* **Second key:** the board has a notch in its +x edge (x 16.4 to 18, Z 71 to 73) and the canopy has a 1.2 × 1.4 mm rib at x 16.8 to 18, Z 72 that enters it. A board held the wrong way round does not seat.
* **Order** — Secure the bezel and insert the Winstar WEO012864DWPP3N00F00. With power off and the PCB loose, connect the flex before mounting the Faceboard.
* **ToF window:** 12 × 4.6 mm slot in the canopy at Z 78, just above the bezel (top Z 75). Check the field of view with the real sensor and chamfer the slot inside if the corners clip.
* **OLED flex** — Use factory-fitted J2 on the front. Make a smooth untwisted U below the bezel. Slide the lock open evenly, insert the 15.5 mm tail from below, contacts away from the board and pin 1 left, then close it. Keep the loop clear of the arms. Verify [fit and retention](../track-c-hw-fw/ecad-face/JLCPCB.md) before power.
* **Cable** — Fit a pre-crimped 6-pin JST-SH harness from FACE J1 to A4 J7. Check continuity by number 1→1 through 6→6. J5 has four positions. Neither display cable requires hand soldering.
