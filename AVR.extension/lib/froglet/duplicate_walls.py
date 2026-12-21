# -*- coding: utf-8 -*-
"""«Видалення дублюючих міжквартирних стін».

For the picked apartments (model groups):
  1. every picked group is ungrouped and its group type deleted from the
     project browser (a type still used by another instance is kept);
  2. walls of DIFFERENT picked apartments that overlap each other (parallel,
     overlapping along their length, bodies overlapping) are duplicates - one
     wall of each pair is deleted. A wall that carries doors/windows is kept
     in preference; otherwise the one with the higher Id goes;
  3. every apartment is grouped again, as its own group, under its old name.

All in one TransactionGroup: any failure rolls everything back.
"""

import math
import traceback

import apartment_group_placement as agp
import backend_api
import placed_apartments

from Autodesk.Revit.DB import (
    BuiltInCategory, ElementId, ElementTransformUtils, FamilyInstance, Group, Line, Transaction,
    TransactionGroup, TransactionStatus, Transform, Wall, XYZ,
)
from System.Collections.Generic import List

_PARALLEL_SIN = math.sin(math.radians(3.0))


def _log(message):
    agp._log(u"[DUPLICATE WALLS] " + message)


def _id_int(element_id):
    try:
        return int(element_id.Value)
    except Exception:
        return int(element_id.IntegerValue)


def _transaction(document, name):
    transaction = Transaction(document, name)
    transaction.Start()
    agp.apply_silent_failure_handling(transaction)
    return transaction


def _commit(transaction):
    status = transaction.Commit()
    if status != TransactionStatus.Committed:
        raise Exception(u"транзакцію не завершено ({})".format(status))


def _wall_record(wall, owner):
    try:
        curve = wall.Location.Curve
    except Exception:
        return None
    if not isinstance(curve, Line):
        return None
    p0, p1 = curve.GetEndPoint(0), curve.GetEndPoint(1)
    length = math.hypot(p1.X - p0.X, p1.Y - p0.Y)
    if length < 1e-6:
        return None
    try:
        insert_ids = list(wall.FindInserts(True, True, True, True))
        insert_count = len(insert_ids)
    except Exception:
        insert_ids, insert_count = [], 0
    # where the doors / windows are along the wall (feet from its start): a wall that is cut keeps them in one piece
    dx, dy = (p1.X - p0.X) / length, (p1.Y - p0.Y) / length
    insert_ts = []
    for insert_id in insert_ids:
        try:
            element = wall.Document.GetElement(insert_id)
            try:
                point = element.Location.Point
            except Exception:
                box = element.get_BoundingBox(None)
                point = XYZ((box.Min.X + box.Max.X) / 2.0, (box.Min.Y + box.Max.Y) / 2.0, 0.0)
            insert_ts.append((point.X - p0.X) * dx + (point.Y - p0.Y) * dy)
        except Exception:
            continue
    return {
        "el": wall, "id": _id_int(wall.Id), "owner": owner,
        "p0": (p0.X, p0.Y), "p1": (p1.X, p1.Y), "z": p0.Z, "length": length,
        "dir": ((p1.X - p0.X) / length, (p1.Y - p0.Y) / length),
        "width": wall.Width, "inserts": insert_count > 0, "insert_count": insert_count, "insertTs": insert_ts,
        "dims": len(_dimension_ids_of(wall)),
        # What the planners need to know about the wall's TYPE (so they never touch
        # the Revit element): the foam facade layer and the mineral-wool facade layer.
        "isFoam": _is_foam_facade_wall(wall), "isFacade": _is_facade_wall(wall),
    }


def _dimension_ids_of(wall):
    """Ids of the dimensions that are tied to `wall`."""
    try:
        from Autodesk.Revit.DB import Dimension, ElementClassFilter
        return list(wall.GetDependentElements(ElementClassFilter(Dimension)))
    except Exception:
        return []


def _core_walls(document, entries):
    """Walls of the stair/lift cores (groups recorded as cores, plus any other
    model group whose type name says "Stairs"), read from their groups."""
    group_ids = set()
    try:
        for uid in placed_apartments.live_cores(document).values():
            element = document.GetElement(uid)
            if isinstance(element, Group):
                group_ids.add(_id_int(element.Id))
    except Exception:
        pass

    apartment_ids = set(entries)
    from Autodesk.Revit.DB import FilteredElementCollector
    for group in FilteredElementCollector(document).OfClass(Group):
        try:
            if group.ViewSpecific or _id_int(group.Id) in apartment_ids:
                continue
            if u"stairs" in (agp._element_name(group.GroupType) or u"").lower():
                group_ids.add(_id_int(group.Id))
        except Exception:
            continue

    walls = []
    for group_id in group_ids:
        group = document.GetElement(ElementId(int(group_id)))
        for member_id in group.GetMemberIds():
            element = document.GetElement(member_id)
            if isinstance(element, Wall):
                record = _wall_record(element, u"core")
                if record is not None:
                    walls.append(record)
    return walls


_MIN_PIECE_FT = 0.5            # a stub shorter than this is not worth keeping


def _remaining_intervals(length, cut_intervals):
    """The stretches of a wall of `length` that are left once `cut_intervals`
    are taken off; stubs shorter than _MIN_PIECE_FT are dropped."""
    merged = []
    for low, high in sorted(cut_intervals):
        if merged and low <= merged[-1][1] + 1e-6:
            merged[-1] = (merged[-1][0], max(merged[-1][1], high))
        else:
            merged.append((low, high))

    pieces, cursor = [], 0.0
    for low, high in merged:
        if low > cursor:
            pieces.append((cursor, low))
        cursor = max(cursor, high)
    if cursor < length:
        pieces.append((cursor, length))
    return [(a, b) for a, b in pieces if b - a >= _MIN_PIECE_FT]


def _keep_only(document, record, pieces, info):
    """Make the wall cover only `pieces` (feet from its start): the first piece
    is the wall itself shortened, every further piece a copy of it."""
    wall = record["el"]
    curve = wall.Location.Curve
    start, end = curve.GetEndPoint(0), curve.GetEndPoint(1)
    span = start.DistanceTo(end)
    unit = XYZ((end.X - start.X) / span, (end.Y - start.Y) / span, (end.Z - start.Z) / span)

    def _segment(a, b):
        return Line.CreateBound(
            XYZ(start.X + unit.X * a, start.Y + unit.Y * a, start.Z + unit.Z * a),
            XYZ(start.X + unit.X * b, start.Y + unit.Y * b, start.Z + unit.Z * b),
        )

    # Copies first, from the untouched wall; then the wall is shortened.
    for a, b in pieces[1:]:
        new_ids = list(ElementTransformUtils.CopyElement(document, wall.Id, XYZ(0.0, 0.0, 0.0)))
        copy = document.GetElement(new_ids[0])
        copy.Location.Curve = _segment(a, b)
        info[record["owner"]]["members"].append(new_ids[0])
    wall.Location.Curve = _segment(*pieces[0])


def _columns_of(document, info):
    """The structural columns among the ungrouped apartments' members, each
    with its plan rectangle."""
    columns = []
    wanted = (int(BuiltInCategory.OST_StructuralColumns), int(BuiltInCategory.OST_Columns))
    for group_id, item in info.items():
        for member_id in item["members"]:
            element = document.GetElement(member_id)
            if not isinstance(element, FamilyInstance) or element.Category is None:
                continue
            if _id_int(element.Category.Id) not in wanted:
                continue
            box = element.get_BoundingBox(None)
            if box is None:
                continue
            columns.append({
                "el": element, "id": _id_int(element.Id), "owner": group_id,
                "rect": (box.Min.X, box.Min.Y, box.Max.X, box.Max.Y),
            })
    return columns


def _reference_side(document, reference):
    """(wall Id, side) of a reference to a plane face of a straight wall - side is
    +1 or -1 depending on which side of the wall's centre line the face is on -
    or None for anything else."""
    try:
        wall = document.GetElement(reference.ElementId)
        if not isinstance(wall, Wall):
            return None
        face = wall.GetGeometryObjectFromReference(reference)
        origin = face.Origin
        curve = wall.Location.Curve
        start, end = curve.GetEndPoint(0), curve.GetEndPoint(1)
        length = math.hypot(end.X - start.X, end.Y - start.Y)
        if length < 1e-9:
            return None
        normal = (-(end.Y - start.Y) / length, (end.X - start.X) / length)
        side = (origin.X - start.X) * normal[0] + (origin.Y - start.Y) * normal[1]
        return (_id_int(wall.Id), 1 if side > 0 else -1)
    except Exception:
        return None


def _face_reference(document, wall_id, side):
    """A reference to the face of the wall on the given side of its centre line."""
    from Autodesk.Revit.DB import HostObjectUtils, ShellLayerType

    wall = document.GetElement(ElementId(int(wall_id)))
    if not isinstance(wall, Wall):
        return None
    for shell in (ShellLayerType.Exterior, ShellLayerType.Interior):
        try:
            for reference in HostObjectUtils.GetSideFaces(wall, shell):
                found = _reference_side(document, reference)
                if found and found[1] == side:
                    return reference
        except Exception:
            continue
    return None


def _snapshot_dimensions(document, info):
    """For every dimension tied to a wall of the ungrouped apartments: its view,
    line, type and, per reference, the wall face (which side of the wall) it
    measures to - so it can be put back on that face after the walls were
    moved/trimmed."""
    from Autodesk.Revit.DB import Dimension

    dim_ids = set()
    for item in info.values():
        for member_id in item["members"]:
            element = document.GetElement(member_id)
            if isinstance(element, Wall):
                for dim_id in _dimension_ids_of(element):
                    dim_ids.add(_id_int(dim_id))

    snapshots = []
    for dim_id in dim_ids:
        dimension = document.GetElement(ElementId(dim_id))
        if not isinstance(dimension, Dimension):
            continue
        try:
            references = dimension.References
            sides = [_reference_side(document, references.get_Item(i)) for i in range(references.Size)]
            if not any(sides):
                continue
            snapshots.append({
                "id": dim_id, "view": dimension.OwnerViewId, "line": dimension.Curve,
                "type": dimension.GetTypeId(), "sides": sides,
            })
        except Exception:
            continue
    return snapshots


def _repair_dimensions(document, snapshots):
    """Put every dimension back on the wall faces it measured to. A dimension
    that Revit re-pointed to another face (a wall was moved, split or deleted) is
    made again with the right faces, in its old view, line and type, and the
    wrong one is deleted. Returns how many were repaired."""
    from Autodesk.Revit.DB import Dimension, ReferenceArray

    repaired = 0
    for snapshot in snapshots:
        try:
            dimension = document.GetElement(ElementId(snapshot["id"]))
            view = document.GetElement(snapshot["view"])
            if view is None:
                continue

            if isinstance(dimension, Dimension):
                current = dimension.References
                flipped = []
                for index, wanted in enumerate(snapshot["sides"]):
                    if wanted is None or index >= current.Size:
                        continue
                    now = _reference_side(document, current.get_Item(index))
                    if now is None or now[0] != wanted[0] or now[1] != wanted[1]:
                        flipped.append(index)
                if not flipped:
                    continue
                references = ReferenceArray()
                usable = True
                for index in range(current.Size):
                    reference = current.get_Item(index)
                    if index in flipped:
                        reference = _face_reference(document, *snapshot["sides"][index])
                        if reference is None:
                            usable = False
                            break
                    references.Append(reference)
            else:
                # Revit removed it with a wall: make it again if every reference
                # can be found.
                references = ReferenceArray()
                usable = all(snapshot["sides"])
                for wanted in snapshot["sides"]:
                    if not usable:
                        break
                    reference = _face_reference(document, *wanted)
                    if reference is None:
                        usable = False
                        break
                    references.Append(reference)

            if not usable:
                continue
            new_dimension = document.Create.NewDimension(view, snapshot["line"], references)
            try:
                dimension_type = document.GetElement(snapshot["type"])
                if dimension_type is not None and new_dimension.DimensionType.Id != dimension_type.Id:
                    new_dimension.DimensionType = dimension_type
            except Exception:
                pass
            if isinstance(dimension, Dimension):
                document.Delete(dimension.Id)
            repaired += 1
        except Exception:
            _log(u"  розмір Id {} не вдалося виправити: {}".format(snapshot["id"], traceback.format_exc()))
    return repaired


