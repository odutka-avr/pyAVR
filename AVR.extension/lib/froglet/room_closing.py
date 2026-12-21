# -*- coding: utf-8 -*-
"""Every room of the apartments is to be enclosed.

The walls move when they are aligned to the footprints, the room separation lines do not: a line then stops short of the
wall it reached, and the two rooms it parted become one (one of them gets area 0). So
  1. every end of a separation line that hangs in the air is stretched along the line up to the wall (or line) in front;
  2. a room that is STILL not enclosed gets new separation lines across the gaps: a hanging end of a wall or line is joined
     to what is nearest - tried one at a time, and a line is kept only when it makes one more room enclosed.

The functions up to "Revit side" know nothing about Revit. A segment is (key, (x0, y0), (x1, y1), half thickness); a
separation line has half thickness 0.
"""

import math
import traceback

_TOUCH_FT = 0.02             # closer than this to a wall's face (or a line) = it stands on it
_EXTEND_MAX_FT = 4.0         # a line is stretched no further than this (~1.2 m)
_CONNECT_MAX_FT = 5.0        # a new line closes no wider a gap than this (~1.5 m)
_MIN_ROOM_FT2 = 16.0         # a room smaller than this (~1.5 m2) does not count as enclosed
_MAX_TRIALS = 150


def distance(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_sq = dx * dx + dy * dy
    if length_sq < 1e-12:
        return math.hypot(point[0] - a[0], point[1] - a[1])
    t = max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length_sq))
    return math.hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy)


def touches(point, segments):
    return any(distance(point, a, b) <= half + _TOUCH_FT for _key, a, b, half in segments)


def ray_hit(point, direction, segments, max_length):
    """How far from `point` along the unit `direction` the first segment is met (to its centre line), or None when none is
    met within `max_length` of its face."""
    best = None
    for _key, a, b, half in segments:
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        if length < 1e-6:
            continue
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        cross = direction[0] * ty - direction[1] * tx
        found = None
        if abs(cross) > 0.2:
            s = ((a[0] - point[0]) * ty - (a[1] - point[1]) * tx) / cross
            along = (point[0] + direction[0] * s - a[0]) * tx + (point[1] + direction[1] * s - a[1]) * ty
            if s > 0.0 and s - half / abs(cross) <= max_length and -0.2 <= along <= length + 0.2:
                found = s
        else:                                          # in line with it: its nearer end ahead
            offset = (a[0] - point[0]) * -direction[1] + (a[1] - point[1]) * direction[0]
            if abs(offset) <= half + 0.05:
                for end in (a, b):
                    s = (end[0] - point[0]) * direction[0] + (end[1] - point[1]) * direction[1]
                    if 0.0 < s <= max_length and (found is None or s < found):
                        found = s
        if found is not None and (best is None or found < best):
            best = found
    return best


def _ends(a, b):
    """((end 0, outward direction there), (end 1, ...)) or () for a point."""
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    if length < 1e-6:
        return ()
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    return ((a, (-ux, -uy)), (b, (ux, uy)))


def plan_extensions(lines, walls, max_length=_EXTEND_MAX_FT):
    """{key of a line: [new end 0, new end 1]} for the lines with a hanging end that meets something ahead.
    `lines`: segments with half 0; `walls`: segments."""
    current = dict((key, [a, b]) for key, a, b, _half in lines)
    changed = {}
    for key in [item[0] for item in lines]:
        for end in (0, 1):
            a, b = current[key]
            ends = _ends(a, b)
            if not ends:
                continue
            point, direction = ends[end]
            others = walls + [(k, p[0], p[1], 0.0) for k, p in current.items() if k != key]
            if touches(point, others):
                continue
            s = ray_hit(point, direction, others, max_length)
            if s is None or s <= _TOUCH_FT:
                continue
            current[key][end] = (point[0] + direction[0] * s, point[1] + direction[1] * s)
            changed[key] = current[key]
    return changed


def connectors(sources, segments, max_length=_CONNECT_MAX_FT):
    """Candidate lines across the gaps, shortest first: from every hanging end of the `sources` straight ahead, or at a
    right angle to either side, to what it meets - never at a slant. Returns [(a, b)]."""
    found = []
    for key, a, b, _half in sources:
        others = [item for item in segments if item[0] != key]
        for point, (ux, uy) in _ends(a, b):
            if touches(point, others):
                continue
            for direction in ((ux, uy), (-uy, ux), (uy, -ux)):
                s = ray_hit(point, direction, others, max_length)
                if s is not None:
                    found.append((s, point, (point[0] + direction[0] * s, point[1] + direction[1] * s)))
    result, seen = [], set()
    for _length, start, finish in sorted(found):
        mark = (round(start[0], 1), round(start[1], 1), round(finish[0], 1), round(finish[1], 1))
        if mark not in seen and math.hypot(finish[0] - start[0], finish[1] - start[1]) > 0.1:
            seen.add(mark)
            result.append((start, finish))
    return result


# ------------------------------------------------------------------ Revit side

def _log(text):
    import apartment_group_placement as agp
    agp._log(u"[ROOM CLOSING] " + text)


def _id_int(element_id):
    try:
        return int(element_id.IntegerValue)
    except Exception:
        return int(element_id.Value)


