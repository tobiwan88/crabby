"""Generate the German A4 / FACE C dry-fit guide from the CAD-checked ERP BOM."""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "track-a-cad/out/manual"
sys.path.insert(0, str(ROOT / ".agents/skills/assembly-instructions/scripts"))
import manual_kit as kit  # noqa: E402

theme = kit.Theme(
    lang="de",
    font_link="",
    storage_key="crabby-a4-c-v4",
    labels={"done": "Geprüft", "per_side": "bauen"},
)
style = (
    kit.base_style(theme)
    + """
.parts i{height:54px}.parts img{height:54px}.chapter{font-size:26px}
.halts a{font-size:14px}.halts svg{width:24px;height:24px}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:left;padding:8px;border-bottom:1px solid #ccc}
tr{break-inside:avoid;scroll-margin-top:70px}tr:target{background:#ffde87}
small{display:block;color:#575062}td img{width:56px;height:42px;object-fit:contain}
.parts span{max-width:104px}.tools-page ul{columns:2;list-style:none;padding:0}.tools-page li{break-inside:avoid;display:flex;gap:8px;align-items:center}
.tools-page li img{width:44px;height:34px;object-fit:contain}.tools-page .frames figure{grid-column:auto!important}.tools-page figure>img{height:230px}.parts img{height:54px}.twice small{color:white}
@media print{.cover{grid-template-columns:1fr}.cover>img{max-height:105mm;order:-1}
.step header strong{font-size:44px}.step header{margin-bottom:6px}.step h3{font-size:19px}
.parts{gap:4px 10px;padding:5px;margin-bottom:8px}.parts i,.parts img{height:38px;width:86px;font-size:11px}
.parts b,.warn li,figcaption,.stop{font-size:14px}.tools-page{height:277mm;break-after:page;overflow:hidden;padding:0}.tools-page figure>img{height:44mm;flex:none}.tools-page li{font-size:11px}.tools-page li img{width:32px;height:24px}
.frames{gap:7px}.step footer{margin-top:5px}
figcaption{padding:4px}.stop{padding:5px;margin-bottom:5px}.icon{width:24px;height:24px}
td,th{font-size:10px;padding:4px}.sheet{padding:0}.parts span{font-size:10px}}
"""
)
steps = json.loads((ROOT / "config/build.json").read_text())["steps"]
frames = json.loads(Path(__file__).with_name("lego_frames.json").read_text())
with (OUT.parent / "erp/BOM.csv").open() as f:
    bom = {r["ERP"]: r for r in csv.DictReader(f)}
screws = {k: v["Model"] for k, v in bom.items() if v["Name"].startswith("Screw ")}
pages = {}


def svg(body, box):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" font-family="sans-serif" '
        f'font-weight="bold" fill="#22182c">{body}</svg>'
    )


for k, m in screws.items():
    label = m.replace(" plastic", "").replace(" pan", " · Flachkopf").replace(" 90 deg", " · Senkkopf")
    head = "M10 5h22L27 21H15Z" if "90 deg" in m else "M10 9q11-8 22 0v12H10Z"
    pages[f"img/{k}.svg"] = svg(
        f'<path fill="#ffb703" stroke="#22182c" stroke-width="3" d="{head} M32 12h50l7 6-7 6H32Z M45 13l-6 12m16-12-6 12m16-12-6 12m16-12-6 12"/>'
        f'<text x="55" y="54" text-anchor="middle" font-size="12">{label}</text>',
        "0 0 110 64",
    )


def photo(k):
    """One picture per ERP number: rendered from CAD, else a labelled drawing."""
    if k in screws:
        return f"img/{k}.svg"
    if (OUT / f"img/thumb_{k}.png").is_file():
        return f"img/thumb_{k}.png"
    if k == "CR-6001":
        art = '<path fill="none" stroke="#0077e6" stroke-width="2" d="M22 14C45 2 65 50 88 34M22 20C45 8 65 56 88 40M22 26C45 14 65 62 88 46"/>' \
              '<path fill="#f3ebdd" stroke="#22182c" stroke-width="3" d="M4 8h18v24H4Z M88 28h18v24H88Z"/>'
    else:
        art = '<path fill="none" stroke="#22182c" stroke-width="2" stroke-dasharray="6 4" d="M12 6h86v34H12Z"/>' \
              '<text x="55" y="28" text-anchor="middle" font-size="11">ohne CAD</text>'
    pages[f"img/no-{k}.svg"] = svg(art + f'<text x="55" y="61" text-anchor="middle" font-size="9">{escape(name(k))}</text>', "0 0 110 64")
    return f"img/no-{k}.svg"


