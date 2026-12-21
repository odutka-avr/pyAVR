# -*- coding: utf-8 -*-
"""Where the walls of a floor go, from the outlines of its footprints ("плями") and of the МЗК (corridors, lobbies).
Plain geometry in feet - no Revit - so it runs on IronPython 2.7 (pyRevit) and CPython 3 (the checks).

  * EXTERIOR runs: the sides of the apartment footprints that nothing touches - nothing (no footprint, no МЗК, no
    stair node) stands in front of them for REACH_FT (15 m). Collinear sides of neighbouring footprints are one run
    (one wall for a whole facade).
  * МЗК runs: the stretches of the МЗК outline that apartments stand against, merged along the line (one wall for a
    whole stretch of corridor wall).

A run is {"p0": (x, y), "p1": (x, y), "n": (nx, ny)}: the line of the side, its end points in the direction the
run was merged in, and the unit normal that points OUT of the footprint (exterior) / towards the apartments (МЗК).
"""

import math

REACH_FT = 15.0 / 0.3048           # "nothing stands in front of the side" - for 15 m
SAMPLE_STEP_FT = 1.5               # a side is looked at every 1.5 ft
MIN_RUN_FT = 1.0                   # a stretch shorter than this is not a wall
LINE_TOLERANCE_FT = 0.15           # sides on the same line: closer than this (45 mm)
GAP_FT = 0.5                       # sides on one line with a gap shorter than this are one run
PARALLEL_SIN = math.sin(math.radians(3.0))
CONTACT_GAP_FT = 1.5               # an МЗК side and a footprint side this close are "against each other"
CONTACT_MIN_FT = 0.5               # ... for at least this much alongside


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _norm(v):
    length = math.hypot(v[0], v[1])
    return (v[0] / length, v[1] / length) if length > 1e-12 else (0.0, 0.0)


