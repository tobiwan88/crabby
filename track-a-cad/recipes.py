"""Generate SolidCraft recipes. Picks track the nominal dimensions on each build."""

import json
from pathlib import Path

root = Path(__file__).resolve().parent
(root / "solidcraft").mkdir(exist_ok=True)
for old in (root / "solidcraft").glob("*.json"):
    old.unlink()  # drop recipes of parts that no longer exist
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


def save(part, keys, derived=(), gaps=None):
    recipe = dict(part=part, params=keys.split(), derived=derived, steps=steps)
    if gaps:
        recipe["gaps"] = gaps
    (root / "solidcraft" / (part + ".json")).write_text(json.dumps(recipe, indent=2))
    steps.clear()


blank("body_cap_x", "body_cap_y", "body_lid", [0, 0, "body_lid/2"])
corners("body_cap_x", "body_cap_y", "body_lid/2", "body_cap_r")
# 45 degree crown: the canopy prints upside down on its flat top without supports.
op("chamfer", "Crown", edges=[[0, "body_cap_y/2", "body_lid"]], distance="body_crown")
op("fillet", "CrownBlend", edges=[[0, "body_cap_y/2", "body_lid-body_crown"]], radius="body_crown_blend")
op("shell", "OpenBase", faces=[[0, 0, 0]], thickness="body_cap_wall")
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
    ("Display", "-", "body_window_x", "body_window_z", "body_eye_z+body_active_dz"),
    ("USB", "", "body_port_x", "body_port_z", "body_port_z/2-1 mm"),
]:
    op(
        "box",
        name,
        length=w,
        width="body_cap_wall*4",
        height=h,
        center=[0 if side else "board_usb_x-board_x/2", side + "body_cap_y/2", z],
        operation="cut",
    )
op(
    "box",
    "ToFWindow",
    length="tof_window_x",
    width="4*body_crown",  # the window top lies in the crown, behind the front face
    height="tof_window_z",
    center=[0, "-body_cap_y/2", "tof_z-body_floor-body_height+body_lid"],
    operation="cut",
)
save(
    "Canopy",
    "body.cap_x body.cap_y body.lid body.cap_r body.scallop_r body.scallop_h body.scallop_pitch body.crown body.crown_blend body.cap_wall body.window_x body.window_z body.eye_z body.active_dz body.port_x body.port_z board.usb_x board.x tof.window_x tof.window_z tof.z body.floor body.height",
    gaps=[
        dict(name="Display to ToF web", value="tof_z-body_floor-body_height+body_lid-tof_window_z/2-body_eye_z-body_active_dz-body_window_z/2", min="1.2 mm"),
    ],
)
# Asymmetric plump crab pincer: wider crusher outer lobe, smaller inner thumb, flat wrist face.
blank("arm_claw_width", "arm_claw", "arm_depth", [0, 0, "arm_depth/2"])
op(
    "fillet",
    "Palm",
    edges=[
        [x, "-arm_claw/2", "arm_depth/2"]
        for x in ("arm_claw_width/2", "-arm_claw_width/2")
    ],
    radius="arm_palm_r",
)
op(
    "fillet",
    "OuterFinger",
    edges=[["arm_claw_width/2", "arm_claw/2", "arm_depth/2"]],
    radius="arm_outer_r",
)
op(
    "fillet",
    "InnerThumb",
    edges=[["-arm_claw_width/2", "arm_claw/2", "arm_depth/2"]],
    radius="arm_thumb_r",
)
op(
    "cylinder",
    "Pincer",
    radius="arm_jaw",
    base=["-arm_thumb_offset", "arm_claw/2", -1],
    height="arm_depth+2 mm",
    operation="cut",
)
op(
    "fillet",
    "Tips",
    edges=[
        [x, "arm_claw/2", "arm_depth/2"]
        for x in ("-arm_thumb_offset+arm_jaw", "-arm_thumb_offset-arm_jaw")
    ],
    radius="arm_tip_r",
)
op(
    "fillet",
    "SoftFront",
    edges=[[0, "-arm_claw/2", "arm_depth"]],
    radius="arm_rounding",
)
op(
    "fillet",
    "SoftBack",
    edges=[[0, "-arm_claw/2", 0]],
    radius="arm_back_rounding",
)
save(
    "Mitten",
    "arm.claw arm.claw_width arm.jaw arm.thumb_offset arm.palm_r arm.outer_r arm.thumb_r arm.tip_r arm.depth arm.rounding arm.back_rounding",
)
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
        gaps=(
            [
                dict(
                    name="Seat ligament",
                    value="(leg_width-leg_seat)/2",
                    min="leg_cheek/2",
                )
            ]
            if link == "femur"
            else None
        ),
    )
