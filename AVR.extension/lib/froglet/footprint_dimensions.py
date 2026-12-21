# -*- coding: utf-8 -*-
"""The sizes of the apartment footprints on a new floor plan: Revit dimensions tied to the roofs themselves - to the side
faces of a footprint's roof, or to its vertical edge where a side is slanted. Nothing is drawn: no lines, no reference
planes.

Which sizes (as the scheme of the window showed them once): the two overall sizes of every footprint, one more for the
short arm of a bent (L) footprint, and a length that another size shows already only once. Written in the dimension type
of the project with a 5 mm text (made when there is none).

A footprint with an apartment on it shows no sizes; they come back when the apartment is deleted (`sync()`).

`plan()` is pure geometry (no Revit): it says what to measure and where the dimension stands. `create()` makes it in Revit.
"""
import math
import traceback

from floor_scheme import point_in_polygon

FT_TO_MM = 304.8
_OFFSET_PAPER_MM = 8.0          # a dimension stands this far from its side, on paper
_PROBE_PAPER_MM = 11.0          # ... and its text about this far (to see whether it lands on another footprint)
_ALIGNED = math.radians(20.0)   # a longest side this close to the axes of the view: the sizes are measured along them
_OWN_SIDE = math.radians(5.0)   # a side this close to an axis gives the exact direction to measure in
_FULL_REACH = 0.95              # a side the outline covers this much of the size's length carries the size
_SAME_DIRECTION = math.sin(math.radians(3.0))
_SAME_SPAN = 0.9                # two sizes of one value covering this much of each other show the same length
_MIN_EXTRA_SIDE_MM = 1200.0     # a side shorter than this gets no size of its own (a step, a notch)
_SHOWN_LENGTH = 0.03            # a size whose length differs from a side's by less than this share shows that side
_REACH_TOLERANCE_FT = 0.2
_CLASH_FT = 4.0                 # two dimension texts closer than this are on top of each other


def round_tens(millimetres):
    """1122 -> 1120, 1125 -> 1130."""
    return int(math.floor(millimetres / 10.0 + 0.5)) * 10


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _sides(polygon):
    """[(start, end, length, unit direction)] of every side of some length."""
    sides = []
    for index in range(len(polygon)):
        a, b = polygon[index], polygon[(index + 1) % len(polygon)]
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        if length > 1e-6:
            sides.append((a, b, length, ((b[0] - a[0]) / length, (b[1] - a[1]) / length)))
    return sides


def _axes(polygon):
    """The two directions the footprint is measured in: the axes of the view (a really turned footprint: its longest side's),
    each made exact by the longest side that stands across it - a dimension has to be square to the faces it measures."""
    sides = _sides(polygon)
    longest = max(sides, key=lambda side: side[2])
    theta = math.atan2(longest[3][1], longest[3][0])
    quarter = math.pi / 2.0
    if abs(theta - round(theta / quarter) * quarter) <= _ALIGNED:
        theta = 0.0
    axes = []
    for axis in ((math.cos(theta), math.sin(theta)), (-math.sin(theta), math.cos(theta))):
        best = None
        for _a, _b, length, (dx, dy) in sides:
            normal = (-dy, dx) if _dot((-dy, dx), axis) >= 0 else (dy, -dx)
            if abs(_cross(normal, axis)) <= math.sin(_OWN_SIDE) and (best is None or length > best[0]):
                best = (length, normal)
        axes.append(axis if best is None else best[1])
    return axes


def _point(d, across, along_value, across_value):
    """The point with these coordinates along `d` and along `across` (the two need not be exactly square)."""
    determinant = _cross(d, across)
    return ((along_value * across[1] - across_value * d[1]) / determinant,
            (across_value * d[0] - along_value * across[0]) / determinant)


def _side_key(probe, polygons, centre, placed, reach):
    """How good a side is for a size: the outline stands on it from end to end, free of other footprints, not crowded by
    another dimension, farther from the middle of the floor."""
    free = not any(point_in_polygon(probe, other) for other in polygons)
    crowded = any(math.hypot(probe[0] - x, probe[1] - y) < _CLASH_FT for x, y in placed)
    return (reach >= _FULL_REACH, free, not crowded, math.hypot(probe[0] - centre[0], probe[1] - centre[1]))


