# Poka-yoke and build guideline

Goal: assembly like Lego or IKEA. One possible way round per step, a tool-free check, a stop you can feel. Reviewed by Opus, Neon and Astra (2026-12-13). All dimensions still need coupon tests.

## Rules
1. **Shape first, labels second.** Where two parts can swap or flip, give them different keys. Embossed IDs (0.4 mm deep, 3 mm text) on a hidden face of every part.
2. **No look-alike screws.** Servo ears, shin blades, bezel, wrists and Faceboard: M1.6×4. Leg ties: thread-forming M2×10 pan head. Deck: countersunk M2×10 from below. The M2×6 horn screws stay in the servo bags.
3. **No glue, no loose small parts.** No nuts, spacers or inserts. Pegs and tenons hold parts for the next step.
4. **Feel a stop.** Joints end on a face. The tie column sets the pivot gap, so no screw can bind a joint.
5. **Test at the end of every stage** (pass/fail box in the guide).
6. **Fail loud.** A wrong plug shows up in the first servo test, not by driving a leg into the body.
7. **Screws for loaded or serviceable joints** (servo ears, pivots, blades, wrists, Faceboard). Friction pegs or one-time clips only for cosmetics (blush, feelers, pack guard). No repeated PLA snap flexing.

## Corrected mistake catalogue (ranked by likelihood)

| # | Mistake | Fix |
|---|---|---|
| 1 | Wrong PCA9685 channel or reversed 3-pin plug (22 identical leads, J1/J2 unshrouded) | Station flag and label on both lead ends (L1–L3, R1–R3, AL, AR; "R" means right only). Keyed header comb. Firmware "who am I" mode: each joint wiggles ±10° in turn and the OLED shows its name |
| 2 | Horn fitted before centring, or at the wrong angle. The old guide centred after the horn | Centre first (guide step 0). Printed 90° horn-clocking jig with a pocket per servo type. Splines differ: D1708MG 28T, BMS-101DMG 19T (unverified), ES9251 15T. Keep each type's horns together |
| 3 | Stripped or cracked ear pilots (inner wall 0.93 mm, outer now 2.6 mm), over-tightened pivots | Outer ear walls thickened in CAD; inner wall is limited by the servo, so test the coupon first. Stop-torque pictogram, hand screwdriver only. Hard stop spacer on pivots |
| 4 | Battery plugged with wrong polarity (cheap packs vary) | Check with a multimeter before the first connection. Clipped corner and moulded + / − on the pack seat. Pack guard peg off-pattern |
| 5 | Wrong servo type in a pocket (BMS knee fits the hip and arm pockets), or servo seated 180° round | Lead notch about 3 × 2 mm at the lead end, a 1 mm rib at the other end, body-width ribs, raised H / K / A mark next to each pocket. Go/no-go servo comb at kitting |
| 6 | Wrong order: knee ear screw after Blade1, Faceboard before the bezel screws, KneePin left out, Blade1 flipped (done in CAD: a peg fits only one of its two holes) | Red order-lock callouts in the guide. Leg cradle (27 mm pivot spacing, 27.0 mm gap gauge) with pivot windows |
| 7 | Tie or deck screw stripped in the plastic (no inserts or nuts behind them) | Hand screwdriver, stop when the head touches. Turn back until the thread drops in before driving a screw again |
| 8 | Faceboard mounted backwards or screw bottoming out | Done in CAD: asymmetric post pattern (x −16/+16 at Z 58, −16/+12 at Z 77.5), screws only at (−16, 58) and (12, 77.5), M1.6×4 |
| 9 | Faceboard cable reversed, antenna LEDs swapped | Keyed JST-SH 1:1 cable. Different wire colours per antenna, L/R label |
| 10 | Servo lead pinched, or the plug cannot pass the saddle tunnel | Done in CAD: tunnel 8.1 × 3.05 mm + 50° roof, estimated plug 7.5 × 2.45 mm passes flat. Check with a real plug on the first print |

Removed after review: "mirrored legs" (all six legs are identical and rotated), "wrong chassis insert hole" (the chassis has pilot holes, no inserts) and "blade mix-up" (the fixed blade is part of the Foot). The handed parts are Shoulder, Claw (Mitten) and Blush. Emboss L / R on those and give Blush unequal peg pitches.

## CAD backlog: status (2026-12-13)
Numbers come from `config/crabby.json` → `print` and `track-a-cad/keys.py`.

1. **Servo pocket keys: done, with limits.** Every chassis saddle (6 × D1708MG, 2 × ES9251) now has:
   * **Lead notch** = the lead tunnel at the lead end (item 5). The other end is a solid pillar 0.25 mm (arm 0.175 mm) from the case, less than the 0.85 mm lead radius. A servo turned 180° traps its lead and does not seat. A separate 1 mm rib cannot fit: the end clearance is set by datasheet ear pitch and body length.
   * **Ear fence** 1.5 mm high (`ear_fence_h`) at ear_span/2 + 0.25 on the plain end. The lead end has none, so the lead can still turn up beside the pack. The fence puts the ear holes over the pilots. In the arm saddle it also **blocks the BMS-101DMG knee servo**: its ear tip overlaps the fence by at least 0.155 mm with the body pushed fully the other way (18.6 mm body in an 18.75 mm pocket), and it rides 0.6 mm high. This is a weak block, so the go/no-go comb stays.
   * **Knee or arm servo in a hip pocket cannot be blocked by shape.** Both are smaller than the D1708MG on every axis. Their ear holes miss the pilots by 0.55 mm (knee) and 0.875 mm (arm), more than the 0.2 mm screw play, so the second screw will not start (asserted in assembly.py). The type letter and the go/no-go comb cover this case.
   * **Type letter** H or A, raised 0.4 mm, on a 5 mm label shelf beside each pocket (the saddle floor widened on one side, upward face). Front and rear shelves face away from the deck posts. All shelves stay inside the 14.8 mm hip-servo sweep radius.
   * Knee pocket (Foot): no change. A D1708MG does not fit between the blades and the arm servo is not in the leg bag.