# Femur cheek with its tie column printed in one piece. The column crosses the leg gap and ends in
# a tenon that sits in a pocket of the drive plate. One thread-forming M2x6 from outside cuts
# into the pilot in the column end. Plate frame: z=0 is the gap-side face, column runs to -z.
_col = "leg_gap+pivot_cap_room+print_tenon"
blank("span", "leg_width", "leg_cheek", [0, 0, "leg_cheek/2"])
corners("span", "leg_width", "leg_cheek/2", "leg_width/2-0.1 mm")
for sign, name in [("-", "Inner"), ("", "Outer")]:
    op("cylinder", name, diameter="leg_seat", base=[sign + "leg_femur/2", 0, -1],
       height="leg_cheek+2 mm", operation="cut")
op("chamfer", "BedEdges", edges=[[f"{sign}leg_femur/2+leg_seat/2", 0, "leg_cheek"] for sign in ("-", "")],
   distance="pivot_bed_chamfer")  # the squeezed first layer must not narrow a running bore
op("box", "Tie", length="print_tie_width", width="print_tie_height", height=_col,
   center=[0, 0, "-(" + _col + ")/2"], operation="join")
# Poka-yoke: one rounded (keyed) corner on the column; the Drive pocket has the matching fill.
op("fillet", "TenonKey", edges=[["print_tie_width/2", "print_tie_height/2", "-(" + _col + ")/2"]],
   radius="print_tenon_key_r")
op("cylinder", "TiePilot", diameter="print_m2_pilot", base=[0, 0, "-(" + _col + ")-1 mm"],
   height="print_tie_pilot_depth+1 mm", operation="cut")
op("chamfer", "TieEntry", edges=[["print_m2_pilot/2", 0, "-(" + _col + ")"]], distance="print_m2_entry")
save(
    "FemurCheek",
    "leg.femur leg.width leg.cheek leg.seat leg.gap pivot.cap_room pivot.bed_chamfer print.tie_width print.tie_height print.tenon print.m2_pilot print.tie_pilot_depth print.m2_entry print.tenon_key_r",
    [["span", "leg_femur+leg_width"]],
    gaps=[
        dict(name="Pilot wall", value="(print_tie_height-print_m2_pilot)/2", min="2.3 mm"),
        dict(name="Pilot wall at key", value="sqrt(2)*(print_tie_width/2-print_tenon_key_r)+print_tenon_key_r-print_m2_pilot/2", min="2.3 mm"),
    ],
)
# Drive plate: pocket for the column tenon on the gap side, screw clearance and head counterbore.
blank("span", "leg_width", "leg_cheek", [0, 0, "leg_cheek/2"])
corners("span", "leg_width", "leg_cheek/2", "leg_width/2-0.1 mm")
for sign, name in [("-", "Inner"), ("", "Outer")]:
    op("cylinder", name, diameter="leg_seat", base=[sign + "leg_femur/2", 0, -1],
       height="leg_cheek+2 mm", operation="cut")
op("box", "TenonPocket", length="print_tie_width+2*print_tenon_gap", width="print_tie_height+2*print_tenon_gap",
   height="print_tenon+1 mm", center=[0, 0, "leg_cheek-print_tenon/2+0.5 mm"], operation="cut")
op("fillet", "PocketKey", edges=[["print_tie_width/2+print_tenon_gap", "print_tie_height/2+print_tenon_gap",
   "leg_cheek-print_tenon/2"]], radius="print_tenon_key_r+print_tenon_gap")