def _overall_options(polygon, d, offset, probe_offset):
    """(low, high, [(probe, point of the dimension line, reach, across value of the side)]) of the overall size along `d`."""
    across = (-d[1], d[0])
    us = [_dot(p, d) for p in polygon]
    vs = [_dot(p, across) for p in polygon]
    low, high = min(us), max(us)
    middle = (low + high) / 2.0
    options = []
    for edge, sign in ((min(vs), -1.0), (max(vs), 1.0)):
        tolerance = max(_REACH_TOLERANCE_FT, 0.01 * (high - low))
        on_side = [u for u, v in zip(us, vs) if abs(v - edge) <= tolerance]
        reach = 0.0 if len(on_side) < 2 or high - low < 1e-9 else (max(on_side) - min(on_side)) / (high - low)
        options.append((_point(d, across, middle, edge + sign * probe_offset),
                        _point(d, across, middle, edge + sign * offset), reach, edge))
    return low, high, options


def _end_vertex(polygon, d, value, across_value):
    """The vertex of the outline at `value` along `d` that is nearest to the side the dimension stands by."""
    across = (-d[1], d[0])
    found = [p for p in polygon if abs(_dot(p, d) - value) <= _REACH_TOLERANCE_FT]
    return min(found, key=lambda p: abs(_dot(p, across) - across_value))


def _duplicates(records):
    """The numbers of the records that show a length another record shows - the same value, running the same way, over the
    same stretch of the plan. The better placed one of each pair stays."""
    dropped = set()
    for i, first in enumerate(records):
        if i in dropped:
            continue
        for j in range(i + 1, len(records)):
            second = records[j]
            if j in dropped or second["polygon"] == first["polygon"] or second["value"] != first["value"]:
                continue
            if abs(_cross(first["d"], second["d"])) > _SAME_DIRECTION:
                continue
            values = [_dot(p, first["d"]) for p in second["points"]]
            overlap = min(first["high"], max(values)) - max(first["low"], min(values))
            if overlap < _SAME_SPAN * min(first["high"] - first["low"], max(values) - min(values)):
                continue
            loser = i if second["key"] > first["key"] else j
            dropped.add(loser)
            if loser == i:
                break
    return dropped


def _extra_size(index, polygon, polygons, offset, probe_offset, sizes):
    """The one more size of a bent footprint: the longest side on the outside of the floor whose length no size shows yet -
    the short arm of an L. None when there is none."""
    axes = _axes(polygon)
    count = len(polygon)
    kinds = []
    for i in range(count):
        a, b = polygon[i], polygon[(i + 1) % count]
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        kind = None
        if length > 1e-9:
            for number, axis in enumerate(axes):
                if abs(_cross((b[0] - a[0], b[1] - a[1]), axis)) / length < 0.1:
                    kind = number
        kinds.append(kind)
    if len(set(kinds)) < 2 or all(kind is None for kind in kinds):
        return None
    start = next((i for i in range(count) if kinds[i] != kinds[i - 1]), 0)
    runs = []                                # [kind, first point, last point]
    for step in range(count):
        i = (start + step) % count
        if kinds[i] is None:
            continue
        if runs and step > 0 and runs[-1][0] == kinds[i] and kinds[(i - 1) % count] == kinds[i]:
            runs[-1][2] = polygon[(i + 1) % count]
        else:
            runs.append([kinds[i], polygon[i], polygon[(i + 1) % count]])

    others = [other for number, other in enumerate(polygons) if number != index]
    best = None
    for kind, a, b in runs:
        d = axes[kind]
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        extent = max(_dot(p, d) for p in polygon) - min(_dot(p, d) for p in polygon)
        if length * FT_TO_MM < _MIN_EXTRA_SIDE_MM or length >= 0.97 * extent:
            continue                          # (too short; or as long as an overall size, which shows it)
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        middle = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        normal = (-uy, ux)
        if point_in_polygon((middle[0] + normal[0] * 0.3, middle[1] + normal[1] * 0.3), polygon):
            normal = (uy, -ux)
        probe = (middle[0] + normal[0] * probe_offset, middle[1] + normal[1] * probe_offset)
        if any(point_in_polygon(probe, other) for other in others):
            continue                          # (a side that borders another footprint)
        shown = False
        for size in sizes:
            p0, p1 = size["ends"]
            span = abs(_dot(p1, size["d"]) - _dot(p0, size["d"]))
            if abs(_cross(size["d"], (ux, uy))) > 0.05 or abs(span - length) > _SHOWN_LENGTH * length:
                continue
            at = sorted((p[0] - a[0]) * ux + (p[1] - a[1]) * uy for p in (p0, p1))
            if min(length, at[1]) - max(0.0, at[0]) >= 0.9 * length:
                shown = True
                break
        if not shown and (best is None or length > best[0]):
            best = (length, d, a, b, (middle[0] + normal[0] * offset, middle[1] + normal[1] * offset))
    if best is None:
        return None
    _length, d, a, b, line = best
    low, high = sorted((a, b), key=lambda p: _dot(p, d))
    return {"polygon": index, "d": d, "ends": (low, high), "line": line,
            "value": round_tens((_dot(high, d) - _dot(low, d)) * FT_TO_MM)}


