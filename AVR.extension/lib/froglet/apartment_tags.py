# -*- coding: utf-8 -*-
"""The main tag of each apartment ("2к 72 m²", type «П_Без площ з коефіцієнтами»).

The tags that come with the apartment files stand where the file had them: after the walls moved, the end of the leader is
often outside the tag's room and the tag shows "?". So the tags are made again, one per apartment:
  - in an enclosed room of the apartment, the end of the leader inside that room;
  - the heads of one side of the building on one straight line (left, right, bottom or top - as the plan is SEEN);
  - the leader only horizontal and vertical (a right angle where it has to turn);
  - the text of the tag's family 4.5 mm.

The functions up to "Revit side" know nothing about Revit; they work in the view's own coordinates (u to the right, v up).
"""

import traceback

from room_tag_tidy import point_in_polygon, room_centre

TEXT_SIZE_MM = 4.5
_FT_PER_MM = 1.0 / 304.8
# Distances on the printed sheet, mm (times the view's scale gives the model's).
_OFFSET_MM = 28.0            # head's centre beyond the outermost room
_COLUMN_STEP_MM = 12.0       # between heads one above the other (left / right)
_ROW_STEP_MM = 40.0          # between heads side by side (bottom / top)
_NEAR_SIDE_FT = 8.0          # rooms this close to the apartment's own outermost one may carry the leader
_STRAIGHT_FT = 0.05

SIDES = (u"left", u"right", u"bottom")


def _bounds(points):
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return (min(us), min(vs), max(us), max(vs))


def _beyond(point, box):
    """{side: how far `point` lies outside `box` on that side} (negative inside)."""
    return {u"left": box[0] - point[0], u"right": point[0] - box[2],
            u"bottom": box[1] - point[1], u"top": point[1] - box[3]}


def choose_side(apartment_box, envelope, head=None):
    """The side of the building the apartment's tag goes to - left or right (the columns) or bottom, never top: the one its
    tag already stands out of, else the side the apartment itself is closest to."""
    if head is not None:
        beyond = _beyond(head, envelope)
        side = max(SIDES, key=lambda s: beyond[s])
        if beyond[side] > 0.0:
            return side
    distance = {u"left": apartment_box[0] - envelope[0], u"right": envelope[2] - apartment_box[2],
                u"bottom": apartment_box[1] - envelope[1]}
    return min(SIDES, key=lambda s: distance[s])


def elbow_for(side, head, end):
    """The elbow of a leader of horizontal and vertical stretches only: out of the tag straight towards the building, then
    along to the end."""
    across = 0 if side in (u"left", u"right") else 1
    along = 1 - across
    if abs(end[along] - head[along]) <= _STRAIGHT_FT:
        return ((head[0] + end[0]) / 2.0, (head[1] + end[1]) / 2.0)
    elbow = [0.0, 0.0]
    elbow[across], elbow[along] = end[across], head[along]
    return tuple(elbow)


def pick_room(rooms, side):
    """The room of one apartment the leader goes to: among the ones next to `side`, those with the apartment's values,
    the largest of them. `rooms`: [{"id", "outline": [(u, v)], "centre": (u, v), "area", "valued": bool}]."""
    def _depth(room):
        box = _bounds(room["outline"])
        return {u"left": box[0], u"right": -box[2], u"bottom": box[1], u"top": -box[3]}[side]

    valued = [r for r in rooms if r.get("valued")] or rooms
    nearest = min(_depth(r) for r in valued)
    return max([r for r in valued if _depth(r) - nearest <= _NEAR_SIDE_FT], key=lambda r: r["area"])


def spread(wanted, step):
    """`wanted` positions along one line moved apart so that neighbours are at least `step` from each other, each group
    that had to move centred on where its members wanted to be. Returns the positions in the order given."""
    order = sorted(range(len(wanted)), key=lambda i: wanted[i])
    blocks = []                                      # [[indexes], first position]
    for index in order:
        blocks.append([[index], wanted[index]])
        while len(blocks) > 1 and blocks[-2][1] + step * len(blocks[-2][0]) > blocks[-1][1]:
            members = blocks[-2][0] + blocks[-1][0]
            start = sum(wanted[m] - step * n for n, m in enumerate(members)) / float(len(members))
            blocks[-2:] = [[members, start]]
    result = [0.0] * len(wanted)
    for members, start in blocks:
        for n, member in enumerate(members):
            result[member] = start + step * n
    return result


