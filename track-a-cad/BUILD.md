# Crabby A0 · P1S full-body load prototype

> **Superseded part list.** This guide covers the older A0 static rig and uses pre-redesign part names. The glue-free powered build (merged brackets, one-piece shin, screwed cheeks) is described in [docs/ASSEMBLY.md](../docs/ASSEMBLY.md).


**Purpose** — Build the entire six-legged frame at neutral, check alignment and measure static deflection under the projected operating mass. This kit uses 22 rigid substitutes for the motors. It takes no battery, PCB, servo, horn or bearing. It cannot walk. Its clamped joints cannot demonstrate powered torque, impact resistance or fatigue life.

![Fixed assembly with cover removed](Ballast_deck.png)

## Print order

Use **one** material set. Both were sliced in Bambu Studio for a P1S, standard 0.4 mm nozzle, textured PEI, 0.16 mm layers, four requested walls, 25% gyroid, five top and four bottom layers. Thin sections contain fewer lines where space limits them. Open each **project** in Studio. Confirm the machine, installed nozzle, plate and spool preset, then reslice and inspect the preview before printing. These are digital checks. No physical print has been made.

* **PETG HF** is my pick for the complete rig. Use the Bambu PETG HF profile with that material. Dry according to the spool instructions. Inspect small holes for strings and keep support scars off mating faces.
* **PLA Basic** is suitable for the initial room-temperature fit check. Inspect screw bosses for cracks. Avoid sustained heat or leaving the rig loaded. For other filament formulations select the matching profile and reslice.

| Plate | Count | Purpose and inspection |
|---|---:|---|
| 00 Fit | 2 | AFRC case gauge and hole coupon. Print this first. |
| 01 Chassis | 26 | Belly, frame, rails, risers, posts for the guard, seat, guard and shell tabs. Remove brims carefully. |
| 02 Yaw saddles | 22 | Eight open saddles and 14 ear cleats. Check the bridge over each 5 mm wire tunnel and clear the small pilots. |
| 03 Links | 28 | Six bridges, six ties, 12 shin blades, two shoulder plates and two forearms. |
| 04 Soles | 6 | Print flat side down. The curved faces contact the floor after assembly. |
| 05 Face and claws | 5 | Two mittens, bezel and two blush pads. Check the narrow slot between fingers. |
| 06 Canopy | 1 | Upright. Remove the brim and normal supports through the open bottom. Inspect the crown, arches and openings. |
| 07 Feelers | 2 | Brim and support enabled. Hold the stem while freeing the ball. |
| 08 Fixed axes | 22 | Eight yaw, six hip, six knee and two arm blocks. Check horizontal holes for sag. |
| 09 Load deck | 17 | Slotted deck, four posts and twelve lock cheeks. Keep the 0.5 mm raised lands on the cheeks intact. |

Plates 01–09 contain 129 installed parts. Plate 00 adds two gauges. Budget roughly **204 g and 8 h 54 min** for PETG HF or **207 g and 8 h 18 min** for PLA Basic, including supports, brims and gauges. Allow for purges, calibration, retries and plate changes. The slicer report is specific to the material in this archive. Skip the optional motor-cheek study if you encounter it in the source tree.

### First-plate decision

Orient the coupon with its only rounded corner at the lower left. Bearing bores along the bottom are 4.95, 5.05 and 5.15 mm from left to right. Top-row pilot diameters are 1.25, 1.35 and 1.45 mm. Try a spare M1.6 screw in the middle pilot before tapping the rig. The 2.5 mm coupon is only a sizing check. Verify the printed AFRC gauge has a 20.5 × 8.9 opening with Ø2.2 holes on 23.7 centers. Record actual dimensions. Fix extrusion or hole compensation first if the pilots split or fit loosely. Check one saddle and block before committing to all the remaining plates.

## Hardware to source

Dimensions are millimetres. Measure the actual heads, nuts, thread lengths and driver access. The STEP model represents their clearance envelopes, with cylindrical cores at tapped holes. It omits threads and adhesive thickness.

| Quantity | Fastener | Location | Modeled maximum head diameter × height |
|---:|---|---|---|
| 30 | M1.6 × 5 | 16 yaw tabs, 8 upper tabs, 6 lower tabs | 3.2 × 1.3 |
| 18 | M2 × 6 low head | 12 bridge ends, 4 shoulder ends, 2 forearms | 3.8 × 1.2 |
| 16 | M2 × 40 fully threaded | 12 leg cross bolts and 4 vertical deck bolts | 4 × 1.6 |
| 16 | M2 thin nuts | One per through bolt | 4.2 across corners × 1.6 high |