def plan(polygons, offset, probe_offset, obstacles=()):
    """The sizes of the footprints `polygons` - outlines in the axes of the view (x right, y up), feet.

    [{"polygon": number of the footprint, "d": unit direction measured in, "ends": (the vertex the size starts at, the one
    it ends at), "line": a point of the dimension line, "value": mm rounded to tens}]
    `offset` / `probe_offset`: how far from its side the dimension line / its text stands (feet). `obstacles`: outlines
    that get no sizes (footprints with an apartment on them) but are still there - a size is kept off them."""
    polygons = [list(polygon) for polygon in polygons]
    obstacles = [list(polygon) for polygon in obstacles]
    if not polygons:
        return []
    boxes = [(min(p[0] for p in polygon), min(p[1] for p in polygon),
              max(p[0] for p in polygon), max(p[1] for p in polygon)) for polygon in polygons + obstacles]
    centre = ((min(b[0] for b in boxes) + max(b[2] for b in boxes)) / 2.0,
              (min(b[1] for b in boxes) + max(b[3] for b in boxes)) / 2.0)

    records, placed = [], []
    for index, polygon in enumerate(polygons):
        others = [other for number, other in enumerate(polygons) if number != index] + obstacles
        for d in _axes(polygon):
            low, high, options = _overall_options(polygon, d, offset, probe_offset)
            keyed = [(_side_key(probe, others, centre, placed, reach), line, edge, probe)
                     for probe, line, reach, edge in options]
            key, line, edge, probe = max(keyed, key=lambda item: item[0])
            placed.append(probe)
            records.append({"polygon": index, "d": d, "low": low, "high": high, "points": polygon, "key": key,
                            "line": line, "edge": edge, "value": round_tens((high - low) * FT_TO_MM)})

    dropped = _duplicates(records)
    sizes = []
    for number, record in enumerate(records):
        if number in dropped:
            continue
        polygon = record["points"]
        ends = tuple(_end_vertex(polygon, record["d"], value, record["edge"]) for value in (record["low"], record["high"]))
        sizes.append({"polygon": record["polygon"], "d": record["d"], "ends": ends, "line": record["line"],
                      "value": record["value"]})
    for index, polygon in enumerate(polygons):
        extra = _extra_size(index, polygon, polygons + obstacles, offset, probe_offset, sizes)
        if extra is not None:
            sizes.append(extra)
    return sizes


# ---- Revit --------------------------------------------------------------------------------------------------------------

_FACE_TOLERANCE_FT = 0.1                     # a face / an edge this close to an end of a size is that end


