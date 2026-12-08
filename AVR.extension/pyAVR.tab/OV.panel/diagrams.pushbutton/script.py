# -*- coding: utf-8 -*-
"""Фільтри й 3D-види по системах.

1. Збирає унікальні значення обраного параметра системи (вибір у випадаючому списку):
   System Name (вбудований, рос. «Имя системы»), AVR_Ім'я системи, ADSK_Имя системы.
2. Для кожного значення створює (або оновлює, якщо вже є) фільтр виду
   «AVR_System Name_<значення>»: усі категорії, де параметр доступний для фільтрації,
   правило «<параметр> does not equal <значення>».
3. Для кожного фільтра створює 3D-вид «О_3D_Схема <значення>» з обраним шаблоном
   (або без шаблону; якщо шаблон керує фільтрами - див. _template_mode), додає фільтр
   і вимикає його видимість: на виді лишається тільки ця система.
   Вид, що вже існує, пропускається.
Створюються лише значення обраної групи (літерний префікс значення: Д, П, ПВ, ...) - сотні видів
за один запуск підвішують Revit. Процес можна перервати кнопкою на прогрес-барі.
"""
from System.Collections.Generic import List
from Autodesk.Revit.DB import (
    BuiltInParameter, Element, ElementId, ElementMulticategoryFilter, ElementParameterFilter,
    FilteredElementCollector, ParameterElement, ParameterFilterElement, ParameterFilterRuleFactory,
    ParameterFilterUtilities, SharedParameterElement, StorageType, Transaction, TransactionGroup,
    View, View3D, ViewFamily, ViewFamilyType, ViewType)
from pyrevit import revit, forms, script

import re
import clr
clr.AddReference("PresentationFramework")
clr.AddReference("PresentationCore")
clr.AddReference("WindowsBase")
from System.Windows import (HorizontalAlignment, ResizeMode, SizeToContent, TextWrapping,
                            Thickness, Window, WindowStartupLocation)
from System.Windows.Controls import (Button, ComboBox, ListBox, Orientation, StackPanel,
                                     TextBlock)

TITLE = u"Фільтри й види по системах"
NAME_PREFIX = u"AVR_System Name_"     # фільтр: AVR_System Name_ПВ-1
VIEW_PREFIX = u"О_3D_Схема "          # вид:    О_3D_Схема ПВ-1
BAD_NAME_CHARS = u'{}[]|;<>?`~\\:'

# (підпис у списку, вбудований параметр або None, варіанти назви параметра проєкту/спільного)
PARAM_OPTIONS = (
    (u"System Name",BuiltInParameter.RBS_SYSTEM_NAME_PARAM, ()),
    # апострофи: ' (U+0027), ’ (U+2019), ʼ (U+02BC)
    (u"AVR_Ім'я системи", None, (u"AVR_Ім'я системи", u"AVR_Ім’я системи", u"AVR_Імʼя системи")),
    (u"ADSK_Имя системы", None, (u"ADSK_Имя системы",)),
)


def _eid(element_id):
    return element_id.Value if hasattr(element_id, "Value") else element_id.IntegerValue


def _name(element):
    return Element.Name.GetValue(element)


def _clean(text):
    return u"".join(u"_" if ch in BAD_NAME_CHARS else ch for ch in text)


ALL_GROUPS = u"<усі>"
_PREFIX_RE = re.compile(u"^[^\\d\\s\\-_.,/]+", re.U)


def _prefix(value):
    """Літерний префікс значення: «ПВ-1» -> «ПВ», «П1» -> «П», «Д 3» -> «Д»."""
    m = _PREFIX_RE.match(value)
    return m.group(0).upper() if m else u"<без префікса>"


def _groups(values):
    """[(підпис, [значення])]: групи за префіксом, відсортовані; «усі» - останнім пунктом."""
    by = {}
    for v in values:
        by.setdefault(_prefix(v), []).append(v)
    result = [(u"{}  ({})".format(p, len(by[p])), by[p]) for p in sorted(by.keys())]
    if len(result) > 1:
        result.append((u"{}  ({})".format(ALL_GROUPS, len(values)), list(values)))
    return result


