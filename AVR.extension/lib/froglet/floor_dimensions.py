# -*- coding: utf-8 -*-
"""The dimensions of a floor plan, made from scratch (the floor group cuts and deletes walls, and the dimensions tied to them go
with them - so every dimension of the plan is deleted and made again).

Every apartment gets: for each of its rooms two dimensions of its two sides - between the inner faces of the walls round it
(through the middle of the room) - and two overall dimensions of the apartment, one along each of its two axes, outside it:
for a wall with windows (an exterior one) between the two walls, the self-supporting one and the insulation (the outer face of
the self-supporting wall is the line between them); for an internal wall through the middle of the wall.

Every step is guarded: a dimension that cannot be made (walls that are not parallel, a reference that is not there) is
skipped and counted, the rest goes on.
"""

import math
import re
import traceback

import apartment_group_placement as agp

_OVERALL_OFFSET_FT = 3.0          # an overall dimension stands this far outside the apartment
_MIN_ROOM_SIDE_FT = 1.0
_THICK_WALL_FT = 0.4
_APARTMENT_TEXT_MM = 2.5                  # the text size of an apartment's own dimensions
_APARTMENT_SUFFIX = u"_текст2,5"          # ends the name of a type made for them
_FT_TO_MM = 304.8


def _id_int(element_id):
    try:
        return int(element_id.Value)
    except Exception:
        return int(element_id.IntegerValue)


def _log(text):
    agp._log(u"[FLOOR DIMENSIONS] " + text)


def _cross(ax, ay, bx, by):
    return ax * by - ay * bx


def _dimension_type(document):
    """The dimension type of the project's own: «AVR_R&D_Основний…» when there is one, else the default linear type."""
    from Autodesk.Revit.DB import DimensionType, ElementTypeGroup, FilteredElementCollector

    try:
        for dimension_type in FilteredElementCollector(document).OfClass(DimensionType):
            name = agp._element_name(dimension_type) or u""
            if name.startswith(u"AVR_R&D_Основний") and not re.search(u"(_[0-9]+мм|_текст2,5)$", name):      # (not a copy)
                return dimension_type
    except Exception:
        pass
    try:
        return document.GetElement(document.GetDefaultElementTypeId(ElementTypeGroup.LinearDimensionType))
    except Exception:
        return None


def delete_dimensions(document, view):
    """Every dimension of the plan goes, but the sizes of the footprints (tied to the roofs, which nothing cuts). Must run
    inside an open Transaction. Returns how many."""
    from Autodesk.Revit.DB import Dimension, FilteredElementCollector

    kept = []
    try:
        import footprint_dimensions

        kept = [item["id"] for item in footprint_dimensions.footprint_dimensions_of(document, view)]
    except Exception:
        _log(u"розміри плям не визначено: {}".format(traceback.format_exc()))
    ids = [element.Id for element in FilteredElementCollector(document, view.Id).OfClass(Dimension)
           if element.Id not in kept]
    deleted = 0
    for element_id in ids:
        try:
            document.Delete(element_id)
            deleted += 1
        except Exception:
            continue
    return deleted


def _boundary(room):
    """The room's outer boundary as [{"p0", "p1", "length", "wall"}] (a straight stretch each; wall = the Wall it is on or None)."""
    from Autodesk.Revit.DB import Line, SpatialElementBoundaryOptions, Wall

    document = room.Document
    best, best_length = None, 0.0
    for loop in room.GetBoundarySegments(SpatialElementBoundaryOptions()) or []:
        items, total = [], 0.0
        for segment in loop:
            try:
                curve = segment.GetCurve()
            except Exception:
                continue
            if not isinstance(curve, Line):
                continue
            p0, p1 = curve.GetEndPoint(0), curve.GetEndPoint(1)
            length = math.hypot(p1.X - p0.X, p1.Y - p0.Y)
            if length < 1e-6:
                continue
            wall = None
            try:
                element = document.GetElement(segment.ElementId)
                if isinstance(element, Wall):
                    wall = element
            except Exception:
                wall = None
            items.append({"p0": (p0.X, p0.Y), "p1": (p1.X, p1.Y), "length": length, "wall": wall})
            total += length
        if items and total > best_length:
            best, best_length = items, total
    return best or []