def _log(text):
    try:
        import apartment_group_placement as agp

        agp._log(u"[FOOTPRINT DIMENSIONS] " + text)
    except Exception:
        pass


def _roof_references(roof):
    """(faces, edges) of the roof a dimension can be tied to: the upright flat faces [{"n": (x, y), "ends": [(x, y)],
    "ref"}] and the upright edges [{"p": (x, y), "ref"}]."""
    from Autodesk.Revit.DB import Line, Options, PlanarFace, Solid, ViewDetailLevel

    options = Options()
    options.ComputeReferences = True
    try:
        options.DetailLevel = ViewDetailLevel.Fine
    except Exception:
        pass
    faces, edges = [], []
    for item in roof.get_Geometry(options):
        if not isinstance(item, Solid):
            continue
        for face in item.Faces:
            if not isinstance(face, PlanarFace) or face.Reference is None or abs(face.FaceNormal.Z) > 0.01:
                continue
            normal = face.FaceNormal
            length = math.hypot(normal.X, normal.Y)
            points = []
            for loop in face.EdgeLoops:
                for edge in loop:
                    point = edge.AsCurve().GetEndPoint(0)
                    points.append((point.X, point.Y))
            faces.append({"n": (normal.X / length, normal.Y / length), "ends": points, "ref": face.Reference})
        for edge in item.Edges:
            curve = edge.AsCurve()
            if not isinstance(curve, Line) or edge.Reference is None:
                continue
            p0, p1 = curve.GetEndPoint(0), curve.GetEndPoint(1)
            if abs(p1.X - p0.X) < 1e-6 and abs(p1.Y - p0.Y) < 1e-6:
                edges.append({"p": (p0.X, p0.Y), "ref": edge.Reference})
    return faces, edges


def _face_at(faces, d, point):
    """The face square to `d` that goes through `point`, the nearest when there are several."""
    value = _dot(point, d)
    best = None
    for face in faces:
        if abs(_cross(face["n"], d)) > math.sin(math.radians(0.5)) or not face["ends"]:
            continue
        near = min(face["ends"], key=lambda p: math.hypot(p[0] - point[0], p[1] - point[1]))
        if abs(_dot(near, d) - value) > _FACE_TOLERANCE_FT:
            continue
        away = math.hypot(near[0] - point[0], near[1] - point[1])
        if best is None or away < best[0]:
            best = (away, face)
    return None if best is None else best[1]


def _edge_at(edges, d, point):
    """The upright edge at `point` along `d`, the one nearest to the point."""
    value = _dot(point, d)
    found = [edge for edge in edges if abs(_dot(edge["p"], d) - value) <= _FACE_TOLERANCE_FT]
    if not found:
        return None
    return min(found, key=lambda edge: math.hypot(edge["p"][0] - point[0], edge["p"][1] - point[1]))


def _attempts(faces, edges, d, ends):
    """What a size can be made of, best first: [(direction of the dimension, reference of one end, of the other)]."""
    found = [(_face_at(faces, d, point), _edge_at(edges, d, point)) for point in ends]
    attempts = []
    for first_kind, second_kind in ((0, 0), (0, 1), (1, 0), (1, 1)):          # 0: the face, 1: the edge
        first, second = found[0][first_kind], found[1][second_kind]
        if first is None or second is None:
            continue
        normals = [item["n"] for item in (first, second) if "n" in item]
        if len(normals) == 2 and abs(_cross(normals[0], normals[1])) > 1e-6:
            continue                                    # (two faces that are not parallel cannot be dimensioned)
        direction = d if not normals else (normals[0] if _dot(normals[0], d) >= 0 else (-normals[0][0], -normals[0][1]))
        attempts.append((direction, first["ref"], second["ref"]))
    return attempts


def _apartment_roofs(document, view):
    """The apartment footprints shown in the plan."""
    from Autodesk.Revit.DB import BuiltInCategory, FilteredElementCollector

    import floor_plan_creation

    roofs = []
    for roof in FilteredElementCollector(document, view.Id).OfCategory(BuiltInCategory.OST_Roofs).WhereElementIsNotElementType():
        try:
            name = floor_plan_creation._element_name(document.GetElement(roof.GetTypeId())).strip().lower()
        except Exception:
            continue
        if name in floor_plan_creation._APARTMENT_ROOF_TYPE_NAMES:
            roofs.append(roof)
    return roofs