def layout(apartments, offset, column_step, row_step):
    """Where every apartment's tag goes. `apartments`: [{"key", "rooms": [as pick_room], "head": (u, v) or None}].
    Returns {key: {"side", "room", "head": (u, v), "elbow": (u, v), "end": (u, v)}}."""
    every = [point for a in apartments for r in a["rooms"] for point in r["outline"]]
    if not every:
        return {}
    envelope = _bounds(every)

    by_side = {}
    for apartment in apartments:
        if not apartment["rooms"]:
            continue
        box = _bounds([point for r in apartment["rooms"] for point in r["outline"]])
        side = choose_side(box, envelope, apartment.get("head"))
        by_side.setdefault(side, []).append((apartment["key"], pick_room(apartment["rooms"], side)))

    result = {}
    for side, items in by_side.items():
        across = 0 if side in (u"left", u"right") else 1          # the axis the heads share
        along = 1 - across
        line = {u"left": envelope[0] - offset, u"right": envelope[2] + offset, u"bottom": envelope[1] - offset}[side]
        positions = spread([room["centre"][along] for _key, room in items], column_step if across == 0 else row_step)
        for (key, room), position in zip(items, positions):
            head, end = [0.0, 0.0], list(room["centre"])
            head[across], head[along] = line, position
            slid = list(end)
            slid[along] = position
            if point_in_polygon((slid[0], slid[1]), room["outline"]):
                end = slid                       # the leader is one straight stretch
            if abs(end[along] - position) <= _STRAIGHT_FT:
                end[along] = position
            result[key] = {"side": side, "room": room["id"], "head": tuple(head), "elbow": elbow_for(side, head, end),
                           "end": tuple(end)}
    return result


# ------------------------------------------------------------------ Revit side

_sized_families = set()          # families already checked for the text size in this session


def _log(text):
    import apartment_group_placement as agp
    agp._log(u"[APARTMENT TAGS] " + text)


def _id_int(element_id):
    try:
        return int(element_id.IntegerValue)
    except Exception:
        return int(element_id.Value)


def ensure_text_size(document, tag_type, size_mm=TEXT_SIZE_MM):
    """Every label and text of the family of `tag_type` becomes `size_mm` high (the family is edited and loaded back).
    Must be called with no transaction open. Never raises."""
    family_doc = None
    try:
        from Autodesk.Revit.DB import (
            BuiltInParameter, FilteredElementCollector, IFamilyLoadOptions, TextElement, Transaction)

        family = tag_type.Family
        key = (document.Title, _id_int(family.Id))
        if key in _sized_families or document.IsModifiable:
            return
        wanted = size_mm * _FT_PER_MM
        family_doc = document.EditFamily(family)

        todo = {}                    # text type id -> (the type, [texts of it])
        for text in FilteredElementCollector(family_doc).OfClass(TextElement):
            text_type = family_doc.GetElement(text.GetTypeId())
            size = text_type.get_Parameter(BuiltInParameter.TEXT_SIZE) if text_type is not None else None
            if size is None or abs(size.AsDouble() - wanted) < 1e-6:
                continue
            todo.setdefault(_id_int(text_type.Id), (text_type, []))[1].append(text)
        if not todo:
            _sized_families.add(key)
            return

        transaction = Transaction(family_doc, u"Text size")
        transaction.Start()
        old_sizes = []
        for text_type, texts in todo.values():
            size = text_type.get_Parameter(BuiltInParameter.TEXT_SIZE)
            before = size.AsDouble()
            old_sizes.append(u"{:.2f}".format(before / _FT_PER_MM))
            size.Set(wanted)
            for text in texts:           # the label's box grows with its text, or the text wraps
                try:
                    if before < wanted:
                        text.Width = text.Width * wanted / before
                except Exception:
                    pass
        transaction.Commit()

        class _Overwrite(IFamilyLoadOptions):
            def OnFamilyFound(self, family_in_use, overwrite_parameter_values):
                overwrite_parameter_values.Value = False
                return True

            def OnSharedFamilyFound(self, shared_family, family_in_use, source, overwrite_parameter_values):
                overwrite_parameter_values.Value = False
                return True

        family_doc.LoadFamily(document, _Overwrite())
        _sized_families.add(key)
        _log(u"текст сімейства тегів: було {} мм, стало {} мм.".format(u", ".join(old_sizes), size_mm))
    except Exception:
        _log(u"розмір тексту тега не змінено: {}".format(traceback.format_exc()))
    finally:
        if family_doc is not None:
            try:
                family_doc.Close(False)
            except Exception:
                pass