def _wall_line(wall):
    """((x0, y0), (x1, y1)) of a straight wall's centre line, or None."""
    from Autodesk.Revit.DB import Line

    try:
        curve = wall.Location.Curve
    except Exception:
        return None
    if not isinstance(curve, Line):
        return None
    p0, p1 = curve.GetEndPoint(0), curve.GetEndPoint(1)
    return (p0.X, p0.Y), (p1.X, p1.Y)


def _face_on_side_of(document, wall, point):
    """The reference to the face of `wall` on the side of `point` (the wall's face toward it), or None."""
    import duplicate_walls as dw

    line = _wall_line(wall)
    if line is None:
        return None
    (x0, y0), (x1, y1) = line
    length = math.hypot(x1 - x0, y1 - y0)
    normal = (-(y1 - y0) / length, (x1 - x0) / length)
    side = 1 if (point[0] - x0) * normal[0] + (point[1] - y0) * normal[1] > 0 else -1
    return dw._face_reference(document, _id_int(wall.Id), side)


def _face_away_from(document, wall, point):
    """The reference to the face of `wall` turned away from `point`."""
    import duplicate_walls as dw

    line = _wall_line(wall)
    if line is None:
        return None
    (x0, y0), (x1, y1) = line
    length = math.hypot(x1 - x0, y1 - y0)
    normal = (-(y1 - y0) / length, (x1 - x0) / length)
    side = -1 if (point[0] - x0) * normal[0] + (point[1] - y0) * normal[1] > 0 else 1
    return dw._face_reference(document, _id_int(wall.Id), side)


def _centre_reference(wall):
    """A reference to the centre line of the wall (what a dimension to the middle of a wall measures to), or None."""
    from Autodesk.Revit.DB import Reference

    try:
        return Reference(wall)
    except Exception:
        return None


def _has_windows(wall):
    from Autodesk.Revit.DB import BuiltInCategory

    try:
        for insert_id in wall.FindInserts(True, True, True, True):
            element = wall.Document.GetElement(insert_id)
            if element is not None and element.Category is not None \
                    and _id_int(element.Category.Id) == int(BuiltInCategory.OST_Windows):
                return True
    except Exception:
        pass
    return False


def _make(document, view, p0, p1, references, dimension_type):
    """One dimension along the line p0-p1 (x, y, z) between the two references; None when Revit refuses."""
    from Autodesk.Revit.DB import Line, ReferenceArray, XYZ

    if references[0] is None or references[1] is None:
        return None
    try:
        array = ReferenceArray()
        array.Append(references[0])
        array.Append(references[1])
        dimension = document.Create.NewDimension(view, Line.CreateBound(XYZ(*p0), XYZ(*p1)), array)
        if dimension_type is not None:
            try:
                if dimension.DimensionType.Id != dimension_type.Id:
                    dimension.DimensionType = dimension_type
            except Exception:
                pass
        return dimension
    except Exception:
        return None


