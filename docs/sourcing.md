# C.R.A.B.B.Y. · Sourcing and power review

**2026-12-11 · Engineering sample only.** Use the ESP32-S3-WROOM-1-N16R8 fallback and retain PCA9685 for the first layout. Keep Raytac AN54LM-P20B as the preferred Nordic investigation. These options require separate layouts. No inventory has been reserved.

## Assembly sourcing preference

Prefer exact MPNs available directly from JLCPCB for every new or replacement SMT part. Verify the JLC part code, package, land pattern and electrical limits before layout. Recheck quantities including attrition in the quote. Treat Global Sourcing and consignment as exceptions.

The [A3 stock check](../track-c-hw-fw/ecad-1s/availability.csv) covers all 39 SMT lines (`105` placements per board, `210` for two samples before attrition, checked `2026-12-13`). Check factory pack protection and use captive bench leads for the first samples.

## What can be built through JLCPCB

[Parts register](parts.csv) records the exact manufacturer part number, package, public stock status, assembly class and direct links for each candidate. The snapshot uses JLCPCB product-page availability and LCSC product-page inventory, retrieved separately. They do not represent the same stock pool. Recheck the [assembly BOM tool](https://jlcpcb.com/parts) against the final design and board quantity. Some pages can be cached. A catalogue match confirms identity, not footprint fit or an order allocation.

| Candidate | Evidence | Disposition |
|---|---|---|
| Nordic QFN52 | [JLC C54136989](https://jlcpcb.com/partdetail/C54136989) out of stock, [LCSC](https://www.lcsc.com/product-detail/C54136989.html) 0 | No stocked chip-down path confirmed. If revisited, use the exact Nordic reference stack, clock, matching network and keepout. Short range does not eliminate RF layout requirements. |
| Nordic module | [Nordic module directory](https://www.nordicsemi.com/Resources/Nordic-Partners/Third-party-modules) lists Raytac AN54LM-P20B, HJ-N54_SM_LM20B, ALMA-B216 and Ophelia-VI at 66 GPIO, Ezurio BL54LM20B 453-00671 at 40. | No exact stocked public JLC/LCSC match established for those five. This is an unconfirmed supply path, not evidence of zero worldwide stock. [Raytac](https://www.raytac.com/product/ins.php?index_id=186) offers samples and preliminary documentation through project registration. Obtain final drawings, certification IDs and integration conditions, MOQ and delivery date. |
| XIAO nRF54LM20B | [Nordic SDK board entry](https://nrfconnectdocs.nordicsemi.com/ncs/latest/zephyr/boards/seeed/xiao_nrf54lm20b/doc/index.html) lists 28 GPIO, USB, IMU and PMIC. | Exact stock and a plug-in drawing exposing the required signals through 2.54 mm headers remain unconfirmed. Verify accessible pins, power isolation and USB path first. |
| ESP32-S3 | [JLC C2913202](https://jlcpcb.com/partdetail/C2913202) in stock, [LCSC](https://www.lcsc.com/product-detail/C2913202.html) 26,864 | Quote **Standard PCBA, top only**. Both the module and [IMU](https://jlcpcb.com/partdetail/C967633) specify Standard Only with X-ray. |
| PCA9685 | [JLC C2678753](https://jlcpcb.com/partdetail/C2678753) PCA9685PW,118 (`605` in stock on `2026-12-13` snapshot). | Active A3 BOM line replacing low-stock `C92206`. Check live allocation at order time. |
| Power / protection / ToF (A3) | `U4` BQ24074RGTR (`C54313`), `U6` AP63200WU-7 (`C2071868`), `L3` SWPA4020S4R7MT (`C48427`), `U9` TPS2553DBVR (`C55266`), `D4` USBLC6-2SC6 (`C7519`), `F1` S1206-FA-8.0A (`C183158`), `D1` SMAJ6.0A (`C353434`), `D2` SS54 (`C22452`), `C22/C25` 220 µF 10 V (`C147767`), `J7` SM06B-SRSS-TB (`C160405`), plus consolidated resistor values (`2k`, `4k7`, `10k`, `22k`, `33k`, `68k`, `100k`). | All 39 SMT codes `InStock` on live JLCPCB snapshot (105 placements/board). |

For a Nordic consignment, request the JLC part number and assembly review before shipment. Obtain quantity including attrition, tape or tray requirements and a full landed quote. Allow for freight, customs documentation, duty and VAT. For the same code, JLC restricts mixing consigned and public stock. See [submission requirements](https://jlcpcb.com/help/article/important-note-before-you-consign-the-part-to-jlcpcb) and [consignment terms](https://jlcpcb.com/help/article/consignment-part-terms-conditions).

## Can the PWM chip go?

* [Nordic package table](https://docs.nordicsemi.com/r/bundle/ps_nrf54lm20a/page/overview.html-features_and_peripherals) gives **32 QFN52**, 40 CSP61 and 66 CSP98. Count 22 outputs + 2 shared I²C + IMU interrupt + battery ADC = **26**. A PDM pair and piezo bring this to 29, before any extra user controls or reserved pins. [USB has dedicated pins](https://academy.nordicsemi.com/courses/nrf54l-series-express-course/lessons/lesson-2-power-domains-event-system-and-gpio/topic/gpio-ports-and-pin-planning/). Check port ownership, analog capability, clocks and debug on the exact module.
* [Three PWM instances](https://docs.nordicsemi.com/r/bundle/ps_nrf54lm20a/page/chapters/memory.html-topic) × [four outputs](https://docs.nordicsemi.com/r/bundle/ps_nrf54lm20a/page/pwm.html) give 12 native channels. Direct drive is plausible even at 32 GPIO. Qualify a timer-driven sorted edge list with per-port masks on the RISC-V coprocessor before deleting PCA. Scope 22 dummy loads under simultaneous BLE, USB and display traffic. Require no starts during reset, no missed frames and jitter below the selected servo's measured deadband. Check 3.3 V recognition through 470 Ω at 5 V servo supply.
* On ESP use [PCA9685](https://cache.nxp.com/docs/en/data-sheet/PCA9685.pdf) at 3.3 V for 12 coxa/femur and 4 arm outputs. Pull OE high at reset. Use six [LEDC channels](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/ledc.html) for tibias with defined idle levels. OE only masks the PCA outputs. Verify startup, brownout and watchdog on both groups.

## Single-cell prototype

Use the [A3 bench assembly instructions](../track-c-hw-fw/ecad-1s/BUILD.md), [hand wiring list](../track-c-hw-fw/ecad-1s/bench-bom.csv) and [1S power screen](power.md). The parts register includes alternatives. The A3 assembly package defines the 105 fitted placements across 39 SMT codes. Check live availability at quotation.
