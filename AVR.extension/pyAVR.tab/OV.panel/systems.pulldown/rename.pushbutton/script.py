# -*- coding: utf-8 -*-
"""Перейменування систем вентиляції за рівнем і типом.

Формат імені: <тип>-<код рівня><номер>
  * тип: ПВ (припливно-витяжна), П (припливна), В (витяжна);
  * Level >= 1: код = номер рівня           (Level 1 -> П-11, Level 2 -> П-21);
  * Level <  1: код = 0 + модуль номера     (Level -1 -> П-011, Level -2 -> П-021);
  * нумерація (1, 2, 3...) ведеться окремо для кожного типу системи на кожному рівні.

Тип береться з поточного імені (літерний префікс ПВ / П / В); якщо імені з таким
префіксом немає - з класифікації системи (Supply Air -> П, Return/Exhaust Air -> В).
Рівень системи: рівень базового обладнання, а якщо його немає - найчастіший рівень
елементів системи. Номер рівня: з назви рівня (Reference Level) береться перше число, усе інше
ігнорується («Поверх 02» -> 2, «Level -1» -> -1, «-1 поверх» -> -1).
Системи, для яких тип або рівень визначити не вдалося, не змінюються (вони у звіті).
"""
from Autodesk.Revit.DB import (
    BuiltInParameter, Element, ElementId, FilteredElementCollector, Transaction,
    TransactionGroup)
from Autodesk.Revit.DB.Mechanical import MechanicalSystem
from pyrevit import revit, forms

import re

TITLE = u"Перейменування систем за рівнем"
TYPES = (u"ПВ", u"П", u"В")
_PREFIX_RE = re.compile(u"^[^\\d\\s\\-_.,/]+", re.U)
_LEVEL_NUM_RE = re.compile(u"-?\\d+", re.U)
_DIGITS_RE = re.compile(u"(\\d+)", re.U)
PREVIEW_LINES = 25


def _eid(element_id):
    return element_id.Value if hasattr(element_id, "Value") else element_id.IntegerValue


def _name(element):
    return Element.Name.GetValue(element)


def _natural_key(text):
    return [int(p) if p.isdigit() else p for p in _DIGITS_RE.split(text)]


def _sys_type(system, old_name):
    """ПВ / П / В або None."""
    m = _PREFIX_RE.match(old_name)
    if m and m.group(0).upper() in TYPES:
        return m.group(0).upper()
    try:
        cls = str(system.SystemType)         # SupplyAir / ReturnAir / ExhaustAir
    except Exception:
        return None
    if cls == "SupplyAir":
        return u"П"
    if cls in ("ReturnAir", "ExhaustAir"):
        return u"В"
    return None


def _element_level_id(doc, el):
    lid = getattr(el, "LevelId", None)
    if lid is not None and lid != ElementId.InvalidElementId:
        return lid
    for bip in (BuiltInParameter.RBS_START_LEVEL_PARAM,
                BuiltInParameter.INSTANCE_REFERENCE_LEVEL_PARAM,
                BuiltInParameter.FAMILY_LEVEL_PARAM,
                BuiltInParameter.SCHEDULE_LEVEL_PARAM):
        p = el.get_Parameter(bip)
        if p is not None and p.HasValue:
            pid = p.AsElementId()
            if pid != ElementId.InvalidElementId:
                return pid
    return None


def _system_level_id(doc, system):
    base = None
    try:
        base = system.BaseEquipment
    except Exception:
        pass
    if base is not None:
        lid = _element_level_id(doc, base)
        if lid is not None:
            return lid
    counts = {}
    try:
        for el in system.DuctNetwork:
            lid = _element_level_id(doc, el)
            if lid is not None:
                counts[_eid(lid)] = counts.get(_eid(lid), 0) + 1
    except Exception:
        pass
    if not counts:
        return None
    best = max(counts.items(), key=lambda kv: kv[1])[0]
    return ElementId(best)


def _level_number(doc, level_id):
    lvl = doc.GetElement(level_id)
    if lvl is None:
        return None
    # усе, крім цифр, ігнорується: «Поверх 02» -> 2; мінус зберігається, лише якщо стоїть
    # безпосередньо перед числом («Level -1», «Поверх −2» -> -1, -2)
    text = _name(lvl).replace(u"−", u"-").replace(u"–", u"-")
    m = _LEVEL_NUM_RE.search(text)
    return int(m.group(0)) if m else None


