# Crabby A4 · P1S full-body load prototype

> **Unpowered fixture only.** Use the matching Fixed model, hardware.json and sliced plates from one build. The separate powered assembly remains on hold.

**Purpose** — Build the entire six-legged frame at neutral, check alignment and measure static deflection under the projected operating mass. This kit uses 22 rigid substitutes for the motors. It takes no battery, PCB, servo, horn or bearing. It cannot walk. Its clamped joints cannot demonstrate powered torque, impact resistance or fatigue life.



## Print order

The file name of each plate starts with its material. All plates are sliced in Bambu Studio for a P1S, standard 0.4 mm nozzle, textured PEI, 0.16 mm layers and gyroid infill, without supports. Walls, infill, brim and material per plate are in `print.profiles` of `config/crabby.json`. Thin sections contain fewer lines where space limits them. Open each **project** in Studio. Confirm the machine, installed nozzle, plate and spool preset, then reslice and inspect the preview before printing. These are digital checks. No physical print has been made.

* **PETG Matte** for the parts that hold servos. Dry the spool first (65 °C for 8 h). Clear strings from small holes. On smooth PEI use a thin glue-stick film so the part releases.
* **PLA Basic** for the rest. Print it with the lid open.
* Let the PETG chassis cool on the plate before you take it off, then cut the brim.

| Plate | Count | Purpose and inspection |
|---|---:|---|
| 00A, 00B Fit | 7 | PETG: three servo gauges, a hole coupon, the horn coupon and the pack dummy. PLA: the same coupon. Print these first. |
| 01 Chassis | 2 | One-piece chassis and pack guard. Clear the small pilots. |
| 03 Links | 16 | Six bridges, six shin blades, two shoulders and two forearms. |
| 04 Soles | 6 | Shins with sole and fixed blade, printed on the blade. |
| 05 Face and claws | 5 | Two mittens, bezel and two blush pads. Check the narrow slot between fingers. |
| 06 Canopy | 1 | Upside down on its flat top. Inspect the bosses, arches and openings. |
| 07 Feelers | 2 | Ball down with a brim. Hold the stem while freeing the ball. |
| 08 Fixed axes | 22 | Eight yaw, six hip, six knee and two arm blocks. Check horizontal holes for sag. |
| 09 Load deck | 13 | Slotted deck and twelve lock cheeks. Keep the 0.5 mm raised lands on the cheeks intact. |

Use slice-report.json for the material and time estimates.

### First-plate decision

Print one coupon in PETG and one in PLA. Hold it with the thin strip toward you and its only rounded corner at the lower left. Each row then runs from small to large, the middle size is the one in the CAD.

* **Length:** 60.00 mm. For another length change `print.materials.*.shrink_pct` by the same percentage.
* **Thin strip, three bores** 5.05, 5.15, 5.25. The PETG journal must turn freely in the middle PLA bore without wobble, and push into the smallest PETG bore. To test, turn one coupon by 180° and lay it on the other. The two small holes take the peg: 2.3 snug, 2.35 easy.
* **Thick bar, top:** M1.6 pilots 1.25, 1.35, 1.45 beside a thin wall like the one in the servo saddles, then M2 pilots 1.55, 1.65, 1.75. Test the middle holes by hand for ten cycles. Leave 1 mm under the screw head to avoid bottoming in the blind pilot. The middle hole must neither strip nor whiten or split the wall.
* **Thick bar, back:** M1.6 pilots printed lying down, 1.35, 1.45, 1.55, for bridges, shoulders and Faceboard posts.

If all holes of one material are off by the same amount, change `print.materials.*.hole_comp` (per side) and reprint the coupon. If only one fit is off, change its size in the config. The AFRC gauge must show a 20.5 × 8.9 opening with Ø2.2 holes on 23.7 centers. Then print one chassis saddle and one leg before the other plates.

## Hardware to source

Dimensions are millimetres. Measure the actual heads, nuts, thread lengths and driver access. The STEP model represents their clearance envelopes, with cylindrical cores at tapped holes. It omits threads and adhesive thickness.

