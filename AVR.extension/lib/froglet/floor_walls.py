# -*- coding: utf-8 -*-
"""The walls of a floor, made from its footprints when the floor group is created (see floor_group.py):

  * EXTERIOR: every side of an apartment footprint that nothing stands in front of (15 m) gets TWO walls on the line of
    the side - the self-supporting one (AVR_Зн_Кладка_Цегла250) on the inside of it, the insulation
    (AVR_Фасад_Пінопласт150_ШтукатуркаБіла20_170) on the outside. Collinear sides of neighbouring apartments are
    one self-supporting wall; the insulation is ONE wall for the whole facade and goes on over a stair node / МЗК that
    stands in the facade (the self-supporting wall stops at the node, which has walls of its own). The two are joined:
    the windows of the self-supporting wall cut the insulation through that join - no openings are made.
    The line between them is on the side: the same place the edits of the walls (duplicate_walls._align_external_walls)
    put an apartment's own two exterior walls.
  * МЗК: the stretches of the МЗК outline that apartments stand against get one wall (AVR_Вн_Кладка_Цегла250) on the
    apartments' side of the outline.
  * The walls of the apartments that lie on those new walls go (a wall only partly covered is cut); the windows and
    doors they carried are made again on the new wall (the self-supporting one outside) - a wall is deleted only when
    everything on its covered part was made again,
    otherwise it stays and the log says why. The insulation walls of a node that the new insulation covers go too
    (when nothing is built into them).

The geometry is wall_plan.py (no Revit). Everything here runs in an API context, inside the caller's transaction.
"""

import math
import traceback

import apartment_group_placement as agp
import duplicate_walls as dw
import wall_plan

from Autodesk.Revit.DB import (
    BuiltInParameter, FamilyInstance, FilteredElementCollector, JoinGeometryUtils, Line, StorageType, Wall, WallType,
    XYZ,
)
from Autodesk.Revit.DB.Structure import StructuralType

EXTERNAL_INNER = u"AVR_Зн_Кладка_Цегла250"
EXTERNAL_FACADE = u"AVR_Фасад_Пінопласт150_ШтукатуркаБіла20_170"
MZK_WALL = u"AVR_Вн_Кладка_Цегла250"

_BAND_SLACK_FT = 0.3            # an old wall counts as lying on a new one when it is within this of the new wall's band
_OVERHANG_FT = 0.6              # ... and a stub that sticks out this much past the end of the run (a corner) goes with it
_HOST_REACH_FT = 1.2            # an insert is moved to the new wall whose centre line is this close to it at most
_MIN_OVERLAP_FT = 0.3
_OVERLAP_JOIN_FT = 0.003        # walls that refuse to join edge to edge are moved this much into each other
_AT_NODE_FT = 1.0               # a МЗК wall whose end is this close to a stair node ends at it
_ALIGN_LATERAL_FT = 1.5         # a wall between apartments is brought in line with a МЗК wall this close to its line ...
_ALIGN_ALONG_FT = 1.5           # ... when their ends are this close
_TWO_HUNDRED_FT = 200.0 / 304.8  # an old wall this thick or thicker that overlaps a wall between apartments goes

# What is not copied from a window / door to its new copy: the level and the phases belong to the new element itself.
_NOT_COPIED = ("FAMILY_LEVEL_PARAM", "SCHEDULE_LEVEL_PARAM", "INSTANCE_SCHEDULE_ONLY_LEVEL_PARAM", "PHASE_CREATED",
               "PHASE_DEMOLISHED", "ELEM_PARTITION_PARAM")


def _log(text):
    agp._log(u"[NOTE] [FLOOR WALLS] " + text)


def find_types(document):
    """({name: WallType}, [names not found]) of the three wall types."""
    wanted = (EXTERNAL_INNER, EXTERNAL_FACADE, MZK_WALL)
    found = {}
    for wall_type in FilteredElementCollector(document).OfClass(WallType):
        name = agp._element_name(wall_type) or u""
        if name in wanted:
            found[name] = wall_type
    return found, [name for name in wanted if name not in found]


