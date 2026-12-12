# Crabby stock pack screen • 12 December 2026

One or two ESP32 prototypes. Prioritize a finished RC pack. The custom pack RFQ is parked. The board and enclosure remain unchanged. Listings and stock are snapshots, shipping excluded. Dimensions in mm exclude cable routing unless stated.

| Pack and supplier | Nominal energy | Size, mass | Listed price / availability | Integration decision |
|---|---:|---|---|---|
| [Gens ace GEA3002S45JST](https://www.freakware.de/p/gens-ace-300-mah-7-4-v-2s1p-45c-lipo-akkupack-gea3002s45jst-a186652.htm) | 2S 2.22 Wh | 40 × 20 × 12, 18 g | €8.90 in stock | JST-XHR cell taps. Exclude from the full-load design with the stock JST-SYP output pending higher current evidence. |
| [Gens ace GEA4502S60XT3](https://www.freakware.de/p/gens-ace-adventure-450mah-2s1p-7-4v-60c-lipo-battery-xt30-gea4502s60xt3-a190644.htm?show_sn_div=false) | 2S 3.33 Wh | 43 × 23 × 13, 28 g | €10.90 in stock | XT30 matches J4. Zero nominal bay margin. [Manufacturer](https://gensace.de/de/products/gea4502s60xt3) calls it Non-G-Tech and also lists G-Tech-3P. Confirm actual tap pinout and clearance before specifying a charger. |
| [MyLipo 180 mAh 25C](https://www.lipo24.de/products/lipo-akku-180mah-11-1v-25c-50c-3s-jst) | 3S 2.00 Wh | 35 × 20 × 15, 21 g | €8.90, ambiguous stock | Closest 3S lead with XHR and red JST. Needs 2 mm more height plus tolerance, 4.5 A published continuous. Do not consume the growth gap. |
| [Robbe 7309](https://www.robbe.com/de/Produkte/RC-Elektronik/Antriebe/Akkus/Robbe-Modellsport-RO-POWER-ULTRA-HP-180MAH-11-1-VOLT-3S-Molex-1.25-Ultra-Micro/7309) | 3S 2.00 Wh | 39 × 20 × 12, 18 g | unavailable from Robbe | Nominal fit. Molex Ultra Micro, harness current unverified. |
| [GNB 300 mAh LiHV 30C](https://flyingfolk.com/produkt/gnb-gaoneng-battery-lipo-tiny-whoop-3s-300mah-xt30-fpv-racing-akku-hv/) | 3S 3.42 Wh | 65 × 19 × 12, 26 g | €14.49 in stock | XT30, 22 mm too long. Maximum 13.05 V. |
| [Eremit flat LiFePO4](https://www.eremit.de/p/12v-2ah-flacher-lifepo4-mit-bms) | 4S 25.6 Wh | 74 × 70 × 21, 200 g | €19.90 regular price | Has BMS, 6 A continuous. Even the bare footprint exceeds the PCB. 14.4 V charge target, adds 172 g over reference. |

## Charging and load decision

**First sample candidate — GEA4502S60XT3.** Confirm the actual 3-pin contact assignments, maximum installed and aged dimensions, cell-level protection circuit and temperature limits with Gens Ace. Require evidence for charge and discharge paths separately. No charging or battery operation is released.

The [300 mAh manufacturer listing](https://gensace.de/products/gens-ace-300mah-7-4v-45c-2s1p-lipo-battery-pack-with-jst-syp-plug) specifies JST-SYP. [JST rates the RCY family](https://www.jst-mfg.com/product/index.php?lang=2&series=521) at 3 A with 22 AWG. At 7.4 V open circuit and 120 mΩ path resistance the model gives 2.69 A pack current for three starts and 4.16 A for six. No separate pulse rating has been established. An adapter retains that constraint.

### Protection and charging design review

* [EU Batteries Regulation](https://eur-lex.europa.eu/eli/reg/2023/1542/oj/eng), Articles 12, 18–20 and 38. CE declares conformity with applicable requirements. Article 12 addresses stationary storage. A mark alone cannot establish that an RC pack contains a cutoff circuit. Request the exact pack specification, EU declaration, protection thresholds, trip delays, recovery behavior and tap schematic.
* [TI BQ25887 Rev B](https://www.ti.com/lit/ds/symlink/bq25887.pdf), pp. 30–31, 34, 37 and 39. The 2S boost charger supports balancing. The fast-charge setting defaults to 1.50 A, enabled by default subject to hardware and input conditions. The watchdog can restore the current setting. Precharge and termination each default to 150 mA and have a 50 mA minimum setting. Check termination against the chosen cell data. Require a hardware inhibit through reset and host failure, independent current limiting, cell temperature sensing, USB source qualification and a hardware charge/run interlock. The existing ESP32 rail turns off with the drive system. Resolve charger configuration power before layout.
* If the pack lacks documented protection, evaluate [TI BQ77307](https://www.ti.com/product/BQ77307) with external disconnect FETs for cell voltage, current, short circuit and temperature faults. Check low-side bypass paths through USB, charger, tap and signal grounds. A robot-side device cannot protect an unplugged pack or wiring upstream of its disconnect. A0-P omits the charging circuit.

The 300 mAh listing recommends 1C (0.30 A). At the existing 4.984 V target and assumed 85% efficiency a 5 A load needs 4.19 A at 7.0 V loaded, or 2.97 A at 9.9 V loaded. Include path losses, pulses and margin. A higher battery voltage does not increase U5's 5 A nameplate rating. A 3S trial requires revised cutoff, voltage sensing, charger, protection and buck thermal/ripple checks. R32/R33 present 3.13 V at 12.6 V, 3.24 V at 13.05 V and 3.57 V at 14.4 V. Do not connect any of these packs directly for initial testing. Use the [simulator qualification procedure](power.md).