2. **Ear pilot walls: partly done.** Outboard wall 0.93 → 2.6 mm at the plain end and 1.5 mm at the lead end (`ear_wall`). The inner wall stays 0.93 mm. Datasheet ear pitch minus body length leaves only 1.18 mm from pilot edge to case, so 1.5 mm is not possible without changing servo dimensions. Mitigation: the case is 0.25 mm behind that wall and supports it. Still coupon-test, hand screwdriver only. Captive nuts (M1.6 nut is 3.2 mm across flats) do not fit either.
3. **Asymmetric keys:**
   * PackGuard: done. Peg at (+10, +25) is Ø3.0 into a Ø3.1 hole, the others Ø2.2 into Ø2.3. Turned 180°, the fat peg meets a small hole. Leg positions are unchanged (kit.py marks the keyed hole).
   * PackSeat: done. 5 mm clipped corner at the lead end (−x, +y). "+" (next to the clipped corner) and "−" debossed 0.4 mm in the frame top at (−22, 26.5) and (−22, −16.5).
   * FemurCheek/FemurDrive tenon: done differently. **6.4 × 6.4 kept, one corner rounded R2.0** (`tenon_key_r`) and the Drive pocket corner filled R2.2. A wrong corner overlaps the fill by 0.63 mm (gap check "Tenon key bite"). The tie pilot walls are 2.4 mm (flat) and 2.9 mm (at the key).
   * Mainboard post offset: **skipped.** The Rev A4 PCB exists with a symmetric 59 × 49 mm hole pattern, and the posts must match its holes. Orientation is already fixed by USB-to-canopy-port and the XT30 position. The four posts are now chassis columns.
   * Feeler D-flat: **skipped.** The feeler is axisymmetric, so any rotation is correct. A 0.4 mm flat would thin the 0.8 mm wall around the LED wire bore to 0.4 mm.
   * Blush: done. Peg pitch 3.2 mm (right, x < 0) and 4.0 mm (left), with canopy holes to match. No L/R emboss: the blush has no flat hidden face, only its curved shell contact.
   * Shoulder: "L" / "R" debossed 0.4 mm on the hidden underside between the horn pocket and the hanger (the face that is up when printing).
   * Claw (Mitten): emboss **skipped.** The only flat faces are the bed face (text would need bridging) and the visible front. The mirror shape (thumb side) is the key.
4. **Station IDs: done.** L1–L3 and R1–R3 (front to rear), AL and AR, debossed 0.4 mm on the label shelf of each saddle, plus a lead arrow pointing at the tunnel. Stroke glyphs built from boxes (no fonts), 3.0 mm high, 0.6 mm stroke.
5. **Lead channel: done.** The tunnel is 8.1 mm wide (plug 7.5 + 2 × 0.3) and 3.05 mm high under a 50° gabled roof (prints without support). Its apex stays 0.6 mm under the pilot tips, with 1.2 mm side walls (pillars widened to 10.5 mm). The estimated JR plug (7.5 × 2.45) passes flat. Asserted in `saddle()`. The harness exit segment follows the longer tunnel.
6. **Pivot hard stop: done.** No bolt can pass the servo body, so the pivots are printed journals (Ø4.9 in the Ø5.15 cheek seats). HipCap is a cup on the closed servo end. KneePin is a flanged pin through the fixed blade, held by the knee servo. The tie column sets the axial gap (0.6 mm at the hip), so tightening cannot bind a joint. Wear is untested: run one leg for an hour and measure the play.

The label shelves are 2.0 mm plates outside the belly and flush with the frame inside it. Chassis downward overhang (trimesh, >45°) fell from 416 to 245 mm² because the gabled tunnel roofs replace the flat ones.

## Stage plan (test at each end)
0. **Kit sort and coupon:** coupon passes the pilot, pivot seat and servo go/no-go checks. Screw tray, 1:1 hardware mat.
1. **Bench electronics:** polarity check, then the face smiles and the ToF reads. Servo centring with the horn jig.
2. **One leg**, then five more: pivot swings under its own weight, ±30° wiggle on its labelled channel.
3. **Chassis and legs** on a stand with the legs hanging: "who am I" routine, then all 22 directions confirmed.
4. **Arms, canopy, Faceboard:** claw wave, OLED right way up, ToF reads through the window.
5. **Antennae:** LEDs breathe.
6. **Stand, then walk.** Use the bench procedure in the A4 guide (USB alone does not power the servos).

Helpers, most useful first: horn-clocking jig, servo go/no-go comb, screw tray with 1:1 outlines, body stand, leg cradle, sticker sheet.

## IKEA-style guide must contain
Parts page with every part and screw at 1:1, one action per picture, numbered bags per stage, "not like this" panels for the top mistakes, a stop-torque icon, a photo of "correct" at each stage end, a pass/fail box per stage, a wiring map matching the board silkscreen, a symptom → stage troubleshooting table. Ship the face electronics preassembled and the antennae prewired so beginners do no fine-pitch soldering.