def read_plan(uiapp, document, view):
    """The runs of the walls to make: {"exterior": [...], "facade": [...], "mzk": [...]} (wall_plan). Reads the footprints
    from the plan."""
    import apartment_groups
    import placement_order

    items = apartment_groups.collect_footprints(uiapp, view)
    footprints = [[tuple(point[:2]) for point in item["footprint"]] for item in items if item.get("footprint")]
    mzk = [[tuple(point[:2]) for point in polygon] for polygon in placement_order.mzk_polygons(document, view)]
    nodes = [[tuple(point[:2]) for point in polygon] for polygon in placement_order.stair_core_polygons(document, view)]
    exterior = wall_plan.exterior_runs(footprints, mzk + nodes)
    try:         # the sides with the roof of another (hidden) footprint in front of them: one wall, centred on the line
        _mark_shared_runs(exterior, _hidden_roof_polygons(document, view))
    except Exception:
        _log(u"сторони, що межують з іншою геометрією, не визначено: {}".format(traceback.format_exc()))
    plan = {
        "exterior": exterior,
        "facade": wall_plan.facade_runs(exterior, mzk + nodes, footprints + mzk + nodes),
        "mzk": wall_plan.mzk_runs(mzk, footprints),
        "node": [],         # (no wall is made between an apartment and the stair/lift node: it has its own walls)
        "between": wall_plan.between_runs(footprints),         # the walls between neighbouring apartments
    }
    for run in plan["mzk"]:      # a МЗК wall that ends at a stair node goes with its centre on the line, up to the node's walls
        run["at_node"] = any(wall_plan.near_polygon(point, nodes, _AT_NODE_FT) for point in (run["p0"], run["p1"]))
    for kind in ("exterior", "facade", "mzk", "node", "between"):
        for run in plan[kind]:
            _log(u"{}: ({:.2f}; {:.2f}) - ({:.2f}; {:.2f}), нормаль ({:.0f}; {:.0f}).".format(
                kind, run["p0"][0], run["p0"][1], run["p1"][0], run["p1"][1], run["n"][0], run["n"][1]))
    return plan


# ------------------------------------------------------------------ Revit helpers

def _param(element, name):
    try:
        return element.get_Parameter(getattr(BuiltInParameter, name))
    except Exception:
        return None


def centred_record(record):
    """The wall record with its line on the wall's CENTRE (taken from the wall's real body, see duplicate_walls._centre_line):
    the geometry here goes by the centre."""
    start, finish = dw._centre_line(record)
    return dict(record, p0=start, p1=finish)


def _make_wall(document, line_points, wall_type, level, template, flip_towards):
    """A straight wall of `wall_type` along `line_points` (centre line), the base and the height of `template` (an old
    wall), its orientation (the exterior side) towards `flip_towards` (a unit vector)."""
    z = level.Elevation
    line = Line.CreateBound(XYZ(line_points[0][0], line_points[0][1], z), XYZ(line_points[1][0], line_points[1][1], z))
    base_level, base_offset, height = level, 0.0, 10.0
    if template is not None:
        try:
            base_level = document.GetElement(template.LevelId) or level
            parameter = _param(template, "WALL_BASE_OFFSET")
            base_offset = parameter.AsDouble() if parameter is not None else 0.0
            parameter = _param(template, "WALL_USER_HEIGHT_PARAM")
            if parameter is not None and parameter.AsDouble() > 1.0:
                height = parameter.AsDouble()
            else:
                box = template.get_BoundingBox(None)
                height = (box.Max.Z - box.Min.Z) if box is not None else height
        except Exception:
            pass
    wall = Wall.Create(document, line, wall_type.Id, base_level.Id, height, base_offset, False, False)
    # the top as the old wall had it (attached to a level, with its offset)
    if template is not None:
        for name in ("WALL_BASE_CONSTRAINT", "WALL_HEIGHT_TYPE", "WALL_TOP_OFFSET"):
            try:
                source, target = _param(template, name), _param(wall, name)
                if source is None or target is None or target.IsReadOnly:
                    continue
                if source.StorageType == StorageType.ElementId:
                    target.Set(source.AsElementId())
                else:
                    target.Set(source.AsDouble())
            except Exception:
                continue
    try:                                            # the centre line is the line the wall was drawn on
        _param(wall, "WALL_KEY_REF_PARAM").Set(0)
    except Exception:
        pass
    try:
        orientation = wall.Orientation
        if orientation.X * flip_towards[0] + orientation.Y * flip_towards[1] < 0.0:
            wall.Flip()
    except Exception:
        pass
    return wall


def _join(document, first, second, towards):
    """Join two walls that lie face to face. Revit wants their geometry up to date, and sometimes refuses walls that only
    touch: `second` is then moved a hair (_OVERLAP_JOIN_FT) into `first`, along `towards` (a vector from `second` to
    `first`), and joined. True when they are joined."""
    from Autodesk.Revit.DB import ElementTransformUtils

    try:
        if JoinGeometryUtils.AreElementsJoined(document, first, second):
            return True
        JoinGeometryUtils.JoinGeometry(document, first, second)
        return True
    except Exception:
        first_error = traceback.format_exc()
    try:
        ElementTransformUtils.MoveElement(
            document, second.Id, XYZ(towards[0] * _OVERLAP_JOIN_FT, towards[1] * _OVERLAP_JOIN_FT, 0.0))
        document.Regenerate()
        JoinGeometryUtils.JoinGeometry(document, first, second)
        return True
    except Exception:
        _log(u"стіни Id {} і Id {} не з'єднано: {} / {}".format(
            dw._id_int(first.Id), dw._id_int(second.Id), first_error, traceback.format_exc()))
        return False