op("cylinder", "ScrewClear", diameter="print_post_bore", base=[0, 0, -1], height="leg_cheek+2 mm", operation="cut")
op("cylinder", "HeadSeat", diameter="print_cbore_d", base=[0, 0, -1], height="print_cbore_h+1 mm", operation="cut")
save(
    "FemurDrive",
    "leg.femur leg.width leg.cheek leg.seat print.tie_width print.tie_height print.tenon print.tenon_gap print.post_bore print.cbore_d print.cbore_h print.tenon_key_r",
    [["span", "leg_femur+leg_width"]],
    gaps=[
        dict(name="Drive web", value="leg_cheek-print_tenon-print_cbore_h", min="0.7 mm"),
        # A square tenon corner turned onto the filled pocket corner overlaps it by this much.
        dict(name="Tenon key bite", value="sqrt(2)*print_tenon_key_r-print_tenon_key_r-print_tenon_gap", min="0.4 mm"),
    ],
)
# Tibia side blades, aligned from knee towards the floor along local +X. The blade end drops to
# the pad so it overlaps the full pad side. TibiaFixed is printed with the sole, Tibia is the
# removable side: a peg on the pad and one M1.6 screw. The two holes differ, so a flipped blade
# meets the peg with the smaller screw hole and does not seat.
for part, screws in (("TibiaFixed", False), ("Tibia", True)):
    blank("blade", "leg_width", "leg_web", ["blade/2-leg_width/2", 0, "leg_web/2"])
    for x, rad in (("-leg_width/2", "leg_width/2-0.1 mm"), ("leg_tibia-leg_toe+leg_blade_drop", "leg_width/2-0.1 mm")):
        op(
            "fillet",
            "RoundEnd",
            edges=[[x, y, "leg_web/2"] for y in ("leg_width/2", "-leg_width/2")],
            radius=rad,
        )
    if screws:
        op("cylinder", "HornPilot", diameter="leg_blade_bore", base=[0, 0, -1],
           height="leg_web+2 mm", operation="cut")
        blade_keys = "leg.tibia leg.toe leg.width leg.web leg.blade_bore leg.blade_drop"
    else:
        # The knee pin drops in from the servo side. Its flange sits in this seat.
        op("cylinder", "PinBore", diameter="pivot_bore", base=[0, 0, -1],
           height="leg_web+2 mm", operation="cut")
        op("cylinder", "PinSeat", diameter="pivot_seat_d", base=[0, 0, -1],
           height="pivot_seat_depth+1 mm", operation="cut")
        op("chamfer", "BedEdge", edges=[["pivot_bore/2", 0, "leg_web"]], distance="pivot_bed_chamfer")
        blade_keys = "leg.tibia leg.toe leg.width leg.web leg.blade_drop pivot.bore pivot.seat_d pivot.seat_depth pivot.bed_chamfer"
    if screws:
        for name, hole, sy in (("Screw", "print_shin_clear", "leg_blade_screw_x"),
                               ("PegHole", "print_shin_peg_hole", "-leg_blade_screw_x")):
            op("cylinder", name, diameter=hole,
               base=["leg_tibia-leg_blade_screw_z", sy, -1], height="leg_web+2 mm", operation="cut")
        blade_keys += " leg.blade_screw_x leg.blade_screw_z print.shin_clear print.shin_peg_hole"
    save(part, blade_keys, [["blade", "leg_tibia-leg_toe+leg_blade_drop+leg_width/2"]],
         gaps=[
             dict(name="Peg hole ligament", min="1 mm",
                  value="leg_width/2-0.1 mm-print_shin_peg_hole/2-sqrt(leg_blade_screw_x^2+"
                        "(leg_blade_drop+leg_blade_screw_z-leg_toe-leg_width/2+0.1 mm)^2)"),
         ] if screws else [
             dict(name="Pin seat floor", value="leg_web-pivot_seat_depth", min="0.8 mm"),
             dict(name="Pin seat rim", value="(leg_width-pivot_seat_d)/2", min="0.8 mm"),
         ])

def seam_groove(z, h):
    """Groove along a journal. The slicer puts the layer seam in it, clear of the bore."""
    op("cylinder", "Seam", diameter="pivot_seam_d", base=["pivot_journal_d/2+pivot_seam_d/2-pivot_seam_depth", 0, z],
       height=h + "+1 mm", operation="cut")


# Pivots opposite the horns: printed journals in the leg.seat bores, no bearing, screw or glue.
# HipCap slips over the closed end of the hip servo, open side at z=0, output axis at the origin
# and the servo length along x. The cheek plate keeps it on the case.
op("box", "Cup", length="cup_x", width="cup_y", height="pivot_cap_depth+pivot_cap_base",
   center=["cup_dx", 0, "(pivot_cap_depth+pivot_cap_base)/2"], body_name="Part")
