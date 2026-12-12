# Crabby PCB and assembly rules

Use JLCPCB Standard PCBA DFM for every design change in this project. Check
the current [PCB limits](https://jlcpcb.com/capabilities/Capabilities),
[assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)
and [component spacing recommendations](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components).
Use the KiCad review skill for native verification.

- Prefer exact MPNs available directly from JLCPCB with explicit Standard SMT
  support. Prefer Basic or Preferred parts when electrically and mechanically
  equivalent. Check stock including attrition at quotation. Treat consignment
  and Global Sourcing as exceptions. Check manufacturer land patterns,
  polarity, package dimensions, thermal requirements and placement orientation.
- Prefer SMD lands at least 0.25 × 0.25 mm, IC pitch at least 0.35 mm and
  BGA pitch at least 0.30 mm. Keep 0.20 mm routing and clearance. Only U3
  pad pairs may use 0.15 mm pending fab confirmation. Keep continuous GND planes
  on layers 2 and 5, capped filled vias in pad and 1 oz copper.
  Require 0.20 mm plated component rings and 0.30 mm inner drill-to-copper
  clearance for plated component holes. Preserve the 0.15 mm silk clearance,
  1 mm text height and 0.15 mm stroke.
- Review component spacing, paste, mask webs, panel clearance, fiducials,
  tooling, connector access and X-ray coverage. Use a carrier at least
  70 × 70 mm for Standard assembly. Keep the 65 × 55 mm finished outline.
- Run verify.py after ECAD edits. For requested quotation builds, refresh
  jlc_stock.py and run quote.py. Inspect DFM.txt and document exceptions in
  JLCPCB.md. Keep unresolved exceptions on quote-only hold. Do not silently
  resize manufacturer lands or waive a check to gain a pass.