def _copy_parameters(source, target):
    for parameter in source.Parameters:
        try:
            if parameter.IsReadOnly or not parameter.HasValue:
                continue
            built_in = getattr(parameter.Definition, "BuiltInParameter", None)
            if built_in is not None and str(built_in) in _NOT_COPIED:
                continue
            other = target.get_Parameter(parameter.Definition)
            if other is None or other.IsReadOnly or other.StorageType != parameter.StorageType:
                continue
            kind = parameter.StorageType
            if kind == StorageType.Double:
                other.Set(parameter.AsDouble())
            elif kind == StorageType.Integer:
                other.Set(parameter.AsInteger())
            elif kind == StorageType.String:
                other.Set(parameter.AsString() or u"")
            elif kind == StorageType.ElementId:
                other.Set(parameter.AsElementId())
        except Exception:
            continue


def _remake_insert(document, old, host, host_line, level):
    """A window / door like `old` on the wall `host` (made from nothing: the same type, the same height and parameters,
    the point of `old` moved onto the wall's centre line, turned like `old`). The new FamilyInstance."""
    point = old.Location.Point
    (x0, y0), (x1, y1) = host_line
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((point.X - x0) * dx + (point.Y - y0) * dy) / length2)) if length2 > 1e-12 else 0.0
    symbol = old.Symbol
    if not symbol.IsActive:
        symbol.Activate()
    new = document.Create.NewFamilyInstance(
        XYZ(x0 + dx * t, y0 + dy * t, point.Z), symbol, host, level, StructuralType.NonStructural)
    try:
        if old.FacingOrientation.DotProduct(new.FacingOrientation) < 0.0:
            new.flipFacing()
    except Exception:
        pass
    try:
        if old.HandOrientation.DotProduct(new.HandOrientation) < 0.0:
            new.flipHand()
    except Exception:
        pass
    _copy_parameters(old, new)
    return new


def _partition_line(centre, size_x, size_y, directions):
    """The line of the partition that stands in for a column: along the building - the direction of the nearest wall in
    `directions` [(middle (x, y), unit direction)] or square to it, whichever is the column's longer side - never just along
    the model's X / Y. `size_x`, `size_y`: the column's bounding box."""
    dx, dy = 1.0, 0.0
    if directions:
        _middle, (dx, dy) = min(directions, key=lambda item: math.hypot(item[0][0] - centre[0], item[0][1] - centre[1]))
    c, s = abs(dx), abs(dy)
    # (the column's own sides, from the box of a rectangle turned like the wall)
    if abs(c * c - s * s) > 0.2:
        along = (size_x * c - size_y * s) / (c * c - s * s)
        square = (size_y * c - size_x * s) / (c * c - s * s)
    else:
        along = square = max(size_x, size_y) / (c + s)
    if square > along:
        dx, dy, along = -dy, dx, square
    half = max(along, 0.8) / 2.0
    return ((centre[0] - dx * half, centre[1] - dy * half), (centre[0] + dx * half, centre[1] + dy * half))


def _insert_param(wall_record, point):
    """The distance of `point` from the start of the old wall, along it (feet)."""
    return (point.X - wall_record["p0"][0]) * wall_record["dir"][0] + (point.Y - wall_record["p0"][1]) * wall_record["dir"][1]


def _nearest_run(point, made):
    """The made run (see `build`) whose centre line is closest to `point` (within _HOST_REACH_FT, alongside it), or None."""
    best = None
    for item in made:
        (x0, y0), (x1, y1) = item["line"]
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 1e-9:
            continue
        dx, dy = (x1 - x0) / length, (y1 - y0) / length
        along = (point.X - x0) * dx + (point.Y - y0) * dy
        across = abs(-(point.X - x0) * dy + (point.Y - y0) * dx)
        if -0.5 <= along <= length + 0.5 and across <= _HOST_REACH_FT and (best is None or across < best[0]):
            best = (across, item)
    return best[1] if best else None


_SHARED_PROBE_FT = 1.0           # a side borders other geometry when a point this far in front of it lies in a hidden roof ...
_SHARED_MIN_SHARE = 0.5          # ... at this share of the points along the side (they are taken every 3 ft)


