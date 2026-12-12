# Crabby A0-P • Request for a protected rechargeable pack

Please quote feasibility, drawing, setup, lead time and delivered prices to Germany for 2 engineering samples and 10 units. Provide deviations before construction. This inquiry does not authorize manufacture.

## Electrical interface

* The robot accepts a protected two-wire output through a shrouded XT30 female mating with AMASS XT30UPB-M. Board J4 pin 1 negative, pin 2 positive. Provide a keyed polarity drawing, wire gauge, lead bend radius and strain relief. Lead length awaits routing approval. No exposed cell taps.
* Preferred 2S1P high-rate pouch, nominal 7.4 V, 300–450 mAh, no more than 8.40 V at the output. Target 5 A continuous capability at the agreed ambient and 5 A pulses of 20 ms at 10% duty as a characterization point. Report voltage, temperature, cell imbalance and protection margins. Quote maximum effective DC resistance through the mated harness, target ≤90 mΩ at 25 °C mid-charge, plus cold and end-of-life values. The robot needs ≥6.9 V loaded for full-load trials. Declare usable capacity to this limit and restart behavior.
* An alternate cell arrangement with regulated 7.4 V output is welcome if it meets these load, temperature, fault and envelope requirements. Specify efficiency and behavior with motor energy returned from the load. Do not rely on the robot to protect cells.
* Include independent per-cell overvoltage, undervoltage, overcurrent, short circuit and temperature protection, matched cells, appropriate fuse protection and automatic balancing for series cells. Specify thresholds, tolerances, delays, recovery and balance current. Sense cell temperature directly. Fail safe on open or shorted sensors. Report permissible reverse energy and current.
* Provide a pack-controlled USB-C inlet accessible with the robot assembled. The main board USB connector is separate. A short remote inlet on an insulated flex or daughterboard is acceptable. Include compliant input-current detection and limiting, inrush and reverse-current control. Disable robot output in hardware during charging and inhibit automatic motor restart on unplug. Quote a deliberate re-arm mechanism.
* For 2S target 0.15 A CC and 8.20 V nominal CV subject to cell limits. Guarantee per-cell limits including imbalance and tolerance. Confirm balancing works at this reduced voltage. Supply precharge, termination, timeout and recharge specifications. Target charging only within 5–40 °C at the cells, narrower if required by the cell specification. Include worst-case accuracy, thermal lag and single-fault behavior.

## Packaging and acceptance

Cell stack including insulation, seals and wrap must fit 43 × 23 × 13 mm, centered at Z24–37 mm. Separate rear electronics allocation 32 × 3 × 10 mm centered at X0, Y14, Z29 mm. Target 28 g including harness. No compression. Give maximum charged and aged dimensions, expansion allowance and installation direction. A separate inlet/charger board must be dimensioned and mechanically approved. No current opening or clearance is assumed. The robot has a 46 × 30 mm dielectric guard at Z40–41 and the main PCB underside at Z54. Do not count this entire gap as free space.

Provide cell and protection datasheets, charger schematic or functional safety evidence, tolerance analysis, mechanical drawing, connector pinout, charge and pulse plots, lot traceability, end-of-line test report, applicable IEC 62133-2 evidence and UN 38.3 test summary for the offered configuration. State shipping constraints and any certification costs separately.
