"""Generate SolidCraft recipes. Picks track the nominal dimensions on each build."""

import json
from pathlib import Path

root = Path(__file__).resolve().parent
(root / "solidcraft").mkdir(exist_ok=True)
steps = []


def op(cmd, name, **kw):
    steps.append(dict(command="solid." + cmd, params=dict(name=name, **kw)))


def blank(x, y, z, c):
    op("box", "Blank", length=x, width=y, height=z, center=c, body_name="Part")


def corners(x, y, z, r):
    op(
        "fillet",
        "Corners",
        edges=[[i + x + "/2", j + y + "/2", z] for i in ("", "-") for j in ("", "-")],
        radius=r,
    )


def holes(t):
    for i, x in enumerate(("hx", "-hx")):
        for j, y in enumerate(("hy", "-hy")):
            op(
                "cylinder",
                f"Mount{i}{j}",
                diameter="board_hole",
                base=[x, "(" + y + ")+board_dy" if t == "body_tray" else y, -1],
                height=t + "+2 mm",
                operation="cut",
            )


def save(part, keys, derived=()):
    recipe = dict(part=part, params=keys.split(), derived=derived, steps=steps)
    if part == "AFRCGauge":
        recipe["gaps"] = [
            dict(
                name="Ear ligament",
                value="(afrc_ear_pitch-board_hole-afrc_length)/2-afrc_slip",
                min="afrc_slip",
            )
        ]
    if part == "FemurPlate":
        recipe["gaps"] = [
            dict(
                name="Seat ligament", value="(leg_width-leg_seat)/2", min="leg_cheek/2"
            )
        ]
    (root / "solidcraft" / (part + ".json")).write_text(json.dumps(recipe, indent=2))
    steps.clear()


blank("body_cap_x", "body_cap_y", "body_lid", [0, 0, "body_lid/2"])
corners("body_cap_x", "body_cap_y", "body_lid/2", "body_cap_r")
op("fillet", "Dome", edges=[[0, "body_cap_y/2", "body_lid"]], radius="body_crown")
op("shell", "OpenBase", faces=[[0, 0, 0]], thickness="body_wall")
for i in range(-1, 2):
    op(
        "cylinder",
        f"LegArch{i + 1}",
        radius="body_scallop_r",
        base=[
            "-body_cap_x",
            f"{i}*body_scallop_pitch",
            "body_scallop_h-body_scallop_r",
        ],
        axis=[1, 0, 0],
        height="2*body_cap_x",
        operation="cut",
    )
for name, side, w, h, z in [
    ("Display", "-", "body_window_x", "body_window_z", "body_eye_z"),
    ("USB", "", "body_port_x", "body_port_z", "body_port_z/2-1 mm"),
]:
    op(
        "box",
        name,
        length=w,
        width="body_wall*4",
        height=h,
        center=[0 if side else "board_usb_x-board_x/2", side + "body_cap_y/2", z],
        operation="cut",
    )
save(
    "Canopy",
    "body.cap_x body.cap_y body.lid body.cap_r body.scallop_r body.scallop_h body.scallop_pitch body.crown body.wall body.window_x body.window_z body.eye_z body.port_x body.port_z board.usb_x board.x",
)
# Passive mitten, with a round bite between its two lobes.
blank("arm_claw", "arm_claw", "arm_depth", [0, 0, "arm_depth/2"])
for name, y, radius in [
    ("Palm", "-arm_claw/2", "arm_claw/2-0.1 mm"),
    ("Fingers", "arm_claw/2", "arm_jaw"),
]:
    op(
        "fillet",
        name,
        edges=[[x, y, "arm_depth/2"] for x in ("arm_claw/2", "-arm_claw/2")],
        radius=radius,
    )