def _hidden_roof_polygons(document, view):
    """The footprints (feet) of the roofs of the plan's level that the plan does NOT show - the footprints of other sections, say:
    the geometry the floor borders on."""
    import apartment_groups
    import floor_plan_creation
    from Autodesk.Revit.DB import BuiltInCategory

    picker = apartment_groups._picker()
    picker.doc = document
    level_id = dw._id_int(view.GenLevel.Id)
    visible = set(dw._id_int(roof.Id) for roof in
                  FilteredElementCollector(document, view.Id).OfCategory(BuiltInCategory.OST_Roofs).WhereElementIsNotElementType())
    polygons = []
    for roof in FilteredElementCollector(document).OfCategory(BuiltInCategory.OST_Roofs).WhereElementIsNotElementType():
        if dw._id_int(roof.Id) in visible:
            continue
        try:
            roof_level = floor_plan_creation._roof_level(document, roof)
            if roof_level is None or dw._id_int(roof_level.Id) != level_id:
                continue
            polygon, _z = picker._bottom_footprint(roof)
        except Exception:
            continue
        if polygon and len(polygon) >= 3:
            polygons.append([(point[0], point[1]) for point in polygon])
    return polygons


def _mark_shared_runs(runs, hidden_polygons):
    """A side with the roof of ANOTHER footprint (one the plan does not show) right in front of it is not an outside side: no
    insulation goes there, and the self-supporting wall goes with its centre on the line. Sets run["shared"]. Returns how many."""
    count = 0
    for run in runs:
        length = math.hypot(run["p1"][0] - run["p0"][0], run["p1"][1] - run["p0"][1])
        if length < 1e-6 or not hidden_polygons:
            continue
        d = wall_plan._norm(wall_plan._sub(run["p1"], run["p0"]))
        n = run["n"]
        samples = max(3, int(length / 3.0))
        inside = 0
        for index in range(samples):
            along = length * (index + 0.5) / samples
            point = (run["p0"][0] + d[0] * along + n[0] * _SHARED_PROBE_FT, run["p0"][1] + d[1] * along + n[1] * _SHARED_PROBE_FT)
            if any(wall_plan.point_in_polygon(point, polygon) for polygon in hidden_polygons):
                inside += 1
        if inside >= _SHARED_MIN_SHARE * samples:
            run["shared"] = True
            count += 1
            _log(u"сторона ({:.2f}; {:.2f}) - ({:.2f}; {:.2f}) межує з іншою геометрією (roof іншої плями, {} з {} точок): "
                 u"стіна центром по лінії, без утеплювача.".format(
                     run["p0"][0], run["p0"][1], run["p1"][0], run["p1"][1], inside, samples))
    return count

def _run_contains(outer, inner):
    """The run `outer` (wall_plan) is the same line as `inner` and covers its middle."""
    ox0, oy0 = outer["p0"]
    ox1, oy1 = outer["p1"]
    length = math.hypot(ox1 - ox0, oy1 - oy0)
    if length < 1e-9:
        return False
    ux, uy = (ox1 - ox0) / length, (oy1 - oy0) / length
    mx, my = (inner["p0"][0] + inner["p1"][0]) / 2.0, (inner["p0"][1] + inner["p1"][1]) / 2.0
    along = (mx - ox0) * ux + (my - oy0) * uy
    across = -(mx - ox0) * uy + (my - oy0) * ux
    return abs(across) <= 0.3 and -0.5 <= along <= length + 0.5


# ------------------------------------------------------------------ the work

_THICK_FT = 150.0 / 304.8       # an apartment wall this thick or thicker is replaced by a wall of the МЗК type; thinner ones stay
_EXTEND_MAX_FT = 10.0           # a new wall is taken on up to a wall of a stair node that it meets within this
_MIN_PIECE_FT = 0.5


def _point_on(record, along):
    return (record["p0"][0] + record["dir"][0] * along, record["p0"][1] + record["dir"][1] * along)


def _complement(length, pieces):
    """The stretches of 0..length that are not in `pieces`."""
    gaps, cursor = [], 0.0
    for low, high in sorted(pieces):
        if low > cursor:
            gaps.append((cursor, low))
        cursor = max(cursor, high)
    if cursor < length:
        gaps.append((cursor, length))
    return gaps


def _is_facade_type(record):
    """The insulation layer of a facade (Пінопласт / Мінвата / Фасад in the type's name)."""
    name = dw._wall_type_name(record["el"]).lower()
    return u"фасад" in name or u"пінопласт" in name or u"мінвата" in name


