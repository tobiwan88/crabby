# Crabby · Orderliste (Stand 2026-12-16)

Zusammengestellt aus `docs/system-bom.csv`, `docs/servos.md`, `docs/ASSEMBLY.md`, `docs/stock-packs.md`, den JLCPCB-Paketen und `track-c-hw-fw/ecad-1s/bench-bom.csv`. Preise und Lagerbestand sind Snapshots der Doku, vor dem Kauf prüfen. Mengen mit Reserve (+) sind Vorschläge, nicht aus der Doku.

**Update 19.12.2026 · [FACE D](../track-c-hw-fw/ecad-face-d/README.md)** ersetzt beim Lötflex die unten aufgeführte Rev C. Für zwei Muster zwei OLEDs gemäß Zeichnung (24,74 × 16,90 mm, 30 Kontakte, 0,70 mm Raster, Flex 13,76 mm) einplanen. Winstar und ZIF entfallen. R14 bleibt bis zur Klärung von IREF offen. Nur [D-Daten](../manufacturing/JLCPCB-FACE-D-HOLD) zur Angebotsanfrage verwenden.

## 1. JLCPCB (PCBA, Standard PCBA)

**[Fertigung gesperrt](../manufacturing/README.md)**. Nur DFM-Angebot einholen. Die getrennten OLED-Versorgungen der Rev C müssen am Erstmuster gemessen werden. Für A3-U7 (TPS22990DMLT, C2653782) waren am 16.12.2026 nur zwei Stück gelistet. Vor Bestellung Bedarf inklusive Bestückungsverlusten bestätigen lassen.

| Paket | Inhalt | Menge | Hinweis |
|---|---|---|---|
| `manufacturing/JLCPCB-A3/` (Gerber.zip, BOM.csv, CPL.csv) | Hauptplatine Rev A3, 65 × 55 × 1.6 mm, 6 Lagen, nur Top | 2 bestückt (Mindestmenge PCB beachten) | 39 SMT-Codes, 105 Platzierungen je Board, alle laut Snapshot 2026-12-16 im Lager. ESP32-S3 und IMU: Standard PCBA mit X-ray. Lagerbestand beim Bestellen neu prüfen |
| `manufacturing/JLCPCB-FACE/` (+ SHA256SUMS) | Faceboard Rev C, 36 × 24 × 1.6 mm, 4 Lagen | 2 bestückt (+ Reserve) | JLC bestückt vorne J2 (C19273955), U1, C4–C7 und FB1, hinten 36 Positionen. OLED separat einstecken |

Von Hand nach der Bestückung auf der Hauptplatine (BOM-Status HOLD): J1/J2 Servo-Pfostenleisten, J3 USB-C Schirm-Stakes, J4 XT30 (für A3-Bench stattdessen Kabelpaar), J6 Schalter + NTC.

## 2. Aktoren

