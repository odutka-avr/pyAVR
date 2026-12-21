# -*- coding: utf-8 -*-
"""Prepare the footprint roofs for work: take the small steps and slivers out of their outlines.

Two sides that run parallel (or within PARALLEL_DEG of it) with only a small step between them - or that fold back on one
another and leave a thin tongue or slot - become ONE straight side. It stands on the line of the one of the two that
touches the neighbouring roofs (else of the longer one), and the sides before and after are stretched or cut to meet it.

The functions up to "Revit side" know nothing about Revit. A side is {"a": (x, y), "b": (x, y), "line": bool, "curve": ...}
in feet; the sides of an outline follow one another. Curved sides are never moved.
"""

import math
import traceback

_MM = 1.0 / 304.8
MAX_STEP_FT = 300.0 * _MM          # a step / sliver no wider than this is taken out (real niches are wider)
PARALLEL_DEG = 15.0                # the two sides count as parallel within this
MAX_MOVE_FT = 1000.0 * _MM         # no corner is moved further than this
_CONTACT_FT = 30.0 * _MM           # a side this close to a neighbour's (and parallel within _CONTACT_DEG) touches it
_CONTACT_DEG = 2.0
_MAX_AREA_FT2 = 43.0               # an outline's area may change by this (4 m2) or by _MAX_AREA_SHARE, not more
_MAX_AREA_SHARE = 0.03
_TINY_FT = 1.0 * _MM


def _length(side):
    return math.hypot(side["b"][0] - side["a"][0], side["b"][1] - side["a"][1])


def _unit(side):
    length = _length(side)
    return ((side["b"][0] - side["a"][0]) / length, (side["b"][1] - side["a"][1]) / length)


def _angle(u, v):
    """Degrees (0..180) between two unit vectors."""
    return math.degrees(math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))))


def _parallel(u, v, tolerance=PARALLEL_DEG):
    angle = _angle(u, v)
    return angle <= tolerance or angle >= 180.0 - tolerance


def _off(point, side):
    """Distance of `point` from the line of the side."""
    ux, uy = _unit(side)
    return abs((point[0] - side["a"][0]) * uy - (point[1] - side["a"][1]) * ux)


def _intersect(first, second):
    """Where the lines of two sides cross, or None when they are (nearly) parallel."""
    u, v = _unit(first), _unit(second)
    cross = u[0] * v[1] - u[1] * v[0]
    if abs(cross) < math.sin(math.radians(PARALLEL_DEG)):
        return None
    wx, wy = second["a"][0] - first["a"][0], second["a"][1] - first["a"][1]
    t = (wx * v[1] - wy * v[0]) / cross
    return (first["a"][0] + u[0] * t, first["a"][1] + u[1] * t)


def _line(a, b):
    return {"a": a, "b": b, "line": True, "curve": None}


def area(sides):
    """Signed area (curved sides by their chords)."""
    return sum(side["a"][0] * side["b"][1] - side["b"][0] * side["a"][1] for side in sides) / 2.0


def _merge_collinear(sides):
    """Straight sides that simply go on are one side; sides of no length go."""
    sides = [dict(side) for side in sides]
    changed = True
    while changed and len(sides) > 3:
        changed = False
        for index in range(len(sides)):
            current, following = sides[index], sides[(index + 1) % len(sides)]
            if current["line"] and _length(current) < _TINY_FT:
                following["a"] = current["a"]
                del sides[index]
                changed = True
                break
            if (current["line"] and following["line"] and _length(following) >= _TINY_FT
                    and _angle(_unit(current), _unit(following)) < 0.2 and _off(following["b"], current) < _TINY_FT):
                sides[index] = _line(current["a"], following["b"])
                del sides[(index + 1) % len(sides)]
                changed = True
                break
    return sides


