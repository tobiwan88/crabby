# Crabby A0 · P1S full-body load prototype

> **Superseded part list.** This guide covers the older A0 static rig and uses pre-redesign part names. The glue-free powered build (merged brackets, one-piece shin, screwed cheeks) is described in [docs/ASSEMBLY.md](../docs/ASSEMBLY.md).


**Purpose** — Build the entire six-legged frame at neutral, check alignment and measure static deflection under the projected operating mass. This kit uses 22 rigid substitutes for the motors. It takes no battery, PCB, servo, horn or bearing. It cannot walk. Its clamped joints cannot demonstrate powered torque, impact resistance or fatigue life.



## Print order

The file name of each plate starts with its material. All plates are sliced in Bambu Studio for a P1S, standard 0.4 mm nozzle, textured PEI, 0.16 mm layers and gyroid infill, without supports. Walls, infill, brim and material per plate are in `print.profiles` of `config/crabby.json`. Thin sections contain fewer lines where space limits them. Open each **project** in Studio. Confirm the machine, installed nozzle, plate and spool preset, then reslice and inspect the preview before printing. These are digital checks. No physical print has been made.

* **PETG Matte** for the parts that hold servos. Dry the spool first (65 °C for 8 h). Clear strings from small holes. On smooth PEI use a thin glue-stick film so the part releases.
* **PLA Basic** for the rest. Print it with the lid open.
* Let the PETG chassis cool on the plate before you take it off, then cut the brim.

| Plate | Count | Purpose and inspection |
|---|---:|---|
| 00A, 00B Fit | 5 | PETG: three servo gauges and a hole coupon. PLA: the same coupon. Print these first. |
| 01 Chassis | 2 | One-piece chassis and pack guard. Clear the small pilots. |
| 03 Links | 16 | Six bridges, six shin blades, two shoulders and two forearms. |
| 04 Soles | 6 | Shins with sole and fixed blade, printed on the blade. |
| 05 Face and claws | 5 | Two mittens, bezel and two blush pads. Check the narrow slot between fingers. |
| 06 Canopy | 1 | Upside down on its flat top. Inspect the bosses, arches and openings. |
| 07 Feelers | 2 | Ball down with a brim. Hold the stem while freeing the ball. |
| 08 Fixed axes | 22 | Eight yaw, six hip, six knee and two arm blocks. Check horizontal holes for sag. |
| 09 Load deck | 13 | Slotted deck and twelve lock cheeks. Keep the 0.5 mm raised lands on the cheeks intact. |

Plates 01–09 contain 67 installed parts. Budget roughly **74 g PETG and 106 g PLA, 8 h 30 min** including brims, gauges and coupons. Allow for purges, calibration, retries and plate changes.

### First-plate decision

Print one coupon in PETG and one in PLA. Hold it with the thin strip toward you and its only rounded corner at the lower left. Each row then runs from small to large, the middle size is the one in the CAD.

* **Length:** 60.00 mm. For another length change `print.materials.*.shrink_pct` by the same percentage.
* **Thin strip, three bores** 5.05, 5.15, 5.25. The PETG journal must turn freely in the middle PLA bore without wobble, and push into the smallest PETG bore. To test, turn one coupon by 180° and lay it on the other. The two small holes take the peg: 2.3 snug, 2.35 easy.
* **Thick bar, top:** M1.6 pilots 1.25, 1.35, 1.45 beside a thin wall like the one in the servo saddles, then M2 pilots 1.55, 1.65, 1.75. Drive a screw in and out ten times by hand. The middle hole must neither strip nor whiten or split the wall.
* **Thick bar, back:** M1.6 pilots printed lying down, 1.35, 1.45, 1.55, for bridges, shoulders and Faceboard posts.

If all holes of one material are off by the same amount, change `print.materials.*.hole_comp` (per side) and reprint the coupon. If only one fit is off, change its size in the config. The AFRC gauge must show a 20.5 × 8.9 opening with Ø2.2 holes on 23.7 centers. Then print one chassis saddle and one leg before the other plates.

## Hardware to source

Dimensions are millimetres. Measure the actual heads, nuts, thread lengths and driver access. The STEP model represents their clearance envelopes, with cylindrical cores at tapped holes. It omits threads and adhesive thickness.