def _unique(base, taken):
    if base not in taken:
        return base
    i = 1
    while u"{}_{}".format(base, i) in taken:
        i += 1
    return u"{}_{}".format(base, i)


# ---------------- Параметри й значення ----------------
class ParamOption(object):
    """Один пункт випадаючого списку: параметр, категорії для фільтра, знайдені значення."""

    def __init__(self, label, param_id, bip=None, guid=None, pname=None):
        self.label = label
        self.param_id = param_id
        self.bip = bip
        self.guid = guid
        self.pname = pname
        self.category_ids = []
        self.values = []

    def read(self, el):
        if self.bip is not None:
            p = el.get_Parameter(self.bip)
        elif self.guid is not None:
            p = el.get_Parameter(self.guid)
        else:
            p = el.LookupParameter(self.pname)
        if p is None or not p.HasValue or p.StorageType != StorageType.String:
            return None
        return (p.AsString() or u"").strip() or None

    @property
    def caption(self):
        if not self.category_ids:
            return u"{}  (немає в моделі)".format(self.label)
        return u"{}  ({} знач.)".format(self.label, len(self.values))


def _filterable_params_by_category(doc):
    """{ElementId категорії: set(int id параметрів, за якими можна фільтрувати)}."""
    result = {}
    for cid in ParameterFilterUtilities.GetAllFilterableCategories():
        try:
            ids = ParameterFilterUtilities.GetFilterableParametersInCommon(doc, List[ElementId]([cid]))
            result[cid] = set(_eid(i) for i in ids)
        except Exception:
            pass
    return result


def _parameter_elements(doc, names):
    found = []
    for pe in FilteredElementCollector(doc).OfClass(ParameterElement):
        try:
            n = pe.GetDefinition().Name
        except Exception:
            n = _name(pe)
        if n in names:
            found.append(pe)
    return found


def _build_options(doc):
    cat_params = _filterable_params_by_category(doc)
    options = []
    for label, bip, names in PARAM_OPTIONS:
        candidates = []
        if bip is not None:
            candidates.append(ParamOption(label, ElementId(bip), bip=bip))
        else:
            for pe in _parameter_elements(doc, names):
                guid = pe.GuidValue if isinstance(pe, SharedParameterElement) else None
                candidates.append(ParamOption(label, pe.Id, guid=guid,
                                              pname=pe.GetDefinition().Name))
        # кілька однойменних параметрів (різні апострофи) - беремо той, що має найбільше категорій
        best = None
        for opt in candidates:
            pid = _eid(opt.param_id)
            opt.category_ids = [cid for cid, ids in cat_params.items() if pid in ids]
            if best is None or len(opt.category_ids) > len(best.category_ids):
                best = opt
        if best is None:
            best = ParamOption(label, None)
        if best.category_ids:
            values = set()
            flt = ElementMulticategoryFilter(List[ElementId](best.category_ids))
            for el in FilteredElementCollector(doc).WherePasses(flt).WhereElementIsNotElementType():
                v = best.read(el)
                if v:
                    values.add(v)
            best.values = sorted(values)
        options.append(best)
    return options


# ---------------- Вікно ----------------
NO_TEMPLATE = u"<без шаблону>"


def _view3d_templates(doc):
    """[(назва, шаблон)] шаблонів 3D-видів, відсортовано за назвою."""
    result = [(_name(v), v) for v in FilteredElementCollector(doc).OfClass(View3D)
              if v.IsTemplate and v.ViewType == ViewType.ThreeD]
    return sorted(result, key=lambda x: x[0])


def _last_template_name():
    try:
        return script.get_config().get_option("template", None)
    except Exception:
        return None


def _save_template_name(name):
    try:
        cfg = script.get_config()
        cfg.template = name
        script.save_config()
    except Exception:
        pass