_TEXT_MM = 5.0                               # the text size the sizes of the footprints are written in
_OWN_TYPE_NAME = u"Froglet_розміри плям_текст 5"


def _text_size_type(document):
    """The linear dimension type of the footprint sizes: Text Size 5 mm, values rounded to 10 mm.

    One of the project that has both is taken. Else a copy rounded to 10 mm is made of one with the 5 mm text (the type
    itself is left as it is: it serves the project's other dimensions); with no 5 mm text at all - a copy of the project's
    own type. Of several: the AVR_R&D_Основний family first, then by name. Must run inside an open Transaction. None when
    it cannot be had (the default type is used then)."""
    from Autodesk.Revit.DB import BuiltInParameter, DimensionStyleType, DimensionType, FilteredElementCollector

    import apartment_group_placement as agp
    import floor_dimensions

    found = []                                           # ((not of the family, name), rounded to 10, type)
    for candidate in FilteredElementCollector(document).OfClass(DimensionType):
        try:
            if candidate.StyleType != DimensionStyleType.Linear:
                continue
            size = candidate.get_Parameter(BuiltInParameter.TEXT_SIZE).AsDouble() * FT_TO_MM
            name = agp._element_name(candidate) or u""
        except Exception:
            continue
        if abs(size - _TEXT_MM) > 0.05:
            continue
        try:
            options = candidate.GetUnitsFormatOptions()
            rounded = not options.UseDefault and abs(options.Accuracy - 10.0) < 1e-6
        except Exception:
            rounded = False
        found.append(((not name.startswith(u"AVR_R&D_Основний"), name), rounded, candidate))
    ready = [item for item in found if item[1]]
    if ready:
        return min(ready, key=lambda item: item[0])[2]

    if found:
        key, _rounded, source = min(found, key=lambda item: item[0])
        name = u"{}_текст5_10мм".format(key[1])          # (ends like a rounded copy: never taken for the project's own)
    else:
        source, name = floor_dimensions._dimension_type(document), _OWN_TYPE_NAME
    if source is None:
        return None
    try:
        made = None
        for candidate in FilteredElementCollector(document).OfClass(DimensionType):
            if (agp._element_name(candidate) or u"") == name:
                made = candidate                 # (made before, changed by hand since)
                break
        if made is None:
            made = source.Duplicate(name)
            _log(u"створено тип розмірів «{}».".format(name))
        made.get_Parameter(BuiltInParameter.TEXT_SIZE).Set(_TEXT_MM / FT_TO_MM)
    except Exception:
        _log(u"тип розмірів з текстом 5 мм не створено: {}".format(traceback.format_exc()))
        return source if found else None
    try:
        floor_dimensions._round_values(made, source, 10)
    except Exception:
        _log(u"округлення до 10 мм не задано: {}".format(traceback.format_exc()))
    return made


def _element_id_int(element_id):
    try:
        return int(element_id.Value)
    except Exception:
        return int(element_id.IntegerValue)


def _footprints(document, view):
    """(roofs, outlines in the axes of the view, to_model) of the apartment footprints of the plan."""
    import apartment_groups

    picker = apartment_groups._picker()
    picker.doc = document

    # The axes of the view as the plan is turned: the sizes stand level and plumb on the screen.
    transform = view.CropBox.Transform
    right = (transform.BasisX.X, transform.BasisX.Y)
    up = (transform.BasisY.X, transform.BasisY.Y)

    def to_model(point):
        return (point[0] * right[0] + point[1] * up[0], point[0] * right[1] + point[1] * up[1])

    roofs, polygons = [], []
    for roof in _apartment_roofs(document, view):
        try:
            outline, _z = picker._bottom_footprint_face(roof)
            if not outline:
                outline, _z = picker._bottom_footprint(roof)
            if outline and len(outline) >= 3:
                roofs.append(roof)
                polygons.append([(_dot((point[0], point[1]), right), _dot((point[0], point[1]), up)) for point in outline])
        except Exception:
            _log(u"контур плями не прочитано: {}".format(traceback.format_exc()))
    return roofs, polygons, to_model