| Teil | Menge (Bedarf) | Vorschlag | Quelle / Preis | Offen |
|---|---:|---:|---|---|
| AFRC D1708MG, JR-Kabel 150 mm (Hüfte + Yaw) | 12 | 14 | [AFRC direkt](https://www.hk-afrc.com/products/afrc-d1708mg-metal-gear-43g-micro-digital) $5.90 (1–4), $5.50 (ab 10) | Lieferung nach DE, Zoll, Preis pro Stück vs. „4PCS“ beim Checkout prüfen |
| BlueBird BMS-101DMG (Knie) | 6 | 7 | [Blue Bird](https://www.blue-bird-model.com/products_detail/65.htm) | Zuerst 1 Muster. Zahnzahl unbestätigt (19T) |
| EMAX ES9251 II (Arme) | 4 | 5 | [Hyperflight UK](https://www.hyperflight.co.uk/products.asp?code=EMAX-ES9251&name=emax-es9251-ii-submicro-servo-0-9kg-cm-0-08s-3-8g-8mm) | Nylongetriebe, nur Arme. Zuerst 1 Muster. UK-Versand/Zoll beachten |
| Original-Hörner und Schrauben zu jedem Servo | je Servo | – | liegen bei | Typen getrennt halten (28T / 19T / 15T) |
| MR52ZZ 2 × 5 × 2.5 Lager | 12 | 14 | – | |
| 2 mm Schulterstift mit Sicherung | 12 | 14 | – | Länge TBD |

Hinweis: `docs/system-bom.csv` führt noch 22 × D1708MG als Plan. `docs/servos.md` ist neuer: 12 D1708MG + 6 BMS-101DMG + 4 ES9251. Diese Liste folgt `servos.md`.

## 3. Strom

| Teil | Menge | Quelle | Hinweis |
|---|---:|---|---|
| Geschützter Li-Po 103450, 3.7 V, 2000 mAh, PH2.0 | 2 | [AliExpress 1005008820542535](https://de.aliexpress.com/item/1005008820542535.html) | Werkschutzschaltung Pflicht. Stecker/Polarität und Strombelastbarkeit am Muster prüfen |
| Semitec 103AT-2 NTC | 2 | [Digi-Key](https://www.digikey.de/en/products/detail/semitec-usa-corp/103AT-2/16579059) | |
| Schalter C&K 7101SYZBE | 2 | [Digi-Key](https://www.digikey.de/de/products/detail/c-k/7101SYZBE/13113) | |
| Pfostenleiste PRPC040SAAN-RC (optional) | 4 Stück (2 Streifen) | [Digi-Key](https://www.digikey.de/de/products/detail/sullins-connector-solutions/PRPC040SAAN-RC) | Je 40-polig auf 3 × 11 schneiden. Beim ersten Einschalten weglassen |
| Kabelpaar rot/schwarz 18 AWG, ≥ 6 A | 2 Paare | Elektronikhandel | Kein XT30 für A3-Bench |
| Litze 26 AWG, 2 verdrillte Paare je Board | ca. 1 m | Elektronikhandel | Schalter und Sensor getrennt entlasten |
| Wärmeleitendes, isolierendes Klebeband | 1 Rolle | Elektronikhandel | NTC aufs Testcoupon |
| Dielektrische Schutzfolie + Schaum | 1 Satz | – | Maße der THT-Enden und Pack-Aufquellung prüfen |

## 4. Display, Sensor, Kabel

| Teil | Menge | Hinweis |
|---|---:|---|
| [Winstar WEO012864DWPP3N00F00](https://www.digikey.com/en/products/detail/winstar-display/WEO012864DWPP3N00F00/20533249) | 2 (+1) | Nur 30-polig, 0,50 mm Raster und 40 mm Flex. [Passprobe an J2](../track-c-hw-fw/ecad-face/JLCPCB.md) vor Freigabe. Kein Löten |
| JST-SH 6p Kabel, beidseitig vorkonfektioniert (Face J1 → Main J7), 1.0 mm Raster | 2 | Pinbelegung J7: GND / 3V3 / SCL / SDA / INT / LPN. 1:1 nach Pinnummer durchmessen |

Nicht mehr bestellen: Pololu #3419 VL53L8CX-Breakout, das Faceboard ersetzt ihn (`docs/ASSEMBLY.md`). Auch den 4p-SH-Kabelsatz fürs OLED nicht, der Flex steckt direkt am Faceboard.

## 5. Schrauben und Kleinteile (aus `docs/ASSEMBLY.md`, geschätzt)

| Teil | Bedarf | Vorschlag |
|---|---:|---:|
| M1.6 Gewindeformschraube 4 mm | 56 | 100 |
| M1.6 Gewindeformschraube 3 mm | 2 | 20 |
| M1.6 × 6 Schraube (Handgelenk, geplant) | 2 | 10 |
| M2 × 6 Schraube | 14 (6 + 8) | 30 |
| M2 × 40 Schraube + Mutter | 16 | 30 |
| M2 × 4 Gewindeeinsatz (Heat-Set) | 6 | 20 |
| Bezel-Schrauben (M1.6 × 3) | siehe oben | – |

Zugehörige Doku nennt „Frame-Hardware M2 Schrauben-/Distanzsatz, Länge und Halterung TBD“. Vor dem Kauf gegen das CAD abgleichen.

## 6. Druck

Alle gedruckten Teile (Chassis, Canopy, Belly, Beine, Füße, Feeler, Mitten, Bezel). Material steht nicht in der Doku, die Masse rechnet mit 1.10 g/cm³. Vorschlag: 1 kg Filament plus Elastomer (TPU) für die Fußpads (Konzept). Erst eine Yaw-Station und den AFRCGauge drucken, bevor das ganze Chassis gedruckt wird.

## Reihenfolge

1. Zuerst die drei Servo-Muster (je 1 × D1708MG, BMS-101DMG, ES9251) und den Akku bestellen. Nach den Messungen (Ohrmaße, Wellenversatz, Kabel, Strom) entscheiden, ob die Serienmengen stimmen.
2. DFM-Angebote für A3 und FACE einholen, Musterpaar aus Display und Buchse prüfen und Bestand bestätigen. [Freigabepunkte](../manufacturing/README.md) vor Serienauftrag abarbeiten.
3. Digi-Key (NTC, Schalter, Pfostenleisten), OLED und Kleinteile in einem Rutsch.
4. Serienmengen Servos nach den Mustertests.
