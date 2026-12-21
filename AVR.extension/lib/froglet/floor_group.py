# -*- coding: utf-8 -*-
"""«3. Створення групи поверху»: the apartments and the stair/lift cores of the active floor - each of them a model
group - are ungrouped and grouped again as ONE model group named
"Група поверху <назва поверху>_Секції <номери секцій>".

The dimensions and tags attached to an apartment (its "D" and "T" detail groups) are ungrouped first, so they stay in the
view as ordinary elements, as the edits of the walls do it. The remembered apartments and cores (placed_apartments) are
pointed at the new group, so their footprints stay "occupied".

The name is a pure function (runs on IronPython 2.7 and CPython 3); `run` touches Revit.
"""

import traceback

GROUP_PREFIX = u"Група поверху"


def _section_key(text):
    """Sections sort by number when they are numbers ("2" before "10")."""
    text = (text or u"").strip()
    return (0, int(text), u"") if text.isdigit() else (1, 0, text)


def group_name(level_name, sections):
    """"Група поверху <назва поверху>_Секції <номери>" - the sections numbered in order, once each; without sections
    (the footprints carry no section number) the name ends with the floor."""
    name = u"{} {}".format(GROUP_PREFIX, (level_name or u"").strip())
    unique = sorted(set(text.strip() for text in sections if text and text.strip()), key=_section_key)
    if unique:
        name += u"_Секції {}".format(u", ".join(unique))
    return name


def is_floor_group_name(name):
    return (name or u"").startswith(GROUP_PREFIX)


# ------------------------------------------------------------------ Revit side

def _id_int(element_id):
    try:
        return int(element_id.Value)
    except Exception:
        return int(element_id.IntegerValue)


def _roof_level_id(document, roof_id):
    import floor_plan_creation
    from Autodesk.Revit.DB import ElementId

    roof = document.GetElement(ElementId(int(roof_id))) if roof_id is not None else None
    if roof is None:
        return None, None
    level = floor_plan_creation._roof_level(document, roof)
    return (_id_int(level.Id) if level is not None else None), roof


def _missing_core_hint(uiapp, document, view, cores):
    """After the floor's group is made: when the plan has no stair/lift core ("сходово-ліфтовий вузол") the user is told so, and
    when there are two or more МЗК roofs the one with 4 sides of which 1 or 2 are exterior is selected in Revit (the place the core
    belongs on). Returns the text to show, or None when the plan has a core."""
    if cores:
        return None
    import apartment_groups
    import backend_api
    import stair_core
    from Autodesk.Revit.DB import BuiltInCategory, ElementId, FilteredElementCollector
    from System.Collections.Generic import List

    picker = apartment_groups._picker()
    picker.doc = document
    roofs = []                                  # (id, type name, polygon)
    for roof in FilteredElementCollector(document, view.Id).OfCategory(BuiltInCategory.OST_Roofs).WhereElementIsNotElementType():
        try:
            polygon, _z = picker._bottom_footprint(roof)
            if not polygon or len(polygon) < 3:
                continue
            type_name = str(picker._element_name(document.GetElement(roof.GetTypeId())) or u"").strip().lower()
        except Exception:
            continue
        roofs.append((_id_int(roof.Id), type_name, polygon))

    for _rid, type_name, _polygon in roofs:           # a core roof placed by hand, or stairs already on the plan: no message
        if stair_core._is_core_type(type_name):
            return None

    text = u"Відсутній сходово-ліфтовий вузол"
    spots = [p for _rid, type_name, p in roofs if picker._MZK_TYPE_NAME_SUBSTRING not in type_name]
    mzk = [item for item in roofs if picker._MZK_TYPE_NAME_SUBSTRING in item[1]]
    chosen = None
    if len(mzk) >= 2:
        for roof_id, _type, polygon in sorted(mzk, key=lambda item: item[0]):
            if spots and min(stair_core._polygon_gap(polygon, spot) for spot in spots) > 1.0:
                continue                                    # (not next to the footprints of the plan)
            others = [p for rid, _t, p in roofs if rid != roof_id]
            try:
                exterior = len(backend_api.classify_footprint(polygon, others, [])["outsideSides"])
            except Exception:
                continue
            if len(polygon) == 4 and exterior in (1, 2):
                chosen = roof_id
                break
    if chosen is not None:
        ids = List[ElementId]()
        ids.Add(ElementId(int(chosen)))
        uiapp.ActiveUIDocument.Selection.SetElementIds(ids)
        text += u". Виділено потенційний"
    return text