op(
    "cylinder",
    "Pincer",
    radius="arm_jaw",
    base=[0, "arm_claw/2", -1],
    height="arm_depth+2 mm",
    operation="cut",
)
op(
    "fillet",
    "Tips",
    edges=[[x, "arm_claw/2", "arm_depth/2"] for x in ("arm_jaw", "-arm_jaw")],
    radius="arm_jaw/2",
)
op(
    "fillet",
    "SoftEdges",
    edges=[[0, "-arm_claw/2", z] for z in (0, "arm_depth")],
    radius="arm_rounding",
)
save("Mitten", "arm.claw arm.jaw arm.depth arm.rounding")
op(
    "cylinder",
    "Bud",
    radius="body_tip_r",
    base=[0, 0, "body_feel_h-body_tip_r"],
    height="2*body_tip_r",
    operation="new",
    body_name="Part",
)
op(
    "fillet",
    "RoundBud",
    edges=[
        ["body_tip_r", 0, z]
        for z in ("body_feel_h-body_tip_r", "body_feel_h+body_tip_r")
    ],
    radius="body_tip_r-0.1 mm",
)
op(
    "cylinder",
    "Stem",
    radius="body_feel_r",
    base=[0, 0, 0],
    height="body_feel_h",
    operation="join",
)
save("Feeler", "body.feel_h body.feel_r body.tip_r")
mounts = [["hx", "board_x/2-board_inset"], ["hy", "board_y/2-board_inset"]]
keys = "board.x board.y board.inset board.hole "
blank("board_x", "board_y", "board_height", [0, 0, "board_height/2"])
holes("board_height")
save("Mainboard", keys + "board.height", mounts)
blank("body_x", "body_y", "body_tray", [0, 0, "body_tray/2"])
corners("body_x", "body_y", "body_tray/2", "body_corner")
op("fillet", "LowerRim", edges=[[0, "body_y/2", 0]], radius="body_lip")
op("shell", "OpenTop", faces=[[0, 0, "body_tray"]], thickness="body_wall")
holes("body_tray")
save(
    "Belly",
    keys + "board.dy body.x body.y body.tray body.corner body.lip body.wall",
    mounts,
)
for link in ["coxa", "femur"]:
    L = "leg_" + link
    blank("span", "leg_width", "leg_cheek", [0, 0, "leg_cheek/2"])
    corners("span", "leg_width", "leg_cheek/2", "leg_width/2-0.1 mm")
    for sign, name in [("-", "Inner"), ("", "Outer")]:
        op(
            "cylinder",
            name,
            diameter="leg_seat" if link == "femur" else "leg_bore",
            base=[sign + L + "/2", 0, -1],
            height="leg_cheek+2 mm",
            operation="cut",
        )
    save(
        link.title() + "Plate",
        "leg." + link + " leg.width leg.cheek leg.seat leg.bore",
        [["span", L + "+leg_width"]],
    )
# Tibia side blade, aligned from knee towards the floor along local +X.
blank("blade", "leg_width", "leg_web", ["blade/2-leg_width/2", 0, "leg_web/2"])
op(
    "fillet",
    "RoundEnds",
    edges=[
        [x, y, "leg_web/2"]
        for x in ("-leg_width/2", "leg_tibia-leg_toe")
        for y in ("leg_width/2", "-leg_width/2")
    ],
    radius="leg_width/2-0.1 mm",
)
op(
    "cylinder",
    "HornPilot",
    diameter="leg_blade_bore",
    base=[0, 0, -1],
    height="leg_web+2 mm",
    operation="cut",
)
save(
    "Tibia",
    "leg.tibia leg.toe leg.width leg.web leg.blade_bore",
    [["blade", "leg_tibia-leg_toe+leg_width/2"]],
)
blank("cx", "cy", "afrc_plate", [0, 0, "afrc_plate/2"])
corners("cx", "cy", "afrc_plate/2", "afrc_margin")
op(
    "box",
    "CaseWindow",
    length="afrc_length+2*afrc_slip",
    width="afrc_width+2*afrc_slip",
    height="afrc_plate+2 mm",
    center=[0, 0, "afrc_plate/2"],
    operation="cut",
)
for i, s in enumerate(("", "-")):
    op(
        "cylinder",
        "Tab" + str(i),
        diameter="board_hole",
        height="afrc_plate+2 mm",
        base=[s + "afrc_ear_pitch/2", 0, -1],
        operation="cut",
    )
save(
    "AFRCGauge",
    "afrc.length afrc.width afrc.plate afrc.ear_span afrc.ear_pitch afrc.slip afrc.margin board.hole",
    [
        ["cx", "afrc_ear_span+2*afrc_margin"],
        ["cy", "afrc_width+2*afrc_slip+2*afrc_margin"],
    ],
)
# Bond between the leg cheeks. A continuous tie keeps the two bearings parallel.
blank("print_tie_width", "leg_gap", "print_tie_height", [0, 0, "print_tie_height/2"])
save("ThighTie", "print.tie_width leg.gap print.tie_height")
# Flat AFRC tab cleats, pilot along the screw axis. Print with this face up.
for name, height, datum, cleat_keys in [
    (
        "UpperCleat",
        "leg_yaw_z-afrc_height/2+afrc_overall+leg_axial_clearance-leg_tibia-afrc_offset_est-print_ear_gap",
        "(afrc_ear_pitch-afrc_length)/2-print_ear_gap",
        "leg.yaw_z afrc.height afrc.overall leg.axial_clearance ",
    ),
    (
        "LowerCleat",
        "leg_tibia-afrc_length+afrc_offset_est-2*leg_toe-print_ear_gap",
        "cleat_height-(afrc_ear_pitch-afrc_length)/2+print_ear_gap",
        "leg.toe ",
    ),
]:
    blank("afrc_width", "cleat_height", "print_tab_depth", [0, 0, "print_tab_depth/2"])
    op(
        "cylinder",
        "EarPilot",
        diameter="print_pilot",
        base=[0, "-cleat_height/2+" + datum, -1],
        height="print_tab_depth+2 mm",
        operation="cut",
    )
    if name == "UpperCleat":
        op(
            "cylinder",
            "BridgePilot",
            diameter="print_m2_pilot",
            axis=[0, -1, 0],
            base=[0, "cleat_height/2", "afrc_seat_z-afrc_overall/2"],
            height="print_pilot_depth",
            operation="cut",
        )
        cleat_keys += "print.m2_pilot afrc.seat_z print.pilot_depth "
    save(
        name,
        cleat_keys
        + "leg.tibia afrc.length afrc.offset_est afrc.ear_pitch afrc.width print.pilot print.ear_gap print.tab_depth",
        [["cleat_height", height]],
    )