op("cylinder", "Journal", diameter="pivot_journal_d", base=[0, 0, "pivot_cap_depth+pivot_cap_base"],
   height="hip_reach", operation="join")
op("fillet", "Root", edges=[["pivot_journal_d/2", 0, "pivot_cap_depth+pivot_cap_base"]], radius="pivot_root_r")
seam_groove("pivot_cap_depth+pivot_cap_base+pivot_root_r", "hip_reach")
op("box", "Case", length="afrc_length+2*pivot_cap_slip", width="afrc_width+2*pivot_cap_slip",
   height="pivot_cap_depth+1 mm", center=["cup_dx", 0, "pivot_cap_depth/2-0.5 mm"], operation="cut")
op("box", "LeadSlot", length="4*pivot_cap_wall", width="pivot_cap_lead_slot", height="pivot_cap_depth+1 mm",
   center=["cup_dx-cup_x/2", 0, "pivot_cap_depth/2-0.5 mm"], operation="cut")
save(
    "HipCap",
    "afrc.length afrc.width afrc.overall afrc.offset_est leg.gap leg.cheek leg.seat pivot.journal_d pivot.root_r pivot.cap_room pivot.cap_base pivot.cap_wall pivot.cap_slip pivot.cap_depth pivot.cap_lead_slot pivot.end_gap pivot.seam_d pivot.seam_depth",
    [
        ["cup_x", "afrc_length+2*pivot_cap_slip+2*pivot_cap_wall"],
        ["cup_y", "afrc_width+2*pivot_cap_slip+2*pivot_cap_wall"],
        ["cup_dx", "afrc_offset_est-afrc_length/2"],
        ["cheek_gap", "(leg_gap-afrc_overall)/2+pivot_cap_room-pivot_cap_base"],
        ["hip_reach", "cheek_gap+leg_cheek-pivot_end_gap"],
    ],
    gaps=[
        dict(name="Cap to cheek", value="cheek_gap", min="0.5 mm"),
        dict(name="Journal clearance", value="leg_seat-pivot_journal_d", min="0.2 mm"),
    ],
)
# KneePin: flange on the bed, held between the knee servo and the fixed blade.
op("cylinder", "Flange", diameter="pivot_flange_d", base=[0, 0, 0], height="pivot_flange_t",
   operation="new", body_name="Part")
op("cylinder", "Journal", diameter="pivot_journal_d", base=[0, 0, "pivot_flange_t"],
   height="knee_reach", operation="join")
seam_groove("pivot_flange_t", "knee_reach")
op("chamfer", "BedEdge", edges=[["-pivot_flange_d/2", 0, 0]], distance="pivot_bed_chamfer")
save(
    "KneePin",
    "knee_servo.overall leg.gap leg.cheek leg.axial_clearance leg.seat pivot.journal_d pivot.cap_room pivot.bore pivot.seat_d pivot.seat_depth pivot.flange_d pivot.flange_t pivot.end_gap pivot.seam_d pivot.seam_depth pivot.bed_chamfer",
    [["knee_reach", "(leg_gap-knee_servo_overall)/2+pivot_cap_room+leg_cheek-leg_axial_clearance-pivot_seat_depth-pivot_end_gap"]],
    gaps=[
        dict(name="Flange to servo", value="leg_axial_clearance+pivot_seat_depth-pivot_flange_t", min="0.3 mm"),
        dict(name="Flange lip", value="(pivot_flange_d-pivot_bore)/2", min="0.8 mm"),
        dict(name="Flange in seat", value="pivot_seat_d-pivot_flange_d", min="0.1 mm"),
        dict(name="Journal clearance", value="leg_seat-pivot_journal_d", min="0.2 mm"),
        dict(name="Blade clearance", value="pivot_bore-pivot_journal_d", min="0.1 mm"),
    ],
)