def _free_attached_detail_groups(document, group):
    """Ungroup the detail groups attached to `group` (its "D" dimensions and "T"
    tags): their members stay as ordinary elements. Returns how many groups
    were ungrouped."""
    from Autodesk.Revit.DB import FilteredElementCollector

    attached = []
    for candidate in FilteredElementCollector(document).OfClass(Group):
        try:
            if candidate.ViewSpecific and candidate.AttachedParentId == group.Id:
                attached.append(candidate)
        except Exception:
            continue

    freed = 0
    for detail_group in attached:
        try:
            detail_group.UngroupMembers()
            freed += 1
        except Exception:
            _log(u"  прикріплену групу не вдалося розгрупувати: {}".format(traceback.format_exc()))
    if freed:
        _log(u"  прикріплених груп (розміри/позначки) відокремлено: {} - вони залишаться.".format(freed))
    return freed


def _tag_angle_parameter(tag):
    """The tag's rotation parameter ("Angle"), or None."""
    from Autodesk.Revit.DB import BuiltInParameter

    for lookup in (
        lambda: tag.get_Parameter(BuiltInParameter.TAG_ANGLE_PARAM),
        lambda: tag.LookupParameter(u"Angle"),
        lambda: tag.LookupParameter(u"Кут"),
    ):
        try:
            parameter = lookup()
        except Exception:
            parameter = None
        if parameter is not None and not parameter.IsReadOnly:
            return parameter
    return None


def _upright_room_tags(document, info):
    """The room tags of the apartments (the framed apartment tag included) turn
    with the apartment when it was placed rotated, and stay turned once the
    detail groups they sat in are ungrouped - their text then runs sideways.
    Set their Angle to 0, so they read horizontally in the view. Returns how
    many tags were turned back."""
    from Autodesk.Revit.DB import BuiltInParameter, FilteredElementCollector
    from Autodesk.Revit.DB.Architecture import Room, RoomTag

    room_ids = set()
    for item in info.values():
        new_id = item.get("new_group_id")
        group = document.GetElement(new_id) if new_id is not None else None
        if group is None or not group.IsValidObject:
            continue
        for member_id in group.GetMemberIds():
            if isinstance(document.GetElement(member_id), Room):
                room_ids.add(_id_int(member_id))
    if not room_ids:
        return 0

    fixed = checked = without_parameter = 0
    transaction = _transaction(document, u"Upright room tags")
    try:
        for tag in FilteredElementCollector(document).OfCategory(BuiltInCategory.OST_RoomTags).WhereElementIsNotElementType():
            try:
                if not isinstance(tag, RoomTag):
                    continue
                room = tag.Room
                if room is None or _id_int(room.Id) not in room_ids:
                    continue
                checked += 1
                changed = False

                angle = _tag_angle_parameter(tag)
                if angle is None:
                    without_parameter += 1
                elif abs(angle.AsDouble()) > 1e-6:
                    angle.Set(0.0)
                    changed = True

                # A tag turned by a quarter turn can also come out as "Vertical".
                for orientation_id in (BuiltInParameter.ROOM_TAG_ORIENTATION_PARAM, BuiltInParameter.TAG_ORIENTATION_PARAM):
                    try:
                        orientation = tag.get_Parameter(orientation_id)
                        if orientation is not None and not orientation.IsReadOnly and orientation.AsInteger() != 0:
                            orientation.Set(0)
                            changed = True
                    except Exception:
                        pass

                if changed:
                    fixed += 1
            except Exception:
                _log(u"  позначку Id {} вирівняти не вдалося: {}".format(_id_int(tag.Id), traceback.format_exc()))
        _commit(transaction)
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    _log(u"  позначки приміщень: перевірено {}, повернуто горизонтально {}{}.".format(
        checked, fixed, u", без параметра кута {}".format(without_parameter) if without_parameter else u""))
    return fixed


def _unique_type_name(document, group, wanted):
    """Give `group`'s type `wanted`, or wanted + " 2", " 3"... if taken."""
    name = wanted
    for number in range(2, 200):
        try:
            group.GroupType.Name = name
            return name
        except Exception:
            name = u"{} {}".format(wanted, number)
    return None


_SIDE_PARALLEL_SIN = math.sin(math.radians(5.0))


_BEDROOM_MIN_SMALL_FT = 2.9 / 0.3048     # a bedroom (type 1) stays at least 2900 x 3600 mm
_BEDROOM_MIN_BIG_FT = 3.6 / 0.3048
_ENTRY_ROOM_MIN_FT = 1.6 / 0.3048         # the room with the main door stays at least 1600 mm wide
_LOGGIA_MIN_SMALL_FT = 1.5 / 0.3048       # a loggia / balcony stays at least 3000 x 1500 mm
_LOGGIA_MIN_BIG_FT = 3.0 / 0.3048
_KITCHEN_MIN_FT = 2.3 / 0.3048            # "Кухня-їдальня": the room's narrowest part at least 2300 mm
_CORRIDOR_MIN_FT = 1.6 / 0.3048           # "Коридор": no side shorter than 1600 mm
_BATH_MIN_SMALL_FT = 2.1 / 0.3048         # a combined bathroom ("Суміщений санвузол") stays at least 2100 x 2400 mm
_BATH_MIN_BIG_FT = 2.4 / 0.3048


_unfitted = {}                 # footprint (roof) id -> {"name", "gap" (feet, the largest), "walls"}


def reset_unfitted():
    _unfitted.clear()


def unfitted_apartments():
    """[(footprint id, {"name", "gap", "walls"})] of the apartments whose walls could not be put on
    the footprint's side without shrinking a room below its minimum (since reset_unfitted)."""
    return list(_unfitted.items())


_NO_OVERLAP_PUSH_MAX_FT = 3.0    # an item is never pushed further than this (~0.9 m) out of a wall
_BIG_ITEM_FT = 8.0                # items longer than this (~2.4 m) are not checked


def _loose_items(document, info):
    """[(owner, element, bounding box)]: furniture, casework, generic models and
    plumbing fixtures of the apartments that are not hosted on anything."""
    wanted = (
        int(BuiltInCategory.OST_Furniture), int(BuiltInCategory.OST_GenericModel),
        int(BuiltInCategory.OST_PlumbingFixtures), int(BuiltInCategory.OST_Casework),
    )
    result = []
    for group_id, item in info.items():
        for member_id in item["members"]:
            element = document.GetElement(member_id)
            if not isinstance(element, FamilyInstance) or element.Category is None:
                continue
            if _id_int(element.Category.Id) not in wanted:
                continue
            try:
                if element.Host is not None:
                    continue
            except Exception:
                pass
            result.append((group_id, element))
    return result


def _wall_overlap(rect, wall):
    """(push towards +normal, push towards -normal) that takes the plan rectangle
    out of the wall's body, or None when they do not overlap."""
    min_x, min_y, max_x, max_y = rect
    d = wall["dir"]
    n = (-d[1], d[0])
    p0 = wall["p0"]
    along, across = [], []
    for x in (min_x, max_x):
        for y in (min_y, max_y):
            rel_x, rel_y = x - p0[0], y - p0[1]
            along.append(rel_x * d[0] + rel_y * d[1])
            across.append(rel_x * n[0] + rel_y * n[1])
    half = wall["width"] / 2.0
    if min(max(along), wall["length"]) - max(min(along), 0.0) < _FOLLOW_OVERLAP_FT:
        return None
    if min(across) >= half - 0.02 or max(across) <= -half + 0.02:
        return None
    return half - min(across), max(across) + half


def _overlap_pairs(items, records):
    """{(item id, wall id)} of the items whose plan box is inside a wall body."""
    pairs = set()
    for owner, element in items:
        box = element.get_BoundingBox(None)
        if box is None:
            continue
        rect = (box.Min.X, box.Min.Y, box.Max.X, box.Max.Y)
        for record in records.get(owner, []):
            if _wall_overlap(rect, record) is not None:
                pairs.add((_id_int(element.Id), record["id"]))
    return pairs


def _clear_items_from_walls(document, items, records, before):
    """After the walls were moved/stretched: an item that now stands IN a wall it
    was not in before is pushed out of it, across the wall, to the side its centre
    is on. (Covers the walls that were stretched, trimmed or pushed by others.)"""
    document.Regenerate()
    fresh = {}
    for owner, owner_records in records.items():
        for record in owner_records:
            new = _wall_record(record["el"], owner)
            if new is not None:
                fresh.setdefault(owner, []).append(new)

    pushed = 0
    for owner, element in items:
        box = element.get_BoundingBox(None)
        if box is None:
            continue
        rect = (box.Min.X, box.Min.Y, box.Max.X, box.Max.Y)
        if max(rect[2] - rect[0], rect[3] - rect[1]) > _BIG_ITEM_FT:
            continue        # a large block (a whole kitchen zone...), not a piece of furniture

        # One push per item: out of the wall that needs the smallest move, then
        # looked at again (a second wall may still be in the way).
        for _attempt in range(2):
            best = None
            for record in fresh.get(owner, []):
                if (_id_int(element.Id), record["id"]) in before:
                    continue
                overlap = _wall_overlap(rect, record)
                if overlap is None:
                    continue
                d = record["dir"]
                n = (-d[1], d[0])
                centre = ((rect[0] + rect[2]) / 2.0 - record["p0"][0]) * n[0] + ((rect[1] + rect[3]) / 2.0 - record["p0"][1]) * n[1]
                push = (overlap[0] + _CLEARANCE_FT) if centre >= 0 else -(overlap[1] + _CLEARANCE_FT)
                if best is None or abs(push) < abs(best[0]):
                    best = (push, n, record)
            if best is None:
                break
            push, n, record = best
            if abs(push) > _NO_OVERLAP_PUSH_MAX_FT:
                _log(u"  елемент Id {} у стіні Id {}, але виштовхнути його надто далеко ({:.2f} м) - залишено.".format(
                    _id_int(element.Id), record["id"], abs(push) * agp.FT_TO_M))
                break
            try:
                ElementTransformUtils.MoveElement(document, element.Id, XYZ(n[0] * push, n[1] * push, 0.0))
                pushed += 1
                _log(u"  елемент Id {} «{}» опинився у стіні Id {} - виштовхнуто на {:.2f} м.".format(
                    _id_int(element.Id), agp._element_name(element), record["id"], abs(push) * agp.FT_TO_M))
                box = element.get_BoundingBox(None)
                rect = (box.Min.X, box.Min.Y, box.Max.X, box.Max.Y)
            except Exception:
                _log(u"  елемент Id {} виштовхнути зі стіни не вдалося: {}".format(
                    _id_int(element.Id), traceback.format_exc()))
                break
    return pushed


# Insulation layers that go when they stand against an inside wall: any wall type with one of these in
# its name (AVR_Фасад_Пінопласт150_ШтукатуркаБіла20_170, AVR_Фасад_Мінвата150_Штукатурка20_170 2, ...)
_FOAM_WORDS = (u"пінопласт", u"мінвата")


def _wall_type_name(wall):
    """The wall type's name. WallType.Name is invisible to IronPython's attribute lookup (it raises
    AttributeError) - agp._element_name goes through the base descriptor. Reading it the plain way
    made every wall look like "not foam" and "not a facade layer" in Revit."""
    try:
        return agp._element_name(wall.WallType) or u""
    except Exception:
        return u""


def _is_foam_facade_wall(wall):
    name = _wall_type_name(wall).lower()
    return any(word in name for word in _FOAM_WORDS)


def _align_internal_walls(document, info, entries):
    """Walls as thick as the apartment's door wall go to the closest inside
    side of its footprint, centre line on the side; walls that ended on a moved
    wall are stretched with it. In a Рядове + Присутня apartment a wall on an
    inside side can be two walls one next to the other: the outer one (towards
    the neighbour) is deleted and the inner one goes onto the side by its
    centre line. Returns (how many walls were moved, how many deleted)."""
    return (_align_internal_walls_remote(document, info, entries))