def build(document, level, plan, types, old_walls, core_walls=(), columns=()):
    """Make the walls of `plan` (read_plan) and take away / cut the old apartment walls `old_walls` (as
    duplicate_walls._wall_record gives them) that lie on them. `core_walls`: the walls of the stair/lift nodes (the new
    self-supporting and МЗК walls are taken on to them; the insulation of a node that the new insulation covers goes).
    Runs inside the caller's transaction.
    Returns {"made": [new element ids], "exterior", "facade", "mzk", "node", "interior", "deleted", "cut", "trimmed",
    "inserts", "kept", "joined"} (counts)."""
    inner_type, facade_type, mzk_type = types[EXTERNAL_INNER], types[EXTERNAL_FACADE], types[MZK_WALL]
    inner_width, facade_width, mzk_width = inner_type.Width, facade_type.Width, mzk_type.Width
    made_ids = []
    result = {"made": made_ids, "exterior": 0, "shared": 0, "facade": 0, "mzk": 0, "node": 0, "between": 0, "interior": 0,
              "deleted": 0, "cut": 0, "trimmed": 0, "inserts": 0, "kept": 0, "joined": 0, "columns": 0,
              "partitions": 0}
    gone = set()            # ids of the old walls that were deleted
    old_walls = [centred_record(record) for record in old_walls]
    core_walls = [centred_record(record) for record in core_walls]
    core_rects = [wall_plan.wall_rect(record["p0"], record["p1"], record["width"])
                  for record in core_walls if record["width"] >= 0.3]
    facade_runs = plan.get("facade") or plan["exterior"]

    # The sides that border other geometry (read_plan marked them): no insulation, the wall centred on the line.
    kept_facades = []
    for facade in facade_runs:
        inside = [run for run in plan["exterior"] if _run_contains(facade, run)]
        if inside and all(run.get("shared") for run in inside):
            continue
        kept_facades.append(facade)
    facade_runs = kept_facades

    # --- the runs of the self-supporting, МЗК and node walls: each with its centre line (taken on to the walls of the
    # stair nodes) and the run the old walls are matched against
    jobs = []
    for run in plan["exterior"]:
        if run.get("shared"):          # (borders other geometry: centred on the line, no insulation)
            jobs.append({"kind": "shared", "run": run, "type": inner_type, "width": inner_width, "shift": 0.0,
                         "band": (-(inner_width / 2.0 + 0.5), inner_width / 2.0 + 0.5), "towards": run["n"]})
            continue
        jobs.append({"kind": "exterior", "run": run, "type": inner_type, "width": inner_width, "shift": -inner_width / 2.0,
                     "band": (-(inner_width + _BAND_SLACK_FT), facade_width + _BAND_SLACK_FT), "towards": run["n"]})
    for run in plan["mzk"]:
        # The wall goes inside the apartment with its edge on the line between the МЗК and the apartment; where it ends at
        # a stair node it goes with its centre on the line (like the walls of the node).
        shift = 0.0 if run.get("at_node") else mzk_width / 2.0
        jobs.append({"kind": "mzk", "run": run, "type": mzk_type, "width": mzk_width, "shift": shift,
                     "band": (shift - mzk_width / 2.0 - 0.5, shift + mzk_width / 2.0 + 0.5),
                     "towards": (-run["n"][0], -run["n"][1])})
    for run in plan.get("between") or []:      # between apartments the wall goes with its centre on the line between them
        jobs.append({"kind": "between", "run": run, "type": mzk_type, "width": mzk_width, "shift": 0.0,
                     "band": (-(mzk_width / 2.0 + 0.5), mzk_width / 2.0 + 0.5), "towards": (0.0, 1.0)})
    for run in plan.get("node") or []:           # next to the stairs the wall goes with its centre on the edge
        jobs.append({"kind": "node", "run": run, "type": mzk_type, "width": mzk_width, "shift": 0.0,
                     "band": (-(mzk_width / 2.0 + 0.5), mzk_width / 2.0 + 0.5), "towards": (-run["n"][0], -run["n"][1])})
    # A wall between apartments that ends at a МЗК wall (the end of a corridor) goes in line with it: its face on the same
    # line, its body on the same side - so the two walls are one straight wall.
    mzk_lines = []
    for job in jobs:
        if job["kind"] == "mzk":
            n, run = job["run"]["n"], job["run"]
            mzk_lines.append(((run["p0"][0] + n[0] * job["shift"], run["p0"][1] + n[1] * job["shift"]),
                              (run["p1"][0] + n[0] * job["shift"], run["p1"][1] + n[1] * job["shift"])))
    for job in jobs:
        if job["kind"] != "between":
            continue
        run = job["run"]
        bd = wall_plan._norm(wall_plan._sub(run["p1"], run["p0"]))
        bn = (-bd[1], bd[0])
        for m0, m1 in mzk_lines:
            md = wall_plan._norm(wall_plan._sub(m1, m0))
            if abs(bd[0] * md[1] - bd[1] * md[0]) > wall_plan.PARALLEL_SIN:
                continue
            lateral = (m0[0] - run["p0"][0]) * bn[0] + (m0[1] - run["p0"][1]) * bn[1]
            if abs(lateral) > _ALIGN_LATERAL_FT:
                continue
            near = min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in (run["p0"], run["p1"]) for b in (m0, m1))
            if near > _ALIGN_LATERAL_FT + _ALIGN_ALONG_FT:
                continue
            job["run"] = dict(run, p0=(run["p0"][0] + bn[0] * lateral, run["p0"][1] + bn[1] * lateral),
                              p1=(run["p1"][0] + bn[0] * lateral, run["p1"][1] + bn[1] * lateral))
            _log(u"стіна між квартирами (Id лінії {:.2f}; {:.2f}) вирівняна з МЗК-стіною (зсув {:.2f} фт).".format(
                run["p0"][0], run["p0"][1], lateral))
            break

    for job in jobs:
        n = job["run"]["n"]
        line = ((job["run"]["p0"][0] + n[0] * job["shift"], job["run"]["p0"][1] + n[1] * job["shift"]),
                (job["run"]["p1"][0] + n[0] * job["shift"], job["run"]["p1"][1] + n[1] * job["shift"]))
        if core_rects and job["kind"] != "between":
            line = wall_plan.extend_to_rects(line[0], line[1], core_rects, _EXTEND_MAX_FT)
        if core_rects:          # ... and no wall goes INTO a wall of a stair node: it ends at its face
            line = wall_plan.retract_from_rects(line[0], line[1], core_rects)
        job["line"] = line
        # (the run that goes with the taken-on line: the same normal, on the face line)
        job["cover"] = {"p0": (line[0][0] - n[0] * job["shift"], line[0][1] - n[1] * job["shift"]),
                        "p1": (line[1][0] - n[0] * job["shift"], line[1][1] - n[1] * job["shift"]), "n": n}

    covers = {}      # old wall id -> [(job index, (from, to))]
    for index, job in enumerate(jobs):
        for record in old_walls:
            span = wall_plan.covered_span(job["cover"], record["p0"], record["p1"], record["width"] / 2.0,
                                          job["band"][0], job["band"][1], overhang=_OVERHANG_FT)
            if span is not None and span[1] - span[0] >= _MIN_OVERLAP_FT:
                covers.setdefault(record["id"], []).append((index, span))

    def _template(job_index):
        best = None
        for record in old_walls:
            for index, span in covers.get(record["id"], []):
                if index == job_index and (best is None or span[1] - span[0] > best[0]):
                    best = (span[1] - span[0], record["el"])
        if best is None and old_walls:
            return old_walls[0]["el"]
        return best[1] if best else None

    # --- the new walls: the insulation first (one per facade run), then the self-supporting, МЗК and node walls
    facade_jobs = []
    for run in facade_runs:
        template = None
        for index, job in enumerate(jobs):
            if job["kind"] == "exterior" and _run_contains(run, job["run"]):
                template = _template(index)
                break
        line = wall_plan.centre_line(run, facade_width, towards_normal=True)
        wall = _make_wall(document, line, facade_type, level, template, run["n"])
        facade_jobs.append({"run": run, "line": line, "wall": wall})
        made_ids.append(wall.Id)
        result["facade"] += 1

    hosts = []         # every new wall that a window or door can be made on: {"line", "job": {"host", "facade"}}
    bodies = []        # the plan rectangles of the new walls (old walls are cut / trimmed against them)
    for facade in facade_jobs:
        bodies.append(wall_plan.wall_rect(facade["line"][0], facade["line"][1], facade_width))
    for index, job in enumerate(jobs):
        wall = _make_wall(document, job["line"], job["type"], level, _template(index), job["towards"])
        job["host"] = wall
        job["facade"] = next((item for item in facade_jobs if _run_contains(item["run"], job["run"])), None) \
            if job["kind"] == "exterior" else None
        made_ids.append(wall.Id)
        result[job["kind"]] += 1
        hosts.append({"line": job["line"], "job": job})
        bodies.append(wall_plan.wall_rect(job["line"][0], job["line"][1], job["width"]))

    # --- the two layers of every exterior wall are joined (their geometry is brought up to date first)
    if made_ids:
        document.Regenerate()
    for job in jobs:
        if job["kind"] == "exterior" and job.get("facade") is not None:
            n = job["run"]["n"]
            if _join(document, job["host"], job["facade"]["wall"], (-n[0], -n[1])):
                result["joined"] += 1

    kept = set()

    def _rehost(record, spans):
        """The windows and doors of `record` that stand in `spans` (feet from its start) are made again on the nearest new
        wall; False when one could not be (the old wall then stays as it is)."""
        try:
            insert_ids = list(record["el"].FindInserts(False, False, False, True))
        except Exception:
            insert_ids = []
        everything = True
        for insert_id in insert_ids:
            old = document.GetElement(insert_id)
            if not isinstance(old, FamilyInstance) or old.Location is None or not hasattr(old.Location, "Point"):
                continue
            along = _insert_param(record, old.Location.Point)
            if not any(low - 0.05 <= along <= high + 0.05 for low, high in spans):
                continue               # on the part of the wall that stays
            item = _nearest_run(old.Location.Point, hosts)
            if item is None:
                _log(u"«{}» Id {} не має нової стіни поруч - стіну Id {} збережено.".format(
                    agp._element_name(old), dw._id_int(old.Id), record["id"]))
                everything = False
                continue
            job = item["job"]
            try:
                insert_level = document.GetElement(old.LevelId) or level
                new = _remake_insert(document, old, job["host"], item["line"], insert_level)
                made_ids.append(new.Id)
                result["inserts"] += 1
            except Exception:
                _log(u"«{}» Id {} не створено на новій стіні: {} - стіну Id {} збережено.".format(
                    agp._element_name(old), dw._id_int(old.Id), traceback.format_exc(), record["id"]))
                everything = False
                continue
        return everything

    # --- the old walls that go whole: every old insulation layer (the insulation is only on the outside faces, and those
    # are made new), and every wall PARALLEL to a new МЗК / node wall and overlapping it however little (a wall between
    # apartments: only when it is 200 mm thick or more)
    doomed = {}
    for record in old_walls:
        if _is_facade_type(record):
            doomed[record["id"]] = record
    for record in old_walls:          # a wall that touches a wall of a stair node and runs parallel to it goes
        if record["id"] in doomed:
            continue
        for core_rect in core_rects:
            if wall_plan.touching_parallel(core_rect, record["p0"], record["p1"], record["width"] / 2.0):
                doomed[record["id"]] = record
                break
    for job in jobs:
        if job["kind"] not in ("mzk", "node", "between"):
            continue
        rect = wall_plan.wall_rect(job["line"][0], job["line"][1], job["width"])
        for record in old_walls:
            if job["kind"] == "between" and record["width"] < _TWO_HUNDRED_FT:
                continue
            if wall_plan.parallel_overlap(rect, record["p0"], record["p1"], record["width"] / 2.0):
                doomed[record["id"]] = record

    # --- every other thick wall of the apartments (the walls between rooms): the wall goes and what lay OUTSIDE the new
    # walls of it is made again as a wall of the МЗК type, collinear ones as ONE wall. (Thinner walls are trimmed below.)
    replaced = []
    pieces_to_make = []
    for record in old_walls:
        if record["id"] in doomed or record["width"] < _THICK_FT:
            continue
        replaced.append(record)
        for low, high in wall_plan.trim_pieces(record["p0"], record["p1"], bodies, _MIN_PIECE_FT):
            pieces_to_make.append({"p0": _point_on(record, low), "p1": _point_on(record, high), "record": record})
    for run in wall_plan.merge_collinear(pieces_to_make):
        try:
            template = run["members"][0]["record"]["el"]
            wall = _make_wall(document, (run["p0"], run["p1"]), mzk_type, level, template, (0.0, 1.0))
            made_ids.append(wall.Id)
            result["interior"] += 1
            job = {"host": wall, "facade": None}
            hosts.append({"line": (run["p0"], run["p1"]), "job": job})
            bodies.append(wall_plan.wall_rect(run["p0"], run["p1"], mzk_width))
        except Exception:
            _log(u"стіна між кімнатами не створена: {}".format(traceback.format_exc()))
            for member in run["members"]:
                kept.add(member["record"]["id"])
    if pieces_to_make:
        document.Regenerate()
    for record in replaced:
        if record["id"] in kept:
            continue
        if not _rehost(record, [(-1.0e6, 1.0e6)]):
            kept.add(record["id"])

    # --- the old walls on the exterior / МЗК walls: gone when covered completely, cut when covered in part (a wall with an
    # insert that could not be made again stays as it was)
    info = {u"floor": {"members": []}}

    replaced_ids = set(record["id"] for record in replaced)

    def _remove(record, intervals, counter):
        pieces = dw._remaining_intervals(record["length"], intervals)
        try:
            if not pieces:
                document.Delete(record["el"].Id)
                gone.add(record["id"])
                result["deleted"] += 1
            else:
                record["owner"] = u"floor"
                dw._keep_only(document, record, pieces, info)
                result[counter] += 1
        except Exception:
            _log(u"стіну Id {} не видалено/не обрізано: {}".format(record["id"], traceback.format_exc()))

    for record in old_walls:
        if record["id"] not in covers or record["id"] in kept or record["id"] in replaced_ids or record["id"] in doomed:
            continue
        spans = [span for _index, span in covers[record["id"]]]
        if not _rehost(record, spans):
            kept.add(record["id"])
            continue
        _remove(record, spans, "cut")

    for record in replaced:
        if record["id"] in kept:
            continue
        try:
            document.Delete(record["el"].Id)
            gone.add(record["id"])
            result["deleted"] += 1
        except Exception:
            _log(u"стіну Id {} не видалено: {}".format(record["id"], traceback.format_exc()))

    # --- the walls that go whole (their windows and doors are made again on the new walls first)
    for record in doomed.values():
        if record["id"] in kept:
            continue
        if not _rehost(record, [(-1.0e6, 1.0e6)]):
            kept.add(record["id"])
            continue
        try:
            document.Delete(record["el"].Id)
            gone.add(record["id"])
            result["deleted"] += 1
        except Exception:
            _log(u"стіну Id {} не видалено: {}".format(record["id"], traceback.format_exc()))

    # --- the other walls that stand partly inside a new wall are cut to what is outside it (a wall wholly inside goes)
    for record in old_walls:
        if record["id"] in covers or record["id"] in kept or record["id"] in replaced_ids or record["id"] in doomed:
            continue
        pieces = wall_plan.trim_pieces(record["p0"], record["p1"], bodies, _MIN_PIECE_FT)
        if len(pieces) == 1 and pieces[0][0] <= 1e-6 and record["length"] - pieces[0][1] <= 1e-6:
            continue                      # nothing of it is inside a new wall
        removed = _complement(record["length"], pieces)
        if not _rehost(record, removed):
            kept.add(record["id"])
            continue
        _remove(record, removed, "trimmed")
    made_ids.extend(info[u"floor"]["members"])
    result["kept"] = len(kept)

    # --- the insulation of a node that now lies under the new insulation goes (nothing built into it)
    for record in core_walls:
        try:
            if not record.get("isFoam") or record.get("inserts"):
                continue
            for facade in facade_jobs:
                span = wall_plan.covered_span(facade["run"], record["p0"], record["p1"], record["width"] / 2.0,
                                              -0.3, facade_width + _BAND_SLACK_FT)
                if span is not None and span[1] - span[0] >= record["length"] - 0.5:
                    document.Delete(record["el"].Id)
                    result["deleted"] += 1
                    break
        except Exception:
            _log(u"утеплювач вузла Id {} не видалено: {}".format(record.get("id"), traceback.format_exc()))

    # --- the columns go; where nothing stands in the place of a column (no wall) a partition takes its place
    if columns:
        standing = bodies + core_rects + [
            wall_plan.wall_rect(record["p0"], record["p1"], record["width"])
            for record in old_walls if record["id"] not in gone and record["id"] not in replaced_ids]
        template = old_walls[0]["el"] if old_walls else None
        directions = []                      # [(middle of a new wall, its direction)]
        for job in jobs:
            (x0, y0), (x1, y1) = job["line"]
            length = math.hypot(x1 - x0, y1 - y0)
            if length > 1e-6:
                directions.append((((x0 + x1) / 2.0, (y0 + y1) / 2.0), ((x1 - x0) / length, (y1 - y0) / length)))
        for column in columns:
            try:
                box = column.get_BoundingBox(None)
                if box is None:
                    continue
                centre = ((box.Min.X + box.Max.X) / 2.0, (box.Min.Y + box.Max.Y) / 2.0)
                size_x, size_y = box.Max.X - box.Min.X, box.Max.Y - box.Min.Y
                occupied = any(wall_plan.rect_contains(rect, centre, 0.05) for rect in standing)
                document.Delete(column.Id)
                result["columns"] += 1
                if occupied:
                    continue
                line = _partition_line(centre, size_x, size_y, directions)
                wall = _make_wall(document, line, mzk_type, level, template, (0.0, 1.0))
                made_ids.append(wall.Id)
                standing.append(wall_plan.wall_rect(line[0], line[1], mzk_width))
                result["partitions"] += 1
            except Exception:
                _log(u"колону Id {} не замінено: {}".format(dw._id_int(column.Id), traceback.format_exc()))
    return result