def servo_gauge(part, prefix):
    p = prefix + "_"
    blank("cx", "cy", p + "plate", [0, 0, p + "plate/2"])
    corners("cx", "cy", p + "plate/2", p + "margin")
    op(
        "box",
        "CaseWindow",
        length=p + "length+2*" + p + "slip",
        width=p + "width+2*" + p + "slip",
        height=p + "plate+2 mm",
        center=[0, 0, p + "plate/2"],
        operation="cut",
    )
    for i, s in enumerate(("", "-")):
        op(
            "cylinder",
            "Tab" + str(i),
            diameter="board_hole",
            height=p + "plate+2 mm",
            base=[s + p + "ear_pitch/2", 0, -1],
            operation="cut",
        )
    save(
        part,
        " ".join(
            prefix + "." + k
            for k in (
                "length",
                "width",
                "plate",
                "ear_span",
                "ear_pitch",
                "slip",
                "margin",
            )
        )
        + " board.hole",
        [
            ["cx", p + "ear_span+2*" + p + "margin"],
            ["cy", p + "width+2*" + p + "slip+2*" + p + "margin"],
        ],
        gaps=[
            dict(
                name="Ear ligament",
                value=f"({p}ear_pitch-board_hole-{p}length)/2-{p}slip",
                min=p + "slip",
            )
        ],
    )


for gauge_part, gauge_prefix in [
    ("AFRCGauge", "afrc"),
    ("KneeGauge", "knee_servo"),
    ("ArmGauge", "arm_servo"),
]:
    servo_gauge(gauge_part, gauge_prefix)


# Flat servo tab cleats and hangers, pilot along the screw axis. Bridge and shoulder print with the
# pilot lying down, where the slicer cannot compensate the hole, so it is drawn larger.
def cleat_recipe(name, prefix, height, datum, extra_keys, bridge_depth=None, width=None, pilot="print_pilot_side"):
    p = prefix + "_"
    blank(width or p + "width", "cleat_height", "print_tab_depth", [0, 0, "print_tab_depth/2"])
    op(
        "cylinder",
        "EarPilot",
        diameter=pilot,
        base=[0, "-cleat_height/2+" + datum, -1],
        height="print_tab_depth+2 mm",
        operation="cut",
    )
    derived = [["cleat_height", height]]
    keys = (
        extra_keys
        + " "
        + " ".join(
            prefix + "." + k
            for k in ("length", "offset_est", "ear_pitch", "width")
        )
        + f" {pilot.replace('_', '.', 1)} print.cleat_gap print.tab_depth"
    )
    if bridge_depth is not None:
        if bridge_depth == "print_pilot_depth":
            depth_expr = "print_pilot_depth"
            keys += " print.pilot_depth"
        else:
            depth_expr = "bridge_depth"
            derived.append(["bridge_depth", bridge_depth])
        op(
            "cylinder",
            "BridgePilot",
            diameter="print_m2_pilot",
            axis=[0, -1, 0],
            base=[0, "cleat_height/2", p + "seat_z-" + p + "overall/2"],
            height=depth_expr,
            operation="cut",
        )
        keys += f" print.m2_pilot {prefix}.seat_z {prefix}.overall"
    save(name, " ".join(dict.fromkeys(keys.split())), derived)


