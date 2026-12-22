# Crabby face board · Rev C

OLED glass (Winstar WEO012864DWPP3N00F00, ZIF) and VL53L8CX time-of-flight sensor behind the front canopy. One 6-pin JST-SH cable runs from J1 to mainboard J7, 1:1. **[Production hold](../../manufacturing/README.md).**

Connectivity and parts are in [pinout.csv](pinout.csv), [netlist.csv](netlist.csv), [bom.csv](bom.csv) and [availability.csv](availability.csv). Positions, outline and keep-outs are defined in [build_pcb.py](build_pcb.py). `crabby-face.ses` holds the reviewed routing.

With KiCad 10, `kicad-cli` on `PATH` and `$PY` set to KiCad Python:

```sh
python3 build_face.py && python3 export_tables.py && python3 jlc_stock.py
$PY build_pcb.py          # board from the reviewed routing
$PY export_jlc.py         # ERC, DRC, manufacturing/JLCPCB-FACE
```

## Findings that change the brief

1. **Use the connector-tail display only.** JLC fits J2 (Hong Cheng HC-FPC-0.5-30P-CSH20, C19273955). Insert the 30-way 0.50 mm tail after reflow. The 4 mm stiffener is at the specified minimum. Check width, contact wipe and retention against [the mating limits](JLCPCB.md).
2. **The VL53L8CX is not a 3.3 V logic part.** AVDD 3.3 V, CORE_1V8 1.8 V, IOVDD 1.2 or 1.8 V, absolute maximum 1.98 V (ST DS14161 Rev 12). The Faceboard therefore has a **1.8 V LDO and a 4-channel level translator** between the sensor and the 3.3 V connector. Its I²C address is 0x29.
3. **Rev C separates the OLED supplies.** U5 regulates logic to 3.0 V. U6 boosts the charge-pump supply to 3.6 V. Q1 connects the OLED to the shared I²C bus. See [first-article checks](JLCPCB.md).
4. **The active area is 1.76 mm above the glass centre.** Aperture and pixel proxies follow this offset. The glass pocket stays fixed.

See the [factory and first-article checks](JLCPCB.md).