def _read_rooms(document, ids, to_uv):
    """The enclosed rooms among the elements `ids`, as pick_room takes them (plus "point": the centre in the model)."""
    import room_tag_tidy
    from Autodesk.Revit.DB.Architecture import Room

    result = []
    for element_id in ids:
        try:
            room = document.GetElement(element_id)
            if not isinstance(room, Room) or room.Area <= 0.0 or room.Location is None:
                continue
            outline = room_tag_tidy._outline(room)
            if not outline:
                continue
            outline = [to_uv(x, y) for x, y in outline]
            point = room.Location.Point
            centre = room_centre(outline, to_uv(point.X, point.Y))
            if centre is None or not point_in_polygon(centre, outline):
                centre = to_uv(point.X, point.Y)
            value = room.LookupParameter(u"AVR_Площа Квартири")
            result.append({"id": _id_int(room.Id), "element": room, "outline": outline, "centre": centre, "area": room.Area,
                           "valued": value is not None and value.HasValue and value.AsDouble() > 0.0})
        except Exception:
            continue
    return result


def _default_type(document):
    import apartment_group_placement as agp
    for family in (u"AVR_Марка_Приміщення_Квартира2", agp._APARTMENT_TAG_FAMILY):
        tag_type = agp._find_room_tag_type(document, family, agp._APARTMENT_TAG_TYPE)
        if tag_type is not None:
            return tag_type
    return None


def _horizontal(tag):
    """The tag reads horizontally in the view."""
    from Autodesk.Revit.DB import BuiltInParameter
    for lookup, value in ((lambda: tag.get_Parameter(BuiltInParameter.ROOM_TAG_ORIENTATION_PARAM), 0),
                          (lambda: tag.LookupParameter(u"Angle"), 0.0)):
        try:
            parameter = lookup()
            if parameter is not None and not parameter.IsReadOnly:
                parameter.Set(value)
        except Exception:
            continue


def _set_leader_end(tag, to_xyz, points, heights):
    """The end of the leader inside the tag's room (that is what binds the tag to it and fills its values). Revit takes only
    a point inside the room, in plan AND in height - the tag head's own height is not: the planned point first, then the
    room's middle and its own point, at heights within the room. Returns (the point (u, v), the height) taken."""
    refusal = None
    for point in points:
        for height in heights:
            try:
                tag.LeaderEnd = to_xyz(point, height)
                return point, height
            except Exception as error:
                refusal = error
    raise Exception(u"кінець виноски не прийнято в кімнаті: {} (висоти {})".format(
        refusal, u", ".join(u"{:.2f}".format(h) for h in heights)))