class SettingsWindow(object):
    def __init__(self, options, templates):
        self.options = options
        self.templates = [(NO_TEMPLATE, None)] + list(templates)
        self.result = None

        win = Window()
        win.Title = TITLE
        win.Width = 420
        win.SizeToContent = SizeToContent.Height
        win.WindowStartupLocation = WindowStartupLocation.CenterScreen
        win.ResizeMode = ResizeMode.NoResize
        win.ShowInTaskbar = False

        root = StackPanel()
        root.Margin = Thickness(16)

        root.Children.Add(self._label(u"Параметр системи", Thickness(0, 0, 0, 4)))
        self.cb = ComboBox()
        self.cb.Margin = Thickness(0, 0, 0, 12)
        self.cb.ItemsSource = [o.caption for o in options]
        self.cb.SelectionChanged += self.on_select
        root.Children.Add(self.cb)

        root.Children.Add(self._label(u"Група систем (префікс значення)", Thickness(0, 0, 0, 4)))
        self.cb_group = ComboBox()
        self.cb_group.Margin = Thickness(0, 0, 0, 12)
        self.cb_group.SelectionChanged += self.on_group
        root.Children.Add(self.cb_group)
        self.groups = []

        self.info = self._label(u"", Thickness(0, 0, 0, 4))
        root.Children.Add(self.info)
        self.lst = ListBox()
        self.lst.Height = 220
        self.lst.Margin = Thickness(0, 0, 0, 12)
        root.Children.Add(self.lst)

        root.Children.Add(self._label(u"Шаблон виду (3D)", Thickness(0, 0, 0, 4)))
        self.cb_template = ComboBox()
        self.cb_template.Margin = Thickness(0, 0, 0, 12)
        self.cb_template.ItemsSource = [n for n, _ in self.templates]
        names = [n for n, _ in self.templates]
        last = _last_template_name()
        self.cb_template.SelectedIndex = names.index(last) if last in names else 0
        root.Children.Add(self.cb_template)

        note = self._label(u"Для кожного значення буде створено фільтр «{}<значення>» "
                           u"(правило «не дорівнює», усі доступні категорії) і 3D-вид з обраним "
                           u"шаблоном і цим фільтром, видимість якого вимкнено.".format(NAME_PREFIX),
                           Thickness(0, 0, 0, 12))
        note.Opacity = 0.7
        root.Children.Add(note)

        buttons = StackPanel()
        buttons.Orientation = Orientation.Horizontal
        buttons.HorizontalAlignment = HorizontalAlignment.Right
        self.btn_ok = self._button(u"Створити", self.ok_click)
        self.btn_ok.Margin = Thickness(0, 0, 8, 0)
        self.btn_ok.IsDefault = True
        cancel = self._button(u"Скасувати", lambda s, a: self.window.Close())
        cancel.IsCancel = True
        buttons.Children.Add(self.btn_ok)
        buttons.Children.Add(cancel)
        root.Children.Add(buttons)

        win.Content = root
        self.window = win

        # за замовчуванням - перший параметр, що має значення
        start = 0
        for i, o in enumerate(options):
            if o.values:
                start = i
                break
        self.cb.SelectedIndex = start

    @staticmethod
    def _label(text, margin):
        t = TextBlock()
        t.Text = text
        t.TextWrapping = TextWrapping.Wrap
        t.Margin = margin
        return t

    @staticmethod
    def _button(text, handler):
        b = Button()
        b.Content = text
        b.Width = 120
        b.Height = 26
        b.Click += handler
        return b

    def _option(self):
        return self.options[max(self.cb.SelectedIndex, 0)]

    def _group_values(self):
        i = self.cb_group.SelectedIndex
        return self.groups[i][1] if 0 <= i < len(self.groups) else []

    def on_select(self, sender, args):
        opt = self._option()
        self.groups = _groups(opt.values)
        self.cb_group.ItemsSource = [caption for caption, _ in self.groups]
        self.cb_group.IsEnabled = bool(self.groups)
        self.cb_group.SelectedIndex = 0 if self.groups else -1
        self.on_group(None, None)

    def on_group(self, sender, args):
        opt = self._option()
        values = self._group_values()
        self.lst.ItemsSource = values
        if not opt.category_ids:
            self.info.Text = u"Параметра немає в моделі або за ним не можна фільтрувати."
        elif not opt.values:
            self.info.Text = u"Параметр є, але жоден елемент не має заповненого значення."
        else:
            self.info.Text = (u"Буде створено фільтрів і видів: {} (усього значень: {}, "
                              u"категорій для фільтра: {})").format(
                len(values), len(opt.values), len(opt.category_ids))
        self.btn_ok.IsEnabled = bool(values)

    def show(self):
        self.window.ShowDialog()
        return self.result

    def ok_click(self, sender, args):
        tname, template = self.templates[max(self.cb_template.SelectedIndex, 0)]
        _save_template_name(tname)
        self.result = (self._option(), list(self._group_values()), template)
        self.window.Close()