_ROOM_CLOSE_GAP_FT = 3.5             # a wall end this far (about 1 m) from the wall in front of it is stretched up to it
_RESTORE_MAX_SLIDE_FT = 12.0          # a wall end that stood on a wall is stretched back to it from no further than this
_REPLACEMENT_MAX_OFFSET_FT = 3.0      # the wall that took the place of a deleted one lies no further than this from its line


def _remember_contacts(document, per_group):
    """Before the floor's walls are made: which wall every end of the apartments' walls stands on (geometry: touches or is in it),
    as dw._snapshot_contacts gives it, and where every wall nearby is (the walls that are deleted or replaced later are
    found by their old line). Returns (contacts, {wall id: [(x, y), (x, y)]})."""
    import duplicate_walls as dw

    info = dict((gid, {"members": list(ids_)}) for gid, ids_ in per_group.items())
    contacts, _lines = dw._snapshot_contacts(document, info)
    _movable, shapes, others = dw._collect_walls(document, info)
    old_lines = {}
    for wall_id, shape in list(shapes.items()) + list(others.items()):
        old_lines[wall_id] = [tuple(point) for point in shape["p"]]
    return contacts, old_lines


def _restore_contacts(document, contacts, old_lines, info):
    """After the walls were made: every end that stood on a wall is stretched along its own wall back onto it, so every room is
    closed as it was. A wall that is still there: the end goes to the same distance from its line as before. A wall that was
    deleted (replaced by new ones): the end goes to the wall that took its place (the nearest one that runs along the old line and
    is in front of the end), up to its face. Returns (ends put back on the same wall, ends put on a new wall)."""
    import math
    import duplicate_walls as dw
    import apartment_group_placement as agp
    from Autodesk.Revit.DB import ElementId, Line, Wall, WallUtils, XYZ

    def _say(text):
        agp._log(u"[NOTE] [FLOOR GROUP] " + text)

    def valid(wall_id):
        try:
            element = document.GetElement(ElementId(int(wall_id)))
            return element is not None and element.IsValidObject and isinstance(element, Wall)
        except Exception:
            return False

    still = [pair for pair in contacts if valid(pair[0]) and valid(pair[2])]
    same = 0
    if still:
        ids = set()
        for pair in still:
            ids.add(pair[0])
            ids.add(pair[2])
        same = dw._rejoin_walls(document, still, None, ids, _RESTORE_MAX_SLIDE_FT)

    _movable, shapes, others = dw._collect_walls(document, info)
    current = dict(shapes)
    current.update(others)
    replaced = 0
    done = set()
    for wall_id, end, target_id, offset in contacts:
        if not valid(wall_id) or valid(target_id) or (wall_id, end) in done:
            continue
        old = old_lines.get(target_id)
        shape = current.get(wall_id)
        if old is None or shape is None:
            continue
        (ox0, oy0), (ox1, oy1) = old
        olength = math.hypot(ox1 - ox0, oy1 - oy0)
        if olength < 1e-6:
            continue
        oux, ouy = (ox1 - ox0) / olength, (oy1 - oy0) / olength
        (x0, y0), (x1, y1) = shape["p"]
        length = math.hypot(x1 - x0, y1 - y0)
        point, behind = ((x1, y1), (x0, y0)) if end == 1 else ((x0, y0), (x1, y1))
        ux, uy = (point[0] - behind[0]) / length, (point[1] - behind[1]) / length
        best = None
        for other_id, other in current.items():
            if other_id == wall_id or abs(other["z"][0] - shape["z"][end]) >= 1.5:
                continue
            (tx0, ty0), (tx1, ty1) = other["p"]
            tlength = math.hypot(tx1 - tx0, ty1 - ty0)
            tux, tuy = (tx1 - tx0) / tlength, (ty1 - ty0) / tlength
            if abs(tux * ouy - tuy * oux) > 0.15:
                continue                                                      # (it does not run along the old wall)
            if abs(dw._offset_from_line(((tx0 + tx1) / 2.0, (ty0 + ty1) / 2.0), old)) > _REPLACEMENT_MAX_OFFSET_FT:
                continue
            cross = ux * tuy - uy * tux
            if abs(cross) < 0.3:
                continue                                                      # (this wall runs along it: no corner)
            s = ((tx0 - point[0]) * tuy - (ty0 - point[1]) * tux) / cross      # along this wall, from its end
            along_other = (point[0] + ux * s - tx0) * tux + (point[1] + uy * s - ty0) * tuy
            if along_other < -1.0 or along_other > tlength + 1.0:
                continue
            reach = s - other["half"] / abs(cross)                              # (to the FACE as the wall comes at it)
            if reach < -other["half"] or reach > _RESTORE_MAX_SLIDE_FT:
                continue
            if best is None or abs(reach) < abs(best[0]):
                best = (reach, other_id)
        if best is None or abs(best[0]) < 0.01:
            continue
        slide = best[0] + 0.03                                                  # (a hair into the wall: it touches)
        try:
            wall = document.GetElement(ElementId(int(wall_id)))
            curve = wall.Location.Curve
            start, finish = curve.GetEndPoint(0), curve.GetEndPoint(1)
            moved = (point[0] + ux * slide, point[1] + uy * slide)
            if end == 1:
                finish = XYZ(moved[0], moved[1], finish.Z)
            else:
                start = XYZ(moved[0], moved[1], start.Z)
            wall.Location.Curve = Line.CreateBound(start, finish)
            shape["p"][end] = moved
            done.add((wall_id, end))
            try:
                WallUtils.AllowWallJoinAtEnd(wall, end)
            except Exception:
                pass
            replaced += 1
            _say(u"стіну Id {}: кінець, що стояв на видаленій стіні Id {}, дотягнуто до стіни Id {} ({:+.2f} м).".format(
                wall_id, target_id, best[1], slide * 0.3048))
        except Exception:
            _say(u"кінець стіни Id {} не дотягнуто: {}".format(wall_id, traceback.format_exc()))
    return same, replaced