def name(k):
    return bom[k]["Name_DE"]


def parts(s):
    return list(s["parts"].items())


# Servo plugs: header row k carries pin 3k on J1 (robot left) and J2 (right). Row 1 is at the nose.
with (ROOT / "track-c-hw-fw/ecad-1s/pinout.csv").open() as f:
    pinout = {(r["Ref"], r["Pin"]): r["Net"] for r in csv.DictReader(f)}
LEG = {"F": "1", "M": "2", "R": "3"}
JOINT = {"C": "Dreh", "F": "Hüfte", "T": "Knie"}
rows = {}
for ref, side in (("J1", "L"), ("J2", "R")):
    rows[side] = []
    for row in range(1, 12):
        net = pinout[ref, str(3 * row)].removeprefix("S_")
        arm = net[1] == "_"
        label = f"A{side} " + {"Y": "Dreh", "P": "Heben"}[net[2]] if arm else f"{side}{LEG[net[1]]} {JOINT[net[3]]}"
        servo = side + ("Servo" + {"Y": "Yaw", "P": "Pitch"}[net[2]] if arm
                        else f"{net[1]}_Servo" + {"C": "Yaw", "F": "Hip", "T": "Knee"}[net[3]])
        rows[side].append((label, servo))
# The CAD harness must route each named servo to the same header row.
routed = {r["from"]: r["to"] for r in json.loads((OUT.parent / "harness.json").read_text())}
for side, entries in rows.items():
    for row, (label, servo) in enumerate(entries, 1):
        if routed.get(servo) != f"{side}JR{row:02d}":
            raise SystemExit(f"{servo}: harness goes to {routed.get(servo)}, pinout says {side}JR{row:02d}")


def plug_map():
    body = '<text x="280" y="22" text-anchor="middle" font-size="20">▲ VORNE (Display)</text>'
    for side, x, title, ref in (("L", 10, "LINKS", "J1"), ("R", 290, "RECHTS", "J2")):
        body += f'<text x="{x + 130}" y="50" text-anchor="middle" font-size="18">{title} · {ref}</text>'
        for row, (label, _) in enumerate(rows[side]):
            y = 62 + row * 30
            body += f'<rect x="{x}" y="{y}" width="260" height="28" rx="6" fill="{"#eaf3fc" if (row // 3) % 2 else "#fff3d0"}"/>'
            text_x, dots = (x + 8, x + 165) if side == "L" else (x + 122, x + 25)
            body += f'<text x="{text_x}" y="{y + 20}" font-size="17">{row + 1}. {label}</text>'
            # Ground on the outer edge, signal toward the middle of the board.
            order = ("G", "+", "S") if side == "L" else ("S", "+", "G")
            for i, pin in enumerate(order):
                color = {"G": "#22182c", "+": "#d7263d", "S": "#ffb703"}[pin]
                body += f'<circle cx="{dots + i * 30}" cy="{y + 14}" r="11" fill="{color}"/>' \
                        f'<text x="{dots + i * 30}" y="{y + 19}" text-anchor="middle" font-size="13" fill="{"#22182c" if pin == "S" else "white"}">{pin}</text>'
    body += '<text x="280" y="412" text-anchor="middle" font-size="15">S Signal · + Mitte · G Masse (braun/schwarz)</text>'
    return svg(body, "-52 0 612 420")


def bus_map():
    nets = [pinout["J7", str(i)] for i in range(1, 7)]
    names = [n.removeprefix("TOF_").replace("3V3_LOGIC", "3V3") for n in nets]
    body = '<text x="90" y="24" text-anchor="middle" font-size="18">Gesicht · J1</text>' \
           '<text x="430" y="24" text-anchor="middle" font-size="18">Hauptplatine · J7</text>'
    for i, pin in enumerate(names):
        y = 40 + i * 34
        color = ("#22182c", "#d7263d", "#ffb703", "#0077e6", "#00a859", "#ff5d8f")[i]
        body += f'<path d="M150 {y + 14}H370" stroke="{color}" stroke-width="6"/>'
        for x in (30, 370):
            body += f'<rect x="{x}" y="{y}" width="120" height="28" fill="#f3ebdd" stroke="#22182c" stroke-width="2"/>' \
                    f'<text x="{x + 60}" y="{y + 20}" text-anchor="middle" font-size="16">{i + 1} · {pin}</text>'
    return svg(body, "-20 -36 560 296")