# ---------------- Фільтри й види ----------------
def _not_equals_rule(param_id, value):
    try:
        return ParameterFilterRuleFactory.CreateNotEqualsRule(param_id, value)         # Revit 2022+
    except TypeError:
        return ParameterFilterRuleFactory.CreateNotEqualsRule(param_id, value, True)   # до 2022


def _ensure_filter(doc, name, opt, value, existing_filters):
    """Створює фільтр або оновлює категорії/правило існуючого з такою назвою."""
    cats = List[ElementId](opt.category_ids)
    elem_filter = ElementParameterFilter(_not_equals_rule(opt.param_id, value))
    pfe = existing_filters.get(name)
    if pfe is None:
        pfe = ParameterFilterElement.Create(doc, name, cats, elem_filter)
        existing_filters[name] = pfe
        return pfe, True
    pfe.SetCategories(cats)
    pfe.SetElementFilter(elem_filter)
    return pfe, False


MODE_NONE, MODE_LINK, MODE_COPY = "none", "link", "copy"


def _controls_filters(template):
    """True, якщо шаблон керує вкладкою Filters (тоді фільтр на виді додати не можна)."""
    pid = _eid(ElementId(BuiltInParameter.VIS_GRAPHICS_FILTERS))
    controlled = set(_eid(i) for i in template.GetTemplateParameterIds())
    free = set(_eid(i) for i in template.GetNonControlledTemplateParameterIds())
    return pid in controlled and pid not in free


def _release_filters(doc, template):
    """Знімає з шаблону контроль вкладки Filters (впливає на всі види з цим шаблоном)."""
    ids = List[ElementId](template.GetNonControlledTemplateParameterIds())
    ids.Add(ElementId(BuiltInParameter.VIS_GRAPHICS_FILTERS))
    with Transaction(doc, u"{}: шаблон без контролю фільтрів".format(TITLE)) as t:
        t.Start()
        template.SetNonControlledTemplateParameterIds(ids)
        t.Commit()


def _template_mode(doc, template):
    """Як застосовувати шаблон; None - користувач скасував."""
    if template is None:
        return MODE_NONE
    if not _controls_filters(template):
        return MODE_LINK
    opt_release = u"Зняти з шаблону контроль фільтрів і призначити шаблон"
    opt_copy = u"Скопіювати налаштування шаблону у вид (без прив'язки)"
    choice = forms.CommandSwitchWindow.show(
        [opt_release, opt_copy],
        message=(u"Шаблон «{}» керує фільтрами (V/G → Filters), тому фільтр системи на виді "
                 u"не спрацює.\n\n• «Зняти контроль» змінить шаблон: фільтри стануть "
                 u"налаштовуватись окремо на кожному виді з цим шаблоном.\n"
                 u"• «Скопіювати» - вид отримає налаштування шаблону одноразово, "
                 u"шаблон не призначається.").format(_name(template)))
    if choice == opt_release:
        return "release"
    if choice == opt_copy:
        return MODE_COPY
    return None


def _view3d_type_id(doc):
    for t in FilteredElementCollector(doc).OfClass(ViewFamilyType):
        if t.ViewFamily == ViewFamily.ThreeDimensional:
            return t.Id
    return None