def signed_area(points):
    total = 0.0
    for index in range(len(points)):
        x1, y1 = points[index][0], points[index][1]
        x2, y2 = points[(index + 1) % len(points)][0], points[(index + 1) % len(points)][1]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def point_in_polygon(point, points):
    x, y = point
    inside = False
    for index in range(len(points)):
        x1, y1 = points[index][0], points[index][1]
        x2, y2 = points[(index + 1) % len(points)][0], points[(index + 1) % len(points)][1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def segments_cross(a, b, c, d):
    """True when the segments a-b and c-d have a point in common."""
    d1, d2 = _cross(c, d, a), _cross(c, d, b)
    d3, d4 = _cross(a, b, c), _cross(a, b, d)
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return True

    def _on(p, q, r):          # r on segment p-q (collinear)
        return min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9 and min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9
    return (abs(d1) < 1e-9 and _on(c, d, a)) or (abs(d2) < 1e-9 and _on(c, d, b)) or \
           (abs(d3) < 1e-9 and _on(a, b, c)) or (abs(d4) < 1e-9 and _on(a, b, d))


def outward_normal(polygon, p0, p1):
    """The unit normal of the side p0 -> p1 of `polygon` that points out of it."""
    d = _norm(_sub(p1, p0))
    return (d[1], -d[0]) if signed_area(polygon) > 0 else (-d[1], d[0])


def _bbox(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def _free_in_front(sample, normal, obstacles, reach):
    """Nothing of `obstacles` ([(polygon, bbox)]) is on the ray from `sample` along `normal`, `reach` long."""
    start = (sample[0] + normal[0] * 0.05, sample[1] + normal[1] * 0.05)
    end = (sample[0] + normal[0] * reach, sample[1] + normal[1] * reach)
    low_x, high_x = min(start[0], end[0]), max(start[0], end[0])
    low_y, high_y = min(start[1], end[1]), max(start[1], end[1])
    for polygon, box in obstacles:
        if box[2] < low_x or box[0] > high_x or box[3] < low_y or box[1] > high_y:
            continue
        if point_in_polygon(start, polygon):
            return False
        for index in range(len(polygon)):
            if segments_cross(start, end, polygon[index], polygon[(index + 1) % len(polygon)]):
                return False
    return True


def free_stretches(polygon, others, reach=REACH_FT, step=SAMPLE_STEP_FT):
    """[(p0, p1, normal)] - the stretches of the sides of `polygon` with nothing of `others` (polygons) in front of
    them for `reach`. The polygon's own other parts do not count (a notch of its own is still an outside)."""
    obstacles = [(other, _bbox(other)) for other in others if len(other) >= 3]
    found = []
    count = len(polygon)
    for index in range(count):
        p0, p1 = polygon[index], polygon[(index + 1) % count]
        length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if length < MIN_RUN_FT:
            continue
        direction = _norm(_sub(p1, p0))
        normal = outward_normal(polygon, p0, p1)
        cells = max(1, int(math.ceil(length / step)))
        size = length / cells
        free_from = None
        for cell in range(cells + 1):
            if cell < cells:
                middle = (cell + 0.5) * size
                point = (p0[0] + direction[0] * middle, p0[1] + direction[1] * middle)
                free = _free_in_front(point, normal, obstacles, reach)
            else:
                free = False                   # (closes the last stretch)
            if free and free_from is None:
                free_from = cell
            elif not free and free_from is not None:
                a, b = free_from * size, cell * size
                if b - a >= MIN_RUN_FT:
                    found.append((
                        (p0[0] + direction[0] * a, p0[1] + direction[1] * a),
                        (p0[0] + direction[0] * b, p0[1] + direction[1] * b), normal))
                free_from = None
    return found


def merge_runs(stretches):
    """Collinear stretches (the same side of the line, the same line within LINE_TOLERANCE_FT, touching or less than
    GAP_FT apart) become one run each: [{"p0", "p1", "n"}], the line the length-weighted mean of the stretches' lines."""
    groups = []                      # each: {"d": direction, "n": normal, "items": [(a, b, offset, weight)]}
    for p0, p1, normal in stretches:
        direction = _norm(_sub(p1, p0))
        for group in groups:
            gd, gn = group["d"], group["n"]
            if abs(direction[0] * gd[1] - direction[1] * gd[0]) > PARALLEL_SIN:
                continue
            if normal[0] * gn[0] + normal[1] * gn[1] < 0.0:
                continue
            offset = p0[0] * gn[0] + p0[1] * gn[1]
            if abs(offset - group["offset"]) > LINE_TOLERANCE_FT:
                continue
            group["items"].append((p0, p1))
            break
        else:
            groups.append({"d": direction, "n": normal, "offset": p0[0] * normal[0] + p0[1] * normal[1],
                           "items": [(p0, p1)]})

    runs = []
    for group in groups:
        d, n = group["d"], group["n"]
        spans = []
        weighted, total = 0.0, 0.0
        for p0, p1 in group["items"]:
            a = p0[0] * d[0] + p0[1] * d[1]
            b = p1[0] * d[0] + p1[1] * d[1]
            low, high = min(a, b), max(a, b)
            spans.append((low, high))
            weighted += (p0[0] * n[0] + p0[1] * n[1]) * (high - low)
            total += high - low
        offset = weighted / total if total > 1e-9 else group["offset"]
        spans.sort()
        merged = []
        for low, high in spans:
            if merged and low <= merged[-1][1] + GAP_FT:
                merged[-1] = (merged[-1][0], max(merged[-1][1], high))
            else:
                merged.append((low, high))
        for low, high in merged:
            if high - low < MIN_RUN_FT:
                continue
            # (a point of the line: along `d` by `low`/`high`, across by `offset`)
            runs.append({
                "p0": (d[0] * low + n[0] * offset, d[1] * low + n[1] * offset),
                "p1": (d[0] * high + n[0] * offset, d[1] * high + n[1] * offset),
                "n": n,
            })
    return runs


def exterior_runs(footprints, other_polygons=(), reach=REACH_FT):
    """The exterior walls of the floor: `footprints` [polygon], `other_polygons` the МЗК / stair node outlines that also
    block the view. Returns [{"p0", "p1", "n"}] (n points out of the building)."""
    stretches = []
    for index, polygon in enumerate(footprints):
        others = [other for other_index, other in enumerate(footprints) if other_index != index] + list(other_polygons)
        stretches.extend(free_stretches(polygon, others, reach))
    return merge_runs(stretches)


BRIDGE_MAX_FT = 25.0 / 0.3048        # the insulation runs on over a gap of this much at most (a stair node in the facade)


def facade_runs(runs, bridges, obstacles, reach=REACH_FT, max_gap=BRIDGE_MAX_FT):
    """The runs of the INSULATION: `runs` (exterior_runs) on one line become one run when what lies between two of them is a
    stair node / МЗК (a polygon of `bridges` right behind the line there) and nothing stands in front of the line (the
    insulation goes on over the node, only the self-supporting wall stops at it). `obstacles`: every outline of the floor."""
    groups = []
    for run in runs:
        d = _norm(_sub(run["p1"], run["p0"]))
        n = run["n"]
        offset = run["p0"][0] * n[0] + run["p0"][1] * n[1]
        for group in groups:
            if abs(d[0] * group["d"][1] - d[1] * group["d"][0]) <= PARALLEL_SIN and \
                    n[0] * group["n"][0] + n[1] * group["n"][1] > 0.0 and abs(offset - group["offset"]) <= LINE_TOLERANCE_FT:
                group["items"].append(run)
                break
        else:
            groups.append({"d": d, "n": n, "offset": offset, "items": [run]})

    blocking = [(polygon, _bbox(polygon)) for polygon in obstacles if len(polygon) >= 3]
    result = []
    for group in groups:
        d, n, offset = group["d"], group["n"], group["offset"]
        spans = []
        for run in group["items"]:
            a = run["p0"][0] * d[0] + run["p0"][1] * d[1]
            b = run["p1"][0] * d[0] + run["p1"][1] * d[1]
            spans.append((min(a, b), max(a, b)))
        spans.sort()

        def _emit(low, high):
            result.append({"p0": (d[0] * low + n[0] * offset, d[1] * low + n[1] * offset),
                           "p1": (d[0] * high + n[0] * offset, d[1] * high + n[1] * offset), "n": n})

        def _bridged(low, high):
            middle = (low + high) / 2.0
            point = (d[0] * middle + n[0] * offset, d[1] * middle + n[1] * offset)
            behind = (point[0] - n[0], point[1] - n[1])
            return any(point_in_polygon(behind, polygon) for polygon in bridges) and \
                _free_in_front(point, n, blocking, reach)

        current_low, current_high = spans[0]
        for low, high in spans[1:]:
            gap = low - current_high
            if gap <= GAP_FT or (gap <= max_gap and _bridged(current_high, low)):
                current_high = max(current_high, high)
            else:
                _emit(current_low, current_high)
                current_low, current_high = low, high
        _emit(current_low, current_high)
    return result


def mzk_runs(mzk_polygons, footprints):
    """The walls of the МЗК against the apartments: the stretches of the МЗК outline that a footprint side lies along
    (within CONTACT_GAP_FT, parallel, at least CONTACT_MIN_FT alongside), on the apartments' side of the outline.
    Returns [{"p0", "p1", "n"}], n pointing from the МЗК to the apartments."""
    stretches = []
    for polygon in mzk_polygons:
        count = len(polygon)
        for index in range(count):
            p0, p1 = polygon[index], polygon[(index + 1) % count]
            length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            if length < MIN_RUN_FT:
                continue
            direction = _norm(_sub(p1, p0))
            normal = outward_normal(polygon, p0, p1)
            spans = []
            for footprint in footprints:
                for j in range(len(footprint)):
                    q0, q1 = footprint[j], footprint[(j + 1) % len(footprint)]
                    qd = _norm(_sub(q1, q0))
                    if abs(direction[0] * qd[1] - direction[1] * qd[0]) > PARALLEL_SIN:
                        continue
                    mid = ((q0[0] + q1[0]) / 2.0, (q0[1] + q1[1]) / 2.0)
                    across = (mid[0] - p0[0]) * normal[0] + (mid[1] - p0[1]) * normal[1]
                    if across < -0.3 or across > CONTACT_GAP_FT:
                        continue
                    a = max(0.0, min((q0[0] - p0[0]) * direction[0] + (q0[1] - p0[1]) * direction[1],
                                     (q1[0] - p0[0]) * direction[0] + (q1[1] - p0[1]) * direction[1]))
                    b = min(length, max((q0[0] - p0[0]) * direction[0] + (q0[1] - p0[1]) * direction[1],
                                        (q1[0] - p0[0]) * direction[0] + (q1[1] - p0[1]) * direction[1]))
                    if b - a >= CONTACT_MIN_FT:
                        spans.append((a, b))
            spans.sort()
            merged = []
            for low, high in spans:
                if merged and low <= merged[-1][1] + GAP_FT:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], high))
                else:
                    merged.append((low, high))
            for low, high in merged:
                if high - low >= MIN_RUN_FT:
                    stretches.append((
                        (p0[0] + direction[0] * low, p0[1] + direction[1] * low),
                        (p0[0] + direction[0] * high, p0[1] + direction[1] * high), normal))
    return merge_runs(stretches)


