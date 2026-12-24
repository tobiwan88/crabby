# Manufacturing

**A4 is ready to order as two bench samples.** The display decides the face board: **FACE D** for the SSD1315 panel with a 0.70 mm solder tail, FACE C for the Winstar panel with a 0.50 mm plug-in tail. Check the [FACE D panel](../track-c-hw-fw/ecad-face-d/README.md#check-on-the-real-panel) before ordering it. No battery, series production or powered robot is released here. Never combine revisions.

## Build the packages

Only this documentation is in git. Commit the design first, because the A4 rear legend carries the commit. With KiCad 10, `kicad-cli` on `PATH` and `$PY` set to KiCad Python, from the repository root:

```sh
(cd track-c-hw-fw/ecad-1s && python3 jlc_stock.py && python3 quote.py)     # A4
(cd track-c-hw-fw/ecad-face-d && python3 ../ecad-face/jlc_stock.py . && $PY export_jlc.py)  # FACE D
python3 scripts/check_jlc.py FACE-D    # packages against the KiCad sources
$PY scripts/upload_set.py A4 FACE-D  # JLCPCB-UPLOAD: Gerbers with rails, BOM with DNP lines, CPL
python3 scripts/order.py A4 FACE-D     # ORDER.txt: form options, part tiers, estimate
```

For FACE C run `jlc_stock.py` and `export_jlc.py` in `ecad-face` and use `FACE`. `order.py` refuses stock data older than a week, parts without 20 pieces of headroom and builds from uncommitted files.

## Place the order

1. Upload the Gerber.zip from `JLCPCB-UPLOAD` and set the options from `ORDER.txt`. The form has no remark field, so rails and unfitted parts are in the files.
2. Turn on PCB assembly, **Standard**, and add `BOM.csv` and `CPL.csv`. No line may be missing or replaced. Set the DNP lines to *Do Not Place*: J1, J2, J4 and J6 of A4, J2 and R14 of FACE D. Buy the through-hole parts from [tht-order.csv](../track-c-hw-fw/ecad-1s/tht-order.csv) separately.
3. Check rotation and polarity against the [A4 table](../track-c-hw-fw/ecad-1s/JLCPCB.md#top-placement-approval) or the [FACE list](../track-c-hw-fw/ecad-face/JLCPCB.md).
4. Keep both confirmation options on. Approve the production file and the placement picture only if the rails clear the USB socket, the antenna, J1 and J2 of FACE, and the via fill is confirmed.

## Open after delivery

- **A4:** run the [bench procedure](../track-c-hw-fw/ecad-1s/BUILD.md) on a current-limited supply. Rail steps, charge inhibit, cutoff and temperatures are only simulated so far. No real cell before that.
- **FACE C:** the [Winstar panel](https://media.digikey.com/pdf/Data%20Sheets/Winstar%20Display%20PDFs/WEO012864DWPP3N00F00.pdf) tail and the socket overlap only partly in width tolerance. Measure the tail before inserting it. Check 3V0 at J2.9, 3V6 at J2.6 and the cable from J7 to J1 1:1 before power.
- **FACE D:** test the board without the panel first, then solder the tail by hand. The printed bezel and canopy for D are a fit study.
