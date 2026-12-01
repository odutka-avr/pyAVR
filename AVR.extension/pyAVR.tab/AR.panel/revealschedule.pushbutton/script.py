# -*- coding: utf-8 -*-
"""Специфікація ревілів (Wall Reveals): текстова таблиця в Header мультикатегорійної специфікації.

Категорія Reveals недоступна для звичайних специфікацій Revit, тому тіло специфікації
залишається порожнім (фільтр, якому не відповідає жоден елемент), а вся таблиця
(рядок-заголовок | Габарити | Загальна довжина | Примітки) записується в секцію Header."""
from pyrevit import revit, forms, script
from Autodesk.Revit.DB import (
    BuiltInCategory, BuiltInParameter, Color, Element, ElementId, FilteredElementCollector,
    HorizontalAlignmentStyle, ScheduleFieldType, ScheduleFilter, ScheduleFilterType, SectionType,
    StorageType, TableCellStyleOverrideOptions, TableMergedCell, Transaction, ViewSchedule)

import clr
clr.AddReference("PresentationFramework")
clr.AddReference("PresentationCore")
clr.AddReference("WindowsBase")
from System.Windows import (HorizontalAlignment, ResizeMode, SizeToContent, TextAlignment,
                            TextWrapping, Thickness, VerticalAlignment, Window,
                            WindowStartupLocation)
from System.Windows.Controls import (Button, CheckBox, ComboBox, Dock, DockPanel, Orientation,
                                     Slider, StackPanel, TextBlock, TextBox)

import datetime

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()
config = script.get_config()

# ---------------- Налаштування ----------------
DEFAULT_PREFIX = u"AVR_Ревіли"

NOTES_MODES = [  # (ключ, підпис у вікні)
    ("type", u"Коментарі до типу (Type Comments)"),
    ("instance", u"Коментарі екземплярів (Comments), унікальні через «; »"),
    ("none", u"Порожньо (заповнити вручну)"),
]

COL_TYPE, COL_LENGTH, COL_NOTES = 0, 1, 2
COL_WIDTHS_MM = [30, 40, 30]
TITLE = u"Специфікація влаштування рустів"
HEADERS = [u"Габарити, ШхВ, мм", u"Загальна довжина, пог. м", u"Примітки"]
COLOR_TOTAL = Color(255, 221, 143)
EMPTY_MARKER = u"__AVR_REVEAL_EMPTY__"

# слайдери у вікні: (за замовчуванням, мінімум, максимум, крок), мм
TEXT_SIZE_MM = (2.5, 1.5, 5.0, 0.5)
ROW_HEIGHT_MM = (3.0, 2.0, 10.0, 0.5)

FT_TO_M = 0.3048
MM = 1.0 / 304.8                            # мм -> фути
MM_TO_PT = 72.0 / 25.4                      # TableCellStyle.TextSize задається в пунктах (1 pt = 1/72")


# ---------------- Допоміжні ----------------
def get_name(e):
    for bip in (BuiltInParameter.SYMBOL_NAME_PARAM, BuiltInParameter.ALL_MODEL_TYPE_NAME):
        try:
            p = e.get_Parameter(bip)
            if p is not None and p.AsString():
                return p.AsString()
        except Exception:
            pass
    try:
        return Element.Name.GetValue(e)
    except Exception:
        return u""


def param_str(el, bip):
    """Рядкове значення параметра або ''."""
    if el is None:
        return u""
    p = el.get_Parameter(bip)
    if p is None or not p.HasValue:
        return u""
    s = p.AsString()
    if s is None:
        s = p.AsValueString()
    return s or u""


def length_ft(el):
    """Довжина ревілу у футах: спершу BuiltInParameter, потім пошук за назвою."""
    candidates = [el.get_Parameter(BuiltInParameter.CURVE_ELEM_LENGTH)]
    for n in (u"Length", u"Довжина"):
        candidates.append(el.LookupParameter(n))
    for p in candidates:
        if p is not None and p.HasValue and p.StorageType == StorageType.Double:
            return p.AsDouble()
    return 0.0


def profile_name(t):
    """Назва типу профілю, закладеного в тип ревілу (параметр типу «Профіль»/«Profile»)."""
    for n in (u"Профіль", u"Профиль", u"Profile"):
        p = t.LookupParameter(n)
        if p is None or not p.HasValue:
            continue
        if p.StorageType == StorageType.ElementId:
            el = doc.GetElement(p.AsElementId())
            if el is not None:
                return get_name(el)
        txt = p.AsValueString() or p.AsString()
        if txt:
            return txt.split(u":")[-1].strip()   # «Сімейство : Тип» -> «Тип»
    return u""