def wall_rect(p0, p1, thickness_ft):
    """The plan rectangle of a straight wall: its centre line p0 -> p1 and its thickness, as (origin, unit u along the
    wall, unit v across, length, half thickness) - the origin is p0 and the rectangle is u in [0, length], v in +-half."""
    length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    u = _norm(_sub(p1, p0))
    return (p0, u, (-u[1], u[0]), length, thickness_ft / 2.0)


def clip_to_rect(a, b, rect, tol=0.05):
    """The part of the segment a -> b inside `rect` (wall_rect, grown by `tol`): (from, to) in feet from `a`, or None."""
    origin, u, v, length, half = rect
    length_ab = math.hypot(b[0] - a[0], b[1] - a[1])
    if length_ab < 1e-9:
        return None

    def _local(point):
        dx, dy = point[0] - origin[0], point[1] - origin[1]
        return (dx * u[0] + dy * u[1], dx * v[0] + dy * v[1])

    (au, av), (bu, bv) = _local(a), _local(b)
    low, high = 0.0, 1.0
    for start, delta, lo, hi in ((au, bu - au, -tol, length + tol), (av, bv - av, -(half + tol), half + tol)):
        if abs(delta) < 1e-12:
            if start < lo or start > hi:
                return None
            continue
        s0, s1 = (lo - start) / delta, (hi - start) / delta
        if s0 > s1:
            s0, s1 = s1, s0
        low, high = max(low, s0), min(high, s1)
        if low > high:
            return None
    return (low * length_ab, high * length_ab)