Also prepare compatible taps for the 1.35 and 1.65 pilots, a caliper, a scale, thin straps through the 3 × 10 slots, compact inert ballast, and an adhesive proven on scrap of the chosen filament. Check that the tap can form usable threads in a shallow blind pilot. Avoid forcing screws into undersized holes. Dry-fit first. Bond the flat interfaces listed below, allow the product's full cure time and keep adhesive out of bores. No washers are included in these stack lengths.

## Assembly

Use **Fixed.glb** to identify parts and **Fixed.step** to measure interfaces. **Alignment.svg** is A4 at 100%. Check the 50 mm scale. Front points toward the bottom of the sheet. In top view, robot left (+X) is on the page right. LF, LM and LR mean left front, middle and rear. R reverses the side. All eight yaw output centers are marked by crosses. The circuit-board pattern is offset toward the front.

1. **Chassis.** Bond the eight rails under the belly using the underside view. Four long rails run diagonally. Put their extra length inboard. Center the frame on the belly with all four bolt holes aligned. Center the pack seat in the opening at Y +5. Position four guard legs at X ±10, Y −15 and +25. Center the 52 × 46 guard at Y +5 above them. This is a geometric bay mockup only.
2. **Yaw stations.** Bond six 7 × 7 × 2.2 risers over the four diagonal and two shoulder crosses. The two middle saddles rest directly on the frame and belly rim. Align saddle outlines with the top view. Lead tunnels face inboard. Fit each fixed yaw block with its pilot boss at the cross and its longer end toward the tunnel. Secure both ears with M1.6 screws. Bond the saddle bases to their supports.
3. **Hip and arm mounts.** Upper cleats have two intersecting directions of pilot holes. The end pilot faces up to the bridge. The transverse hole registers against the upper ear of the corresponding block. Pre-tap and attach one cleat per hip and arm with one M1.6 screw each. Use the six bridges with 19 mm hole spacing for legs and the two 18 mm shoulders for arms. Secure both ends of each with M2 × 6 screws. Keep bridges radial, shoulders forward and long portions of the hanging blocks down. Bond the indexed faces after checking the pose. A single screw alone permits rotation.
4. **Shins.** The two-ended hip blocks span 26.4 mm across their output pads. Knee blocks span about 21 mm. Each knee gets a lower cleat on its bottom ear with one M1.6 screw. Install this screw before the blades. Place the flat surface of the sole against the base of the cleat. Align the two blades on opposite sides, holes at the knee center, exactly 33 mm above the floor. Bond the cleat and blade ends to the sole. Keep the rounded sole pointing down.
5. **Lock each leg.** Put two lock cheeks around each hip and knee with the raised circular lands facing inward at the knee. Slip a 26.4 mm tie between the cheeks halfway along the 27 mm span and bond both ends. Fit one M2 × 40 through each hip and one through each knee, with thin nuts opposite. The nominal stack is about 31.4 mm. Square the shin to the horizontal link and seat the feet on a flat surface. Bond the fixed pad faces to prevent rotation. Bring the nuts just snug without bowing the plates. Repeat for all six legs.
6. **Arms and deck.** Attach each forearm to the outboard arm pilot with M2 × 6. Bond the mitten at its flat wrist. Insert four M2 × 40 bolts upward through the belly and frame, then fit the 31.8 mm sleeves, slotted deck and tabs. Short tabs face front and long tabs face rear. Curved ends face outward. Secure with M2 nuts. Thread ballast straps through the deck before fitting the cover.
7. **Cover.** Check the shell against all four tab arcs. Sand high spots only after checking position. Use removable tape for the trial fit. For a permanent shell, capture the nuts with the tabs before bonding the tabs to the inner wall so the bottom screws can release the cover. Bond the bezel over the opening, pads either side and feelers at X ±18 on the crown. The fixed kit leaves the display opening blank.

## Static test card

Use a flat surface, keep the rig close to the bench and secure the ballast. Fit a low catch under the belly with a small gap. Do not lift the frame by its shell. Keep hands clear of the underside.

1. Record the unloaded rig mass including screws, straps and any cover. With the cover off, the omitted cover mass must be included in the ballast correction. Verify that all six soles touch using thin paper strips. Record the deck height at the four bolts.
2. Use **336.6 g as total test mass** from the current powered assembly estimate. Extra mass = max(0, 336.6 g − the measured test assembly mass). For example a 210 g assembly needs 126.6 g added. If already heavier, report that mass and omit additional weights.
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