_EXTERIOR_REACH_FT = 5.0 / 0.3048      # an exterior wall is looked for this far (~5 m) in and out of the side's line:


def _align_external_walls(document, info, entries):
    """Every exterior wall is two walls next to each other. The line BETWEEN them
    goes onto the footprint's outside side, so the outer wall (the facade layer)
    ends up beyond the side and the inner one inside it. Both walls of a pair
    move together; the walls that ended on them are stretched, and the rooms keep
    their minimum sizes (see _plan_with_room_minimums). Returns how many walls
    were moved."""
    return (_align_external_walls_remote(document, info, entries))


_FACADE_WALL_TYPE = u"Фасад_Мінвата150_Штукатурка20_170"   # AVR_Фасад_Мінвата150_Штукатурка20_170 2
_PARALLEL_SIN_10 = math.sin(math.radians(10.0))


def _is_facade_wall(wall):
    return _FACADE_WALL_TYPE in _wall_type_name(wall)


_FOLLOW_OVERLAP_FT = 0.3       # ... and alongside it at least this much


_CLEARANCE_FT = 0.05     # a pushed item is left this far from the wall's new face


# ---------------------------------------------------------------- the backend's part
#
# What the three steps below DECIDE - which walls move and how far while every room keeps
# its minimum size, which partitions follow, which walls are cut, which columns are in the
# way - is decided by the backend (backend/froglet_backend/core/walls.py, the planners of
# this file copied verbatim). The plugin reads the model into a snapshot (records without
# the Revit element, member boxes, roof outlines), sends it, and carries out the plan it
# gets back in the same transactions as before.

_RECORD_KEYS = (
    "id", "owner", "p0", "p1", "z", "length", "dir", "width", "inserts", "insert_count", "insertTs", "dims",
    "isFoam", "isFacade",
)


def _centre_line(record):
    """((x0, y0), (x1, y1)): the wall's CENTRE line, taken from the wall's real body. The location curve is used as it is when it
    runs through the middle of the body; only when the body lies clearly to one side of it (more than a quarter of the thickness)
    is the line moved to the middle of the body. The "Location Line" parameter is NOT used: it says "finish face" on walls whose
    curve is in the middle all the same, and shifting by it put every wall half a thickness off."""
    p0, p1 = record["p0"], record["p1"]
    try:
        box = record["el"].get_BoundingBox(None)
        length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        nx, ny = -(p1[1] - p0[1]) / length, (p1[0] - p0[0]) / length
        across = (((box.Min.X + box.Max.X) - (p0[0] + p1[0])) / 2.0 * nx
                  + ((box.Min.Y + box.Max.Y) - (p0[1] + p1[1])) / 2.0 * ny)
        _centre_stats["total"] += 1
        if abs(across) > record["width"] / 4.0:
            _centre_stats["moved"] += 1
            dx, dy = nx * across, ny * across
            return (p0[0] + dx, p0[1] + dy), (p1[0] + dx, p1[1] + dy)
    except Exception as error:
        _centre_stats["errors"] += 1
        if not _centre_stats["first_error"]:
            _centre_stats["first_error"] = u"{}".format(error)
    return (p0[0], p0[1]), (p1[0], p1[1])


_centre_stats = {"total": 0, "moved": 0, "errors": 0, "first_error": u""}


def _log_centre_stats(label):
    """To the log: how many wall lines were not in the middle of the wall's body (and were moved there), and any failure."""
    stats = _centre_stats
    _log(u"  осі стін для {}: стін {}, з них вісь не посередині тіла (перенесено) {}, помилок {}{}.".format(
        label, stats["total"], stats["moved"], stats["errors"],
        (u" (" + stats["first_error"] + u")") if stats["first_error"] else u""))
    stats["total"], stats["moved"], stats["errors"], stats["first_error"] = 0, 0, 0, u""


def _record_payload(record, centre=True):
    """A wall record as the backend takes it: everything but the Revit element. With `centre` the points are those of the wall's
    centre line (see _centre_line); the wall turning (tilt) takes the walls where they are."""
    payload = dict(
        (key, [record[key][0], record[key][1]] if key in ("p0", "p1", "dir") else record[key])
        for key in _RECORD_KEYS
    )
    if centre:
        start, finish = _centre_line(record)
        payload["p0"], payload["p1"] = [start[0], start[1]], [finish[0], finish[1]]
    return payload


def _rect_of(element):
    box = element.get_BoundingBox(None)
    if box is None:
        return None
    return [box.Min.X, box.Min.Y, box.Max.X, box.Max.Y]


def _members_payload(document, item, record_ids):
    """The members of an ungrouped apartment that can follow a moving wall (see
    _items_to_follow): its walls with a record, and the furniture / generic models /
    fixtures / casework / columns, in the order of the apartment's members."""
    wanted = (
        int(BuiltInCategory.OST_Furniture), int(BuiltInCategory.OST_GenericModel),
        int(BuiltInCategory.OST_PlumbingFixtures), int(BuiltInCategory.OST_Casework),
        int(BuiltInCategory.OST_StructuralColumns), int(BuiltInCategory.OST_Columns),
    )
    column_categories = (int(BuiltInCategory.OST_StructuralColumns), int(BuiltInCategory.OST_Columns))
    members = []
    for member_id in item["members"]:
        element = document.GetElement(member_id)
        if isinstance(element, Wall):
            wall_id = _id_int(element.Id)
            if wall_id in record_ids:
                members.append({"id": wall_id, "kind": "wall", "rect": _rect_of(element)})
            continue
        try:        # the room separation lines (they close a balcony, say): kept as lines - a balcony takes along its own
            if element is not None and element.Category is not None and not isinstance(element, FamilyInstance) \
                    and _id_int(element.Category.Id) == int(BuiltInCategory.OST_RoomSeparationLines):
                members.append({
                    "id": _id_int(element.Id), "kind": "item", "rect": _rect_of(element), "isColumn": False,
                    "hostId": None, "name": u"", "isLine": True,
                })
                continue
        except Exception:
            pass
        if not isinstance(element, FamilyInstance) or element.Category is None:
            continue
        category_id = _id_int(element.Category.Id)
        is_opening =category_id in (int(BuiltInCategory.OST_Doors), int(BuiltInCategory.OST_Windows))
        if category_id not in wanted and not is_opening:
            continue
        host_id = None
        try:
            if element.Host is not None:
                host_id = _id_int(element.Host.Id)
        except Exception:
            pass
        members.append({
            "id": _id_int(element.Id), "kind": "item", "rect": _rect_of(element),
            "isColumn": category_id in column_categories, "hostId": host_id,
            "name": u"" if is_opening else agp._element_name(element),         # (an opening's name is not used)
            "isOpening": is_opening,         # (a door / window: it goes with its wall; a balcony takes along the ones on its wall)
        })
    return members


def _alignment_request(document, info, entries, centre=True):
    """(request, all wall records in order, records by id) for /walls/align-*: the
    apartments in the order of `info`, their walls, members, saved rooms and footprint
    outline, and the roofs of their levels (for the footprint's sides)."""
    import apartment_groups
    import stair_core

    picker = apartment_groups._picker()
    picker.doc = document
    roofs_by_level = {}
    apartments, all_records, records_by_id = [], [], {}
    for group_id, item in info.items():
        records = []
        for member_id in item["members"]:
            element = document.GetElement(member_id)
            if isinstance(element, Wall):
                record = _wall_record(element, group_id)
                if record is not None:
                    records.append(record)
        all_records.extend(records)
        for record in records:
            records_by_id[record["id"]] = record

        entry = entries[group_id]
        roof_id = entry.get("roofId")
        roof_level_id, roof_polygon = None, None
        if roof_id is not None:
            roof = document.GetElement(ElementId(int(roof_id)))
            if roof is not None:
                level_id = picker._roof_level_id(roof)
                polygon, _z = picker._bottom_footprint(roof)
                if level_id is not None and polygon:
                    roof_level_id, roof_polygon = level_id, [[p[0], p[1]] for p in polygon]
                    if level_id not in roofs_by_level:
                        roofs_by_level[level_id] = stair_core._collect_roofs(document, picker, level_id)

        apartments.append({
            "groupId": group_id, "name": item["name"], "doorWidth": item.get("door_width"),
            "doorWallId": item.get("door_wall_id"),
            "roofId": roof_id, "roofLevelId": roof_level_id, "roofPolygon": roof_polygon,
            "rvtPath": entry.get("rvtPath"), "entryName": entry.get("name"),
            "rooms": [
                {"p": [[p[0], p[1]] for p in room["p"]], "t": room.get("t"), "e": room.get("e"), "n": room.get("n")}
                for room in (entry.get("rooms") or [])
            ],
            "records": [_record_payload(record, centre) for record in records],
            "members": _members_payload(document, item, set(record["id"] for record in records)),
        })

    request = {
        "apartments": apartments,
        "entryOrder": [group_id for group_id in entries if group_id in info],
        "roofsByLevel": [
            {"levelId": level_id, "roofs": [
                {"id": rid, "type": rtype, "polygon": [[p[0], p[1]] for p in polygon]}
                for rid, rtype, polygon, _rz in roofs
            ]}
            for level_id, roofs in roofs_by_level.items()
        ],
    }
    if centre:
        _log_centre_stats(u"запиту")
    return request, all_records, records_by_id


_REJOIN_TOLERANCE_FT = 0.003         # an end that is this near where it should be is left alone
_REJOIN_MAX_SLIDE_FT = 6.0           # an end never slides further than this (a bigger gap is not a join that came apart)
_REJOIN_MIN_LENGTH_FT = 0.3


def _plan_line(wall):
    """((x0, y0), (x1, y1)) of a straight wall's location line, or None."""
    try:
        curve = wall.Location.Curve
    except Exception:
        return None
    if not isinstance(curve, Line):
        return None
    p0, p1 = curve.GetEndPoint(0), curve.GetEndPoint(1)
    if math.hypot(p1.X - p0.X, p1.Y - p0.Y) < 1e-6:
        return None
    return (p0.X, p0.Y), (p1.X, p1.Y)


def _offset_from_line(point, line):
    """Signed distance of `point` from the (infinite) line through `line` - positive on its left."""
    (x0, y0), (x1, y1) = line
    length = math.hypot(x1 - x0, y1 - y0)
    return ((point[0] - x0) * -(y1 - y0) + (point[1] - y0) * (x1 - x0)) / length


def _snapshot_end_joins(records_by_id):
    """Before any wall is moved: for every end of every wall that takes part, the walls it is joined to there, as
    (wall id, end, other wall id, the end's signed distance from the other wall's line). A wall that moves (or whose
    neighbour moves) loses that join in Revit and leaves a gap - _rejoin_walls puts the ends back from this."""
    pairs = []
    for wall_id, record in records_by_id.items():
        wall = record["el"]
        try:
            location = wall.Location
            line = _plan_line(wall)
            if line is None:
                continue
            for end in (0, 1):
                for other in list(location.get_ElementsAtJoin(end)):
                    if other is None or not isinstance(other, Wall) or _id_int(other.Id) == wall_id:
                        continue
                    other_line = _plan_line(other)
                    if other_line is not None:
                        pairs.append((wall_id, end, _id_int(other.Id), _offset_from_line(line[end], other_line)))
        except Exception:
            _log(u"  з'єднання стіни Id {} не вдалося запам'ятати: {}".format(wall_id, traceback.format_exc()))
    return pairs


