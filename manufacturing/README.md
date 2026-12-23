# Manufacturing

**A4 is ready to order as two bench samples.** Order FACE C only together with the Winstar display it is made for. FACE D stays on hold until its panel is identified. No battery, series production or powered robot is released here. Never combine revisions.

## Build the packages

Only this documentation is in git. Commit the design first, because the A4 rear legend carries the commit. With KiCad 10, `kicad-cli` on `PATH` and `$PY` set to KiCad Python, from the repository root:

```sh
(cd track-c-hw-fw/ecad-1s && python3 jlc_stock.py && python3 quote.py)     # A4
(cd track-c-hw-fw/ecad-face && python3 jlc_stock.py && $PY export_jlc.py)  # FACE C
python3 scripts/check_jlc.py    # packages against the KiCad sources
python3 scripts/order.py        # ORDER.txt: form options, part tiers, estimate
```

`order.py` refuses stock data older than a week, parts without 20 pieces of headroom and builds from uncommitted files.

## Place the order

1. Upload `Gerber.zip`, set the options from `ORDER.txt` and paste its remark.
2. Turn on PCB assembly, **Standard**, and add `BOM.csv` and `CPL.csv`. No line may be missing or replaced. Leave J1, J2, J4 and J6 unassembled.
3. Check rotation and polarity against the [A4 table](../track-c-hw-fw/ecad-1s/JLCPCB.md#top-placement-approval) or the [FACE list](../track-c-hw-fw/ecad-face/JLCPCB.md).
4. Keep both confirmation options on. Approve the production file and the placement picture only if the rails clear the USB socket, the antenna, J1 and J2 of FACE, and the via fill is confirmed.

## Open after delivery

- **A4:** run the [bench procedure](../track-c-hw-fw/ecad-1s/BUILD.md) on a current-limited supply. Rail steps, charge inhibit, cutoff and temperatures are only simulated so far. No real cell before that.
- **FACE C:** the [Winstar panel](https://media.digikey.com/pdf/Data%20Sheets/Winstar%20Display%20PDFs/WEO012864DWPP3N00F00.pdf) tail and the socket overlap only partly in width tolerance. Measure the tail before inserting it. Check 3V0 at J2.9, 3V6 at J2.6 and the cable from J7 to J1 1:1 before power.
