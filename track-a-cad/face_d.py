"""Static D-envelope study. All dimensions in mm, nominal bend only."""
from math import pi, sqrt
import cadquery as cq


def folded_tail(y0, z0, board_y, bottom, thickness):
    t = thickness / 2
    y1 = board_y - t
    end = bottom + 3.10
    radius = 1.65  # assumed centreline radius, not a supplier rating
    a, b = y0 + radius, y1 - radius
    tangent = (z0 + end + pi * radius + b - a - 13.76) / 2
    print("D: glass straight, return, inner radius, bottom Z",
          z0 - tangent, end - tangent, radius - t, tangent - radius - t)
    assert a < b and z0 - tangent > 2 and end - tangent > 2.2
    outer, inner = radius + t, radius - t
    u, v = outer / sqrt(2), inner / sqrt(2)
    return (cq.Workplane("YZ").moveTo(y0 - t, z0).lineTo(y0 - t, tangent)
            .threePointArc((a-u, tangent-u), (a, tangent-outer))
            .lineTo(b, tangent-outer)
            .threePointArc((b+u, tangent-u), (y1+t, tangent))
            .lineTo(y1+t, end).lineTo(y1-t, end).lineTo(y1-t, tangent)
            .threePointArc((b+v, tangent-v), (b, tangent-inner))
            .lineTo(a, tangent-inner)
            .threePointArc((a-v, tangent-v), (y0+t, tangent))
            .lineTo(y0+t, z0).close().extrude(11, both=True).val())