def _rejoin_walls(document, pairs, records_by_id, changed_ids, max_slide=None):
    """After the walls moved: every end that was joined to another wall and where that wall or this one moved is slid
    ALONG its own wall to where it stood against the other wall before (the same distance from the other wall's line:
    a corner meets again, a wall that ended on another wall's side ends on it again), and the automatic join is allowed
    at that end again. Returns how many ends were put back."""
    from Autodesk.Revit.DB import WallUtils

    put_back = 0
    done_ends = {}                       # (an end is put back once, against the first wall it stood on)
    for wall_id, end, other_id, offset in pairs:
        if wall_id not in changed_ids and other_id not in changed_ids:
            continue
        if wall_id in done_ends and end in done_ends[wall_id]:
            continue
        try:
            wall = document.GetElement(ElementId(wall_id))
            other = document.GetElement(ElementId(other_id))
            if wall is None or not wall.IsValidObject or other is None or not isinstance(other, Wall):
                continue                                                       # (a wall that was deleted meanwhile)
            own, target = _plan_line(wall), _plan_line(other)
            if own is None or target is None:
                continue
            (x0, y0), (x1, y1) = own
            length = math.hypot(x1 - x0, y1 - y0)
            # the unit vector pointing OUT of the wall at this end
            ux, uy = ((x1 - x0) / length, (y1 - y0) / length) if end == 1 else ((x0 - x1) / length, (y0 - y1) / length)
            (tx0, ty0), (tx1, ty1) = target
            tlength = math.hypot(tx1 - tx0, ty1 - ty0)
            across = (ux * -(ty1 - ty0) + uy * (tx1 - tx0)) / tlength           # how far one unit along the wall goes from the line
            if abs(across) < 0.05:
                continue                                                       # parallel: there is no corner to meet
            slide = (offset - _offset_from_line(own[end], target)) / across
            if abs(slide) <= _REJOIN_TOLERANCE_FT:
                allow_only = True
            elif abs(slide) > (_REJOIN_MAX_SLIDE_FT if max_slide is None else max_slide) or length + slide < _REJOIN_MIN_LENGTH_FT:
                _log(u"  стіну Id {} з'єднати зі стіною Id {} не вдалося: кінець довелось би зсунути на {:.2f} м.".format(
                    wall_id, other_id, slide * agp.FT_TO_M))
                continue
            else:
                allow_only = False
            if not allow_only:
                curve = wall.Location.Curve
                start, finish = curve.GetEndPoint(0), curve.GetEndPoint(1)
                if end == 1:
                    finish = XYZ(x1 + ux * slide, y1 + uy * slide, finish.Z)
                else:
                    start = XYZ(x0 + ux * slide, y0 + uy * slide, start.Z)
                wall.Location.Curve = Line.CreateBound(start, finish)
                put_back += 1
            try:
                WallUtils.AllowWallJoinAtEnd(wall, end)
            except Exception:
                pass
            done_ends.setdefault(wall_id, set()).add(end)
        except Exception:
            _log(u"  стіну Id {} знову з'єднати не вдалося: {}".format(wall_id, traceback.format_exc()))
    return put_back


_CLOSE_GAP_MAX_FT = 1.5              # a wall end this far (or less) from the wall in front of it is stretched up to it
_CLOSE_GAP_MIN_FT = 0.01             # ... and one that is nearer than this is already there
_CLOSE_GAP_PARALLEL_SIN = 0.17       # walls that are more parallel than this (about 10 degrees) do not meet at a corner


def _wall_shape(wall):
    """{"p": [(x, y), (x, y)], "z": [z0, z1], "half": half the thickness} of a straight wall, or None."""
    try:
        curve = wall.Location.Curve
    except Exception:
        return None
    if not isinstance(curve, Line):
        return None
    p0, p1 = curve.GetEndPoint(0), curve.GetEndPoint(1)
    if math.hypot(p1.X - p0.X, p1.Y - p0.Y) < 0.3:
        return None
    return {"p": [(p0.X, p0.Y), (p1.X, p1.Y)], "z": [p0.Z, p1.Z], "half": wall.Width / 2.0}


def _distance_to_face(point, shape):
    """How far `point` is from the FACE of the wall (negative: inside it)."""
    (x0, y0), (x1, y1) = shape["p"]
    dx, dy = x1 - x0, y1 - y0
    length_sq = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((point[0] - x0) * dx + (point[1] - y0) * dy) / length_sq))
    return math.hypot(point[0] - (x0 + t * dx), point[1] - (y0 + t * dy)) - shape["half"]


def _collect_walls(document, info):
    """(the walls of the apartments that may move, {id: shape} of them, {id: shape} of the walls round them - the other
    apartments', the stair/lift core's: only something to reach)."""
    from Autodesk.Revit.DB import BoundingBoxIntersectsFilter, FilteredElementCollector, Outline

    movable = []
    for item in info.values():
        for member_id in item["members"]:
            try:
                element = document.GetElement(member_id)
                if isinstance(element, Wall) and element.IsValidObject and element.GroupId == ElementId.InvalidElementId:
                    movable.append(element)
            except Exception:
                pass
    shapes = {}
    for wall in movable:
        shape = _wall_shape(wall)
        if shape is not None:
            shapes[_id_int(wall.Id)] = shape
    others = {}
    if shapes:
        xs = [x for shape in shapes.values() for x, _y in shape["p"]]
        ys = [y for shape in shapes.values() for _x, y in shape["p"]]
        zs = [z for shape in shapes.values() for z in shape["z"]]
        try:
            box = Outline(XYZ(min(xs) - 5.0, min(ys) - 5.0, min(zs) - 6.0), XYZ(max(xs) + 5.0, max(ys) + 5.0, max(zs) + 6.0))
            for wall in FilteredElementCollector(document).OfClass(Wall).WherePasses(BoundingBoxIntersectsFilter(box)):
                wall_id = _id_int(wall.Id)
                if wall_id not in shapes:
                    shape = _wall_shape(wall)
                    if shape is not None:
                        others[wall_id] = shape
        except Exception:
            _log(u"  стіни навколо не вдалося зібрати: {}".format(traceback.format_exc()))
    return movable, shapes, others


_TOUCH_FT = 0.35                     # an end this near the face of a wall (or inside it) is standing on that wall


def _snapshot_contacts(document, info):
    """Before the walls move: which wall every end of the apartments' walls stands on (touches, or is inside) - found from the
    geometry, whether Revit has the two joined or not - as (wall id, end, the wall it stands on, the end's signed distance from
    that wall's centre line), and where every wall is (to tell afterwards which ones moved)."""
    movable, shapes, others = _collect_walls(document, info)
    pairs = []
    everything = list(shapes.items()) + list(others.items())
    for wall in movable:
        wall_id = _id_int(wall.Id)
        shape = shapes.get(wall_id)
        if shape is None:
            continue
        for end in (0, 1):
            (x0, y0), (x1, y1) = shape["p"]
            length = math.hypot(x1 - x0, y1 - y0)
            point, behind = ((x1, y1), (x0, y0)) if end == 1 else ((x0, y0), (x1, y1))
            ux, uy = (point[0] - behind[0]) / length, (point[1] - behind[1]) / length
            best = None
            for other_id, other in everything:
                if other_id == wall_id or abs(other["z"][0] - shape["z"][end]) >= 1.5:
                    continue
                (tx0, ty0), (tx1, ty1) = other["p"]
                tlength = math.hypot(tx1 - tx0, ty1 - ty0)
                tux, tuy = (tx1 - tx0) / tlength, (ty1 - ty0) / tlength
                if abs(ux * tuy - uy * tux) < _CLOSE_GAP_PARALLEL_SIN:
                    continue                                                       # parallel: no corner, no T
                along = (point[0] - tx0) * tux + (point[1] - ty0) * tuy
                if along < -0.5 or along > tlength + 0.5:
                    continue
                face = _distance_to_face(point, other)
                if face <= _TOUCH_FT and (best is None or face < best[0]):
                    best = (face, other_id, other)
            if best is not None:
                pairs.append((wall_id, end, best[1], _offset_from_line(point, best[2]["p"])))
    lines = dict((wall_id, [tuple(p) for p in shape["p"]]) for wall_id, shape in shapes.items())
    return pairs, lines


def _moved_walls(document, lines):
    """The ids of the walls (of `lines`: {id: ((x, y), (x, y))} from _snapshot_contacts) whose line is not where it was."""
    moved = set()
    for wall_id, before in lines.items():
        wall = document.GetElement(ElementId(wall_id))
        if wall is None or not wall.IsValidObject:
            moved.add(wall_id)
            continue
        shape = _wall_shape(wall)
        if shape is None:
            continue
        for old, new in zip(before, shape["p"]):
            if abs(old[0] - new[0]) > 0.003 or abs(old[1] - new[1]) > 0.003:
                moved.add(wall_id)
                break
    return moved

def _log_open_ends(document, info, label):
    """To the log (nothing is changed): every end of the apartments' walls that stands on no wall - where it is, and what is
    nearest in front of it (distance to the face, the angle, why it was not stretched) - and the rooms that are not enclosed.
    What is still open after the steps is read from here."""
    try:
        movable, shapes, others = _collect_walls(document, info)
        everything = list(shapes.items()) + list(others.items())
        lines = []
        for wall in movable:
            wall_id = _id_int(wall.Id)
            shape = shapes.get(wall_id)
            if shape is None:
                continue
            for end in (0, 1):
                (x0, y0), (x1, y1) = shape["p"]
                length = math.hypot(x1 - x0, y1 - y0)
                point, behind = ((x1, y1), (x0, y0)) if end == 1 else ((x0, y0), (x1, y1))
                ux, uy = (point[0] - behind[0]) / length, (point[1] - behind[1]) / length
                nearest = None
                for other_id, other in everything:
                    if other_id == wall_id or abs(other["z"][0] - shape["z"][end]) >= 1.5:
                        continue
                    face = _distance_to_face(point, other)
                    if nearest is None or face < nearest[0]:
                        nearest = (face, other_id, other)
                if nearest is None or nearest[0] <= _CLOSE_GAP_MIN_FT:
                    continue                                                      # it stands on a wall
                (tx0, ty0), (tx1, ty1) = nearest[2]["p"]
                tlength = math.hypot(tx1 - tx0, ty1 - ty0)
                sin = abs(ux * (ty1 - ty0) - uy * (tx1 - tx0)) / tlength
                if nearest[0] <= 3.0:
                    lines.append(u"  open end: wall Id {} end {} at ({:.2f}, {:.2f}) m, length {:.2f} m; nearest wall Id {} - {:.2f} m "
                                 u"from its face, sin of the angle {:.2f}{}".format(
                                     wall_id, end, point[0] * agp.FT_TO_M, point[1] * agp.FT_TO_M, length * agp.FT_TO_M,
                                     nearest[1], nearest[0] * agp.FT_TO_M, sin,
                                     u" (a wall of another apartment or the core)" if nearest[1] in others else u""))
        _log(u"{}: ends of walls that stand on no wall (nearest wall within 3 ft): {}".format(label, len(lines)))
        for line in lines[:40]:
            _log(line)

        from Autodesk.Revit.DB.Architecture import Room
        open_rooms = []
        for item in info.values():
            for member_id in item["members"]:
                room = document.GetElement(member_id)
                if isinstance(room, Room) and room.IsValidObject and room.Area < 1e-6:
                    open_rooms.append(u"Id {} «{}»".format(_id_int(room.Id), agp._element_name(room)))
        _log(u"{}: rooms of the apartments that are not enclosed (area 0): {}{}".format(
            label, len(open_rooms), (u" - " + u", ".join(open_rooms[:12])) if open_rooms else u""))
    except Exception:
        _log(u"{}: the open ends could not be listed: {}".format(label, traceback.format_exc()))