def rect_contains(rect, point, tol=0.1):
    """`point` lies in `rect` (wall_rect), grown by `tol` feet."""
    origin, u, v, length, half = rect
    dx, dy = point[0] - origin[0], point[1] - origin[1]
    along, across = dx * u[0] + dy * u[1], dx * v[0] + dy * v[1]
    return -tol <= along <= length + tol and abs(across) <= half + tol


def trim_pieces(p0, p1, rects, min_piece=0.5, tol=0.05):
    """The pieces of the wall p0 -> p1 that lie OUTSIDE every rectangle of `rects`: [(from, to)] feet from p0, pieces
    shorter than `min_piece` left out."""
    length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    inside = []
    for rect in rects:
        span = clip_to_rect(p0, p1, rect, tol)
        if span is not None and span[1] - span[0] > 1e-6:
            inside.append(span)
    inside.sort()
    merged = []
    for low, high in inside:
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
    return [(a, b) for a, b in pieces if b - a >= min_piece]


def extend_to_rects(p0, p1, rects, max_extension=10.0, tol=0.05):
    """The wall p0 -> p1 with each end moved on, along the wall, up to the first rectangle of `rects` it meets within
    `max_extension` feet (an end already touching one stays). Returns (p0, p1)."""
    d = _norm(_sub(p1, p0))

    def _reach(end, direction):
        far = (end[0] + direction[0] * max_extension, end[1] + direction[1] * max_extension)
        best = None
        for rect in rects:
            span = clip_to_rect(end, far, rect, tol)
            if span is not None and (best is None or span[0] < best):
                best = span[0]
        return best

    start_gap = _reach(p0, (-d[0], -d[1]))
    end_gap = _reach(p1, d)
    new0 = p0 if not start_gap else (p0[0] - d[0] * start_gap, p0[1] - d[1] * start_gap)
    new1 = p1 if not end_gap else (p1[0] + d[0] * end_gap, p1[1] + d[1] * end_gap)
    return new0, new1