def _flatten(document, member_ids, types):
    """`member_ids` with every model group among them ungrouped (and so on, down): the members of the nested groups
    instead of the groups; their types are added to `types` (they are deleted once empty)."""
    from Autodesk.Revit.DB import Group

    flat = []
    for member_id in member_ids:
        element = document.GetElement(member_id)
        try:
            nested = isinstance(element, Group) and not element.ViewSpecific
        except Exception:
            nested = False
        if nested:
            types.append(element.GroupType)
            flat.extend(_flatten(document, list(element.UngroupMembers()), types))
        else:
            flat.append(member_id)
    return flat


def collect(document, view):
    """(apartment entries, core entries, sections) of the floor of the plan `view`: apartments [{"entry", "group"}],
    cores [{"roofId", "uid", "group"}], and the section numbers of their footprints."""
    import floor_copy
    import placed_apartments
    import section_selection

    level_id = floor_copy.active_level_id(view)
    apartments, cores, sections = [], [], []
    for entry in floor_copy.on_active_floor(document, view, placed_apartments.live_entries(document)):
        group = document.GetElement(entry.get("floorGroupUid") or entry["groupUid"])
        if group is None:
            continue
        apartments.append({"entry": entry, "group": group})
        _level, roof = _roof_level_id(document, entry.get("roofId"))
        if roof is not None:
            sections.append(section_selection.section_of(document, roof))

    for roof_id, uid in placed_apartments.live_cores(document).items():
        found_level, roof = _roof_level_id(document, roof_id)
        if found_level is None or found_level != level_id:
            continue
        group = document.GetElement(uid)
        if group is None:
            continue
        cores.append({"roofId": roof_id, "uid": uid, "group": group})
        sections.append(section_selection.section_of(document, roof))
    return apartments, cores, [text for text in sections if text]


def exists(document, view):
    """True when the floor of the plan `view` has its floor group now (an apartment of the floor is a part of one)."""
    import apartment_group_placement as agp

    return any(
        item["entry"].get("inFloorGroup") or is_floor_group_name(agp._element_name(item["group"].GroupType))
        for item in collect(document, view)[0]
    )