def _close_wall_gaps(document, info, max_gap=None):
    """Every end of a wall of the apartments that stops short of another wall - the gap between the end and that wall's FACE is
    no more than _CLOSE_GAP_MAX_FT - is stretched along its own wall until it reaches it (the centre line of the wall in front;
    or, for a wall in line with it, the end of that one). The walls of the apartments are the only ones that move; every wall
    nearby (the other apartments', the stair/lift core's) is only something to reach. An end that is in a wall already stays.
    Returns how many ends were stretched."""
    from Autodesk.Revit.DB import WallUtils

    movable, shapes, others = _collect_walls(document, info)
    if not shapes:
        return 0
    closed = 0
    gap_max = _CLOSE_GAP_MAX_FT if max_gap is None else max_gap
    for wall in movable:
        wall_id = _id_int(wall.Id)
        shape = shapes.get(wall_id)
        if shape is None:
            continue
        for end in (0, 1):
            (x0, y0), (x1, y1) = shape["p"]
            length = math.hypot(x1 - x0, y1 - y0)
            point, behind = ((x1, y1), (x0, y0)) if end == 1 else ((x0, y0), (x1, y1))
            ux, uy = (point[0] - behind[0]) / length, (point[1] - behind[1]) / length      # pointing out of the wall at this end
            z = shape["z"][end]

            targets = [(other_id, other) for other_id, other in list(shapes.items()) + list(others.items())
                       if other_id != wall_id and abs(other["z"][0] - z) < 1.5]
            if any(_distance_to_face(point, other) <= _CLOSE_GAP_MIN_FT for _id, other in targets):
                continue                                                           # it is in a wall already

            best = None
            for other_id, other in targets:
                (tx0, ty0), (tx1, ty1) = other["p"]
                tlength = math.hypot(tx1 - tx0, ty1 - ty0)
                tux, tuy = (tx1 - tx0) / tlength, (ty1 - ty0) / tlength
                cross = ux * tuy - uy * tux                                         # sin of the angle between the walls
                if abs(cross) >= _CLOSE_GAP_PARALLEL_SIN:
                    # the point where this wall's line meets the other's centre line, and how far along the other it is
                    s = ((tx0 - point[0]) * tuy - (ty0 - point[1]) * tux) / cross       # along this wall, from its end
                    along_other = (point[0] + ux * s - tx0) * tux + (point[1] + uy * s - ty0) * tuy
                    face_gap = s - other["half"] / max(abs(cross), 0.3)                  # (the gap to the FACE, as the wall comes at it)
                    if (_CLOSE_GAP_MIN_FT < s <= gap_max + other["half"] and face_gap <= gap_max
                            and -gap_max <= along_other <= tlength + gap_max):
                        if best is None or s < best[0]:
                            best = (s, other_id)
                else:
                    # in line with it: the other wall's end ahead of this one, on the same line, within the gap
                    offset = (tx0 - point[0]) * -uy + (ty0 - point[1]) * ux
                    if abs(offset) > 0.1:
                        continue
                    for tpoint in ((tx0, ty0), (tx1, ty1)):
                        ahead = (tpoint[0] - point[0]) * ux + (tpoint[1] - point[1]) * uy
                        if _CLOSE_GAP_MIN_FT < ahead <= gap_max and (best is None or ahead < best[0]):
                            best = (ahead, other_id)
            if best is None:
                continue

            slide, other_id = best
            try:
                curve = wall.Location.Curve
                start, finish = curve.GetEndPoint(0), curve.GetEndPoint(1)
                moved = (point[0] + ux * slide, point[1] + uy * slide)
                if end == 1:
                    finish = XYZ(moved[0], moved[1], finish.Z)
                else:
                    start = XYZ(moved[0], moved[1], start.Z)
                wall.Location.Curve = Line.CreateBound(start, finish)
                shape["p"][end] = moved
                try:
                    WallUtils.AllowWallJoinAtEnd(wall, end)
                except Exception:
                    pass
                closed += 1
                if closed <= 12:
                    _log(u"  стіна Id {}: кінець подовжено на {:.2f} м до стіни Id {} (був проміжок).".format(
                        wall_id, slide * agp.FT_TO_M, other_id))
            except Exception:
                _log(u"  проміжок біля стіни Id {} закрити не вдалося: {}".format(wall_id, traceback.format_exc()))
    return closed


def disable_room_bounding(document, element_ids):
    """The roofs, floors and ceilings among `element_ids` stop bounding rooms (their parameter «Room Bounding» off): the rooms of
    the apartments stand inside them and cannot work (area, boundary, tags, dimensions) while they bound them. Must run inside an
    open Transaction. Returns how many elements were changed."""
    from Autodesk.Revit.DB import BuiltInCategory, BuiltInParameter

    wanted = (int(BuiltInCategory.OST_Roofs), int(BuiltInCategory.OST_Floors), int(BuiltInCategory.OST_Ceilings))
    changed = 0
    seen, stats, errors = 0, {"no_element": 0, "other_category": 0, "no_parameter": 0, "read_only": 0, "already_off": 0}, []
    done_ids = set()
    for element_id in element_ids:
        try:
            if _id_int(element_id) in done_ids:
                continue
            done_ids.add(_id_int(element_id))
            element = document.GetElement(element_id)
            if element is None or not element.IsValidObject or element.Category is None:
                stats["no_element"] += 1
                continue
            if _id_int(element.Category.Id) not in wanted:
                stats["other_category"] += 1
                continue
            seen += 1
            parameter = None
            try:
                parameter = element.get_Parameter(BuiltInParameter.ROOM_BOUNDING)
            except Exception:
                parameter = None
            if parameter is None:
                for name in (u"Room Bounding", u"Расчетная зона", u"Границы помещения", u"Обмеження приміщення"):
                    for candidate in element.GetParameters(name):
                        parameter = candidate
                        break
                    if parameter is not None:
                        break
            if parameter is None:
                stats["no_parameter"] += 1
                continue
            if parameter.IsReadOnly:
                stats["read_only"] += 1
                continue
            if parameter.AsInteger() == 0:
                stats["already_off"] += 1
                continue
            if parameter.Set(0):
                changed += 1
            else:
                errors.append(u"Id {}: Set(0) повернув False".format(_id_int(element_id)))
        except Exception as error:
            errors.append(u"Id {}: {}".format(_id_int(element_id), error))
    disable_room_bounding.report = u"дахів/перекриттів/стель {}, змінено {}, вже вимкнено {}, без параметра {}, лише читання {}{}".format(
        seen, changed, stats["already_off"], stats["no_parameter"], stats["read_only"],
        u"; помилки: " + u"; ".join(errors[:5]) if errors else u"")
    return changed


_STUB_MAX_LENGTH_FT = 5.0           # a stub of a wall is no longer than this (~1.5 m)
_STUB_PROBE_FT = 0.5                # a room is looked for this far from the wall's face


def _all_rooms(document):
    """Every enclosed Room of the project."""
    from Autodesk.Revit.DB import BuiltInCategory, FilteredElementCollector
    from Autodesk.Revit.DB.Architecture import Room

    rooms = []
    for element in FilteredElementCollector(document).OfCategory(BuiltInCategory.OST_Rooms).WhereElementIsNotElementType():
        try:
            if isinstance(element, Room) and element.IsValidObject and element.Area > 1e-6:
                rooms.append(element)
        except Exception:
            continue
    return rooms


def _remove_wall_stubs(document, info):
    """The little pieces of walls that stick out of a wall or stand alone and border no room on either side (what is left of
    a wall when the part that was in the way is cut off): a wall of the apartments up to _STUB_MAX_LENGTH_FT long, with no
    doors or windows, with a free end (an end that stands on no wall) and with no room next to it. Returns how many were deleted."""
    movable, shapes, others = _collect_walls(document, info)
    if not shapes:
        return 0
    rooms = _all_rooms(document)
    removed = 0
    for wall in movable:
        wall_id = _id_int(wall.Id)
        shape = shapes.get(wall_id)
        if shape is None:
            continue
        (x0, y0), (x1, y1) = shape["p"]
        length = math.hypot(x1 - x0, y1 - y0)
        if length > _STUB_MAX_LENGTH_FT:
            continue
        try:
            if wall.FindInserts(True, True, True, True).Count:
                continue
        except Exception:
            pass
        z = shape["z"][0]
        free_ends = 0
        for point in ((x0, y0), (x1, y1)):
            if not any(other_id != wall_id and abs(other["z"][0] - z) < 1.5 and _distance_to_face(point, other) <= _TOUCH_FT
                       for other_id, other in list(shapes.items()) + list(others.items())):
                free_ends += 1
        if not free_ends:
            continue
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        nx, ny = -uy, ux
        reach = shape["half"] + _STUB_PROBE_FT
        beside_room = False
        for fraction in (0.15, 0.5, 0.85):
            px, py = x0 + (x1 - x0) * fraction, y0 + (y1 - y0) * fraction
            for sign in (1.0, -1.0):
                probe = XYZ(px + nx * sign * reach, py + ny * sign * reach, z + 3.0)
                for room in rooms:
                    try:
                        if room.IsPointInRoom(probe):
                            beside_room = True
                            break
                    except Exception:
                        continue
                if beside_room:
                    break
            if beside_room:
                break
        if beside_room:
            continue
        try:
            document.Delete(wall.Id)
            removed += 1
            for item in info.values():
                item["members"] = [m for m in item["members"] if _id_int(m) != wall_id]
            _log(u"  видалено кусочок стіни Id {} (довж. {:.2f} м): поруч немає кімнати.".format(wall_id, length * agp.FT_TO_M))
        except Exception:
            _log(u"  кусочок стіни Id {} видалити не вдалося: {}".format(wall_id, traceback.format_exc()))
    return removed


_CLOSE_ROOM_COVER_FT = 0.45         # a point of a room's side is "covered" when a wall's centre line is within half its thickness + this
_CLOSE_ROOM_MIN_RUN_FT = 0.5        # an uncovered stretch shorter than this is not closed
_CLOSE_ROOM_MAX_RUN_FT = 8.0        # ... and one longer than this (~2.4 m) is not trusted (the saved outline may be stale)


