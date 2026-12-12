# Mechanical interface · A0

All coordinates are millimetres. Origin on the floor under torso center, +Z up, front −Y, robot left +X. The 85 × 65 belly starts at Z20. The 96 × 76 canopy spans Z53–86, with R27 plan corners, an R24 crown, a 1.2 wall and three shallow arches along each side. The two peach feelers reach Z99. The forearms extend 21 from each pitch axis at a 27° lift. The passive mittens turn inward by 22°. Feeler and mitten attachment details remain open. The peach patches represent color accents. The bezel pocket allows 0.3 per side around a [Winstar WEO012864D](https://www.winstar.com.tw/products/oled-module/graphic-oled-display/0_96-oled.html) panel, 26.7 × 19.26 × 1.26. The front graphics simulate its 21.738 × 10.858 active area. Confirm optical centering, flex exit, carrier and drive circuitry before committing to this bare panel. Color on servo cases represents the desired finish. Stock servo colors and any covers need review.

* Board lower surface at `board.z` in [config](../config/crabby.json), centered at (0,−2.5). Map board (x,y) to assembly (x−32.5,y−30). Hole centers are (±29.5,−27) and (±29.5,22), Ø2.2. Both 3×11 headers run fore to aft. [Exact coordinates and pin order](../track-c-hw-fw/ecad/README.md).
* Pitch axes tangential at Z33. Yaw axis centers (±45,0) and (±49,±36). Fan 59° forward or back from lateral. Yaw-to-pitch 19, hip-to-knee 27, knee-to-floor 33. Neutral contact span 182 × 150.9. Overall neutral geometry about 195 × 177 × 99 including feet, arms and feelers. Width limits apply to the neutral pose only.
* Cheek stock 9 wide × 2.5 thick with 30 inside gap. Two ears per leg take one [MR52ZZ](https://www.ezo-brg.co.jp/english/product/spec.php?eid=00077) each at hip and knee opposite the horn. Nominal Ø5.05 seats are trial slip fits for 5 × 2 × 2.5 bearings (OD × ID × width). Measure shrinkage and retain the outer race. Ø2 smooth shoulder, axial spacer and coaxial back adapter needed. The opposite drive cheek is a blank awaiting a measured horn pattern. Do not drill the servo housing.
* [Gauge STL](out/AFRCGauge.stl) and [candidate in gauge](out/D1708MG_Fit.step) use the AFRC drawing. Ear thickness and shaft offset are provisional. All 22 positions use the same D1708MG geometry including ears, boss and output. The outboard rails and upper hangers locate the servo cases. Retention and fastener seats remain open. See [measurements](../docs/servos.md).
* The [Gens ace reference pack](../docs/assembly-fit.md) occupies 43 × 23 × 13 mm. The [fit study](../track-c-hw-fw/ecad/README.md#pack-and-enclosure) reserves a separate BMS envelope and rigid guard. Capacity, cable exits, expansion limits and protection remain unverified. USB reach through the rear wall needs a plug test. Verify access for the XT30, plugged servo cables and switch harness before closing the shell.

[Battery, horns, routing, load results and limitations](../docs/assembly-fit.md)

## Fixed load prototype

[Build instructions](BUILD.md) · [P1S PETG HF](out/P1S/Crabby-P1S-PETG.zip) · [P1S PLA Basic](out/P1S/Crabby-P1S-PLA.zip) · [Static assembly](out/P1S/Fixed.step) · [Contact report](out/P1S/fixture.json)

The eight saddles provide tab pilots and lead tunnels. Upper cleats tie the pitch ears to the bridges. Lower cleats transfer load to the soles. A transverse tie spans each pair of cheeks. The fixed version replaces the moving cheeks with through-bolted lock cheeks. It uses a slotted deck and 22 fixed blocks. The contact graph checks paths, not strength. Printed parts and fastener envelopes are checked for static intersections. Fastener cores at tapped holes exclude intended thread engagement. Driver access, glue bonds, friction, preload and manufacturing variation require a physical trial.

The slicer entry point is `bash scripts/check.sh --plates`. It regenerates the CAD, verifies the fixture, runs the powered-geometry sweep, slices PLA Basic and PETG HF projects, renders the fixed model and packages both sets. Plate 10 is a separate fit study with twelve bearing-seat blanks. It is excluded from the fixed kits. Never combine it with the twelve lock cheeks on plate 09.

## Assembly study

Review belly, frame and insulated pack bay first. Fit the yaw stations and passive two-axis arm assemblies, then the pitch stations, mirrored cheeks, opposite pivots, tibia forks and foot pads. Check the mating horns at mechanical center. Check PCB height with connectors plugged, then bezel, JST-SH bend and canopy. The [exploded view](out/Exploded.png) separates these groups for inspection.

## Fit and motion checks

Run `bash scripts/check.sh` from the repository root with the dependencies in [requirements.txt](../requirements.txt). The neutral CAD check records overlaps above 0.01 mm³ in [intersections.csv](out/intersections.csv) and skips bounding-box overlaps below 0.001 mm.

[The sweep](sweep.py) compiles the host motion library, calls its step generator and curved-foot IK, and transforms the CAD meshes about their joint axes. Each hip case follows its yaw bridge, the femur plates carry the bearing and pin envelopes, and the knee case follows the shin. Each arm pitch case follows its shoulder and the mitten follows the forearm. The model assumes those connections can be made.

The default [report](out/sweep.json) covers 48 frames each for wave and tripod along X and Y, 10 mm stride, 5 mm lift and simultaneous ±8° arm yaw and ±15° pitch about neutral. Another 16 poses combine the arm limits with stationary legs. Motion checks compare mesh surfaces on different rigid links. The report lists first contacts and minimum sampled separations below 1 mm. The sole check allows 0.02 mm numerical error between the pad mesh and commanded height. The R10 sole assumes a level floor and may roll or slide.

The separate [P1S fixture](BUILD.md) is for unpowered tests. The powered version has no released print set. These samples cannot rule out interference between frames, other commands, manufacturing variation or unmodeled hardware. Horn geometry, retention, support brackets, wiring, loaded clearances and physical servo limits still need verification. Balance, slip, load, wear and compliance are outside this test.