def run():
    doc = revit.doc
    if doc is None or doc.IsFamilyDocument:
        forms.alert(u"Відкрийте проєкт (не сімейство).", title=TITLE)
        return

    options = _build_options(doc)
    if not any(o.values for o in options):
        forms.alert(u"Жоден елемент моделі не має заповненого параметра System Name / "
                    u"AVR_Ім'я системи / ADSK_Имя системы.\n\nФільтри й види не створено.",
                    title=TITLE)
        return

    picked = SettingsWindow(options, _view3d_templates(doc)).show()
    if picked is None:
        return
    opt, values, template = picked
    mode = _template_mode(doc, template)
    if mode is None:
        return

    vft_id = _view3d_type_id(doc)
    if vft_id is None:
        forms.alert(u"У проєкті немає типу 3D-виду.", title=TITLE)
        return

    existing_filters = dict((_name(f), f) for f in
                            FilteredElementCollector(doc).OfClass(ParameterFilterElement))
    view_names = set(_name(v) for v in FilteredElementCollector(doc).OfClass(View)
                     if not v.IsTemplate)

    # назви фільтра й виду для кожного значення (недопустимі символи -> "_", дублікати -> _1, _2);
    # рахуються по всіх значеннях параметра, щоб назви не залежали від обраної групи
    names, view_of = {}, {}
    taken, taken_v = set(), set()
    for value in opt.values:
        n = _unique(NAME_PREFIX + _clean(value), taken)
        taken.add(n)
        names[value] = n
        vn = _unique(VIEW_PREFIX + _clean(value), taken_v)
        taken_v.add(vn)
        view_of[value] = vn

    created_f, updated_f, created_v, skipped_v, errors = [], [], [], [], []
    cancelled = False
    with TransactionGroup(doc, TITLE) as tg, \
            forms.ProgressBar(title=TITLE + u" ({value} з {max_value})", cancellable=True) as pb:
        tg.Start()
        if mode == "release":
            _release_filters(doc, template)
            mode = MODE_LINK
        for i, value in enumerate(values):
            if pb.cancelled:
                cancelled = True
                break
            pb.update_progress(i, len(values))
            name = names[value]
            vname = view_of[value]
            t = Transaction(doc, u"{}: {}".format(TITLE, value))
            t.Start()
            is_new = False
            try:
                pfe, is_new = _ensure_filter(doc, name, opt, value, existing_filters)
                new_view = vname not in view_names
                if new_view:
                    view = View3D.CreateIsometric(doc, vft_id)
                    view.ViewTemplateId = ElementId.InvalidElementId   # тип виду може мати шаблон за замовчуванням
                    if mode == MODE_LINK:
                        view.ViewTemplateId = template.Id
                    elif mode == MODE_COPY:
                        view.ApplyViewTemplateParameters(template)
                    view.Name = vname
                    view.AddFilter(pfe.Id)
                    view.SetFilterVisibility(pfe.Id, False)
                t.Commit()
            except Exception as ex:
                if t.HasStarted() and not t.HasEnded():
                    t.RollBack()
                if is_new:
                    existing_filters.pop(name, None)   # створення відкочено
                errors.append(u"{}: {}".format(value, ex))
                continue
            (created_f if is_new else updated_f).append(name)
            if new_view:
                view_names.add(vname)
                created_v.append(vname)
            else:
                skipped_v.append(vname)
        tg.Assimilate()

    lines = [u"Параметр: {}. Оброблено значень: {} з {}.".format(
                 opt.label, len(created_f) + len(updated_f), len(values)),
             u"Фільтрів створено: {}, оновлено існуючих: {}.".format(len(created_f), len(updated_f)),
             u"3D-видів створено: {}.".format(len(created_v)),
             u"Шаблон: {}.".format(
                 NO_TEMPLATE if template is None else u"«{}»{}".format(
                     _name(template), u" (налаштування скопійовано, без прив'язки)"
                     if mode == MODE_COPY else u""))]
    if cancelled:
        lines.append(u"Перервано користувачем; уже створене збережено.")
    if skipped_v:
        lines.append(u"Видів, що вже існували (пропущено): {}.".format(len(skipped_v)))
    if errors:
        lines.append(u"\nПомилки ({}):\n".format(len(errors)) + u"\n".join(errors[:8]))
    forms.alert(u"\n".join(lines), title=TITLE)


run()