def room_dimensions(document, view, room, z, dimension_type):
    """The two dimensions of a room: between the inner faces of the walls round it, along its two sides, through its middle.
    Returns how many were made."""
    segments = _boundary(room)
    if len(segments) < 3 or room.Location is None:
        return 0
    centre = room.Location.Point
    c = (centre.X, centre.Y)
    longest = max(segments, key=lambda item: item["length"])
    ux, uy = (longest["p1"][0] - longest["p0"][0]) / longest["length"], (longest["p1"][1] - longest["p0"][1]) / longest["length"]
    made = 0
    for direction in ((ux, uy), (-uy, ux)):
        hits = []                       # (distance from the centre along the direction, the point, the segment)
        for item in segments:
            sx, sy = (item["p1"][0] - item["p0"][0]) / item["length"], (item["p1"][1] - item["p0"][1]) / item["length"]
            denominator = _cross(direction[0], direction[1], sx, sy)
            if abs(denominator) < 0.2:
                continue
            qx, qy = item["p0"][0] - c[0], item["p0"][1] - c[1]
            t = _cross(qx, qy, sx, sy) / denominator
            w = _cross(qx, qy, direction[0], direction[1]) / denominator
            if -0.05 <= w <= item["length"] + 0.05:
                hits.append((t, (c[0] + direction[0] * t, c[1] + direction[1] * t), item))
        behind = [hit for hit in hits if hit[0] < -0.05]
        ahead = [hit for hit in hits if hit[0] > 0.05]
        if not behind or not ahead:
            continue
        first = max(behind, key=lambda hit: hit[0])
        second = min(ahead, key=lambda hit: hit[0])
        if second[0] - first[0] < _MIN_ROOM_SIDE_FT or first[2]["wall"] is None or second[2]["wall"] is None:
            continue
        references = (
            _face_on_side_of(document, first[2]["wall"], c),
            _face_on_side_of(document, second[2]["wall"], c),
        )
        if _make(document, view, (first[1][0], first[1][1], z), (second[1][0], second[1][1], z), references, dimension_type):
            made += 1
    return made


def _inside_offset(rooms, segments, direction, across, along_low, along_high, z):
    """Where (along `across`) the overall dimension stands: INSIDE the apartment - the outermost line, from the apartment's far
    side inward, whose two ends and middle are in the apartment's rooms; the middle of the apartment when there is none."""
    from Autodesk.Revit.DB import XYZ

    values = [point[0] * across[0] + point[1] * across[1] for item in segments for point in (item["p0"], item["p1"])]
    top, bottom = max(values), min(values)

    def inside(offset, along):
        point = XYZ(direction[0] * along + across[0] * offset, direction[1] * along + across[1] * offset, z + 1.0)
        for room in rooms:
            try:
                if room.IsPointInRoom(point):
                    return True
            except Exception:
                continue
        return False

    tests = (along_low + 0.8, (along_low + along_high) / 2.0, along_high - 0.8)
    offset = top - 1.0
    while offset >= bottom + 1.0:
        if all(inside(offset, along) for along in tests):
            return offset
        offset -= 0.5
    return (top + bottom) / 2.0


def _round_values(dimension_type, base, step):
    """The values of `dimension_type` rounded to `step` mm, with the unit symbol of `base`."""
    from Autodesk.Revit.DB import FormatOptions, UnitTypeId

    options = FormatOptions(UnitTypeId.Millimeters)
    options.UseDefault = False
    try:
        symbol = base.GetUnitsFormatOptions().GetSymbolTypeId()
        options.SetSymbolTypeId(symbol)
    except Exception:
        pass
    options.Accuracy = float(step)
    dimension_type.SetUnitsFormatOptions(options)


def _set_text_size(dimension_type, millimetres):
    from Autodesk.Revit.DB import BuiltInParameter

    try:
        parameter = dimension_type.get_Parameter(BuiltInParameter.TEXT_SIZE)
        if abs(parameter.AsDouble() * _FT_TO_MM - millimetres) > 0.01:
            parameter.Set(millimetres / _FT_TO_MM)
    except Exception:
        _log(u"розмір тексту {} мм не задано: {}".format(millimetres, traceback.format_exc()))


def _types_by_name(document):
    """{(name, style): dimension type}"""
    from Autodesk.Revit.DB import DimensionType, FilteredElementCollector

    found = {}
    for dimension_type in FilteredElementCollector(document).OfClass(DimensionType):
        try:
            found.setdefault((agp._element_name(dimension_type) or u"", str(dimension_type.StyleType)), dimension_type)
        except Exception:
            continue
    return found