def _close_rooms(document, info, entries):
    """Every room of the apartments gets walls all round it: a room the walls do not enclose (area 0 after the edits) is looked at
    along its saved outline, and where no wall stands on a stretch of it the wall that stops short is stretched along it - or,
    where there is none, a wall like the apartment's partitions is made there. Returns (walls stretched, walls made)."""
    from Autodesk.Revit.DB.Architecture import Room

    document.Regenerate()
    unenclosed = []
    for group_id, item in info.items():
        for member_id in item["members"]:
            try:
                room = document.GetElement(member_id)
                if isinstance(room, Room) and room.IsValidObject and room.Area < 1e-6 and room.Location is not None:
                    unenclosed.append((group_id, room))
            except Exception:
                continue
    if not unenclosed:
        return 0, 0

    movable, shapes, others = _collect_walls(document, info)
    if not shapes:
        return 0, 0
    walls_by_id = dict((_id_int(wall.Id), wall) for wall in movable)
    thin = [wall for wall in movable if 0.3 <= wall.Width <= 0.55 and _id_int(wall.Id) in shapes]
    stretched = made = 0

    for group_id, room in unenclosed:
        name = agp._element_name(room)
        point = room.Location.Point
        outline = None
        import room_tag_tidy
        for saved in (entries.get(group_id) or {}).get("rooms") or []:
            if len(saved.get("p") or []) < 3:
                continue
            base = saved.get("n") or u""
            if base and not (name or u"").startswith(base):
                continue
            if room_tag_tidy.point_in_polygon((point.X, point.Y), saved["p"]):
                outline = saved["p"]
                break
        if outline is None:
            continue
        signed = sum(outline[i][0] * outline[(i + 1) % len(outline)][1] - outline[(i + 1) % len(outline)][0] * outline[i][1]
                     for i in range(len(outline)))
        for index in range(len(outline)):
            a, b = outline[index], outline[(index + 1) % len(outline)]
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            if length < 2.0 * _CLOSE_ROOM_MIN_RUN_FT:
                continue
            ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            out = (uy, -ux) if signed > 0 else (-uy, ux)                 # (the normal pointing out of the room)

            def covered(distance_along):
                sx, sy = a[0] + ux * distance_along, a[1] + uy * distance_along
                for other in list(shapes.values()) + list(others.values()):
                    (tx0, ty0), (tx1, ty1) = other["p"]
                    dx, dy = tx1 - tx0, ty1 - ty0
                    length_sq = dx * dx + dy * dy
                    if length_sq < 1e-9:
                        continue
                    t = max(0.0, min(1.0, ((sx - tx0) * dx + (sy - ty0) * dy) / length_sq))
                    if math.hypot(sx - (tx0 + t * dx), sy - (ty0 + t * dy)) <= other["half"] + _CLOSE_ROOM_COVER_FT:
                        return True
                return False

            runs, start = [], None
            steps = int(length / 0.3)
            for step in range(1, steps):
                gap = not covered(step * 0.3)
                if gap and start is None:
                    start = step * 0.3
                elif not gap and start is not None:
                    runs.append((start, step * 0.3))
                    start = None
            if start is not None:
                runs.append((start, steps * 0.3))

            for run_start, run_end in runs:
                run_length = run_end - run_start
                if run_length < _CLOSE_ROOM_MIN_RUN_FT:
                    continue
                if run_length > _CLOSE_ROOM_MAX_RUN_FT:
                    _log(u"  кімната Id {} «{}»: сторона відкрита на {:.2f} м - задовго, стіною не закрито.".format(
                        _id_int(room.Id), name, run_length * agp.FT_TO_M))
                    continue
                # the wall that runs along this side and stops short of the stretch: it is stretched over it
                chosen = None
                for wall_id, wall in walls_by_id.items():
                    shape = shapes.get(wall_id)
                    if shape is None:
                        continue
                    (x0, y0), (x1, y1) = shape["p"]
                    wl = math.hypot(x1 - x0, y1 - y0)
                    wx, wy = (x1 - x0) / wl, (y1 - y0) / wl
                    if abs(wx * uy - wy * ux) > 0.1:
                        continue
                    offset = ((x0 - a[0]) * out[0] + (y0 - a[1]) * out[1])
                    if not (-0.1 <= offset <= shape["half"] + 0.4):
                        continue
                    ends = []
                    for end, (ex, ey) in enumerate(((x0, y0), (x1, y1))):
                        along = (ex - a[0]) * ux + (ey - a[1]) * uy
                        ends.append((min(abs(along - run_start), abs(along - run_end)), end, along))
                    nearest = min(ends)
                    if nearest[0] <= 0.5 and (chosen is None or nearest[0] < chosen[0]):
                        chosen = (nearest[0], wall_id, nearest[1], nearest[2], wx * ux + wy * uy)
                try:
                    if chosen is not None:
                        _gap, wall_id, end, along, sense = chosen
                        shape = shapes[wall_id]
                        (x0, y0), (x1, y1) = shape["p"]
                        target_along = run_end if abs(along - run_start) < abs(along - run_end) else run_start
                        moved = (a[0] + ux * target_along + out[0] * shape["half"], a[1] + uy * target_along + out[1] * shape["half"])
                        # (on the wall's own line: its end goes along the wall, not sideways)
                        wl = math.hypot(x1 - x0, y1 - y0)
                        wx, wy = (x1 - x0) / wl, (y1 - y0) / wl
                        point_end = (x1, y1) if end == 1 else (x0, y0)
                        slide = (moved[0] - point_end[0]) * wx + (moved[1] - point_end[1]) * wy
                        new_end = (point_end[0] + wx * slide, point_end[1] + wy * slide)
                        wall = walls_by_id[wall_id]
                        curve = wall.Location.Curve
                        start_point, finish_point = curve.GetEndPoint(0), curve.GetEndPoint(1)
                        if end == 1:
                            finish_point = XYZ(new_end[0], new_end[1], finish_point.Z)
                        else:
                            start_point = XYZ(new_end[0], new_end[1], start_point.Z)
                        wall.Location.Curve = Line.CreateBound(start_point, finish_point)
                        shape["p"][end] = new_end
                        stretched += 1
                        _log(u"  кімната Id {} «{}»: стіну Id {} подовжено на {:.2f} м, щоб закрити кімнату.".format(
                            _id_int(room.Id), name, wall_id, abs(slide) * agp.FT_TO_M))
                    elif thin:
                        reference = min(thin, key=lambda wall: abs(shapes[_id_int(wall.Id)]["p"][0][0] - a[0]) + abs(shapes[_id_int(wall.Id)]["p"][0][1] - a[1]))
                        half = shapes[_id_int(reference.Id)]["half"]
                        z_start = reference.Location.Curve.GetEndPoint(0).Z
                        z_end = reference.Location.Curve.GetEndPoint(1).Z
                        pad = half                                              # (a little into the walls at both ends)
                        p0 = (a[0] + ux * (run_start - pad) + out[0] * half, a[1] + uy * (run_start - pad) + out[1] * half)
                        p1 = (a[0] + ux * (run_end + pad) + out[0] * half, a[1] + uy * (run_end + pad) + out[1] * half)
                        new_ids = list(ElementTransformUtils.CopyElement(document, reference.Id, XYZ(0.0, 0.0, 0.0)))
                        copy = document.GetElement(new_ids[0])
                        copy.Location.Curve = Line.CreateBound(XYZ(p0[0], p0[1], z_start), XYZ(p1[0], p1[1], z_end))
                        info[group_id]["members"].append(new_ids[0])
                        shapes[_id_int(copy.Id)] = {"p": [p0, p1], "z": [z_start, z_end], "half": half}
                        walls_by_id[_id_int(copy.Id)] = copy
                        made += 1
                        _log(u"  кімната Id {} «{}»: зроблено стіну Id {} довж. {:.2f} м, щоб закрити кімнату.".format(
                            _id_int(room.Id), name, _id_int(copy.Id), (run_length + 2 * pad) * agp.FT_TO_M))
                except Exception:
                    _log(u"  кімнату Id {} закрити не вдалося: {}".format(_id_int(room.Id), traceback.format_exc()))
    return stretched, made


def _fix_room_points(document, info, entries):
    """Every Room of the apartments stands INSIDE its own room (the saved room of its name) once the walls have moved: a Room
    whose point has come out of it - it is the point that decides where the room is - is put on the middle of its room.
    Returns how many were moved."""
    import room_tag_tidy
    from Autodesk.Revit.DB import BuiltInParameter
    from Autodesk.Revit.DB.Architecture import Room

    fixed = 0
    for group_id, item in info.items():
        saved = [room for room in (entries.get(group_id) or {}).get("rooms") or [] if len(room.get("p") or []) >= 3]
        if not saved:
            continue
        for member_id in item["members"]:
            element = document.GetElement(member_id)
            if not isinstance(element, Room) or element.Location is None or not hasattr(element.Location, "Point"):
                continue
            try:
                name_parameter = element.get_Parameter(BuiltInParameter.ROOM_NAME)
                name = name_parameter.AsString() if name_parameter is not None else None
            except Exception:
                name = None
            candidates = [room for room in saved if (room.get("n") or u"") == (name or u"")]
            if not candidates:
                continue
            point = element.Location.Point
            if any(room_tag_tidy.point_in_polygon((point.X, point.Y), room["p"]) for room in candidates):
                continue
            best, best_distance = None, None
            for room in candidates:
                centre = room_tag_tidy.room_centre(room["p"])
                if centre is None:
                    continue
                distance = math.hypot(centre[0] - point.X, centre[1] - point.Y)
                if best is None or distance < best_distance:
                    best, best_distance = centre, distance
            if best is None:
                continue
            try:
                ElementTransformUtils.MoveElement(document, element.Id, XYZ(best[0] - point.X, best[1] - point.Y, 0.0))
                fixed += 1
            except Exception:
                _log(u"  Room Id {} перемістити не вдалося: {}".format(_id_int(element.Id), traceback.format_exc()))
    return fixed


def _execute_alignment(document, info, entries, answer, all_records, records_by_id, transaction_name, reason):
    """Carry out the plan of /walls/align-*: cut or delete the outer walls of double walls,
    move the walls, stretch the walls that ended on them, take the furniture and columns
    along, update the saved rooms and clear items out of walls - the second half of
    _apply_wall_plans. Returns (how many walls were moved, how many deleted)."""
    for note in answer["notes"]:
        _log(note)

    deleted_ids = set(answer["deletedIds"])
    if deleted_ids:
        all_records = [record for record in all_records if record["id"] not in deleted_ids]
        for item in info.values():
            item["members"] = [member_id for member_id in item["members"] if _id_int(member_id) not in deleted_ids]
    records_by_owner = {}
    for record in all_records:
        records_by_owner.setdefault(record["owner"], []).append(record)
    moved = 0

    # Which items stand in a wall already (shafts, built-in fixtures): those are
    # left alone by the final "nothing may end up in a wall" check.
    loose_items = _loose_items(document, info)
    items_before = _overlap_pairs(loose_items, records_by_owner)

    transaction = _transaction(document, transaction_name)
    removed = 0
    try:
        # (which walls are joined to which, before anything moves - see _rejoin_walls)
        end_joins = _snapshot_end_joins(records_by_id)
        contacts, before_lines = _snapshot_contacts(document, info)      # (by the geometry: which wall each end stands on)
        changed_ids = set()
        for move in answer["moves"]:
            changed_ids.add(move["wallId"])
            for stretch in move["stretches"]:
                changed_ids.add(stretch["wallId"])
        for cut in answer["doomed"]:
            wall_id = cut["wallId"]
            record = records_by_id[wall_id]
            pieces = [tuple(piece) for piece in cut["pieces"]]
            try:
                if pieces:
                    _keep_only(document, record, pieces, info)
                    _log(u"  стіну Id {}: видалено частину поруч з внутрішньою; залишено {} шт. ({}).".format(
                        wall_id, len(pieces),
                        u", ".join(u"{:.2f}–{:.2f} м".format(a * agp.FT_TO_M, b * agp.FT_TO_M) for a, b in pieces)))
                else:
                    document.Delete(record["el"].Id)
                    _log(u"  видалено зовнішню стіну Id {} (стоїть поруч з внутрішньою).".format(wall_id))
                removed += 1
            except Exception:
                _log(u"  стіну Id {} видалити не вдалося: {}".format(wall_id, traceback.format_exc()))

        for move in answer["moves"]:
            record = records_by_id[move["wallId"]]
            dx, dy = move["shift"]
            try:
                curve = record["el"].Location.Curve
                record["el"].Location.Curve = curve.CreateTransformed(Transform.CreateTranslation(XYZ(dx, dy, 0.0)))
            except Exception:
                _log(u"  стіну Id {} перемістити не вдалося: {}".format(record["id"], traceback.format_exc()))
                continue
            moved += 1
            _log(u"  стіна Id {} -> {}: зсув ({:+.3f}, {:+.3f}) фт.".format(record["id"], reason, dx, dy))

            # Walls running across it that ended on it follow (the backend says which
            # end): that end goes with it, so the wall gets longer or shorter.
            for stretch in move["stretches"]:
                other = records_by_id[stretch["wallId"]]
                try:
                    curve = other["el"].Location.Curve
                    start, end = curve.GetEndPoint(0), curve.GetEndPoint(1)
                    before = start.DistanceTo(end)
                    if stretch["end"] == 0:
                        start = XYZ(start.X + dx, start.Y + dy, start.Z)
                    else:
                        end = XYZ(end.X + dx, end.Y + dy, end.Z)
                    other["el"].Location.Curve = Line.CreateBound(start, end)
                    _log(u"  стіна Id {} {} на {:.2f} м разом зі стіною Id {}{}.".format(
                        other["id"], u"подовжена" if start.DistanceTo(end) > before else u"скорочена",
                        abs(start.DistanceTo(end) - before) * agp.FT_TO_M, record["id"],
                        u" (стіна з вікнами)" if other["inserts"] else u""))
                except Exception:
                    _log(u"  стіну Id {} подовжити не вдалося: {}".format(other["id"], traceback.format_exc()))

        grouped_shifts = 0
        for shift in answer["itemShifts"]:
            dx, dy = shift["shift"]
            try:
                item_element = document.GetElement(ElementId(int(shift["id"])))
                if item_element is not None and item_element.GroupId != ElementId.InvalidElementId:
                    # still inside a group (it was not ungrouped): Revit calls moving it "a change outside group edit mode"
                    grouped_shifts += 1
                    if grouped_shifts <= 3:
                        _log(u"  [NOTE] елемент Id {} («{}») ще в групі Id {}, його зсунуто поза редагуванням групи.".format(
                            shift["id"], agp._element_name(item_element), _id_int(item_element.GroupId)))
                ElementTransformUtils.MoveElement(document, ElementId(int(shift["id"])), XYZ(dx, dy, 0.0))
            except Exception:
                _log(u"  елемент Id {} перемістити не вдалося: {}".format(shift["id"], traceback.format_exc()))
        if answer["itemShifts"]:
            _log(u"  разом зі стінами переміщено меблів/загальних моделей/сантехніки: {}.".format(len(answer["itemShifts"])))
        try:
            changed_ids |= _moved_walls(document, before_lines)           # (every wall that is not where it was)
            put_back = _rejoin_walls(document, end_joins + contacts, records_by_id, changed_ids)
            if put_back:
                _log(u"  кінців стін, з'єднаних зі стінами, що зсунулись, повернуто на місце: {}.".format(put_back))
        except Exception:
            _log(u"  стіни знову з'єднати не вдалося: {}".format(traceback.format_exc()))
        try:
            closed = _close_wall_gaps(document, info)
            if closed:
                _log(u"  проміжків між стінами закрито (кінець стіни подовжено до стіни перед ним): {}.".format(closed))
        except Exception:
            _log(u"  проміжки між стінами закрити не вдалося: {}".format(traceback.format_exc()))
        if moved or removed:
            # The rooms saved with every apartment (used for the room minimums on the
            # next run) follow the walls that moved.
            for saved in answer["rooms"]:
                local_rooms = (entries.get(saved["groupId"]) or {}).get("rooms") or []
                for local_room, new_room in zip(local_rooms, saved["rooms"]):
                    for point, new_point in zip(local_room["p"], new_room["p"]):
                        point[0], point[1] = new_point[0], new_point[1]
            for note in answer["afterMoveNotes"]:
                _log(note)
            try:
                fixed_rooms = _fix_room_points(document, info, entries)
                if fixed_rooms:
                    _log(u"  Room-ів повернуто в межі своєї кімнати: {}.".format(fixed_rooms))
            except Exception:
                _log(u"  Room-и в межах кімнат не перевірено: {}".format(traceback.format_exc()))
            try:
                _clear_items_from_walls(document, loose_items, records_by_owner, items_before)
            except Exception:
                _log(u"  перевірка меблів у стінах не вдалася: {}".format(traceback.format_exc()))
        _commit(transaction)
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    return moved, removed


