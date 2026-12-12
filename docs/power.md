# Crabby A1 · single-cell power

Use the [1S project](../track-c-hw-fw/ecad-1s/README.md) and [bench build](../track-c-hw-fw/ecad-1s/BUILD.md). The design accepts one 3.7 V nominal, 4.20 V charge-target cell. The first prototypes run from an isolated current-limited simulator. The [candidate](stock-packs.md) is a packaging reference.

Run `python3 track-b-sim/power_1s.py` from the repository root. Start with one commanded axis and reserve 25% above the combined servo and logic estimate. The power model screens current, voltage sag and thermal sensitivity. Measure actual start, hold and reversal loads before any change in concurrency. Validate fast fault interruption and temperature limits before approving battery operation.
