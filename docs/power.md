# Crabby A3 · first power-up

**Use the in-house bench. No equipment purchase or live cell needed.** Follow the [A3 wiring guide](../track-c-hw-fw/ecad-1s/BUILD.md). Keep USB, servos, OLED and ToF sensor disconnected for the first checks.

1. **Power up.** Check polarity and continuity with power off (`F1` is an 8 A fuse on `VBAT_IN` to `VBAT`). Set a floating, current-limited supply to 3.8 V with independent overvoltage shutdown. Connect positive to J4.2 and negative to J4.1. J4.1 shares board and USB ground. Keep USB absent on source-only supplies. Start with RUN open and a low current limit. Check idle current before raising the limit for startup.
2. **Check the rails.** Close RUN and measure 5 V (`D1` SMAJ6.0A clamp) and 3.3 V (`U6` `AP63200WU-7` wide-VIN buck with `L3`, `3.273 V` nominal) relative to board ground. With no servos attached, lower the input slowly to check shutdown near 3.08 V. Expect automatic restart on recovery. If the board stays off, stop and check the simulator limit and rail voltages.
3. **Try a load.** Restore 3.8 V. Increase the in-house 5 V load in small steps and watch input current, both rails and temperatures at `U5`, `U6`, `L2` and `L3`. Stop for unexpected current, resets, rail drift or overheating. Remove the load and power down before connecting one supported, unloaded servo. Measure idle, start, hold and reversal before moving to one leg. Keep 25% current headroom.

**Before battery use**, verify fault cutoff, recovery, output overvoltage protection and temperatures under representative load using the [in-house bench procedure](../track-c-hw-fw/ecad-1s/BUILD.md). The 3.08 V check only tests normal low-voltage shutdown. Never hard-short the board. Choose a [protected 1S pack](stock-packs.md) against the measured loads.

**USB charging is a separate test.** Use an isolated source/sink simulator and verify `U4` (BQ24074RGTR) 445 mA charge current, 805 mA typ ILIM, `9.07 h` timer, `U9` (`TPS2553DBVR` `CHG_OUT -> HOLD` soft-start, ~730 mA limit, and reverse blocking) behavior and temperature cutoff before live charging. Keep USB unplugged on a source-only supply.