def _planned(view, polygons, obstacles=()):
    scale = float(view.Scale or 100)
    return plan(polygons, _OFFSET_PAPER_MM * scale / FT_TO_MM, _PROBE_PAPER_MM * scale / FT_TO_MM, obstacles)


def _make_sizes(document, view, sizes, roofs, to_model):
    """Make the dimensions of `sizes` (their "polygon" numbers `roofs`). Must run inside an open Transaction."""
    from Autodesk.Revit.DB import Line, ReferenceArray, XYZ

    result = {"made": 0, "failed": 0}
    z = view.GenLevel.Elevation if view.GenLevel is not None else 0.0
    dimension_type = _text_size_type(document)
    references = {}
    for size in sizes:
        number = size["polygon"]
        if number not in references:
            references[number] = _roof_references(roofs[number])
        faces, edges = references[number]
        d = to_model(size["d"])
        ends = [to_model(point) for point in size["ends"]]
        line = to_model(size["line"])
        dimension, reason = None, u"немає грані чи ребра на кінці розміру"
        for direction, first, second in _attempts(faces, edges, d, ends):
            try:
                array = ReferenceArray()
                array.Append(first)
                array.Append(second)
                points = []
                for end in ends:
                    along = _dot(end, direction) - _dot(line, direction)
                    points.append(XYZ(line[0] + direction[0] * along, line[1] + direction[1] * along, z))
                dimension = document.Create.NewDimension(view, Line.CreateBound(points[0], points[1]), array)
                break
            except Exception as error:
                reason = u"{}".format(error)
        if dimension is None:
            result["failed"] += 1
            _log(u"розмір {} мм плями Id {} не створено: {}".format(size["value"], roofs[number].Id, reason))
            continue
        result["made"] += 1
        if dimension_type is not None:
            try:
                if dimension.DimensionType.Id != dimension_type.Id:
                    dimension.DimensionType = dimension_type
            except Exception:
                _log(u"тип розміру не змінено: {}".format(traceback.format_exc()))
    return result


def create(document, view):
    """Dimension the apartment footprints of the plan. Runs in an API context, opens its own transaction. Returns
    {"made", "failed"}."""
    import duplicate_walls as dw

    roofs, polygons, to_model = _footprints(document, view)
    if not polygons:
        _log(u"на плані «{}» немає плям квартир.".format(view.Name))
        return {"made": 0, "failed": 0}
    sizes = _planned(view, polygons)

    transaction = dw._transaction(document, u"Froglet: розміри плям")
    try:
        result = _make_sizes(document, view, sizes, roofs, to_model)
        dw._commit(transaction)
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        _log(u"розміри плям не створено: {}".format(traceback.format_exc()))
        return {"made": 0, "failed": len(sizes)}
    _log(u"план «{}»: плям {}, розмірів створено {}, не вдалося {}.".format(
        view.Name, len(roofs), result["made"], result["failed"]))
    return result


# ---- the sizes follow the apartments: a footprint with an apartment on it shows none ------------------------------------

_SAME_SIZE_MM = 100.0                        # a dimension this close to a planned size (same roof, same way) is that size
_SAME_WAY = math.sin(math.radians(10.0))


def _is_own_type(dimension_type):
    """True for a type the footprint sizes are written in (so that a dimension somebody else put on a roof is let be)."""
    from Autodesk.Revit.DB import BuiltInParameter

    import apartment_group_placement as agp

    name = agp._element_name(dimension_type) or u""
    if name == _OWN_TYPE_NAME or name.endswith(u"_10мм"):
        return True
    try:
        size = dimension_type.get_Parameter(BuiltInParameter.TEXT_SIZE).AsDouble() * FT_TO_MM
        options = dimension_type.GetUnitsFormatOptions()
        return abs(size - _TEXT_MM) < 0.05 and not options.UseDefault and abs(options.Accuracy - 10.0) < 1e-6
    except Exception:
        return False