def arrange(document, view, apartment_members):
    """Make the apartment tags of `view` again. `apartment_members`: [[element ids of one apartment]] (its rooms are taken
    from them). Opens its own transaction. Returns how many tags were put in place. An apartment whose tag sits in a group
    is left as it is."""
    from Autodesk.Revit.DB import (
        BuiltInCategory, FilteredElementCollector, LinkElementId, Transaction, UV, XYZ)
    from Autodesk.Revit.DB.Architecture import Room, RoomTag
    import apartment_group_placement as agp

    if view is None or not apartment_members:
        return 0
    right, up = view.RightDirection, view.UpDirection

    def to_uv(x, y):
        return (x * right.X + y * right.Y, x * up.X + y * up.Y)

    def to_xyz(point, z):
        return XYZ(point[0] * right.X + point[1] * up.X, point[0] * right.Y + point[1] * up.Y, z)

    apartments, owner = [], {}
    for key, ids in enumerate(apartment_members):
        rooms = _read_rooms(document, ids, to_uv)
        apartments.append({"key": key, "rooms": rooms, "head": None, "tags": []})
        for element_id in ids:
            if isinstance(document.GetElement(element_id), Room):
                owner[_id_int(element_id)] = key

    for tag in FilteredElementCollector(document, view.Id).OfCategory(BuiltInCategory.OST_RoomTags).WhereElementIsNotElementType():
        try:
            if not isinstance(tag, RoomTag) or agp._element_name(document.GetElement(tag.GetTypeId())) != agp._APARTMENT_TAG_TYPE:
                continue
            room = tag.Room
            key = owner.get(_id_int(room.Id)) if room is not None else None
            if key is None:
                continue
            apartment = apartments[key]
            apartment["tags"].append(tag)
            if apartment["head"] is None:
                head = tag.TagHeadPosition
                apartment["head"] = to_uv(head.X, head.Y)
        except Exception:
            continue

    fallback = _default_type(document)
    fallback_id = fallback.Id if fallback is not None else None
    for apartment in apartments:                  # (ids, not elements: the family is loaded again below)
        apartment["type"] = apartment["tags"][0].GetTypeId() if apartment["tags"] else fallback_id

    sized = set()
    for apartment in apartments:
        type_id = apartment["type"]
        if type_id is not None and _id_int(type_id) not in sized:
            sized.add(_id_int(type_id))
            ensure_text_size(document, document.GetElement(type_id))

    scale = float(view.Scale or 100)
    places = layout(apartments, _OFFSET_MM * scale * _FT_PER_MM, _COLUMN_STEP_MM * scale * _FT_PER_MM,
                    _ROW_STEP_MM * scale * _FT_PER_MM)
    if not places:
        return 0

    done = 0
    transaction = Transaction(document, u"Apartment tags in rows")
    transaction.Start()
    agp.apply_silent_failure_handling(transaction)
    try:
        for apartment in apartments:
            place = places.get(apartment["key"])
            if place is None or apartment["type"] is None:
                continue
            if any(_id_int(tag.GroupId) > 0 for tag in apartment["tags"]):
                continue
            tag = None
            try:
                room = [r for r in apartment["rooms"] if r["id"] == place["room"]][0]
                inside = to_xyz(room["centre"], 0.0)
                tag = document.Create.NewRoomTag(LinkElementId(room["element"].Id), UV(inside.X, inside.Y), view.Id)
                tag.ChangeTypeId(apartment["type"])
                _horizontal(tag)
                document.Regenerate()

                # The tag's origin is not in the middle of what is seen: measured while it has no leader.
                z = tag.TagHeadPosition.Z
                off_u, off_v = 0.0, 0.0
                box = tag.get_BoundingBox(view)
                if box is not None:
                    middle = box.Transform.OfPoint((box.Min + box.Max) * 0.5)
                    origin = tag.TagHeadPosition
                    off_u, off_v = to_uv(middle.X - origin.X, middle.Y - origin.Y)
                head = to_xyz((place["head"][0] - off_u, place["head"][1] - off_v), z)

                tag.HasLeader = True
                tag.TagHeadPosition = head
                point = room["element"].Location.Point
                end, end_z = _set_leader_end(
                    tag, to_xyz, (place["end"], room["centre"], to_uv(point.X, point.Y)),
                    (point.Z + 1.0, point.Z, point.Z + 3.0, z))
                tag.LeaderElbow = to_xyz(elbow_for(place["side"], place["head"], end), end_z)
            except Exception:
                _log(u"тег квартири не поставлено: {}".format(traceback.format_exc()))
                if tag is not None:
                    try:
                        document.Delete(tag.Id)
                    except Exception:
                        pass
                continue
            for old in apartment["tags"]:
                try:
                    if old.Pinned:
                        old.Pinned = False
                    document.Delete(old.Id)
                except Exception:
                    _log(u"старий тег Id {} не видалено.".format(_id_int(old.Id)))
            done += 1
        transaction.Commit()
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    _log(u"квартир {}, тегів поставлено в ряди {} ({}).".format(
        len(apartments), done,
        u", ".join(u"{} {}".format(side, sum(1 for p in places.values() if p["side"] == side)) for side in SIDES
                   if any(p["side"] == side for p in places.values()))))
    return done


def arrange_placed(document):
    """arrange for the apartments Froglet has placed that are still model groups, one plan per level. Apartments that are
    already in the floor's group are left to floor_group. Returns how many tags were put in place."""
    import apartment_group_placement as agp
    import placed_apartments
    from Autodesk.Revit.DB import ElementId
    from Autodesk.Revit.DB.Architecture import Room

    levels, seen = {}, set()
    for entry in placed_apartments.live_entries(document):
        if entry.get("inFloorGroup") or entry["groupId"] in seen:
            continue
        seen.add(entry["groupId"])
        group = document.GetElement(ElementId(int(entry["groupId"])))
        if group is None:
            continue
        ids = list(group.GetMemberIds())
        for element_id in ids:
            member = document.GetElement(element_id)
            if isinstance(member, Room) and member.LevelId is not None:
                levels.setdefault(_id_int(member.LevelId), []).append(ids)
                break

    done = 0
    for level_id, apartment_members in levels.items():
        level = document.GetElement(ElementId(level_id))
        view = agp.plan_view_of_level(document, level) or agp.get_dimension_view(document, level)
        done += arrange(document, view, apartment_members)
    return done