Read **hardware.json** for quantities, screw sizes and maximum envelopes. Use thread-forming screws for plastic at the ears, bridges and deck. The deck needs 90° countersunk heads. The through bolts need full threads and thin nuts.

Also prepare compatible taps for the 1.35 and 1.65 pilots, a caliper, a scale, thin straps through the 3 × 10 slots, compact inert ballast, and an adhesive proven on scrap of the chosen filament. Check that the tap can form usable threads in a shallow blind pilot. Avoid forcing screws into undersized holes. Dry-fit first. Bond the flat interfaces listed below, allow the product's full cure time and keep adhesive out of bores. No washers are included in these stack lengths.

## Assembly

Use **Fixed.glb** to identify parts and **Fixed.step** to measure interfaces. **Alignment.svg** is A4 at 100%. Check the 50 mm scale. Front points toward the bottom of the sheet. In top view, robot left (+X) is on the page right. LF, LM and LR mean left front, middle and rear. R reverses the side. All eight yaw output centers are marked by crosses. The circuit-board pattern is offset toward the front.

1. **Chassis.** Dry-fit the guard over the pack opening. Match its larger peg to the keyed hole. Leave the bay empty.
2. **Yaw stations.** Align each fixed block to the saddle and output cross. Secure both ears. The shoulders take the two smaller arm blocks.
3. **Bridges.** Fit a hip or arm block against each integral cleat. Seat the ear before tightening. Screw the bridge to the fixed yaw block, pointing the leg bridges radially out and both shoulders forward.
4. **Shins.** Seat the fixed knee spigot in the integral blade. Secure the lower ear before fitting the removable blade on its peg. Screw the blade into the foot.
5. **Lock each leg.** Put a lock cheek on each side with the raised lands facing inward at the knee. Fit the hip and knee through bolts and thin nuts. Square the shin to the horizontal link. Seat all feet flat. Snug the nuts without bowing the plates. Confirm the joints cannot rotate before applying any load.
6. **Arms and deck.** Screw each forearm to its fixed arm block. Dry-fit the mittens and bond the flat wrist interfaces only after checking alignment. Thread the ballast straps through the slotted deck before placing it on the four columns.
7. **Cover.** Fit the bezel using the rear tool ports. Fit the blush pads and feelers by their pegs. Leave the display opening blank. Lower the canopy and drive the deck screws upward through the columns.

## Static test card

Use a flat surface, keep the rig close to the bench and secure the ballast. Fit a low catch under the belly with a small gap. Do not lift the frame by its shell. Keep hands clear of the underside.

1. Record the unloaded rig mass including screws, straps and any cover. With the cover off, the omitted cover mass must be included in the ballast correction. Verify that all six soles touch using thin paper strips. Record the deck height at the four bolts.
2. Use **336 g as total test mass** from the current powered assembly estimate. Extra mass = max(0, 336 g − the measured test assembly mass). For example a 210 g assembly needs 126 g added. If already heavier, report that mass and omit additional weights.
3. Strap inert weights low and centered. Apply 25%, 50%, 75% and 100% of the calculated addition in steps. Hold each for 60 seconds, checking the same four heights, all soles, cleats, rails and fasteners. Stop at cracking, whitening, creeping, a loose joint, rocking, a lifted foot or contact with the catch.
4. Remove the weights. Recheck all four heights after five minutes. Record any permanent displacement, joint movement or damage before changing parts. A clean static test only establishes the result for this rig and load distribution. A moving tripod can put almost half the robot's weight on one foot. The fixed substitutes do not test horns, cables, electrical power or motor temperature.

| Stage | Total g | LF height | RF height | LR height | RR height | Observations |
|---|---:|---:|---:|---:|---:|---|
| Empty | | | | | | |
| 25% | | | | | | |
| 50% | | | | | | |
| 75% | | | | | | |
| 100% | | | | | | |
| Unloaded + 5 min | | | | | | |