def footprint_dimensions_of(document, view):
    """[{"id", "roof": roof id (int), "d": direction or None, "mm": value or None}] - the footprint sizes standing in the
    plan: dimensions of a footprint type tied to nothing but apartment roofs."""
    from Autodesk.Revit.DB import Dimension, FilteredElementCollector

    roof_ids = set(_element_id_int(roof.Id) for roof in _apartment_roofs(document, view))
    found = []
    for dimension in FilteredElementCollector(document, view.Id).OfClass(Dimension):
        try:
            owners = set(_element_id_int(reference.ElementId) for reference in dimension.References)
            if len(owners) != 1 or not owners <= roof_ids or not _is_own_type(dimension.DimensionType):
                continue
        except Exception:
            continue
        direction = value = None
        try:
            vector = dimension.Curve.Direction
            direction = (vector.X, vector.Y)
        except Exception:
            pass
        try:
            value = None if dimension.Value is None else float(dimension.Value) * FT_TO_MM
        except Exception:
            pass
        found.append({"id": dimension.Id, "roof": owners.pop(), "d": direction, "mm": value})
    return found


def _same_size(dimension, roof_id, d, millimetres):
    if dimension["roof"] != roof_id:
        return False
    if dimension["mm"] is not None and abs(dimension["mm"] - millimetres) > _SAME_SIZE_MM:
        return False
    return dimension["d"] is None or abs(_cross(dimension["d"], d)) <= _SAME_WAY


def difference(existing, wanted):
    """(the dimensions of `existing` no wanted size stands for, the sizes of `wanted` [(roof id, d, mm, size)] that have no
    dimension) - one dimension per size."""
    left, missing = list(existing), []
    for roof_id, d, millimetres, size in wanted:
        match = next((item for item in left if _same_size(item, roof_id, d, millimetres)), None)
        if match is None:
            missing.append(size)
        else:
            left.remove(match)
    return left, missing


def sync(document, view, occupied, restore=True):
    """The footprint sizes after apartments were placed or deleted: the roofs `occupied` (ids) show none, the others show
    theirs (planned among themselves, so a length shared with an occupied footprint moves to a free one). What already
    stands and is still wanted is not touched. `restore` False: only take away the sizes of the occupied footprints.
    Runs in an API context, opens its own transaction only when something has to change. Returns {"removed", "made",
    "failed"}."""
    import duplicate_walls as dw

    result = {"removed": 0, "made": 0, "failed": 0}
    existing = footprint_dimensions_of(document, view)
    free_roofs, to_model, missing = [], None, []
    if not restore:
        stale = [item for item in existing if item["roof"] in occupied]
    else:
        roofs, polygons, to_model = _footprints(document, view)
        free = [number for number, roof in enumerate(roofs) if _element_id_int(roof.Id) not in occupied]
        free_roofs = [roofs[number] for number in free]
        obstacles = [polygons[number] for number in range(len(roofs)) if number not in free]
        sizes = _planned(view, [polygons[number] for number in free], obstacles)
        wanted = [(_element_id_int(free_roofs[size["polygon"]].Id), to_model(size["d"]), size["value"], size)
                  for size in sizes]
        stale, missing = difference(existing, wanted)
    if not stale and not missing:
        return result

    transaction = dw._transaction(document, u"Froglet: розміри плям")
    try:
        for item in stale:
            document.Delete(item["id"])
            result["removed"] += 1
        if missing:
            result.update(_make_sizes(document, view, missing, free_roofs, to_model))
        dw._commit(transaction)
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        _log(u"розміри плям не оновлено: {}".format(traceback.format_exc()))
        return {"removed": 0, "made": 0, "failed": len(missing)}
    _log(u"план «{}»: зайнятих плям {}; розмірів прибрано {}, повернуто {}, не вдалося {}.".format(
        view.Name, len(occupied), result["removed"], result["made"], result["failed"]))
    return result
