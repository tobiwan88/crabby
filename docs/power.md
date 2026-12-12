# Crabby A1 · first power-up

**Use the in-house bench. No equipment purchase or live cell needed.** Follow the [A1 wiring guide](../track-c-hw-fw/ecad-1s/BUILD.md). Keep USB and servos disconnected for the first checks.

1. **Power up.** Check polarity and continuity with power off. Set a floating, current-limited supply to 3.8 V with independent overvoltage shutdown. Connect positive to J4.2 and negative to J4.1. Never tie J4.1 to board ground or earth through test gear. Start with RUN open and a low current limit. Check idle current before raising the limit for startup.
2. **Check the rails.** Close RUN and measure 5 V and 3.3 V relative to board ground. With no servos attached, lower the input slowly to check shutdown near 3.08 V. Expect automatic restart on recovery. If protection stays off, use the [simulator recovery procedure](../track-c-hw-fw/ecad-1s/README.md#protection-and-rear-debug-access). Never bypass it.
3. **Try a load.** Restore 3.8 V. Increase the in-house 5 V load in small steps and watch input current, both rails and temperatures at U5, U6 and L2. Stop for unexpected current, resets, rail drift or overheating. Remove the load and power down before connecting one supported, unloaded servo. Measure idle, start, hold and reversal before moving to one leg. Keep 25% current headroom.

**Before battery use**, verify fault cutoff, recovery, output overvoltage protection and temperatures under representative load using the [in-house bench procedure](../track-c-hw-fw/ecad-1s/BUILD.md). The 3.08 V check only tests normal low-voltage shutdown. Never hard-short the board. Choose a [protected 1S pack](stock-packs.md) against the measured loads.

**USB charging is a separate test.** Use an isolated source/sink simulator and verify charge limits and temperature cutoff before live charging. Keep USB unplugged on a source-only supply.