def _align_internal_walls_remote(document, info, entries):
    """_align_internal_walls with the backend's plan: (moved, removed double walls)."""
    request, all_records, records_by_id = _alignment_request(document, info, entries)
    answer = backend_api.walls_align_internal(request)
    return _execute_alignment(
        document, info, entries, answer, all_records, records_by_id,
        u"Align internal walls", u"внутрішня сторона")


def _align_external_walls_remote(document, info, entries):
    """_align_external_walls with the backend's plan: how many walls were moved."""
    request, all_records, records_by_id = _alignment_request(document, info, entries)
    answer = backend_api.walls_align_external(request)
    if answer.get("noPlans"):
        for note in answer["notes"]:
            _log(note)
        return 0
    moved, _removed = _execute_alignment(
        document, info, entries, answer, all_records, records_by_id,
        u"Align external walls", u"зовнішня сторона")
    return moved


def _tilt_walls(document, info, entries):
    """A side of the footprint of a bent building runs a few degrees off the walls of the apartment placed on it: the walls that
    stand along such a side (decided by the backend: /walls/tilt) are turned onto its direction - the walls that stood on them
    follow, joined again as after any move. Runs before the walls are moved onto the sides, which then find them parallel.
    Returns how many walls were turned."""
    request, all_records, records_by_id = _alignment_request(document, info, entries, centre=False)
    answer = backend_api.walls_tilt(request)
    for note in answer["notes"]:
        _log(note)
    if not answer["reshapes"]:
        return 0

    records_by_owner = {}
    for record in all_records:
        records_by_owner.setdefault(record["owner"], []).append(record)
    loose_items = _loose_items(document, info)
    items_before = _overlap_pairs(loose_items, records_by_owner)

    transaction = _transaction(document, u"Turn walls onto slanted sides")
    turned = 0
    try:
        end_joins = _snapshot_end_joins(records_by_id)
        contacts, before_lines = _snapshot_contacts(document, info)
        pairs = list(end_joins) + list(contacts)
        changed_ids = set()

        # A wall that is cut at the bend of a side: the copies first (from the untouched wall), the first piece is the wall
        # itself (the one with its doors and windows). {wall id: [(piece, element id)]}.
        pieces_of = {}
        for reshape in answer["reshapes"]:
            record = records_by_id.get(reshape["wallId"])
            if record is None:
                continue
            made = [(reshape["pieces"][0], record["id"])]
            complete = True
            for piece in reshape["pieces"][1:]:
                try:
                    new_ids = list(ElementTransformUtils.CopyElement(document, record["el"].Id, XYZ(0.0, 0.0, 0.0)))
                    made.append((piece, _id_int(new_ids[0])))
                    info[record["owner"]]["members"].append(new_ids[0])
                except Exception:
                    complete = False
                    _log(u"  стіну Id {} розділити не вдалося: {}".format(record["id"], traceback.format_exc()))
                    break
            if complete:
                pieces_of[record["id"]] = made
            else:
                for _piece, element_id in made[1:]:                         # (the copies made so far go again)
                    try:
                        document.Delete(ElementId(element_id))
                    except Exception:
                        pass

        def _piece_at(wall_id, station):
            """The element id of the piece of a cut wall that stands at `station` feet from its start."""
            best = None
            for piece, element_id in pieces_of[wall_id]:
                gap = max(piece["from"] - station, station - piece["to"], 0.0)
                if best is None or gap < best[0]:
                    best = (gap, element_id)
            return best[1]

        def _end_station(wall_id, end, along_of):
            wall = document.GetElement(ElementId(wall_id))
            curve = wall.Location.Curve
            point = curve.GetEndPoint(end)
            record = records_by_id[along_of]
            return (point.X - record["p0"][0]) * record["dir"][0] + (point.Y - record["p0"][1]) * record["dir"][1]

        remapped = []
        for wall_id, end, other_id, offset in pairs:
            try:
                if other_id in pieces_of:                                    # (it stands on a piece of a cut wall)
                    other_id = _piece_at(other_id, _end_station(wall_id, end, other_id))
                if wall_id in pieces_of:                                     # (its end is an end of the first / last piece)
                    pieces = pieces_of[wall_id]
                    wanted = min(pieces, key=lambda item: item[0]["from"]) if end == 0 else max(pieces, key=lambda item: item[0]["to"])
                    wall_id = wanted[1]
            except Exception:
                pass
            remapped.append((wall_id, end, other_id, offset))

        for reshape in answer["reshapes"]:
            record = records_by_id.get(reshape["wallId"])
            if record is None:
                continue
            made = pieces_of.get(record["id"])
            if made is None:
                made = [(reshape["pieces"][0], record["id"])] if len(reshape["pieces"]) == 1 else None
            if made is None:
                continue
            try:
                curve = record["el"].Location.Curve
                z0, z1 = curve.GetEndPoint(0).Z, curve.GetEndPoint(1).Z
            except Exception:
                z0 = z1 = 0.0
            for piece, element_id in made:
                try:
                    element = document.GetElement(ElementId(element_id))
                    p0, p1 = piece["p0"], piece["p1"]
                    element.Location.Curve = Line.CreateBound(XYZ(p0[0], p0[1], z0), XYZ(p1[0], p1[1], z1))
                    changed_ids.add(element_id)
                    turned += 1
                    _log(u"  стіна Id {}{}: повернуто на {:+.1f}° до напрямку сторони плями.".format(
                        element_id, u" (частина стіни Id {})".format(record["id"]) if element_id != record["id"] else u"",
                        piece["angleDeg"]))
                except Exception:
                    _log(u"  стіну Id {} повернути не вдалося: {}".format(element_id, traceback.format_exc()))

        # The columns that stand in the turned walls turn with them, about the point the wall turned about.
        turned_columns = 0
        for rotation in answer.get("rotations") or []:
            try:
                pivot = rotation["pivot"]
                axis = Line.CreateBound(XYZ(pivot[0], pivot[1], 0.0), XYZ(pivot[0], pivot[1], 10.0))
                ElementTransformUtils.RotateElement(
                    document, ElementId(int(rotation["id"])), axis, math.radians(rotation["angleDeg"]))
                turned_columns += 1
            except Exception:
                _log(u"  колону Id {} повернути не вдалося: {}".format(rotation["id"], traceback.format_exc()))
        if turned_columns:
            _log(u"  колон повернуто разом зі стінами: {}.".format(turned_columns))
        pairs = remapped
        if turned:
            try:
                changed_ids |= _moved_walls(document, before_lines)
                put_back = _rejoin_walls(document, pairs, records_by_id, changed_ids)
                if put_back:
                    _log(u"  кінців стін, з'єднаних з повернутими стінами, повернуто на місце: {}.".format(put_back))
            except Exception:
                _log(u"  стіни після повороту знову з'єднати не вдалося: {}".format(traceback.format_exc()))
            try:
                closed = _close_wall_gaps(document, info)
                if closed:
                    _log(u"  після повороту закрито проміжків між стінами: {}.".format(closed))
            except Exception:
                _log(u"  проміжки між стінами закрити не вдалося: {}".format(traceback.format_exc()))
            try:
                _clear_items_from_walls(document, loose_items, records_by_owner, items_before)
            except Exception:
                _log(u"  перевірка меблів у стінах не вдалася: {}".format(traceback.format_exc()))
        _commit(transaction)
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    return turned


def _dedupe_remote(document, info, walls, core_walls):
    """The backend's answer for step 2 of run(), in the shapes the code after it uses:
    {"cuts": {wall id: {"record", "intervals"}}, "columns": [column records], "blockers": {column id: why}}."""
    columns = _columns_of(document, info)
    answer = backend_api.walls_dedupe({
        "walls": [_record_payload(wall) for wall in walls],
        "coreWalls": [_record_payload(wall) for wall in core_walls],
        "columns": [{"id": c["id"], "owner": c["owner"], "rect": list(c["rect"])} for c in columns],
    })
    for note in answer["notes"]:
        _log(note)
    by_id = dict((wall["id"], wall) for wall in walls)
    return {
        "cuts": dict(
            (cut["wallId"], {"record": by_id[cut["wallId"]], "intervals": [tuple(i) for i in cut["intervals"]]})
            for cut in answer["cuts"]
        ),
        "columns": columns,
        "blockers": dict((item["id"], item["blocker"]) for item in answer["columns"]),
    }