| Quantity | Fastener | Location | Modeled maximum head diameter × height |
|---:|---|---|---|
| 30 | M1.6 × 4 | 16 yaw tabs, 8 upper tabs, 6 lower tabs | 3.2 × 1.3 |
| 18 | M2 × 6 low head | 12 bridge ends, 4 shoulder ends, 2 forearms | 3.8 × 1.2 |
| 4 | M2 × 10 thread-forming, countersunk 90° | Deck, driven up the chassis columns | 3.8 × 0.9 |
| 12 | M2 × 40 fully threaded | Leg cross bolts | 4 × 1.6 |
| 12 | M2 thin nuts | One per through bolt | 4.2 across corners × 1.6 high |

Also prepare compatible taps for the 1.35 and 1.65 pilots, a caliper, a scale, thin straps through the 3 × 10 slots, compact inert ballast, and an adhesive proven on scrap of the chosen filament. Check that the tap can form usable threads in a shallow blind pilot. Avoid forcing screws into undersized holes. Dry-fit first. Bond the flat interfaces listed below, allow the product's full cure time and keep adhesive out of bores. No washers are included in these stack lengths.

## Assembly

Use **Fixed.glb** to identify parts and **Fixed.step** to measure interfaces. **Alignment.svg** is A4 at 100%. Check the 50 mm scale. Front points toward the bottom of the sheet. In top view, robot left (+X) is on the page right. LF, LM and LR mean left front, middle and rear. R reverses the side. All eight yaw output centers are marked by crosses. The circuit-board pattern is offset toward the front.

1. **Chassis.** Bond the eight rails under the belly using the underside view. Four long rails run diagonally. Put their extra length inboard. Center the frame on the belly with all four bolt holes aligned. Center the pack seat in the opening at Y +5. Position four guard legs at X ±10, Y −15 and +25. Center the 52 × 46 guard at Y +5 above them. This is a geometric bay mockup only.
2. **Yaw stations.** Bond six 7 × 7 × 2.2 risers over the four diagonal and two shoulder crosses. The two middle saddles rest directly on the frame and belly rim. Align saddle outlines with the top view. Lead tunnels face inboard. Fit each fixed yaw block with its pilot boss at the cross and its longer end toward the tunnel. Secure both ears with M1.6 screws. Bond the saddle bases to their supports.
3. **Hip and arm mounts.** Upper cleats have two intersecting directions of pilot holes. The end pilot faces up to the bridge. The transverse hole registers against the upper ear of the corresponding block. Pre-tap and attach one cleat per hip and arm with one M1.6 screw each. Use the six bridges with 19 mm hole spacing for legs and the two 18 mm shoulders for arms. Secure both ends of each with M2 × 6 screws. Keep bridges radial, shoulders forward and long portions of the hanging blocks down. Bond the indexed faces after checking the pose. A single screw alone permits rotation.
4. **Shins.** The two-ended hip blocks span 26.4 mm across their output pads. Knee blocks span about 21 mm. Each knee gets a lower cleat on its bottom ear with one M1.6 screw. Install this screw before the blades. Place the flat surface of the sole against the base of the cleat. Align the two blades on opposite sides, holes at the knee center, exactly 33 mm above the floor. Bond the cleat and blade ends to the sole. Keep the rounded sole pointing down.
5. **Lock each leg.** Put two lock cheeks around each hip and knee with the raised circular lands facing inward at the knee. Slip a 26.4 mm tie between the cheeks halfway along the 27 mm span and bond both ends. Fit one M2 × 40 through each hip and one through each knee, with thin nuts opposite. The nominal stack is about 31.4 mm. Square the shin to the horizontal link and seat the feet on a flat surface. Bond the fixed pad faces to prevent rotation. Bring the nuts just snug without bowing the plates. Repeat for all six legs.
6. **Arms and deck.** Attach each forearm to the outboard arm pilot with M2 × 6. Bond the mitten at its flat wrist. Thread ballast straps through the slotted deck and lay it on the four chassis columns.
7. **Cover.** Set the canopy on the deck and drive four M2 × 10 screws up through the columns into its bosses. Bond the bezel over the opening, pads either side and feelers at X ±18 on the crown. The fixed kit leaves the display opening blank.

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
