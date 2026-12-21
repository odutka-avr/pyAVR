# -*- coding: utf-8 -*-
"""The scheme of the active floor: every apartment footprint of the plan as a polygon, labelled with the type (1к / 2к / 3к)
and the area (a whole number of m2). No sizes are written on it.

Pure geometry (no Revit, no WPF): `build()` turns the footprints into canvas coordinates and texts, the window draws them
(apartment_bank_window._draw_scheme); `Stroke` is the choosing of several footprints by drawing a rectangle over them
with the left button held. A footprint is a dict of apartment_groups.collect_footprints: id, type, area (m2), footprint (the outline,
feet). The МЗК roofs and the stair/lift node roofs of the floor are drawn as lines around.
"""
import math

_CLICK = 4.0                  # the mouse moved less than this from where it was pressed (canvas units): a click, not a rectangle


def type_label(type_name):
    """'2k boundary - 400mm' -> u'2к'."""
    text = u"{}".format(type_name or u"").strip()
    return text[:1] + u"к" if text[:1].isdigit() else u"—"


def round_area(area):
    """The area in m2 as a whole number: u'58'."""
    if area is None:
        return u"—"
    return u"{}".format(int(math.floor(area + 0.5)))


def point_in_polygon(point, polygon):
    x, y = point
    inside = False
    count = len(polygon)
    for index in range(count):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % count]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / float(y2 - y1) + x1:
            inside = not inside
    return inside


def _centroid(polygon):
    area = cx = cy = 0.0
    count = len(polygon)
    for index in range(count):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % count]
        cross = x1 * y2 - x2 * y1
        area += cross
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    if abs(area) < 1e-9:
        return (sum(p[0] for p in polygon) / len(polygon), sum(p[1] for p in polygon) / len(polygon))
    return (cx / (3.0 * area), cy / (3.0 * area))


def _widest_inside(polygon, y):
    """The midpoint of the longest stretch of the horizontal line `y` that lies inside the polygon, or None."""
    crossings = []
    count = len(polygon)
    for index in range(count):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % count]
        if (y1 > y) != (y2 > y):
            crossings.append((x2 - x1) * (y - y1) / float(y2 - y1) + x1)
    crossings.sort()
    best = None
    for index in range(0, len(crossings) - 1, 2):
        width = crossings[index + 1] - crossings[index]
        if best is None or width > best[0]:
            best = (width, (crossings[index] + crossings[index + 1]) / 2.0)
    return None if best is None else (best[1], y)


def label_point(polygon):
    """Where the text of an apartment goes: its centre of area, or - when that falls outside a bent outline - the middle of
    the widest stretch of the outline at that height (or a little above / below)."""
    centre = _centroid(polygon)
    if point_in_polygon(centre, polygon):
        return centre
    ys = [p[1] for p in polygon]
    height = max(ys) - min(ys)
    for step in (0.0, 0.1, -0.1, 0.2, -0.2, 0.3, -0.3):
        found = _widest_inside(polygon, centre[1] + step * height)
        if found is not None:
            return found
    return centre


def footprint_at(shapes, point):
    """The id of the shape (of `build`) under the canvas point, or None."""
    for shape in shapes:
        if point_in_polygon(point, shape["points"]):
            return shape["id"]
    return None