def run(uiapp, document, group_ids, align=False, dedupe=True, external=False):
    """Ungroup the picked apartments, optionally `align` their internal walls
    to the footprint's inside sides and/or `dedupe` overlapping walls, then
    group every apartment again under its old name."""
    parts = []
    if align:
        parts.append(u"Вирівнювання внутрішніх стін")
    if external:
        parts.append(u"Вирівнювання зовнішніх стін")
    if dedupe:
        parts.append(u"Видалення дублюючих міжквартирних стін")
    label = u" + ".join(parts) or u"Редагування квартир"

    def _result(done, message):
        return {"label": label, "done": done, "message": u"«{}»: {}".format(label, message)}

    entries = dict((e["groupId"], e) for e in placed_apartments.live_entries(document))
    picked = [gid for gid in group_ids if gid in entries]
    if not picked:
        return _result(False, u"не обрано жодної квартири.")

    # Stair/lift cores are only READ (never ungrouped): their walls win over
    # the walls of the apartments.
    core_walls = _core_walls(document, entries) if dedupe else []
    if dedupe and not align and not external and len(picked) < 2 and not core_walls:
        return _result(False, u"потрібно обрати щонайменше дві квартири.")

    tg = TransactionGroup(document, u"Remove duplicate walls")
    tg.Start()
    try:
        # 1. Remember, ungroup, delete the old group types.
        info = {}   # old group id -> dict(name, type, member ids)
        transaction = _transaction(document, u"Ungroup apartments")
        try:
            for group_id in picked:
                group = document.GetElement(ElementId(int(group_id)))
                if group is None or not isinstance(group, Group):
                    continue
                group_type = group.GroupType

                # Thickness of the entrance (door) wall - read while the
                # group is still a group.
                door_width, door_wall_id = None, None
                if align:
                    try:
                        door_wall = agp.find_entrance_wall(group) or agp._thickest_wall_door_ft(group)
                        door_width = door_wall.Width if door_wall is not None else None
                        door_wall_id = _id_int(door_wall.Id) if door_wall is not None else None
                    except Exception:
                        door_width = None

                # The dimensions and tags are attached to the group and Revit drops
                # them when it is ungrouped. So the attached detail groups are
                # ungrouped FIRST: their dimensions and tags become ordinary
                # elements that stay (still tied to the walls and rooms). Only if
                # that is not possible, they are made again afterwards from the
                # data saved at placement.
                rebuild = agp.take_rebuild_data(group.UniqueId)
                if _free_attached_detail_groups(document, group):
                    rebuild = None

                info[group_id] = {
                    "name": agp._element_name(group_type),
                    "type": group_type,
                    "door_width": door_width,
                    "door_wall_id": door_wall_id,
                    "rebuild": rebuild,
                    "members": list(group.UngroupMembers()),
                }
            _commit(transaction)
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise

        deleted_types = 0
        transaction = _transaction(document, u"Delete apartment group types")
        try:
            done_types = set()
            for group_id, item in info.items():
                try:
                    type_id = _id_int(item["type"].Id)
                except Exception:
                    continue                    # (the type is gone already - Revit removed it, or it was deleted just before)
                if type_id in done_types:
                    continue
                done_types.add(type_id)
                try:
                    if item["type"].Groups.Size == 0:
                        document.Delete(item["type"].Id)
                        deleted_types += 1
                except Exception:
                    _log(u"  не вдалося видалити тип групи «{}»: {}".format(item["name"], traceback.format_exc()))
            _commit(transaction)
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise

        # (Room Bounding of the roofs and floors is switched off only when the floor's group is made: floor_group.run.)

        # The coloured corridor lines are not drawn any more; the ones an earlier run left in the plan are taken away.
        try:
            import corridor_debug
            corridor_debug.remove(document)
        except Exception:
            _log(u"  старі лінії коридору не видалено: {}".format(traceback.format_exc()))

        # Which wall face every dimension measures to, before any wall is touched.
        dimension_snapshots = []
        try:
            dimension_snapshots = _snapshot_dimensions(document, info)
        except Exception:
            _log(u"  розміри не вдалося запам'ятати: {}".format(traceback.format_exc()))

        # 1a. Walls along a side of the footprint that runs a few degrees off them (the sides of a bent building) are turned
        # onto its direction first; the steps below then find them parallel to the side.
        if align or external:
            try:
                turned_walls = _tilt_walls(document, info, entries)
                if turned_walls:
                    _log(u"  стін повернуто під кут сторін плям: {}.".format(turned_walls))
            except Exception:
                _log(u"  стіни під кутом до сторін плям не оброблено: {}".format(traceback.format_exc()))

        # 1b. Internal walls onto the footprints' inside sides.
        moved_walls = 0
        removed_double_walls = 0
        if align:
            moved_walls, removed_double_walls = _align_internal_walls(document, info, entries)

        # 1c. Exterior walls - after the inside walls and the stair/lift core (those
        # steps ran before this one), BEFORE the duplicate walls are removed, which
        # always comes last: the line between the two walls of each exterior wall
        # goes onto the footprint's outside side.
        moved_external = 0
        if external:
            moved_external = _align_external_walls(document, info, entries)

        # 2. Walls of different apartments that overlap.
        walls = []
        if dedupe:
            for group_id, item in info.items():
                for member_id in item["members"]:
                    element = document.GetElement(member_id)
                    if isinstance(element, Wall):
                        record = _wall_record(element, group_id)
                        if record is not None:
                            walls.append(record)

        # What has to go off each wall: {wall id: {"record", "intervals"}}, the
        # intervals being stretches (feet from the wall's start) that lie on
        # another wall. A wall that is only partly covered loses just that part.
        cuts = {}

        def _remaining(cut):
            return _remaining_intervals(cut["record"]["length"], cut["intervals"])


        # The backend decides what goes off each wall (and which columns are in the way).
        remote_dedupe = _dedupe_remote(document, info, walls, core_walls) if dedupe else None
        if remote_dedupe is not None:
            cuts.update(remote_dedupe["cuts"])

        deleted_walls = 0
        trimmed_walls = 0
        deleted_columns = 0
        transaction = _transaction(document, u"Delete duplicate walls")
        try:
            for wall_id, cut in cuts.items():
                record = cut["record"]
                remaining = _remaining(cut)
                if not remaining:
                    try:
                        document.Delete(record["el"].Id)
                        deleted_walls += 1
                        _log(u"  видалено стіну Id {} (лежить на стіні іншої квартири).".format(wall_id))
                    except Exception:
                        _log(u"  стіну Id {} видалити не вдалося: {}".format(wall_id, traceback.format_exc()))
                    continue

                try:
                    _keep_only(document, record, remaining, info)
                    trimmed_walls += 1
                    _log(u"  стіну Id {}: видалено частину, що лежить на іншій стіні; залишено {} шт. ({}).".format(
                        wall_id, len(remaining),
                        u", ".join(u"{:.2f}–{:.2f} м".format(a * agp.FT_TO_M, b * agp.FT_TO_M) for a, b in remaining)))
                except Exception:
                    _log(u"  стіну Id {} обрізати не вдалося: {}".format(wall_id, traceback.format_exc()))

            # Structural columns in the way: any column of an apartment that
            # stands in a wall of another apartment (or of a stair core), or on
            # another apartment's column.
            columns = remote_dedupe["columns"] if remote_dedupe is not None else []
            deleted_column_ids = set()
            for column in columns:
                blocker = remote_dedupe["blockers"].get(column["id"])
                if blocker is None:
                    continue
                try:
                    document.Delete(column["el"].Id)
                    deleted_column_ids.add(column["id"])
                    deleted_columns += 1
                    _log(u"  видалено колону Id {} ({} заважає).".format(column["id"], blocker))
                except Exception:
                    _log(u"  колону Id {} видалити не вдалося: {}".format(column["id"], traceback.format_exc()))
            _commit(transaction)
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise
        # What is left of the gaps between the walls (the walls that were cut, the ones that moved) is closed once more, now
        # that everything has moved: a wall end that stops short of the wall in front of it goes up to it.
        transaction = _transaction(document, u"Close wall gaps")
        try:
            closed_gaps = _close_wall_gaps(document, info)
            try:                      # (the room separation lines did not move with the walls: onto what is in front of them)
                import room_closing
                lengthened = room_closing.extend_lines(document, info)
                if lengthened:
                    _log(u"  подовжено розділювачів кімнат: {}.".format(lengthened))
            except Exception:
                _log(u"  розділювачі кімнат не подовжено: {}".format(traceback.format_exc()))
            _commit(transaction)
            if closed_gaps:
                _log(u"  після всіх змін закрито проміжків між стінами: {}.".format(closed_gaps))
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            _log(u"  проміжки між стінами не закрито: {}".format(traceback.format_exc()))
        # The little pieces of walls that border no room go; then every room that the walls do not enclose gets the walls it lacks.
        transaction = _transaction(document, u"Remove wall stubs, close rooms")
        try:
            stubs = _remove_wall_stubs(document, info)
            # (_close_rooms is NOT called: it took rooms for unenclosed by their area before Revit had worked it out again, and
            # made walls along saved outlines that no longer fit - see the log of 19.11: ~50 wrong walls.)
            stretched_for_rooms, made_for_rooms = 0, 0
            _commit(transaction)
            if stubs:
                _log(u"  видалено кусочків стін: {}.".format(stubs))
            if stretched_for_rooms or made_for_rooms:
                _log(u"  щоб закрити кімнати: стін подовжено {}, стін зроблено {}.".format(stretched_for_rooms, made_for_rooms))
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            _log(u"  кусочки стін / закриття кімнат: {}".format(traceback.format_exc()))
        _log_open_ends(document, info, u"  after the walls")

        # Dimensions that Revit re-pointed to the other face of a wall (or lost
        # with a deleted wall) are put back on the face they measured to.
        repaired_dims = 0
        if dimension_snapshots:
            transaction = _transaction(document, u"Repair dimensions")
            try:
                repaired_dims = _repair_dimensions(document, dimension_snapshots)
                _commit(transaction)
            except Exception:
                if transaction.HasStarted() and not transaction.HasEnded():
                    transaction.RollBack()
                _log(u"  розміри не виправлено: {}".format(traceback.format_exc()))
            if repaired_dims:
                _log(u"  виправлено розмірів, що змінили бік стіни: {}".format(repaired_dims))

        # 3. Group every apartment again under its old name.
        regrouped = 0
        transaction = _transaction(document, u"Regroup apartments")
        try:
            for group_id, item in info.items():
                ids = List[ElementId]()
                for member_id in item["members"]:
                    element = document.GetElement(member_id)
                    if element is None or not element.IsValidObject:
                        continue
                    try:
                        if element.ViewSpecific:
                            continue
                    except Exception:
                        pass
                    ids.Add(member_id)
                if ids.Count == 0:
                    continue

                new_group = document.Create.NewGroup(ids)
                _unique_type_name(document, new_group, item["name"])

                entry = entries[group_id]
                placed_apartments.record(
                    document, new_group, entry.get("roofId"), entry.get("name"), entry.get("rvtPath"),
                    rooms=entry.get("rooms"), z=entry.get("z"), pending_tags=entry.get("pendingTags"),
                    flip=entry.get("flip"), origin=entry.get("origin"))
                item["new_group_id"] = new_group.Id
                if item.get("rebuild"):
                    agp.keep_rebuild_data(new_group.UniqueId, item["rebuild"])
                regrouped += 1
            _commit(transaction)
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise

        # The dimensions and tags that were attached to the apartments are made
        # again, tied to the walls and rooms as they are now.
        dims_made, tags_rebuilt = 0, 0
        for group_id, item in info.items():
            if not item.get("rebuild") or item.get("new_group_id") is None:
                continue
            try:
                new_group = document.GetElement(item["new_group_id"])
                made_dims, made_tags, waiting = agp.rebuild_annotations(document, new_group, item["rebuild"])
                dims_made += made_dims
                tags_rebuilt += made_tags
                if waiting:
                    # Rooms not enclosed yet: kept with the apartment for later.
                    pending = {
                        "metas": waiting, "rotation": item["rebuild"]["tag_rotation"],
                        "mirror": list(item["rebuild"]["tag_mirror"]) if item["rebuild"]["tag_mirror"] else None,
                        "levelId": item["rebuild"]["level_id"],
                    }
                    placed_apartments.set_pending_tags(document, new_group.UniqueId, pending)
            except Exception:
                _log(u"  розмірні лінії/позначки не відновлено: {}".format(traceback.format_exc()))

        # With the overlapping walls gone the rooms are enclosed: the room tags
        # (and the apartment tag) that had to wait can be made now.
        tags_made = 0
        try:
            tags_made = agp.flush_pending_room_tags(document)
        except Exception:
            _log(u"  позначки приміщень не створено: {}".format(traceback.format_exc()))

        # The room tags turned with the apartments: back to horizontal.
        tags_upright = 0
        try:
            tags_upright = _upright_room_tags(document, info)
        except Exception:
            _log(u"  позначки приміщень не вирівняно: {}".format(traceback.format_exc()))

        tg.Assimilate()
        done = [u"розгруповано {}".format(len(info))]
        if tags_upright:
            done.append(u"позначок приміщень повернуто горизонтально {}".format(tags_upright))
        if dims_made or tags_rebuilt:
            done.append(u"відновлено розмірів {} і позначок {}".format(dims_made, tags_rebuilt))
        if tags_made:
            done.append(u"створено позначок приміщень {}".format(tags_made))
        if align:
            done.append(u"переміщено стін {}".format(moved_walls))
        if external:
            done.append(u"переміщено зовнішніх стін {}".format(moved_external))
            if removed_double_walls:
                done.append(u"видалено зовнішніх стін подвійних стін {}".format(removed_double_walls))
        if dedupe:
            done.append(u"видалено дублюючих стін {}, частково обрізано {}, видалено колон {}".format(deleted_walls, trimmed_walls, deleted_columns))
        done.append(u"згруповано знову {}".format(regrouped))
        return _result(True, u", ".join(done) + u".")
    except Exception as error:
        try:
            tg.RollBack()
        except Exception:
            pass
        _log(u"[ERROR] {}".format(traceback.format_exc()))
        return _result(False, u"не вдалося ({}); зміни скасовано.".format(error))