cleat_recipe(
    "UpperCleat",
    "afrc",
    "leg_yaw_z-afrc_height/2+afrc_overall+leg_axial_clearance-leg_tibia-afrc_offset_est-print_cleat_gap",
    "(afrc_ear_pitch-afrc_length)/2-print_cleat_gap",
    "leg.yaw_z leg.tibia afrc.height afrc.overall leg.axial_clearance",
    pilot="print_pilot",
)
cleat_recipe(
    "LowerCleat",
    "knee_servo",
    "leg_tibia-knee_servo_length+knee_servo_offset_est-2*leg_toe-print_cleat_gap",
    "cleat_height-(knee_servo_ear_pitch-knee_servo_length)/2+print_cleat_gap",
    "leg.tibia leg.toe",
    pilot="print_pilot",  # printed upright in the foot
)
cleat_recipe(
    "ArmHanger",
    "arm_servo",
    "leg_yaw_z-afrc_height/2+afrc_overall+leg_axial_clearance-arm_z-arm_servo_offset_est-print_cleat_gap",
    "(arm_servo_ear_pitch-arm_servo_length)/2-print_cleat_gap",
    "leg.yaw_z afrc.height afrc.overall leg.axial_clearance arm.z",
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

# One coupon per material, 60 mm long to measure shrinkage. Three steps per row, the smallest at the
# rounded corner. Front strip: pivot bores, a journal, a peg and peg holes. Turn one coupon by 180 degrees
# and lay it on the other: the spacing keeps the journal and the peg clear of each other.
# Rear bar: M1.6 pilots with the thin saddle wall, M2 pilots, and M1.6 pilots from the side.
blank("coupon_x", "leg_width+bar", "leg_cheek", [0, "bar/2", "leg_cheek/2"])
op("box", "Bar", length="coupon_x", width="bar", height="bar_h",
   center=[0, "leg_width/2+bar/2", "bar_h/2"], operation="join")
op("fillet", "Index", edges=[["-coupon_x/2", "-leg_width/2", "leg_cheek/2"]], radius="leg_width/3")
for ix, delta in enumerate(("-print_fit_step", "", "+print_fit_step")):
    op("cylinder", f"Seat{ix}", diameter="leg_seat" + delta, base=[f"-24 mm+{ix}*leg_width", 0, -1],
       height="leg_cheek+2 mm", operation="cut")
    op("cylinder", f"Ear{ix}", diameter="print_pilot" + delta,
       base=[f"-26 mm+{ix}*step", "leg_width/2+ear_wall+(print_pilot" + delta + ")/2", "bar_h-print_pilot_depth"],
       height="print_pilot_depth+1 mm", operation="cut")
    op("cylinder", f"Tie{ix}", diameter="print_m2_pilot" + delta,
       base=[f"-7 mm+{ix}*step", "leg_width/2+bar/2", "bar_h-print_m2_pilot_depth"],
       height="print_m2_pilot_depth+1 mm", operation="cut")
    op("cylinder", f"Side{ix}", diameter="print_pilot_side" + delta, axis=[0, -1, 0],
       base=[f"12 mm+{ix}*step", "leg_width/2+bar+1 mm", "bar_h-(afrc_ear_pitch-afrc_length)/2+print_cleat_gap"],
       height="print_pilot_depth+1 mm", operation="cut")
op("cylinder", "Journal", diameter="pivot_journal_d", base=[5, 0, "leg_cheek"], height="leg_cheek",
   operation="join")
op("cylinder", "Seam", diameter="pivot_seam_d", base=["5 mm+pivot_journal_d/2+pivot_seam_d/2-pivot_seam_depth", 0, "leg_cheek"],
   height="leg_cheek+1 mm", operation="cut")
op("cylinder", "Peg", diameter="print_peg_d", base=[15, 0, "leg_cheek"], height="print_shin_peg_h", operation="join")
for name, x in (("print_peg_hole", 22.6), ("print_shin_peg_hole", 27)):
    op("cylinder", name[6:].title().replace("_", ""), diameter=name, base=[x, 0, -1],
       height="leg_cheek+2 mm", operation="cut")
save(
    "FitCoupon",
    "leg.width leg.cheek leg.seat afrc.ear_pitch afrc.length pivot.journal_d pivot.seam_d pivot.seam_depth "
    "print.pilot print.pilot_side print.pilot_depth print.m2_pilot print.m2_pilot_depth print.fit_step "
    "print.ear_land print.cleat_gap print.peg_d print.peg_hole print.shin_peg_h print.shin_peg_hole",
    [
        ["coupon_x", "60 mm"],
        ["bar", "7.5 mm"],
        ["bar_h", "print_m2_pilot_depth+1 mm"],
        ["step", "6 mm"],
        ["ear_wall", "(print_ear_land-print_pilot)/2"],  # inner pilot wall of a servo saddle
    ],
    gaps=[
        dict(name="Side pilot to tie pilot", value="step+1 mm-print_m2_pilot/2-print_pilot_side/2-print_fit_step", min="1.2 mm"),
        dict(name="Journal clearance, tight bore", value="leg_seat-print_fit_step-pivot_journal_d", min="0.1 mm"),
    ],
)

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
    "leg.femur leg.width leg.cheek leg.gap leg.web knee_servo.overall leg.axial_clearance print.stub_width print.post_bore",
    [
        ["span", "leg_femur+leg_width"],
        ["land", "(leg_gap-knee_servo_overall)/2-leg_axial_clearance-leg_web"],
    ],
)
