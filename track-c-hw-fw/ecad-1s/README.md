# Crabby mainboard · Rev A4 · ESP32-S3 · 1S

**1S only**, 3.7 V nominal, 4.20 V charge target. Keep real cells disconnected. Bench qualification is open.

The design is [crabby.kicad_pro](crabby.kicad_pro). Connectivity and parts are in [pinout.csv](pinout.csv), [netlist.csv](netlist.csv), [bom.csv](bom.csv) and [testpoints.csv](testpoints.csv). [check.py](check.py) states the power and sensor contract.

- [Bench build and wiring](BUILD.md)
- [Factory questions and placement approval](JLCPCB.md)
- [Rules for design changes](AGENTS.md)

```sh
python3 verify.py                 # rules, netlist, pads, planes
python3 jlc_stock.py              # refresh stock snapshot
python3 quote.py                  # manufacturing/JLCPCB-A4
../../.venv/bin/python ir_drop.py                      # copper drop and via load
../../.venv/bin/python ../../track-b-sim/pcba_spice.py  # plug-in, inrush, boost loop, load steps
```

## Firmware notes

- Keep `PWM_OE` high until the PWM controller is initialised.
- `USB_PG_N` (GPIO7) and `CHG_N` (GPIO21) are open drain, active low. Enable the internal pull-ups and inhibit motion while either is low.
- Keep GPIO35–37 unused on N16R8.
- J8 (JST GH, 4 pins: GND, 5V, TX, RX) feeds the head module. UART on GPIO41 (out) and GPIO42 (in), 3.3 V. On a XIAO ESP32S3 Sense, TX goes to D7 and RX to D6. U10 limits it to about 0.8 A.

## Cell protection

U11 (BQ29700) and Q1 (two FETs) sit in the pack return. A pack without its own protection circuit is meant to work on J4 once the bench test has passed.

| Fault | Reacts at | After |
|---|---|---|
| Overcharge | 4.275 V | 1.25 s |
| Deep discharge | 2.80 V | 144 ms |
| Over-current | about 19 A, 11 A at worst | 20 ms |
| Hard short | F1 opens, U11 above about 75 A | F1 about 2 ms, U11 250 µs |

- J4.1 (`CELL_NEG`) is not `GND`. Joining them, also through a scope clip or a grounded supply, disables the protection.
- R64 lets U11 start without USB when a pack is plugged in. It also leaves a path below 2 mA after a cut-off. Unplug the pack for storage.
- After an over-current cut-off the board restarts by itself once the load is gone. After a deep-discharge cut-off it needs USB.

## Not provable in software

- Scope USB and battery plug-in: the protection values come from a simplified simulation.
- Measure OFF-state battery drain (C31, D5) and temperatures of U4, U5, U6 and L2.
- Trip and recover U11/Q1 on the simulator before a pack without its own protection is connected.
- Firmware cannot cut the servo rail.
