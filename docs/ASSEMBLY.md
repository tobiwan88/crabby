# Crabby assembly: glue-free design (v2)

**FACE D** uses a soldered 0.70 mm flex and revised printed parts. Follow the [FACE D instructions](../track-c-hw-fw/ecad-face-d/README.md) instead of any ZIF steps for this variant.

Design rule: **screws and heat-set inserts, not glue.** Merge parts that never move relative to each other into one print. Small M1.6 and M2 hardware only. This page describes the powered robot. `track-a-cad/BUILD.md` still describes the older A0 static rig and uses the old part names.

## What changed

| Before | Now |
|---|---|
| Thigh tie bonded between two cheek plates (18 loose pieces per leg pair) | Tie column printed on the **Cheek** plate. Its tenon sits in a pocket of the **Drive** plate. One M2 × 6 screw from outside into an M2 × 4 heat-set insert. No glue. |
| Bridge plate + cleat, two parts, one screw and a glued face | **Bridge** is one L-shaped print with the cleat. Same for the two arm **Shoulders** with their hangers. Prints on its side, no supports. |
| Foot, two blades and a lower cleat, 4 glue joints per leg | **Foot** is one print: sole, knee-ear cleat and fixed blade. The second blade (**Blade1**) is screwed on with two M1.6 screws. The servo ear screw is installed before that blade goes on. |
| 4 shell tabs bonded inside the canopy | Tabs printed into the **Canopy**. |
| 8 rails, 6 risers, 8 saddles, pack seat, frame: 24 glued pieces | One **Chassis** print (about 113 × 91 × 21 mm): belly, frame, saddles and pack seat fused. The belly underside is lowered 1.6 mm to the rail level, so it has a flat bed face. Each saddle floor is carried down to the bed. |
| 4 guard legs bonded to the frame and guard | **PackGuard** is one print with four legs and four locating pegs into the frame. |
| Feelers, blush pads and bezel bonded to the shell | Feelers and blush pads have friction pegs into drilled holes. The bezel takes two M1.6 screws from inside. |

Printed parts: **45** (was about 129). Glue joints: **3** (was about 89). Estimated mass **336.6 g** with printed parts counted as solid PLA (printed with infill it will weigh less); the one-piece chassis added about 15 g.

## Still glued or open

1. **Wrist:** each mitten is still bonded to its forearm (2 joints). The strap is only 1.5 mm thick, so a screw needs a redesign: extend the arm 5 mm into a slot in the mitten and cross-pin it with one M1.6 × 6 screw.
2. **ToF hood:** one bond. Planned: two M1.6 × 4 screws from inside the canopy into thickened side flanges.
3. **Print support:** the canopy needs supports (tab undersides and dome), feelers print ball-down on a flat spot, the Foot needs a brim for the cleat web.
4. **Chassis stiffness is unproven.** The chassis is solid from the bed to the servo seat: about 5 mm under the leg servos and about 9.6 mm under the arm servos, so it is stiff but heavy (about 45 g printed solid). Print one yaw station and check the ear pilots before printing the whole part. Outer ear pilot walls are now 1.5 mm (lead end) and 2.6 mm (plain end). The inner wall (toward the servo case) stays 0.93 mm because the datasheet ear pitch leaves no more room, so use thread-forming screws and do not over-tighten.

## Hardware (estimated, verify against the model before ordering)

| Item | Qty | Where |
|---|---:|---|
| M1.6 thread-forming screw, 4 mm | 56 | Servo ear screws (2 per servo, 44) and removable shin blades (12) |
| M1.6 thread-forming screw, 3 mm | 2 | Bezel, through the canopy wall |
| M2 × 6 screw | 6 | Tie to Drive plate |
| M2 × 4 heat-set insert (3.2 mm hole, 5.0 mm deep) | 6 | End of each tie column |
| M2 × 40 screw + nut | 16 | 12 leg pivots, 4 deck bolts |
| M2 × 6 screw | 8 | Bridge and shoulder ends to horns |
| Servo horn screws | 22 | As supplied |

Ear pilots in the chassis are 3.5 mm deep, kept 0.6 mm clear of the lead tunnels. Each lead tunnel is 8.1 mm wide and 3.05 mm high with a 50° gabled roof, so the servo plug (about 7.5 × 2.45 mm) passes flat. Thread-forming pilots: 1.35 mm for M1.6, 1.65 mm for M2 (`print.pilot`, `print.m2_pilot`). Insert hole 3.2 mm by 5.0 mm deep (`print.insert_m2_hole`, `print.insert_m2_depth`). Heat inserts at about 200 to 220 °C with a flat tip, press until flush.

## Build order with early wins

1. **Fit coupon and gauges** (about 15 minutes). Check the M1.6 pilot, the M2 insert hole and the servo gauges before anything else.
2. **One complete leg**, then wiggle it with a servo tester. All six legs are identical, no left/right mirror.
3. **Bezel**, then power the bare board so the face smiles before the robot has a body.
4. The other five legs.
5. **Chassis.** Print one yaw station first and load it by hand.
6. **Canopy last**, the longest print.

Colours: mint for legs and arms, cream for chassis and canopy, peach for face, claws and feelers, dark for servos.

## Assembly