steps_by_title = {s["title"].split(":")[0]: s["parts"] for s in steps}
slim = "Schraubendreher mit Schaft höchstens 3 mm."
# (frames, build.json step, title, stop, notes, how many to build)
horns = json.loads((ROOT / "config/crabby.json").read_text())["horn"]
unmeasured = "" if all(v["measured"] for k, v in horns.items() if k != "_") else "Hornmaße ungemessen. "
plan = [
    ("horns", None, "Servos zentrieren, erste Hörner", unmeasured + "Muster messen.",
     ["Jedes Servokabel sofort beschriften.", "Kniehorn: Beutel 2. Drehhorn: Beutel 5.",
      "Teile im Kasten werden in späteren Beuteln verbaut."], 1),
    ("shins", "Shins", "Schienbein", unmeasured + "Erst Musterbein prüfen.",
     [slim, "Teilekasten zeigt Mengen je Bein.", "Kniehorn: Arm quer zum Schienbein nach innen."], 6),
    ("brackets", "Hip brackets", "Hüftbrücke", "Servolasche am Muster prüfen.",
     ["Servo bündig gegen den Anschlag drücken.", slim], 6),
    ("legs", "Legs", "Oberschenkel", unmeasured + "Erst Hornlehre prüfen.",
     ["Beide Hornarme zeigen zur Schenkelmitte.", "Erstes Bein prüfen, dann fünf weitere."], 6),
    ("chassis", "Chassis", "Drehservos und Beine", unmeasured + "Erst am Muster prüfen.",
     ["L1–L3 links und R1–R3 rechts, von vorne gezählt.", "Hornschraube greift in die Servowelle.", slim], 1),
    ("arms", "Arms", "Schultern und Scheren", unmeasured + "Armhörner am Muster prüfen.",
     ["L und R von unten ablesen.", "Unterarm-Tasche zeigt zum Servo.", "Zentralschraube liegt dem Servo bei.", slim], 1),
    ("pack", "Pack dummy and guard", "Akkufach", "Nur Attrappe. Akku bleibt getrennt.",
     ["Schalter und Temperaturfühler weglassen."], 1),
    ("cover", "Cover", "Haube, Display und Blende", "LED-Leitungen und Linsensitz noch ungeprüft.",
     ["Schraubendreherschaft ab 76 mm, höchstens 4,2 mm.", "Flex erst im Elektronik-Beutel anschließen.",
      "Fühler ohne Elektronik zur Probe einsetzen."], 1),
    ("electronics", "Electronics and face", "Gesicht und Platinen", "Flexlänge und Verriegelung vor Montage prüfen.",
     ["Flexkontakte von der Platine weg richten.", "Flex als U führen.", "Gesichtskabel erst in Beutel 10 stecken."], 1),
    ("cables", None, "Servokabel und Gesichtskabel", "Akku und USB getrennt lassen.",
     ["Reihe 1 liegt vorne beim Display.", "Signalader innen, Masse außen.",
      "Für J7 Haube dicht davor abstellen.",
      "J7 zu J1: Stift 1 auf 1."], 1),
    ("close", "Close", "Gehäuse schließen", "Erst nach Freigabe aller Baugruppen schließen.",
     ["Nur spannungsfrei prüfen. Kabel nicht klemmen."], 1),
]
extra = {"cables": [(plug_map(), "Stecker nach Karte aufstecken", {}), (bus_map(), "Stift 1 auf Stift 1", {})]}
hints = {"CR-3003": "M2×6, zum Horn passend", "CR-3011": "M2×10 Flachkopf", "CR-3009": "M2×10 Senkkopf"}
cards = []
for key, step, title, stop, notes, times in plan:
    batch = steps_by_title[step] if step else {}
    if any(n % times for n in batch.values()):
        raise SystemExit(f"{title}: quantities do not divide by {times}")
    card = dict(
        num=str(len(cards) + 1),
        title=title,
        stop=stop,
        frames=frames[key][:2] + extra[key][:1] + frames[key][2:] + extra[key][1:] if key in extra else frames[key],
        parts={k: n // times for k, n in batch.items()},
        total=batch,
        notes={k: hints.get(k, name(k)) for k in batch},
        warn=[("info", n) for n in notes],
    )
    if key == "horns":
        card["parts"] = {k: int(bom[k]["Qty"]) for k in ("CR-2001", "CR-2002", "CR-2003")}
        card["notes"] = {k: name(k) for k in card["parts"]}
    if times > 1:
        card["times"] = times
    cards.append(card)
issues = kit.lint_steps(cards, lambda c: list(c["total"].items()), fastener_prefixes=tuple(screws))
for c in cards:
    if not 1 <= len(c["frames"]) <= 5:
        issues.append(c["title"])
if unused := set(frames) - {p[0] for p in plan} - {"intro"}:
    issues.append(f"frames without a card: {unused}")
if issues:
    raise SystemExit(issues)
nav = '<div class="bar"><a href="index.html">CRABBY</a><a href="fit-check.html">Lehren</a><a href="parts.html">Teile</a>'
links = "".join(f'<a href="#step-{c["num"]}">{c["num"]}</a>' for c in cards)
halts = "".join(
    f'<a href="#step-{c["num"]}">{kit.icon("stop")} {c["num"]} · {c["stop"]}</a>'
    for c in cards
)
body = (
    nav
    + f'<nav>{links}</nav><output></output></div><main><section class="cover"><div><h1>Crabby</h1><b>A4 · FACE C &nbsp; / &nbsp; Montageprobe</b><h2>Stromlos lassen · Keine Betriebsfreigabe</h2><p>Kabelverläufe und Kreuzantrieb sind schematisch dargestellt.</p><a href="fit-check.html">Zuerst die Passungen prüfen ↗</a><div class="halts">{halts}</div><a class="go" href="#step-1">Zur Montageprobe →</a></div><img src="img/hero.png" alt="Crabby"></section>'
)
printed = "".join(
    f'<li><img src="{photo(k)}" alt=""><span>{r["Qty"]}× {k} {escape(name(k))}</span></li>'
    for k, r in bom.items() if r["Type"] == "print" and (k == "CR-1905" or not k.startswith("CR-19"))
)
body += (
    '<section class="cover tools-page" style="display:block"><h2>Werkzeug und Druckteile</h2><ul style="columns:1">'
    "<li>Servotester (versorgt nur das Servo)</li>"
    "<li>Kreuzschlitz-Schraubendreher: Schaft höchstens 3 mm, Länge mindestens 76 mm</li>"
    "<li>Gedruckte Lehren aus der <a href=\"fit-check.html\">Passprobe</a></li></ul>"
    f"<h3>Gedruckte Teile</h3><ul>{printed}</ul><h3>So greifen die Hörner</h3>"
    + (f'<p class="stop">{kit.icon("stop")}Hornmaße ungemessen. Vor dem Druck am Muster messen.</p>' if unmeasured else "")
    + '<div class="frames">'
    + "".join(f'<figure><img src="img/{n}.png" alt="{escape(t)}"><figcaption>{escape(t)}</figcaption></figure>'
              for n, t, _ in frames["intro"])
    + "</div></section>"
)
for c in cards:
    body += f'<h2 class="chapter">Beutel {c["num"]}</h2>' + kit.render_step_card(
        c, parts=parts(c), part_name_fn=name, part_image_fn=photo, theme=theme
    )
electronics = next(c["num"] for c in cards if c["title"] == "Gesicht und Platinen")
body = body.replace(
    "Flex erst im Elektronik-Beutel anschließen.",
    f'Flex erst in <a href="#step-{electronics}">Beutel {electronics}</a> anschließen.',
)
pages["index.html"] = kit.wrap_page(
    "Crabby · A4 / FACE C",
    style,
    body + "</main><dialog></dialog><script>" + kit.manual_script(theme) + "</script>",
    theme,
)
batches = (
    [("Lehren", steps[0]["parts"])]
    + [(f"Beutel {c['num']}", c["total"]) for c in cards if c["total"]]
    + [
        ("Prüfstand", steps_by_title["Bench fixture"]),
        ("Optionaler Kopf", steps_by_title["Head (optional)"]),
        ("Gesperrt · Nicht montieren", steps_by_title["On hold, not fitted in the dry fit"]),
    ]
)
packed = Counter()
for _, batch in batches:
    packed.update(batch)
required = Counter({k: int(r["Qty"]) for k, r in bom.items()})
if packed != required:
    raise SystemExit(f"Missing: {required - packed}, extra: {packed - required}")
sheet = (
    nav
    + '</div><main class="sheet"><h1>Teile · A4 / FACE C</h1><p>Preise, Packgrößen und Bestand offen. Bestellziel inklusive Reserve. Kreuzantrieb symbolisch.</p>'
)
for title, batch in batches:
    sheet += (
        f"<details open><summary>{title}</summary>"
        + " · ".join(f'<a href="#{k}">{n}× {k} {escape(name(k))}</a>' for k, n in batch.items())
        + "</details>"
    )
sheet += '<h2>Schraubenlehre · 100 % drucken</h2><div style="width:50mm;border:1px solid">50 mm</div>'
for k, m in screws.items():
    length = re.search(r"x(\d+)", m)[1]
    sheet += f'<div><span style="display:inline-block;width:{length}mm;background:#22182c;height:2mm"></span> {escape(name(k))} · {k}</div>'
sheet += "<p>Senkkopf mit Kopf messen, sonst ab Kopfunterseite.</p><h2>Gesamtbedarf</h2><table><thead><tr><th>Bild</th><th>ERP</th><th>Teil / Modell</th><th>Bedarf</th><th>Ziel</th><th>Quelle / Status</th></tr></thead>"
for k, r in bom.items():
    source = escape(r["Material"] or r["Supplier"] or "offen")
    kind = {"print": "Druck", "buy": "Kauf", "pcba": "Bestückt"}[r["Type"]]
    if r["URL"]:
        source = f'<a href="{escape(r["URL"])}">{source}</a>'
    sheet += f'<tr id="{k}"><td><img src="{photo(k)}" alt=""></td><td>{k}</td><td>{escape(name(k))}<small>{escape(r["Model"])}{" · " if r["Note_DE"] else ""}{escape(r["Note_DE"])}</small></td><td>{r["Qty"]}</td><td>{r["Order_qty"]}</td><td>{source} · {kind}</td></tr>'
pages["parts.html"] = kit.wrap_page(
    "Crabby · Teile", style, sheet + "</table></main>", theme
)
fit = (
    nav
    + '</div><main class="sheet"><h1>Passprobe · 00A / 00B</h1><img src="img/gauges.png" alt="Passlehren" style="max-height:48vh"><ol><li>Coupons in PETG und PLA drucken.</li><li>Länge prüfen · Sollmaß 60 mm.</li><li>Zapfen im mittleren PLA-Loch drehen.</li><li>Mittlere Sacklöcher verwenden (3,5 und 5,5 mm tief).</li><li>M1,6×4 zehnmal von Hand ein- und ausdrehen, 1 mm Abstand unter dem Kopf lassen. M2×10 ebenso, mit 5 mm Abstand.</li><li>Alle Servotypen mit Originalstecker einpassen.</li><li>Jedes mitgelieferte Horn in seine Tasche der Hornlehre legen (H Hüfte, Y Drehen, K Knie, A Arm). Nabe und Arm müssen ohne Zwang und ohne spürbares Spiel sitzen. Sonst Hornmaße messen und in der Konstruktion eintragen.</li></ol><p class="stop">Bei Rissen, Spiel oder Klemmen stoppen.</p><a href="index.html#step-1">Weiter zum Musterbein →</a></main>'
)
pages["fit-check.html"] = kit.wrap_page("Crabby · Passprobe", style, fit, theme)
parser = argparse.ArgumentParser()
parser.add_argument("--check", action="store_true")
check = parser.parse_args().check
icons = {k: pages.pop(k) for k in list(pages) if k.endswith(".svg")}
for batch in (icons, pages):
    errors = kit.check_or_write(batch, OUT, check_only=check)
    if errors:
        raise SystemExit(errors)
print(OUT / "index.html")
