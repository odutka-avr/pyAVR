# -*- coding: utf-8 -*-
"""Room tags of the placed apartments: always inside their own rooms, without a leader line (on the middle of the room).

The tags come with the apartment as the file's attached "T" detail group (copied, not rebuilt); in some files they stand
away from their rooms, with the leader on. They are tidied in the apartment's file in memory before the paste
(tidy_source), the loose ones again right after a placement (tidy_placed), and all of them at the end of "Запустити" and
of the floor group. The framed apartment tag ("П_Без площ з коефіцієнтами") is left alone: it stands outside the
apartment with a leader on purpose (apartment_tags puts it in place).
Runs on IronPython 2.7 (pyRevit) and CPython 3 (the tests); only the functions below "Revit side" touch Revit.
"""


def polygon_area(points):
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


def room_centre(points, fallback=None):
    """The middle of a room outline: its centroid when that lies inside it, else the point of the outline's
    widest horizontal chord through the middle of its height, else `fallback` (the room's own point)."""
    if len(points) < 3 or abs(polygon_area(points)) < 1e-9:
        return fallback
    area = polygon_area(points)
    cx = cy = 0.0
    for index in range(len(points)):
        x1, y1 = points[index][0], points[index][1]
        x2, y2 = points[(index + 1) % len(points)][0], points[(index + 1) % len(points)][1]
        cross = x1 * y2 - x2 * y1
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    centroid = (cx / (6.0 * area), cy / (6.0 * area))
    if point_in_polygon(centroid, points):
        return centroid

    # (an L or U shape: the centroid falls outside) - the middle of the longest chord at mid height
    ys = [p[1] for p in points]
    y = (min(ys) + max(ys)) / 2.0
    crossings = []
    for index in range(len(points)):
        x1, y1 = points[index][0], points[index][1]
        x2, y2 = points[(index + 1) % len(points)][0], points[(index + 1) % len(points)][1]
        if (y1 > y) != (y2 > y):
            crossings.append(x1 + (x2 - x1) * (y - y1) / (y2 - y1))
    crossings.sort()
    best = None
    for start, end in zip(crossings[0::2], crossings[1::2]):
        if best is None or end - start > best[1] - best[0]:
            best = (start, end)
    if best is not None:
        return ((best[0] + best[1]) / 2.0, y)
    return fallback


# The families the room tags and the apartment tag of a placed apartment must come from. The apartment files bring their own
# tag families, and some of them were drawn with the project's older ones (...ОднеЗначення2, ...Квартира нова): a type of
# the same name, but another text colour (blue) and no frame on the apartment tag. Such tags are switched to these.
CANONICAL_TAG_FAMILIES = (u"AVR_Марка_Приміщення_ОднеЗначення1", u"AVR_Марка_Приміщення_Квартира2")


def pick_canonical_types(types, families=CANONICAL_TAG_FAMILIES):
    """{type name: type id} of the tag types that belong to the canonical `families`;
    `types` = [(type id, family name, type name)]. The first one of a name wins."""
    chosen = {}
    for type_id, family_name, type_name in types:
        if family_name in families and type_name not in chosen:
            chosen[type_name] = type_id
    return chosen


# ------------------------------------------------------------------ Revit side

def unify_families(document, room_ids, families=CANONICAL_TAG_FAMILIES):
    """Switch every room tag of the rooms `room_ids` whose type has a twin of the same name in a canonical family to
    that twin (nothing when the canonical families are not in the project). Returns how many tags were switched."""
    from Autodesk.Revit.DB import BuiltInCategory, FilteredElementCollector, Transaction
    from Autodesk.Revit.DB.Architecture import RoomTag
    import apartment_group_placement as agp

    collector = FilteredElementCollector(document).OfCategory(BuiltInCategory.OST_RoomTags)
    types = [(t.Id, getattr(t, "FamilyName", u""), agp._element_name(t)) for t in collector.WhereElementIsElementType()]
    canonical = pick_canonical_types(types, families)
    if not canonical:
        return 0

    wanted = set(room_ids)
    todo = []                                         # (the transaction is only opened when there is something to switch)
    for tag in list(FilteredElementCollector(document).OfCategory(BuiltInCategory.OST_RoomTags).WhereElementIsNotElementType()):
        try:
            if not isinstance(tag, RoomTag):
                continue
            room = tag.Room
            if room is None or room.Id.IntegerValue not in wanted:
                continue
            target = canonical.get(agp._element_name(document.GetElement(tag.GetTypeId())))
            if target is not None and tag.GetTypeId() != target:
                todo.append((tag, target))
        except Exception:
            continue
    if not todo:
        return 0

    own = not document.IsModifiable
    transaction = Transaction(document, u"Room tags: one family") if own else None
    if own:
        transaction.Start()
    switched = 0
    try:
        for tag, target in todo:
            try:
                tag.ChangeTypeId(target)
                switched += 1
            except Exception:
                continue
        if own:
            transaction.Commit()
    except Exception:
        if own and transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    return switched


def unify_placed(document):
    """unify_families for the rooms of every apartment Froglet has placed in the project (run after each placement, so the tags are
    right at once, whatever the apartment's file brought). Returns how many tags were switched."""
    room_ids = _placed_room_ids(document)
    return unify_families(document, room_ids) if room_ids else 0


def _placed_room_ids(document):
    import placed_apartments
    from Autodesk.Revit.DB import ElementId
    from Autodesk.Revit.DB.Architecture import Room

    room_ids = set()
    for entry in placed_apartments.live_entries(document):
        group = document.GetElement(ElementId(int(entry["groupId"])))
        if group is None:
            continue
        for member_id in group.GetMemberIds():
            if isinstance(document.GetElement(member_id), Room):
                room_ids.add(member_id.IntegerValue)
    return room_ids