def run(uiapp, document, view, progress=None, say=None):
    """Make the floor group of the active plan. Returns {"done": bool, "message": text}. `progress(fraction)` is told how
    far it is; nothing is changed when something fails."""
    import apartment_group_placement as agp
    import duplicate_walls as dw
    import floor_walls
    import placed_apartments
    from Autodesk.Revit.DB import BuiltInCategory, ElementId, FamilyInstance, TransactionGroup, Wall
    from System.Collections.Generic import List

    def _say(text):
        agp._log(u"[NOTE] [FLOOR GROUP] " + text)
        if say is not None:
            say(text)

    def _tick(fraction):
        if progress is not None:
            progress(fraction)

    level = getattr(view, "GenLevel", None)
    if level is None:
        return {"done": False, "message": u"Відкрийте план поверху: група поверху створюється з активного плану."}

    apartments, cores, sections = collect(document, view)
    if not apartments:
        return {"done": False, "message": u"На цьому поверсі немає розміщених квартир."}

    groups = {}
    for item in apartments + cores:
        groups[_id_int(item["group"].Id)] = item["group"]
    # A second press must change nothing. (GroupType.Name cannot be read directly in IronPython - it raises, which let the
    # floor's group be taken apart and made again - hence agp._element_name. An apartment remembered as part of a floor's
    # group counts, too, whatever that group is called now.)
    in_floor_group = set(_id_int(item["group"].Id) for item in apartments if item["entry"].get("inFloorGroup"))
    for group_id, group in groups.items():
        group_type_name = agp._element_name(group.GroupType)
        if group_id in in_floor_group or is_floor_group_name(group_type_name):
            return {"done": False, "message": u"Група поверху вже створена: «{}».".format(group_type_name)}

    name = group_name(level.Name, sections)
    old_uids = set(group.UniqueId for group in groups.values())
    apartment_group_ids = set(_id_int(item["group"].Id) for item in apartments)

    # The walls to make are worked out (and their types looked for) BEFORE anything is changed.
    wall_types, plan = None, None
    try:
        wall_types, missing = floor_walls.find_types(document)
        if missing:
            return {"done": False, "message": u"У проєкті немає типів стін: {}. Нічого не змінено.".format(
                u", ".join(u"«{}»".format(text) for text in missing))}
        plan = floor_walls.read_plan(uiapp, document, view)
    except Exception as error:
        _say(u"[ERROR] {}".format(traceback.format_exc()))
        return {"done": False, "message": u"Не вдалося визначити, де будуть стіни ({}). Нічого не змінено.".format(error)}
    _say(u"стіни за планом: зовнішніх {}, внутрішніх (МЗК) {}.".format(len(plan["exterior"]), len(plan["mzk"])))
    _tick(0.1)

    tg = TransactionGroup(document, u"Froglet: група поверху")
    tg.Start()
    walls_done = None
    try:
        # 1. The detail groups attached to the apartments are freed, then every group is ungrouped.
        apartment_numbers = {}                   # {apartment group id: its number}: «Квартирографія» needs them after the ungrouping
        try:
            import apartment_areas
            import placed_apartments as _placed
            apartment_numbers = apartment_areas.unique_numbers(_placed.live_entries(document))
        except Exception:
            _say(u"номери квартир не визначено: {}".format(traceback.format_exc()))
        members, apartment_members, core_members, types = [], [], [], []
        per_apartment = []                       # [[members of one apartment]]: the dimensions are made for each
        per_group = {}                           # the same by the apartment's group id
        transaction = dw._transaction(document, u"Ungroup the floor")
        try:
            for group in groups.values():
                types.append(group.GroupType)
                dw._free_attached_detail_groups(document, group)
                freed = _flatten(document, list(group.UngroupMembers()), types)      # (groups inside the group, too)
                members.extend(freed)
                if _id_int(group.Id) in apartment_group_ids:
                    apartment_members.extend(freed)
                    per_apartment.append(list(freed))
                    per_group[_id_int(group.Id)] = list(freed)
                else:
                    core_members.extend(freed)
            dw._commit(transaction)
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise
        _tick(0.4)

        # Which wall every end of the apartments' walls stands on - remembered now, before any wall is changed.
        contacts, old_lines = [], {}
        try:
            contacts, old_lines = _remember_contacts(document, per_group)
        except Exception:
            _say(u"з'єднання стін не вдалося запам'ятати: {}".format(traceback.format_exc()))

        # The roofs and floors that were in the groups (the groups inside the groups are ungrouped too: _flatten) and the
        # footprints' own roofs no longer bound rooms: the rooms of the apartments stand inside them and could not work.
        transaction = dw._transaction(document, u"Roofs and floors: no room bounding")
        try:
            bound_ids = list(members)
            for item in apartments:
                if item["entry"].get("roofId") is not None:
                    bound_ids.append(ElementId(int(item["entry"]["roofId"])))
            # The roofs and floors of this level that lie over the apartments (they bound the rooms from above and below), whether
            # they came in the groups or stand alone: they are looked for by the level and by where the apartments' rooms are.
            try:
                from Autodesk.Revit.DB import (BoundingBoxIntersectsFilter, FilteredElementCollector, Outline, XYZ,
                                               ElementMulticategoryFilter)
                from Autodesk.Revit.DB.Architecture import Room as _Room
                boxes = []
                for member_ids in per_apartment:
                    for member_id in member_ids:
                        element = document.GetElement(member_id)
                        try:
                            if element is None or element.ViewSpecific or isinstance(element, _Room):
                                continue                       # (a room with no area has no box: the walls, doors... give the plan)
                            box = element.get_BoundingBox(None)
                        except Exception:
                            continue
                        if box is not None:
                            boxes.append(box)
                if boxes:
                    # (only the plan decides: a floor can stand 3 m above the level - Height Offset From Level - and be hidden in the view)
                    low = XYZ(min(b.Min.X for b in boxes) - 1.0, min(b.Min.Y for b in boxes) - 1.0, min(b.Min.Z for b in boxes) - 100.0)
                    high = XYZ(max(b.Max.X for b in boxes) + 1.0, max(b.Max.Y for b in boxes) + 1.0, max(b.Max.Z for b in boxes) + 100.0)
                    categories = List[BuiltInCategory]()
                    categories.Add(BuiltInCategory.OST_Roofs)
                    categories.Add(BuiltInCategory.OST_Floors)
                    categories.Add(BuiltInCategory.OST_Ceilings)
                    found = 0
                    known = set(_id_int(i) for i in bound_ids)
                    for element in FilteredElementCollector(document).WherePasses(ElementMulticategoryFilter(categories)) \
                            .WherePasses(BoundingBoxIntersectsFilter(Outline(low, high))).WhereElementIsNotElementType():
                        try:
                            if _id_int(element.LevelId) == _id_int(level.Id) and _id_int(element.Id) not in known:
                                bound_ids.append(element.Id)
                                known.add(_id_int(element.Id))
                                found += 1
                        except Exception:
                            continue
                    if found:
                        _say(u"дахів/перекриттів цього рівня над квартирами знайдено ще: {}.".format(found))
            except Exception:
                _say(u"дахи/перекриття рівня не знайдено: {}".format(traceback.format_exc()))
            # A roof or a floor that is still in a group cannot be changed: its group is ungrouped first (what was in it
            # goes into the floor's group later with the rest).
            from Autodesk.Revit.DB import BuiltInCategory as _Cat
            bounding = (int(_Cat.OST_Roofs), int(_Cat.OST_Floors), int(_Cat.OST_Ceilings))
            ungrouped_more = 0
            for _pass in range(5):
                pending = []
                for element_id in bound_ids:
                    try:
                        element = document.GetElement(element_id)
                        if element is None or not element.IsValidObject or element.Category is None:
                            continue
                        if _id_int(element.Category.Id) not in bounding:
                            continue
                        if element.GroupId != ElementId.InvalidElementId and _id_int(element.GroupId) not in [_id_int(p) for p in pending]:
                            pending.append(element.GroupId)
                    except Exception:
                        continue
                if not pending:
                    break
                for group_id in pending:
                    try:
                        group = document.GetElement(group_id)
                        if group is None or not group.IsValidObject:
                            continue
                        types.append(group.GroupType)
                        freed = _flatten(document, list(group.UngroupMembers()), types)
                        members.extend(freed)
                        bound_ids.extend(freed)
                        ungrouped_more += 1
                    except Exception:
                        _say(u"групу Id {} розгрупувати не вдалося: {}".format(_id_int(group_id), traceback.format_exc()))
                        pending = []
                        break
                if not pending:
                    break
            if ungrouped_more:
                _say(u"додатково розгруповано груп з дахами/перекриттями: {}.".format(ungrouped_more))
            switched_off = dw.disable_room_bounding(document, bound_ids)
            dw._commit(transaction)
            _say(u"Room Bounding вимкнено: {} (перевірено елементів {}; {}).".format(
                switched_off, len(bound_ids), getattr(dw.disable_room_bounding, "report", u"")))
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            _say(u"Room Bounding не вимкнено: {}".format(traceback.format_exc()))

        # 1b. The exterior walls and the МЗК walls, made from the footprints; the apartments' walls under them go.
        transaction = dw._transaction(document, u"Walls of the floor")
        try:
            old_walls = []
            for member_id in apartment_members:
                element = document.GetElement(member_id)
                if isinstance(element, Wall):
                    record = dw._wall_record(element, u"floor")
                    if record is not None:
                        old_walls.append(record)
            core_walls = []
            for member_id in core_members:
                element = document.GetElement(member_id)
                if isinstance(element, Wall):
                    record = dw._wall_record(element, u"core")
                    if record is not None:
                        core_walls.append(record)
            columns = []
            column_categories = (int(BuiltInCategory.OST_StructuralColumns), int(BuiltInCategory.OST_Columns))
            for member_id in members:
                element = document.GetElement(member_id)
                try:
                    if isinstance(element, FamilyInstance) and element.Category is not None \
                            and _id_int(element.Category.Id) in column_categories:
                        columns.append(element)
                except Exception:
                    continue
            walls_done = floor_walls.build(document, level, plan, wall_types, old_walls, core_walls, columns)
            members.extend(walls_done["made"])
            dw._commit(transaction)
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise
        _tick(0.5)

        # 1c. What the walls left behind: the little pieces of walls that border no room go, and every room that the walls do
        # not enclose gets the walls it lacks (separate transaction: the rooms are worked out again after the walls above).
        pseudo = dict((gid, {"members": list(ids_)}) for gid, ids_ in per_group.items())
        # The walls stand where they stood before: every end that stood on a wall is stretched back onto it (or onto the wall that
        # took the place of a deleted one) - from what was remembered right after the ungrouping.
        transaction = dw._transaction(document, u"Walls back onto the walls they stood on")
        try:
            close_info = dict(pseudo)
            close_info["made"] = {"members": list(walls_done["made"])}
            same, replaced = _restore_contacts(document, contacts, old_lines, close_info)
            dw._commit(transaction)
            _say(u"кінців стін, що стояли на стінах: повернуто на ті самі стіни {}, дотягнуто до нових стін замість видалених {} (запам'ятовано {}).".format(
                same, replaced, len(contacts)))
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            _say(u"кінці стін не повернуто на стіни: {}".format(traceback.format_exc()))
        # Every room is to be closed: each wall end that stops short of the wall in front of it is stretched along its own wall
        # up to it (no wall is made).
        transaction = dw._transaction(document, u"Close the rooms of the floor")
        try:
            close_info = dict(pseudo)
            close_info["made"] = {"members": list(walls_done["made"])}          # (the walls just made may be stretched too)
            stretched_ends = dw._close_wall_gaps(document, close_info, _ROOM_CLOSE_GAP_FT)
            dw._commit(transaction)
            _say(u"щоб закрити кімнати: ще кінців стін подовжено {}.".format(stretched_ends))
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            _say(u"кімнати не закрито: {}".format(traceback.format_exc()))
        # The room separation lines did not move with the walls: their hanging ends are stretched onto what is in front, and a
        # room that is still open gets a line across the gap (room_closing). Before the stubs go: a wall beside an open room
        # looks like a stub.
        transaction = dw._transaction(document, u"Room separation lines of the floor")
        try:
            import room_closing
            close_info = dict(pseudo)
            close_info["made"] = {"members": list(walls_done["made"])}
            lengthened = room_closing.extend_lines(document, close_info)
            new_lines, still_open = room_closing.add_lines(document, close_info, view)
            names = [u"Id {} «{}»".format(_id_int(room.Id), agp._element_name(room)) for room in still_open]
            dw._commit(transaction)
            members.extend(new_lines)
            _say(u"розділювачі кімнат: подовжено {}, додано {}.".format(lengthened, len(new_lines)))
            if names:
                _say(u"УВАГА: кімнати, які не вдалося замкнути: {}.".format(u", ".join(names)))
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            _say(u"розділювачі кімнат не оброблено: {}".format(traceback.format_exc()))
        try:
            close_info = dict(pseudo)
            close_info["made"] = {"members": list(walls_done["made"])}
            dw._log_open_ends(document, close_info, u"[FLOOR GROUP] після закриття кімнат")
        except Exception:
            pass
        transaction = dw._transaction(document, u"Wall stubs of the floor")
        try:
            stubs = dw._remove_wall_stubs(document, pseudo)
            stretched, made = 0, 0           # (dw._close_rooms is not called: it made wrong walls)
            for gid, item_ in pseudo.items():
                known = set(_id_int(m) for m in per_group[gid])
                for member_id in item_["members"]:
                    if _id_int(member_id) not in known:
                        members.append(member_id)                      # (the walls that were made to close a room)
            dw._commit(transaction)
            if stubs:
                _say(u"видалено кусочків стін: {}.".format(stubs))
            if stretched or made:
                _say(u"щоб закрити кімнати: стін подовжено {}, стін зроблено {}.".format(stretched, made))
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            _say(u"кусочки стін / закриття кімнат: {}".format(traceback.format_exc()))

        # 1d. «Квартирографія» (the areas and parameters of the rooms): only now, with every room closed - not at the end of laying
        # the apartments out.
        areas_message = None
        try:
            import apartment_areas
            from Autodesk.Revit.DB.Architecture import Room as _AreaRoom
            room_numbers = {}
            for gid, ids_ in per_group.items():
                number = apartment_numbers.get(gid)
                if number is None:
                    continue
                for member_id in ids_:
                    element = document.GetElement(member_id)
                    if isinstance(element, _AreaRoom) and element.IsValidObject:
                        room_numbers[_id_int(member_id)] = number
            if room_numbers:
                areas_result = apartment_areas.run_on_rooms(uiapp, document, room_numbers)
                areas_message = areas_result["message"]
                _say(areas_message)
        except Exception:
            _say(u"«Квартирографія»: помилка: {}".format(traceback.format_exc()))

        # 2. The group types left empty go (their names are free again).
        transaction = dw._transaction(document, u"Delete the old group types")
        try:
            done_types = set()
            for group_type in types:
                type_id = _id_int(group_type.Id)
                if type_id in done_types:
                    continue
                done_types.add(type_id)
                try:
                    if group_type.Groups.Size == 0:
                        document.Delete(group_type.Id)
                except Exception:
                    _say(u"тип групи не видалено: {}".format(traceback.format_exc()))
            dw._commit(transaction)
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise
        _tick(0.7)

        # 3. One group of everything that was in them.
        ids = List[ElementId]()
        seen = set()
        roofs_left_out = 0
        for member_id in members:
            element = document.GetElement(member_id)
            if element is None or not element.IsValidObject or _id_int(member_id) in seen:
                continue
            try:
                if element.ViewSpecific:
                    continue
            except Exception:
                pass
            seen.add(_id_int(member_id))
            # Roofs stay out of the floor's group: they are left in the model on their own.
            if element.Category is not None and _id_int(element.Category.Id) == int(BuiltInCategory.OST_Roofs):
                roofs_left_out += 1
                continue
            ids.Add(member_id)
        if roofs_left_out:
            _say(u"дахів залишено поза групою поверху: {}.".format(roofs_left_out))
        if ids.Count == 0:
            raise Exception(u"після розгрупування не лишилось елементів")
        transaction = dw._transaction(document, u"Group the floor")
        try:
            floor_group = document.Create.NewGroup(ids)
            final_name = dw._unique_type_name(document, floor_group, name)
            dw._commit(transaction)
        except Exception:
            if transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise
        tg.Assimilate()
    except Exception as error:
        try:
            tg.RollBack()
        except Exception:
            pass
        _say(u"[ERROR] {}".format(traceback.format_exc()))
        return {"done": False, "message": u"Групу поверху не створено ({}); зміни скасовано.".format(error)}

    placed_apartments.attach_floor_group(document, old_uids, floor_group.UniqueId)
    tags_moved = 0
    try:                          # one tag per apartment, inside its room, in rows round the building (apartment_tags)
        import apartment_tags
        tags_moved = apartment_tags.arrange(document, view, per_apartment)
    except Exception:
        _say(u"марки квартир не вирівняно: {}".format(traceback.format_exc()))

    # The room tags (the ones of the rooms, not the apartment's): any that stands out of its room goes back to the middle of it.
    try:
        import room_tag_tidy
        from Autodesk.Revit.DB.Architecture import Room

        room_ids = set()
        for member_ids in per_apartment:
            for member_id in member_ids:
                try:
                    if isinstance(document.GetElement(member_id), Room):
                        room_ids.add(_id_int(member_id))
                except Exception:
                    continue
        if room_ids:
            transaction = dw._transaction(document, u"Room tags back in their rooms")
            try:
                changed, skipped = room_tag_tidy.tidy(document, room_ids, (agp._APARTMENT_TAG_TYPE,))
                dw._commit(transaction)
                if changed or skipped:
                    _say(u"позначки кімнат повернуто в кімнати: {}, не вдалося: {}.".format(changed, skipped))
            except Exception:
                if transaction.HasStarted() and not transaction.HasEnded():
                    transaction.RollBack()
                raise
    except Exception:
        _say(u"позначки кімнат не перевірено: {}".format(traceback.format_exc()))

    # Cutting the walls took a great many dimensions with them: every dimension of the plan is deleted and made from scratch.
    dimensions = None
    try:
        import floor_dimensions
        dimensions = floor_dimensions.rebuild(document, view, per_apartment)
        _say(u"розміри: видалено {}, кімнат {}, габаритів {}, не вдалося {}.".format(
            dimensions["deleted"], dimensions["rooms"], dimensions["overall"], dimensions["failed"]))
    except Exception:
        _say(u"розміри не перестворено: {}".format(traceback.format_exc()))
    _tick(1.0)
    core_hint = None
    try:
        core_hint = _missing_core_hint(uiapp, document, view, cores)
        if core_hint:
            _say(core_hint)
            try:
                import floor_plan_creation
                floor_plan_creation._notify(u"Froglet", core_hint)
            except Exception:
                pass
    except Exception:
        _say(u"перевірку сходово-ліфтового вузла не виконано: {}".format(traceback.format_exc()))
    _say(u"створено групу «{}»: квартир {}, вузлів {}, елементів {}.".format(
        final_name, len(apartments), len(cores), ids.Count))
    summary = u"Створено групу поверху «{}»: квартир {}, сходово-ліфтових вузлів {}.".format(
        final_name or name, len(apartments), len(cores))
    # The whole report (what the "log" beside the status line shows): one line for each part of the work.
    lines = [
        u"Стіни: самонесучих {}, утеплювача {} (з'єднано {}), МЗК {}, між квартирами {}, між кімнатами {}.".format(
            walls_done["exterior"] + walls_done.get("shared", 0), walls_done["facade"], walls_done["joined"], walls_done["mzk"],
            walls_done["between"], walls_done["interior"]),
        u"Вікон і дверей перенесено {}.".format(walls_done["inserts"]),
        u"Старих стін видалено {}, обрізано {} (з них поза новими стінами {}){}.".format(
            walls_done["deleted"], walls_done["cut"] + walls_done["trimmed"], walls_done["trimmed"],
            u"; залишено через вікна/двері, які не вдалося перенести: {}".format(walls_done["kept"]) if walls_done["kept"] else u""),
    ]
    if walls_done.get("shared"):
        lines.append(u"Стін по лінії зі сусідньою геометрією (без утеплювача): {}.".format(walls_done["shared"]))
    if walls_done["columns"]:
        lines.append(u"Колон видалено {}, перегородок замість них {}.".format(walls_done["columns"], walls_done["partitions"]))
    if core_hint:
        lines.insert(0, core_hint)
    if areas_message:
        lines.append(areas_message)
    if tags_moved:
        lines.append(u"Марок квартир вирівняно по лініях: {}.".format(tags_moved))
    if dimensions is not None:
        lines.append(u"Розміри перестворено: старих видалено {}, нових розмірів кімнат {}, габаритних {}{}.".format(
            dimensions["deleted"], dimensions["rooms"], dimensions["overall"],
            u" (не вдалося: {})".format(dimensions["failed"]) if dimensions["failed"] else u""))
    return {"done": True, "summary": summary, "message": summary + u"\n\n" + u"\n".join(lines)}
