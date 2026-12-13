# Crabby A3 · protected 103450

Use the [AliExpress 103450](https://de.aliexpress.com/item/1005008820542535.html) for the mechanical design. The supplied description lists a 3.7 V, 2000 mAh (7.4 Wh) pouch, 4.2 V full, with a two-pin PH 2.0 plug and protection against overcharge, deep discharge, overcurrent and shorts. Keep the factory protection. No extra pack PCB is planned.

The [CAD](../config/crabby.json) assumes 50 × 34 × 10 mm **including protection** and uses 40 g as a provisional mass. The bay sits 5 mm aft of center. Measure a sample with wrapping, lead exit and protection before printing the final holder. Verify room for swelling and cable bends.

## Before powering the robot

- Compare measured sustained current and startup pulses from the [bench test](power.md) with the supplier's continuous and pulse ratings, protection trip current and delay. The listing gives none of these. Capacity alone does not establish a discharge rating.
- Verify polarity and current rating of the supplied leads and plug. [JST PH](https://order.jst-mfg.com/InternetShop/app/pdf_show?kbn=1&key=ePH-H.pdf) is rated 2 A with 24 AWG wire. The board's XT30 routing placeholder does not mate with PH. Keep the bench leads until the connection is resolved.
- At 445 mA charge current a full 2000 mAh charge takes at least 4.49 hours before taper and losses (805 mA typical USB ILIM). Verify [BQ24074RGTR](https://www.ti.com/lit/ds/symlink/bq24074.pdf) `9.07 h` safety timer behavior, termination, active-low `~CE` RUN interlock and temperature limits on the simulator. The two-wire pack candidate provides no dedicated temperature lead. Follow the [build guide](../track-c-hw-fw/ecad-1s/BUILD.md) before live charging.