def retract_from_rects(p0, p1, rects, tol=0.02, min_length=0.3):
    """The wall p0 -> p1 with each end that lies INSIDE one of `rects` (wall_rect) pulled back to the rectangle's face: a wall
    goes up to a wall it meets, not into it. Rectangles the wall runs parallel to (within 5 degrees) are left alone. Returns
    (p0, p1)."""
    length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    if length < 1e-9:
        return p0, p1
    d = _norm(_sub(p1, p0))
    low, high = 0.0, length
    for rect in rects:
        u = rect[1]
        if abs(d[0] * u[1] - d[1] * u[0]) <= math.sin(math.radians(5.0)):
            continue
        span = clip_to_rect(p0, p1, rect, -tol)
        if span is None or span[1] - span[0] < 1e-6:
            continue
        if span[0] <= 1e-6:
            low = max(low, span[1])
        elif span[1] >= length - 1e-6:
            high = min(high, span[0])
    if high - low < min_length or (low <= 1e-9 and high >= length - 1e-9):
        return p0, p1
    return ((p0[0] + d[0] * low, p0[1] + d[1] * low), (p0[0] + d[0] * high, p0[1] + d[1] * high))


def touching_parallel(rect, p0, p1, old_half_width, gap=0.1):
    """The wall p0 -> p1 (half thickness `old_half_width`) is parallel to the wall `rect` (within 5 degrees) and touches it:
    side by side (their faces closer than `gap` feet or overlapping) and alongside or end to end (closer than `gap`)."""
    origin, u, v, length, half = rect
    d = _norm(_sub(p1, p0))
    if abs(d[0] * u[1] - d[1] * u[0]) > math.sin(math.radians(5.0)):
        return False
    mid = ((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0)
    across = (mid[0] - origin[0]) * v[0] + (mid[1] - origin[1]) * v[1]
    if abs(across) > half + old_half_width + gap:
        return False
    s0 = (p0[0] - origin[0]) * u[0] + (p0[1] - origin[1]) * u[1]
    s1 = (p1[0] - origin[0]) * u[0] + (p1[1] - origin[1]) * u[1]
    return min(max(s0, s1), length) - max(min(s0, s1), 0.0) >= -gap


def merge_collinear(walls, line_tolerance=0.1, gap=1.0):
    """Straight walls ({"p0", "p1", ...}) that lie on one line (within `line_tolerance` feet) and touch, overlap or are less
    than `gap` apart become one run each: [{"p0", "p1", "members": [the walls]}]."""
    groups = []
    for wall in walls:
        d = _norm(_sub(wall["p1"], wall["p0"]))
        if d == (0.0, 0.0):
            continue
        n = (-d[1], d[0])
        offset = wall["p0"][0] * n[0] + wall["p0"][1] * n[1]
        for group in groups:
            if abs(d[0] * group["d"][1] - d[1] * group["d"][0]) <= PARALLEL_SIN:
                across = wall["p0"][0] * group["n"][0] + wall["p0"][1] * group["n"][1]
                if abs(across - group["offset"]) <= line_tolerance:
                    group["items"].append(wall)
                    break
        else:
            groups.append({"d": d, "n": n, "offset": offset, "items": [wall]})

    runs = []
    for group in groups:
        d, n, offset = group["d"], group["n"], group["offset"]
        spans = []
        for wall in group["items"]:
            a = wall["p0"][0] * d[0] + wall["p0"][1] * d[1]
            b = wall["p1"][0] * d[0] + wall["p1"][1] * d[1]
            spans.append((min(a, b), max(a, b), wall))
        spans.sort(key=lambda item: item[0])
        current = None
        for low, high, wall in spans:
            if current is not None and low <= current["high"] + gap:
                current["high"] = max(current["high"], high)
                current["members"].append(wall)
            else:
                if current is not None:
                    runs.append(current)
                current = {"low": low, "high": high, "members": [wall]}
        if current is not None:
            runs.append(current)
        for run in runs:
            if "p0" not in run:
                run["p0"] = (d[0] * run["low"] + n[0] * offset, d[1] * run["low"] + n[1] * offset)
                run["p1"] = (d[0] * run["high"] + n[0] * offset, d[1] * run["high"] + n[1] * offset)
    return runs


BETWEEN_GAP_FT = 1.0               # two footprint sides this close, facing each other, are "the line between two apartments"


def between_runs(footprints):
    """The walls between neighbouring apartments: where a side of one footprint lies along a side of another (facing each
    other, parallel, at most BETWEEN_GAP_FT apart, at least CONTACT_MIN_FT alongside) - on the line in the middle between the
    two sides. Collinear stretches are one run. Returns [{"p0", "p1", "n"}] (n is just the run's normal)."""
    stretches = []
    boxes = [_bbox(polygon) for polygon in footprints]
    for i in range(len(footprints)):
        for j in range(i + 1, len(footprints)):
            a_box, b_box = boxes[i], boxes[j]
            if a_box[2] + BETWEEN_GAP_FT < b_box[0] or b_box[2] + BETWEEN_GAP_FT < a_box[0] or \
                    a_box[3] + BETWEEN_GAP_FT < b_box[1] or b_box[3] + BETWEEN_GAP_FT < a_box[1]:
                continue
            first, second = footprints[i], footprints[j]
            for index in range(len(first)):
                p0, p1 = first[index], first[(index + 1) % len(first)]
                length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                if length < CONTACT_MIN_FT:
                    continue
                d = _norm(_sub(p1, p0))
                n = outward_normal(first, p0, p1)
                for k in range(len(second)):
                    q0, q1 = second[k], second[(k + 1) % len(second)]
                    qd = _norm(_sub(q1, q0))
                    if abs(d[0] * qd[1] - d[1] * qd[0]) > PARALLEL_SIN:
                        continue
                    qn = outward_normal(second, q0, q1)
                    if n[0] * qn[0] + n[1] * qn[1] > -0.9:
                        continue                          # (not facing each other)
                    across = (q0[0] - p0[0]) * n[0] + (q0[1] - p0[1]) * n[1]
                    if across < -0.3 or across > BETWEEN_GAP_FT:
                        continue
                    s0 = (q0[0] - p0[0]) * d[0] + (q0[1] - p0[1]) * d[1]
                    s1 = (q1[0] - p0[0]) * d[0] + (q1[1] - p0[1]) * d[1]
                    low, high = max(0.0, min(s0, s1)), min(length, max(s0, s1))
                    if high - low < CONTACT_MIN_FT:
                        continue
                    # (on the line half way between the two sides; the direction the same for every stretch)
                    a = (p0[0] + d[0] * low + n[0] * across / 2.0, p0[1] + d[1] * low + n[1] * across / 2.0)
                    b = (p0[0] + d[0] * high + n[0] * across / 2.0, p0[1] + d[1] * high + n[1] * across / 2.0)
                    if d[0] < -1e-9 or (abs(d[0]) <= 1e-9 and d[1] < 0.0):
                        a, b, d_c = b, a, (-d[0], -d[1])
                    else:
                        d_c = d
                    stretches.append((a, b, (-d_c[1], d_c[0])))
    return merge_runs(stretches)


def near_polygon(point, polygons, distance):
    """True when `point` is within `distance` feet of the outline of one of `polygons`."""
    for polygon in polygons:
        for index in range(len(polygon)):
            a, b = polygon[index], polygon[(index + 1) % len(polygon)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            length2 = dx * dx + dy * dy
            t = 0.0 if length2 < 1e-12 else max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length2))
            if math.hypot(point[0] - (a[0] + t * dx), point[1] - (a[1] + t * dy)) <= distance:
                return True
    return False