0. **Prepare all 22 servos first** (see [POKA-YOKE](POKA-YOKE.md)): centre each servo to 90° with the tester, put the station flag on its lead, then bag by type. Horns go on only after this, at the index angle.
1. **Cheek:** press an M2 × 4 insert into the tie column end with a flat soldering tip (200 to 220 °C), flush with the end. Test-fit the Drive plate on the tenon.
2. **Shin:** drop the knee servo sideways between the blades, fix the ear screw to the cleat, then screw on Blade1 with two M1.6 screws.
3. **Bracket:** screw the horn to the bridge end, hip servo ears to the cleat.
4. **Leg:** Cheek plate, bearings, Drive plate, tie screw, M2 × 40 pivot bolts.
5. **Chassis:** match the servo to the saddle label (L1–L3 and R1–R3 front to rear, AL and AR; raised H = D1708MG, A = ES9251). Thread the plug flat through the tunnel at the arrow end, then drop the servo in with its lead at that end. Turned 180°, the lead hits the plain pillar and the servo will not seat. The ears sit between the two fences. If the second ear screw will not start, it is the wrong servo type. Then fit the legs.
   * Pack: the clipped seat corner and "+" mark the lead end. Check polarity with a meter first. The pack guard has one fat peg, so it fits one way only.
   * Leg: the Cheek tie column has one rounded corner, and the Drive plate only seats with its filled pocket corner over it. Blush pads have different peg spacings left and right. Shoulders are marked L / R underneath.
6. **Cover:** bolt the canopy tabs, push in the feelers and blush pads, put the bezel on from the front and secure it from inside.

## Bring-up and play

1. Servos are already centred (assembly step 0). Re-check one leg at 90° before running the others.
2. Board alone: face, IMU, distance sensor.
3. One leg on USB power.
4. All legs with the body on a stand, no weight.
5. Stand up, then walk.
6. First play tests: claw wave, blink and smile, boop a feeler.

## Checks run

- SolidCraft build, STL watertight check, assembly with 0 colliding pairs, 396-pose animation sweep with 0 colliding pairs.
- Poka-yoke update (2026-12-13): sc_build PASS 8 / FAIL 0 (adds "Insert wall at key" 2.1 mm and "Tenon key bite" 0.63 mm), assembly with 0 intersections and 0 route conflicts, 208-pose sweep and 396-pose animations_cad run with 0 colliding pairs, 87 print meshes watertight. Ledger 353.5 g.
- Insert wall (1.6 mm, min 1.5), tenon wall (3.2 mm, min 3), drive plate web (0.8 mm, min 0.7).
- Not yet done: physical print and fit test of any of these parts.

## Antenna LEDs (beginning version, wired)

Each feeler carries one warm-amber 0805 LED in its bud. The LED drops into a Ø3.1 × 3.0 pocket from the flat top (the face that prints on the bed), lens flush. Two 30 AWG wires run down a Ø1.8 bore in the stem and out of the Ø3.4 base peg (hole Ø3.5 in the canopy), then to the mainboard. The peg is wider than before because the bore needs wall. The bud prints face down, so the pocket opens at the bed. Print the feelers in natural or translucent PLA so the stem glows too.

* **Drive (proposal, not built):** one spare GPIO per LED, for example IO21 and IO47 (both NC on the mainboard, neither a strap pin), each through 330 Ω to the LED, about 4 mA at 3.3 V. Amber (Vf about 2.0 V) works at 3.3 V, white (Vf about 2.9 V) does not. Use LEDC PWM for a breathing glow. The mainboard is frozen, so hand-wire from the module pads first and add a 4-pin header on the next board revision.
* **Fit steps:** thread the wires down the bore from the top, solder them to the LED, pull the slack down and seat the LED. Press the peg into the canopy and dress both pairs along the canopy wall to the mainboard.
* **Not verified:** wall around the bore is 1.1 mm in the stem and 0.8 mm around the peg. Print one feeler first and check that the wires pass.

## Faceboard (two-board design, as-built PCB)

The display and the VL53L8CX sit on one 36 × 24 × 1.6 mm Faceboard Rev C ([design and CAD handoff table](../track-c-hw-fw/ecad-face/README.md), JLCPCB package in `manufacturing/JLCPCB-FACE`). It replaces the Pololu ToF breakout and the glued ToF hood. The CAD uses the as-built numbers: board Z 56 to 80, front face y −33.5, back face y −31.9, VL53L8CX centre Z 77.5 (tip y −35.25, 1.55 mm from the inner wall), J1 on the back at x −11.4, Z 69.55 with the cable exiting downward.

* **Crown reshaped:** the canopy crown radius dropped from 24 to 12 mm so the front wall stays near-vertical to about Z 80. The canopy is a little squarer and heavier.
* **Mounting:** four printed posts (Ø4.4, pilot Ø1.35 × 3.0 deep) take four M1.6×4 screws through the 1.6 mm board (2.4 mm thread engagement). Holes at x −16 / +16 at Z 58 and x −16 / **+12** at Z 77.5. The pattern is not mirror-symmetric, so the board fits one way only.
* **Second key:** the board has a notch in its +x edge (x 16.4 to 18, Z 71 to 73) and the canopy has a 1.2 × 1.4 mm rib at x 16.8 to 18, Z 72 that enters it. A board held the wrong way round does not seat.
* **Order** — Secure the bezel and insert the Winstar WEO012864DWPP3N00F00. With power off and the PCB loose, connect the flex before mounting the Faceboard.
* **ToF window:** 12 × 4.6 mm slot in the canopy at Z 78, just above the bezel (top Z 75). Check the field of view with the real sensor and chamfer the slot inside if the corners clip.
* **OLED flex** — Use factory-fitted J2 on the front. Make a smooth untwisted U below the bezel. Slide the lock open evenly, insert the 15.5 mm tail from below, contacts away from the board and pin 1 left, then close it. Keep the loop clear of the arms. Verify [fit and retention](../track-c-hw-fw/ecad-face/JLCPCB.md) before power.
* **Cable** — Fit a pre-crimped 6-pin JST-SH harness from FACE J1 to A3 J7. Check continuity by number 1→1 through 6→6. J5 has four positions. Neither display cable requires hand soldering.
