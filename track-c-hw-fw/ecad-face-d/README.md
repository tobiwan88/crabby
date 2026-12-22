# Crabby FACE D · soldered OLED · engineering hold

Use this variant for the supplied 19 December drawing only. FACE C, its ZIF socket, the Winstar shopping list and the old placement screenshots are incompatible with D. The A4 cable and mounting pattern are unchanged.

## Before ordering or applying power

1. Obtain the actual panel part number or test a sample. The screenshots do not identify the controller, rail limits, initialization or external reference circuit. Confirm pin 9 accepts 3.0 V, pin 6 accepts the measured 3.6 V rail including ripple and startup, and the charge pump, capacitor values and I²C straps match the module. R14 is an empty 0603 site from IREF (26) to GND. Determine whether an external resistor is required and its value before powering. No resistor value is implied by DNP.
2. Check the glass and tail against the sample. In front view, with the key on the right, pin 1 is left at X 7.85 and pin 30 right at X 28.15. The exposed fingers must touch the PCB after folding without twisting. Verify pads 2 and 3 with the artwork, since both end pins are grounded. The new panel has 2 C2P and 3 C2N. Pin 7 floats.
3. Dry fit before soldering. Align the 22 mm tail centrally. The 30 manual lands are 0.45 × 2.50 mm on 0.70 mm pitch, Y 0.85–3.35 from the lower edge. Aim for the free tip at Y 3.10, nominal finger length 2.00. Inspect all joints, shorts and retention under magnification. Neither J2 nor R14 gets stencil paste. Check solder access, bend protection and strain relief on a sample.
4. Use the D fit build below. The drawing gives 24.74 × 16.90 glass and 13.76 ±0.30 tail length. Glass thickness 1.26 and film thickness 0.13 are inherited estimates. The assumed 1.65 centreline radius gives 1.585 inside, 2.056 straight at the bond, 4.456 on return. A 0.30 shorter tail alone reduces the first straight to 1.906. Verify the actual bend rating, straight length and bond exit. The simplified 22 mm envelope does not model adhesive, solder fillets, harness motion or fatigue.

## Build and verify

Use KiCad 10 with kicad-cli on PATH and KiCad Python as PY. Run in this directory.

    python3 build_face.py
    python3 export_tables.py
    "$PY" build_pcb.py
    "$PY" export_jlc.py

The SES is a partial route completed by build_pcb.py. Retain the matching pair. Export checks parity, pin order, pad positions, DNP, stencil contents, placement anchors and via clearance. The availability file is the 18 December C snapshot filtered to retained parts. Refresh stock before ordering.

From track-a-cad with existing SolidCraft STEP inputs run ../.venv/bin/python assembly.py --face-d. The optional D fit study raises the panel 1.15 mm, changes the bezel and cuts a bottom relief in the canopy. Default assembly stays C. Use the separate out/face-d directory. No D print release.