def unique_name(base, existing):
    """base, або base_1, base_2, ... якщо назва зайнята."""
    if base not in existing:
        return base
    i = 1
    while u"{}_{}".format(base, i) in existing:
        i += 1
    return u"{}_{}".format(base, i)


def to_float(text, default):
    try:
        return float(u"{}".format(text).strip().replace(u",", u"."))
    except Exception:
        return default


# ---------------- Дані моделі ----------------
def collect_reveals():
    """{назва типу: {"len": фути, "profile": назва типу профілю, "description": str, "type_comment": str, "comments": set, "count": n}}."""
    reveals = (FilteredElementCollector(doc)
               .OfCategory(BuiltInCategory.OST_Reveals)
               .WhereElementIsNotElementType()
               .ToElements())
    data = {}
    for r in reveals:
        tid = r.GetTypeId()
        if tid is None or tid == ElementId.InvalidElementId:
            continue
        t = doc.GetElement(tid)
        tname = get_name(t) or u"<без назви>"
        rec = data.get(tname)
        if rec is None:
            rec = {"len": 0.0, "count": 0, "comments": set(),
                   "profile": profile_name(t) or tname,
                   "description": param_str(t, BuiltInParameter.ALL_MODEL_DESCRIPTION),
                   "type_comment": param_str(t, BuiltInParameter.ALL_MODEL_TYPE_COMMENTS)}
            data[tname] = rec
        rec["len"] += length_ft(r)
        rec["count"] += 1
        c = param_str(r, BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
        if c:
            rec["comments"].add(c)
    return data


def build_rows(data, notes_mode):
    """[[найменування, назва типу ревілу, довжина в м, примітка, назва типу профілю], ...],
    відсортовано за найменуванням (Description), потім за назвою типу.
    Найменування й назва типу ревілу в таблицю не виводяться (лише у звіт pyRevit)."""
    rows = []
    for tname in sorted(data.keys(), key=lambda n: (data[n]["description"], n)):
        rec = data[tname]
        if notes_mode == "instance":
            notes = u"; ".join(sorted(rec["comments"]))
        elif notes_mode == "none":
            notes = u""
        else:
            notes = rec["type_comment"]
        rows.append([rec["description"], tname, rec["len"] * FT_TO_M, notes, rec["profile"]])
    return rows


# ---------------- Специфікація ----------------
def style_cell(section, r, c, text_size_mm, color=None, align=None):
    """Стиль клітинки: розмір шрифту завжди + фон/вирівнювання за потреби.
    SetCellStyleOverrideOptions замінює всі перевизначення, тому для кожної
    клітинки функція викликається рівно один раз з усіма потрібними параметрами."""
    st = section.GetTableCellStyle(r, c)
    ov = TableCellStyleOverrideOptions()
    st.TextSize = text_size_mm * MM_TO_PT
    ov.FontSize = True
    if color is not None:
        st.BackgroundColor = color
        ov.BackgroundColor = True
    if align is not None:
        st.FontHorizontalAlignment = align
        ov.HorizontalAlignment = True
    st.SetCellStyleOverrideOptions(ov)
    section.SetCellStyle(r, c, st)


def add_empty_filter(schedule):
    """Поле Family Name + фільтр, якому не відповідає жоден елемент: тіло порожнє."""
    defn = schedule.Definition
    fam_pid = ElementId(BuiltInParameter.ELEM_FAMILY_PARAM)
    field = None
    for i in range(defn.GetFieldCount()):
        f = defn.GetField(i)
        if f.ParameterId == fam_pid:
            field = f
            break
    if field is None:
        field = defn.AddField(ScheduleFieldType.Instance, fam_pid)
    defn.AddFilter(ScheduleFilter(field.FieldId, ScheduleFilterType.Contains, EMPTY_MARKER))
    return field


def populate_header(schedule, body_field, rows, settings):
    section = schedule.GetTableData().GetSectionData(SectionType.Header)
    add_total = settings["total"]
    size = settings["text_size"]

    # рядок 0 - заголовок таблиці, рядок 1 - назви колонок, далі дані
    n_rows = 2 + len(rows) + (1 if add_total else 0)
    n_cols = len(HEADERS)
    while section.NumberOfRows < n_rows:
        section.InsertRow(section.LastRowNumber + 1)
    while section.NumberOfColumns < n_cols:
        section.InsertColumn(section.LastColumnNumber + 1)

    # ширини колонок + ширина поля тіла = ширина всієї таблиці
    for c, w in enumerate(COL_WIDTHS_MM):
        section.SetColumnWidth(c, w * MM)
    body_field.GridColumnWidth = sum(COL_WIDTHS_MM) * MM

    for r in range(n_rows):
        section.SetRowHeight(r, settings["row_height"] * MM)

    # рядок-заголовок: об'єднаний на всю ширину, текст по центру
    section.SetCellText(0, 0, TITLE)
    style_cell(section, 0, 0, size, align=HorizontalAlignmentStyle.Center)
    section.MergeCells(TableMergedCell(0, 0, 0, n_cols - 1))

    for c, h in enumerate(HEADERS):
        section.SetCellText(1, c, h)
        style_cell(section, 1, c, size)

    total = 0.0
    r = 2
    for desc, tname, length_m, notes, profile in rows:
        section.SetCellText(r, COL_TYPE, profile)
        section.SetCellText(r, COL_LENGTH, u"{:.2f}".format(length_m))
        section.SetCellText(r, COL_NOTES, notes or u"")
        for c in (COL_TYPE, COL_NOTES):
            style_cell(section, r, c, size, align=HorizontalAlignmentStyle.Left)
        style_cell(section, r, COL_LENGTH, size)
        total += length_m
        r += 1

    if add_total:
        section.SetCellText(r, COL_TYPE, u"Разом")
        section.SetCellText(r, COL_LENGTH, u"{:.2f}".format(total))
        section.SetCellText(r, COL_NOTES, u"")
        for c in range(n_cols):
            style_cell(section, r, c, size, color=COLOR_TOTAL)


def create_schedule(rows, settings):
    # назва = префікс; дата й час додаються лише якщо така назва вже є в моделі
    existing = set(v.Name for v in FilteredElementCollector(doc).OfClass(ViewSchedule).ToElements())
    name = settings["prefix"]
    if name in existing:
        stamp = datetime.datetime.now().strftime("%d.%m.%y - %Hh.%Mmin")
        name = unique_name(u"{} - {}".format(name, stamp), existing)

    t = Transaction(doc, u"AVR - Специфікація ревілів")
    t.Start()
    try:
        # InvalidElementId (-1) = мультикатегорійна специфікація
        schedule = ViewSchedule.CreateSchedule(doc, ElementId.InvalidElementId)
        schedule.Name = name
        schedule.Definition.ShowHeaders = False   # ховаємо заголовки колонок тіла
        field = add_empty_filter(schedule)
        populate_header(schedule, field, rows, settings)
        t.Commit()
    except Exception:
        t.RollBack()
        raise
    return schedule


# ---------------- Вікно ----------------
class SettingsWindow(object):
    def __init__(self, data):
        self.result = None
        self.data = data
        self._build_ui()

        self.tb_prefix.Text = self._last("prefix") or DEFAULT_PREFIX

        self.cb_notes.ItemsSource = [caption for _, caption in NOTES_MODES]
        keys = [key for key, _ in NOTES_MODES]
        last = self._last("notes")
        self.cb_notes.SelectedIndex = keys.index(last) if last in keys else 0

        self.chk_total.IsChecked = self._last("total") != "0"

        n = sum(rec["count"] for rec in data.values())
        self.lbl_info.Text = u"Ревілів у моделі: {}, типів: {}".format(n, len(data))

    def _build_ui(self):
        win = Window()
        win.Title = u"AVR - Специфікація ревілів"
        win.Width = 460
        win.SizeToContent = SizeToContent.Height
        win.WindowStartupLocation = WindowStartupLocation.CenterScreen
        win.ResizeMode = ResizeMode.NoResize
        win.ShowInTaskbar = False

        root = StackPanel()
        root.Margin = Thickness(16)

        self.lbl_info = self._label(u"")
        self.lbl_info.Margin = Thickness(0, 0, 0, 12)
        self.lbl_info.Opacity = 0.7
        root.Children.Add(self.lbl_info)

        self.tb_prefix = self._text(root, u"Назва специфікації (якщо вже зайнята, додаються дата й час)")
        self.cb_notes = self._combo(root, u"Колонка «Примітки»")
        self.sl_text = self._slider(root, u"Висота тексту", TEXT_SIZE_MM, "text_size")
        self.sl_row = self._slider(root, u"Висота рядка", ROW_HEIGHT_MM, "row_height")

        self.chk_total = CheckBox()
        self.chk_total.Content = u"Додати рядок «Разом»"
        self.chk_total.Margin = Thickness(0, 0, 0, 16)
        root.Children.Add(self.chk_total)

        buttons = StackPanel()
        buttons.Orientation = Orientation.Horizontal
        buttons.HorizontalAlignment = HorizontalAlignment.Right
        create = self._button(u"Створити", self.create_click)
        create.Margin = Thickness(0, 0, 8, 0)
        create.IsDefault = True
        cancel = self._button(u"Скасувати", self.cancel_click)
        cancel.IsCancel = True
        buttons.Children.Add(create)
        buttons.Children.Add(cancel)
        root.Children.Add(buttons)

        win.Content = root
        self.window = win

    @staticmethod
    def _label(text):
        t = TextBlock()
        t.Text = text
        t.TextWrapping = TextWrapping.Wrap
        return t

    def _combo(self, parent, caption):
        lbl = self._label(caption)
        lbl.Margin = Thickness(0, 0, 0, 4)
        parent.Children.Add(lbl)
        cb = ComboBox()
        cb.Margin = Thickness(0, 0, 0, 12)
        parent.Children.Add(cb)
        return cb

    def _text(self, parent, caption):
        lbl = self._label(caption)
        lbl.Margin = Thickness(0, 0, 0, 4)
        parent.Children.Add(lbl)
        tb = TextBox()
        tb.Margin = Thickness(0, 0, 0, 12)
        parent.Children.Add(tb)
        return tb

    def _slider(self, parent, caption, spec, option):
        """Підпис + слайдер (мм) з поточним значенням праворуч; останнє значення з config."""
        default, lo, hi, step = spec
        lbl = self._label(caption)
        lbl.Margin = Thickness(0, 0, 0, 4)
        parent.Children.Add(lbl)

        row = DockPanel()
        row.Margin = Thickness(0, 0, 0, 12)
        value = TextBlock()
        value.Width = 60
        value.TextAlignment = TextAlignment.Right
        value.VerticalAlignment = VerticalAlignment.Center
        DockPanel.SetDock(value, Dock.Right)
        row.Children.Add(value)

        sl = Slider()
        sl.Minimum, sl.Maximum = lo, hi
        sl.TickFrequency = step
        sl.SmallChange = step
        sl.LargeChange = step * 2
        sl.IsSnapToTickEnabled = True
        sl.VerticalAlignment = VerticalAlignment.Center

        def update(sender, args):
            value.Text = u"{:g} мм".format(round(sl.Value, 2))
        sl.ValueChanged += update

        v = to_float(self._last(option), default)
        sl.Value = min(max(v, lo), hi)
        update(None, None)
        row.Children.Add(sl)
        parent.Children.Add(row)
        return sl

    @staticmethod
    def _button(text, handler):
        b = Button()
        b.Content = text
        b.Width = 120
        b.Height = 26
        b.Click += handler
        return b

    @staticmethod
    def _last(option):
        try:
            return config.get_option(option, None)
        except Exception:
            return None

    def show(self):
        self.window.ShowDialog()
        return self.result

    def create_click(self, sender, args):
        prefix = (self.tb_prefix.Text or u"").strip() or DEFAULT_PREFIX
        bad = [ch for ch in u"\\:{}[]|;<>?`~" if ch in prefix]
        if bad:
            forms.alert(u"Назва не може містити символи: {}".format(u" ".join(bad)), title=u"AVR")
            return
        notes = NOTES_MODES[max(self.cb_notes.SelectedIndex, 0)][0]
        self.result = {
            "prefix": prefix,
            "notes": notes,
            "text_size": round(self.sl_text.Value, 2),
            "row_height": round(self.sl_row.Value, 2),
            "total": bool(self.chk_total.IsChecked),
        }
        try:
            config.prefix, config.notes = prefix, notes
            config.text_size = str(self.result["text_size"])
            config.row_height = str(self.result["row_height"])
            config.total = "1" if self.result["total"] else "0"
            script.save_config()
        except Exception:
            pass
        self.window.Close()

    def cancel_click(self, sender, args):
        self.window.Close()


# ---------------- Запуск ----------------
if __name__ == "__main__":
    data = collect_reveals()
    if not data:
        forms.alert(u"У моделі немає жодного ревілу (Wall Reveal).", title=u"AVR", exitscript=True)

    settings = SettingsWindow(data).show()
    if settings:
        rows = build_rows(data, settings["notes"])
        try:
            schedule = create_schedule(rows, settings)
        except Exception as ex:
            forms.alert(u"Не вдалося створити специфікацію:\n{}".format(ex), title=u"AVR",
                        exitscript=True)

        total = sum(r[2] for r in rows)
        output.print_md(u"### Специфікація ревілів: {}".format(
            output.linkify(schedule.Id, schedule.Name)))
        for desc, tname, length_m, _, profile in rows:
            label = u"{} ({})".format(tname, desc) if desc else tname
            label = u"{}, профіль: {}".format(label, profile)
            output.print_md(u"- {} - {:.2f} пог. м".format(label, length_m))
        output.print_md(u"**Разом: {:.2f} пог. м**".format(total))
        try:
            uidoc.ActiveView = schedule
        except Exception:
            pass