def small_apartment_text(document, source, detail_groups):
    """An apartment brings its dimensions with it (in its attached detail groups), written in the types of its own file -
    or, by name, in the project's. So that they come with a 2.5 mm text and no type the project already has is changed:
    in the apartment's file as it is held in memory (closed without saving) every dimension type its dimensions use is
    renamed to «<name>_текст2,5» and given that text; a project that has «<name>» gets a copy «<name>_текст2,5» of its
    own one, which the paste then takes. Call before the paste, outside any transaction. Returns {name: the project's
    type} of those copies."""
    from Autodesk.Revit.DB import Dimension, Transaction

    try:
        from Autodesk.Revit.UI import UIDocument

        if UIDocument(source).GetOpenUIViews().Count:       # (the user has this file open: it is not to be touched)
            _log(u"файл квартири відкритий користувачем - типи його розмірів не змінено.")
            return {}
    except Exception:
        pass

    used = {}
    for group in detail_groups:
        for member_id in group.GetMemberIds():
            element = source.GetElement(member_id)
            if isinstance(element, Dimension):
                dimension_type = element.DimensionType
                used[_id_int(dimension_type.Id)] = dimension_type
    if not used:
        return {}

    wanted = []                                             # (type in the file, its name now, the name it gets, style)
    for dimension_type in used.values():
        name = agp._element_name(dimension_type) or u""
        new_name = name if name.endswith(_APARTMENT_SUFFIX) else name + _APARTMENT_SUFFIX
        wanted.append((dimension_type, name, new_name, str(dimension_type.StyleType)))

    made = {}
    host = _types_by_name(document)
    transaction = Transaction(document, "Froglet: apartment dimension types")
    transaction.Start()
    try:
        for _dimension_type_of_file, name, new_name, style in wanted:
            own = host.get((new_name, style))
            if own is None:
                original = host.get((name, style))
                if original is None:
                    continue                                # (the project has none: the file's one comes with the paste)
                own = original.Duplicate(new_name)
                host[(new_name, style)] = own
            _set_text_size(own, _APARTMENT_TEXT_MM)
            made[new_name] = own
        transaction.Commit()
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise

    transaction = Transaction(source, "Froglet: apartment dimension text")
    transaction.Start()
    try:
        for dimension_type, name, new_name, _style in wanted:
            if name != new_name:
                dimension_type.Name = new_name
            _set_text_size(dimension_type, _APARTMENT_TEXT_MM)
        transaction.Commit()
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    return made


def _five_mm_type(document, base):
    """A copy of the dimension type `base` whose values are rounded to 5 mm (a whole number of mm that divides by 5) and
    written with the apartments' 2.5 mm text; made once."""
    from Autodesk.Revit.DB import DimensionType, FilteredElementCollector

    if base is None:
        return None
    name = (agp._element_name(base) or u"") + u"_5мм"
    found = None
    for candidate in FilteredElementCollector(document).OfClass(DimensionType):
        if (agp._element_name(candidate) or u"") == name:
            found = candidate
            break
    try:
        if found is None:
            found = base.Duplicate(name)
        _round_values(found, base, 5)
        _set_text_size(found, _APARTMENT_TEXT_MM)
        return found
    except Exception:
        _log(u"тип розмірів з округленням до 5 мм не створено: {}".format(traceback.format_exc()))
        return base