def _separation_lines(document, member_ids):
    """[(element, segment, z)] of the straight room separation lines among the members."""
    from Autodesk.Revit.DB import BuiltInCategory, CurveElement, Line

    result = []
    for member_id in member_ids:
        try:
            element = document.GetElement(member_id)
            if not isinstance(element, CurveElement) or element.Category is None \
                    or _id_int(element.Category.Id) != int(BuiltInCategory.OST_RoomSeparationLines):
                continue
            curve = element.GeometryCurve
            if not isinstance(curve, Line):
                continue
            a, b = curve.GetEndPoint(0), curve.GetEndPoint(1)
            result.append((element, (_id_int(element.Id), (a.X, a.Y), (b.X, b.Y), 0.0), a.Z))
        except Exception:
            continue
    return result


def _wall_segments(document, info):
    """The walls of the apartments and the ones near them: (segments of the apartments' own, segments of all)."""
    import duplicate_walls as dw

    _movable, shapes, others = dw._collect_walls(document, info)

    def _segment(item):
        wall_id, shape = item
        return (wall_id, tuple(shape["p"][0]), tuple(shape["p"][1]), shape["half"])

    own = [_segment(item) for item in shapes.items()]
    return own, own + [_segment(item) for item in others.items()]


def extend_lines(document, info):
    """Step 1: stretch the apartments' room separation lines onto what is in front of their hanging ends. `info`:
    {key: {"members": [ids]}}. Must run inside an open transaction. Returns how many lines were changed."""
    from Autodesk.Revit.DB import Line, XYZ

    member_ids = [member_id for item in info.values() for member_id in item["members"]]
    lines = _separation_lines(document, member_ids)
    if not lines:
        return 0
    _own, walls = _wall_segments(document, info)
    planned = plan_extensions([segment for _element, segment, _z in lines], walls)
    changed = 0
    for element, segment, z in lines:
        ends = planned.get(segment[0])
        if ends is None:
            continue
        try:
            curve = Line.CreateBound(XYZ(ends[0][0], ends[0][1], z), XYZ(ends[1][0], ends[1][1], z))
            try:
                element.SetGeometryCurve(curve, True)
            except Exception:
                element.Location.Curve = curve
            changed += 1
        except Exception:
            _log(u"розділювач Id {} не подовжено: {}".format(segment[0], traceback.format_exc()))
    return changed


def _rooms(document, info):
    from Autodesk.Revit.DB.Architecture import Room

    result = []
    for item in info.values():
        for member_id in item["members"]:
            room = document.GetElement(member_id)
            if isinstance(room, Room) and room.IsValidObject and room.Location is not None:
                result.append(room)
    return result


def _enclosed(rooms):
    return set(_id_int(room.Id) for room in rooms if room.Area > _MIN_ROOM_FT2)


def add_lines(document, info, view):
    """Step 2: while some room of the apartments is not enclosed, try a separation line across one gap and keep it only if one
    more room is enclosed and none is lost. Must run inside an open transaction. Returns (ids of the lines made, rooms still
    not enclosed)."""
    from Autodesk.Revit.DB import CurveArray, Line, Plane, SketchPlane, XYZ

    document.Regenerate()
    rooms = _rooms(document, info)
    enclosed = _enclosed(rooms)
    if len(enclosed) == len(rooms):
        return [], []

    own, walls = _wall_segments(document, info)
    lines = _separation_lines(document, [member_id for item in info.values() for member_id in item["members"]])
    segments = walls + [segment for _element, segment, _z in lines]
    candidates = connectors(own + [segment for _element, segment, _z in lines], segments)
    points = [(room.Location.Point.X, room.Location.Point.Y) for room in rooms if _id_int(room.Id) not in enclosed]
    # (the gaps nearest to the rooms that are open are tried first)
    candidates.sort(key=lambda c: (min(math.hypot((c[0][0] + c[1][0]) / 2.0 - p[0], (c[0][1] + c[1][1]) / 2.0 - p[1])
                                       for p in points) > 25.0,
                                   math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1])))

    level = view.GenLevel
    z = level.ProjectElevation
    plane = SketchPlane.Create(document, Plane.CreateByNormalAndOrigin(XYZ.BasisZ, XYZ(0.0, 0.0, z)))
    made = []
    for start, finish in candidates[:_MAX_TRIALS]:
        if len(enclosed) == len(rooms):
            break
        try:
            curves = CurveArray()
            curves.Append(Line.CreateBound(XYZ(start[0], start[1], z), XYZ(finish[0], finish[1], z)))
            new_ids = [curve.Id for curve in document.Create.NewRoomBoundaryLines(plane, curves, view)]
            document.Regenerate()
            now = _enclosed(rooms)
            if len(now) > len(enclosed) and not (enclosed - now):
                enclosed = now
                made.extend(new_ids)
                _log(u"додано розділювач довж. {:.2f} м біля ({:.1f}; {:.1f}) - кімнату замкнено.".format(
                    math.hypot(finish[0] - start[0], finish[1] - start[1]) * 0.3048, start[0], start[1]))
            else:
                for new_id in new_ids:
                    document.Delete(new_id)
                document.Regenerate()
        except Exception:
            _log(u"розділювач не зроблено: {}".format(traceback.format_exc()))
            break
    return made, [room for room in rooms if _id_int(room.Id) not in enclosed]