blank("body_frame_x", "body_frame_y", "body_frame_t", [0, 0, "body_frame_t/2"])
corners("body_frame_x", "body_frame_y", "body_frame_t/2", "body_frame_r")
op(
    "box",
    "PouchOpening",
    length="pack_x+body_wall*2",
    width="pack_y+body_wall*2",
    height="body_frame_t+2 mm",
    center=[0, "pack_dy", "body_frame_t/2"],
    operation="cut",
)
for i, x in enumerate(("hx", "-hx")):
    for j, y in enumerate(("hy", "-hy")):
        op(
            "cylinder",
            f"Mount{i}{j}",
            diameter="board_hole",
            base=[x, "(" + y + ")+board_dy", -1],
            height="body_frame_t+2 mm",
            operation="cut",
        )
save(
    "Frame",
    keys
    + "board.dy body.frame_x body.frame_y body.frame_t body.frame_r body.wall pack.x pack.y pack.dy",
    mounts,
)

# A single rounded corner locates the smallest trial seat and pilot.
blank("leg_width*3", "leg_width*2", "leg_cheek", [0, 0, "leg_cheek/2"])
op(
    "fillet",
    "Index",
    edges=[["-leg_width*1.5", "-leg_width", "leg_cheek/2"]],
    radius="leg_width/3",
)
for ix, delta in enumerate(("-print_fit_step", "", "+print_fit_step")):
    for label, diameter, y in (
        ("Bearing", "leg_seat", "-leg_width/2"),
        ("Pilot", "print_pilot", "leg_width/2"),
    ):
        op(
            "cylinder",
            f"{label}{ix}",
            diameter=diameter + delta,
            base=[f"{ix - 1}*leg_width", y, -1],
            height="leg_cheek+2 mm",
            operation="cut",
        )
save("FitCoupon", "leg.width leg.cheek leg.seat print.pilot print.fit_step")

# Neutral proof fixture. Through bolts replace the bearing assemblies.
blank("board_x", "board_y", "board_height", [0, 0, "board_height/2"])
holes("board_height")
for i in [-1, 1]:
    for j in [-1, 1]:
        op(
            "box",
            f"Strap{i + 1}{j + 1}",
            length="print_deck_slot",
            width="print_deck_slot_length",
            height="board_height+2 mm",
            center=[
                f"{i}*print_deck_slot_x",
                f"{j}*print_deck_slot_y",
                "board_height/2",
            ],
            operation="cut",
        )
save(
    "LoadDeck",
    "board.x board.y board.inset board.hole board.height print.deck_slot print.deck_slot_length print.deck_slot_x print.deck_slot_y",
    mounts,
)
op(
    "cylinder",
    "Stand",
    diameter="print_spacer_od",
    base=[0, 0, 0],
    height="spacer",
    operation="new",
    body_name="Part",
)
op(
    "cylinder",
    "Clearance",
    diameter="print_post_bore",
    base=[0, 0, -1],
    height="spacer+2 mm",
    operation="cut",
)
save(
    "DeckPost",
    "board.z body.floor body.tray print.spacer_od print.post_bore",
    [["spacer", "board_z-body_floor-body_tray"]],
)
blank("leg_femur+leg_width", "leg_width", "leg_cheek", [0, 0, "leg_cheek/2"])
corners("span", "leg_width", "leg_cheek/2", "leg_width/2-0.1 mm")
op(
    "cylinder",
    "BladeLand",
    diameter="print_stub_width",
    base=["leg_femur/2", 0, "leg_cheek"],
    height="land",
    operation="join",
)
for label, x in [("Hip", "-leg_femur/2"), ("Knee", "leg_femur/2")]:
    op(
        "cylinder",
        label,
        diameter="print_post_bore",
        base=[x, 0, -1],
        height="leg_cheek+land+2 mm",
        operation="cut",
    )
save(
    "LockCheek",
    "leg.femur leg.width leg.cheek leg.gap leg.web afrc.overall leg.axial_clearance print.stub_width print.post_bore",
    [
        ["span", "leg_femur+leg_width"],
        ["land", "(leg_gap-afrc_overall)/2-leg_axial_clearance-leg_web"],
    ],
)