def overall_dimensions(document, view, rooms, z, dimension_type):
    """The two overall dimensions of an apartment (along its two axes), outside it. Returns how many were made."""
    segments = []
    for room in rooms:
        segments.extend(_boundary(room))
    segments = [item for item in segments if item["wall"] is not None]
    if len(segments) < 4:
        return 0
    longest = max(segments, key=lambda item: item["length"])
    ux, uy = (longest["p1"][0] - longest["p0"][0]) / longest["length"], (longest["p1"][1] - longest["p0"][1]) / longest["length"]
    xs = [point[0] for item in segments for point in (item["p0"], item["p1"])]
    ys = [point[1] for item in segments for point in (item["p0"], item["p1"])]
    centre = (sum(xs) / len(xs), sum(ys) / len(ys))

    walls = {}
    for item in segments:
        walls[_id_int(item["wall"].Id)] = item["wall"]
    made = 0
    for direction in ((ux, uy), (-uy, ux)):
        across = (-direction[1], direction[0])
        # the walls that stand across this direction (their lines run along `across`), by where they are along it
        across_walls = []
        for wall in walls.values():
            line = _wall_line(wall)
            if line is None:
                continue
            (x0, y0), (x1, y1) = line
            length = math.hypot(x1 - x0, y1 - y0)
            if length < 2.0 or abs(((x1 - x0) * direction[0] + (y1 - y0) * direction[1]) / length) > 0.2:
                continue
            middle = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
            try:
                thick = wall.Width >= _THICK_WALL_FT
            except Exception:
                thick = True
            across_walls.append((middle[0] * direction[0] + middle[1] * direction[1], wall, thick))
        thick_walls = [item for item in across_walls if item[2]] or across_walls
        if len(thick_walls) < 2:
            continue
        low, high = min(thick_walls, key=lambda item: item[0]), max(thick_walls, key=lambda item: item[0])
        if low[1].Id == high[1].Id or high[0] - low[0] < 2.0:
            continue
        references = []
        for found in (low, high):
            wall = found[1]
            if _has_windows(wall):
                reference = _face_away_from(document, wall, centre)        # (the line between the wall and its insulation)
            else:
                reference = _centre_reference(wall) or _face_on_side_of(document, wall, centre)
            references.append(reference)
        offset = _inside_offset(rooms, segments, direction, across, low[0], high[0], z)
        p0 = (direction[0] * low[0] + across[0] * offset, direction[1] * low[0] + across[1] * offset, z)
        p1 = (direction[0] * high[0] + across[0] * offset, direction[1] * high[0] + across[1] * offset, z)
        dimension = _make(document, view, p0, p1, references, dimension_type)
        if dimension is None and references[0] is not None and references[1] is not None:
            # the centre of an internal wall is not a reference Revit takes here: the face toward the apartment instead
            references = [
                _face_on_side_of(document, found[1], centre) if not _has_windows(found[1]) else references[index]
                for index, found in enumerate((low, high))
            ]
            dimension = _make(document, view, p0, p1, references, dimension_type)
        if dimension is not None:
            made += 1
    return made


def rebuild(document, view, apartments):
    """Delete every dimension of `view` and make them from scratch. `apartments`: [[element ids of the members of one
    apartment]]. Runs its own transactions. Returns {"deleted", "rooms", "overall", "failed"}."""
    import duplicate_walls as dw
    from Autodesk.Revit.DB.Architecture import Room

    result = {"deleted": 0, "rooms": 0, "overall": 0, "failed": 0}
    transaction = dw._transaction(document, u"Delete the dimensions of the plan")
    try:
        result["deleted"] = delete_dimensions(document, view)
        dw._commit(transaction)
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        _log(u"розміри не видалено: {}".format(traceback.format_exc()))
        return result

    try:
        level = view.GenLevel
        z = level.Elevation if level is not None else 0.0
    except Exception:
        z = 0.0
    transaction = dw._transaction(document, u"Dimensions of the floor")
    try:
        dimension_type = _five_mm_type(document, _dimension_type(document))
        for member_ids in apartments:
            rooms = []
            for member_id in member_ids:
                try:
                    element = document.GetElement(member_id)
                    if isinstance(element, Room) and element.IsValidObject and element.Area > 1e-6:
                        rooms.append(element)
                except Exception:
                    continue
            if not rooms:
                continue
            for room in rooms:
                try:
                    wanted = 2
                    made = room_dimensions(document, view, room, z, dimension_type)
                    result["rooms"] += made
                    result["failed"] += wanted - made
                except Exception:
                    result["failed"] += 2
                    _log(u"розміри кімнати Id {}: {}".format(_id_int(room.Id), traceback.format_exc()))
            try:
                made = overall_dimensions(document, view, rooms, z, dimension_type)
                result["overall"] += made
                result["failed"] += 2 - made
            except Exception:
                result["failed"] += 2
                _log(u"габарити квартири: {}".format(traceback.format_exc()))
        dw._commit(transaction)
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        _log(u"розміри не створено: {}".format(traceback.format_exc()))
    return result