def _level_code(num):
    return str(num) if num >= 1 else u"0" + str(abs(num))


def _set_name(system, new_name):
    try:
        system.Name = new_name
    except Exception:
        p = system.get_Parameter(BuiltInParameter.RBS_SYSTEM_NAME_PARAM)
        if p is None or p.IsReadOnly:
            raise
        p.Set(new_name)


def run():
    doc = revit.doc
    if doc is None or doc.IsFamilyDocument:
        forms.alert(u"Відкрийте проєкт (не сімейство).", title=TITLE)
        return

    items, skipped = [], []       # items: (system, old_name, type, level_num)
    all_names = set()
    for s in FilteredElementCollector(doc).OfClass(MechanicalSystem):
        old = _name(s)
        all_names.add(old)
        stype = _sys_type(s, old)
        if stype is None:
            skipped.append(u"{}: не визначено тип (ПВ/П/В)".format(old))
            continue
        lid = _system_level_id(doc, s)
        num = _level_number(doc, lid) if lid is not None else None
        if num is None:
            skipped.append(u"{}: не визначено рівень".format(old))
            continue
        items.append((s, old, stype, num))

    if not items:
        forms.alert(u"Немає систем вентиляції для перейменування.\n\n" +
                    u"\n".join(skipped[:10]), title=TITLE)
        return

    # нумерація окремо для кожної пари (тип, рівень); порядок - за поточним іменем
    groups = {}
    for it in items:
        groups.setdefault((it[2], it[3]), []).append(it)
    plan = []                      # (system, old, new)
    for key in sorted(groups.keys(), key=lambda k: (TYPES.index(k[0]), k[1])):
        stype, num = key
        members = sorted(groups[key], key=lambda x: (_natural_key(x[1]), _eid(x[0].Id)))
        for i, (s, old, _, _) in enumerate(members, 1):
            plan.append((s, old, u"{}-{}{}".format(stype, _level_code(num), i)))

    # нова назва не повинна збігатися з назвою системи, яку ми не чіпаємо
    touched = set(old for _, old, _ in plan)
    untouched = all_names - touched
    errors = []
    final = []
    for s, old, new in plan:
        if new in untouched:
            errors.append(u"{} -> {}: така назва вже є в іншої системи".format(old, new))
        elif new != old:
            final.append((s, old, new))

    if not final:
        forms.alert(u"Усі системи вже мають правильні імена.", title=TITLE)
        return

    preview = [u"{}  ->  {}".format(o, n) for _, o, n in final[:PREVIEW_LINES]]
    if len(final) > PREVIEW_LINES:
        preview.append(u"... і ще {}".format(len(final) - PREVIEW_LINES))
    msg = u"Буде перейменовано систем: {}.\n\n{}".format(len(final), u"\n".join(preview))
    if skipped or errors:
        msg += u"\n\nБуде пропущено: {}".format(len(skipped) + len(errors))
    msg += u"\n\nПродовжити?"
    if not forms.alert(msg, title=TITLE, yes=True, no=True):
        return

    failed = []
    with TransactionGroup(doc, TITLE) as tg:
        tg.Start()
        t = Transaction(doc, TITLE)
        t.Start()
        try:
            # крок 1: тимчасові імена, щоб нові назви не конфліктували зі старими
            for s, old, new in final:
                _set_name(s, u"__tmp_{}".format(_eid(s.Id)))
            # крок 2: остаточні імена
            for s, old, new in final:
                try:
                    _set_name(s, new)
                except Exception as ex:
                    _set_name(s, old)
                    failed.append(u"{} -> {}: {}".format(old, new, ex))
            t.Commit()
        except Exception as ex:
            if t.HasStarted() and not t.HasEnded():
                t.RollBack()
            tg.RollBack()
            forms.alert(u"Помилка, зміни скасовано:\n{}".format(ex), title=TITLE)
            return
        tg.Assimilate()

    lines = [u"Перейменовано систем: {}.".format(len(final) - len(failed))]
    rest = skipped + errors + failed
    if rest:
        lines.append(u"\nПропущено / помилки ({}):\n".format(len(rest)) + u"\n".join(rest[:12]))
    forms.alert(u"\n".join(lines), title=TITLE)


run()