def _outline(room):
    """The room's outer boundary as [(x, y)] feet, or None (an unenclosed room has none)."""
    from Autodesk.Revit.DB import SpatialElementBoundaryOptions
    loops = room.GetBoundarySegments(SpatialElementBoundaryOptions())
    best = None
    for loop in loops or []:
        points = []
        for segment in loop:
            point = segment.GetCurve().GetEndPoint(0)
            points.append((point.X, point.Y))
        if len(points) >= 3 and (best is None or abs(polygon_area(points)) > abs(polygon_area(best))):
            best = points
    return best


def _in_group(tag):
    try:
        return tag.GroupId.IntegerValue > 0
    except Exception:
        return False


def _put_without_leader(document, tag, target):
    """The tag on `target` with no leader. Revit refuses to take the leader off a tag standing outside its room: such a
    one is moved there first and loses the leader afterwards."""
    from Autodesk.Revit.DB import ElementTransformUtils, XYZ

    try:
        tag.HasLeader = False
        tag.TagHeadPosition = target
        return
    except Exception:
        pass
    try:
        tag.TagHeadPosition = target
    except Exception:
        head = tag.TagHeadPosition
        ElementTransformUtils.MoveElement(document, tag.Id, XYZ(target.X - head.X, target.Y - head.Y, 0.0))
    try:
        document.Regenerate()
        tag.HasLeader = False
        tag.TagHeadPosition = target
    except Exception:
        pass        # (an unenclosed room has no place for a tag without a leader: it stands where it should, the leader on)


def tidy_placed(document, keep_type_names):
    """tidy() for the loose room tags of every placed apartment (right after a placement). The tags still in an attached
    group are left: they came from the apartment's file already tidied (tidy_source)."""
    room_ids = _placed_room_ids(document)
    return tidy(document, room_ids, keep_type_names, loose_only=True) if room_ids else (0, 0)


def tidy_source(source, source_group, keep_type_names):
    """The room tags in an apartment's file as it is held in memory (closed without saving), tidied before the apartment
    is pasted - so they arrive inside their rooms, without leaders. Returns (changed, skipped)."""
    from Autodesk.Revit.DB.Architecture import Room

    try:
        from Autodesk.Revit.UI import UIDocument

        if UIDocument(source).GetOpenUIViews().Count:       # (the user has this file open: it is not to be touched)
            return 0, 0
    except Exception:
        pass
    room_ids = set(member_id.IntegerValue for member_id in source_group.GetMemberIds()
                   if isinstance(source.GetElement(member_id), Room))
    return tidy(source, room_ids, keep_type_names) if room_ids else (0, 0)


def tidy(document, room_ids, keep_type_names=(), loose_only=False):
    """Turn the leader off and put the head on the middle of the room for every room tag of the rooms
    `room_ids` (element ids), except tags of the types in `keep_type_names` (and, with `loose_only`, tags that are
    members of a group). Returns (tags changed, tags skipped because their room has no outline or the tag could not
    be changed)."""
    from Autodesk.Revit.DB import BuiltInCategory, FilteredElementCollector, Transaction, XYZ
    from Autodesk.Revit.DB.Architecture import RoomTag
    import apartment_group_placement as agp

    wanted = set(room_ids)
    changed = skipped = 0
    own = not document.IsModifiable
    transaction = Transaction(document, u"Room tags: no leader, in the middle") if own else None
    if own:
        transaction.Start()
        agp.apply_silent_failure_handling(transaction)      # ("a group has been changed outside group edit mode")
    try:
        for tag in FilteredElementCollector(document).OfCategory(BuiltInCategory.OST_RoomTags).WhereElementIsNotElementType():
            try:
                if not isinstance(tag, RoomTag):
                    continue
                room = tag.Room
                if room is None or room.Id.IntegerValue not in wanted:
                    continue
                if agp._element_name(document.GetElement(tag.GetTypeId())) in keep_type_names:
                    continue
                if loose_only and _in_group(tag):
                    continue
                point = room.Location.Point if room.Location is not None else None
                outline = _outline(room) or []
                head = tag.TagHeadPosition
                centre = room_centre(outline, (point.X, point.Y) if point is not None else None)
                try:
                    has_leader = bool(tag.HasLeader)
                except Exception:
                    has_leader = False
                if (centre is not None and not has_leader
                        and abs(head.X - centre[0]) < 0.2 and abs(head.Y - centre[1]) < 0.2):
                    continue        # no leader and already on the middle of its room
                if centre is None:
                    skipped += 1
                    if skipped <= 6:
                        agp._log(u"[NOTE] room tag Id {} of room Id {} «{}»: no outline and no point (area {:.2f}) - left as it is.".format(
                            tag.Id.IntegerValue, room.Id.IntegerValue, agp._element_name(room), room.Area))
                    continue
                target = XYZ(centre[0], centre[1], head.Z)
                try:                                      # (a pinned tag cannot be moved: unpinned first)
                    if tag.Pinned:
                        tag.Pinned = False
                except Exception:
                    pass
                _put_without_leader(document, tag, target)
                changed += 1
            except Exception as error:
                skipped += 1
                if skipped <= 6:
                    agp._log(u"[NOTE] room tag Id {} could not be tidied: {}".format(tag.Id.IntegerValue, error))
        if own:
            transaction.Commit()
    except Exception:
        if own and transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    return changed, skipped