def _jogs(sides, max_step):
    """[(step size, first side, last side)] - the places where two (nearly) parallel sides are joined by a small step, or
    fold back on one another. Smallest first."""
    count = len(sides)
    found = []
    for index in range(count):
        before, here, after = sides[index - 1], sides[index], sides[(index + 1) % count]
        if not (before["line"] and here["line"]):
            continue
        # a short side between two parallel ones
        step = _length(here)
        if (after["line"] and step <= max_step and _length(before) > step and _length(after) > step
                and _parallel(_unit(before), _unit(after))):
            folds = _angle(_unit(before), _unit(after)) > 90.0
            short, long_ = sorted((before, after), key=_length)
            if not folds or max(_off(short["a"], long_), _off(short["b"], long_)) <= max_step:
                found.append((step, (index - 1) % count, (index + 1) % count))
        # a side that runs straight back along the one before it
        if _angle(_unit(before), _unit(here)) >= 180.0 - PARALLEL_DEG:
            short, long_ = sorted((before, here), key=_length)
            width = max(_off(short["a"], long_), _off(short["b"], long_))
            if width <= max_step:
                found.append((width, (index - 1) % count, index))
    return sorted(found)


def contact(side, neighbours):
    """How much of the side's length runs along the sides of the neighbours [((x, y), (x, y))]."""
    u = _unit(side)
    length = _length(side)
    total = 0.0
    for a, b in neighbours:
        other = _line(a, b)
        if _length(other) < _TINY_FT or not _parallel(u, _unit(other), _CONTACT_DEG):
            continue
        ends = sorted((p[0] - side["a"][0]) * u[0] + (p[1] - side["a"][1]) * u[1] for p in (a, b))
        low, high = max(0.0, ends[0]), min(length, ends[1])
        if high <= low:
            continue
        middle = (low + high) / 2.0
        point = (side["a"][0] + u[0] * middle, side["a"][1] + u[1] * middle)
        if _off(point, other) <= _CONTACT_FT:
            total += high - low
    return min(total, length)


def _straighten(sides, first, last, neighbours, max_step):
    """The sides with the run first..last (and whatever goes on along the same line) replaced by one straight side, or None
    when that cannot be done without moving something it must not."""
    count = len(sides)
    candidates = [index for index in (first, last) if _length(sides[index]) > max_step]
    if not candidates:
        return None
    master = sides[max(candidates, key=lambda i: (round(contact(sides[i], neighbours), 1), _length(sides[i])))]
    u = _unit(master)

    def _goes_on(index):
        side = sides[index % count]
        return (side["line"] and _parallel(_unit(side), u) and _off(side["a"], master) <= max_step
                and _off(side["b"], master) <= max_step)

    run = [(first + k) % count for k in range((last - first) % count + 1)]
    for direction in (1, -1):
        while len(run) < count - 2:
            end = run[-1] if direction == 1 else run[0]
            near, far = (end + direction) % count, (end + 2 * direction) % count
            if near in run:
                break
            if _goes_on(near):
                added = [near]
            elif sides[near]["line"] and _length(sides[near]) <= max_step and far not in run and _goes_on(far):
                added = [near, far]
            else:
                break
            for index in added:
                run.insert(len(run) if direction == 1 else 0, index)
    if len(run) > count - 2:
        return None

    before, after = sides[(run[0] - 1) % count], sides[(run[-1] + 1) % count]
    if not (before["line"] and after["line"]):
        return None
    p, q = _intersect(before, master), _intersect(master, after)
    if p is None or q is None:
        return None
    old_p, old_q = sides[run[0]]["a"], sides[run[-1]]["b"]
    if (math.hypot(p[0] - old_p[0], p[1] - old_p[1]) > MAX_MOVE_FT
            or math.hypot(q[0] - old_q[0], q[1] - old_q[1]) > MAX_MOVE_FT):
        return None
    # none of the three sides may turn the other way round
    for start, finish, direction in ((before["a"], p, _unit(before)), (p, q, u), (q, after["b"], _unit(after))):
        if (finish[0] - start[0]) * direction[0] + (finish[1] - start[1]) * direction[1] <= _TINY_FT:
            return None

    result = []
    index = (run[-1] + 1) % count
    while index != run[0]:
        result.append(dict(sides[index]))
        index = (index + 1) % count
    result[0]["a"] = q
    result[-1]["b"] = p
    result.append(_line(p, q))
    return result