def parallel_overlap(rect, p0, p1, old_half_width, min_overlap=0.05):
    """The wall p0 -> p1 (half thickness `old_half_width`) is parallel to the wall `rect` (wall_rect) - within 5 degrees -
    and overlaps it, however little, both across (the thicknesses) and along."""
    origin, u, v, length, half = rect
    d = _norm(_sub(p1, p0))
    if abs(d[0] * u[1] - d[1] * u[0]) > math.sin(math.radians(5.0)):
        return False
    mid = ((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0)
    across = (mid[0] - origin[0]) * v[0] + (mid[1] - origin[1]) * v[1]
    if abs(across) >= half + old_half_width - 0.01:
        return False
    s0 = (p0[0] - origin[0]) * u[0] + (p0[1] - origin[1]) * u[1]
    s1 = (p1[0] - origin[0]) * u[0] + (p1[1] - origin[1]) * u[1]
    return min(max(s0, s1), length) - max(min(s0, s1), 0.0) > min_overlap


def centre_line(run, thickness_ft, towards_normal=True):
    """The run's line moved along its normal by half of `thickness_ft` (towards the normal, or against it): the centre
    line of a wall of that thickness whose face is on the run's line."""
    shift = thickness_ft / 2.0 * (1.0 if towards_normal else -1.0)
    n = run["n"]
    return ((run["p0"][0] + n[0] * shift, run["p0"][1] + n[1] * shift),
            (run["p1"][0] + n[0] * shift, run["p1"][1] + n[1] * shift))


def covered_span(run, wall_p0, wall_p1, wall_half_width, band_low, band_high, slack=0.15, overhang=0.0):
    """The part of the old wall (centre line wall_p0 -> wall_p1, half thickness `wall_half_width`) that lies in the band of
    the run - the band is [band_low, band_high] feet across the run's line along its normal (0 = the line) - as
    (from, to) in feet from the wall's start; None when the wall is not parallel to the run, does not lie in the band
    or does not run alongside the run."""
    d = _norm(_sub(run["p1"], run["p0"]))
    n = run["n"]
    wd = _norm(_sub(wall_p1, wall_p0))
    if abs(wd[0] * d[1] - wd[1] * d[0]) > math.sin(math.radians(5.0)):
        return None
    mid = ((wall_p0[0] + wall_p1[0]) / 2.0, (wall_p0[1] + wall_p1[1]) / 2.0)
    across = (mid[0] - run["p0"][0]) * n[0] + (mid[1] - run["p0"][1]) * n[1]
    if across - wall_half_width < band_low - slack or across + wall_half_width > band_high + slack:
        return None
    length = math.hypot(wall_p1[0] - wall_p0[0], wall_p1[1] - wall_p0[1])
    sign = 1.0 if wd[0] * d[0] + wd[1] * d[1] >= 0 else -1.0
    run_length = math.hypot(run["p1"][0] - run["p0"][0], run["p1"][1] - run["p0"][1])
    s0 = (wall_p0[0] - run["p0"][0]) * d[0] + (wall_p0[1] - run["p0"][1]) * d[1]      # the wall's start along the run
    low, high = (s0, s0 + sign * length) if sign > 0 else (s0 - length, s0)
    low, high = max(low, -overhang), min(high, run_length + overhang)      # (a stub past the run's end - a corner - counts)
    if high - low < 0.3:
        return None
    # back to feet from the wall's start
    if sign > 0:
        return (low - s0, high - s0)
    return (s0 - high, s0 - low)