def _crosses(a, b, c, d):
    """The segments a-b and c-d cross one another."""
    def turn(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return turn(a, b, c) * turn(a, b, d) < 0 and turn(c, d, a) * turn(c, d, b) < 0


def rectangle_touches(polygon, first, second):
    """The rectangle with the opposite corners `first` and `second` takes in some of the polygon."""
    x0, x1 = sorted((first[0], second[0]))
    y0, y1 = sorted((first[1], second[1]))
    if any(x0 < x < x1 and y0 < y < y1 for x, y in polygon):
        return True
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if any(point_in_polygon(corner, polygon) for corner in corners):
        return True
    return any(_crosses(corners[i], corners[(i + 1) % 4], polygon[j], polygon[(j + 1) % len(polygon)])
               for i in range(4) for j in range(len(polygon)))


def _distance(point, polygon):
    """From the point to the outline."""
    best = None
    for index in range(len(polygon)):
        (x1, y1), (x2, y2) = polygon[index], polygon[(index + 1) % len(polygon)]
        dx, dy = x2 - x1, y2 - y1
        length = dx * dx + dy * dy
        share = 0.0 if not length else max(0.0, min(1.0, ((point[0] - x1) * dx + (point[1] - y1) * dy) / float(length)))
        away = math.hypot(point[0] - x1 - share * dx, point[1] - y1 - share * dy)
        best = away if best is None else min(best, away)
    return best


class Stroke(object):
    """One press - move - release of the left button over the scheme (inside the plan or in the blank margin around it).
    Moved away from where it was pressed, it draws a rectangle from that point to the mouse; the footprints the rectangle
    takes in are chosen. Otherwise it is a click.

    `kinds`: {footprint id: what it can be chosen with} - ("free", number of its group) or ("assigned", None); an id that
    is missing cannot be chosen. The footprint the rectangle reached first sets the kind, and only footprints of that kind
    are taken: free ones of ONE group, or ones that have their layout confirmed (whatever their groups).
    `chosen`: what was chosen before the stroke; it stays (and the new ones join it) when it is of the same kind."""

    def __init__(self, shapes, kinds, chosen, point):
        self.shapes, self.kinds, self.chosen = shapes, kinds, list(chosen or ())
        self.start = self.last = point
        self.start_id = footprint_at(shapes, point)
        self.dragged = False
        self.kind = None
        self.touched = []
        self._reached = []          # the footprints in the rectangle, in the order it reached them

    def move(self, point):
        """The mouse went to `point`; True when what the rectangle takes has changed."""
        self.last = point
        if not self.dragged and math.hypot(point[0] - self.start[0], point[1] - self.start[1]) < _CLICK:
            return False
        self.dragged = True
        inside = dict((shape["id"], shape["points"]) for shape in self.shapes
                      if shape["id"] in self.kinds and rectangle_touches(shape["points"], self.start, point))
        new = sorted((i for i in inside if i not in self._reached),
                     key=lambda i: (i != self.start_id, _distance(self.start, inside[i])))
        self._reached = [i for i in self._reached if i in inside] + new
        self.kind = self.kinds[self._reached[0]] if self._reached else None
        touched = [i for i in self._reached if self.kinds[i] == self.kind]
        changed, self.touched = touched != self.touched, touched
        return changed

    def result(self):
        """The footprints chosen by the stroke (what was chosen before when the rectangle takes none)."""
        if not self.touched:
            return list(self.chosen)
        base = self.chosen if self.chosen and all(self.kinds.get(i) == self.kind for i in self.chosen) else []
        return base + [i for i in self.touched if i not in base]


def build(items, occupied_ids=(), assigned_ids=(), mzk_polygons=(), core_polygons=(), group_of=None, max_width=260.0,
          max_height=400.0, margin=48.0, rotation=0.0):
    """The scheme of `items` (footprint dicts) on a canvas, or None when there is nothing to draw.

    {"width", "height", "margin", "shapes": [{"id", "points": [(x, y)], "label": (x, y), "title": u"2к", "area": u"58 м²",
                                     "state": "free" | "occupied" | "assigned", "group": number of its group of apartments or None}],
     "mzk": [[(x, y)]], "cores": [[(x, y)]]}
    `occupied_ids`: footprints with an apartment placed; `assigned_ids`: footprints confirmed in the floor layout;
    `mzk_polygons` / `core_polygons`: the outlines (feet) of the МЗК roofs and of the stair/lift nodes (lines around);
    `group_of`: {footprint id: group number} (the window colours the footprints by it).
    The canvas is Y-down (Revit's Y goes up), the plan keeps its shape; the blank margin around it is where a choosing
    stroke can start.
    `rotation`: radians, counter-clockwise on the screen - how much the plan view of Revit is turned (the project's Angle to True
    North in a True North view): the scheme is turned the same way, so that it shows the floor as the view does."""
    sources = [item for item in items if item.get("footprint") and len(item["footprint"]) >= 3]
    if not sources:
        return None

    cos_r, sin_r = math.cos(rotation or 0.0), math.sin(rotation or 0.0)

    def turn(points):
        if not rotation:
            return [tuple(point) for point in points]
        return [(x * cos_r - y * sin_r, x * sin_r + y * cos_r) for x, y in points]

    footprints = [turn(item["footprint"]) for item in sources]
    mzk_polygons = [turn(polygon) for polygon in (mzk_polygons or ()) if polygon and len(polygon) >= 3]
    core_polygons = [turn(polygon) for polygon in (core_polygons or ()) if polygon and len(polygon) >= 3]
    others = [list(polygon) for polygon in list(mzk_polygons) + list(core_polygons)]
    xs = [point[0] for polygon in footprints for point in polygon] + [point[0] for polygon in others for point in polygon]
    ys = [point[1] for polygon in footprints for point in polygon] + [point[1] for polygon in others for point in polygon]
    x_min, x_max, y_min, y_max = min(xs), max(xs), min(ys), max(ys)
    span_x, span_y = max(x_max - x_min, 1e-6), max(y_max - y_min, 1e-6)
    scale = min(max_width / span_x, max_height / span_y)
    width, height = span_x * scale + 2 * margin, span_y * scale + 2 * margin

    def to_canvas(points):
        return [((x - x_min) * scale + margin, (y_max - y) * scale + margin) for x, y in points]

    occupied, assigned = set(occupied_ids or ()), set(assigned_ids or ())
    shapes = []
    for item, points in zip(sources, footprints):
        identifier = item["id"]
        polygon = to_canvas(points)
        state = "assigned" if identifier in assigned else "occupied" if identifier in occupied else "free"
        shapes.append({
            "id": identifier,
            "points": polygon,
            "label": label_point(polygon),
            "title": type_label(item.get("type")),
            "area": u"{} м²".format(round_area(item.get("area"))),
            "state": state,
            "group": (group_of or {}).get(identifier),
        })
    return {
        "width": width, "height": height, "margin": margin, "shapes": shapes,
        "mzk": [to_canvas(polygon) for polygon in mzk_polygons],
        "cores": [to_canvas(polygon) for polygon in core_polygons],
    }