def _crosses(a, b, c, d):
    def _turn(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return _turn(a, b, c) * _turn(a, b, d) < -1e-9 and _turn(c, d, a) * _turn(c, d, b) < -1e-9


def is_simple(sides):
    count = len(sides)
    for i in range(count):
        for j in range(i + 2, count):
            if i == 0 and j == count - 1:
                continue
            if _crosses(sides[i]["a"], sides[i]["b"], sides[j]["a"], sides[j]["b"]):
                return False
    return True


def clean(sides, neighbours=(), max_step=MAX_STEP_FT):
    """The outline without its small steps and slivers: (new sides, how many were taken out), or (None, 0) when there is
    nothing to take out (or the result would not be a sound outline of about the same area)."""
    result = _merge_collinear(sides)
    done = 0
    for _round in range(len(sides)):
        if len(result) <= 3:
            break
        for _size, first, last in _jogs(result, max_step):
            straight = _straighten(result, first, last, neighbours, max_step)
            if straight is not None:
                result = _merge_collinear(straight)
                done += 1
                break
        else:
            break
    if not done:
        return None, 0
    old_area, new_area = area(sides), area(result)
    allowed = max(_MAX_AREA_FT2, _MAX_AREA_SHARE * abs(old_area))
    if len(result) < 3 or old_area * new_area <= 0 or abs(new_area - old_area) > allowed or not is_simple(result):
        return None, 0
    return result, done


# ------------------------------------------------------------------ Revit side

def _log(text):
    import apartment_group_placement as agp
    agp._log(u"[ROOF CLEANUP] " + text)


def _id_int(element_id):
    try:
        return int(element_id.IntegerValue)
    except Exception:
        return int(element_id.Value)


def _near(p, q):
    return abs(p.X - q.X) < 1e-3 and abs(p.Y - q.Y) < 1e-3


def _loop_sides(curves):
    """The curves of one sketch loop as sides in order along the loop, or None when they are no closed chain."""
    from Autodesk.Revit.DB import Line

    ordered = []
    rest = list(curves)
    if len(rest) < 2:
        return None
    ordered.append(rest.pop(0))
    while rest:
        end = ordered[-1].GetEndPoint(1)
        for index, curve in enumerate(rest):
            if _near(curve.GetEndPoint(0), end):
                ordered.append(rest.pop(index))
                break
            if _near(curve.GetEndPoint(1), end):
                ordered.append(rest.pop(index).CreateReversed())
                break
        else:
            return None
    if not _near(ordered[-1].GetEndPoint(1), ordered[0].GetEndPoint(0)):
        return None
    sides = []
    for curve in ordered:
        a, b = curve.GetEndPoint(0), curve.GetEndPoint(1)
        sides.append({"a": (a.X, a.Y), "b": (b.X, b.Y), "line": isinstance(curve, Line), "curve": curve})
    return sides


def _read_loops(roof):
    """[sides] of every loop of the roof's sketch, the outer (biggest) one first; None when the sketch cannot be read, or
    the roof slopes (it is then no flat footprint)."""
    loops = []
    profiles = roof.GetProfiles()
    for loop in profiles:
        curves = []
        for model_curve in loop:
            if roof.get_DefinesSlope(model_curve):
                return None
            curves.append(model_curve.GeometryCurve)
        sides = _loop_sides(curves)
        if sides is None:
            return None
        loops.append(sides)
    loops.sort(key=lambda sides: -abs(area(sides)))
    return loops or None


def _curve_array(loops, z):
    from Autodesk.Revit.DB import CurveArray, Line, XYZ

    array = CurveArray()
    for sides in loops:
        for side in sides:
            if side["line"]:
                array.Append(Line.CreateBound(XYZ(side["a"][0], side["a"][1], z), XYZ(side["b"][0], side["b"][1], z)))
            else:
                array.Append(side["curve"])
    return array


def _copy_parameters(source, target):
    from Autodesk.Revit.DB import StorageType

    for parameter in source.Parameters:
        try:
            if parameter.IsReadOnly or not parameter.HasValue:
                continue
            other = target.get_Parameter(parameter.Definition)
            if other is None or other.IsReadOnly:
                continue
            if parameter.StorageType == StorageType.String:
                other.Set(parameter.AsString() or u"")
            elif parameter.StorageType == StorageType.Integer:
                other.Set(parameter.AsInteger())
            elif parameter.StorageType == StorageType.Double:
                other.Set(parameter.AsDouble())
            elif parameter.StorageType == StorageType.ElementId:
                other.Set(parameter.AsElementId())
        except Exception:
            continue


def _rebuild(document, roof, loops, shared_groups=()):
    """A roof like `roof` with the outline `loops`, in its place (the API cannot take a line out of a roof's sketch).
    Keeps the type, level, parameters and in which plans it is hidden. Its model group is made again under the SAME NAME -
    unless it is one of `shared_groups` (ids of groups whose type stands in the model more than once): that one is
    ungrouped and left so (two different groups cannot share a name; the user's rule). Returns the new roof."""
    import clr
    from Autodesk.Revit.DB import ElementId, FilteredElementCollector, ModelCurveArray, ViewPlan
    from System.Collections.Generic import List

    level = document.GetElement(roof.LevelId)
    z = loops[0][0]["curve"].GetEndPoint(0).Z

    members, group_name, group_type_id = [], None, None      # (group_name: set when the group is to be made again)
    if roof.GroupId != ElementId.InvalidElementId:
        import apartment_group_placement as agp

        old_id = _id_int(roof.Id)
        group = document.GetElement(roof.GroupId)
        name = agp._element_name(group.GroupType)
        if _id_int(group.Id) not in shared_groups:
            if group.GetAvailableAttachedDetailGroupTypeIds().Count:
                raise Exception(u"у групи «{}» є прикріплені групи деталей: вони зникли б разом зі старою групою".format(name))
            group_name, group_type_id = name, group.GroupType.Id
        freed = group.UngroupMembers()
        if group_name is None:
            _log(u"групу «{}» розгруповано і не створено знову: вона стоїть у моделі в кількох копіях.".format(name))
        else:
            members = [i for i in freed if _id_int(i) != old_id]
    hidden_in = []
    for view in FilteredElementCollector(document).OfClass(ViewPlan):
        try:
            if not view.IsTemplate and view.GenLevel is not None and view.GenLevel.Id == roof.LevelId and roof.IsHidden(view):
                hidden_in.append(view)
        except Exception:
            continue

    model_curves = clr.Reference[ModelCurveArray](ModelCurveArray())
    new_roof = document.Create.NewFootPrintRoof(_curve_array(loops, z), level, roof.RoofType, model_curves)
    for model_curve in model_curves.Value:
        new_roof.set_DefinesSlope(model_curve, False)
    _copy_parameters(roof, new_roof)
    if roof.Pinned:
        roof.Pinned = False
    # What belongs to an element (a roof's sketch and its lines) comes into a group with its owner and may not be listed.
    dependents = set()
    for member_id in ([roof.Id] + members if group_name is not None else []):
        element = document.GetElement(member_id)
        if element is None:
            continue
        own = _id_int(member_id)
        dependents.update(_id_int(i) for i in element.GetDependentElements(None) if _id_int(i) != own)
    old_unique_id = roof.UniqueId
    document.Delete(roof.Id)

    for view in hidden_in:
        try:
            view.HideElements(List[ElementId]([new_roof.Id]))
        except Exception:
            _log(u"новий дах не приховано на виді Id {}.".format(_id_int(view.Id)))
    if group_name is not None:
        ids = List[ElementId]()
        for member_id in members:
            if _id_int(member_id) not in dependents and document.GetElement(member_id) is not None:
                ids.Add(member_id)
        ids.Add(new_roof.Id)
        # (a failure goes to the caller, which rolls the whole change back: the group is never lost or renamed)
        document.Regenerate()
        old_type = document.GetElement(group_type_id)
        if old_type is not None and old_type.Groups.Size == 0:
            document.Delete(group_type_id)          # (the old, now empty group type holds the name)
        document.Create.NewGroup(ids).GroupType.Name = group_name
    try:
        import created_views
        created_views.replace_roof(document, old_unique_id, new_roof.UniqueId)
    except Exception:
        _log(u"запис про поворот виду не оновлено: {}".format(traceback.format_exc()))
    return new_roof


def _outline_segments(loops):
    return [(side["a"], side["b"]) for side in loops[0] if side["line"]]


def clean_roofs(document, roofs):
    """Take the small steps and slivers out of `roofs` (the footprints picked for a plan). The apartments go first (the
    biggest first), then the МЗК, each one lined up with the others as they are by then; the stair/lift node and roofs
    that have an apartment placed on them are left as they are. Returns {old id: new roof}. Opens its own transaction."""
    from Autodesk.Revit.DB import ElementId, SubTransaction, Transaction

    import apartment_groups
    import placed_apartments
    import stair_core

    picker = apartment_groups._picker()
    picker.doc = document
    occupied = set(entry.get("roofId") for entry in placed_apartments.live_entries(document))

    items = []
    for roof in roofs:
        try:
            type_name = str(picker._element_name(document.GetElement(roof.GetTypeId())) or u"").strip().lower()
            loops = _read_loops(roof)
        except Exception:
            _log(u"контур даху Id {} не прочитано: {}".format(_id_int(roof.Id), traceback.format_exc()))
            continue
        if loops is None:
            continue
        items.append({
            "id": _id_int(roof.Id), "roof": roof, "loops": loops,
            "fixed": stair_core._is_core_type(type_name) or _id_int(roof.Id) in occupied,
            "rank": (picker._MZK_TYPE_NAME_SUBSTRING in type_name, -abs(area(loops[0]))),
        })

    # Told before anything is changed: ungrouping one copy must not make the next one look like the only one.
    shared = set()
    for item in items:
        group_id = item["roof"].GroupId
        if group_id != ElementId.InvalidElementId and document.GetElement(group_id).GroupType.Groups.Size > 1:
            shared.add(_id_int(group_id))

    replaced = {}
    transaction = Transaction(document, u"Froglet: виправити контури плям")
    transaction.Start()
    try:
        for item in sorted(items, key=lambda i: i["rank"]):
            if item["fixed"]:
                continue
            neighbours = [segment for other in items if other is not item for segment in _outline_segments(other["loops"])]
            outline, done = clean(item["loops"][0], neighbours)
            if outline is None:
                continue
            loops = [outline] + item["loops"][1:]
            part = SubTransaction(document)
            part.Start()
            try:
                new_roof = _rebuild(document, item["roof"], loops, shared)
                part.Commit()
            except Exception:
                part.RollBack()
                _log(u"дах Id {} не виправлено: {}".format(item["id"], traceback.format_exc()))
                continue
            replaced[item["id"]] = new_roof
            item["loops"] = loops
            _log(u"дах Id {} виправлено (прибрано виступів/сходинок: {}), новий Id {}.".format(
                item["id"], done, _id_int(new_roof.Id)))
        transaction.Commit()
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    return replaced
