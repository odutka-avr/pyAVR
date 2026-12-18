# -*- coding: utf-8 -*-

# ════════════════════════════════════════════════════════════
# 01. IMPORTS
# ════════════════════════════════════════════════════════════
from Autodesk.Revit.DB import *
from Autodesk.Revit.UI import IExternalEventHandler, ExternalEvent
import clr
clr.AddReference("PresentationCore")
clr.AddReference("PresentationFramework")
clr.AddReference("WindowsBase")
clr.AddReference("System.Windows.Forms")
import os
import io
import json
import re
import time
import heapq
import colorsys
from pyrevit.framework import wpf
from System.Windows.Forms import Screen
try:
    import ctypes
    _user32 = ctypes.windll.user32
except Exception:
    _user32 = None
from System import TimeSpan, Double, Math, Action, Array
from System.ComponentModel import INotifyPropertyChanged, PropertyChangedEventArgs
from System.Collections.ObjectModel import ObservableCollection
from System.Windows import (Window, MessageBox, Visibility, FontWeights, TextTrimming, TextAlignment,
                            Point, Rect, Size, CornerRadius, Duration, HorizontalAlignment,
                            VerticalAlignment, LineStackingStrategy, Thickness, GridLength,
                            GridUnitType, TextWrapping, UIElement, FrameworkElement, BaselineAlignment,
                            WindowState, ResizeMode, PresentationSource, RoutedEventArgs)
from System.Windows.Documents import Run, InlineUIContainer
from System.Windows.Controls import (Canvas, TextBlock, Border, Grid as WpfGrid, Panel as WpfPanel,
                                     ColumnDefinition, RowDefinition, StackPanel, DockPanel, Dock,
                                     Orientation, TextBox, ToolTip as WpfToolTip, ToolTipService, ScrollViewer, ScrollBarVisibility)
from System.Windows.Controls.Primitives import PlacementMode, ButtonBase, Popup, CustomPopupPlacement, CustomPopupPlacementCallback, PopupPrimaryAxis
from System.Windows.Input import Keyboard, ModifierKeys, MouseButton, Cursors, Key, MouseButtonEventHandler
from System.Windows.Interop import WindowInteropHelper
from System.Windows.Shapes import Path as WpfPath
from System.Windows.Media import (Geometry as WpfGeometry, SolidColorBrush, ColorConverter,
                                  ScaleTransform, TranslateTransform, TransformGroup, RotateTransform,
                                  VisualBrush, BrushMappingMode, Stretch, RectangleGeometry,
                                  DrawingBrush, GeometryDrawing, Pen, TileMode, CompositionTarget, ImageBrush,
                                  GeometryCombineMode, Pen, GradientSpreadMethod, BitmapCache, RenderOptions, CachingHint)
from System.Windows.Media.Animation import (DoubleAnimation, ColorAnimation, CubicEase, EasingMode,
                                            RepeatBehavior)
from System.Windows.Media.Animation import RepeatBehavior, ThicknessAnimation, BackEase, QuinticEase
from System.Windows.Media import RectangleGeometry, DoubleCollection, RotateTransform, ScaleTransform
from System.Windows.Shapes import Shape
import math
from System.Windows.Threading import DispatcherTimer, DispatcherPriority
from System import Environment
from System.Globalization import CultureInfo
from System.Collections.Generic import List
from System.Windows import FlowDirection, FontStyles, FontStretches, SystemParameters
from System.Windows.Controls import Image as WpfImage
from System.Windows.Shapes import Ellipse as WpfEllipse, Rectangle
from System.Windows.Media import (Color as WpfColor, DrawingVisual, StreamGeometry, FillRule,
                                  FormattedText, Typeface, FontFamily, ToleranceType,
                                  PolyLineSegment, LineSegment, PixelFormats, Brushes,
                                  PenLineCap, PenLineJoin, SweepDirection,
                                  DoubleCollection, LinearGradientBrush, GradientStop)
from System.Windows.Media.Imaging import RenderTargetBitmap, CroppedBitmap
from System.Windows import Int32Rect, DataObject, DataFormats
from System.Windows.Media.Effects import BlurEffect, DropShadowEffect, RenderingBias, KernelType
from System.Windows.Controls import Viewbox, ScrollChangedEventHandler
from System.Windows import TextDecorations
from System.Diagnostics import Process
from System.Windows.Forms import FolderBrowserDialog, DialogResult
from System.Windows.Media import VisualTreeHelper
from Microsoft.Win32 import SaveFileDialog
try:
    import zlib
except Exception:
    zlib = None


# ════════════════════════════════════════════════════════════
# 02. БІБЛІОТЕКИ ТА ЗАПАСНІ КОПІЇ
# ════════════════════════════════════════════════════════════
USE_LIB = True
LIB_STATUS = u"вбудовані копії"
LIB_FAILED = False
_lib_loaded = False
if USE_LIB:
    try:
        from shared_parameters import Shared_parameters
        from value_conversion import (convert_sq_feet_to_sq_m as to_square_meters,
                                      convert_feet_to_m as to_meters)
        _lib_loaded = True
        LIB_STATUS = u"lib/ розширення"
    except ImportError as ex:
        LIB_FAILED = True
        LIB_STATUS = u"вбудовані копії (lib/ не знайдено: {})".format(ex)
if not _lib_loaded:
    from System import Guid

    class Shared_parameters(object):
        ROOM_CATEGORY              = Guid("912cba47-2e33-4640-88c4-3e7f425ecf99")  # AVR_Категорія Приміщення
        ROOM_TYPE                  = Guid("13e8c42e-e1d8-4493-9c90-32f5f125700f")  # AVR_Тип Приміщення
        AREA_COEFICIENT            = Guid("e6504ce2-879f-40a3-9d37-794136f91590")  # AVR_Коефіцієнт Площі
        ROOM_AREA_WITH_COEFFICIENT = Guid("8aa2fc34-6227-4cef-82b0-49155330a2d9")  # AVR_Площа з Коефіціентом
        APARTMENT_NUMBER           = Guid("9f9dcb07-f7c2-4b75-b4bb-1a11ebbf712a")  # AVR_Номер Квартири
        BUILDING_SECTION_NUMEBR    = Guid("d23b3bd5-0ce0-4a42-a27a-44d49640bd07")  # AVR_Номер Секції
        BUILDING_DEV_PHASE_NUMBER  = Guid("c951eca4-3b6b-4c62-a6cb-406bbf4a7f6f")  # AVR_Номер черги
        MIXED_USAGE_SHELTER_ROOM   = Guid("75937a99-6cee-48f4-931e-12db7ce0bdd4")  # AVR_СПП_Укриття

    def to_square_meters(value_internal):
        try:
            from Autodesk.Revit.DB import UnitTypeId
            return UnitUtils.ConvertFromInternalUnits(value_internal, UnitTypeId.SquareMeters)
        except ImportError:
            from Autodesk.Revit.DB import DisplayUnitType
            return UnitUtils.ConvertFromInternalUnits(value_internal, DisplayUnitType.DUT_SQUARE_METERS)

    def to_meters(value_internal):
        try:
            from Autodesk.Revit.DB import UnitTypeId
            return UnitUtils.ConvertFromInternalUnits(value_internal, UnitTypeId.Meters)
        except ImportError:
            from Autodesk.Revit.DB import DisplayUnitType
            return UnitUtils.ConvertFromInternalUnits(value_internal, DisplayUnitType.DUT_METERS)


# ════════════════════════════════════════════════════════════
# 03. НАЛАШТУВАННЯ (режими роботи)
# ════════════════════════════════════════════════════════════
MIN_REVIT_VERSION = 2023
DEBUG_REPORT = False
EXTRA_PARAMS      = []
EXTRA_AREA_PARAMS = []
REPORT_OPTIONS = {
    "details":          False,
    "issue_rooms":      True,
    "param_catalog":    False,
    "area_details":     False,
    "geometry_summary": True,
    "plan_preview":     None,
}

# ── Вікно ──
XAML_FILE = u"TepWindow.xaml"
LEVELS_VERTICAL_DEFAULT = True
PROFILE_UI        = False
GLASS_LIVE        = True      # True - живе розмиття (потрібна відеокарта, див. USE_GPU); False - знімок
USE_GPU           = True      # вмикати відеокарту для вікна (Revit ставить WPF програмне малювання)

# ── анімація розкладки: плашка росте до всієї розкладки; параметри - зсувами колонок ──
LAYOUT_ANIM       = True      # False - плани з'являються одразу, як раніше

# ── діагностика затримок: True - друкує повільні методи вікна й затримані кадри у вивід pyRevit ──
DEBUG_STALLS = False
PROBE_BARE = False          # замість вікна ТЕП - контрольний тест на порожньому вікні
DEBUG_LAG    = False       # під час роботи з вікном збирає повільні кадри: що в них робив наш код
DEBUG_RENDER_INFO = False  # друкувати при запуску, чи WPF малює відеокартою
DEBUG_LAYERS = False      # F4-F9 у вікні: заміри кадру (діагностика)


# ════════════════════════════════════════════════════════════
# 04. ГЛОБАЛЬНІ ЗМІННІ
# ════════════════════════════════════════════════════════════
doc    = __revit__.ActiveUIDocument.Document
output = None


# ════════════════════════════════════════════════════════════
# 05. КОНСТАНТИ
# ════════════════════════════════════════════════════════════

# ── Revit і файли ───────────────────────────────────────────
SWP_NOZORDER, SWP_NOACTIVATE = 0x0004, 0x0010
IGNORED_FILE_SUFFIXES = [u"_000"]
PLAN_IN_HOST_COORDS = False
CUT_FACE_TOL_FT = 1e-3
LINK_REQUIRED_TOKEN = u"AR"
_LINK_TOKEN_RE = re.compile(u"(^|[_\\-\\s.]){}([_\\-\\s.]|$)".format(re.escape(LINK_REQUIRED_TOKEN)))
STATUS_OK           = u"ok"
STATUS_NOT_PLACED   = u"Не розміщена"
STATUS_NOT_ENCLOSED = u"Не замкнена / надлишкова"
FT_TO_M               = 0.3048
_BOUNDARY_OPTIONS = SpatialElementBoundaryOptions()
_GEOM_OPTIONS = Options()
_GEOM_OPTIONS.DetailLevel = ViewDetailLevel.Coarse

# ── Параметри ───────────────────────────────────────────────
LABEL_EMPTY    = u"(п)"
PARAMS_TO_CHECK = [
    u"AVR_Категорія Приміщення",
    u"AVR_Тип Приміщення",
    u"AVR_Площа з Коефіціентом",
    u"AVR_Номер Квартири",
    u"AVR_Номер Секції",
    u"AVR_Номер черги",
    u"Department",
]
FILLED  = u"filled"
EMPTY   = u"empty"
MISSING = u"missing"
WRONG_GUID = u"wrong_guid"
PARAM_SOURCES = {
    u"AVR_Категорія Приміщення": Shared_parameters.ROOM_CATEGORY,
    u"AVR_Тип Приміщення":       Shared_parameters.ROOM_TYPE,
    u"AVR_Площа з Коефіціентом": Shared_parameters.ROOM_AREA_WITH_COEFFICIENT,
    u"AVR_Коефіцієнт Площі":     Shared_parameters.AREA_COEFICIENT,
    u"AVR_Номер Квартири":       Shared_parameters.APARTMENT_NUMBER,
    u"AVR_Номер Секції":         Shared_parameters.BUILDING_SECTION_NUMEBR,
    u"AVR_Номер черги":          Shared_parameters.BUILDING_DEV_PHASE_NUMBER,
    u"AVR_СПП_Укриття":          Shared_parameters.MIXED_USAGE_SHELTER_ROOM,
    u"Department":               BuiltInParameter.ROOM_DEPARTMENT,
}
SHARED_PARAMS_HINT = (u"Підвантажте файл спільних параметрів: Manage → Shared Parameters → "u"L:\\01_Libraries\\AVR\\06_Setup\\TXT\\AVR_АР_ФайлСпільнихПараметрів.txt")
SRC_BUILTIN = u"Вбудований"
SRC_SHARED  = u"Спільний"
SRC_PROJECT = u"Проєктний"
SOURCE_CHIP = {SRC_SHARED: u"Shared", SRC_PROJECT: u"Project", SRC_BUILTIN: u"Built-in"}
STORAGE_LABEL = {
    StorageType.String:    u"Текст",
    StorageType.Double:    u"Число",
    StorageType.Integer:   u"Ціле / Так-Ні",
    StorageType.ElementId: u"Елемент",
}
AREA_PARAMS_TO_CHECK = []
STATE_TEXT = {EMPTY: u"порожньо", MISSING: u"немає параметра", WRONG_GUID: u"інший GUID"}
WRONG_GUID_EMPTY = u"порожньо · інший GUID"

# ── «Квартирографія» і площа з коефіцієнтом ─────────────────
COEF_PARAM      = u"AVR_Коефіцієнт Площі"
COEF_AREA_PARAM = u"AVR_Площа з Коефіціентом"
AREA_DECIMALS   = 2
AREA_TOLERANCE_UP = 1.0
AREA_TOLERANCE_DOWN = 0.02

# ── «Квартирографія»: її кеш налаштувань і той самий розрахунок площі з коефіцієнтом ──
ROOMING_MAIN_MODEL  = u"Main model"                 # так «Квартирографія» називає модель без варіантів
ROOMING_FRAME_PARAM = u"Товщина рами"
ROOMING_FRAME_M     = 0.1                           # якщо в типі вікна немає «Товщина рами»
COEF_ROUND_SLACK    = 0.005                         # запас на похибку геометрії поверх округлення

# ── «Квартирографія»: читаємо її кеш і рахуємо площу так само, як вона ──
_ROOMING = {}       # документ -> налаштування й прорізи (на один аналіз; чиститься в collect_model_steps)

# ── Правила ТЕП і перевірки ─────────────────────────────────
COLOR_OK   = u"#3FA34D"
COLOR_WARN = u"#E8A33D"
COLOR_ERR  = u"#E52320"
CHECK_OK      = u"ok"
CHECK_WRONG   = u"Не коректний прорахунок"
CHECK_NO_DATA = u"Немає даних"
TEP_CATEGORY_PARAM   = u"AVR_Категорія Приміщення"
TEP_DEPARTMENT_PARAM = u"Department"
TEP_APARTMENT_PARAM  = u"AVR_Номер Квартири"
TEP_TYPE_PARAM       = u"AVR_Тип Приміщення"
TEP_SHELTER_FLAG     = u"AVR_СПП_Укриття"
TEP_RESIDENTIAL = u"Житло"
G_APARTMENTS  = u"Квартири"
G_MZK         = u"МЗК"
G_SHELTER     = u"Укриття"
G_PASSAGE     = u"Проїзд паркінгу"
G_SERVICE     = u"Технічні приміщення"
G_COMMERCE    = u"Комерція"
G_OFFICE      = u"Офіси"
G_HOTEL       = u"Готельні номери"
G_STORAGE     = u"Комірки"
G_TRANSFORMER = u"Трансформаторні підстанції"
G_PARKING     = u"Машиномісця"
G_EXCLUDED    = u"✗ Не потрапить у ТЕП"
TEP_ROUTING = {
    u"МЗК": {
        u"МЗК":                        G_MZK,
        u"Укриття":                    G_SHELTER,
        u"Проїзд":                     G_PASSAGE,
        u"Технічне приміщення":        G_SERVICE,
    },
    u"Комерція": {
        u"Комерція":                   G_COMMERCE,
        u"Офісні приміщення":          G_OFFICE,
        u"Готельний номер":            G_HOTEL,
        u"Комірка":                    G_STORAGE,
        u"Трансформаторна підстанція": G_TRANSFORMER,
    },
    u"Паркінг": {
        u"Машино-місце":               G_PARKING,
    },
}
_TOKEN_RE = re.compile(r"(\d+|[^\W\d_]+)", re.UNICODE)
_ROMAN_RE = re.compile(r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")
_CYR_TO_LAT = {u"І": u"I", u"Х": u"X", u"С": u"C", u"М": u"M"}
_ROMAN_VALUES = {u"I": 1, u"V": 5, u"X": 10, u"L": 50, u"C": 100, u"D": 500, u"M": 1000}
SEV_ERROR = u"error"
SEV_WARN  = u"warning"
TEP_REQUIRED_PARAMS = [
    u"AVR_Категорія Приміщення",
    u"AVR_Тип Приміщення",
    u"AVR_Площа з Коефіціентом",
    u"AVR_Номер Квартири",
    u"AVR_Номер Секції",
    u"AVR_Номер черги",
]
CHK_PARAMS      = u"Параметри для ТЕП"
CHK_NOT_IN_TEP  = u"Кімната не потрапить у ТЕП"
CHK_COEF        = u"Площа з коефіцієнтом"
CHK_APT_NO_LIVE = u"Квартира без житлової кімнати"
CHK_NO_TYPE     = u"Не заданий тип приміщення"
CHK_LEVELS      = u"Рівні (Building Story)"

# ── готовність до «Згенерувати ТЕП» (кнопка ⚠ на плані) ──
TEP_SECTION_PARAM = u"AVR_Номер Секції"
TEP_PHASE_PARAM   = u"AVR_Номер черги"
RISK_CRASH = u"crash"
RISK_SKIP  = u"skip"
RISK_WRONG = u"wrong"
RISK_ORDER = (RISK_CRASH, RISK_SKIP, RISK_WRONG)
RISK_TITLE = {
    RISK_CRASH: u"«Згенерувати ТЕП» впаде",
    RISK_SKIP:  u"Кімната не потрапить у ТЕП",
    RISK_WRONG: u"ТЕП порахує неправильно",
}
RISK_NO_PARAM   = u"параметра немає в кімнаті - генератор читає його без перевірки"
RISK_OTHER_GUID = u"параметр не зі спільних (інший GUID) - генератор його не бачить"
RISK_SKIP_TAIL  = u" - генератор мовчки пропустить кімнату, її площа випаде з ТЕП"
RISK_APT_GUID   = u"«{}» не зі спільних (інший GUID) - генератор не бачить номера квартири".format(TEP_APARTMENT_PARAM)
RISK_NO_TYPE    = u"порожньо - генератор візьме тип 0: кімната не стане ні житловою, ні літньою"
RISK_NO_AREA    = u"порожньо - у ТЕП площа цієї кімнати буде 0"
RISK_VOTE_EMPTY = u"у більшості кімнат файлу порожньо - у ТЕП «{}» буде порожнім"
RISK_VOTE_OTHER = u"у більшості кімнат файлу «{}» - генератор візьме «{}» для всього файлу"
RISK_COUNT      = u"{} - у {} з {} кімнат"
RISK_PICK_ONE   = u"У {} з {} кімнат - різні причини. Оберіть одну кімнату, щоб побачити проблему."
SEV_LABEL = {
    SEV_ERROR: (u"✗ Помилка",      COLOR_ERR),
    SEV_WARN:  (u"⚠ Попередження", COLOR_WARN),
}
AREA_SCHEME_TOTAL     = u"Загальна площа будинку"
AREA_SCHEME_FOOTPRINT = u"Площа забудови"
AREA_SCHEMES_REQUIRED = [AREA_SCHEME_TOTAL, AREA_SCHEME_FOOTPRINT]
CHK_AREA_PLACEMENT = u"Area не розміщена / не замкнена"
CHK_AREA_DUP       = u"Дубль номера Area"
CHK_AREA_FOOTPRINT = u"Площа забудови на кількох рівнях"

# ── Готовність до генерації ТЕП ─────────────────────────────
TEP_WARN_TEXT = u"#FBBF24"                          # як «порожньо» в картці
TEP_WARN_LINE = u"#F59E0B"
TEP_WARN_BG   = u"#2B2312"
TEP_WARN_ICON = (u"M10.4,7.6 Q12,5 13.6,7.6 L20.6,19.2 Q22.1,21.8 19.1,21.8 H4.9 Q1.9,21.8 3.4,19.2 Z",
                 u"M12,11 V15.2 M12,18.4 V18.5",
                 u"M7.8,1.6 L8.8,3.6 M16.2,1.6 L15.2,3.6 M3.6,5.4 L5.5,6.6 M20.4,5.4 L18.5,6.6 M1,10.6 H2.9 M21.1,10.6 H23")
TEP_WARN_ICON_PX = 16.0
TEP_OK_TOAST      = u"До ТЕП усе готово"
TEP_OK_TOAST_TEXT = u"Помилок, через які «Згенерувати ТЕП» впаде або порахує неправильно, не знайдено"
READY_DETAIL_FILES  = u"Файли: {}"

# ── «Технічна готовність»: стрілка біля кнопки і звіт ──
READY_ANIM_MS    = 350              # як cubic-bezier(0.22, 1, 0.36, 1) - ui_ease()
READY_CLOSE_MS   = 200
READY_CHEVRON_W  = 20.0
READY_CHEVRON_HOVER = u"#1F6D5DFB"
READY_PAD        = 14.0             # внутрішній відступ плашки (як Padding у XAML)
READY_RADIUS     = 10.0             # зовнішні кути плашки
READY_FILLET     = 6.0              # увігнуті заокруглення там, де плашка сходиться з кнопкою
READY_PANEL_BG   = u"#1E1E21"
READY_STRIPE_PX  = 8.0              # ширина однієї смуги
READY_STRIPE_MS  = 900              # смуги пробігають один період
READY_W_PARAMS   = 0.9              # частка параметрів кімнат у відсотку; решта - схеми площ
READY_COLORS = {                    # (смуга, світліша смуга) - приглушені
    u"crash": (u"#9E5656", u"#AD6767"),
    u"work":  (u"#9A7E4C", u"#A98D5B"),
    u"done":  (u"#4C8560", u"#5B9470"),
    u"edit":  (u"#6760B0", u"#766FBE"),   # зміни, зроблені тут
}
READY_OK_COLOR  = u"#4ADE80"
READY_TOTAL_SCHEMES = (AREA_SCHEME_TOTAL, u"Загальна площа будівлі")   # генератор приймає обидві назви
READY_ROOMING_PARAMS = (TEP_TYPE_PARAM, TEP_CATEGORY_PARAM, TEP_SECTION_PARAM, TEP_APARTMENT_PARAM)
READY_SUMMARY = u"Коректних технічних значень: {} з {} у {} кімнатах (змінено тут: {}). Схем площ: {} з {}"
READY_ALL_OK  = u"Критичних помилок немає - «Згенерувати ТЕП» відпрацює"
READY_NO_FILES = u"Не обрано жодного файлу. Позначте файли зліва - готовність рахується лише для них."
READY_INFO    = u"info"
READY_GROUPS = [
    (RISK_CRASH, u"Критично: генератор впаде або ТЕП буде без площ", u"#F87171",
     (u"missing", u"guid", u"scheme_total", u"scheme_foot", u"scheme_empty")),
    (RISK_SKIP, u"Кімнати випадуть з ТЕП", u"#F59E0B",
     (u"routing", u"no_apartment")),
    (RISK_WRONG, u"ТЕП порахує неправильно", u"#FBBF24",
     ( u"coef_wrong", u"coef_empty", u"no_type", u"apt_no_live", u"vote", u"levels")),
    (READY_INFO, u"Не впливає на генератор, але варто знати", u"#8A8A92",
     (u"empty_other", u"no_rooming", u"unwritten", u"rerun")),
]
READY_LABELS = {
    u"missing":      u"Відсутні параметри",
    u"guid":         u"Параметри з іншим GUID",
    u"scheme_total": u"Немає схеми «{}»".format(AREA_SCHEME_TOTAL),
    u"scheme_foot":  u"Немає схеми «{}»".format(AREA_SCHEME_FOOTPRINT),
    u"scheme_empty": u"Схема площ є, але без Area",
    u"routing":      u"Категорія × Department не з таблиці",
    u"no_apartment": u"Житло без номера квартири",
    u"coef_wrong":   u"Площа з коефіцієнтом ≠ «Квартирографія»",
    u"coef_empty":   u"Порожня площа з коефіцієнтом",
    u"no_type":      u"Житло без типу приміщення",
    u"apt_no_live":  u"Квартири без житлової кімнати",
    u"vote":         u"Секція / черга не як у більшості файлу",
    u"levels":       u"Рівні без Building Story",
    u"empty_other":  u"Інші незаповнені технічні параметри",
    u"no_rooming":   u"Немає налаштувань «Квартирографії»",
    u"unwritten":    u"Зміни ще не записані в Revit",
    u"rerun":        u"Після запису - перезапустити «Квартирографію»",
}
READY_UNITS = {
    u"missing": u"кімн.", u"guid": u"кімн.", u"scheme_total": u"файл.", u"scheme_foot": u"файл.",
    u"scheme_empty": u"файл.", u"routing": u"кімн.", u"no_apartment": u"кімн.",
    u"coef_wrong": u"кімн.",
    u"coef_empty": u"кімн.", u"no_type": u"кімн.", u"apt_no_live": u"кв.", u"vote": u"кімн.",
    u"levels": u"рів.", u"empty_other": u"знач.", u"no_rooming": u"файл.", u"unwritten": u"змін",
    u"rerun": u"змін",
}
READY_RECS = {
    u"missing": u"Додайте параметр як спільний з Shared_parameters AVR до категорії «Приміщення» "
                u"(Manage → Project Parameters → Shared parameter). Без нього «Згенерувати ТЕП» зупиниться з помилкою.",
    u"guid": u"Параметр з такою назвою додано не з Shared_parameters AVR (параметр проєкту або інший GUID) - генератор його не бачить. "
             u"Збережіть значення, видаліть параметр у Project Parameters, додайте спільний з Shared_parameters AVR і поверніть значення.",
    u"scheme_total": u"Створіть схему площ із точною назвою «{}» і обведіть Area на кожному будівельному поверсі - "
                     u"з неї генератор рахує загальну площу та об'єм.".format(AREA_SCHEME_TOTAL),
    u"scheme_foot": u"Створіть схему площ «{}» з Area по контуру будівлі - без неї в ТЕП не буде площі забудови.".format(AREA_SCHEME_FOOTPRINT),
    u"scheme_empty": u"Схема є, але в ній немає жодної розміщеної Area - у ТЕП відповідна площа буде 0. Обведіть Area.",
    u"routing": u"Кімната з такою парою не потрапить у жоден рядок ТЕП. Генератор знає лише: {}; "
                u"Житло → будь-який Department, але з номером квартири. Перевірте написання, регістр і пробіли.",
    u"no_apartment": u"Генератор групує житло за «{}» - без номера кімната мовчки випадає. "
                     u"Заповніть номер і перезапустіть «Квартирографію».".format(TEP_APARTMENT_PARAM),
    u"coef_wrong": u"Значення не збігається з тим, що зараз записала б «Квартирографія» (змінили тип, контур, оздоблення?). "
                   u"Перезапустіть її для потрібного варіанта дизайну. Розрахунок видно в ⚠ у картці кімнати.",
    u"coef_empty": u"Генератор рахує всі площі ТЕП лише з «{}» - порожнє значення дасть 0. Запустіть «Квартирографію».".format(COEF_AREA_PARAM),
    u"no_type": u"Без типу генератор візьме 0: кімната не стане житловою (і не піде в кількість кімнат) та не буде літньою.",
    u"apt_no_live": u"У квартирі немає кімнати з типом 1 - у ТЕП вона стане «0-кімнатною». Перевірте типи кімнат.",
    u"vote": u"Генератор бере одну секцію й одну чергу на весь файл - за більшістю кімнат. "
             u"Вирівняйте значення; інша секція має бути в окремому файлі.",
    u"levels": u"Позначте рівні з кімнатами як Building Story («Будівельний поверх») і перевірте, що над верхнім поверхом є рівень покрівлі - "
               u"інакше поверховість, підземні поверхи й об'єм будуть неправильні.",
    u"empty_other": u"Генератор ці поля не читає або читає без наслідків, але «Квартирографія» (коефіцієнт за типом) "
                    u"та звіти на них спираються - краще заповнити.",
    u"no_rooming": u"Не знайдено rooming_cache.json для файлу - площа з коефіцієнтом перевірена лише формулою «коеф. × Area», "
                   u"без оздоблення. Запустіть «Квартирографію» на центральній моделі.",
    u"unwritten": u"Генератор читає модель Revit: поки зміни не записані кнопкою «Записати», він їх не побачить. "
                  u"Відсоток уже враховує ці зміни.",
    u"rerun": u"Змінено тип, категорію, секцію або номер квартири - після запису перезапустіть «Квартирографію», "
              u"щоб вона перерахувала площі з коефіцієнтом і кількість кімнат.",
}
READY_ROUTING_TEXT = u"; ".join(u"{} → {}".format(cat, u" / ".join(sorted(depts)))
                                for cat, depts in sorted(TEP_ROUTING.items()))
READY_RECS[u"routing"] = READY_RECS[u"routing"].format(READY_ROUTING_TEXT)
READY_DETAIL_PARAMS = u"Параметри: {}"
# підказка «Категорія × Department» у звіті - змістом: категорії головні, Department під ними
READY_ROUTING_INTRO = u"Кімната з такою парою не потрапить у жоден рядок ТЕП. Генератор знає лише ці:"
READY_ROUTING_HOUSING = (u"Житло", [u"будь-який Department - але з номером квартири"])
READY_ROUTING_OUTRO = u"Перевірте написання, регістр і пробіли."
TIP_TEXT_COLOR = u"#E6E3FF"                 # текст підказок - як у шаблоні тултіпа
TIP_SUB_COLOR = u"#B9B3F0"                  # другорядні пункти в підказці-змісті
READY_GAP          = 12.0            # від кнопок до верху плашки - як між кнопками
READY_RECOLOR_MS   = 220            # крапка виправленої проблеми стає фіолетовою
READY_MOVE_MS      = 320            # рядки переїжджають, плашка росте / меншає
READY_FIXED_COLOR  = u"#8B82DE"
READY_FIXED_TITLE  = u"Виправлено змінами тут"
READY_FIXED_TIP    = (u"Цю проблему виправили зміни, зроблені тут. "
                      u"Генератор побачить виправлення лише після «Записати».")
READY_GROW_H_MS    = 240            # відкриття: 1) плашка росте вниз (на ширину кнопки)
READY_GROW_W_MS    = 260            #            2) розходиться в боки до «Записати» і PDF
READY_TEXT_MS      = 220            #            3) проявляється текст
READY_FILL_MS      = 700            #            4) заповнюється шкала, відсоток перетікає
READY_SPREAD_UNITS = 1000.0         # ReadySpread.Width: 0 - шириною з кнопку, 1000 - від «Записати» до PDF

# ── Геометрія ───────────────────────────────────────────────
PLAN_CUT_HEIGHT_M     = 1.2
STRUCT_CLIP_MARGIN_M  = 1.5
STRUCT_CATEGORIES = [
    BuiltInCategory.OST_Walls,
    BuiltInCategory.OST_Columns,
    BuiltInCategory.OST_StructuralColumns,
]
STRUCT_EXCLUDE_WORDS = [u"Отвір", u"Відстійник"]
POLE_PRECISION_M = 0.05
_CUT_DIRECTION = XYZ(0, 0, -1)
JOIN_TOL2      = 1e-6
WALL_BAND_MIN_M = 0.10
OUTLINE_TOL     = 0.05
OUTLINE_MATCH_M = 0.02
POLE_MAX_STEPS = 2000
LABEL_ASPECT   = 3.0
LABEL_GRID     = 6
LABEL_PASSES   = 2

# ── Тур програмою ───────────────────────────────────────────

# ── тур програмою (кнопка «*» біля «/» або клавіша *) ──
TOUR_ORANGE      = u"#F59E0B"       # поточний крок - як попередження
TOUR_GREEN       = u"#4ADE80"
TOUR_MUTED       = u"#55555A"
TOUR_LINE        = u"#2C2C30"       # напрямна лінія підкроків
TOUR_HOLE_PAD    = 6.0              # підсвічена ділянка трохи більша за елемент
TOUR_HOLE_RADIUS = 8.0
TOUR_WIN_RADIUS  = 14.0             # заокруглення вікна - затемнення по ньому
TOUR_GAP         = 14.0             # від підсвіченої ділянки до картки
TOUR_EDGE        = 12.0             # картка не ближче до краю вікна
TOUR_TAU_MS      = 150             # «пружність» руху ділянки й картки (~250 мс до місця)
TOUR_FADE_MS     = 200
TOUR_MOVE_MS      = 600             # перехід між кроками: підсвітка, картка й плашка в списку рухаються разом
TOUR_PLATE_MS     = 250             # плашка в списку, коли підсвітка лишається на місці
TOUR_OPEN_MS      = 300             # «*»: кнопка розгортається у вікно вибору туру
TOUR_EXIT_MS      = 150             # тур обрано: вікно вибору стискається й гасне
TOUR_EXIT_SCALE   = 0.97
TOUR_ENTER_MS     = 450             # картка з місця вікна вибору летить до першого кроку, виріз розкривається
TOUR_TASK_BAR_PX  = 4.0             # шкала прогресу дій кроку
TOUR_TASK_BAR_MS  = 300
TOUR_DONE_DELAY_MS = 450            # дію виконано: спершу відпрацьовує сама дія, потім картка пише «Виконано»
TOUR_BUSY_FAKE_MS = 1000            # «тур пройдено», а згортання ще йде: рамка навколо віконця до ~85%
TOUR_BUSY_FINISH_MS = 300           # згорнулось - рамка добігає до кінця
TOUR_TOAST_MS    = 10000            # у турі плашка «PDF збережено» висить довше - встигнути «Відкрити папку»
TOUR_SPIN_MS     = 900
TOUR_BUTTON_GAP  = 4.0              # «*» - за 4 px від «/»
TOUR_GUIDE_X     = 14.5             # напрямна лінія підкроків - під центром кружечка групи
TOUR_INTRO_KIND  = u"intro"
TOUR_ADV_KIND    = u"advanced"
TOUR_STEP_OF     = u"Крок {} з {}"
TOUR_NEXT        = u"Далі"
TOUR_SKIP        = u"Пропустити крок"
TOUR_FINISH      = u"Завершити"
TOUR_HINT_NEXT   = u"Виконано - подивіться результат і натисніть «Далі»"
TOUR_HINT_SKIP   = u"Пропущено - можна повернутися до кроку будь-коли"
TOUR_DONE = {
    TOUR_INTRO_KIND: (u"Вступний тур пройдено - ви молодець!",
                      u"Тепер ви вмієте перевірити файл, виправити параметри, записати їх у Revit і перевірити "
                      u"готовність до генерації ТЕПів. Розширений тур покаже решту можливостей."),
    TOUR_ADV_KIND:   (u"Усі кроки пройдено - ви все знаєте!",
                      u"Ви ознайомились з усіма можливостями «Перевірки ТЕПів». Тур можна пройти знову будь-коли - "
                      u"клавішею * або кнопкою «*» внизу."),
}
TOUR_DONE_MORE   = u"Ознайомитися детальніше"
TOUR_DONE_END    = u"Завершити ознайомлення"
TOUR_DONE_OK     = u"Готово"

# Тур - список груп. Група з одним кроком - сам крок; з кількома - {"title", "steps": [...]}.
TOUR_INTRO = [
    {"title": u"Навігація", "steps": [
        {"title": u"Ліва панель - вибірки", "do": u"Огляньте ліву панель", "target": u"left",
         "side": u"right", "wait": None,
         "text": u"У цій панелі обираються дані для перевірки: активний файл, АР-лінки, параметри кімнат і схеми площ. "
                 u"Позначте потрібні елементи - зміни набудуть чинності після натискання «Застосувати»."},
        {"title": u"Полотно", "do": u"Огляньте полотно", "target": u"canvas", "side": u"inside-bottom",
         "wait": None,
         "text": u"Тут з'являються плани всіх поверхів для кожного обраного параметра. "
                 u"Поки перевірки не було, посередині - кнопки швидкого старту."},
        {"title": u"Основні кнопки", "do": u"Огляньте основні кнопки", "target": u"tools", "side": u"bottom",
         "wait": None,
         "text": u"Запис змін у Revit, оновлення, перевірка готовності до ТЕПів, експорт PDF і налаштування вигляду. "
                 u"Кожну кнопку тур покаже окремо."},
        {"title": u"Інформаційна панель", "do": u"Огляньте інформаційну панель", "target": u"info",
         "side": u"top", "wait": None,
         "text": u"Показує, що обрано на полотні: файл і поверхи. Праворуч - гарячі клавіші «/» і цей тур «*»."},
    ]},
    {"title": u"Перевірка активного файлу", "do": u"Натисніть «Лише активний файл»", "target": u"check",
     "target_done": u"layout", "side": u"bottom", "wait": u"plans",
     "text": u"Перевірка запуститься для відкритої моделі - з усіма параметрами й схемами, без лінків."},
    {"title": u"Матриця планів", "do": u"Наблизьте й пересуньте плани", "target": u"layout",
     "side": u"inside-left",
     "tasks": [(u"zoom", u"Колесо миші - наблизити або віддалити"),
               (u"pan", u"Затиснуте колесо - пересунути розкладку")],
     "text": u"Матриця показує параметри та схеми для кожного поверху. Кожна кімната забарвлена відповідно до свого "
             u"значення: однакові кольори означають однакові значення, сірий - порожнє поле. Масштабуйте та "
             u"переміщуйте плани, щоб роздивитися деталі."},
    {"title": u"Картка кімнати", "do": u"Оберіть кімнати трьома способами", "target": u"layout+card",
     "side": u"inside-left",
     "tasks": [(u"pick", u"Клік - обрати кімнату"),
               (u"ctrl", u"Ctrl + клік - додати ще одну"),
               (u"box", u"Рамка мишею - обрати кілька одразу")],
     "text": u"Виберіть кімнату на плані. У картці праворуч з'являться її параметри. Можна додавати кімнати "
             u"до вибірки через Ctrl + клік або виділяти одразу групу рамкою."},
    {"title": u"Зміна параметра", "do": u"Змініть будь-який параметр у картці", "target": u"card",
     "side": u"left", "wait": u"edit",
     "text": u"Натисніть на значення зі стрілкою ↕ та виберіть нове зі списку або введіть його вручну. "
             u"Зміни підсвічуються фіолетовим, а початкове значення доступне в підказці. "
             u"Змінювати можна лише кімнати активного файлу."},
    {"title": u"Записати в Revit", "do": u"Натисніть «Записати», а потім «Відмінити»", "target": u"write",
     "side": u"bottom", "wait": u"write_cancel", "close": [u"write"],
     "text": u"Запис переносить підготовлені зміни в параметри кімнат Revit однією транзакцією. "
             u"У цьому ознайомленні не підтверджуйте запис - відкрийте вікно та натисніть «Відмінити»."},
    {"title": u"Готовність до генерації ТЕПів", "close": [u"tep"], "steps": [
        {"title": u"Увімкнути перевірку", "do": u"Натисніть «Готовність до генерації ТЕПів»", "target": u"tep",
         "side": u"bottom", "wait": u"tep_on",
         "text": u"Перевірка аналізує технічні параметри кімнат і схеми площ, які використовує генератор ТЕП. "
                 u"Вона показує, що може зупинити генерацію, призвести до пропуску кімнат або неправильних підсумків."},
        {"title": u"Кімнати з проблемами", "do": u"Знайдіть кімнати, що лишились", "target": u"layout",
         "accent": u"card", "side": u"inside-left", "wait": None,
         "text": u"На планах лишаються лише кімнати з проблемами - видно, на яких поверхах і в яких параметрах їх шукати."},
        {"title": u"⚠ у картці", "do": u"Оберіть кімнату й наведіть курсор на ⚠", "target": u"layout+card",
         "side": u"inside-left", "wait": u"risk_tip",
         "text": u"Підказка на ⚠ пояснює, що не так з параметром і як це вплине на ТЕП."},
        {"title": u"Звіт про готовність", "do": u"Натисніть стрілку на кнопці", "target": u"ready",
         "side": u"left", "wait": u"ready_open",
         "text": u"Звіт показує відсоток готовності й проблеми - від критичних до незначних. Порада щодо кожної - "
                 u"в ⓘ, фіолетова частина шкали - ще не записані зміни. Після цього кроку перевірка вимкнеться."},
    ]},
]
TOUR_ADVANCED = [
    {"title": u"Файли", "do": u"Огляньте список файлів", "target": u"files", "side": u"right", "wait": None,
     "text": u"Активний файл і АР-лінки - ті, у назві яких є «AR». «+ / −» згортає групу."},
    {"title": u"Параметри й схеми", "close": [u"picker"], "steps": [
        {"title": u"Окремі параметри", "do": u"Огляньте список параметрів", "target": u"params_list",
         "side": u"right", "wait": None,
         "text": u"Кожен позначений параметр - окремий рядок матриці. Чим менше рядків, тим швидше й наочніше."},
        {"title": u"Усі одразу", "do": u"Огляньте галочку групи", "target": u"params_all", "side": u"right",
         "wait": None,
         "text": u"Галочка в заголовку обирає або знімає всю групу. Проміжний стан - обрано лише частину."},
        {"title": u"Додаткові параметри", "do": u"Додайте параметр зі списку", "target": u"add_param",
         "side": u"right",
         "tasks": [(u"picker", u"Натисніть «+ Додати параметр»"),
                   (u"param_ticked", u"Поставте галочку біля будь-якого параметра у віконці"),
                   (u"param_added", u"Натисніть «Застосувати» внизу цього ж віконця")],
         "text": u"Тут доступні всі параметри кімнат проєкту. Доданий параметр з'явиться в списку, "
                 u"а на планах - після загального «Застосувати»."},
        {"title": u"Схеми площ", "do": u"Огляньте схеми площ", "target": u"schemes", "side": u"right",
         "wait": None,
         "text": u"Схеми обираються так само, як параметри. «Загальна площа будинку» і «Площа забудови» "
                 u"потрібні генератору ТЕП - лишайте їх увімкненими."},
    ]},
    {"title": u"Застосувати", "do": u"Натисніть «Застосувати»", "target": u"apply", "target_done": u"layout",
     "side": u"right", "wait": u"applied",
     "text": u"Плани перебудуються за вибором у лівій панелі - на полотні з'явиться рядок доданого параметра."},
    {"title": u"Підказки", "do": u"Натисніть «/» або клавішу /", "target": u"help", "side": u"left",
     "wait": u"help", "close": [u"help"],
     "text": u"Тут зібрані гарячі клавіші. Підказку до будь-якої кнопки видно при наведенні курсора."},
    {"title": u"Меню «…»", "close": [u"menu", u"view"], "steps": [
        {"title": u"Відкрити меню", "do": u"Натисніть «…»", "target": u"layout", "accent": u"menu",
         "side": u"inside-left", "wait": u"menu",
         "text": u"У меню - налаштування вигляду планів. Далі спробуємо кожне; після цієї частини туру "
                 u"вигляд повернеться, як був."},
        {"title": u"Вмістити", "do": u"Натисніть «Вмістити»", "target": u"layout", "accent": u"chip:FitButton",
         "side": u"inside-left", "wait": u"fit",
         "text": u"Плани масштабуються так, щоб усі вмістилися у вікні."},
        {"title": u"Орієнтація", "do": u"Натисніть «Орієнтація»", "target": u"layout",
         "accent": u"chip:OrientButton", "side": u"inside-left", "wait": u"orient",
         "text": u"Поверхи й параметри міняються місцями: поверхи стовпчиком або рядком."},
        {"title": u"Текст параметрів", "do": u"Натисніть «Текст параметрів»", "target": u"layout",
         "accent": u"chip:DetailsButton", "side": u"inside-left", "wait": u"details",
         "text": u"Значення параметрів з'являються текстом у кімнатах, де вміщуються. Чим ближче план, "
                 u"тим більше підписів."},
        {"title": u"Стіни", "do": u"Натисніть «Стіни»", "target": u"layout", "accent": u"chip:WallsChip",
         "side": u"inside-left", "wait": u"walls",
         "text": u"Стіни й колони ховаються - плани стають легшими для очей."},
        {"title": u"Незаповнені", "do": u"Натисніть «Незаповнені»", "target": u"layout",
         "accent": u"chip:EmptyChip", "side": u"inside-left", "wait": u"empty",
         "text": u"Ховаються кімнати з порожнім параметром рядка."},
        {"title": u"Заповнені", "do": u"Натисніть «Заповнені»", "target": u"layout",
         "accent": u"chip:FilledChip", "side": u"inside-left", "wait": u"filled",
         "text": u"Ховаються заповнені - лишаються лише кімнати, які треба доповнити."},
    ]},
    {"title": u"Правий клік на плані", "steps": [
        {"title": u"Спершу - зміна", "do": u"Оберіть кімнату й змініть параметр у картці",
         "target": u"layout+card", "side": u"inside-left", "wait": u"edit",
         "text": u"Контекстне меню працює з незаписаними змінами - тож спершу потрібна хоча б одна."},
        {"title": u"Контекстне меню", "do": u"Клацніть правою кнопкою на плані", "target": u"layout",
         "side": u"inside-left", "wait": u"planmenu",
         "text": u"Меню показує, скільки змін ще не записано, і дії з ними."},
        {"title": u"Ізолювати зміни", "do": u"Правий клік → «Ізолювати зміни»", "target": u"layout",
         "side": u"inside-left", "wait": u"isolate",
         "text": u"На планах лишаються лише змінені кімнати. Повторне «Ізолювати зміни» повертає все."},
        {"title": u"Повернути всі зміни", "do": u"Правий клік → «Повернути всі зміни»", "target": u"layout",
         "target_done": u"toast", "side": u"inside-left", "wait": u"revert",
         "text": u"Незаписані зміни скасовуються, кімнати повертають попередні кольори. "
                 u"Якщо передумали - «Відмінити» на плашці внизу."},
    ]},
    {"title": u"Оновити", "do": u"Натисніть «Оновити»", "target": u"refresh", "accent_done": u"info",
     "side": u"bottom", "wait": u"refresh",
     "text": u"Після змін у Revit оновлення перечитує активний файл і перебудовує лише змінене. "
             u"Лінки не перечитуються - для них перезапустіть вікно."},
    {"title": u"Лінки", "when": u"links", "do": u"Додайте лінк у розкладку", "target": u"files+apply",
     "target_done": u"layout", "side": u"right", "done_if": u"link_drawn",
     "ordered": True,
     "tasks": [(u"link_ticked", u"Поставте галочку біля лінка у «Файлах»"),
               (u"applied", u"Натисніть «Застосувати»")],
     "text": u"Поверхи лінка додадуться в розкладку окремим блоком."},
    {"title": u"Лінки", "when": u"nolinks", "do": u"Огляньте список файлів", "target": u"files",
     "side": u"right", "wait": None,
     "text": u"У моделі немає АР-лінків. Щоб перевірити всю будівлю, завантажте їх у Revit (Insert → Link Revit, "
             u"у назві - «AR») і перезапустіть вікно."},
    {"title": u"Експорт PDF", "close": [u"export"], "steps": [
        {"title": u"Відкрити експорт", "do": u"Натисніть кнопку PDF", "target": u"pdf", "target_done": u"export",
         "side": u"bottom", "wait": u"export",
         "text": u"Експорт зберігає поточні плани в PDF."},
        {"title": u"Вікно експорту", "do": u"Огляньте вікно експорту", "target": u"export",
         "side": u"inside-left", "wait": None,
         "text": u"Ліворуч - прев'ю аркушів у тому вигляді, як вони будуть у PDF. Праворуч - формат аркуша, "
                 u"папка й назви файлів."},
        {"title": u"Вибір аркушів", "do": u"Клацніть по прев'ю аркуша", "target": u"export_cards",
         "side": u"right", "wait": u"export_card",
         "text": u"Клік ставить або знімає файл з експорту. Повторний клік повертає вибір."},
        {"title": u"Тип експорту", "when": u"export_multi", "do": u"Оберіть тип експорту",
         "target": u"export_mode", "side": u"left", "wait": u"export_mode",
         "text": u"Кілька файлів можна зберегти окремими PDF, сторінками одного PDF або на одному аркуші."},
        {"title": u"Формат", "do": u"Задайте формат аркуша", "target": u"export_format", "side": u"left",
         "tasks": [(u"export_format", u"Оберіть формат аркуша зі списку"),
                   (u"export_orient", u"Перемкніть орієнтацію кнопкою праворуч")],
         "text": u"Можна обрати стандартний формат або вписати свої розміри. Прев'ю перебудується одразу."},
        {"title": u"Збереження", "do": u"Натисніть «Зберегти»", "target": u"export_save",
         "target_done": u"toast", "side": u"left", "wait": u"exported",
         "text": u"PDF збережеться в обрану папку. На плашці «PDF збережено» є кнопка «Відкрити папку». "},
    ]},
]
# ── Експорт PDF ─────────────────────────────────────────────

# ── експорт PDF ────────────────────────────────────────────────
PAGE_FORMATS = [u"A4", u"A3", u"A2", u"A1", u"A0"]
PAGE_SIZES = {
    u"A4": (297.0, 210.0),
    u"A3": (420.0, 297.0),
    u"A2": (594.0, 420.0),
    u"A1": (841.0, 594.0),
    u"A0": (1189.0, 841.0),
}
EXPORT_DEFAULT_FORMAT = u"A3"
EXPORT_SUFFIX     = u"Перевірка ТЕПів"
EXPORT_HEADERS    = True
PDF_MARGIN_MM     = 5.0
PDF_TITLE_MM      = 4.0
PDF_CHIP_MM       = 2.6
PDF_HEADER_MM     = 2.0
PDF_FONT          = u"Tahoma"
PDF_ROOM_STROKE_MM = 0.1
PDF_TITLE_RGBA    = (0.09, 0.09, 0.10, 1.0)
PDF_HEADER_RGBA   = (0.35, 0.35, 0.38, 1.0)
PDF_CHIP_FILL     = (0.427, 0.365, 0.984, 0.15)
PDF_CHIP_TEXT     = (0.341, 0.247, 0.522, 1.0)
PDF_WALL_RGBA     = (0.23, 0.23, 0.25, 1.0)
EXPORT_CARD_W       = 200.0
EXPORT_PREVIEW_W    = 186.0
EXPORT_PREVIEW_SCALE = 2.0
EXPORT_PREPARING  = u"Готуємо експорт PDF"
EXPORT_RUNNING    = u"Зберігаємо PDF…"
EXPORT_DONE       = u"PDF збережено: {}"
EXPORT_FAIL       = u"Не вдалося зберегти PDF: {}"
EXPORT_NONE       = u"Оберіть хоча б один файл."
EXPORT_BAD_FOLDER = u"Такої папки немає: {}"
EXPORT_NOTHING    = u"Немає що експортувати: оберіть на головному екрані файли і параметри."
EXPORT_COUNT      = u"Обрано {} з {} файлів"
EXPORT_CARD_RADIUS    = 8.0
EXPORT_CARD_PAD       = 7.0
EXPORT_DOT_D          = 20.0
EXPORT_DOT_INSET      = 1.0
EXPORT_NOTCH_GAP      = 4.0
EXPORT_NOTCH_SHOULDER = 6.0
EXPORT_NOTCH_MS       = 200
EXPORT_DOT_MS         = 200
EXPORT_DOT_FROM       = 0.0
EXPORT_CHECK_MS       = 180
EXPORT_BLUR_PX        = 14.0
EXPORT_OPEN_DELAY_MS  = 140
EXPORT_STAGGER_MS     = 50
EXPORT_FORMATS        = [u"custom", u"A4", u"A3", u"A2", u"A1", u"A0"]
EXPORT_FORMAT_NAMES   = {u"custom": u"Власний"}
EXPORT_FORMAT_HINT    = u"Оберіть формат"
EXPORT_SELECT_MS       = 150      # список форматів: поява
EXPORT_SELECT_CLOSE_MS = 100      # зникнення після вибору
EXPORT_SELECT_FROM     = 0.96     # з якого масштабу з'являється
EXPORT_HIGHLIGHT_MS    = 150      # підсвітка переїжджає між рядками
EXPORT_TICK            = u"M2,7.5 L5.5,11 L12,3.5"     # галочка обраного формату (14×14)
EXPORT_TICK_LEN        = 14.9
EXPORT_TICK_PX         = 1.6
EXPORT_TICK_DELAY_MS   = 60
EXPORT_TICK_DRAW_MS    = 250
EXPORT_PAGE_MAX_MM    = 5000.0
EXPORT_FIELD_MS       = 160
EXPORT_PREVIEW_DELAY  = 250
EXPORT_DIALOG_W       = 820.0
EXPORT_DIALOG_H       = 700.0
EXPORT_DIALOG_MIN     = (760.0, 560.0)
EXPORT_NO_FORMAT      = u"Оберіть формат аркуша."
EXPORT_BAD_SIZE       = u"Вкажіть ширину й висоту аркуша - додатні числа, мм."
SCROLL_FADE_PX        = 24.0
EXPORT_ORIENT_ICON    = (20.0, 13.0)
EXPORT_ORIENT_MS      = 200
EXPORT_CARD_GROW_MS   = 200
EXPORT_BAD_FOLDER_TITLE = u"Такої папки немає"
EXPORT_TOAST_BUSY     = u"Зберігаємо PDF… {}%"
EXPORT_TOAST_DONE     = u"PDF збережено"
EXPORT_TOAST_FAIL     = u"Не вдалося зберегти PDF"
EXPORT_TOAST_FILES    = u"{} файлів"
EXPORT_TOAST_IN       = u"{} файлів у папці «{}»"
EXPORT_TOAST_OPEN     = u"Відкрити папку"
EXPORT_TOAST_MS       = 4000     # скільки висить повідомлення «збережено»
EXPORT_TOAST_FAIL_MS  = 6000
PDF_STEP_OPS          = 40
PDF_STREAM_CHARS      = 200000
PDF_SAVE_SHARE        = 0.25
EXPORT_SHEET_TITLE    = u"Перевірка ТЕПів"            # назва аркуша, де всі файли разом
EXPORT_SHEET_CHIP     = u"файлів: {}"
PDF_LEGEND_W          = 100.0    # експлікація: ширина (від 105 до 5 мм від правого краю)
PDF_LEGEND_GAP        = 5.0      # відступ між планами й експлікацією
LEGEND_TITLE          = u"Експлікація"
LEGEND_PARAMS         = u"Кімнатні параметри"
LEGEND_SCHEMES        = u"Схеми"
LEGEND_EMPTY          = u"порожньо"
LEGEND_COEF_OK        = u"коректний розрахунок"
LEGEND_COEF_BAD       = u"некоректний розрахунок"
LEGEND_SWATCH_MM      = (4.0, 2.6)
LEGEND_TEXT_GAP_MM    = 1.5
LEGEND_STYLE = {
    u"title": (3.2, True, 2.5),
    u"group": (2.6, True, 1.6),
    u"row":   (2.2, True, 1.4),
    u"entry": (2.0, False, 1.0),
}
LEGEND_BEFORE      = {u"row": 1.2}
LEGEND_COL_GAP_MM  = 6.0
LEGEND_COL_MAX_MM  = 60.0
EXPORT_FLY_MS      = 340            # кнопка PDF летить і розгортається у вікно експорту
EXPORT_FLY_FADE_MS = 120            # вікно проявляється на місці «долетілої» кнопки
PDF_ICON = (u"M2,4.5 V1.5 Q2,0.5 3,0.5 H6.5 L9,3 V4.5 M2,8.5 V10.5 Q2,11.5 3,11.5 H6 "
            u"M1.5,4.5 H7.5 Q8.5,4.5 8.5,5.5 V7.5 Q8.5,8.5 7.5,8.5 H1.5 Q0.5,8.5 0.5,7.5 V5.5 Q0.5,4.5 1.5,4.5 Z "
            u"M10.5,6 V11.5 M9,10 L10.5,11.5 L12,10")

# ── експорт PDF: допоміжне ─────────────────────────────────────
_BAD_FILE_CHARS = re.compile(u'[\\\\/:*?"<>|]')
PT_PER_MM = 72.0 / 25.4

# ── Діагностика ─────────────────────────────────────────────
STALL_METHOD_MS = 15        # метод довший за це - друкується
PROBE_STATE_S = 3.0         # скільки секунд міряти кожен варіант
LAG_FRAME_MS = 40         # кадр, довший за це, вважаємо повільним
LAG_ARM_S    = 1.5        # скільки ще міряти після останнього руху миші / колеса / клавіші
LAG_LINES    = 30         # скільки повільних кадрів друкувати за раз
PROBE_DISPATCH_MS = 5000  # скільки міряє F6
PROBE_TREE_S = 2.0        # скільки секунд міряти кожен варіант у пошуку по дереву (F8)
PROBE_TREE_MAX_S = 240    # пошук сам зупиняється, якщо триває довше

# ── Ліва панель ─────────────────────────────────────────────
TREE_FOLD_MS       = 200            # згортання груп меню
TREE_BODY_MARGIN   = Thickness(8, 2, 0, 10)      # як у стилі TreeBody
TREE_BODY_FOLDED   = Thickness(8, 0, 0, 0)

# ── Запис у Revit ───────────────────────────────────────────
WRITE_TEXT        = (u"Буде змінено значень - {} у {} кімнатах\n"
                     u"У файлі «{}».\n"
                     u"\n"
                     u"Після запису зміни можна скасувати в Revit (Ctrl+Z).")
WRITE_TRANSACTION = u"AVR: зміни параметрів кімнат"
WRITE_DONE        = u"Зміни записано"
WRITE_PARTIAL     = u"Записано: {} · не вдалося: {}\n{}"
WRITE_FAIL        = u"Не вдалося записати зміни"
WRITE_FAIL_MS     = 8000
WRITE_DIALOG_MS   = 180
WRITE_DIM_CONFIRM  = 0.6            # затемнення під вікном підтвердження
WRITE_FAKE_TO      = 0.85
WRITE_FINISH_MS    = 500            # рамка добігає до 100%
WRITE_DONE_HOLD_MS = 1200           # «Дані перенесено» тримається перед закриттям
WRITE_TICKS        = ((u"WriteTick1", 17.0), (u"WriteTick2", 14.0))   # довжини галочок
WRITE_EXPAND_MS    = 300            # плашка розгортається з кнопки «Так» на весь ряд
WRITE_FAKE_MS      = 1000           # рамка до ~85% (ease-in-out), поки Revit пише
WRITE_MIN_MS       = 500            # навіть швидкий запис показує завантаження щонайменше стільки
WRITE_PULSE_MS     = 900            # пульсація світіння навколо рамки
WRITE_PROGRESS_AFTER_MS = 500

# ── Сповіщення ──────────────────────────────────────────────
REVERT_TOAST       = u"Зміни повернуто"
REVERT_TOAST_TEXT  = u"Значень повернуто як у Revit: {}"
REVERT_TOAST_MS    = 6000           # удвічі довше - щоб устигнути відмінити
REVERT_UNDO        = u"Відмінити"
UNDO_TOAST         = u"Зміни відновлено"
UNDO_TOAST_TEXT    = u"Значень відновлено: {}"
UNDO_TOAST_MS      = 3000
REVERT_ICON = (u"M6.5,2.5 L3,6 L6.5,9.5 M3.5,6 H10.5 A3,3 0 0 1 10.5,12 H9.5 "
               u"M6.5,12 L6.51,12 M3.8,12 L3.81,12")        # стрілка назад і крапки
TOAST_W               = 356.0
TOAST_ANIM_MS         = 200
TOAST_SHIFT_PX        = 12.0
TOAST_BG           = u"#1E1E21"     # усі сповіщення - темні
TOAST_BORDER       = u"#2C2C30"
TOAST_RADIUS       = 12.0
TOAST_ICON_D       = 20.0           # діаметр кружечка
TOAST_RING_PX      = 2.0
TOAST_RING_IDLE    = u"#E4E4E7"     # колір дуги, поки крутиться
TOAST_ARC          = 0.72           # частка кола, яку займає дуга спінера
TOAST_SPIN_MS      = 800            # один оберт
TOAST_CLOSE_MS     = 260            # дуга замикається в коло
TOAST_FILL_MS      = 300            # заливка з середини
TOAST_FILL_POP     = 0.6            # сила «пружинки» заливки
TOAST_CHECK_MS     = 180            # галочка малюється
TOAST_GROW_MS      = 200            # «збережено» виростає з «зберігаємо»
TOAST_TONES        = {u"done": u"#22C55E", u"fail": u"#EF4444"}
TOAST_MARKS        = {u"done": (u"M6,10.5 L8.6,13 L14,7.2", 11.6),       # контур і його довжина
                      u"fail": (u"M10,5.5 V11 M10,14.5 V14.51", 6.0)}
TOAST_MARK_PX      = 2.2
TOAST_MARK_COLOR   = u"#18181B"     # галочка темна - як на чекбоксах
TOAST_ACTION_BG    = u"#6D5DFB"     # кнопка «Відкрити папку»
TOAST_ACTION_HOVER = u"#8577FC"
TOAST_ACTION_TEXT  = u"#18181B"
TOAST_LINE_COLOR   = u"#6D5DFB"     # лінія відліку внизу
TOAST_LINE_PX      = 2.0

# ── Меню плану та ізоляція ──────────────────────────────────
ISO_ANIM_MS        = 200            # ізоляція змін: зникнення / повернення
PLAN_MENU_W        = 220.0
PLAN_MENU_MS       = 220            # меню: масштаб від курсора
PLAN_MENU_FADE_MS  = 100            # прозорість самої рамки
PLAN_MENU_FROM     = 0.9
MENU_ROW_STAGGER_MS = 33            # рядки заходять по черзі
MENU_ROW_MS        = 300
MENU_ROW_SHIFT     = 8.0            # справа на 8 px
MENU_ROW_BLUR      = 4.0
MENU_HL_MS         = 200            # плашка під пунктом / рядком таблиці
MENU_HL_COLOR      = u"#1AFFFFFF"
MENU_CHECK_MS      = 300            # галочка домальовується / стирається
MENU_HOLD_MS       = 250            # меню тримається, щоб було видно зміну галочки
PLAN_MENU_HEAD     = u"Незаписаних змін: {}"
PLAN_MENU_NONE     = u"Змін поки немає"
PLAN_MENU_INFO     = (u"Кожна змінена пара «кімната × параметр» - одна зміна. "
                      u"3 кімнати з новим значенням одного параметра - це 3 зміни. "
                      u"Якщо повернути значення, яке було в Revit, зміна зникає. "
                      u"Зміни ще не записані в Revit.")
PLAN_MENU_ISOLATE  = u"Ізолювати зміни"
PLAN_MENU_REVERT   = u"Повернути всі зміни"
MENU_ANIM_MS     = 220
MENU_STAGGER_MS  = 40
MENU_SHIFT_PX    = 8.0
MENU_COLLAPSE_S  = 4
ISO_SCALE_X = 0.78
ISO_SKEW_Y = -18.0
ISO_DEPTH = (-6.6, -3.0)
ISO_STEPS = 16
ISO_RADIUS      = 12.0
ISO_EDGE_STROKE = u"#3A3A3E"

# ── Картка деталей і редагування ────────────────────────────
DETAIL_ANIM_MS      = 260
DETAIL_COLLAPSE_S   = 4
DETAIL_SHAPE_PAD_PX = 24.0
DETAIL_FONT_PX      = 11.0
DETAIL_VALUE_GAP_PX = 8.0
DETAIL_DIFFERENT    = u"різні"
DETAIL_KIND         = {"room": u"Кімната", "area": u"Область"}
DETAIL_MIXED        = u"Різне"
DETAIL_TABLE_RADIUS = 8.0
DETAIL_CELL_PAD_X   = 8.0
DETAIL_CELL_PAD_Y   = 5.0
DETAIL_LABEL_MAX_W  = 160.0
DETAIL_DOT_PX       = 6.0
DETAIL_TONES = {
    STATE_TEXT[EMPTY]:      (u"#F59E0B", u"#FBBF24"),
    STATE_TEXT[MISSING]:    (u"#EF4444", u"#F87171"),
    STATE_TEXT[WRONG_GUID]: (u"#6D5DFB", u"#A99BFF"),
    DETAIL_DIFFERENT:       (u"#55555A", u"#A8A8B0"),
    WRONG_GUID_EMPTY:       (u"#6D5DFB", u"#A99BFF"),
}
EDIT_PICKER_MIN_W = 220.0
EDIT_PICKER_MAX_H = 260.0
EDIT_PICKER_MS    = 150
EDIT_PICKER_HINT  = u"Пошук або нове значення…"
EDIT_NEW_VALUE    = u"Нове значення «{}»"
EDIT_TIP          = u"Змінено - ще не записано в Revit"
EDIT_TIP_WAS      = u"Змінено - ще не записано в Revit. Було: {}"
EDITED_BG         = u"#1F6D5DFB"     # підсвітка зміненого рядка
EDIT_CHEVRON      = u"M0,3.5 L3.5,0 L7,3.5 M0,8.5 L3.5,12 L7,8.5"
EDIT_TICK         = u"M2,7.5 L5.5,11 L12,3.5"
INFO_ICON          = u"M6,5.5 V9 M6,3.3 V3.4"   # «i» в колі 12×12
PLAN_DETAIL_LABEL   = u"#878787"
PLAN_DETAIL_VALUE   = u"#FFFFFF"
PLAN_DETAIL_SHAPE_FILL = u"#4D55555A"
PLAN_DETAIL_SHAPE_LINE = u"#55555A"
INFO_NO_FILES = u"Оберіть файл"
INFO_HINT = [
    (u"kbd", u"Клік"), u" вибрати    ",
    (u"kbd", u"Ctrl"), u" + клік додати    ",
    (u"kbd", u"Shift"), u" + клік прибрати    ",
    (u"kbd", u"/"), u" усі гарячі клавіші",
]
DETAIL_MIN_W_PX = 364.0
DETAIL_ICON_STROKE_PX = 1.0
DETAIL_TAG_FONT_PX   = 11.0
DETAIL_TAG_LINE_PX   = 14.0
DETAIL_TAG_MIN_W_PX  = 16.0
DETAIL_TAG_DELAY_MS  = 80
DETAIL_RESIZE_MS = MENU_ANIM_MS

# ── картка: обрано різні типи елементів - таблиця стає повідомленням ──
MIXED_RESIZE_MS   = 260       # рамка таблиці під висоту повідомлення
MIXED_FILL_MS     = 180       # потім заливається
MIXED_FILL        = u"#0FFFFFFF"

# ── Анімація розкладки ──────────────────────────────────────
LOADING_DELAY_MS  = 250
LOADING_ALL       = u"Розкладаємо всі проєкти"
LOADING_APPLY     = u"Розкладаємо вибране"
GROW_MS           = 500       # плашка «Розкладаємо…» виростає до розміру всієї розкладки
GROW_FROM_PX      = (320.0, 200.0)   # звідки росте, якщо плашки на екрані немає (орієнтація, інші файли)
COLLAPSE_MS       = 500       # плашка збирається в лівий верхній кут і відкриває плани
COLLAPSE_FADE_K   = 0.4       # остання частина збирання - ще й тане (частка від COLLAPSE_MS)
LOADING_MIN_MS    = 450       # плашка «Розкладаємо…» з текстом - не менше стільки, перш ніж почне рости
LABEL_FADE_MS     = 320       # потім проявляються підписи поверхів, параметрів, файлів
CARD_RADIUS_PX    = 12.0      # заокруглення картки на екрані - як у плашки «Розкладаємо…»
DIFF_FADE_MS      = 500       # прибрана колонка тане знизу вгору
DIFF_SWEEP_SOFT   = 0.25      # м'якість краю «градієнта» (частка висоти клітинки)
DIFF_MOVE_MS      = 500       # решта колонок під'їжджає на нові місця
DIFF_FILE_IN_MS   = 500
DIFF_COPY_MS      = 500       # копія сусідньої колонки виїжджає на місце нового параметра
DIFF_CROSS_MS     = 500       # копія перефарбовується в кольори нового параметра
LOADING_HOST      = u"Розкладаємо «{}»"

# ── Скло ────────────────────────────────────────────────────
GLASS_RADIUS    = 10.0
GLASS_PAUSE_MS    = 180
GLASS_SNAP_SCALE  = 0.25      # у якому розмірі знімаємо полотно для скла (менше - швидше й м'якше)
GLASS_SNAP_BLUR   = 24.0      # радіус розмиття знімка; якщо скло надто/замало розмите - міняти тут
GLASS_SNAP_MS     = 150

# ── Анімації тексту й переходів ─────────────────────────────
SEQ_GAP_MS         = 60
SWAP_ANIM_MS    = 200
SWAP_STAGGER_MS = 40
SWAP_BLUR       = 4.0
SWAP_LINE       = 1.2
TEXT_MORPH_MOVE_MS        = 260     # спільні літери переїжджають на нове місце
TEXT_MORPH_IN_MS          = 240     # нові - «вискакують»
TEXT_MORPH_OUT_MS         = 150     # зайві - стискаються й гаснуть (коротше за вхід)
TEXT_MORPH_STAGGER_MS     = 15      # крок між новими літерами
TEXT_MORPH_STAGGER_CAP_MS = 120     # уся черга - не довше за це, навіть для довгого тексту
TEXT_MORPH_POP            = 0.3     # сила «вискакування» (0 - без перебільшення)
SKELETON_MIN_S   = 4.0
SKELETON_FADE_MS = 300
SKELETON_START_DELAY_MS = 250
REBUILD_TEXT      = u"Перебудовуємо плани…"

# ── натискання кнопок ──
PRESS_SCALE       = 0.96      # кнопка трохи «втискається», поки її тримають
PRESS_MS          = 90
RELEASE_MS        = 160
RESTORE_ANIM_MS = 200
REFRESH_TEXT    = u"Оновлюємо дані активного файлу"
REFRESH_FAIL    = u"Не вдалося оновити дані:\n{}"
REFRESH_ANIM_MS = 250
REFRESH_SLICE_MS = 60               # «Оновити»: порція перефарбування - довша, крапки ~15 кадрів/с, зате швидше
REFRESH_MIN_MS  = 400
STEP_SLICE_MS     = 12
_TEXT_CACHE = {}
_MORPH_WIDTHS = {}                  # ширини літер: (літера, шрифт) → px
_MORPH_LINES = {}                   # висота рядка: шрифт → px

# ── Плани: розміри, кольори, мітки ──────────────────────────
CULL_MARGIN       = 0.5
TAG_LOD_PX_PER_M  = 3.0
TAG_PREFETCH_K    = 0.6             # мітки починають готуватись у фоні трохи раніше, ніж стануть видні (0.6 від порогу)
VALUE_SELECT_ALPHA = u"B3"
PLAN_AREA_SELECTED = u"#355C45"
PX_PER_M        = 12.0
PLAN_GAP_PX     = 40.0
ROW_LABEL_W     = 190.0
FILE_TITLE_H    = 40.0
LEVEL_TITLE_H   = 24.0
ZOOM_STEP       = 1.15
ZOOM_MIN, ZOOM_MAX = 0.05, 20.0
FIT_MARGIN_PX   = 24.0
ROOM_STROKE_PX  = 0.8
TAG_DOT_PX    = 4.0
TAG_HIT_PX    = 12.0
TAG_PILL_H    = 24.0
TAG_TEXT_H    = 16.0
TAG_FONT_PX   = 12.0
TAG_ANIM_MS   = 160
TAG_PAD_PX    = 8.0
PLAN_TAG_DOT    = u"#55555A"
PLAN_ROOM_EMPTY          = u"#4D55555A"
PLAN_ROOM_EMPTY_SELECTED = u"#80A8A8B0"
VALUE_FILL_ALPHA = u"4D"
VALUE_PALETTE = [
    u"#9B74FF", u"#B6F12A", u"#F67898", u"#8C6CB9", u"#0ED9B3",
    u"#C9ADFF", u"#DAF68E", u"#FDB0BF", u"#D8C8E6", u"#97E9D4",
    u"#DCCBFF", u"#688822", u"#8D4859", u"#5F3FA0", u"#217B66",
    u"#7D5EC7", u"#E8F9B6", u"#FECBD4", u"#B19AD1", u"#BDF0E2",
    u"#B38FFF", u"#8FBA27", u"#BE6177", u"#1EA88A", u"#C9F462",
    u"#FA94AA", u"#6BE1C4",
]
VALUE_EXTRA_LIGHTNESS  = [0.62, 0.48, 0.72, 0.55]
VALUE_EXTRA_SATURATION = 0.65
CHECK_OK_COLOR     = u"0B9657"
CHECK_BAD_COLOR    = u"FD6662"
CHECK_FILL_ALPHA   = u"26"
CHECK_SELECT_ALPHA = u"66"
PLAN_ROOM_FILL     = u"#23262E"
PLAN_ROOM_STROKE   = u"#6A7080"
PLAN_AREA_FILL     = u"#1F2A24"
PLAN_AREA_STROKE   = u"#5F8A6E"
PLAN_WALL_FILL     = u"#A8A8B0"
PLAN_TEXT          = u"#B0B0B5"
PLAN_FILE_TEXT     = u"#FFFFFF"
PLAN_TAG_TEXT      = u"#181818"
PLAN_GRID_LINE   = u"#232326"
GRID_STEP_M      = 1.0
GRID_MIN_PX      = 20.0
GRID_MULTIPLIERS = [1, 2, 5, 10, 20, 50, 100, 200, 500]
EMPTY_FRAME_PAD   = 32.0           # від стартового блоку до краю темного прямокутника (px плану)
EMPTY_GUIDE_PX    = 1.5            # товщина напрямних - трохи товща за сітку (px екрана)
EMPTY_CORNER_PX   = 2.0            # товщина хрестиків у кутах
EMPTY_CORNER_ARM  = 8.0            # довжина «рук» хрестика від кута
EMPTY_GUIDE_FAR   = 1000000.0      # лінії тягнуться далеко за межі вікна
EMPTY_HOST_NO_DATA = u"У відкритій моделі немає ні кімнат, ні Area - перевіряти нічого. Оберіть лінки зліва."
TAG_SLICE_MS      = 4
RENDER_SLICE_MS = 12

# ── Інтерфейс: вікно, кнопки, іконки, підказки ──────────────
TOOL_RADIUS     = 4.0
OVERLAY_GAP_PX      = 24.0
SHORTCUTS = [
    (u"Вибрати кімнату / Area",  [u"Клік"]),
    (u"Додати до вибору",        [u"Ctrl", u"Клік"]),
    (u"Прибрати з вибору",       [u"Shift", u"Клік"]),
    (u"Вибрати рамкою",          [u"Затиснути ЛКМ"]),
    (u"Зняти вибір",             [u"Клік по порожньому"]),
    (u"Зсув плану",              [u"Затиснути колесо"]),
    (u"Масштаб",                 [u"Колесо"]),
    (u"Гарячі клавіші",          [u"/"]),
    (u"Закрити довідку",         [u"Esc"]),
    (u"Тур програмою",           [u"*"]),
    (u"Крок туру вперед / назад", [u"→", u"←"]),
]
HELP_GAP_PX = 8.0
DRAG_THRESHOLD_PX = 3.0
LEFT_MIN_W_PX   = 340.0
TIP_GAP_PX = 4.0

# ── іконки: один розмір по всьому вікну (щільний інтерфейс - 16 px, як у таблицях і панелях інструментів) ──
ICON_PX    = 16.0
ICON_GRIDS = (10.0, 12.0)           # іконки в XAML намальовані в цих сітках - збільшуємо до ICON_PX

# ── кнопки: усі розміри - від одного числа py (правило «py → px, іконка = 1lh») ──
BUTTON_PY_EM  = 0.7               # відступ зверху й знизу - частка розміру шрифту; компактніше - 0.7
BUTTON_CAP_EM = 0.727               # висота великої літери Tahoma - частка розміру шрифту
BUTTON_GAP_PX = 8.0                 # між іконкою й текстом
BUTTON_STYLES = ("ToolButton", "EmptyButton", "EmptyButtonOutline", "ApplyChangesButton",
                 "ApplyChangesButtonLarge", "AddButton", "LinkButton", "FilterChip")
TIP_DELAY_MS = 400
TIP_FADE_MS  = 120
FULL_TOL_PX = 8.0
TIP_SIDES = {
    PlacementMode.Bottom: "bottom",
    PlacementMode.Top:    "top",
    PlacementMode.Left:   "left",
    PlacementMode.Right:  "right",
}


# ════════════════════════════════════════════════════════════
# 06. ФУНКЦІЇ
# ════════════════════════════════════════════════════════════


# ── Utilities: текст і числа ────────────────────────────────


def file_steam(name):
    stem = (name or u"").split(u" : ")[0].strip()
    if stem.lower().endswith(u".rvt"):
        stem = stem[:-4]
    return stem


def is_ignored_file(name):
    stem = file_steam(name)
    return any(stem.endswith(suffix) for suffix in IGNORED_FILE_SUFFIXES)


def normalize_roman(token):
    return u"".join(_CYR_TO_LAT.get(ch, ch) for ch in token)


def roman_to_int(token):
    total = 0
    prev = 0
    for ch in reversed(token):
        value = _ROMAN_VALUES[ch]
        if value < prev:
            total -= value
        else:
            total += value
            prev = value
    return total


def is_roman_token(part,prev_sep, is_first):
    if not (is_first or prev_sep.endswith(u".")):
        return False
    if part != part.upper():
        return False
    return bool(_ROMAN_RE.match(normalize_roman(part)))


def split_number(text):
    parts = _TOKEN_RE.split(text or u"")
    tokens = []
    prev_sep = u""
    for index, part in enumerate(parts):
        if not part:
            continue
        if index % 2 == 0:
            tokens.append((u"sep",part))
            prev_sep = part
            continue
        if part.isdigit():
            tokens.append((u"num",part))
        elif is_roman_token(part, prev_sep, not tokens):
            tokens.append((u"roman",part))
        else:
            tokens.append((u"text", part))
        prev_sep = u""
    return tokens


def natural_key(text):
    key = []
    for kind, value in split_number(text):
        if kind == u"num":
            key.append((0, int(value)))
        elif kind == u"roman":
            key.append((1, roman_to_int(normalize_roman(value))))
        else:
            key.append((2, value.lower()))
    return key


def normalize_number(text):
    return u"".join(normalize_roman(v) if k == u"roman" else v for k, v in split_number(text))


def read_number(element,name):
    param=get_parameter(element,name)
    if param is None or not param.HasValue:
        return None
    st = param.StorageType
    if st == StorageType.Double:
        value = param.AsDouble()
        return to_square_meters(value) if is_area_param(param) else value
    if st == StorageType.Integer:
        return float(param.AsInteger())
    if st == StorageType.String:
        text = (param.AsString() or u"").strip().replace(u",", u".")
        try:
            return float(text)
        except ValueError:
            return None
    return None


def value_decimals(value, most=3):
    for d in range(most + 1):
        if abs(value - round(value, d)) < 1e-6:
            return d
    return most


def explain_value (what, value, allowed):
    if not value:
        return u"{}: порожньо".format(what)
    if value.strip() in allowed:
        return u"{}: зайві пробіли «{}»".format(what, value)
    return u"{}: невідоме значення «{}»".format(what, value)


def fmt(value,decimals=2):
    if value is None:
        return u"-"
    return u"{:.{}f}".format(value,decimals)


def file_kind(entry):
    if not entry["is_link"]:
        return u"активний"
    if entry["instances"] > 1:
        return u"лінк ×{}".format(entry["instances"])
    return u"лінк"


def make_collection(items):
    collection = ObservableCollection[object]()
    for item in items:
        collection.Add(item)
    return collection


def common_value(values):
    values = list(values)
    if not values:
        return u"-"
    return values[0] if all(v == values[0] for v in values) else DETAIL_DIFFERENT


# ── Revit Data: документи, кімнати, параметри ───────────────


def param_source(param):
    if param.IsShared:
        return SRC_SHARED
    bip = getattr(param.Definition, "BuiltInParameter", BuiltInParameter.INVALID)
    if bip != BuiltInParameter.INVALID:
        return SRC_BUILTIN
    return SRC_PROJECT


def room_status(room):
    if room.Location is None:
        return STATUS_NOT_PLACED
    if room.Area <= 0:
        return STATUS_NOT_ENCLOSED
    return STATUS_OK


def get_parameter(element,name):
    bip = PARAM_SOURCES.get(name)
    if bip is not None:
        return element.get_Parameter(bip)
    return element.LookupParameter(name)


def param_text(param):
    if param is None or not param.HasValue:
        return u""
    if param.StorageType == StorageType.String:
        value = param.AsString() or u""
    else:
        value = param.AsValueString() or u""
    return value.strip()


def read_param_state(element,name):
    param = get_parameter(element,name)
    if param is None:
        if name in PARAM_SOURCES:
            alt = element.LookupParameter(name)
            if alt is not None:
                return WRONG_GUID, param_text(alt)
        return MISSING, u""
    value = param_text(param)
    if not value:
        return EMPTY, u""
    return FILLED, value


def write_param(element, name, value):
    if element is None:
        return u"кімнату не знайдено"
    param = get_parameter(element, name)
    if param is None and name in PARAM_SOURCES:
        param = element.LookupParameter(name)               # параметр з іншим GUID
    if param is None:
        return u"немає параметра"
    if param.IsReadOnly:
        return u"параметр лише для читання"
    st = param.StorageType
    if st == StorageType.String:
        ok = param.Set(value)
    elif not value:
        return u"порожнє значення можна записати лише в текстовий параметр"
    elif st == StorageType.Integer:
        try:
            ok = param.Set(int(value.strip()))
        except ValueError:
            ok = param.SetValueString(value)
    elif st == StorageType.Double:
        ok = param.SetValueString(value)
    else:
        return u"тип параметра не підтримується"
    return None if ok else u"Revit не прийняв значення «{}»".format(value)


def is_area_param(param):
    try:
        return param.Definition.GetDataType() == SpecTypeId.Area
    except (NameError, AttributeError):
        return param.Definition.ParameterType == ParameterType.Area


def _doc_key(doc):
    return doc.PathName or doc.Title


def option_name(element):
    option = element.DesignOption
    return option.Name if option else ROOMING_MAIN_MODEL


def read_raw_text(element,name):
    param=get_parameter(element,name)
    if param is None or not param.HasValue:
        return None
    if param.StorageType == StorageType.String:
        return param.AsString()
    return param.AsValueString()


def read_flag(element,name):
    param=get_parameter(element,name)
    if param is None or not param.HasValue:
        return False
    return bool(param.AsInteger())


def element_lable(element):
    parts = []
    try:
        parts.append(element.Name)
    except Exception:
        pass
    symbol = getattr(element, "Symbol", None)
    if symbol is not None:
        parts.append(symbol.FamilyName)
    return u",".join(p for p in parts if p)


def is_required_link(name):
    return bool(_LINK_TOKEN_RE.search(file_steam(name or u"")))


def collect_documents (host_doc):
    entries = [{"doc": host_doc, "title": host_doc.Title, "is_link": False, "instances": 1, "transform": Transform.Identity}]
    unloaded = set()
    seen = {}
    links = FilteredElementCollector(host_doc).OfClass(RevitLinkInstance).ToElements()
    for link in links:
        link_doc = link.GetLinkDocument()
        name = link_doc.Title if link_doc is not None else link.Name
        if is_ignored_file(name):
            continue
        if not is_required_link(name):                     # лише АР-лінки: інші не читаємо й не кешуємо
            continue
        if link_doc is None:
            unloaded.add(file_steam(link.Name))
            continue
        key = link_doc.PathName or link_doc.Title
        if key in seen:
            seen[key]["instances"] += 1
            continue
        entry = {"doc": link_doc, "title": link_doc.Title, "is_link": True, "instances": 1, "transform": link.GetTotalTransform()}
        seen[key] = entry
        entries.append(entry)
    return entries, sorted(unloaded)


def collect_rooms (document):
    collector = FilteredElementCollector(document)
    collector = collector.OfCategory(BuiltInCategory.OST_Rooms)
    collector = collector.WhereElementIsNotElementType()
    return list (collector.ToElements())


def collect_areas (document):
    collector = FilteredElementCollector(document)
    collector = collector.OfCategory(BuiltInCategory.OST_Areas)
    collector = collector.WhereElementIsNotElementType()
    return list(collector.ToElements())


def collect_scheme_names(document):
    return sorted(s.Name for s in FilteredElementCollector(document).OfClass(AreaScheme))


def room_info(room, param_names):
    name_param = room.get_Parameter(BuiltInParameter.ROOM_NAME)
    level = room.Level
    area_m2 = to_square_meters(room.Area)
    params = {}
    for pname in param_names:
        params[pname] = read_param_state(room, pname)
    coef_check = check_coef_area(room, area_m2)
    return {
        "id":           room.Id,
        "number":       room.Number or u"",
        "name":         (name_param.AsString() if name_param else u"") or u"",
        "level":        level.Name if level else u"(без рівня)",
        "level_id":     room.LevelId,
        "area_m2":      area_m2,
        "status":       room_status(room),
        "params":       params,
        "coef_check":   coef_check,
        "tep":          tep_info(room, coef_check),
    }


def area_info(area, param_names):
    level= area.Level
    scheme = area.AreaScheme
    name_param = area.get_Parameter(BuiltInParameter.ROOM_NAME)
    type_param = area.get_Parameter(BuiltInParameter.AREA_TYPE)
    params = {}
    for pname in param_names:
        params[pname] = read_param_state(area, pname)
    return {
        "id":           area.Id,
        "number":       area.Number or u"",
        "name":         (name_param.AsString() if name_param else u"") or u"",
        "level":        level.Name if level else u"(без рівня)",
        "level_id":     area.LevelId,
        "area_m2":      to_square_meters(area.Area),
        "status":       room_status(area),
        "scheme":       scheme.Name if scheme else u"(без схеми)",
        "area_type":    (type_param.AsValueString() if type_param else None) or u"-",
        "params":       params,
    }


def scheme_area(result, scheme_name):
    for s in result["schemes"]:
        if s["name"] == scheme_name:
            return s["area_m2"]
    return None


def collect_outline_steps(elements, transform, levels, document, outlines):
    for element in elements:
        yield
        loops = spatial_outline(element, transform)
        if not loops:
            continue
        level_id = element.LevelId.ToString()
        real = element.Area * FT_TO_M * FT_TO_M
        drawn = loops_area(loops)
        outlines[element.Id.ToString()] = {
            "level_id": level_id,
            "loops": loops,
            "number": element.Number,
            "mismatch": real > 0.01 and abs(drawn - real) > max(OUTLINE_TOL * real, 0.2),
        }
        if level_id not in levels:
            level = document.GetElement(element.LevelId)
            if level is not None:
                levels[level_id] = {
                    "name": level.Name,
                    "z_m": transform.OfPoint(XYZ(0, 0, level.ProjectElevation)).Z * FT_TO_M,
                    "cut_ft": level.ProjectElevation + PLAN_CUT_HEIGHT_M / FT_TO_M,
                }


def collect_outline(elements, transform, levels, document):
    outlines = {}
    for _ in collect_outline_steps(elements, transform, levels, document, outlines):
        pass
    return outlines


def collect_geometry_steps(entry, out):
    started = time.time()
    document = entry["doc"]
    transform = entry["transform"] if PLAN_IN_HOST_COORDS else Transform.Identity
    levels = {}
    rooms, areas, struct = {}, {}, {}
    for _ in collect_outline_steps(entry["rooms"], transform, levels, document, rooms):
        yield
    for _ in collect_outline_steps(entry["areas"], transform, levels, document, areas):
        yield
    for _ in collect_structure_steps(document, transform, levels, struct):
        yield
    stats = struct["stats"]
    out.update({
        "rooms":     rooms,
        "areas":     areas,
        "structure": struct["structure"],
        "skipped":   stats["skipped"],
        "failed":    stats["failed"],
        "bands":     stats["bands"],
        "levels":    levels,
        "seconds":   time.time() - started,
    })


def collect_geometry(entry):
    out = {}
    for _ in collect_geometry_steps(entry, out):
        pass
    return out


def collect_model_steps(host_doc, result):
    started = time.time()
    _ROOMING.clear()
    entries, unloaded = collect_documents(host_doc)
    yield
    for entry in entries:
        entry["rooms"] = collect_rooms(entry["doc"])
        entry["areas"] = collect_areas(entry["doc"])
        yield
        entry["geometry"] = collect_geometry(entry)
        yield
    result["model"] = finish_model(host_doc, entries, unloaded, started)


def collect_model(host_doc):
    result = {}
    for _ in collect_model_steps(host_doc, result):
        pass
    return result["model"]


def param_cell (state, value):
    if state == FILLED:
        return value
    if state == EMPTY:
        return colored(u"порожньо", COLOR_WARN)
    if state == WRONG_GUID:
        return colored(u"⚠ інший GUID", COLOR_WARN)
    return colored(u"✗ немає", COLOR_ERR)


def area_cell(value):
    return fmt(value) if value is not None else colored(u"-", COLOR_WARN)


def param_chip(catalog, name):
    item = catalog.get(name)
    if not item:
        return u""
    return u" / ".join(sorted(SOURCE_CHIP.get(s, s) for s in item["sources"]))


def area_key(info):
    return info["name"] or info["number"]


def area_value_key(info):
    return u"{:.2f}".format(info["area_m2"])


# ── Rooming: «Квартирографія» і коефіцієнти ─────────────────


def rooming_cache_file(doc):
    try:
        if doc.IsWorkshared:
            path = ModelPathUtils.ConvertModelPathToUserVisiblePath(doc.GetWorksharingCentralModelPath())
        else:
            path = doc.PathName
    except Exception:
        return None, None
    if not path or not os.path.isabs(path):            # від'єднана / не збережена - кешу немає
        return None, None
    name = path.split(u"\\")[-1]
    parts = path.replace(u"\\", u"/").split(u"/")
    if u"01_WIP" in parts:
        folder = os.path.join(u"/".join(parts[:parts.index(u"01_WIP")]),
                              u"00_Resources", u"Scripts", u"_pyavr_cache", u"rooming_cache")
    else:
        folder = os.path.join(u"/".join(parts[:-1]), u"_pyavr_cache", u"rooming_cache")
    return os.path.join(folder, u"rooming_cache.json"), name


def load_rooming(doc):
    path, name = rooming_cache_file(doc)
    options = {}
    if path and os.path.exists(path):
        try:
            with io.open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            options = (data.get(name) or {}) if isinstance(data, dict) else {}
        except Exception:
            options = {}
    return {"options": options, "openings": None}


def rooming_data(doc):
    key = _doc_key(doc)
    if key not in _ROOMING:
        _ROOMING[key] = load_rooming(doc)
    return _ROOMING[key]


def _rough_width_m(element):
    param = element.get_Parameter(BuiltInParameter.FAMILY_ROUGH_WIDTH_PARAM)
    if param is None or not param.HasValue:
        param = element.Symbol.get_Parameter(BuiltInParameter.FAMILY_ROUGH_WIDTH_PARAM)
    if param is None or not param.HasValue:
        return 0.0
    return param.AsDouble() * FT_TO_M


def opening_area_m2(element, window):
    try:
        host_w = element.Host.Width * FT_TO_M
    except Exception:
        return 0.0
    rough = _rough_width_m(element)
    if not window:
        return rough * host_w
    try:
        frame = element.Symbol.LookupParameter(ROOMING_FRAME_PARAM).AsDouble() * FT_TO_M
    except Exception:
        frame = ROOMING_FRAME_M
    return rough * (host_w - frame)


def rooming_openings(doc):
    data = rooming_data(doc)
    if data["openings"] is not None:
        return data["openings"]
    by_room = {}
    phase = list(doc.Phases)[-1]
    for category, window in ((BuiltInCategory.OST_Doors, False), (BuiltInCategory.OST_Windows, True)):
        collector = FilteredElementCollector(doc).OfCategory(category).WhereElementIsNotElementType()
        for el in collector:
            if el.SuperComponent is not None:
                continue
            if window:
                sill = el.get_Parameter(BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM)
                if sill is None or sill.AsDouble() > 0:
                    continue
            try:
                room = el.get_FromRoom(phase)
            except Exception:
                room = None
            if room is None:
                continue
            by_room.setdefault(room.Id.ToString(), []).append((option_name(el), opening_area_m2(el, window)))
    data["openings"] = by_room
    return by_room


def finish_area_m2(room, width_m):
    if not width_m:
        return 0.0
    doc = room.Document
    separation = ElementId(BuiltInCategory.OST_RoomSeparationLines)
    other = 0.0
    for loop in room.GetBoundarySegments(SpatialElementBoundaryOptions()) or []:
        for seg in loop:
            el = doc.GetElement(seg.ElementId)
            if el is None:
                continue
            if el.Category is not None and el.Category.Id == separation:
                other += seg.GetCurve().Length * FT_TO_M
            elif isinstance(el, Wall) and el.WallType.Kind == WallKind.Curtain:
                other += seg.GetCurve().Length * FT_TO_M
    return (room.Perimeter * FT_TO_M - other) * width_m


def rooming_setup(room):
    doc = room.Document
    variant = option_name(room)
    entry = rooming_data(doc)["options"].get(variant)
    if not entry:
        return None
    category = read_raw_text(room, TEP_CATEGORY_PARAM)
    if category in (entry.get("omitted_categories") or []):
        width_mm = 0.0
    elif entry.get("b_section_fn_lr_width_option") and entry.get("building_sections") is not None:
        width_mm = entry["building_sections"].get(read_raw_text(room, TEP_SECTION_PARAM), 0.0)
    else:
        width_mm = entry.get("global_fn_lr_width") or 0.0
    sills_all = sum(a for v, a in rooming_openings(doc).get(room.Id.ToString(), []) if v == variant)
    return {
        "coefs": dict((str(k), float(v)) for k, v in (entry.get("room_types") or {}).items()),
        "finish_m2": finish_area_m2(room, float(width_mm) / 1000.0),
        "sills_m2": sills_all if entry.get("include_sills") else 0.0,
        "sills_all_m2": sills_all,
    }


def check_coef_area (room, area_m2):
    base = {
        "coef": read_number(room, COEF_PARAM),
        "actual": read_number(room, COEF_AREA_PARAM),
        "area_m2": area_m2,
        "setup": rooming_setup(room),
    }
    type_value = read_number(room, TEP_TYPE_PARAM)
    return evaluate_coef(base, int(type_value) if type_value is not None else None)


def coef_mismatch_hint(area, setup, coef, actual, digits):
    tol = 0.5 * 10 ** -digits + COEF_ROUND_SLACK
    finish, sills, sills_all = setup["finish_m2"], setup["sills_m2"], setup["sills_all_m2"]
    tries = []
    if sills_all and not sills:
        tries.append((area - finish + sills_all,
                      u" Схоже, його записано з порогами {} м²: у минулому запуску була ввімкнена "
                      u"«Врахувати площу порогів», а зараз вимкнена.".format(fmt(sills_all))))
    if sills:
        tries.append((area - finish,
                      u" Схоже, його записано без порогів: у минулому запуску «Врахувати площу порогів» "
                      u"була вимкнена."))
    if finish:
        tries.append((area + sills,
                      u" Схоже, його записано без оздоблення: тоді товщину штукатурки ставили 0 "
                      u"(або кімнату виключили за категорією)."))
        if sills_all and not sills:
            tries.append((area + sills_all,
                          u" Схоже, його записано без оздоблення, але з порогами {} м².".format(fmt(sills_all))))
    for value, why in tries:
        if abs(actual - value * coef) <= tol:
            return why
    if actual > (area + sills_all) * coef + tol:
        return (u" Це більше, ніж сама площа кімнати × коефіцієнт - значення записане до того, "
                u"як кімнату зменшили, або вписане вручну.")
    return u" Схоже, кімнату змінили (контур, тип чи категорію) після останнього запуску."


def evaluate_coef(c, room_type):
    own = c.get("coef_param", c["coef"])                # коефіцієнт, що стоїть у самій кімнаті
    result = {"coef": own, "coef_param": own, "actual": c["actual"], "area_m2": c["area_m2"],
              "setup": c["setup"], "expected": None, "diff": None, "reason": u""}
    setup = c["setup"]
    coef = None
    if setup is not None and room_type is not None:
        coef = setup["coefs"].get(str(room_type))
    if coef is None:
        coef = own
    actual = c["actual"]
    if coef is None or actual is None:
        missing = []
        if coef is None:
            missing.append(COEF_PARAM)
        if actual is None:
            missing.append(COEF_AREA_PARAM)
        result["status"] = CHECK_NO_DATA
        result["reason"] = u"немає: " + u", ".join(missing)
        return result
    result["coef"] = coef
    if setup is not None:                               # точно як «Квартирографія»
        net = c["area_m2"] - setup["finish_m2"] + setup["sills_m2"]
        exact = net * coef
        digits = value_decimals(actual)
        expected = round(exact, digits)
        ok = abs(actual - exact) <= 0.5 * 10 ** -digits + COEF_ROUND_SLACK
        how = u"площа {}".format(fmt(c["area_m2"]))
        if setup["finish_m2"]:
            how += u" − оздоблення {}".format(fmt(setup["finish_m2"]))
        if setup["sills_m2"]:
            how += u" + пороги {}".format(fmt(setup["sills_m2"]))
        reason = (u"«Квартирографія» з поточними налаштуваннями записала б {} м² (({}) × {}), "
                  u"а в параметрі {} м².{} ТЕП візьме {}. Перезапустіть «Квартирографію»").format(
                      fmt(expected, digits), how, fmt(coef, 3), fmt(actual, digits),
                      u"" if ok else coef_mismatch_hint(c["area_m2"], setup, coef, actual, digits),
                      fmt(actual, digits))
    else:                                               # запуску «Квартирографії» не знайдено - стара формула
        expected = coef * c["area_m2"]
        diff = round(actual, AREA_DECIMALS) - round(expected, AREA_DECIMALS)
        ok = -AREA_TOLERANCE_DOWN - 1e-9 <= diff <= AREA_TOLERANCE_UP + 1e-9
        reason = (u"коеф. {} × площа {} = {} м², а в параметрі {} м² "
                  u"(налаштувань «Квартирографії» не знайдено - оздоблення не враховано)").format(
                      fmt(coef, 3), fmt(c["area_m2"]), fmt(expected), fmt(actual))
    result["expected"] = expected
    result["diff"] = actual - expected
    result["status"] = CHECK_OK if ok else CHECK_WRONG
    result["reason"] = u"" if ok else reason
    return result


def check_coef(rooms):
    issues = []
    for i in rooms:
        c = i["coef_check"]
        if c["status"] == CHECK_WRONG:
            issues.append(make_issue(SEV_ERROR, CHK_COEF, c["reason"], i))
        elif c["status"] == CHECK_NO_DATA:
            issues.append(make_issue(SEV_WARN, CHK_COEF, c["reason"], i))
    return issues


def finish_model(host_doc, entries, unloaded, started):
    revit_version = int(host_doc.Application.VersionNumber)
    return {
        "entries":          entries,
        "unloaded":         unloaded,
        "catalog":          build_param_catalog(entries, "rooms"),
        "area_catalog":     build_param_catalog(entries, "areas"),
        "revit_version":    revit_version,
        "revit_too_old":    revit_version < MIN_REVIT_VERSION,
        "lib_status":       LIB_STATUS,
        "lib_failed":       LIB_FAILED,
        "collect_seconds":  time.time() - started,
    }


# ── Geometry: контури, стіни, плани ─────────────────────────


def _point_in_loops(x, y, loops):
    inside = False
    for loop in loops:
        j = len(loop) - 1
        for i in range(len(loop)):
            xi, yi = loop[i]
            xj, yj = loop[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
    return inside


def _seg_dist2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    if dx or dy:
        t = ((px - ax) * dx + (py - ay) * dy) / float(dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        ax, ay = ax + t * dx, ay + t * dy
    return (px - ax) ** 2 + (py - ay) ** 2


def _edge_distance(x, y, loops):
    best = None
    for loop in loops:
        for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]):
            d = _seg_dist2(x, y, ax, ay, bx, by)
            if best is None or d < best:
                best = d
    d = (best or 0.0) ** 0.5
    return d if _point_in_loops(x, y, loops) else -d


def pole_of_inaccessibility(loops, precision=POLE_PRECISION_M):
    xs = [x for l in loops for x, y in l]
    ys = [y for l in loops for x, y in l]
    min_x, min_y, max_x, max_y = min(xs), min(ys), max(xs), max(ys)
    size = min(max_x - min_x, max_y - min_y)
    if size <= 0:
        return xs[0], ys[0]
    queue = []

    def push(x, y, half):
        d = _edge_distance(x, y, loops)
        heapq.heappush(queue, (-(d + half * 1.4143), x, y, half, d))

    half = size / 2.0
    x = min_x
    while x < max_x:
        y = min_y
        while y < max_y:
            push(x + half, y + half, half)
            y += size
        x += size
    cx, cy = (min_x + max_x) / 2.0, (min_y + max_y) / 2.0
    best = (_edge_distance(cx, cy, loops), cx, cy)
    steps = 0
    while queue and steps < POLE_MAX_STEPS:
        steps += 1
        potential, x, y, half, d = heapq.heappop(queue)
        if d > best[0]:
            best = (d, x, y)
        if -potential - best[0] <= precision:
            continue
        half /= 2.0
        for sx in (-half, half):
            for sy in (-half, half):
                push(x + sx, y + sy, half)
    return best[1], best[2]


def _dist2(a,b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def to_plan_point(xyz, transform):
    p = transform.OfPoint(xyz)
    return (p.X * FT_TO_M, p.Y * FT_TO_M)


def _nearest(tip, pieces):
    best = (None, False, None)
    for i, piece in enumerate(pieces):
        for rev, point in ((False, piece[0]), (True, piece[-1])):
            d = _dist2(tip, point)
            if best[2] is None or d < best[2]:
                best = (i, rev, d)
    return best


def chain_pieces(pieces):
    pieces = [list(p) for p in pieces if len(p) >= 2]
    if not pieces:
        return []
    points = pieces.pop(0)
    if pieces and _nearest(points[0], pieces)[2] < _nearest(points[-1], pieces)[2]:
        points.reverse()
    while pieces:
        i, rev, d = _nearest(points[-1], pieces)
        piece = pieces.pop(i)
        if rev:
            piece.reverse()
        points.extend(piece[1:] if d < JOIN_TOL2 else piece)
    if len(points) > 1 and _dist2(points[0], points[-1]) < JOIN_TOL2:
        points.pop()
    return points


def loop_area(loop):
    s = 0.0
    for (x1, y1), (x2, y2) in zip(loop, loop[1:] + loop[:1]):
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def loops_area(loops):
    areas = sorted((loop_area(l) for l in loops), reverse=True)
    return areas[0] - sum(areas[1:]) if areas else 0.0


def band_loop(points, half):
    left, right = [], []
    n = len(points)
    for i, (x, y) in enumerate(points):
        ax, ay = points[max(i - 1, 0)]
        bx, by = points[min(i + 1, n - 1)]
        dx, dy = bx - ax, by - ay
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1e-9:
            continue
        nx, ny = -dy / length * half, dx / length * half
        left.append((x + nx, y + ny))
        right.append((x - nx, y - ny))
    return left + right[::-1] if len(left) >= 2 else []


def wall_band(element, transform):
    curve = getattr(element.Location, "Curve", None)
    width = getattr(element, "Width", None)
    if curve is None or width is None:
        return []
    points = [to_plan_point(p, transform) for p in curve.Tessellate()]
    return band_loop(points, max(width * FT_TO_M, WALL_BAND_MIN_M) / 2.0)


def curves_to_loop(curves, transform):
    pieces = [[to_plan_point(p, transform) for p in curve.Tessellate()] for curve in curves]
    return chain_pieces(pieces)


def spatial_outline(element, transform):
    loops = element.GetBoundarySegments(_BOUNDARY_OPTIONS)
    if not loops:
        return []
    result = []
    for loop in loops:
        pts = curves_to_loop([seg.GetCurve() for seg in loop], transform)
        if len(pts) >= 3:
            result.append(pts)
    return result


def iter_solids(geometry):
    for obj in geometry:
        if isinstance(obj, Solid):
            if obj.Volume>0:
                yield obj
        elif isinstance(obj, GeometryInstance):
            for solid in iter_solids(obj.GetInstanceGeometry()):
                yield solid


def section_loops(solid, cut_ft, transform):
    plane = Plane.CreateByNormalAndOrigin(_CUT_DIRECTION, XYZ(0, 0, cut_ft))
    below = BooleanOperationsUtils.CutWithHalfSpace(solid, plane)
    if below is None or below.Volume <=0:
        return []
    loops = []
    for face in below.Faces:
        if not isinstance(face, PlanarFace) or face.FaceNormal.Z < 0.99:
            continue
        if abs(face.Origin.Z - cut_ft) > CUT_FACE_TOL_FT:
            continue
        for curve_loop in face.GetEdgesAsCurveLoops():
            pts = curves_to_loop(curve_loop, transform)
            if len(pts) >= 3:
                loops.append(pts)
    return loops


def is_excluded_structure(element):
    label = element_lable(element).lower()
    return any (word.lower() in label for word in STRUCT_EXCLUDE_WORDS)


def loops_bbox(loops):
    xs = [x for loop in loops for x, y in loop]
    ys = [y for loop in loops for x, y in loop]
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def collect_structure_steps(document, transform, levels, out):
    by_level = dict((level_id, []) for level_id in levels)
    stats = {"skipped": 0, "failed": 0, "bands": 0}
    out["structure"] = by_level
    out["stats"] = stats
    for bic in STRUCT_CATEGORIES:
        collector = FilteredElementCollector(document).OfCategory(bic).WhereElementIsNotElementType()
        for element in collector:
            yield
            if is_excluded_structure(element):
                stats["skipped"] += 1
                continue
            box = element.get_BoundingBox(None)
            if box is None:
                continue
            cuts = [(level_id, lv["cut_ft"]) for level_id, lv in levels.items()
                    if box.Min.Z <= lv["cut_ft"] <= box.Max.Z]
            if not cuts:
                continue
            geometry = element.get_Geometry(_GEOM_OPTIONS)
            solids = list(iter_solids(geometry)) if geometry is not None else []
            for level_id, cut_ft in cuts:
                loops = []
                for solid in solids:
                    try:
                        loops.extend(section_loops(solid, cut_ft, transform))
                    except Exception:
                        stats["failed"] += 1
                if not loops:
                    band = wall_band(element, transform)
                    if band:
                        loops.append(band)
                        stats["bands"] += 1
                by_level[level_id].extend(loops)


def collect_structure(document, transform, levels):
    out = {}
    for _ in collect_structure_steps(document, transform, levels, out):
        pass
    s = out["stats"]
    return out["structure"], s["skipped"], s["failed"], s["bands"]


def level_index(geometry):
    index = geometry.get("_by_level")
    if index is None:
        index = {}
        for kind in ("rooms", "areas"):
            for key, value in geometry[kind].items():
                index.setdefault(value["level_id"], {"rooms": {}, "areas": {}})[kind][key] = value
        geometry["_by_level"] = index
    return index


def spaces_bbox(geometry, level_id=None):
    if level_id is None:
        groups = [geometry["rooms"], geometry["areas"]]
    else:
        here = level_index(geometry).get(level_id, {"rooms": {}, "areas": {}})
        groups = [here["rooms"], here["areas"]]
    return loops_bbox([l for group in groups for v in group.values() for l in v["loops"]])


def clip_loop(loop, box):
    x0, y0, x1, y1 = box
    edges = ((lambda p: p[0] >= x0, lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0]))),
             (lambda p: p[0] <= x1, lambda a, b: (x1, a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0]))),
             (lambda p: p[1] >= y0, lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0)),
             (lambda p: p[1] <= y1, lambda a, b: (a[0] + (b[0] - a[0]) * (y1 - a[1]) / (b[1] - a[1]), y1)))
    pts = list(loop)
    for inside, cross in edges:
        if not pts:
            break
        out = []
        prev = pts[-1]
        for cur in pts:
            if inside(cur):
                if not inside(prev):
                    out.append(cross(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cross(prev, cur))
            prev = cur
        pts = out
    return pts if len(pts) >= 3 else []


def clip_structure(loops, box):
    if box is None:
        return loops
    m = STRUCT_CLIP_MARGIN_M
    x0, y0, x1, y1 = box[0] - m, box[1] - m, box[2] + m, box[3] + m
    kept = []
    for loop in loops:
        lb = loops_bbox([loop])
        if lb is None or lb[2] < x0 or lb[0] > x1 or lb[3] < y0 or lb[1] > y1:
            continue                                        # повністю за рамкою
        if lb[0] >= x0 and lb[2] <= x1 and lb[1] >= y0 and lb[3] <= y1:
            kept.append(loop)                               # повністю всередині - як є
            continue
        cut = clip_loop(loop, (x0, y0, x1, y1))
        if cut:
            kept.append(cut)
    return kept


def plan_for_level(geometry, level_id, file_box=None):
    level  = geometry["levels"][level_id]
    here = level_index(geometry).get(level_id, {"rooms": {}, "areas": {}})
    rooms, areas = here["rooms"], here["areas"]
    box = spaces_bbox(geometry, level_id) or file_box   # рівень без кімнат - рамка всього файлу
    structure = clip_structure(geometry["structure"].get(level_id, []), box)
    all_loops = ([l for v in rooms.values() for l in v["loops"]] +
                 [l for v in areas.values() for l in v["loops"]] + structure)
    return {"level": level, "rooms": rooms, "areas": areas,
            "structure": structure, "bbox": loops_bbox(all_loops)}


def walls_geometry(loops, min_x, max_y):
    geometry = plan_geometry(loops, min_x, max_y, nonzero=True)
    try:
        merged = geometry.GetOutlinedPathGeometry()
        merged.Freeze()
        return merged
    except Exception:
        return geometry


def shift_loops(loops, dx, dy):
    return [[(x + dx, y + dy) for x, y in loop] for loop in loops]


def plan_geometry(loops, min_x, max_y, nonzero=False):
    rule = u"F1 " if nonzero else u"F0 "
    geometry = WpfGeometry.Parse(rule + svg_path(loops, PX_PER_M, min_x, max_y))
    geometry.Freeze()
    return geometry


def outline_signature(loops):
    return frozenset((int(round(x / OUTLINE_MATCH_M)), int(round(y / OUTLINE_MATCH_M)))
                     for loop in loops for x, y in loop)


def chord_interval(loops, ax, ay, horizontal):
    cuts = []
    for loop in loops:
        for (x1, y1), (x2, y2) in zip(loop, loop[1:] + loop[:1]):
            if horizontal and (y1 > ay) != (y2 > ay):
                cuts.append(x1 + (ay - y1) * (x2 - x1) / (y2 - y1))
            elif not horizontal and (x1 > ax) != (x2 > ax):
                cuts.append(y1 + (ax - x1) * (y2 - y1) / (x2 - x1))
    cuts.sort()
    p = ax if horizontal else ay
    for a, b in zip(cuts[0::2], cuts[1::2]):
        if a <= p <= b:
            return a, b
    return p, p


def _half_chord(loops, x, y, horizontal):
    a, b = chord_interval(loops, x, y, horizontal)
    p = x if horizontal else y
    return min(p - a, b - p)


def label_room(loops, x, y):
    hh = _half_chord(loops, x, y, False) * 0.95
    hw = min(_half_chord(loops, x, y + d, True) for d in (-hh, 0.0, hh)) * 0.95
    hh = min(_half_chord(loops, x + d, y, False) for d in (-hw, 0.0, hw))
    return 2 * hw, 2 * hh


def label_point(loops):
    xs = [x for l in loops for x, y in l]
    ys = [y for l in loops for x, y in l]
    lo_x, hi_x, lo_y, hi_y = min(xs), max(xs), min(ys), max(ys)
    mid_x, mid_y = (lo_x + hi_x) / 2.0, (lo_y + hi_y) / 2.0
    if len(loops) == 1 and len(loops[0]) <= 4:
        return mid_x, mid_y                      # прямокутна кімната - просто центр
    best = None
    for _ in range(LABEL_PASSES):
        sx = (hi_x - lo_x) / float(LABEL_GRID)
        sy = (hi_y - lo_y) / float(LABEL_GRID)
        for i in range(LABEL_GRID):
            for j in range(LABEL_GRID):
                x = lo_x + (i + 0.5) * sx
                y = lo_y + (j + 0.5) * sy
                w, h = label_room(loops, x, y)
                key = (min(w / LABEL_ASPECT, h), -((x - mid_x) ** 2 + (y - mid_y) ** 2))
                if best is None or key > best[0]:
                    best = (key, x, y)
        bx, by = best[1], best[2]
        lo_x, hi_x, lo_y, hi_y = bx - sx, bx + sx, by - sy, by + sy
    return best[1], best[2]


# ── TEP Analysis: перевірки й ризики ────────────────────────


def route_for_tep (category, department, apartment):
    if category == TEP_RESIDENTIAL:
        if not apartment:
            return G_EXCLUDED, u"Житло без «{}»".format(TEP_APARTMENT_PARAM)
        return G_APARTMENTS, u""

    routes = TEP_ROUTING.get(category)
    if routes is None:
        allowed = [TEP_RESIDENTIAL] + list(TEP_ROUTING.keys())
        return G_EXCLUDED, explain_value(u"Категорія", category, allowed)

    group = routes.get(department)
    if group is None:
        return G_EXCLUDED, explain_value(
            u"Department для «{}»".format(category), department, list(routes.keys()))
    return group, u""


def tep_room_risks(info, edited=(), majority=None):
    params = info["params"]
    tep = info["tep"]
    majority = majority or {}

    def state(p):
        return params.get(p, (MISSING, u""))[0]

    def value(p):
        return params.get(p, (MISSING, u""))[1]

    def raw(p, key):
        if p in edited:
            return value(p) if state(p) == FILLED else None   # інший GUID генератор не бачить
        return tep[key]

    category = raw(TEP_CATEGORY_PARAM, "category")
    department = raw(TEP_DEPARTMENT_PARAM, "department")
    apartment = raw(TEP_APARTMENT_PARAM, "apartment")
    room_type = tep["room_type"]
    if TEP_TYPE_PARAM in edited:
        try:
            room_type = int(float(value(TEP_TYPE_PARAM).replace(u",", u"."))) if state(TEP_TYPE_PARAM) == FILLED else None
        except ValueError:
            room_type = None
    group, reason = route_for_tep(category, department, apartment)
    residential = category == TEP_RESIDENTIAL
    routed = group != G_EXCLUDED
    risks = []

    # 1. генератор читає параметр без перевірки - впаде
    crash = [TEP_CATEGORY_PARAM, TEP_SECTION_PARAM, TEP_PHASE_PARAM]
    if residential and apartment:
        crash.append(TEP_TYPE_PARAM)                    # тип читають лише кімнати квартир
    if routed:
        crash.append(COEF_AREA_PARAM)                   # площу - лише ті, що потрапили в ТЕП
    broken = set()
    for p in crash:
        if state(p) == MISSING:
            risks.append((p, RISK_CRASH, RISK_NO_PARAM))
            broken.add(p)
        elif state(p) == WRONG_GUID:
            risks.append((p, RISK_CRASH, RISK_OTHER_GUID))
            broken.add(p)

    # 2. категорія × Department не з таблиці генератора - кімната мовчки випадає
    if not routed and TEP_CATEGORY_PARAM not in broken:
        if residential:
            p = TEP_APARTMENT_PARAM
            text = RISK_APT_GUID if state(p) == WRONG_GUID else reason + RISK_SKIP_TAIL
        else:
            p = TEP_CATEGORY_PARAM if TEP_ROUTING.get(category) is None else TEP_DEPARTMENT_PARAM
            text = reason + RISK_SKIP_TAIL
        risks.append((p, RISK_SKIP, text))

    # 3. дані є, але ТЕП вийде неправильним
    if residential and apartment and TEP_TYPE_PARAM not in broken and room_type is None:
        risks.append((TEP_TYPE_PARAM, RISK_WRONG, RISK_NO_TYPE))
    if routed and COEF_AREA_PARAM not in broken:
        if state(COEF_AREA_PARAM) == EMPTY:
            risks.append((COEF_AREA_PARAM, RISK_WRONG, RISK_NO_AREA))
        else:
            check = evaluate_coef(info["coef_check"], room_type)
            if check["status"] == CHECK_WRONG:
                risks.append((COEF_AREA_PARAM, RISK_WRONG, check["reason"]))
    for p in (TEP_SECTION_PARAM, TEP_PHASE_PARAM):
        if p in broken or p not in majority:
            continue
        major = majority[p]
        if not major and state(p) == EMPTY:
            risks.append((p, RISK_WRONG, RISK_VOTE_EMPTY.format(p)))
        elif major and state(p) == FILLED and value(p) != major:
            risks.append((p, RISK_WRONG, RISK_VOTE_OTHER.format(major, major)))
    return risks


def build_param_catalog_steps(entries, key, catalog):
    for e in entries:
        for element in e[key]:
            for param in element.Parameters:
                name = param.Definition.Name
                item = catalog.get(name)
                if item is None:
                    item = {"name": name, "sources": set(), "kinds": set(), "files": set()}
                    catalog[name] = item
                item["sources"].add(param_source(param))
                item["kinds"].add(STORAGE_LABEL.get(param.StorageType, u"Інше"))
                item["files"].add(e["title"])
            yield


def build_param_catalog(entries, key="rooms"):
    catalog = {}
    for _ in build_param_catalog_steps(entries, key, catalog):
        pass
    return catalog


def available_extra_params(catalog, required=PARAMS_TO_CHECK):
    return sorted([n for n in catalog if n not in required], key=lambda n: n.lower())


def resolve_param_names(selected, catalog, required=PARAMS_TO_CHECK):
    names = list(required)
    unknown = []
    for n in selected:
        if n in names:
            continue
        if n not in catalog:
            unknown.append(n)
            continue
        names.append(n)
    return names, unknown


def tep_info(room, coef_check):
    category = read_raw_text(room, TEP_CATEGORY_PARAM)
    department = read_raw_text(room, TEP_DEPARTMENT_PARAM)
    apartment = read_raw_text(room, TEP_APARTMENT_PARAM)
    type_value = read_number(room, TEP_TYPE_PARAM)
    room_type = int(type_value) if type_value is not None else None
    group, reason = route_for_tep(category, department, apartment)
    mixed_shelter = group not in (G_EXCLUDED, G_APARTMENTS) and department != u"Укриття" and read_flag(room, TEP_SHELTER_FLAG)
    return {
        "category": category,
        "department": department,
        "apartment": apartment,
        "room_type": room_type,
        "group": group,
        "reason": reason,
        "mixed_shelter": mixed_shelter,
    }


def group_by_scheme(document, infos):
    by_scheme = {}
    for i in infos:
        by_scheme.setdefault(i["scheme"], []).append(i)
    schemes = []
    for name, items in by_scheme.items():
        by_type = {}
        for i in items:
            by_type[i["area_type"]] = by_type.get(i["area_type"], 0.0) + i["area_m2"]
        schemes.append({
            "name": name,
            "levels": group_by_level(document, items),
            "count": len(items),
            "area_m2": sum(i["area_m2"] for i in items),
            "by_type": by_type,
        })
    schemes.sort(key=lambda s: s["name"].lower())
    return schemes


def group_by_level(document, infos):
    groups = {}
    for info in infos:
        groups.setdefault(info["level_id"], []).append(info)
    levels = []
    for level_id, level_rooms in groups.items():
        level = document.GetElement(level_id)
        level_rooms.sort(key=lambda i: natural_key(i["number"]))
        levels.append({
            "name":        level.Name if level else u"(без рівня)",
            "elevation_m": to_meters(level.Elevation) if level else None,
            "rooms":       level_rooms,
            "area_m2":     sum(i["area_m2"] for i in level_rooms),
        })
    levels.sort(key=lambda lv: (lv["elevation_m"] is None, lv["elevation_m"]))
    return levels


def count_states (rooms,pname):
    counts = {FILLED: 0, EMPTY: 0, MISSING: 0, WRONG_GUID: 0}
    for r in rooms:
        state = r["params"][pname][0]
        counts[state] += 1
    return counts


def build_apartments(rooms):
    apartments = {}
    for i in rooms:
        if i["tep"]["group"] == G_APARTMENTS:
            apartments.setdefault(i["tep"]["apartment"], []).append(i)
    return apartments


def build_param_matrix(levels, param_names):
    matrix = []
    for lv in levels:
        matrix.append({
            "name": lv["name"],
            "total": len(lv["rooms"]),
            "counts": dict((p, count_states(lv["rooms"], p)) for p in param_names),
        })
    all_rooms = [r for lv in levels for r in lv["rooms"]]
    matrix.append({
        "name": u"РАЗОМ",
        "total": len(all_rooms),
        "counts": dict((p, count_states(all_rooms, p)) for p in param_names),
    })
    return matrix


def make_issue(severity, check, message, room=None):
    return {
        "severity": severity,
        "check": check,
        "message": message,
        "room": room
    }


def is_building_story(level):
    param = level.get_Parameter(BuiltInParameter.LEVEL_IS_BUILDING_STORY)
    return bool(param and param.AsInteger())


def check_params(rooms):
    issues = []
    for pname in TEP_REQUIRED_PARAMS:
        c = count_states(rooms, pname)
        if c[WRONG_GUID]:
            issues.append(make_issue(SEV_ERROR, CHK_PARAMS,
                                     u"«{}»: у {} кімнатах параметр не з файлу спільних параметрів - "
                                     u"генератор ТЕП його не побачить. {}".format(pname, c[WRONG_GUID], SHARED_PARAMS_HINT)))
        if c[MISSING]:
            issues.append(make_issue(SEV_ERROR, CHK_PARAMS, u"«{}»: параметра немає у {} кімнатах - генератор ТЕП впаде. {}".format(
                                         pname, c[MISSING], SHARED_PARAMS_HINT)))
    return issues


def check_routing(rooms):
    return [make_issue(SEV_ERROR, CHK_NOT_IN_TEP, i["tep"]["reason"], i) for i in rooms if i["tep"]["group"] == G_EXCLUDED]

def check_apartments(apartments):
    issues = []
    for apt, apt_rooms in sorted(apartments.items(), key=lambda kv: natural_key(kv[0])):
        if not any(i["tep"]["room_type"] == 1 for i in apt_rooms):
            issues.append(make_issue(SEV_ERROR, CHK_APT_NO_LIVE, u"квартира «{}»: жодної кімнати з типом 1 - у ТЕП стане «0-кімнатною»".format(apt)))
        for i in apt_rooms:
            if i["tep"]["room_type"] is None:
                issues.append(make_issue(SEV_ERROR, CHK_NO_TYPE, u"порожній «{}» - генератор візьме тип 0".format(TEP_TYPE_PARAM), i))
    return issues


def check_levels(document, rooms):
    issues = []
    levels = [document.GetElement(lid) for lid in set(i["level_id"] for i in rooms)]
    levels = sorted([lv for lv in levels if lv is not None], key=lambda lv: lv.Elevation)
    for lv in levels:
        if is_building_story(lv):
            continue
        if lv.Elevation < 0:
            issues.append(make_issue(SEV_ERROR, CHK_LEVELS, u"«{}» нижче 0.000, але не позначений як Building Story - " u"генератор не врахує його як підземний поверх".format(lv.Name)))
        else:
            issues.append(make_issue(SEV_WARN, CHK_LEVELS, u"«{}» має кімнати, але не позначений як Building Story - " u"не врахується в кількості поверхів".format(lv.Name)))
    story_levels = [lv for lv in FilteredElementCollector(document).OfClass(Level) if is_building_story(lv)]
    room_story_levels = [lv for lv in levels if is_building_story(lv)]
    if room_story_levels:
        top = room_story_levels[-1]
        if not any(lv.Elevation > top.Elevation for lv in story_levels):
            issues.append(make_issue(SEV_WARN, CHK_LEVELS, u"над «{}» немає рівня з Building Story (покрівля) - " u"об'єм верхнього поверху буде 0".format(top.Name)))
    return issues


def check_area(infos, good, schemes):
    issues = []
    for i in infos:
        if i["status"] != STATUS_OK:
            issues.append(make_issue(SEV_WARN, CHK_AREA_PLACEMENT, u"{} (схема «{}»)".format(i["status"], i["scheme"]), i))
    same_number = {}
    for i in good:
        number = i["number"].strip()
        if not number:
            continue
        key = (i["scheme"], i["level"], normalize_number(number))
        same_number.setdefault(key, []).append(i)
    for (scheme, level, number), same in same_number.items():
        if len(same) > 1:
            for i in same:
                issues.append(make_issue(SEV_WARN, CHK_AREA_DUP, u"«{}» у схемі «{}» - {} шт. на цьому рівні".format(number, scheme, len(same)), i))
    for s in schemes:
        if s["name"] == AREA_SCHEME_FOOTPRINT and len (s["levels"]) > 1:
            issues.append(make_issue(SEV_WARN, CHK_AREA_FOOTPRINT, u"Area схеми «{}» на рівнях: {} - площа забудови може задублюватись".format( s["name"], u", ".join(lv["name"] for lv in s["levels"]))))
    return issues


def missing_area_schemes(entries):
    found = set()
    for e in entries:
        for s in e["areas_result"]["schemes"]:
            found.add(s["name"])
    return [n for n in AREA_SCHEMES_REQUIRED if n not in found]


def analyze_document (document, rooms,  param_names, infos=None):
    if infos is None:
        infos = [room_info(r, param_names) for r in rooms]
    good = [i for i in infos if i["status"] == STATUS_OK]
    bad = [i for i in infos if i["status"] != STATUS_OK]
    levels = group_by_level(document, good)
    matrix = build_param_matrix(levels, param_names)
    sorted_good = [r for lv in levels for r in lv["rooms"]]
    coef_wrong = [i for i in sorted_good if i["coef_check"]["status"] == CHECK_WRONG]
    coef_no_data = [i for i in sorted_good if i["coef_check"]["status"] == CHECK_NO_DATA]
    apartments = build_apartments(sorted_good)
    issues = (check_params(sorted_good) + check_levels(document, sorted_good) + check_routing(sorted_good) + check_coef(sorted_good) + check_apartments(apartments))
    return {
        "infos":        infos,
        "good":         good,
        "bad":          bad,
        "levels":       levels,
        "matrix":       matrix,
        "area_m2":      sum(i["area_m2"] for i in good),
        "coef_wrong":   coef_wrong,
        "coef_no_data": coef_no_data,
        "apartments": apartments,
        "issues": issues,
    }


def analyze_areas(document, area, param_names, infos=None):
    if infos is None:
        infos = [area_info(r, param_names) for r in area]
    good = [i for i in infos if i["status"] == STATUS_OK]
    bad = [i for i in infos if i["status"] != STATUS_OK]
    schemes = group_by_scheme(document, good)
    for s in schemes:
        s["matrix"] = build_param_matrix(s["levels"], param_names) if param_names else []
    return {
        "infos":            infos,
        "good":             good,
        "bad":              bad,
        "schemes":          schemes,
        "scheme_names":     collect_scheme_names(document),
        "issues":           check_area(infos, good, schemes),
    }


def all_scheme_names(model):
    return sorted(set(n for e in model["entries"] for n in e["areas_result"]["scheme_names"]))


def build_summary(entries):
    room_issues = [x for e in entries for x in e["result"]["issues"]]
    return {
        "files":            len(entries),
        "rooms":            sum(len(e["result"]["good"]) for e in entries),
        "rooms_bad":        sum(len(e["result"]["bad"]) for e in entries),
        "rooms_area_m2":    sum(e["result"]["area_m2"] for e in entries),
        "errors":           len([x for x in room_issues if x["severity"] == SEV_ERROR]),
        "warnings":         len([x for x in room_issues if x["severity"] == SEV_WARN]),
        "area_warnings":    sum(len(e["areas_result"]["issues"]) for e in entries),
        "total_area_m2":    sum(scheme_area(e["areas_result"], AREA_SCHEME_TOTAL) or 0.0 for e in entries),
        "footprint_m2":     sum(scheme_area(e["areas_result"], AREA_SCHEME_FOOTPRINT) or 0.0 for e in entries),
    }


def analyze_model(model, extra_params=(), extra_area_params=()):
    started = time.time()
    param_names, unknown = resolve_param_names(list(extra_params), model["catalog"])
    area_names, unknown_area = resolve_param_names(list(extra_area_params), model["area_catalog"], AREA_PARAMS_TO_CHECK)
    for entry in model["entries"]:
        entry["result"] = analyze_document(entry["doc"], entry["rooms"], param_names)
        entry["areas_result"] = analyze_areas(entry["doc"], entry["areas"], area_names)
    model.update({
        "param_names": param_names,
        "unknown_params": unknown,
        "area_param_names": area_names,
        "unknown_area_params": unknown_area,
        "missing_schemes": missing_area_schemes(model["entries"]),
        "summary": build_summary(model["entries"]),
        "analyze_seconds": time.time() - started,
    })
    return model

# ── Готовність до генерації ТЕП: чиста логіка (без вікна) ─────


def tep_majority(room_lookup):
    votes = {}
    for tag, info in room_lookup.items():
        for p in (TEP_SECTION_PARAM, TEP_PHASE_PARAM):
            state, value = info["params"].get(p, (MISSING, u""))
            if state in (MISSING, WRONG_GUID):
                continue
            box = votes.setdefault((tag[1], p), {})
            box[value] = box.get(value, 0) + 1
    return dict((key, max(box, key=lambda v: box[v])) for key, box in votes.items())


def tep_risks(room_lookup, edits, tag, majority):
    info = room_lookup.get(tag)
    if info is None or info["status"] != STATUS_OK:
        return []                                   # нерозміщені генератор теж пропускає
    edited = set(p for (t, p) in edits if t == tag)
    major = {}
    for p in (TEP_SECTION_PARAM, TEP_PHASE_PARAM):
        if (tag[1], p) in majority:
            major[p] = majority[(tag[1], p)]
    return tep_room_risks(info, edited, major)


def ready_scope(room_lookup, edits, files):
    if files is None:
        return room_lookup, edits
    rooms = dict((tag, info) for tag, info in room_lookup.items() if tag[1] in files)
    changed = dict((key, value) for key, value in edits.items() if key[0][1] in files)
    return rooms, changed


def tep_pairs(room_lookup, edits, files=None):
    room_lookup, edits = ready_scope(room_lookup, edits, files)
    majority = tep_majority(room_lookup)
    pairs = set()
    for tag in room_lookup:
        for pname, kind, text in tep_risks(room_lookup, edits, tag, majority):
            pairs.add((tag, pname))
    return pairs


def analyze_readiness(entries, room_lookup, edits, files=None):
    if files is not None and not files:                             # жодного файлу не позначено - рахувати нічого
        return {"percent": 0, "base": 0.0, "edit": 0.0, "counts": {}, "details": {}, "crash": False,
                "empty": True, "summary": READY_NO_FILES}
    room_lookup, edits = ready_scope(room_lookup, edits, files)     # лише файли з увімкненими чекбоксами
    majority = tep_majority(room_lookup)
    rooms = {}                                      # ключ -> множина кімнат / файлів / ...
    names = {}                                      # ключ -> параметри або файли для підказки
    counts = {}

    def add(key, item, name=None):
        rooms.setdefault(key, set()).add(item)
        if name:
            names.setdefault(key, set()).add(name)

    cells = ok = ok_edit = room_count = 0
    for tag, info in room_lookup.items():
        if info["status"] != STATUS_OK:
            continue                                # нерозміщені генератор теж пропускає
        room_count += 1
        bad = set()
        for pname, kind, text in tep_risks(room_lookup, edits, tag, majority):
            bad.add(pname)
            if kind == RISK_CRASH:
                add(u"missing" if text == RISK_NO_PARAM else u"guid", tag, pname)
            elif kind == RISK_SKIP:
                add(u"no_apartment" if pname == TEP_APARTMENT_PARAM else u"routing", tag)
            elif pname == COEF_AREA_PARAM:
                add(u"coef_empty" if text == RISK_NO_AREA else u"coef_wrong", tag)
            elif pname == TEP_TYPE_PARAM:
                add(u"no_type", tag)
            else:
                add(u"vote", tag)
        params = info["params"]
        residential = params.get(TEP_CATEGORY_PARAM, (MISSING, u""))[1] == TEP_RESIDENTIAL
        needed = [TEP_CATEGORY_PARAM, TEP_TYPE_PARAM, COEF_AREA_PARAM, TEP_SECTION_PARAM, TEP_PHASE_PARAM,
                  TEP_APARTMENT_PARAM if residential else TEP_DEPARTMENT_PARAM]
        for pname in needed:
            cells += 1
            if pname in bad:
                continue
            if params.get(pname, (MISSING, u""))[0] == FILLED:
                ok += 1
                if (tag, pname) in edits:
                    ok_edit += 1                    # стало коректним завдяки змінам тут
            else:
                counts[u"empty_other"] = counts.get(u"empty_other", 0) + 1

    scheme_ok = scheme_total = 0
    files_with_rooms = set(tag[1] for tag in room_lookup)
    for index, entry in enumerate(entries):
        if files is not None and index not in files:
            continue
        result = entry["areas_result"]
        title = entry["title"]
        placed = dict((s["name"], s) for s in result["schemes"] if s["area_m2"] > 0)
        for key, choices in ((u"scheme_total", READY_TOTAL_SCHEMES), (u"scheme_foot", (AREA_SCHEME_FOOTPRINT,))):
            scheme_total += 1
            if any(n in placed for n in choices):
                scheme_ok += 1
            elif any(n in result["scheme_names"] for n in choices):
                add(u"scheme_empty", index, title)
            else:
                add(key, index, title)
        issues = entry["result"]["issues"]
        counts[u"apt_no_live"] = counts.get(u"apt_no_live", 0) + len([x for x in issues if x["check"] == CHK_APT_NO_LIVE])
        counts[u"levels"] = counts.get(u"levels", 0) + len([x for x in issues if x["check"] == CHK_LEVELS])
        infos = [i for i in entry["result"]["infos"] if i["status"] == STATUS_OK]
        if index in files_with_rooms and infos and all(i["coef_check"].get("setup") is None for i in infos):
            add(u"no_rooming", index, title)

    for key, items in rooms.items():
        counts[key] = len(items)
    counts[u"unwritten"] = len(edits)
    counts[u"rerun"] = len([1 for (tag, pname) in edits if pname in READY_ROOMING_PARAMS])

    details = {}
    for key, found in names.items():
        if key.startswith(u"scheme") or key == u"no_rooming":
            template = READY_DETAIL_FILES
        else:
            template = READY_DETAIL_PARAMS
        details[key] = template.format(u", ".join(sorted(found)))

    share = READY_W_PARAMS if scheme_total else 1.0
    base = share * (ok - ok_edit) / float(cells) if cells else 0.0
    edit = share * ok_edit / float(cells) if cells else 0.0
    if scheme_total:
        base += (1.0 - READY_W_PARAMS) * scheme_ok / float(scheme_total)
    score = base + edit
    percent = int(score * 100)
    if percent >= 100 and score < 1.0:
        percent = 99                                # 100% - лише коли справді все гаразд
    crash = any(counts.get(k) for k in READY_GROUPS[0][3])
    return {"percent": percent, "base": base, "edit": edit, "counts": counts, "details": details,
            "crash": crash,
            "summary": READY_SUMMARY.format(ok, cells, room_count, ok_edit, scheme_ok, scheme_total)}


# ── Картка кімнати: ризики для ⚠ (без вікна) ─────────────────


def selection_risks(room_lookup, edits, tags):
    majority = tep_majority(room_lookup)
    found = {}
    for tag in tags:
        for pname, kind, text in tep_risks(room_lookup, edits, tag, majority):
            bucket = found.setdefault(pname, {})
            bucket[(kind, text)] = bucket.get((kind, text), 0) + 1
    return found, len(tags)


def risk_lines(bucket, total):
    groups = []
    for kind in RISK_ORDER:
        lines = sorted((text, n) for (k, text), n in bucket.items() if k == kind)
        if not lines:
            continue
        if total > 1 and len(lines) > 1:                # у кожної кімнати свій текст - не перелічуємо
            texts = [RISK_PICK_ONE.format(sum(n for t, n in lines), total)]
        else:
            texts = [text if total <= 1 else RISK_COUNT.format(text, n, total) for text, n in lines]
        groups.append((RISK_TITLE[kind], texts))
    return groups

# ── Оновлення активного файлу: перечитати з Revit (без вікна) ──


def geometry_signature(geometry):
    rooms = dict((k, (v["level_id"], outline_signature(v["loops"])))
                 for k, v in geometry["rooms"].items())
    areas = dict((k, (v["level_id"], outline_signature(v["loops"])))
                 for k, v in geometry["areas"].items())
    walls = dict((k, outline_signature(v)) for k, v in geometry["structure"].items())
    return rooms, areas, walls


def refresh_host_steps(model, extra_params, out):
    entry = model["entries"][0]                         # активний файл
    old_sig = geometry_signature(entry["geometry"])
    yield
    entry["rooms"] = collect_rooms(entry["doc"])
    entry["areas"] = collect_areas(entry["doc"])
    yield
    geometry = {}
    for _ in collect_geometry_steps(entry, geometry):
        yield
    entry["geometry"] = geometry
    out["geometry_changed"] = geometry_signature(geometry) != old_sig
    yield
    entries = model["entries"]
    catalog, area_catalog = {}, {}
    for _ in build_param_catalog_steps(entries, "rooms", catalog):
        yield
    for _ in build_param_catalog_steps(entries, "areas", area_catalog):
        yield
    model["catalog"] = catalog
    model["area_catalog"] = area_catalog
    param_names, unknown = resolve_param_names(list(extra_params), catalog)
    area_names, unknown_area = resolve_param_names(list(EXTRA_AREA_PARAMS), area_catalog,
                                                   AREA_PARAMS_TO_CHECK)
    _ROOMING.pop(_doc_key(entry["doc"]), None)          # «Квартирографія»: перечитати її налаштування
    room_infos = []
    for room in entry["rooms"]:                         # аналіз лише активного файлу
        room_infos.append(room_info(room, param_names))
        yield
    area_infos = []
    for area in entry["areas"]:
        area_infos.append(area_info(area, area_names))
        yield
    entry["result"] = analyze_document(entry["doc"], entry["rooms"], param_names, room_infos)
    yield
    entry["areas_result"] = analyze_areas(entry["doc"], entry["areas"], area_names, area_infos)
    yield
    model.update({
        "param_names": param_names,
        "unknown_params": unknown,
        "area_param_names": area_names,
        "unknown_area_params": unknown_area,
        "missing_schemes": missing_area_schemes(entries),
        "summary": build_summary(entries),
    })


# ── Картка кімнати: значення й правка параметрів (без вікна) ──


def detail_rows(items, extra_params):
    rooms = [info for tag, info in items if tag[0] == "room"]
    areas = [info for tag, info in items if tag[0] == "area"]
    rows = []
    if rooms:
        for pname in PARAMS_TO_CHECK + list(extra_params):
            values = []
            for info in rooms:
                state, value = info["params"].get(pname, (MISSING, u""))
                if state == FILLED or (state == WRONG_GUID and value):
                    values.append(value)
                elif state == WRONG_GUID:
                    values.append(WRONG_GUID_EMPTY)     # інший GUID і порожньо
                else:
                    values.append(STATE_TEXT[state])
            rows.append((pname, common_value(values)))
    if areas:
        rows.append((u"Схема", common_value(i["scheme"] for i in areas)))
        rows.append((u"Тип", common_value(i["area_type"] for i in areas)))
    return rows


def edit_values(room_lookup, edits, pname):
    values = set()
    for tag, info in room_lookup.items():
        if tag[1] != 0:
            continue
        state, value = info["params"].get(pname, (MISSING, u""))
        if value and state in (FILLED, WRONG_GUID):
            values.add(value)
    for (tag, name), (state, value) in edits.items():   # як було в Revit до зміни
        if name == pname and tag[1] == 0 and value and state in (FILLED, WRONG_GUID):
            values.add(value)
    return sorted(values, key=natural_key)


def apply_edit(room_lookup, edits, targets, pname, value):
    changed = set()
    for tag in targets:
        info = room_lookup[tag]
        old = info["params"].get(pname, (MISSING, u""))
        other_guid = old[0] == WRONG_GUID
        if value:
            new = (WRONG_GUID if other_guid else FILLED, value)
        else:
            new = (WRONG_GUID if other_guid else EMPTY, u"")
        if old == new:
            continue
        key = (tag, pname)
        origin = edits.get(key, old)                    # що було в Revit
        if origin == new:
            edits.pop(key, None)                        # повернули як було - це вже не зміна
        else:
            edits[key] = origin
        info["params"][pname] = new
        changed.add(tag)
    return changed


def routing_outline():
    groups = [(cat, sorted(depts, key=natural_key)) for cat, depts in sorted(TEP_ROUTING.items())]
    return groups + [READY_ROUTING_HOUSING]



def run_analysis(host_doc, extra_params=(), extra_area_params=()):
    return analyze_model(collect_model(host_doc), extra_params, extra_area_params)


# ── Reports: текстовий звіт ─────────────────────────────────


def colored (text, color):
    return u'<span style="color:{}">{}</span>'.format(color, text)


def id_cell(element_id, clickable):
    if clickable:
        return output.linkify(element_id)
    return element_id.ToString()


def matrix_cell(counts):
    total = sum(counts.values())
    filled = counts[FILLED]
    text = u"{}/{}".format(filled, total)
    if total and counts[WRONG_GUID] == total:
        return colored(u"⚠ інший GUID", COLOR_WARN)
    if total and counts[MISSING] == total:
        return colored(u"✗ немає", COLOR_ERR)
    if filled == total:
        return colored(text, COLOR_OK)
    if filled == 0:
        return colored(text, COLOR_ERR)
    return colored(text, COLOR_WARN)


def print_issues(issues, clickable, title, show_rooms=True):
    if not issues:
        output.print_md(colored(u"✓ {}: проблем не знайдено".format(title), COLOR_OK))
        return
    counts = {}
    for iss in issues:
        key = (iss["severity"], iss["check"])
        counts[key] = counts.get(key, 0) + 1
    order = sorted(counts.keys(), key=lambda k: (k[0] != SEV_ERROR, k[1]))
    table = [[colored(*SEV_LABEL[sev]), check, str(counts[(sev, check)])] for sev, check in order]
    output.print_table(
        table_data=table,
        columns=[u"Важливість", u"Перевірка", u"Кількість"],
        title=title,
    )
    for sev, check in order:
        group = [iss for iss in issues if iss["severity"] == sev and iss["check"] == check]
        for iss in group:
            if iss["room"] is None:
                output.print_md(u"{} **{}**: {}".format(colored(*SEV_LABEL[sev]), check, iss["message"]))
        with_room = [iss for iss in group if iss["room"] is not None]
        if with_room and show_rooms:
            rows = [[id_cell(iss["room"]["id"], clickable), iss["room"]["level"], iss["room"]["number"], iss["room"]["name"], iss["message"]] for iss in with_room]
            output.print_table(
                table_data=rows,
                columns=[u"Id", u"Рівень", u"Номер", u"Назва", u"Що не так"],
                title=u"{} - {}".format(check, len(with_room)),
            )


def print_coef_check(r,clickable):
    total = len(r["good"])
    wrong = r["coef_wrong"]
    no_data = r["coef_no_data"]
    ok = total - len(wrong) - len(no_data)
    output.print_md(u"### Перевірка «{}»".format(COEF_AREA_PARAM))
    output.print_md(u"Формула: **{} × Area**, точність: {} знаки після коми".format(
        COEF_PARAM, AREA_DECIMALS))
    output.print_md(u"{}  |  {}  |  {}".format(
        colored(u"Коректно: {}".format(ok), COLOR_OK),
        colored(u"Не коректний прорахунок: {}".format(len(wrong)),
                COLOR_ERR if wrong else COLOR_OK),
        colored(u"Немає даних: {}".format(len(no_data)),
                COLOR_WARN if no_data else COLOR_OK),
    ))
    if wrong:
        table = []
        for i in wrong:
            c = i["coef_check"]
            table.append([
                id_cell(i["id"], clickable), i["level"], i["number"], i["name"],
                fmt(i["area_m2"]), fmt(c["coef"], 3),
                fmt(c["expected"]), fmt(c["actual"]),
                colored(fmt(c["diff"]), COLOR_ERR),
            ])
        output.print_table(
            table_data=table,
            columns=[u"Id", u"Рівень", u"Номер", u"Назва", u"Area, м²", u"Коеф.", u"Розрахунок", u"Значення", u"Різниця"],
            title=u"✗ {}: {}".format(CHECK_WRONG, len(wrong)),
        )
    if no_data:
        table = [[id_cell(i["id"], clickable), i["level"], i["number"], i["name"], i["coef_check"]["reason"]] for i in no_data]
        output.print_table(
            table_data=table,
            columns=[u"Id", u"Рівень", u"Номер", u"Назва", u"Причина"],
            title=u"⚠ {}: {}".format(CHECK_NO_DATA, len(no_data)),
        )


def print_files_overview(entries):
    table = []
    for e in entries:
        r = e["result"]
        if not e["is_link"]:
            kind = u"активний"
        elif e["instances"] > 1:
            kind = u"лінк ×{}".format(e["instances"])
        else:
            kind = u"лінк"
        rooms_cell = str(len(r["infos"])) if r["infos"] else colored(u"немає кімнат", COLOR_WARN)
        wrong_cell = (colored(str(len(r["coef_wrong"])), COLOR_ERR) if r["coef_wrong"] else colored(u"0", COLOR_OK))
        n_err = len([x for x in r["issues"] if x["severity"] == SEV_ERROR])
        n_warn = len([x for x in r["issues"] if x["severity"] == SEV_WARN])
        err_cell = colored(str(n_err), COLOR_ERR if n_err else COLOR_OK)
        warn_cell = colored(str(n_warn), COLOR_WARN if n_warn else COLOR_OK)
        table.append([e["title"], kind, rooms_cell, str(len(r["good"])), str(len(r["bad"])), u"{:.2f}".format(r["area_m2"]), wrong_cell, err_cell, warn_cell])
    output.print_table(
        table_data=table,
        columns=[u"Файл", u"Тип", u"Кімнат", u"У розрахунку", u"Проблемних", u"Площа, м²", u"Помилок площі з коеф.", u"Помилки", u"Попередження"],
        title=u"Файли",
    )


def print_unloaded_links(names):
    output.print_md(u"**⚠ Не завантажені лінки (кімнати з них не враховано):**")
    for name in names:
        output.print_md(u"- {}".format(name))


def print_param_catalog(catalog, total_files):
    rows = []
    for name in available_extra_params(catalog):
        item = catalog[name]
        files = (u"всі" if len(item["files"]) == total_files
                 else u", ".join(sorted(item["files"])))
        source = u" / ".join(sorted(item["sources"]))
        if len(item["sources"]) > 1:
            source = colored(source, COLOR_WARN)
        rows.append([name, source, u" / ".join(sorted(item["kinds"])), files])
    output.print_table(
        table_data=rows,
        columns=[u"Параметр", u"Джерело", u"Тип", u"Файли"],
        title=u"Параметри кімнат, доступні для вибору: {}".format(len(rows)),
    )


def print_problem_rooms(infos, clickable, what=u"Кімнати"):
    table = [[id_cell(i["id"], clickable), i["number"], i["name"], i["level"], i["status"]] for i in infos]
    output.print_table(
        table_data=table,
        columns=[u"Id", u"Номер", u"Назва", u"Рівень", u"Проблема"],
        title=u"⚠ {}, які НЕ увійдуть у розрахунок: {}".format(what, len(infos)),
    )


def print_level_summary(levels, title=u"Зведення по рівнях", count_label=u"Кімнат"):
    table = []
    for lv in levels:
        elevation = (u"{:+.3f}".format(lv["elevation_m"]) if lv["elevation_m"] is not None else u"-")
        table.append([lv["name"], elevation, str(len(lv["rooms"])), u"{:.2f}".format(lv["area_m2"])])
    total_rooms = sum(len(lv["rooms"]) for lv in levels)
    total_area = sum(lv["area_m2"] for lv in levels)
    table.append([u"РАЗОМ", u"", str(total_rooms), u"{:.2f}".format(total_area)])

    output.print_table(
        table_data=table,
        columns=[u"Рівень", u"Відмітка, м", count_label, u"Площа, м²"],
        title=title,
    )


def print_param_summary(infos, param_names):
    total = len(infos)
    table = []
    for pname in param_names:
        c=count_states(infos, pname)
        percent = 100.0 * c[FILLED] / total if total else 0.0
        table.append([pname, str(c[FILLED]), str(c[EMPTY]), str(c[MISSING]), str(c[WRONG_GUID]), u"{:.0f}%".format(percent)])
    output.print_table(
        table_data=table,
        columns = [u"Параметр", u"Заповнено", u"Порожньо", u"Немає параметра", u"Інший GUID", u"% заповнення"],
        title=u"Заповненість параметрів (кімнат у розрахунку: {})".format(total),
    )


def print_param_matrix(matrix, param_names):
    table = []
    for row in matrix:
        line = [row["name"], str(row["total"])]
        for pname in param_names:
            line.append(matrix_cell(row["counts"][pname]))
        table.append(line)

    output.print_table(
        table_data=table,
        columns=[u"Рівень", u"Кімнат"] + param_names,
        title=u"Заповненість: рівні × параметри (заповнено / кімнат)",
    )


def print_level_details(levels, param_names, clickable):
    for lv in levels:
        table = []
        for i in lv["rooms"]:
            row = [id_cell(i["id"], clickable), i["number"], i["name"], u"{:.2f}".format(i["area_m2"])]
            for pname in param_names:
                state, value = i["params"][pname]
                row.append(param_cell(state, value))
            table.append(row)
        output.print_table(
            table_data=table,
            columns=[u"Id", u"Номер", u"Назва", u"Площа, м²"] + param_names,
            title=u"{} - кімнат: {}, площа: {:.2f} м²".format(lv["name"], len(lv["rooms"]), lv["area_m2"]),
        )


def print_document_report(entry, param_names, options):
    r = entry["result"]
    clickable = not entry["is_link"]
    icon = u"🔗" if entry["is_link"] else u"📄"
    output.print_md(u"---")
    output.print_md(u"## {} {}".format(icon, entry["title"]))
    if not r["infos"]:
        output.print_md(u"_У файлі немає кімнат._")
        return
    output.print_md(u"**Всього:** {}  |  **У розрахунку:** {}  |  **Проблемних:** {}".format(len(r["infos"]), len(r["good"]), len(r["bad"])))
    if r["bad"]:
        print_problem_rooms(r["bad"], clickable)
    if not r["good"]:
        return
    print_level_summary(r["levels"])
    print_param_summary(r["good"], param_names)
    print_param_matrix(r["matrix"], param_names)
    print_issues(r["issues"], clickable, u"Перевірки перед генерацією ТЕП", options["issue_rooms"])
    if options["details"]:
        print_level_details(r["levels"], param_names, clickable)


def print_area_overview(entries):
    table = []
    sum_total = sum_footprint = 0.0
    for e in entries:
        a = e["areas_result"]
        total = scheme_area(a, AREA_SCHEME_TOTAL)
        footprint = scheme_area(a, AREA_SCHEME_FOOTPRINT)
        sum_total += total or 0.0
        sum_footprint += footprint or 0.0
        n_warn = len(a["issues"])
        count_cell = str(len(a["good"])) if a["infos"] else colored(u"немає", COLOR_WARN)
        table.append([e["title"], count_cell, area_cell(total), area_cell(footprint), colored(str(n_warn), COLOR_WARN if n_warn else COLOR_OK)])
    table.append([u"РАЗОМ", u"", fmt(sum_total), fmt(sum_footprint), u""])
    output.print_table(
        table_data=table,
        columns=[u"Файл", u"Area", AREA_SCHEME_TOTAL + u", м²", AREA_SCHEME_FOOTPRINT + u", м²", u"Попередження"],
        title=u"Area по файлах",
    )


def print_area_report(entry, param_names, options):
    a = entry["areas_result"]
    if not a["infos"]:
        return
    clickable = not entry["is_link"]
    icon = u"🔗" if entry["is_link"] else u"📄"
    output.print_md(u"### {} {} - Area".format(icon, entry["title"]))
    rows = []
    for s in a["schemes"]:
        for area_type in sorted(s["by_type"]):
            rows.append([s["name"], area_type, fmt(s["by_type"][area_type])])
        rows.append([u"**{}**".format(s["name"]), u"**разом**", u"**{}**".format(fmt(s["area_m2"]))])
    output.print_table(
        table_data=rows,
        columns=[u"Схема", u"Тип Area", u"Площа, м²"],
        title=u"Площі по схемах")
    if a["bad"]:
        print_problem_rooms(a["bad"], clickable, u"Area")
    for s in a["schemes"]:
        print_level_summary(s["levels"], u"Схема «{}» - по рівнях".format(s["name"]), u"Area")
        if param_names:
            print_param_matrix(s["matrix"], param_names)
        if options["area_details"]:
            print_level_details(s["levels"], param_names, clickable)
    print_issues(a["issues"], clickable, u"Перевірки Area", options["issue_rooms"])


def print_area_section(model, options):
    output.print_md(u"---")
    output.print_md(u"# Area")
    if model["missing_schemes"]:
        all_schemes = sorted(set(n for e in model["entries"] for n in e["areas_result"]["scheme_names"]))
        for name in model["missing_schemes"]:
            output.print_md(colored(
                u"⚠ У схемі «{}» немає жодної Area в усіх завантажених файлах - показник не порахується. "
                u"Схеми у файлах: {}".format(name, u", ".join(all_schemes) or u"немає"), COLOR_WARN))
    if model["unknown_area_params"]:
        output.print_md(colored(u"⚠ Цих параметрів Area немає в жодному файлі, їх пропущено: {}".format( u", ".join(model["unknown_area_params"])), COLOR_WARN))
    print_area_overview(model["entries"])
    for entry in model["entries"]:
        print_area_report(entry, model["area_param_names"], options)


def print_geometry_summary(entries):
    table = []
    mismatches = []
    for e in entries:
        g = e["geometry"]
        good_rooms = len(e["result"]["good"])
        rooms_cell = u"{}/{}".format(len(g["rooms"]), good_rooms)
        if len(g["rooms"]) < good_rooms:
            rooms_cell = colored(rooms_cell, COLOR_WARN)
        bad = sorted((v["number"] for v in g["rooms"].values() if v["mismatch"]), key=natural_key)
        bad_cell = colored(str(len(bad)), COLOR_WARN) if bad else u"0"
        if bad:
            mismatches.append((e["title"], bad))
        box = loops_bbox([l for v in g["rooms"].values() for l in v["loops"]])
        size = u"{:.1f} × {:.1f}".format(box[2] - box[0], box[3] - box[1]) if box else u"-"
        cuts = sum(len(v) for v in g["structure"].values())
        failed = colored(str(g["failed"]), COLOR_WARN) if g["failed"] else u"0"
        table.append([e["title"], rooms_cell, bad_cell, str(len(g["areas"])), str(cuts),
                      str(g["bands"]), str(g["skipped"]), failed, str(len(g["levels"])),
                      size, u"{:.1f}".format(g["seconds"])])
    output.print_table(
        table_data=table,
        columns=[u"Файл", u"Контури кімнат", u"Контур ≠ площа", u"Контури Area",
                 u"Перерізи стін/колон", u"Стіни смугою", u"Пропущено (Отвір/Відстійник)",
                 u"Не вдалося розрізати", u"Рівнів", u"Габарит кімнат, м", u"Час, с"],
        title=u"Геометрія для планів",
    )
    for title, numbers in mismatches:
        shown = u", ".join(numbers[:20]) + (u" …" if len(numbers) > 20 else u"")
        output.print_md(u"**{}** - контур не збігається з площею: {}".format(title, shown))


def print_plan_preview(entry, level_name, width_px=700.0):
    g = entry["geometry"]
    level_id = next((k for k, v in g["levels"].items() if v["name"] == level_name), None)
    if level_id is None:
        output.print_md(u"_{}: рівня «{}» немає._".format(entry["title"], level_name))
        return
    plan = plan_for_level(g, level_id)
    if plan["bbox"] is None:
        return
    min_x, min_y, max_x, max_y = plan["bbox"]
    scale = width_px / max(max_x - min_x, 0.001)
    height_px = (max_y - min_y) * scale
    svg = [u'<svg xmlns="http://www.w3.org/2000/svg" width="{:.0f}" height="{:.0f}" '
           u'style="background:#ffffff">'.format(width_px, height_px)]
    for room in plan["rooms"].values():
        svg.append(u'<path d="{}" fill="#CFE3F7" stroke="#4A7FB5" stroke-width="0.8" '
                   u'fill-rule="evenodd"/>'.format(svg_path(room["loops"], scale, min_x, max_y)))
    if plan["structure"]:
        svg.append(u'<path d="{}" fill="#333333" fill-rule="nonzero"/>'.format(
            svg_path(plan["structure"], scale, min_x, max_y)))
    svg.append(u"</svg>")
    output.print_md(u"### План «{}» - {} (кімнат: {}, стін/колон: {})".format(
        level_name, entry["title"], len(plan["rooms"]), len(plan["structure"])))
    output.print_html(u"".join(svg))


def print_report(model, options):
    output.print_md(u"# Перевірка ТЕП")
    status_text = u"Джерело GUID і одиниць: {}".format(model["lib_status"])
    output.print_md(colored(status_text, COLOR_WARN) if model["lib_failed"] else u"_{}_".format(status_text))
    output.print_md(u"_Збір даних: {:.1f} с · аналіз: {:.1f} с_".format(
        model["collect_seconds"], model["analyze_seconds"]))
    print_files_overview(model["entries"])
    if model["revit_too_old"]:
        output.print_md(colored(
            u"✗ Revit {}: генератор ТЕП розрахований на {}+ і може впасти на створенні таблиці. "
            u"Оновіть модель до {}.".format(model["revit_version"], MIN_REVIT_VERSION, MIN_REVIT_VERSION),
            COLOR_ERR))
    if model["unloaded"]:
        print_unloaded_links(model["unloaded"])
    if model["unknown_params"]:
        output.print_md(colored(u"⚠ Цих параметрів немає в жодному файлі, їх пропущено: {}".format(
            u", ".join(model["unknown_params"])), COLOR_WARN))
    if options["param_catalog"]:
        print_param_catalog(model["catalog"], len(model["entries"]))
    for entry in model["entries"]:
        print_document_report(entry, model["param_names"], options)
    print_area_section(model, options)
    if options["geometry_summary"]:
        print_geometry_summary(model["entries"])
    if options["plan_preview"]:
        for entry in model["entries"]:
            print_plan_preview(entry, options["plan_preview"])


# ── PDF ─────────────────────────────────────────────────────


def export_file_name(title, full_stem=False):
    stem = file_steam(title)
    prefix = stem if full_stem else (stem.split(u"_")[0] or stem)
    name = u"{}_{}_{}.pdf".format(time.strftime("%y%m%d"), prefix, EXPORT_SUFFIX)
    return _BAD_FILE_CHARS.sub(u"_", name)


def _pdf_num(v):
    text = u"%.2f" % v
    text = text.rstrip(u"0").rstrip(u".")
    return u"0" if text in (u"", u"-0", u"-") else text


def pdf_content_steps(h_mm, groups, gstates, out):
    k = PT_PER_MM
    total = float(sum(len(ops) for ops, _ in groups)) or 1.0
    n = 0
    for ops, (s, ox, oy) in groups:
        out.append(u"q %s 0 0 %s %s %s cm 1 j 1 J" % (_pdf_num(k * s), _pdf_num(-k * s),
                                                    _pdf_num(k * ox), _pdf_num(k * (h_mm - oy))))
        for loops, fill, stroke, rule, stroke_mm in ops:
            n += 1
            if n % PDF_STEP_OPS == 0:
                yield n / total
            if not loops or (fill is None and stroke is None):
                continue
            alpha = (fill[3] if fill else 1.0, stroke[3] if stroke else 1.0)
            alpha = (round(alpha[0], 3), round(alpha[1], 3))
            if alpha not in gstates:
                gstates[alpha] = u"GS%d" % len(gstates)
            out.append(u"/%s gs" % gstates[alpha])
            if fill:
                out.append(u"%s %s %s rg" % tuple(_pdf_num(c) for c in fill[:3]))
            if stroke:
                out.append(u"%s %s %s RG %s w" % (_pdf_num(stroke[0]), _pdf_num(stroke[1]),
                                                  _pdf_num(stroke[2]), _pdf_num(stroke_mm / s)))
            for loop in loops:
                out.append(u"%s %s m" % (_pdf_num(loop[0][0]), _pdf_num(loop[0][1])))
                out.extend(u"%s %s l" % (_pdf_num(x), _pdf_num(y)) for x, y in loop[1:])
                out.append(u"h")
            even = rule == "eo"
            if fill and stroke:
                out.append(u"B*" if even else u"B")
            elif fill:
                out.append(u"f*" if even else u"f")
            else:
                out.append(u"S")
        out.append(u"Q")
    yield 1.0


def pdf_content(h_mm, groups, gstates):
    out = []
    for _ in pdf_content_steps(h_mm, groups, gstates, out):
        pass
    return u"\n".join(out)


# ── UI Helpers: пензлі, кольори, анімації ───────────────────


def tour_flatten(groups, keep=None):
    steps = []
    for g, group in enumerate(groups):
        subs = [s for s in (group.get("steps") or [group]) if keep is None or keep(s)]
        for k, step in enumerate(subs):
            item = dict(step)
            item["group"] = g
            item["group_title"] = group["title"]
            item["group_size"] = len(subs)
            item["close"] = group.get("close") or []
            item["num"] = u"{}".format(g + 1) if len(subs) == 1 else u"{}.{}".format(g + 1, k + 1)
            steps.append(item)
    return steps


def _iso_icon_data():
    parts = []
    for k in range(16):
        a = math.radians(k * 22.5 - 90.0)
        ca, sa = math.cos(a), math.sin(a)
        if k % 2 == 0:                                      # крапка
            x, y = 8.0 + 6.6 * ca, 8.0 + 6.6 * sa
            parts.append(u"M{:.2f},{:.2f} L{:.2f},{:.2f}".format(x, y, x + 0.01, y))
        else:                                               # риска до центру
            parts.append(u"M{:.2f},{:.2f} L{:.2f},{:.2f}".format(
                8.0 + 4.3 * ca, 8.0 + 4.3 * sa, 8.0 + 6.9 * ca, 8.0 + 6.9 * sa))
    return u" ".join(parts)


def fit_icon(canvas, grid):
    if grid > 0 and abs(grid - ICON_PX) > 0.01:
        k = ICON_PX / grid
        canvas.LayoutTransform = ScaleTransform(k, k)


def button_box(font, icon):
    lh = icon if font <= 12 else max(icon, round(font * 1.25))
    py = round(BUTTON_PY_EM * font)
    px = round(py + (lh - BUTTON_CAP_EM * font) / 2.0)
    return lh + 2 * py + 2, py, px, lh                 # + рамка 1 px зверху й знизу


def wpf_brush(hex_color):
    brush = SolidColorBrush(ColorConverter.ConvertFromString(hex_color))
    brush.Freeze()
    return brush


def brush_rgba(brush):
    c = brush.Color
    return (c.R / 255.0, c.G / 255.0, c.B / 255.0, c.A / 255.0)


def unique_color(index):
    if index < len(VALUE_PALETTE):
        return VALUE_PALETTE[index].lstrip(u"#")
    extra = index - len(VALUE_PALETTE)
    hue = (extra * 0.618034 + 0.07) % 1.0
    lightness = VALUE_EXTRA_LIGHTNESS[extra % len(VALUE_EXTRA_LIGHTNESS)]
    r, g, b = colorsys.hls_to_rgb(hue, lightness, VALUE_EXTRA_SATURATION)
    return u"{:02X}{:02X}{:02X}".format(int(r * 255), int(g * 255), int(b * 255))


def tinted_brushes(rgb, fill_alpha, select_alpha):
    rgb = rgb.lstrip(u"#")
    return (wpf_brush(u"#" + fill_alpha + rgb),
            wpf_brush(u"#" + select_alpha + rgb),
            wpf_brush(u"#FF" + rgb))


def motion_on():
    try:
        return bool(SystemParameters.ClientAreaAnimation)
    except Exception:
        return True


def motion_ms(ms):
    return ms if motion_on() else 0


def ui_ease(mode=EasingMode.EaseOut):
    if mode == EasingMode.EaseOut:
        ease = QuinticEase()
    else:
        ease = CubicEase()
        mode = EasingMode.EaseInOut                 # EaseIn теж сюди: старт не має бути повільним
    ease.EasingMode = mode
    return ease


def _tween_at(target, prop, to, ms, delay=0, done=None, mode=EasingMode.EaseOut):
    animation = DoubleAnimation(to, Duration(TimeSpan.FromMilliseconds(motion_ms(ms))))
    if delay:
        animation.BeginTime = TimeSpan.FromMilliseconds(motion_ms(delay))
    animation.EasingFunction = ui_ease(mode)
    if done is not None:
        animation.Completed += done
    target.BeginAnimation(prop, animation)


def _place_box(element, box):
    Canvas.SetLeft(element, box[0])
    Canvas.SetTop(element, box[1])
    element.Width = box[2]
    element.Height = box[3]


def _anim_to(target, prop, a, b, begin, ms, ease=EasingMode.EaseInOut):
    animation = DoubleAnimation(float(a), float(b), Duration(TimeSpan.FromMilliseconds(motion_ms(ms))))
    animation.BeginTime = TimeSpan.FromMilliseconds(motion_ms(begin))
    if ease is not None:
        animation.EasingFunction = ui_ease(ease)
    target.BeginAnimation(prop, animation)


def _move_box(element, a, b, begin, ms, size=True):
    pairs = [(Canvas.LeftProperty, a[0], b[0]), (Canvas.TopProperty, a[1], b[1])]
    if size:
        pairs += [(FrameworkElement.WidthProperty, a[2], b[2]), (FrameworkElement.HeightProperty, a[3], b[3])]
    for prop, start, end in pairs:
        if abs(start - end) > 0.01:
            _anim_to(element, prop, start, end, begin, ms)


def _show_at(element, begin):
    _anim_to(element, UIElement.OpacityProperty, 0.0, 1.0, begin, 0, None)


# ── UI Helpers: фігури й текст для вікна та PDF ─────────────


def svg_path(loops, scale, min_x, max_y):
    parts = []
    for loop in loops:
        pts = [u"{:.1f},{:.1f}".format((x - min_x) * scale, (max_y - y) * scale) for x, y in loop]
        parts.append(u"M" + u" L".join(pts) + u" Z")
    return u" ".join(parts)


def text_loops(text, size, bold=False):
    key = (text, size, bold)
    if key not in _TEXT_CACHE:
        face = Typeface(FontFamily(PDF_FONT), FontStyles.Normal,
                        FontWeights.SemiBold if bold else FontWeights.Normal, FontStretches.Normal)
        ft = FormattedText(text, CultureInfo.CurrentUICulture, FlowDirection.LeftToRight,
                           face, size, Brushes.Black)
        flat = ft.BuildGeometry(Point(0, 0)).GetFlattenedPathGeometry(size * 0.002,
                                                                      ToleranceType.Absolute)
        loops = []
        for fig in flat.Figures:
            pts = [(fig.StartPoint.X, fig.StartPoint.Y)]
            for seg in fig.Segments:
                if isinstance(seg, PolyLineSegment):
                    pts.extend((p.X, p.Y) for p in seg.Points)
                elif isinstance(seg, LineSegment):
                    pts.append((seg.Point.X, seg.Point.Y))
            if len(pts) > 2:
                loops.append(pts)
        _TEXT_CACHE[key] = (loops, ft.WidthIncludingTrailingWhitespace, ft.Height)
    return _TEXT_CACHE[key]


def fit_text(text, size, bold, max_px):
    if text_loops(text, size, bold)[1] <= max_px:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if text_loops(text[:mid].rstrip() + u"…", size, bold)[1] <= max_px:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + u"…"


def ink_left(loops):
    xs = [x for loop in loops for x, y in loop]
    if not xs:
        return loops, 0.0
    left = min(xs)
    return shift_loops(loops, -left, 0.0), max(xs) - left


def rounded_rect(x, y, w, h, r, steps=6):
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90.0), (x + w - r, y + h - r, 0.0),
                       (x + r, y + h - r, 90.0), (x + r, y + r, 180.0)):
        for i in range(steps + 1):
            a = Math.PI * (a0 + 90.0 * i / steps) / 180.0
            pts.append((cx + r * Math.Cos(a), cy + r * Math.Sin(a)))
    return [pts]


def _resample(pts, n):
    acc = [0.0]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        acc.append(acc[-1] + Math.Sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2))
    total = acc[-1] or 1.0
    out, j = [], 0
    for i in range(n):
        target = total * i / (n - 1.0)
        while j < len(acc) - 2 and acc[j + 1] < target:
            j += 1
        seg = (acc[j + 1] - acc[j]) or 1.0
        k = min(max((target - acc[j]) / seg, 0.0), 1.0)
        (xa, ya), (xb, yb) = pts[j], pts[j + 1]
        out.append((xa + (xb - xa) * k, ya + (yb - ya) * k))
    return out


def _quad(p0, c, p1, steps):
    return [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * c[0] + u * u * p1[0],
             (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * c[1] + u * u * p1[1])
            for u in (i / float(steps) for i in range(steps + 1))]


def notched_corner(x0, y0, w, h, r, cx, cy, R, s, t, n=64):
    x1 = x0 + w
    ax = cx - Math.Sqrt(max(R * R - (cy - y0) ** 2, 0.0))
    by = cy + Math.Sqrt(max(R * R - (x1 - cx) ** 2, 0.0))
    start, end = (ax - s, y0), (x1, by + s)
    plain = [start, (x1 - r, y0)]
    plain += [(x1 - r + r * Math.Sin(a), y0 + r - r * Math.Cos(a))
              for a in (Math.PI / 2 * i / 16.0 for i in range(1, 16))]
    plain += [(x1, y0 + r), end]
    if t <= 0.0:
        return _resample(plain, n)
    ta = Math.Atan2(y0 - cy, ax - cx)
    tb = Math.Atan2(by - cy, x1 - cx)
    sweep = (ta - tb) % (2 * Math.PI)
    d = min(s / R, sweep / 4.0)
    a1, a2 = ta - d, ta - sweep + d                            # дуга йде проти годинникової
    p1 = (cx + R * Math.Cos(a1), cy + R * Math.Sin(a1))
    p2 = (cx + R * Math.Cos(a2), cy + R * Math.Sin(a2))
    notch = _quad(start, (ax, y0), p1, 8)
    notch += [(cx + R * Math.Cos(a1 + (a2 - a1) * i / 32.0), cy + R * Math.Sin(a1 + (a2 - a1) * i / 32.0))
              for i in range(1, 32)]
    notch += _quad(p2, (x1, by), end, 8)
    a, b = _resample(plain, n), _resample(notch, n)
    return [(pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t) for pa, pb in zip(a, b)]


def notched_geometry(x0, y0, w, h, r, cx, cy, R, s, t=1.0):
    x1, y1 = x0 + w, y0 + h
    pts = List[Point]()
    for x, y in notched_corner(x0, y0, w, h, r, cx, cy, R, s, t):
        pts.Add(Point(x, y))
    geo = StreamGeometry()
    ctx = geo.Open()
    ctx.BeginFigure(Point(x0 + r, y0), True, True)
    ctx.PolyLineTo(pts, True, True)
    ctx.LineTo(Point(x1, y1 - r), True, True)
    ctx.ArcTo(Point(x1 - r, y1), Size(r, r), 0.0, False, SweepDirection.Clockwise, True, True)
    ctx.LineTo(Point(x0 + r, y1), True, True)
    ctx.ArcTo(Point(x0, y1 - r), Size(r, r), 0.0, False, SweepDirection.Clockwise, True, True)
    ctx.LineTo(Point(x0, y0 + r), True, True)
    ctx.ArcTo(Point(x0 + r, y0), Size(r, r), 0.0, False, SweepDirection.Clockwise, True, True)
    ctx.Close()
    geo.Freeze()
    return geo


def _content_pieces(lines, size):
    piece, length = [], 0
    for line in lines:
        piece.append(line)
        length += len(line) + 1
        if length >= size:
            yield u"\n".join(piece)
            piece, length = [], 0
    if piece:
        yield u"\n".join(piece)


def inset_geometry(geometry, inset):
    pen = Pen(None, inset * 2.0)
    pen.LineJoin = PenLineJoin.Miter
    widened = geometry.GetWidenedPathGeometry(pen, 0.05, ToleranceType.Absolute)
    inner = WpfGeometry.Combine(geometry, widened, GeometryCombineMode.Exclude, None,
                                0.05, ToleranceType.Absolute)
    if inner.IsEmpty():
        return None
    inner.Freeze()
    return inner


# ── UI Helpers: анімації тексту ─────────────────────────────


def _swap_anim(target, prop, to, delay, ease_in=False, done=None):
    animation = DoubleAnimation(to, Duration(TimeSpan.FromMilliseconds(motion_ms(SWAP_ANIM_MS))))
    animation.BeginTime = TimeSpan.FromMilliseconds(motion_ms(delay))
    animation.EasingFunction = ui_ease()
    if done is not None:
        animation.Completed += done
    target.BeginAnimation(prop, animation)


def _swap_blur(radius):
    blur = BlurEffect()
    blur.Radius = radius
    blur.RenderingBias = RenderingBias.Performance
    return blur


def _lcs_pairs(a, b):
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            dp[i][j] = dp[i + 1][j + 1] + 1 if a[i] == b[j] else max(dp[i + 1][j], dp[i][j + 1])
    pairs, i, j = {}, 0, 0
    while i < n and j < m:
        if a[i] == b[j]:
            pairs[i] = j
            i += 1
            j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            i += 1
        else:
            j += 1
    return pairs


def _morph_layout(text, widths, max_w, line_h):
    pos = [None] * len(text)
    x = y = right = 0.0
    i = 0
    while i < len(text):
        j = i
        while j < len(text) and text[j] != u" ":
            j += 1
        word_w = sum(widths[i:j])
        if x > 0 and x + word_w > max_w:                    # слово не влазить - на новий рядок
            x = 0.0
            y += line_h
        for k in range(i, j):
            pos[k] = (x, y)
            x += widths[k]
        right = max(right, x)
        if j < len(text):                                   # пробіл після слова
            pos[j] = (x, y)
            x += widths[j]
            j += 1
        i = j
    return pos, right, (y + line_h if text else 0.0)


# ── Diagnostics: заміри швидкодії ───────────────────────────


def probe_bare():
    from System.Windows import Window as BareWindow
    from System.Windows.Media import RenderCapability
    from System.Windows.Threading import Dispatcher
    from System.Threading import Thread, ThreadStart, ApartmentState

    print(u"відеокарта для WPF: рівень {} (2 - повністю апаратно, 0 - програмно)".format(RenderCapability.Tier >> 16))
    main = Dispatcher.CurrentDispatcher

    def say(line):
        print(line)

    def measure(title, on_done):
        win = BareWindow()
        win.Title = title
        win.Width, win.Height = 800, 600
        win.Background = Brushes.Black
        state = {"start": time.time(), "last": None, "rendered": None, "frames": []}

        def frame(sender, args):
            rendered = args.RenderingTime.TotalMilliseconds
            if rendered == state["rendered"]:
                return
            state["rendered"] = rendered
            now = time.time()
            if state["last"] is not None:
                state["frames"].append((now - state["last"]) * 1000.0)
            state["last"] = now
            if now - state["start"] < PROBE_STATE_S:
                return
            CompositionTarget.Rendering -= frame
            frames = sorted(state["frames"][5:] or [0.0])
            p95 = frames[int(len(frames) * 0.95) - 1] if len(frames) > 1 else frames[0]
            line = u"{:<48} середній {:>5.0f} мс, P95 {:>5.0f} мс, найдовший {:>5.0f} мс".format(
                title, sum(frames) / len(frames), p95, frames[-1])
            win.Close()
            on_done(line)

        CompositionTarget.Rendering += frame
        win.Show()

    def in_thread():
        def done(line):
            main.BeginInvoke(Action(lambda: say(line)))         # друкуємо з потоку Revit
            Dispatcher.CurrentDispatcher.BeginInvokeShutdown(DispatcherPriority.Background)
        measure(u"порожнє вікно, окремий потік", done)
        Dispatcher.Run()

    def after_main(line):
        say(line)
        worker = Thread(ThreadStart(in_thread))
        worker.SetApartmentState(ApartmentState.STA)
        worker.IsBackground = True
        worker.Start()

    measure(u"порожнє вікно, потік Revit", after_main)


def trace_lag(cls):
    import types
    calls = {}                                              # назва -> [скільки разів, мс]
    busy = {"depth": 0, "ms": 0.0}                          # увесь час нашого коду (без подвійного рахунку)

    def wrap(name, fn):
        def wrapper(*args, **kwargs):
            busy["depth"] += 1
            t0 = time.time()
            try:
                return fn(*args, **kwargs)
            finally:
                busy["depth"] -= 1
                ms = (time.time() - t0) * 1000.0
                entry = calls.setdefault(name, [0, 0.0])
                entry[0] += 1
                entry[1] += ms
                if busy["depth"] == 0:
                    busy["ms"] += ms
        wrapper.__name__ = fn.__name__
        return wrapper

    for name, fn in list(cls.__dict__.items()):
        if isinstance(fn, types.FunctionType) and not name.startswith("__"):
            setattr(cls, name, wrap(name, fn))
    return calls, busy


def watch_lag(window, calls, busy):
    state = {"until": 0.0, "on": False, "last": None, "rendered": None,
             "frames": [], "lines": [], "slow_with": {}, "all_with": {}, "slow": 0}

    def frame(sender, args):
        rendered = args.RenderingTime.TotalMilliseconds
        if rendered == state["rendered"]:
            return                                          # той самий кадр - подія вдруге
        state["rendered"] = rendered
        now = time.time()
        if state["last"] is not None:
            ms = (now - state["last"]) * 1000.0
            state["frames"].append(ms)
            for name in calls:
                state["all_with"][name] = state["all_with"].get(name, 0) + 1
            if ms >= LAG_FRAME_MS:
                state["slow"] += 1
                for name in calls:
                    state["slow_with"][name] = state["slow_with"].get(name, 0) + 1
                top = sorted(calls.items(), key=lambda kv: -kv[1][1])[:4]
                ours = u", ".join(u"{} x{} {:.0f} мс".format(n, c, t) for n, (c, t) in top)
                state["lines"].append(u"кадр {:>4.0f} мс | наш код {:>3.0f} мс{} | решта {:>4.0f} мс".format(
                    ms, busy["ms"], (u": " + ours) if ours else u" (нічого)", max(0.0, ms - busy["ms"])))
        state["last"] = now
        calls.clear()
        busy["ms"] = 0.0
        if now > state["until"]:
            stop()

    def report():
        frames = sorted(state["frames"])
        if not frames:
            return
        p95 = frames[int(len(frames) * 0.95) - 1] if len(frames) > 1 else frames[0]
        print(u"── {} кадрів: середній {:.0f} мс, P95 {:.0f} мс, найдовший {:.0f} мс, повільних {}".format(
            len(frames), sum(frames) / len(frames), p95, frames[-1], state["slow"]))
        for line in state["lines"][:LAG_LINES]:
            print(line)
        if state["slow"]:
            print(u"   у скількох повільних кадрах працювала функція (і в скількох кадрах загалом):")
            blame = sorted(state["slow_with"].items(), key=lambda kv: -kv[1])[:8]
            for name, n in blame:
                print(u"     {:<28} {:>3} з {} повільних   (усього в {} кадрах)".format(
                    name, n, state["slow"], state["all_with"].get(name, 0)))

    def stop():
        if not state["on"]:
            return
        state["on"] = False
        CompositionTarget.Rendering -= frame
        report()
        state.update({"last": None, "rendered": None, "frames": [], "lines": [],
                      "slow_with": {}, "all_with": {}, "slow": 0})

    def arm(sender, args):
        state["until"] = time.time() + LAG_ARM_S
        if not state["on"]:
            state["on"] = True
            calls.clear()
            busy["ms"] = 0.0
            CompositionTarget.Rendering += frame

    window.PreviewMouseMove += arm
    window.PreviewMouseWheel += arm
    window.PreviewMouseDown += arm
    window.PreviewKeyDown += arm
    window.Closed += lambda s, e: stop()                    # не лишаємо обробник після закриття (engine persistent)


def probe_layers(window):
    def hide(element):
        return lambda on: setattr(element, "Visibility", Visibility.Visible if on else Visibility.Collapsed)

    def no_hit(element):
        return lambda on: setattr(element, "IsHitTestVisible", on)

    def glass_hosts(on):
        for host, blur, brush, radius in window._glass:
            host.Visibility = Visibility.Visible if on else Visibility.Collapsed

    suspects = [
        (u"усе як є", []),
        (u"план не перевіряє мишку (IsHitTestVisible)", [no_hit(window.PlanCanvas)]),
        (u"без плану (PlanCanvas сховано)", [hide(window.PlanCanvas)]),
        (u"без скла (усі скляні підкладки сховано)", [glass_hosts]),
        (u"без сітки й порожнього стану", [hide(window.PlanGrid), hide(window.EmptyLayer)]),
        (u"порожнє вікно (увесь вміст сховано)", [hide(window.Content)]),
        (u"усе як є (ще раз)", []),
    ]
    state = {"i": -1, "start": time.time(), "last": None, "rendered": None, "frames": []}
    print(u"── заміри частин вікна (не рухайте мишку ~25 с)")

    def frame(sender, args):
        rendered = args.RenderingTime.TotalMilliseconds
        if rendered == state["rendered"]:
            return
        state["rendered"] = rendered
        now = time.time()
        if state["last"] is not None:
            state["frames"].append((now - state["last"]) * 1000.0)
        state["last"] = now
        if now - state["start"] < PROBE_STATE_S:
            return
        if state["i"] >= 0:
            name, toggles = suspects[state["i"]]
            frames = sorted(state["frames"][5:] or [0.0])
            p95 = frames[int(len(frames) * 0.95) - 1] if len(frames) > 1 else frames[0]
            print(u"{:<46} середній {:>5.0f} мс, P95 {:>5.0f} мс".format(name, sum(frames) / len(frames), p95))
            for toggle in toggles:
                toggle(True)
        state["i"] += 1
        if state["i"] >= len(suspects):
            CompositionTarget.Rendering -= frame
            print(u"── заміри закінчено")
            return
        for toggle in suspects[state["i"]][1]:
            toggle(False)
        state["start"] = now
        state["frames"] = []

    CompositionTarget.Rendering += frame


def probe_cache(window):
    src = PresentationSource.FromVisual(window)
    dpi = src.CompositionTarget.TransformToDevice.M11 if src is not None else 1.0

    def hide(element):
        return lambda on: setattr(element, "Visibility", Visibility.Visible if on else Visibility.Collapsed)

    def cache(element):
        def toggle(on):
            if on:
                element.CacheMode = None
            else:
                bitmap = BitmapCache()
                bitmap.RenderAtScale = dpi                 # чітко на моніторі з масштабом 125/150%
                element.CacheMode = bitmap
        return toggle

    def grid_hint(on):
        brush = window.PlanGrid.Fill
        if brush is not None:
            RenderOptions.SetCachingHint(brush, CachingHint.Unspecified if on else CachingHint.Cache)

    suspects = [
        (u"усе як є", []),
        (u"сітка: пензель зберігається (CachingHint)", [grid_hint]),
        (u"сітка: картинкою (BitmapCache)", [cache(window.PlanGrid)]),
        (u"план: картинкою (BitmapCache)", [cache(window.PlanCanvas)]),
        (u"усе полотно: картинкою (BitmapCache)", [cache(window.PlanViewport)]),
        (u"сітка + план картинкою", [grid_hint, cache(window.PlanCanvas)]),
        (u"без сітки й плану (для порівняння)", [hide(window.PlanGrid), hide(window.PlanCanvas)]),
        (u"усе як є (ще раз)", []),
    ]
    state = {"i": -1, "start": time.time(), "last": None, "rendered": None, "frames": []}
    print(u"── F7: заміри кешу (не рухайте мишку ~30 с)")

    def frame(sender, args):
        rendered = args.RenderingTime.TotalMilliseconds
        if rendered == state["rendered"]:
            return
        state["rendered"] = rendered
        now = time.time()
        if state["last"] is not None:
            state["frames"].append((now - state["last"]) * 1000.0)
        state["last"] = now
        if now - state["start"] < PROBE_STATE_S:
            return
        if state["i"] >= 0:
            name, toggles = suspects[state["i"]]
            frames = sorted(state["frames"][5:] or [0.0])
            p95 = frames[int(len(frames) * 0.95) - 1] if len(frames) > 1 else frames[0]
            print(u"{:<46} середній {:>5.0f} мс, P95 {:>5.0f} мс".format(name, sum(frames) / len(frames), p95))
            for toggle in toggles:
                toggle(True)
        state["i"] += 1
        if state["i"] >= len(suspects):
            CompositionTarget.Rendering -= frame
            print(u"── заміри закінчено")
            return
        for toggle in suspects[state["i"]][1]:
            toggle(False)
        state["start"] = now
        state["frames"] = []

    CompositionTarget.Rendering += frame


def probe_dispatch(window):
    hooks = window.Dispatcher.Hooks
    started = {}
    totals = {}
    counts = {"layout": 0, "frames": 0, "rendered": None}
    t0 = time.time()

    def on_start(sender, e):
        started[e.Operation] = time.time()

    def on_done(sender, e):
        begin = started.pop(e.Operation, None)
        if begin is None:
            return
        ms = (time.time() - begin) * 1000.0
        entry = totals.setdefault(str(e.Operation.Priority), [0, 0.0, 0.0])
        entry[0] += 1
        entry[1] += ms
        entry[2] = max(entry[2], ms)

    def on_layout(sender, e):
        counts["layout"] += 1

    def on_frame(sender, args):
        rendered = args.RenderingTime.TotalMilliseconds
        if rendered != counts["rendered"]:
            counts["rendered"] = rendered
            counts["frames"] += 1

    def stop():
        hooks.OperationStarted -= on_start
        hooks.OperationCompleted -= on_done
        window.LayoutUpdated -= on_layout
        CompositionTarget.Rendering -= on_frame
        span = (time.time() - t0) * 1000.0
        busy = sum(entry[1] for entry in totals.values())
        print(u"── F6: {:.0f} мс, кадрів {} (у середньому {:.0f} мс на кадр)".format(
            span, counts["frames"], span / max(1, counts["frames"])))
        print(u"   потік вікна зайнятий {:.0f} мс ({:.0f}% часу)".format(busy, busy / span * 100.0))
        for key, (n, ms, longest) in sorted(totals.items(), key=lambda kv: -kv[1][1]):
            print(u"   {:<16} {:>4} разів, разом {:>6.0f} мс, найдовше {:>5.0f} мс".format(key, n, ms, longest))
        print(u"   розкладка (LayoutUpdated): {} разів".format(counts["layout"]))

    hooks.OperationStarted += on_start
    hooks.OperationCompleted += on_done
    window.LayoutUpdated += on_layout
    CompositionTarget.Rendering += on_frame
    print(u"── F6: міряю 5 с")
    window._later(PROBE_DISPATCH_MS, stop)


def probe_mode(window):
    from System.Windows.Interop import RenderMode
    src = PresentationSource.FromVisual(window)
    removed = []

    def effects(on):
        if on:
            for element, effect in removed:
                element.Effect = effect
            del removed[:]
            return

        def walk(el):
            for i in range(VisualTreeHelper.GetChildrenCount(el)):
                child = VisualTreeHelper.GetChild(el, i)
                if isinstance(child, UIElement):
                    if child.Effect is not None:
                        removed.append((child, child.Effect))
                        child.Effect = None
                    if child is not window.PlanCanvas:
                        walk(child)
        walk(window.Content)
        print(u"   (вимкнено ефектів: {})".format(len(removed)))

    def hide(element):
        return lambda on: setattr(element, "Visibility", Visibility.Visible if on else Visibility.Collapsed)

    def software(on):
        src.CompositionTarget.RenderMode = RenderMode.Default if on else RenderMode.SoftwareOnly

    suspects = [
        (u"усе як є", []),
        (u"без ефектів (тіні, розмиття)", [effects]),
        (u"без сітки полотна", [hide(window.PlanGrid)]),
        (u"програмне малювання (без відеокарти)", [software]),
        (u"усе як є (ще раз)", []),
    ]
    state = {"i": -1, "start": time.time(), "last": None, "rendered": None, "frames": []}
    print(u"── F5: заміри відеочастини (не рухайте мишку ~15 с)")

    def frame(sender, args):
        rendered = args.RenderingTime.TotalMilliseconds
        if rendered == state["rendered"]:
            return
        state["rendered"] = rendered
        now = time.time()
        if state["last"] is not None:
            state["frames"].append((now - state["last"]) * 1000.0)
        state["last"] = now
        if now - state["start"] < PROBE_STATE_S:
            return
        if state["i"] >= 0:
            name, toggles = suspects[state["i"]]
            frames = sorted(state["frames"][5:] or [0.0])
            p95 = frames[int(len(frames) * 0.95) - 1] if len(frames) > 1 else frames[0]
            print(u"{:<46} середній {:>5.0f} мс, P95 {:>5.0f} мс".format(name, sum(frames) / len(frames), p95))
            for toggle in toggles:
                toggle(True)
        state["i"] += 1
        if state["i"] >= len(suspects):
            CompositionTarget.Rendering -= frame
            print(u"── заміри закінчено")
            return
        for toggle in suspects[state["i"]][1]:
            toggle(False)
        state["start"] = now
        state["frames"] = []

    CompositionTarget.Rendering += frame


def probe_clips(window):
    saved = {}

    def walk(el, out):
        for i in range(VisualTreeHelper.GetChildrenCount(el)):
            child = VisualTreeHelper.GetChild(el, i)
            if isinstance(child, UIElement):
                clip = child.Clip
                if clip is not None and not (isinstance(clip, RectangleGeometry) and clip.RadiusX == 0):
                    out.append(child)
                if child is not window.PlanCanvas:
                    walk(child, out)

    def unclip(name, elements):
        def toggle(on):
            if on:
                for element in elements():
                    if element in saved:
                        element.Clip = saved.pop(element)
                return
            found = elements()
            for element in found:
                saved[element] = element.Clip
                element.Clip = None
            print(u"   ({}: знято обрізок {})".format(name, len(found)))
        return toggle

    def everywhere():
        out = []
        walk(window.Content, out)
        return out + [el for el in saved if el not in out]

    suspects = [
        (u"усе як є", []),
        (u"полотно без заокругленої обрізки", [unclip(u"полотно", lambda: [window.PlanContent])]),
        (u"скло без заокруглених обрізок", [unclip(u"скло", lambda: [h for h, b, r, rad in window._glass])]),
        (u"усі заокруглені обрізки зняті", [unclip(u"усі", everywhere)]),
        (u"усе як є (ще раз)", []),
    ]
    state = {"i": -1, "start": time.time(), "last": None, "rendered": None, "frames": []}
    print(u"── F4: заміри обрізок (не рухайте мишку ~15 с)")

    def frame(sender, args):
        rendered = args.RenderingTime.TotalMilliseconds
        if rendered == state["rendered"]:
            return
        state["rendered"] = rendered
        now = time.time()
        if state["last"] is not None:
            state["frames"].append((now - state["last"]) * 1000.0)
        state["last"] = now
        if now - state["start"] < PROBE_STATE_S:
            return
        if state["i"] >= 0:
            name, toggles = suspects[state["i"]]
            frames = sorted(state["frames"][5:] or [0.0])
            p95 = frames[int(len(frames) * 0.95) - 1] if len(frames) > 1 else frames[0]
            print(u"{:<46} середній {:>5.0f} мс, P95 {:>5.0f} мс".format(name, sum(frames) / len(frames), p95))
            for toggle in toggles:
                toggle(True)
        state["i"] += 1
        if state["i"] >= len(suspects):
            CompositionTarget.Rendering -= frame
            print(u"── заміри закінчено")
            return
        for toggle in suspects[state["i"]][1]:
            toggle(False)
        state["start"] = now
        state["frames"] = []

    CompositionTarget.Rendering += frame


def arm_probe_key(window):
    def key(sender, args):
        pressed = args.SystemKey if args.Key == Key.System else args.Key   # F10 приходить як системна
        if pressed == Key.F9:
            args.Handled = True
            probe_layers(window)
        elif pressed in (Key.F8, Key.F10):
            args.Handled = True
            probe_tree(window)
        elif pressed == Key.F7:
            args.Handled = True
            probe_cache(window)
        elif pressed == Key.F6:
            args.Handled = True
            probe_dispatch(window)
        elif pressed == Key.F5:
            args.Handled = True
            probe_mode(window)
        elif pressed == Key.F4:
            args.Handled = True
            probe_clips(window)
    window.PreviewKeyDown += key


def probe_tree(window):
    def label(el):
        name = getattr(el, "Name", None)
        return u"{} ({})".format(name, el.GetType().Name) if name else el.GetType().Name

    def kids(el):
        out = []
        for i in range(VisualTreeHelper.GetChildrenCount(el)):
            child = VisualTreeHelper.GetChild(el, i)
            if isinstance(child, UIElement) and child.Visibility == Visibility.Visible:
                out.append(child)
        return out

    print(u"── пошук по дереву (не рухайте мишку, ~1-2 хв)")
    state = {"queue": [None] + kids(window.Content), "results": [], "base": None, "depth": 0,
             "current": None, "start": time.time(), "begun": time.time(), "last": None,
             "rendered": None, "frames": []}

    def finish(text=u"── пошук закінчено"):
        CompositionTarget.Rendering -= frame
        if state["current"] is not None:
            state["current"].Visibility = Visibility.Visible
            state["current"] = None
        print(text)

    def next_level():
        ranked = sorted(state["results"], key=lambda r: -r[0])
        for saved, el in ranked:
            print(u"   {:>5.0f} мс швидше без {}".format(saved, label(el)))
        if not ranked or ranked[0][0] < 10 or state["depth"] >= 6:
            return False
        inside = kids(ranked[0][1])
        while len(inside) == 1:                             # одна дитина - одразу глибше, міряти нема чого
            inside = kids(inside[0])
        if len(inside) < 2:
            print(u"── найдорожчий елемент: {}".format(label(ranked[0][1])))
            return False
        print(u"── всередину {} ({} елементів)".format(label(ranked[0][1]), len(inside)))
        state.update({"queue": [None] + inside[:40], "results": [], "depth": state["depth"] + 1})
        return True

    def step(sender, args):
        rendered = args.RenderingTime.TotalMilliseconds
        if rendered == state["rendered"]:
            return
        state["rendered"] = rendered
        now = time.time()
        if now - state["begun"] > PROBE_TREE_MAX_S:
            finish(u"── пошук зупинено: задовго")
            return
        if state["last"] is not None:
            state["frames"].append((now - state["last"]) * 1000.0)
        state["last"] = now
        if now - state["start"] < PROBE_TREE_S:
            return
        frames = state["frames"][3:] or [0.0]
        ms = sum(frames) / len(frames)
        current = state["current"]
        if current is None:
            state["base"] = ms
            print(u"   усе як є: {:.0f} мс".format(ms))
        else:
            current.Visibility = Visibility.Visible
            state["current"] = None
            state["results"].append((state["base"] - ms, current))
        if not state["queue"] and not next_level():
            finish()
            return
        current = state["queue"].pop(0)
        state["current"] = current
        if current is not None:
            current.Visibility = Visibility.Collapsed
        state["start"] = now
        state["frames"] = []

    def frame(sender, args):
        try:
            step(sender, args)
        except Exception as error:
            finish(u"── пошук зупинився з помилкою: {}".format(error))

    def closed(sender, args):
        if state["current"] is not None or state["queue"]:
            CompositionTarget.Rendering -= frame            # вікно закрили посеред пошуку

    window.Closed += closed
    CompositionTarget.Rendering += frame


def probe_render(window):
    def glass(on):
        for host, blur, brush, radius in window._glass:
            blur.Visibility = Visibility.Visible if on else Visibility.Collapsed

    def show(element):
        return lambda on: setattr(element, "Visibility", Visibility.Visible if on else Visibility.Collapsed)

    src = PresentationSource.FromVisual(window)
    dpi = src.CompositionTarget.TransformToDevice.M11 if src is not None else 1.0

    def cache(element):
        def toggle(on):
            if on:
                element.CacheMode = None
            else:
                bitmap = BitmapCache()
                bitmap.RenderAtScale = dpi                 # чітко на моніторі з масштабом 125/150%
                element.CacheMode = bitmap
        return toggle

    def grid_hint(on):
        brush = window.PlanGrid.Fill
        if brush is not None:
            RenderOptions.SetCachingHint(brush, CachingHint.Unspecified if on else CachingHint.Cache)

    suspects = [
        (u"усе як є", []),
        (u"сітка: пензель зберігається (CachingHint)", [grid_hint]),
        (u"сітка: картинкою (BitmapCache)", [cache(window.PlanGrid)]),
        (u"план: картинкою (BitmapCache)", [cache(window.PlanCanvas)]),
        (u"усе полотно: картинкою (BitmapCache)", [cache(window.PlanViewport)]),
        (u"сітка + план картинкою", [grid_hint, cache(window.PlanCanvas)]),
        (u"без сітки й плану (для порівняння)", [hide(window.PlanGrid), hide(window.PlanCanvas)]),
        (u"усе як є (ще раз)", []),
    ]
    state = {"i": -1, "start": 0.0, "last": None, "frames": []}

    def frame(sender, args):
        rendered = args.RenderingTime.TotalMilliseconds
        if rendered == state.get("rendered"):
            return                                              # той самий кадр - WPF кликнув подію вдруге
        state["rendered"] = rendered
        now = time.time()
        if state["last"] is not None:
            state["frames"].append((now - state["last"]) * 1000.0)
        state["last"] = now
        if now - state["start"] < PROBE_STATE_S:
            return
        if state["i"] >= 0:
            name, toggles = suspects[state["i"]]
            frames = state["frames"][5:] or [0.0]               # перші кадри після перемикання не рахуємо
            frames = sorted(state["frames"][5:] or [0.0])        # перші кадри після перемикання не рахуємо
            p95 = frames[int(len(frames) * 0.95) - 1] if len(frames) > 1 else frames[0]
            print(u"{:<48} середній {:>5.0f} мс, P95 {:>5.0f} мс, найдовший {:>5.0f} мс".format(
                name, sum(frames) / len(frames), p95, frames[-1]))
            for toggle in toggles:
                toggle(True)
        state["i"] += 1
        if state["i"] >= len(suspects):
            CompositionTarget.Rendering -= frame
            print(u"── заміри закінчено")
            return
        for toggle in suspects[state["i"]][1]:
            toggle(False)
        state["start"] = now
        state["frames"] = []

    def begin():
        state["start"] = time.time()
        CompositionTarget.Rendering += frame

    window._later(4000, begin)                                  # спершу хай вікно завантажиться


# ── Похідні константи (обчислюються функціями вище) ─────────
ISO_ICON    = _iso_icon_data()


# ════════════════════════════════════════════════════════════
# 07. КЛАСИ
# ════════════════════════════════════════════════════════════


class RevitJob(IExternalEventHandler):

    def __init__(self):
        self.job = None

    def Execute(self, uiapp):
        job, self.job = self.job, None
        if job is not None:
            job(uiapp)

    def GetName(self):
        return u"AVR: Перевірка ТЕП"


class UiProfile(object):
    def __init__(self, title):
        self.title = title
        self.started = time.time()
        self.times = {}
        self.counts = {}
        self.slice = 0.0

    def add(self, key, t0):
        self.times[key] = self.times.get(key, 0.0) + time.time() - t0

    def report(self):
        print(u"── {}: {:.0f} мс".format(self.title, (time.time() - self.started) * 1000.0))
        for key, value in sorted(self.times.items(), key=lambda kv: -kv[1]):
            print(u"   {:<18} {:>8.0f} мс".format(key, value * 1000.0))
        if self.slice:
            print(u"   найдовший крок    {:>8.0f} мс".format(self.slice * 1000.0))
        if self.counts:
            print(u"   " + u" · ".join(u"{}: {}".format(k, v) for k, v in sorted(self.counts.items())))


class PdfDoc(object):

    def __init__(self):
        self.pages = []
        self.gstates = {}

    def add_page_steps(self, w_mm, h_mm, groups):
        lines = []
        for part in pdf_content_steps(h_mm, groups, self.gstates, lines):
            yield part
        self.pages.append((w_mm, h_mm, lines))

    def add_page(self, w_mm, h_mm, groups):
        for _ in self.add_page_steps(w_mm, h_mm, groups):
            pass

    def save(self, path):
        for _ in self.save_steps(path):
            pass

    def save_steps(self, path):
        objects = []

        def add(*chunks):
            objects.append(list(chunks))
            return len(objects)

        catalog = add(None)                             # заповнимо, коли знатимемо номер Pages
        pages = add(None)
        gs = u" ".join(u"/%s << /Type /ExtGState /ca %s /CA %s >>" % (name, _pdf_num(a[0]),
                                                                     _pdf_num(a[1]))
                       for a, name in sorted(self.gstates.items(), key=lambda kv: kv[1]))
        resources = add(u"<< /ExtGState << %s >> >>" % gs)
        # стиснення: кожна сторінка - кілька потоків /Contents [..], кожен окремим кроком
        total = float(sum(len(lines) for _, _, lines in self.pages)) or 1.0
        done = 0
        kids = []
        for w_mm, h_mm, lines in self.pages:
            streams = []
            for piece in _content_pieces(lines, PDF_STREAM_CHARS):
                data = piece.encode("latin-1")
                head = u"<< /Length %d >>"
                if zlib is not None:
                    try:
                        data = zlib.compress(data, 6)
                        head = u"<< /Length %d /Filter /FlateDecode >>"
                    except Exception:
                        data = piece.encode("latin-1")
                streams.append(add(head % len(data), u"\nstream\n", data, u"\nendstream"))
                done += piece.count(u"\n") + 1
                yield 0.8 * done / total
            kids.append(add(u"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %s %s] "
                            u"/Resources %d 0 R /Contents [%s] >>"
                            % (pages, _pdf_num(w_mm * PT_PER_MM), _pdf_num(h_mm * PT_PER_MM),
                               resources, u" ".join(u"%d 0 R" % s for s in streams))))
        objects[catalog - 1] = [u"<< /Type /Catalog /Pages %d 0 R >>" % pages]
        objects[pages - 1] = [u"<< /Type /Pages /Kids [%s] /Count %d >>"
                              % (u" ".join(u"%d 0 R" % k for k in kids), len(kids))]

        f = open(path, "wb")
        try:
            pos = [0]

            def write(chunk):
                if isinstance(chunk, type(u"")):
                    chunk = chunk.encode("latin-1")
                f.write(chunk)
                pos[0] += len(chunk)

            write(u"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
            offsets = []
            for number, chunks in enumerate(objects, 1):
                offsets.append(pos[0])
                write(u"%d 0 obj\n" % number)
                for chunk in chunks:
                    write(chunk)
                write(u"\nendobj\n")
                if number % 4 == 0:
                    yield 0.8 + 0.2 * number / float(len(objects))
            xref = pos[0]
            write(u"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
            for offset in offsets:
                write(u"%010d 00000 n \n" % offset)
            write(u"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                  % (len(objects) + 1, catalog, xref))
        finally:
            f.close()
        yield 1.0


class CheckItem(INotifyPropertyChanged):
    PropertyChanged = None

    def __init__(self, group, key, label, chip=u"", checked=False, on_change=None, enabled=True):
        self._handlers = []
        self.Group = group
        self.Key = key
        self.Label = label
        self.Chip = chip
        self.ChipVisibility = Visibility.Visible if chip else Visibility.Collapsed
        self.Enabled = enabled
        self._checked = checked
        self._on_change = on_change

    def add_PropertyChanged(self, handler):
        if handler not in self._handlers:
            self._handlers.append(handler)

    def remove_PropertyChanged(self, handler):
        if handler in self._handlers:
            self._handlers.remove(handler)

    def _notify(self, name):
        args = PropertyChangedEventArgs(name)
        for handler in list(self._handlers):
            handler(self, args)

    @property
    def IsChecked(self):
        return self._checked

    @IsChecked.setter
    def IsChecked(self, value):
        value = bool(value)
        if value != self._checked:
            self._checked = value
            self._notify("IsChecked")
            if self._on_change:
                self._on_change(self)

    def set_silent(self, value):
        value = bool(value)
        if value != self._checked:
            self._checked = value
            self._notify("IsChecked")


class SwappingText(object):

    def __init__(self, block):
        self.block = block
        self.text = block.Text or u""
        self.timer = None

    def set(self, text):
        text = text or u""
        if text == self.text:
            return
        old, self.text = self.text, text
        if self.timer is not None:
            self.timer.Stop()
        block = self.block
        shift = block.FontSize * SWAP_LINE / 2.0
        block.Inlines.Clear()
        word = None
        n = 0                                               # лічильник змінених - для кроку
        for i in range(max(len(old), len(text))):
            a = old[i] if i < len(old) else None
            b = text[i] if i < len(text) else None
            if b == u" ":                                   # пробіл - звичайний, по ньому переноситься
                block.Inlines.Add(Run(u" "))
                word = None
                continue
            if b is None and (a is None or a == u" "):
                continue
            if word is None:
                word = StackPanel()
                word.Orientation = Orientation.Horizontal
                holder = InlineUIContainer(word)
                holder.BaselineAlignment = BaselineAlignment.TextBottom   # лінія тексту - як у звичайного
                block.Inlines.Add(holder)
            slot = WpfGrid()
            word.Children.Add(slot)
            if a == b:                                      # та сама буква - не рухається
                tb, w = self._letter(b)
                slot.Children.Add(tb)
                slot.Width = w
                continue
            delay = n * SWAP_STAGGER_MS
            n += 1
            w_old = 0.0
            if a is not None and a != u" ":
                tb, w_old = self._letter(a)
                slot.Children.Add(tb)
                self._out(slot, tb, delay, shift)
            slot.Width = w_old
            w_new = 0.0
            if b is not None:
                tb, w_new = self._letter(b)
                self._in(slot, tb, delay, shift)
            _swap_anim(slot, FrameworkElement.WidthProperty, w_new, delay)   # зайва - стискається в 0
        # коли все домінялось - знову звичайний текст (з переносом і «…»)
        self.timer = DispatcherTimer()
        self.timer.Interval = TimeSpan.FromMilliseconds(n * SWAP_STAGGER_MS + SWAP_ANIM_MS + 40)
        self.timer.Tick += self._settle
        self.timer.Start()

    def _settle(self, sender, args):
        self.timer.Stop()
        self.block.Text = self.text

    def _letter(self, ch):
        b = self.block
        tb = TextBlock()
        tb.Text = ch
        tb.FontSize = b.FontSize
        tb.FontWeight = b.FontWeight
        tb.FontFamily = b.FontFamily
        tb.Foreground = b.Foreground
        tb.HorizontalAlignment = HorizontalAlignment.Left
        tb.RenderTransform = TranslateTransform()
        tb.Measure(Size(float("inf"), float("inf")))
        return tb, tb.DesiredSize.Width

    def _in(self, slot, tb, delay, shift):
        tb.Opacity = 0.0
        tb.RenderTransform.Y = shift
        blur = _swap_blur(SWAP_BLUR)
        tb.Effect = blur
        slot.Children.Add(tb)
        _swap_anim(tb.RenderTransform, TranslateTransform.YProperty, 0.0, delay)
        _swap_anim(tb, UIElement.OpacityProperty, 1.0, delay)
        _swap_anim(blur, BlurEffect.RadiusProperty, 0.0, delay,
                   done=lambda s, e: setattr(tb, "Effect", None))   # розмиття більше не рахуємо

    def _out(self, slot, tb, delay, shift):
        blur = _swap_blur(0.0)
        tb.Effect = blur
        _swap_anim(tb.RenderTransform, TranslateTransform.YProperty, -shift, delay, ease_in=True)
        _swap_anim(blur, BlurEffect.RadiusProperty, SWAP_BLUR, delay, ease_in=True)
        _swap_anim(tb, UIElement.OpacityProperty, 0.0, delay, ease_in=True,
                   done=lambda s, e: slot.Children.Remove(tb))


class TextMorph(object):

    def __init__(self, block):
        self.block = block
        self.text = block.Text or u""
        self.timer = None

    def set(self, text):
        text = text or u""
        if text == self.text:
            return
        old, self.text = self.text, text
        if self.timer is not None:
            self.timer.Stop()
        block = self.block
        if not motion_on():                                 # анімації вимкнено - одразу
            block.Text = text
            return
        line_h = self._line_h()
        wrap = block.TextWrapping == TextWrapping.Wrap and block.ActualWidth > 0
        max_w = block.ActualWidth if wrap else float("inf")
        w_old = [self._w(c) for c in old]
        w_new = [self._w(c) for c in text]
        p_old, old_w, old_h = _morph_layout(old, w_old, max_w, line_h)
        p_new, new_w, new_h = _morph_layout(text, w_new, max_w, line_h)
        pairs = _lcs_pairs(old, text)
        kept = set(pairs.values())

        canvas = Canvas()                                   # літери - поверх, у власній «коробці»
        canvas.Width, canvas.Height = old_w, old_h
        holder = InlineUIContainer(canvas)
        holder.BaselineAlignment = BaselineAlignment.TextBottom
        block.Inlines.Clear()
        block.Inlines.Add(holder)

        for i, ch in enumerate(old):
            glyph = self._glyph(ch, p_old[i])
            canvas.Children.Add(glyph)
            scale, move = glyph.RenderTransform.Children[0], glyph.RenderTransform.Children[1]
            j = pairs.get(i)
            if j is not None:                               # спільна - переїжджає
                x, y = p_new[j]
                _tween_at(move, TranslateTransform.XProperty, x, TEXT_MORPH_MOVE_MS)
                _tween_at(move, TranslateTransform.YProperty, y, TEXT_MORPH_MOVE_MS)
            else:                                           # зайва - стискається й гасне
                _tween_at(scale, ScaleTransform.ScaleXProperty, 0.4, TEXT_MORPH_OUT_MS)
                _tween_at(scale, ScaleTransform.ScaleYProperty, 0.4, TEXT_MORPH_OUT_MS)
                _tween_at(glyph, UIElement.OpacityProperty, 0.0, TEXT_MORPH_OUT_MS)

        added = [j for j in range(len(text)) if j not in kept]
        step = min(TEXT_MORPH_STAGGER_MS, TEXT_MORPH_STAGGER_CAP_MS / float(max(len(added), 1)))
        for n, j in enumerate(added):                       # нові - вискакують по черзі
            glyph = self._glyph(text[j], p_new[j])
            glyph.Opacity = 0.0
            scale = glyph.RenderTransform.Children[0]
            scale.ScaleX = scale.ScaleY = 0.6
            canvas.Children.Add(glyph)
            delay = n * step
            pop = BackEase()
            pop.EasingMode = EasingMode.EaseOut
            pop.Amplitude = TEXT_MORPH_POP
            for prop in (ScaleTransform.ScaleXProperty, ScaleTransform.ScaleYProperty):
                grow = DoubleAnimation(1.0, Duration(TimeSpan.FromMilliseconds(TEXT_MORPH_IN_MS)))
                grow.BeginTime = TimeSpan.FromMilliseconds(delay)
                grow.EasingFunction = pop
                scale.BeginAnimation(prop, grow)
            _tween_at(glyph, UIElement.OpacityProperty, 1.0, TEXT_MORPH_IN_MS * 0.6, delay)

        # «коробка» тексту - плавно до нового розміру, сусіди не стрибають
        _tween_at(canvas, FrameworkElement.WidthProperty, new_w, TEXT_MORPH_MOVE_MS)
        _tween_at(canvas, FrameworkElement.HeightProperty, new_h, TEXT_MORPH_MOVE_MS)

        total = max(TEXT_MORPH_MOVE_MS, TEXT_MORPH_IN_MS + len(added) * step) + 40
        self.timer = DispatcherTimer()
        self.timer.Interval = TimeSpan.FromMilliseconds(total)
        self.timer.Tick += self._settle
        self.timer.Start()

    def _settle(self, sender, args):
        self.timer.Stop()
        self.block.Text = self.text                         # знову звичайний текст

    def _plain(self, ch):
        b = self.block
        tb = TextBlock()
        tb.Text = u"\u00A0" if ch == u" " else ch
        tb.FontSize = b.FontSize
        tb.FontWeight = b.FontWeight
        tb.FontFamily = b.FontFamily
        tb.Foreground = b.Foreground
        return tb

    def _font_key(self):
        b = self.block
        return (b.FontSize, str(b.FontWeight), b.FontFamily.Source)

    def _w(self, ch):
        key = (ch,) + self._font_key()
        w = _MORPH_WIDTHS.get(key)
        if w is None:
            tb = self._plain(ch)
            tb.Measure(Size(float("inf"), float("inf")))
            w = _MORPH_WIDTHS[key] = tb.DesiredSize.Width
        return w

    def _line_h(self):
        key = self._font_key()
        h = _MORPH_LINES.get(key)
        if h is None:
            tb = self._plain(u"Ág")
            tb.Measure(Size(float("inf"), float("inf")))
            h = _MORPH_LINES[key] = tb.DesiredSize.Height
        return h

    def _glyph(self, ch, position):
        tb = self._plain(ch)
        tb.RenderTransformOrigin = Point(0.5, 0.5)
        group = TransformGroup()
        group.Children.Add(ScaleTransform(1.0, 1.0))
        group.Children.Add(TranslateTransform(position[0], position[1]))
        tb.RenderTransform = group
        return tb


class TepWindow(Window):

    # ── Вікно: створення, розмір, заголовок, кнопки ─────────────

    def __init__(self, xaml_file):
        wpf.LoadComponent(self, xaml_file)
        try:
            WindowInteropHelper(self).Owner = __revit__.MainWindowHandle
        except Exception:
            pass
        self.model = None
        self._room_lookup = {}
        self._area_lookup = {}
        self._paths_by_tag = {}
        self._selected = []
        self._detail_is_open = False
        self._detail_names = []
        self._detail_values = {}
        self._edits = {}
        self._writing = False
        self._revit_job = RevitJob()
        self._revit_event = ExternalEvent.Create(self._revit_job)
        self._detail_hl_row = None
        self._cell_rows = {}
        self._detail_hl_from_plan = False
        self._isolated = False
        self._tep_check = False
        self._detail_warn = {}
        self._warn_tips = set()
        self._ready_open = False        # панель «Готовність до генерації ТЕП»
        self._ready_tips = []           # ⓘ у звіті (щоб прибирати з реєстру підказок)
        self._ready_tone = None         # колір смуг шкали: work / crash / done
        self._tep_bg = None             # фон кнопки до злиття з плашкою
        self._ready_sizing = False      # висота плашки зараз анімується
        self._tour = None               # {"steps", "i", "done", "skipped"} - поточний тур
        self._tour_ticking = False      # підписані на кадри
        self._tour_rect = None          # поточна (анімована) підсвічена ділянка
        self._tour_card_pos = None
        self._tour_sig = None
        self._tour_t = 0.0
        self._ready_items = {}          # рядки звіту за ключем - щоб їх не перебудовувати, а рухати
        self._ready_pct = None          # TextMorph відсотка
        self._ready_sum = None          # TextMorph підсумку
        self.ReadyContent.SizeChanged += self._ready_content_sized
        self.ReadySizer.SizeChanged += self._ready_layout
        self.ReadySpread.SizeChanged += self._ready_layout
        self._iso_cells = []
        self._iso_labels = []
        self._drag_start = None
        self._drag_origin = (0.0, 0.0)
        self._dragged = False
        self._mouse_mode = None
        self._details_on = False
        self.Closed += self._on_closed                      # закрили - прибрати обробники кадрів
        self.AddHandler(ScrollViewer.ScrollChangedEvent, ScrollChangedEventHandler(self._scroll_changed))   # усі прокрутки - з гасінням країв
        self._detail_width = DETAIL_MIN_W_PX
        self._left_width = LEFT_MIN_W_PX
        self._left_resize_start = None
        self._resize_start = None
        self._tag_items = []
        self._show = {"walls": True, "empty": True, "filled": True}
        self._layers = {"walls": [], "empty": [], "filled": []}
        self._menu_open = False
        self._pressed_source = None
        self._picker_group = None
        self._picker_items = []
        self._levels_vertical = LEVELS_VERTICAL_DEFAULT
        self._extras = {"params": [], "schemes": []}
        self._load_steps = None
        self._load_result = {}
        self._load_started = None
        self._render_token = None

        self._brush = {
            "room": wpf_brush(PLAN_ROOM_FILL),
            "room_stroke": wpf_brush(PLAN_ROOM_STROKE),
            "area": wpf_brush(PLAN_AREA_FILL),
            "area_stroke": wpf_brush(PLAN_AREA_STROKE),
            "wall": wpf_brush(PLAN_WALL_FILL),
            "text": wpf_brush(PLAN_TEXT),
            "tag": wpf_brush(PLAN_TAG_TEXT),
            "file": wpf_brush(PLAN_FILE_TEXT),
            "tag_dot": wpf_brush(PLAN_TAG_DOT),
            "room_empty": wpf_brush(PLAN_ROOM_EMPTY),
            "room_empty_sel": wpf_brush(PLAN_ROOM_EMPTY_SELECTED),
            "area_sel": wpf_brush(PLAN_AREA_SELECTED),
            "transparent": wpf_brush(u"#00000000"),
            "detail_label": wpf_brush(PLAN_DETAIL_LABEL),
            "detail_value": wpf_brush(PLAN_DETAIL_VALUE),
            "detail_head": wpf_brush(u"#0FFFFFFF"),
            "detail_grid": wpf_brush(u"#2C2C30"),
            "detail_head_text": wpf_brush(u"#D4D4D8"),
            "detail_shape": wpf_brush(PLAN_DETAIL_SHAPE_FILL),
            "detail_shape_line": wpf_brush(PLAN_DETAIL_SHAPE_LINE),
            "help_line": wpf_brush(u"#262626"),
            "accent": wpf_brush(u"#6D5DFB"),
            "border": wpf_brush(u"#55555A"),
            "white": wpf_brush(u"#FFFFFF"),
            "exp_card": wpf_brush(u"#1E1E21"),
            "exp_notch": wpf_brush(u"#181818"),
            "field_locked": wpf_brush(u"#111113"),
            "field_open": wpf_brush(u"#232327"),
            "row_hover": wpf_brush(u"#262626"),
        }
        self._check_brushes = {
            "ok": tinted_brushes(CHECK_OK_COLOR, CHECK_FILL_ALPHA, CHECK_SELECT_ALPHA),
            "bad": tinted_brushes(CHECK_BAD_COLOR, CHECK_FILL_ALPHA, CHECK_SELECT_ALPHA),
        }

        self._scale = ScaleTransform(1.0, 1.0)
        self._translate = TranslateTransform(0.0, 0.0)
        self._tag_scale = ScaleTransform(1.0, 1.0)
        self._palette = {}
        self._color_cache = {}
        self._next_color = 0
        transform = TransformGroup()
        transform.Children.Add(self._scale)
        transform.Children.Add(self._translate)
        self.PlanCanvas.RenderTransform = transform
        self.EmptyLayer.RenderTransform = transform
        layer = Canvas()                                    # картки анімації розкладки - над планами, той самий масштаб
        layer.HorizontalAlignment = HorizontalAlignment.Left
        layer.VerticalAlignment = VerticalAlignment.Top
        layer.IsHitTestVisible = False
        layer.RenderTransform = transform
        holder = self.PlanCanvas.Parent
        holder.Children.Insert(holder.Children.IndexOf(self.PlanCanvas) + 1, layer)
        self._card_layer = layer
        self._layout_run = None                                   # анімація розкладки, що йде
        self._layout_run_mode = None                              # якою буде наступна: "grow" / "diff" / None
        self._fit_on_layout = False
        self._drawn_files = []
        self._reveal_token = None
        self._hold_empty = False                            # плашка «Розкладаємо…» ще тримається - не ховати
        self._loading_at = 0.0
        self._label_keys = {}
        self._mixed_text = None                             # повідомлення «обрано різні типи» з XAML
        self._mixed_token = None
        self._pressed = None                                # кнопка, яку зараз тримають
        self.AddHandler(UIElement.PreviewMouseLeftButtonDownEvent, MouseButtonEventHandler(self._press_down), True)
        self.AddHandler(UIElement.PreviewMouseLeftButtonUpEvent, MouseButtonEventHandler(self._press_up), True)
        self.Deactivated += lambda s, e: self._press_release()
        self._build_iso_depth()
        self._grid_pen = Pen(wpf_brush(PLAN_GRID_LINE), 1.0)
        self._grid_pen.Freeze()
        self._grid_tile = None
        self._grid_brush = None
        self._glass = []
        self._add_glass(self.LeftGlass, self.LeftBlur, GLASS_RADIUS)
        self._add_glass(self.InfoGlass, self.InfoBlur, GLASS_RADIUS)
        self._add_glass(self.DetailGlass, self.DetailBlur, GLASS_RADIUS)
        self._add_glass(self.HelpGlass, self.HelpBlur, GLASS_RADIUS)
        self._help_open = False
        self._build_help()
        self.PreviewTextInput += self._window_text
        self.PreviewKeyDown += self._window_key
        self._scramble_number = TextMorph(self.DetailNumber)
        self._scramble_name = TextMorph(self.DetailName)
        self._scramble_area = TextMorph(self.DetailAreaValue)
        self._collapse_timer = DispatcherTimer()
        self._collapse_timer.Interval = TimeSpan.FromSeconds(DETAIL_COLLAPSE_S)
        self._collapse_timer.Tick += self._collapse_tick
        self._details_timer = DispatcherTimer()
        self._details_timer.Interval = TimeSpan.FromMilliseconds(DETAIL_TAG_DELAY_MS)
        self._details_timer.Tick += self._refresh_tag_labels
        self.InfoPanel.SizeChanged += self._layout_overlays
        self.ToolsPanel.SizeChanged += self._layout_overlays

        self._menu_chips = [self.FitButton, self.OrientButton, self.DetailsButton, self.WallsChip,
                            self.EmptyChip, self.FilledChip]
        for button in [self.MenuButton, self.RefreshButton, self.TepCheckButton, self.PdfButton] + self._menu_chips:
            button.ApplyTemplate()
            self._add_glass(button.Template.FindName("Glass", button),
                            button.Template.FindName("Blur", button), TOOL_RADIUS)
        self._menu_timer = DispatcherTimer()
        self._menu_timer.Interval = TimeSpan.FromSeconds(MENU_COLLAPSE_S)
        self._menu_timer.Tick += self._menu_tick
        self.PlanViewport.SizeChanged += self._update_glass
        self.PlanViewport.SizeChanged += lambda s, e: self._view_changed()
        self.PlanContent.SizeChanged += self._clip_viewport
        self._style_tooltips()
        self._host_tip = self._tips.get(self.CheckHostButton)
        self._refreshing = False
        self._shape_recs = []
        self._tag_points = []
        self._tag_queue = []
        self._tag_pumping = False
        self._lod_hidden = False
        self._inset_cache = {}
        self._columns_cache = {}        # файл -> (геометрія, стовпчики): контури будуються раз на геометрію
        self._style_cache = {}          # (параметр, стан, значення) -> вигляд кімнати
        self._prof = None
        self._hover_key = None
        self._glass_timer = None
        self._refresh_geometry_changed = False
        self._exp_together = False
        self._exp_mode = u"separate"
        self._exp_format = None
        self._exp_folder = None
        self._exp_layouts = {}
        self._exp_order = []
        self._exp_selected = set()
        self._exp_cards = {}
        self._exp_token = None
        self._exp_busy = False
        self._rgba_cache = {}
        self._rgba_brushes = {}
        self._exp_cache = None
        self._exp_version = 0
        self._exp_preparing = False
        self._exp_bitmaps = {}
        self._exp_touched = set()
        self._exp_landscape = True
        self._exp_filling = False
        self._exp_fields = {}
        self._exp_names = {}
        self._exp_name_keys = None
        self._exp_dialog_size = (EXPORT_DIALOG_W, EXPORT_DIALOG_H)
        self._exp_grip = None
        self._toast_card = None
        self._setup_export_fields()
        self._restore_bounds = None
        self._last_normal = None
        self._applying = False
        self._layout_run_frame = None
        self.SizeChanged += self._track_bounds
        self.LocationChanged += self._track_bounds
        self.StateChanged += self._window_state_changed

        self._groups = {
            "files": {"list": self.FilesList, "all": self.chk_AllFiles},
            "params": {"list": self.ParamsList, "all": self.chk_AllParams},
            "schemes": {"list": self.SchemesList, "all": self.chk_AllSchemes},
        }
        self._add_buttons = {"params": self.AddParamButton, "schemes": self.AddSchemeButton}

        # дані збираємо після першого відмальовування - щоб одразу було видно скелетон
        self.ContentRendered += self._start_loading

    # ── натискання: кнопка «втискається» до PRESS_SCALE і повертається ──
    def _press_down(self, sender, args):
        from System.Windows.Controls import CheckBox, RadioButton
        from System.Windows import LogicalTreeHelper
        el = args.OriginalSource
        while el is not None and not isinstance(el, ButtonBase):
            try:
                el = VisualTreeHelper.GetParent(el)
            except Exception:
                el = LogicalTreeHelper.GetParent(el)        # текст (Run) - не Visual
        if el is None or not el.IsEnabled or isinstance(el, (CheckBox, RadioButton)):
            return
        if el is self.TepCheckButton or self._inside(el, self.ReadyLayer):
            return                                          # «Технічна готовність» - без «втискання»
        scale = el.RenderTransform
        if not isinstance(scale, ScaleTransform):
            if scale is not None and not scale.Value.IsIdentity:
                return                                      # кнопку вже рухає своя анімація - не чіпаємо
            scale = ScaleTransform(1.0, 1.0)
            el.RenderTransform = scale
            el.RenderTransformOrigin = Point(0.5, 0.5)
        elif scale.IsFrozen:
            scale = scale.Clone()
            el.RenderTransform = scale
        self._press_release()
        self._pressed = scale
        self._tween(scale, ScaleTransform.ScaleXProperty, PRESS_SCALE, PRESS_MS)
        self._tween(scale, ScaleTransform.ScaleYProperty, PRESS_SCALE, PRESS_MS)

    @staticmethod
    def _inside(element, container):
        while element is not None:
            if element is container:
                return True
            element = VisualTreeHelper.GetParent(element)
        return False

    def _press_up(self, sender, args):
        self._press_release()

    def _press_release(self):
        scale, self._pressed = self._pressed, None
        if scale is not None:
            self._tween(scale, ScaleTransform.ScaleXProperty, 1.0, RELEASE_MS)
            self._tween(scale, ScaleTransform.ScaleYProperty, 1.0, RELEASE_MS)

    def _later(self, ms, action):
        timer = DispatcherTimer()
        timer.Interval = TimeSpan.FromMilliseconds(ms)

        def tick(s, e):
            timer.Stop()
            action()

        timer.Tick += tick
        self._later_timer = timer  # тримаємо посилання, щоб таймер не зібрав збирач сміття
        timer.Start()

    def _clip_viewport(self, sender=None, args=None):
        content = self.PlanContent
        radius = GLASS_RADIUS - 1.0
        content.Clip = RectangleGeometry(Rect(0, 0, content.ActualWidth, content.ActualHeight),
                                         radius, radius)

    def _window_key(self, sender, args):
        if (self._tour is not None and args.Key in (Key.Right, Key.Left)
                and not isinstance(args.OriginalSource, TextBox)):
            if args.Key == Key.Right:
                self.TourNext_Click(None, None)             # → - як кнопка праворуч на картці
            else:
                self.TourBack_Click(None, None)             # ← - назад
            args.Handled = True
            return
        if args.Key != Key.Escape:
            return
        if self.TourLayer.Visibility == Visibility.Visible:
            self._tour_end()
            args.Handled = True
            return
        if self.WriteOverlay.Visibility == Visibility.Visible:
            self._close_write_confirm()
            args.Handled = True
            return
        if self.ExportOverlay.Visibility == Visibility.Visible:
            self._close_export()
            args.Handled = True
        elif self._help_open:
            self._toggle_help(False)
            args.Handled = True

    def _window_text(self, sender, args):
        if self.ExportOverlay.Visibility == Visibility.Visible:
            return
        if isinstance(args.OriginalSource, TextBox):
            return                                          # у полі вводу «/» і «*» - звичайні символи
        if args.Text == u"/":
            self._toggle_help()
            args.Handled = True
        elif args.Text == u"*":                             # і Shift+8, і * на цифровій клавіатурі
            if self.TourLayer.Visibility == Visibility.Visible:
                self._tour_end()                            # ще раз * - закрити тур
            else:
                self._tip_hide()
                self._tour_choose()
            args.Handled = True

    # ── розкладка панелей ──────────────────────────────────────
    def _layout_overlays(self, sender=None, args=None):
        info_h = self.InfoPanel.ActualHeight
        bottom = info_h + OVERLAY_GAP_PX
        self.LeftPanel.Margin = Thickness(12, 12, 0, bottom)
        self.LeftPanel.Width = self._left_width
        tools_bottom = self.ToolsPanel.Margin.Top + self.ToolsPanel.ActualHeight
        self.DetailArea.Margin = Thickness(0, tools_bottom + 12, 12, bottom)
        # точка: та сама горизонталь, що й раніше, але над нижньою панеллю - кружечок на 8 px вище її краю
        dot_w, dot_h = self.DetailDot.Width, self.DetailDot.Height
        dot_center = 12 + 6 + dot_w / 2.0  # від правого краю вікна до центру точки
        dot_low = 12 + info_h + HELP_GAP_PX  # низ кружечка (8 px) над панеллю
        self.DetailDot.Margin = Thickness(0, 0, dot_center - dot_w / 2.0,
                                          dot_low - (dot_h - 8) / 2.0)
        # кнопка «/»: на старому місці точки - по центру висоти нижньої панелі
        btn_w = self.HelpButton.ActualWidth or 20.0
        btn_h = self.HelpButton.ActualHeight or 20.0
        self.HelpButton.Margin = Thickness(0, 0, dot_center - btn_w / 2.0,
                                           12 + (info_h - btn_h) / 2.0)
        # «*»: ліворуч від «/», за 4 px, на тій самій висоті
        tour_h = self.TourButton.ActualHeight or 20.0
        self.TourButton.Margin = Thickness(0, 0, dot_center + btn_w / 2.0 + TOUR_BUTTON_GAP,
                                           12 + (info_h - tour_h) / 2.0)
        # довідка: над точкою, ще 8 px відступу
        self.HelpPanel.Margin = Thickness(0, 0, 12, dot_low + 8 + HELP_GAP_PX)
        self.DetailArea.Width = self._detail_width
        top = DETAIL_MIN_W_PX / 2.0
        self.DetailTop.Height = top
        self.DetailTop.ColumnDefinitions[0].Width = GridLength(top)
        icon = top - 2 * DETAIL_SHAPE_PAD_PX
        if icon > 0:
            self.DetailMultiPath.StrokeThickness = 24.0 / icon * DETAIL_ICON_STROKE_PX

    # ── вікно ───────────────────────────────────────────────────
    def _on_closed(self, sender, args):
        if getattr(self, "_tour_ticking", False):
            self._tour_ticking = False
            CompositionTarget.Rendering -= self._tour_frame
        self._tour = None
        self._stop_bounds_anim()
        self._tag_queue = []
        self._tag_pumping = False

    def Window_Loaded(self, sender, args):
        self._scale_icons()
        self._menu_spin = self._spin_center(self.MenuDots)            # «…» і стрілка звіту - по центру
        self._chevron_spin = self._spin_center(self.TepChevronBox.Child)
        self._fit_buttons()
        self._fit_chevron()
        self._sync_skeleton_buttons()
        self._last_normal = (self.Left, self.Top, self.Width, self.Height)
        self._layout_overlays()
        self._update_grid()
        self._update_glass()

    def _fit_buttons(self):
        from System.Windows import LogicalTreeHelper, DependencyObject
        styles = {}
        for name in BUTTON_STYLES:
            try:
                styles[self.FindResource(name)] = name
            except Exception:
                pass
        stack = [self]
        while stack:
            el = stack.pop()
            if el is self.PlanCanvas:
                continue
            if isinstance(el, ButtonBase) and el.Style in styles and Double.IsNaN(el.Width):
                self._fit_button(el, styles[el.Style])     # кнопки з власною шириною - як є
            for child in LogicalTreeHelper.GetChildren(el):
                if isinstance(child, DependencyObject):
                    stack.append(child)

    def _spin_center(self, icon):
        k = icon.LayoutTransform.Value.M11 or 1.0
        spin = RotateTransform(0.0)
        group = TransformGroup()
        group.Children.Add(spin)
        group.Children.Add(ScaleTransform(k, k))
        icon.RenderTransform = ScaleTransform(1.0, 1.0)
        icon.RenderTransformOrigin = Point(0.5, 0.5)
        icon.LayoutTransform = group
        return spin

    def _fit_chevron(self):
        button = self.TepCheckButton
        height, py, px, lh = button_box(button.FontSize, ICON_PX)
        inner = height - 2.0                                # без рамки кнопки
        pad = (inner - lh) / 2.0
        box = self.TepChevronBox
        box.Height = inner
        box.Margin = Thickness(0, -pad, -px, -pad)
        box.CornerRadius = CornerRadius(0, TOOL_RADIUS - 1, TOOL_RADIUS - 1, 0)
        icon = box.Child
        icon.Margin = Thickness(0)
        icon.HorizontalAlignment = HorizontalAlignment.Center
        icon.VerticalAlignment = VerticalAlignment.Center
        self._chevron_w = (inner, float(px))                # (показано, сховано)
        box.BeginAnimation(FrameworkElement.WidthProperty, None)
        box.Width = inner if self._tep_check else float(px)
        box.IsHitTestVisible = self._tep_check
        clear, hover = self._tone_brush(u"#00000000"), self._tone_brush(READY_CHEVRON_HOVER)
        box.Background = clear
        box.MouseEnter += lambda s, e: setattr(box, "Background", hover)
        box.MouseLeave += lambda s, e: setattr(box, "Background", clear)

    def _sync_skeleton_buttons(self):
        self.UpdateLayout()
        real = [self.WriteButton, self.RefreshButton, self.TepCheckButton, self.PdfButton, self.MenuButton]
        panel = self.ToolsPanel
        right = None
        for block, button in zip(self.SkeletonTools.Children, real):
            x = button.TranslatePoint(Point(0, 0), panel).X
            block.Width = button.ActualWidth
            block.Height = button.ActualHeight
            block.Margin = Thickness(0 if right is None else x - right, 0, 0, 0)
            right = x + button.ActualWidth
        self.SkeletonApply.Height = self.ApplyButton.ActualHeight

    def _fit_button(self, button, style):
        from System.Windows.Controls import StackPanel as WpfStack
        button.ApplyTemplate()
        bd = button.Template.FindName("Bd", button) if button.Template is not None else None
        if bd is None:
            return
        content = button.Content
        icon = text = None
        if isinstance(content, (Canvas, Viewbox)):
            icon = content
        elif (isinstance(content, WpfStack) and content.Children.Count
              and isinstance(content.Children[0], (Canvas, Viewbox))):
            icon = content.Children[0]
            for child in content.Children:
                if isinstance(child, TextBlock):
                    text = child
                    break
        height, py, px, lh = button_box(button.FontSize, ICON_PX)
        if icon is not None:
            size = icon.Height * icon.LayoutTransform.Value.M22
            if size > lh:                                   # більша за рядок - не розсуває кнопку
                trim = (size - lh) / 2.0
                icon.Margin = Thickness(icon.Margin.Left, -trim, icon.Margin.Right, -trim)
        if icon is not None and text is None:               # лише іконка - квадратна кнопка, py з усіх боків
            button.Width = height
            bd.Padding = Thickness(0)
        elif icon is not None:                              # іконка ліворуч: з її боку py, з боку тексту px
            text.Margin = Thickness(BUTTON_GAP_PX, text.Margin.Top, text.Margin.Right, text.Margin.Bottom)
            bd.Padding = Thickness(py, 0, px, 0)
        elif style == "AddButton":                          # праворуч - лічильник, як іконка
            bd.Padding = Thickness(px, 0, py, 0)
        else:                                               # лише текст
            bd.Padding = Thickness(px, 0, px, 0)
        button.Height = height                              # висота = lh + 2·py + рамка; вміст - по центру

    def _scale_icons(self):
        from System.Windows import LogicalTreeHelper, DependencyObject
        from System.Windows.Shapes import Shape
        stack = [self]
        while stack:
            el = stack.pop()
            if el is self.PlanCanvas:
                continue                                    # плани - не іконки
            if (isinstance(el, Canvas) and el.Width == el.Height and el.Width in ICON_GRIDS
                    and el.Children.Count and all(isinstance(c, Shape) for c in el.Children)
                    and el.LayoutTransform.Value.IsIdentity):
                fit_icon(el, el.Width)
            elif isinstance(el, Viewbox) and el.Width == el.Height and 0 < el.Width < ICON_PX:
                el.Width = el.Height = ICON_PX
            for child in LogicalTreeHelper.GetChildren(el):
                if isinstance(child, DependencyObject):
                    stack.append(child)

    def TitleBar_MouseLeftButtonDown(self, sender, args):
        if args.ClickCount == 2:  # подвійний клік по заголовку - на весь екран / назад
            self.TitleBar_Maximize(None, None)
        elif self._restore_bounds is None:  # розгорнуте вікно не тягаємо
            self.DragMove()

    def TitleBar_Minimize(self, sender, args):
        self.WindowState = WindowState.Minimized

    def _monitor_area(self):
        screen = Screen.FromHandle(WindowInteropHelper(self).Handle)
        r = screen.WorkingArea
        m = PresentationSource.FromVisual(self).CompositionTarget.TransformFromDevice
        return Rect(m.Transform(Point(r.Left, r.Top)), m.Transform(Point(r.Right, r.Bottom)))

    def _apply_bounds(self, bounds):
        self._applying = True
        try:
            left, top, width, height = bounds
            src = PresentationSource.FromVisual(self)
            if _user32 is not None and src is not None:
                m = src.CompositionTarget.TransformToDevice       # DIP → пікселі екрана
                hwnd = WindowInteropHelper(self).Handle.ToInt64()
                _user32.SetWindowPos(ctypes.c_void_p(hwnd), None,
                                     int(round(left * m.M11)), int(round(top * m.M22)),
                                     int(round(width * m.M11)), int(round(height * m.M22)),
                                     SWP_NOZORDER | SWP_NOACTIVATE)
            else:                                                  # запасний варіант
                self.Left, self.Top, self.Width, self.Height = bounds
        finally:
            self._applying = False

    def _fills_monitor(self):
        area = self._monitor_area()
        return (abs(self.Left - area.X) <= FULL_TOL_PX and abs(self.Top - area.Y) <= FULL_TOL_PX and
                abs(self.Width - area.Width) <= FULL_TOL_PX and
                abs(self.Height - area.Height) <= FULL_TOL_PX)

    def _stop_bounds_anim(self):
        if self._layout_run_frame is not None:
            CompositionTarget.Rendering -= self._layout_run_frame
            self._layout_run_frame = None

    def _animate_bounds(self, start, end, ms, done=None):
        self._stop_bounds_anim()
        t0 = time.time()

        def frame(sender, args):
            t = min(1.0, (time.time() - t0) * 1000.0 / ms)
            k = 1.0 - (1.0 - t) ** 3
            self._apply_bounds(tuple(a + (b - a) * k for a, b in zip(start, end)))
            if t >= 1.0:
                self._stop_bounds_anim()
                if done is not None:
                    done()

        self._layout_run_frame = frame
        CompositionTarget.Rendering += frame

    def TitleBar_Maximize(self, sender, args):
        self._stop_bounds_anim()
        start = (self.Left, self.Top, self.Width, self.Height)
        if self._restore_bounds is not None:  # плавно повернути базовий розмір
            bounds = self._restore_bounds
            self._restore_bounds = None
            self._set_maxed(False)

            def restored():
                self._last_normal = bounds
                self._update_glass()

            self._animate_bounds(start, bounds, RESTORE_ANIM_MS, restored)
            return
        # плавно розгорнути на весь екран (робоча область монітора, де зараз вікно)
        self._restore_bounds = self._last_normal or start
        area = self._monitor_area()

        def maximized():
            self._set_maxed(True)  # кути й іконку міняємо, коли вже на весь екран
            self._update_glass()

        self._animate_bounds(start, (area.X, area.Y, area.Width, area.Height),
                             RESTORE_ANIM_MS, maximized)

    def _track_bounds(self, sender=None, args=None):
        if (self._applying or self._layout_run_frame is not None or not self.IsLoaded
                or self.WindowState != WindowState.Normal):
            return
        if self._fills_monitor():
            if self._restore_bounds is None:
                self._restore_bounds = self._last_normal or (self.Left, self.Top,
                                                             self.Width, self.Height)
                self._set_maxed(True)
        else:
            if self._restore_bounds is not None:
                self._restore_bounds = None
                self._set_maxed(False)
            self._last_normal = (self.Left, self.Top, self.Width, self.Height)

    def _window_state_changed(self, sender, args):
        if self.WindowState != WindowState.Maximized:
            return

        def to_ours():
            self.WindowState = WindowState.Normal
            self._restore_bounds = None
            self.TitleBar_Maximize(None, None)

        self.Dispatcher.BeginInvoke(DispatcherPriority.Background, Action(to_ours))

    def _set_maxed(self, maxed):
        self.MaxIcon.Visibility = Visibility.Collapsed if maxed else Visibility.Visible
        self.RestoreIcon.Visibility = Visibility.Visible if maxed else Visibility.Collapsed
        self.RootBorder.CornerRadius = CornerRadius(0 if maxed else 14)
        self.ResizeMode = ResizeMode.NoResize if maxed else ResizeMode.CanResizeWithGrip

    def TitleBar_Close(self, sender, args):
        self.Close()

    # ── Скелетон і завантаження даних ───────────────────────────

    def _load_model(self, model):
        self.model = model
        self._fill_group("files", self._file_items())
        self._extras = {
            "params": [n for n in model["param_names"] if n not in PARAMS_TO_CHECK],
            "schemes": [],
        }
        self._fill_group("params", self._param_items(PARAMS_TO_CHECK))
        self._fill_group("schemes", self._scheme_items())
        self._update_add_button("params")
        self._update_add_button("schemes")
        self._build_lookups()
        host = model["entries"][0]
        if not (host["rooms"] or host["areas"]):
            self.CheckHostButton.IsEnabled = False
            self._tips[self.CheckHostButton] = (EMPTY_HOST_NO_DATA, "bottom")
        self.render_plans()
        self._refresh_info()

    # ── скелетон і поетапне завантаження ───────────────────────
    def _start_loading(self, sender, args):
        self.ContentRendered -= self._start_loading
        self._load_started = time.time()          # 4 с рахуються від появи вікна
        self._start_timer = DispatcherTimer()
        self._start_timer.Interval = TimeSpan.FromMilliseconds(SKELETON_START_DELAY_MS)
        self._start_timer.Tick += self._begin_loading
        self._start_timer.Start()

    def _begin_loading(self, sender, args):
        self._start_timer.Stop()
        self._load_steps = collect_model_steps(doc, self._load_result)
        self._queue_load_step()

    def _queue_load_step(self):
        # Background - нижче за рендер: між кроками вікно встигає перемалювати скелетон
        self.Dispatcher.BeginInvoke(DispatcherPriority.Background, Action(self._next_load_step))

    def _next_load_step(self):
        try:
            next(self._load_steps)
        except StopIteration:
            self._on_data_ready()
            return
        except Exception as ex:
            MessageBox.Show(u"Не вдалося зібрати дані:\n{}".format(ex), u"Перевірка ТЕП")
            self.Close()
            return
        self._queue_load_step()

    def _on_data_ready(self):
        model = analyze_model(self._load_result["model"], EXTRA_PARAMS, EXTRA_AREA_PARAMS)
        self._load_model(model)
        wait = SKELETON_MIN_S - (time.time() - self._load_started)
        if wait <= 0:
            self._hide_skeleton()
            return
        self._skeleton_timer = DispatcherTimer()
        self._skeleton_timer.Interval = TimeSpan.FromSeconds(wait)
        self._skeleton_timer.Tick += self._skeleton_tick
        self._skeleton_timer.Start()

    def _skeleton_tick(self, sender, args):
        self._skeleton_timer.Stop()
        self._hide_skeleton()

    def _hide_skeleton(self):
        layer = self.SkeletonLayer

        def hidden(s, e):
            layer.Visibility = Visibility.Collapsed
            self._update_glass()

        self._tween(layer, UIElement.OpacityProperty, 0.0, SKELETON_FADE_MS, hidden)

    # ── дані для плану ──────────────────────────────────────────
    def _build_lookups(self, keep_palette=False):
        self._style_cache = {}
        if not keep_palette:
            self._palette = {}
            self._next_color = 0
        self._room_lookup = {}
        self._area_lookup = {}
        for index, entry in enumerate(self.model["entries"]):
            for info in entry["result"]["infos"]:
                self._room_lookup[("room", index, info["id"].ToString())] = info
            for info in entry["areas_result"]["infos"]:
                self._area_lookup[("area", index, info["id"].ToString())] = info

    def _quick_check(self, only_host):
        for item in self._enabled_items("files"):
            item.set_silent(item.Key == 0 if only_host else True)
        for group in ("params", "schemes"):
            for item in self._enabled_items(group):
                item.set_silent(True)
        for group in ("files", "params", "schemes"):
            self._sync_all_box(group)
        if only_host:
            title = LOADING_HOST.format(file_steam(self.model["entries"][0]["title"]))
        else:
            title = LOADING_ALL
        self._show_loading(title)
        self._later(LOADING_DELAY_MS, self._finish_quick_check)

    def _finish_quick_check(self):
        files = set(self.checked_keys("files"))
        self._selected = [t for t in self._selected if t[1] in files]
        self.ApplyButton.IsEnabled = False
        self._layout_run_mode = "grow"

        def done():
            self._refresh_info()
            self._hide_loading()

        self._render_async(done)

    def _show_loading(self, title):
        self._loading_at = time.time()
        self.LoadingTitle.Text = title
        card = self.LoadingCard
        card.Visibility = Visibility.Visible
        self._tween(card, UIElement.OpacityProperty, 1.0, MENU_ANIM_MS)
        self._tween(self.EmptyContent, UIElement.OpacityProperty, 0.12, MENU_ANIM_MS)

    def _hide_loading(self):
        if self._hold_empty:
            return                                          # сховає сама анімація, коли плашка почне рости
        card = self.LoadingCard
        card.BeginAnimation(UIElement.OpacityProperty, None)
        card.Opacity = 0.0
        card.Visibility = Visibility.Collapsed
        self.EmptyContent.BeginAnimation(UIElement.OpacityProperty, None)
        self.EmptyContent.Opacity = 1.0

    def CheckAllButton_Click(self, sender, args):
        self._quick_check(only_host=False)

    def CheckHostButton_Click(self, sender, args):
        self._quick_check(only_host=True)

    # ── оновлення: перечитати активний файл, змінити лише те, що змінилось ──
    def RefreshButton_Click(self, sender, args):
        if self.model is None or self._refreshing:
            return
        self._refreshing = True
        self._tags_update()                    # мітки зникають, поки перечитуємо - оновленню легше
        self._exp_cache = None                 # дані змінюються - прев'ю експорту застаріли
        self._exp_version += 1
        self.RefreshButton.IsEnabled = False
        self.RefreshButton.Tag = u"on"
        self.InfoText.Text = REFRESH_TEXT
        self.RefreshDots.Visibility = Visibility.Visible
        self._refresh_started = time.time()
        self._tour_event(u"refresh")
        self._run_steps(self._refresh_steps(), self._after_refresh, self._refresh_failed)

    def _run_steps(self, steps, done, fail, slice_ms=STEP_SLICE_MS):
        def run():
            started = time.time()
            try:
                while time.time() - started < slice_ms / 1000.0:
                    next(steps)
            except StopIteration:
                done()
                return
            except Exception as ex:
                fail(ex)
                return
            self.Dispatcher.BeginInvoke(DispatcherPriority.Background, Action(run))

        self.Dispatcher.BeginInvoke(DispatcherPriority.Background, Action(run))

    def _refresh_failed(self, ex):
        self._refresh_done()
        self._refresh_info()
        MessageBox.Show(REFRESH_FAIL.format(ex), u"Перевірка ТЕП")

    def _geometry_signature(self, geometry):
        rooms = dict((k, (v["level_id"], outline_signature(v["loops"])))
                     for k, v in geometry["rooms"].items())
        areas = dict((k, (v["level_id"], outline_signature(v["loops"])))
                     for k, v in geometry["areas"].items())
        walls = dict((k, outline_signature(v)) for k, v in geometry["structure"].items())
        return rooms, areas, walls

    def _refresh_steps(self):
        model = self.model
        entry = model["entries"][0]                       # активний файл
        old_sig = self._geometry_signature(entry["geometry"])
        yield
        entry["rooms"] = collect_rooms(entry["doc"])
        entry["areas"] = collect_areas(entry["doc"])
        yield
        geometry = {}
        for _ in collect_geometry_steps(entry, geometry):
            yield
        entry["geometry"] = geometry
        self._refresh_geometry_changed = self._geometry_signature(geometry) != old_sig
        yield
        entries = model["entries"]
        catalog, area_catalog = {}, {}
        for _ in build_param_catalog_steps(entries, "rooms", catalog):
            yield
        for _ in build_param_catalog_steps(entries, "areas", area_catalog):
            yield
        model["catalog"] = catalog
        model["area_catalog"] = area_catalog
        param_names, unknown = resolve_param_names(list(self._extras["params"]), catalog)
        area_names, unknown_area = resolve_param_names(list(EXTRA_AREA_PARAMS), area_catalog,
                                                       AREA_PARAMS_TO_CHECK)
        _ROOMING.pop(_doc_key(entry["doc"]), None)
        room_infos = []
        for room in entry["rooms"]:                       # аналіз лише активного файлу
            room_infos.append(room_info(room, param_names))
            yield
        area_infos = []
        for area in entry["areas"]:
            area_infos.append(area_info(area, area_names))
            yield
        entry["result"] = analyze_document(entry["doc"], entry["rooms"], param_names, room_infos)
        yield
        entry["areas_result"] = analyze_areas(entry["doc"], entry["areas"], area_names, area_infos)
        yield
        model.update({
            "param_names": param_names,
            "unknown_params": unknown,
            "area_param_names": area_names,
            "unknown_area_params": unknown_area,
            "missing_schemes": missing_area_schemes(entries),
            "summary": build_summary(entries),
        })
        self._build_lookups(keep_palette=True)
        yield

    def _after_refresh(self):
        left = REFRESH_MIN_MS - (time.time() - self._refresh_started) * 1000.0
        if left > 0:
            self._later(int(left), self._after_refresh_now)
            return
        self._after_refresh_now()

    def _after_refresh_now(self):
        self._selected = [t for t in self._selected
                          if t in self._room_lookup or t in self._area_lookup]
        host = self.model["entries"][0]
        has_data = bool(host["rooms"] or host["areas"])
        self.CheckHostButton.IsEnabled = has_data
        if has_data and self._host_tip is not None:
            self._tips[self.CheckHostButton] = self._host_tip
        elif not has_data:
            self._tips[self.CheckHostButton] = (EMPTY_HOST_NO_DATA, "bottom")

        def done():
            self._refresh_info()
            self._refresh_done()

        if self.PlanCanvas.Width > 0 and self._refresh_geometry_changed:
            self._render_async(done)                      # змінились контури — інакше ніяк
            return
        if self.PlanCanvas.Width > 0:                     # лише кольори / рамки / мітки - порціями
            self._run_steps(self._apply_changes_steps(), done, lambda ex: done(), REFRESH_SLICE_MS)
            return
        done()

    def _refresh_done(self):
        self._refreshing = False
        self._tags_update()                    # оновлено - мітки повертаються (якщо увімкнені)
        self.RefreshButton.IsEnabled = True
        self.RefreshButton.Tag = None
        self.RefreshDots.Visibility = Visibility.Collapsed
        self._tour_event(u"refresh_done")

    # ── Ліва панель: файли, параметри, схеми ────────────────────

    # ── ліва панель: побудова списків ──────────────────────────
    def _item(self, group, key, label, chip=u"", checked=False, enabled=True):
        return CheckItem(group, key, label, chip, checked, self._item_changed, enabled)

    def _file_items(self):
        items = []
        for index, entry in enumerate(self.model["entries"]):
            label = entry["title"]
            if not entry["rooms"]:
                label = u"{} {}".format(label, LABEL_EMPTY)
            items.append(self._item("files", index, label, file_kind(entry)))
        for name in self.model["unloaded"]:
            items.append(self._item("files", None, name, u"лінк", enabled=False))
        return items

    def _param_items(self, names):
        catalog = self.model["catalog"]
        return [self._item("params", n, n, param_chip(catalog, n)) for n in names]

    def _scheme_items(self):
        return [self._item("schemes", n, n) for n in AREA_SCHEMES_REQUIRED]

    def _fill_group(self, group, items):
        self._groups[group]["items"] = make_collection(items)
        self._groups[group]["list"].ItemsSource = self._groups[group]["items"]
        self._sync_all_box(group)

    def _enabled_items(self, group):
        return [i for i in self._groups[group]["items"] if i.Enabled]

    def checked_keys(self, group):
        return [i.Key for i in self._enabled_items(group) if i.IsChecked]

    # ── ліва панель: реакція на чекбокси ───────────────────────
    def _sync_all_box(self, group):
        items = self._enabled_items(group)
        self._groups[group]["all"].IsChecked = bool(items) and all(i.IsChecked for i in items)

    def _group_changed(self, group):
        self.ApplyButton.IsEnabled = True

    def ApplyButton_Click(self, sender, args):
        files = set(self.checked_keys("files"))
        self._selected = [t for t in self._selected if t[1] in files]
        self.ApplyButton.IsEnabled = False
        self._layout_run_mode = "diff" if self.PlanCanvas.Width > 0 else "grow"   # плани є - зсуви, порожньо - плашка
        self._rebuild_plans(lambda: self._tour_event(u"applied"))

    def _item_changed(self, item):
        self._sync_all_box(item.Group)
        self._group_changed(item.Group)
        if item.Group == "files" and item.IsChecked and self._link_in([item.Key]):
            self._tour_event(u"link_ticked")
        if item.Group == "files":
            self._ready_files_changed()

    def AllToggle_Click(self, sender, args):
        group = sender.Tag
        value = bool(sender.IsChecked)
        for item in self._enabled_items(group):
            item.set_silent(value)
        self._group_changed(group)
        self._tour_event(u"param_added")
        if group == "files" and value and self._link_in(self.checked_keys("files")):
            self._tour_event(u"link_ticked")
        if group == "files":
            self._ready_files_changed()

    # ── спливне вікно «Додати …» (параметри і схеми) ───────────
    def _update_add_button(self, group):
        count = len(self._extra_keys(group))
        self._add_buttons[group].Tag = unicode(count) if count else None

    def _open_picker(self, group, title, names, chip_of, target):
        self._tour_event(u"picker")
        chosen = set(self._extra_keys(group))
        self._picker_group = group
        self._picker_items = [CheckItem("picker", n, n, chip_of(n), n in chosen, self._picker_changed)
                              for n in names]
        self.PickerApplyButton.IsEnabled = False
        self.PickerTitle.Text = title
        self.PickerOnlyChosen.IsChecked = False
        self.PickerSearch.Text = u""
        self._refilter_picker()
        self.PickerPopup.PlacementTarget = target
        self.PickerPopup.IsOpen = True

    def _picker_changed(self, item):
        chosen = [i.Key for i in self._picker_items if i.IsChecked]
        self.PickerApplyButton.IsEnabled = chosen != self._extras[self._picker_group]
        if item.IsChecked:
            self._tour_event(u"param_ticked")

    def _refilter_picker(self):
        text = (self.PickerSearch.Text or u"").strip().lower()
        only_chosen = bool(self.PickerOnlyChosen.IsChecked)
        self.PickerHint.Visibility = Visibility.Collapsed if text else Visibility.Visible
        items = [i for i in self._picker_items
                 if text in i.Label.lower() and (i.IsChecked or not only_chosen)]
        self.PickerList.ItemsSource = make_collection(items)

    def PickerSearch_TextChanged(self, sender, args):
        self._refilter_picker()

    def PickerOnlyChosen_Click(self, sender, args):
        self._refilter_picker()

    def _extra_keys(self, group):
        return list(self._extras[group])

    def PickerAdd_Click(self, sender, args):
        group = self._picker_group
        self.PickerPopup.IsOpen = False
        self._tour_event(u"param_added")                    # натиснули «Застосувати» у віконці
        chosen = [i.Key for i in self._picker_items if i.IsChecked]
        if chosen == self._extras[group]:
            return
        self._extras[group] = chosen
        if group == "params":
            analyze_model(self.model, chosen, EXTRA_AREA_PARAMS)
            self._build_lookups()
        self._update_add_button(group)
        self._group_changed(group)

    def AddParamButton_Click(self, sender, args):
        catalog = self.model["catalog"]
        self._open_picker("params", u"Додати параметр кімнат", available_extra_params(catalog),
                          lambda n: param_chip(catalog, n), sender)

    def AddSchemeButton_Click(self, sender, args):
        names = [n for n in all_scheme_names(self.model) if n not in AREA_SCHEMES_REQUIRED]
        self._open_picker("schemes", u"Додати схему", names, lambda n: u"", sender)

    def _file_rows(self, index):
        rows = [("param", p) for p in self._row_keys("params")]
        schemes_here = set(i["scheme"] for i in self.model["entries"][index]["areas_result"]["good"])
        rows += [("scheme", s) for s in self._row_keys("schemes") if s in schemes_here]
        return rows

    def _item_label(self, item):
        return item[1] if item[0] == "param" else u"Схема: {}".format(item[1])

    def _picker_row(self, label, colors, ticked, pick):
        row = Border()
        row.CornerRadius = CornerRadius(6)
        row.Padding = Thickness(8, 6, 8, 6)
        row.Background = self._brush["transparent"]
        row.Cursor = Cursors.Hand
        dock = DockPanel()
        mark = Canvas()                                     # галочка поточного значення
        mark.Width = mark.Height = 14
        mark.Margin = Thickness(8, 0, 0, 0)
        mark.VerticalAlignment = VerticalAlignment.Center
        DockPanel.SetDock(mark, Dock.Right)
        if ticked:
            tick = WpfPath()
            tick.Data = WpfGeometry.Parse(EDIT_TICK)
            tick.Stroke = self._brush["accent"]
            tick.StrokeThickness = 1.6
            tick.StrokeStartLineCap = tick.StrokeEndLineCap = PenLineCap.Round
            tick.StrokeLineJoin = PenLineJoin.Round
            mark.Children.Add(tick)
        dock.Children.Add(mark)
        swatch = Rectangle()                                # колір значення - як на плані
        swatch.Width, swatch.Height = 14, 10
        swatch.RadiusX = swatch.RadiusY = 2.5
        swatch.StrokeThickness = 1
        swatch.Margin = Thickness(0, 0, 8, 0)
        swatch.VerticalAlignment = VerticalAlignment.Center
        if colors is None:                                  # нове значення - колір ще не призначено
            swatch.Fill = self._brush["transparent"]
            swatch.Stroke = self._brush["accent"]
            dashes = DoubleCollection()
            dashes.Add(2)
            dashes.Add(1.5)
            swatch.StrokeDashArray = dashes
        else:
            swatch.Fill = colors[0]
            swatch.Stroke = colors[2]
        DockPanel.SetDock(swatch, Dock.Left)
        dock.Children.Add(swatch)
        text = TextBlock()
        text.Text = label
        text.FontSize = 12
        text.Foreground = self._brush["accent"] if ticked else self._brush["white"]
        text.TextTrimming = TextTrimming.CharacterEllipsis
        text.VerticalAlignment = VerticalAlignment.Center
        dock.Children.Add(text)
        row.Child = dock
        row.MouseEnter += lambda s, e: setattr(s, "Background", self._brush["row_hover"])
        row.MouseLeave += lambda s, e: setattr(s, "Background", self._brush["transparent"])
        row.MouseLeftButtonUp += lambda s, e: pick()
        return row

    # ── розширення лівої панелі за правий край ─────────────────
    def LeftResize_Down(self, sender, args):
        self._left_resize_start = (args.GetPosition(self.PlanViewport).X, self._left_width)
        sender.CaptureMouse()
        args.Handled = True

    def LeftResize_Move(self, sender, args):
        if self._left_resize_start is None:
            return
        start_x, start_w = self._left_resize_start
        x = args.GetPosition(self.PlanViewport).X
        # не заходити на картку праворуч: лишаємо відступ як між панелями
        max_w = (self.PlanViewport.ActualWidth - self.LeftPanel.Margin.Left
                 - self._detail_width - 12 - FIT_MARGIN_PX)
        self._left_width = max(LEFT_MIN_W_PX, min(max_w, start_w + (x - start_x)))
        self._layout_overlays()

    def LeftResize_Up(self, sender, args):
        if self._left_resize_start is None:
            return
        self._left_resize_start = None
        sender.ReleaseMouseCapture()
        args.Handled = True

    # ── меню: плавне згортання груп (Файли / Кімнатні параметри / Схеми) ──
    def TreeToggle_Click(self, sender, args):
        body = getattr(self, sender.Tag, None)
        if body is not None:
            self._fold_tree(body, bool(sender.IsChecked))

    def _fold_tree(self, body, show):
        opened = getattr(self, "_tree_open", None)
        if opened is None:
            opened = self._tree_open = {}
        opened[body.Name] = show
        start = body.ActualHeight if body.Visibility == Visibility.Visible else 0.0
        body.BeginAnimation(FrameworkElement.HeightProperty, None)
        body.Height = start
        target = 0.0
        if show:
            body.Visibility = Visibility.Visible
            target = self._tree_body_height(body)

        def finished(s, e):
            if opened.get(body.Name) != show:
                return                                      # встигли клацнути ще раз
            body.BeginAnimation(FrameworkElement.HeightProperty, None)
            body.Height = float("nan")                      # далі висота - за вмістом
            if not show:
                body.Visibility = Visibility.Collapsed

        self._tween(body, FrameworkElement.HeightProperty, target, TREE_FOLD_MS, finished)
        self._tween(body, UIElement.OpacityProperty, 1.0 if show else 0.0, TREE_FOLD_MS)
        margin = ThicknessAnimation(TREE_BODY_MARGIN if show else TREE_BODY_FOLDED,
                                    Duration(TimeSpan.FromMilliseconds(TREE_FOLD_MS)))
        ease = CubicEase()
        ease.EasingMode = EasingMode.EaseOut
        margin.EasingFunction = ease
        body.BeginAnimation(FrameworkElement.MarginProperty, margin)

    def _tree_body_height(self, body):
        pad, line, m = body.Padding, body.BorderThickness, TREE_BODY_MARGIN
        width = body.Parent.ActualWidth - m.Left - m.Right - pad.Left - pad.Right - line.Left - line.Right
        child = body.Child
        child.Measure(Size(max(width, 0.0), float("inf")))
        return child.DesiredSize.Height + pad.Top + pad.Bottom + line.Top + line.Bottom

    # ── Анімація розкладки ──────────────────────────────────────

    def _start_layout_anim(self, mode, groups, ghosts, fit=False, old_labels=()):
        token = object()
        self._layout_run = {"token": token, "mode": mode, "groups": groups, "built": False, "played": False,
                      "kept_labels": set(), "new_files": set()}
        if mode == "grow":
            wait = 0.0
            if self.LoadingCard.Visibility == Visibility.Visible:   # текст плашки - не менше LOADING_MIN_MS
                wait = LOADING_MIN_MS - (time.time() - self._loading_at) * 1000.0

            def grow():
                if self._layout_run is None or self._layout_run["token"] is not token:
                    return                                  # тим часом почалась інша розкладка
                origin = self._grow_origin()                # де плашка на екрані - до «Вмістити»
                if fit and self.IsLoaded:
                    self.fit_plans()
                self._hold_empty = False
                self._update_empty()
                if self.LoadingCard.Visibility == Visibility.Visible:
                    self._hide_loading()                    # її місце займає картка, що росте
                self._play_grow(origin)
                self._later(int(motion_ms(GROW_MS)) + 1, lambda: self._anim_played(token))

            if wait > 1:
                self._later(int(wait), grow)
            else:
                grow()
            return
        total = self._play_diff(groups, ghosts, old_labels)
        if self.LoadingCard.Visibility == Visibility.Visible:
            self._hide_loading()
        self._later(int(motion_ms(total)) + 1, lambda: self._anim_played(token))

    def _play_diff(self, groups, ghosts, old_labels=()):
        new = {}
        for group in groups:
            for key, box in group["keys"]:
                new[key] = box
        old = dict((k, (Canvas.GetLeft(c), Canvas.GetTop(c), c.Width, c.Height)) for k, c in ghosts.items())
        removed = [k for k in ghosts if k not in new]
        kept = [k for k in ghosts if k in new]
        added = [k for k in new if k not in ghosts]
        old_files = set(k[0] for k in ghosts)
        self._layout_run["new_files"] = set(g["index"] for g in groups) - old_files   # з'являться смугою в кінці
        new_labels = {}
        for group in groups:
            for key, pos in group["labels"]:
                new_labels[key] = pos
        gone_labels = [b for b, key in old_labels if key not in new_labels]
        for block in gone_labels:                           # підпис прибраного - тане разом зі смугою
            _anim_to(block, UIElement.OpacityProperty, block.Opacity, 0.0, 0, DIFF_FADE_MS, EasingMode.EaseOut)
        t = 0.0
        if removed:
            columns = {}
            for k in removed:                               # колонка = файл + параметр (схема)
                columns.setdefault((k[0], k[2]), []).append(k)
            for keys in columns.values():
                top = min(old[k][1] for k in keys)
                bottom = max(old[k][1] + old[k][3] for k in keys)
                speed = max(bottom - top, 1.0) / DIFF_FADE_MS   # один «градієнт» на всю колонку
                for k in keys:
                    x, y, w, h = old[k]
                    self._sweep_out(ghosts[k], (bottom - (y + h)) / speed, h / speed)
            t += DIFF_FADE_MS
        moving = [k for k in kept if abs(old[k][0] - new[k][0]) > 0.01 or abs(old[k][1] - new[k][1]) > 0.01]
        label_moves = []
        for block, key in old_labels:                       # той самий підпис - їде разом зі своїми планами
            if key in new_labels:
                self._layout_run["kept_labels"].add(key)
                a = (Canvas.GetLeft(block), Canvas.GetTop(block), 0.0, 0.0)
                b = (new_labels[key][0], new_labels[key][1], 0.0, 0.0)
                if abs(a[0] - b[0]) > 0.01 or abs(a[1] - b[1]) > 0.01:
                    label_moves.append((block, a, b))
        if moving or label_moves:
            for k in moving:
                _move_box(ghosts[k], old[k], new[k], t, DIFF_MOVE_MS, size=False)
            for block, a, b in label_moves:
                _move_box(block, a, b, t, DIFF_MOVE_MS, size=False)
            t += DIFF_MOVE_MS
        if added:
            def centre(b):
                return b[0] + b[2] / 2.0, b[1] + b[3] / 2.0

            for k in added:
                same = [c for c in kept if c[0] == k[0] and c[1] == k[1]]   # той самий файл і поверх
                if not same:
                    continue                                # новий файл - проявиться смугою в кінці
                pool = [c for c in same if c[2][0] == k[2][0]] or same   # параметр - від параметра, схема - від схеми
                cx, cy = centre(new[k])
                src = min(pool, key=lambda c: (centre(new[c])[0] - cx) ** 2 + (centre(new[c])[1] - cy) ** 2)
                w, h = old[src][2], old[src][3]
                brush = VisualBrush(ghosts[src])            # жива копія сусідньої клітинки
                brush.ViewboxUnits = BrushMappingMode.Absolute
                brush.Viewbox = Rect(0, 0, w, h)
                brush.Stretch = Stretch.Fill
                copy = Rectangle()
                copy.Fill = brush
                copy.IsHitTestVisible = False
                copy.Opacity = 0.0
                start = (new[src][0], new[src][1], w, h)
                _place_box(copy, start)
                self._card_layer.Children.Add(copy)
                _show_at(copy, t)
                _move_box(copy, start, (new[k][0], new[k][1], w, h), t, DIFF_COPY_MS, size=False)
            t += DIFF_COPY_MS
        return t

    # ── анімація розкладки ─────────────────────────────────────
    def _stop_layout_anim(self):
        self._layout_run = None
        self._grow_card = None
        self._hold_empty = False
        self._reveal_token = None
        layer = self._card_layer
        layer.BeginAnimation(UIElement.OpacityProperty, None)
        layer.Opacity = 1.0
        layer.Children.Clear()
        canvas = self.PlanCanvas
        canvas.BeginAnimation(UIElement.OpacityProperty, None)
        canvas.Opacity = 1.0

    def _card(self, box, opacity=0.0):
        s = self._scale.ScaleX or 1.0
        card = Border()
        card.Background = self.FindResource("TableBackgroundBrush")
        card.BorderBrush = self.FindResource("TableBorderBrush")
        card.BorderThickness = Thickness(1.0 / s)
        card.CornerRadius = CornerRadius(CARD_RADIUS_PX / s)
        card.IsHitTestVisible = False
        card.Opacity = opacity
        _place_box(card, box)
        self._card_layer.Children.Add(card)
        return card

    def _grow_origin(self):
        view = self.PlanViewport
        plate = self.LoadingCard
        if plate.Visibility == Visibility.Visible and plate.ActualWidth > 0:
            a = plate.TranslatePoint(Point(0, 0), view)
            b = plate.TranslatePoint(Point(plate.ActualWidth, plate.ActualHeight), view)
            return a.X, a.Y, b.X - a.X, b.Y - a.Y
        left, top, width, height = self._fit_area()
        w, h = GROW_FROM_PX
        return left + (width - w) / 2.0, top + (height - h) / 2.0, w, h

    def _play_grow(self, origin):
        s = self._scale.ScaleX or 1.0
        tx, ty = self._translate.X, self._translate.Y
        x, y, w, h = origin
        start = ((x - tx) / s, (y - ty) / s, w / s, h / s)  # екран → координати плану (вже після «Вмістити»)
        full = (0.0, 0.0, self.PlanCanvas.Width, self.PlanCanvas.Height)
        card = self._card(start, opacity=1.0)
        self._grow_card = card                              # за нею йде підсвітка туру
        _move_box(card, start, full, 0, GROW_MS)
        return GROW_MS

    def _sweep_out(self, element, begin, ms):
        mask = LinearGradientBrush()
        mask.StartPoint = Point(0, 0)
        mask.EndPoint = Point(0, 1)
        solid = GradientStop(WpfColor.FromArgb(255, 0, 0, 0), 1.0)
        clear = GradientStop(WpfColor.FromArgb(0, 0, 0, 0), 1.0 + DIFF_SWEEP_SOFT)
        mask.GradientStops.Add(solid)
        mask.GradientStops.Add(clear)
        element.OpacityMask = mask
        _anim_to(solid, GradientStop.OffsetProperty, 1.0, -DIFF_SWEEP_SOFT, begin, ms, None)
        _anim_to(clear, GradientStop.OffsetProperty, 1.0 + DIFF_SWEEP_SOFT, 0.0, begin, ms, None)

    def _sweep_in(self, element, begin, ms):
        mask = LinearGradientBrush()
        mask.StartPoint = Point(0, 0)
        mask.EndPoint = Point(0, 1)
        solid = GradientStop(WpfColor.FromArgb(255, 0, 0, 0), -DIFF_SWEEP_SOFT)
        clear = GradientStop(WpfColor.FromArgb(0, 0, 0, 0), 0.0)
        mask.GradientStops.Add(solid)
        mask.GradientStops.Add(clear)
        element.OpacityMask = mask
        _anim_to(solid, GradientStop.OffsetProperty, -DIFF_SWEEP_SOFT, 1.0, begin, ms, None)
        _anim_to(clear, GradientStop.OffsetProperty, 0.0, 1.0 + DIFF_SWEEP_SOFT, begin, ms, None)

    def _layout_built(self):
        if self._layout_run is not None:
            self._layout_run["built"] = True
            self._maybe_reveal()

    def _anim_played(self, token):
        if self._layout_run is not None and self._layout_run["token"] is token:
            self._layout_run["played"] = True
            self._maybe_reveal()

    def _maybe_reveal(self):
        anim = self._layout_run
        if not (anim["built"] and anim["played"]):
            return
        self._layout_run = None
        self._grow_card = None                              # тур далі підсвічує саму розкладку - того ж розміру
        labels = []
        kept = anim.get("kept_labels", set())
        for block, cells in self._iso_labels:
            if self._label_keys.get(block) in kept:
                continue                                    # підпис був і лишився - не зникає й не проявляється
            labels.append((block, block.Opacity))          # ізоляція могла сховати підпис - лишаємо як є
            block.BeginAnimation(UIElement.OpacityProperty, None)
            block.Opacity = 0.0
        canvas = self.PlanCanvas
        layer = self._card_layer
        token = object()
        self._reveal_token = token
        masked = []

        def gone(*args):
            if self._reveal_token is not token:
                return                                      # тим часом почалась нова розкладка
            self._reveal_token = None
            for cell in masked:
                cell.OpacityMask = None
            layer.BeginAnimation(UIElement.OpacityProperty, None)
            layer.Children.Clear()
            layer.Opacity = 1.0
            canvas.BeginAnimation(UIElement.OpacityProperty, None)
            canvas.Opacity = 1.0
            for block, target in labels:
                self._tween(block, UIElement.OpacityProperty, target, LABEL_FADE_MS)

        canvas.BeginAnimation(UIElement.OpacityProperty, None)
        canvas.Opacity = 1.0                                # справжні плани - вже під копіями / плашкою
        if anim["mode"] == "diff":                          # копії тануть - кольори плавно стають новими
            fresh = {}
            for info in self._iso_cells:                    # новий файл - проявляється смугою зверху вниз
                if info["key"][0] in anim["new_files"]:
                    fresh.setdefault(info["key"][0], []).append(info)
            for cells in fresh.values():
                top = min(c["box"][1] for c in cells)
                bottom = max(c["box"][1] + c["box"][3] for c in cells)
                speed = max(bottom - top, 1.0) / DIFF_FILE_IN_MS
                for c in cells:
                    self._sweep_in(c["cell"], (c["box"][1] - top) / speed, c["box"][3] / speed)
                    masked.append(c["cell"])
            self._tween(layer, UIElement.OpacityProperty, 0.0, DIFF_CROSS_MS)
            end = max(DIFF_CROSS_MS, DIFF_FILE_IN_MS if fresh else 0)
            self._later(int(motion_ms(end)) + 1, gone)
            return
        # плашка збирається в лівий верхній кут і відкриває плани
        full = (0.0, 0.0, canvas.Width, canvas.Height)
        corner = (0.0, 0.0, 0.0, 0.0)
        fade_at = COLLAPSE_MS * (1.0 - COLLAPSE_FADE_K)
        for card in list(layer.Children):
            _move_box(card, full, corner, 0, COLLAPSE_MS)
            _anim_to(card, UIElement.OpacityProperty, 1.0, 0.0, fade_at, COLLAPSE_MS - fade_at, EasingMode.EaseOut)
        self._later(int(motion_ms(COLLAPSE_MS)) + 1, gone)

    # ── Плани: побудова матриці, фігури, мітки ──────────────────

    def _row_keys(self, group):
        return self.checked_keys(group) + self._extras[group]

    # ── плани: малювання ────────────────────────────────────────
    def _add_text(self, parent, text, x, y, size, brush, width=None, bold=False, center=False):
        block = TextBlock()
        block.Text = text
        block.FontSize = size
        block.Foreground = brush
        block.IsHitTestVisible = False
        if bold:
            block.FontWeight = FontWeights.SemiBold
        if width is not None:
            block.Width = max(width, 1.0)
            block.TextTrimming = TextTrimming.CharacterEllipsis
        if center:
            block.TextAlignment = TextAlignment.Center
        Canvas.SetLeft(block, x)
        Canvas.SetTop(block, y)
        parent.Children.Add(block)
        return block

    def _file_columns(self, index, geometry):
        cached = self._columns_cache.get(index)
        if cached is not None and cached[0] is geometry:
            return cached[1]
        self._inset_cache = {}                              # зсунуті контури старої геометрії вже не потрібні
        columns = self._build_columns(geometry)
        self._columns_cache[index] = (geometry, columns)
        return columns

    def _build_columns(self, geometry):
        plans = []
        file_box = spaces_bbox(geometry)
        for level_id, level in sorted(geometry["levels"].items(), key=lambda kv: kv[1]["z_m"]):
            plan = plan_for_level(geometry, level_id, file_box)
            if plan["bbox"] is not None:
                plans.append((level_id, level, plan))
        if not plans:
            return []
        min_x = min(p[2]["bbox"][0] for p in plans)
        min_y = min(p[2]["bbox"][1] for p in plans)
        max_x = max(p[2]["bbox"][2] for p in plans)
        max_y = max(p[2]["bbox"][3] for p in plans)
        columns = []
        for level_id, level, plan in plans:
            columns.append({
                "level_id": level_id, "name": level["name"], "plan": plan,
                "bbox": (min_x, min_y, max_x, max_y),
                "width": (max_x - min_x) * PX_PER_M, "height": (max_y - min_y) * PX_PER_M,
                "walls": (walls_geometry(plan["structure"], min_x, max_y)
                          if plan["structure"] else None),
                "room_shapes": dict((k, plan_geometry(v["loops"], min_x, max_y))
                                    for k, v in plan["rooms"].items()),
                "area_shapes": dict((k, plan_geometry(v["loops"], min_x, max_y))
                                    for k, v in plan["areas"].items()),
            })
        return columns

    def _draw_group(self, canvas, index, title, col_specs, grid_rows, y, out):
        group_width = ROW_LABEL_W + sum(w + PLAN_GAP_PX for _, w in col_specs)
        title_block = self._add_text(canvas, title, 0, y, 18, self._brush["file"],
                                     width=group_width, bold=True)
        self._label_keys[title_block] = ("title", index)  # той самий підпис після перебудови - не зникає
        y += FILE_TITLE_H
        x = ROW_LABEL_W
        col_blocks = []
        for label, w in col_specs:
            block = self._add_text(canvas, label, x, y, 12, self._brush["text"], width=w)
            self._label_keys[block] = ("col", index, label)
            col_blocks.append(block)
            x += w + PLAN_GAP_PX
        y += LEVEL_TITLE_H
        col_cells = [[] for _ in col_specs]
        group_cells = []
        for label, height, cells in grid_rows:
            row_block = self._add_text(canvas, label, 0, y + height / 2.0 - 8, 12, self._brush["text"],
                                       width=ROW_LABEL_W - 16)
            self._label_keys[row_block] = ("row", index, label)
            row_cells = []
            x = ROW_LABEL_W
            for j, ((level, item), (_, w)) in enumerate(zip(cells, col_specs)):
                cell = Canvas()
                cell.Width = w
                cell.Height = height
                cell.Background = self._brush["transparent"]
                Canvas.SetLeft(cell, x)
                Canvas.SetTop(cell, y)
                canvas.Children.Add(cell)
                start = len(self._shape_recs)
                for _ in self._draw_cell(cell, index, level, item):
                    yield
                info = {"cell": cell, "item": item, "recs": self._shape_recs[start:],
                        "key": (index, level["level_id"], item)}   # той самий поверх і параметр - після перебудови
                info["box"] = (x, y, w, height)            # межі клітинки на полотні плану
                info["shown"] = True
                self._cell_rows[cell] = item
                self._iso_cells.append(info)
                row_cells.append(info)
                col_cells[j].append(info)
                group_cells.append(info)
                yield
                x += w + PLAN_GAP_PX
            self._iso_labels.append((row_block, row_cells))
            y += height + PLAN_GAP_PX
        for block, cells in zip(col_blocks, col_cells):
            self._iso_labels.append((block, cells))
        self._iso_labels.append((title_block, group_cells))
        out["y"] = y + PLAN_GAP_PX
        out["width"] = group_width

    def render_plans(self):
        self._render_token = None  # скасувати фонову побудову, якщо вона йде
        self._prof = UiProfile(u"Побудова планів (одразу)") if PROFILE_UI else None
        for _ in self._render_steps():
            pass
        if self._prof is not None:
            self._prof.report()

    def _render_async(self, done):
        token = object()
        self._render_token = token
        self._prof = UiProfile(u"Побудова планів (поетапно)") if PROFILE_UI else None
        prof = self._prof
        steps = self._render_steps()

        def run():
            if self._render_token is not token:  # тим часом запустили іншу побудову
                return
            started = time.time()
            try:
                while time.time() - started < RENDER_SLICE_MS / 1000.0:
                    next(steps)
            except StopIteration:
                self._render_token = None
                self._glass_dirty()
                if prof is not None:
                    prof.slice = max(prof.slice, time.time() - started)
                    prof.report()
                done()
                return
            if prof is not None:
                prof.slice = max(prof.slice, time.time() - started)
            self.Dispatcher.BeginInvoke(DispatcherPriority.Background, Action(run))

        run()

    def _rebuild_plans(self, after=None):
        empty = not (self.PlanCanvas.Width > 0)
        if empty:
            self._show_loading(LOADING_APPLY)
        else:
            self.InfoText.Text = REBUILD_TEXT
            self.RefreshDots.Visibility = Visibility.Visible

        def done():
            if empty:
                self._hide_loading()
            elif not self._refreshing:
                self.RefreshDots.Visibility = Visibility.Collapsed
            self._refresh_info()
            if after is not None:
                after()

        self._render_async(done)

    def _render_steps(self):
        canvas = self.PlanCanvas
        was_empty = not (canvas.Width > 0)
        mode = self._layout_run_mode if (LAYOUT_ANIM and motion_on()) else None
        self._layout_run_mode = None
        fit = self._fit_on_layout or was_empty
        self._fit_on_layout = False
        self._stop_layout_anim()
        ghosts = {}
        old_labels = []
        if mode == "diff":                                  # старі клітинки й підписи - «привидами» над полотном
            ghosts = dict((info["key"], info["cell"]) for info in self._iso_cells if info.get("key") is not None)
            old_labels = list(self._label_keys.items())
        canvas.Children.Clear()
        for cell in ghosts.values():
            self._card_layer.Children.Add(cell)
        for block, key in old_labels:
            self._card_layer.Children.Add(block)
        self._label_keys = {}
        if mode == "diff" and not ghosts:
            mode = "grow"
        self._exp_cache = None                 # плани змінились - прев'ю експорту застаріли
        self._exp_version += 1
        canvas.Visibility = Visibility.Collapsed
        self._paths_by_tag = {}
        self._tag_items = []
        self._shape_recs = []
        self._style_cache = {}
        self._iso_cells = []
        self._cell_rows = {}
        self._iso_labels = []
        self._tag_points = []
        self._tag_queue = []
        self._layers = {"walls": [], "empty": [], "filled": []}
        groups = []                                         # спершу - де що стоятиме (для анімації), потім малюємо
        y = 0.0
        width = 0.0
        for index in self.checked_keys("files"):
            entry = self.model["entries"][index]
            items = self._file_rows(index)
            t0 = time.time()
            levels = self._file_columns(index, entry["geometry"])
            if self._prof is not None:
                self._prof.add(u"поверхи й контури", t0)
            yield
            if not items or not levels:
                continue
            if self._levels_vertical:
                cell_w = max(lv["width"] for lv in levels)
                col_specs = [(self._item_label(it), cell_w) for it in items]
                grid_rows = [(lv["name"], lv["height"], [(lv, it) for it in items])
                             for lv in reversed(levels)]
            else:
                row_h = max(lv["height"] for lv in levels)
                col_specs = [(lv["name"], lv["width"]) for lv in levels]
                grid_rows = [(self._item_label(it), row_h, [(lv, it) for lv in levels])
                             for it in items]
            group = self._group_layout(index, entry["title"], col_specs, grid_rows, y)
            groups.append(group)
            y = group["end"]
            width = max(width, group["width"])
        self._drawn_files = list(self.checked_keys("files"))
        canvas.Width = width
        canvas.Height = y
        if mode == "grow" and groups:
            self._hold_empty = True                         # «Вмістити» й сховати плашку - коли вона почне рости
        else:
            if fit and width > 0 and self.IsLoaded:
                self.fit_plans()
            self._update_empty()
        if mode and groups:
            canvas.Opacity = 0.0                            # плани будуються під анімацією, видно - в кінці
            self._start_layout_anim(mode, groups, ghosts, fit, old_labels)
        else:
            self._card_layer.Children.Clear()
        for group in groups:
            out = {}
            for _ in self._draw_group(canvas, group["index"], group["title"], group["col_specs"],
                                      group["grid_rows"], group["y"], out):
                yield
        canvas.Visibility = Visibility.Visible
        t0 = time.time()
        self._view_changed(force=True)
        if self._prof is not None:
            self._prof.add(u"видимість клітинок", t0)
            self._prof.counts.update({
                u"фігур": len(self._shape_recs), u"клітинок": len(self._iso_cells),
                u"міток у черзі": len(self._tag_queue),
                u"кімнат і Area": len(self._paths_by_tag)})
        if self._isolated or self._tep_check:
            self._apply_isolation(animate=False)
        self._update_empty()
        if self.PlanCanvas.Width > 0:
            self._tour_event(u"plans")
        self._layout_built()

    def _group_layout(self, index, title, col_specs, grid_rows, y):
        group_width = ROW_LABEL_W + sum(w + PLAN_GAP_PX for _, w in col_specs)
        top = y
        labels = [(("title", index), (0.0, top))]
        x = ROW_LABEL_W
        for label, w in col_specs:
            labels.append((("col", index, label), (x, top + FILE_TITLE_H)))
            x += w + PLAN_GAP_PX
        y += FILE_TITLE_H + LEVEL_TITLE_H
        boxes = []
        keys = []
        for label, height, cells in grid_rows:
            labels.append((("row", index, label), (0.0, y + height / 2.0 - 8)))
            row = []
            x = ROW_LABEL_W
            for (level, item), (_, w) in zip(cells, col_specs):
                box = (x, y, w, height)
                row.append(box)
                keys.append(((index, level["level_id"], item), box))
                x += w + PLAN_GAP_PX
            boxes.append(row)
            y += height + PLAN_GAP_PX
        return {"index": index, "title": title, "col_specs": col_specs, "grid_rows": grid_rows,
                "y": top, "end": y + PLAN_GAP_PX, "width": group_width, "boxes": boxes, "keys": keys,
                "labels": labels}

    # ── порожній стан на полотні ───────────────────────────────
    def _update_empty(self):
        if self._hold_empty:
            return                                          # плашка «Розкладаємо…» ще має побути на місці
        empty = not (self.PlanCanvas.Width > 0)
        state = self.EmptyState
        was_visible = state.Visibility == Visibility.Visible
        state.Visibility = Visibility.Visible if empty else Visibility.Collapsed
        if empty and not was_visible:
            self._place_empty()
        self._update_empty_frame()

    def _place_empty(self):
        self.UpdateLayout()
        state = self.EmptyState
        left, top, width, height = self._fit_area()
        s = self._scale.ScaleX
        # центр ділянки на екрані → координати плану: (екран − зсув) / масштаб
        x = (left + width / 2.0 - self._translate.X) / s - state.ActualWidth / 2.0
        y = (top + height / 2.0 - self._translate.Y) / s - state.ActualHeight / 2.0
        Canvas.SetLeft(state, x)
        Canvas.SetTop(state, y)
        self._update_empty_frame()

    def _update_empty_frame(self):
        state = self.EmptyState
        parts = (self.EmptyBlock, self.EmptyGuides, self.EmptyCorners)
        left, top = Canvas.GetLeft(state), Canvas.GetTop(state)
        if state.Visibility != Visibility.Visible or math.isnan(left) or math.isnan(top):
            for part in parts:
                part.Visibility = Visibility.Collapsed
            return
        s = self._scale.ScaleX or 1.0
        pad = EMPTY_FRAME_PAD
        x0, y0 = left - pad, top - pad
        x1, y1 = left + state.ActualWidth + pad, top + state.ActualHeight + pad
        if self._grid_tile:                                 # краї - точно по лініях сітки (назовні)
            step = self._grid_tile / s                      # крок сітки в координатах плану
            off = 0.5 / s                                   # лінія сітки - посередині пікселя
            down = lambda v: math.floor((v - off) / step) * step + off
            up = lambda v: math.ceil((v - off) / step) * step + off
            x0, y0, x1, y1 = down(x0), down(y0), up(x1), up(y1)
        block = self.EmptyBlock
        Canvas.SetLeft(block, x0)
        Canvas.SetTop(block, y0)
        block.Width = x1 - x0
        block.Height = y1 - y0
        # лінії - лише через видиму частину полотна (+ ширина вікна запасу з кожного боку):
        # геометрія на мільйони пікселів перемальовувалась щокадру і гальмувала все вікно
        vp = self.PlanViewport
        span = max(vp.ActualWidth, vp.ActualHeight, 1.0) / s
        tx, ty = self._translate.X, self._translate.Y
        lx0, lx1 = -tx / s - span, (vp.ActualWidth - tx) / s + span
        ly0, ly1 = -ty / s - span, (vp.ActualHeight - ty) / s + span
        self.EmptyGuides.Data = WpfGeometry.Parse(
            u"M{0:.2f},{4:.2f} H{1:.2f} M{0:.2f},{5:.2f} H{1:.2f} "
            u"M{6:.2f},{2:.2f} V{3:.2f} M{7:.2f},{2:.2f} V{3:.2f}".format(lx0, lx1, ly0, ly1, y0, y1, x0, x1))
        self.EmptyGuides.StrokeThickness = EMPTY_GUIDE_PX / s
        arm = EMPTY_CORNER_ARM / s
        crosses = [u"M{0:.2f},{1:.2f} H{2:.2f} M{3:.2f},{4:.2f} V{5:.2f}".format(
            cx - arm, cy, cx + arm, cx, cy - arm, cy + arm) for cx in (x0, x1) for cy in (y0, y1)]
        self.EmptyCorners.Data = WpfGeometry.Parse(u" ".join(crosses))
        self.EmptyCorners.StrokeThickness = EMPTY_CORNER_PX / s
        for part in parts:
            part.Visibility = Visibility.Visible
        self._sync_skeleton_empty(x0, y0, x1, y1)

    def _sync_skeleton_empty(self, x0, y0, x1, y1):
        if self.SkeletonLayer.Visibility != Visibility.Visible:
            return
        s = self._scale.ScaleX or 1.0
        tx, ty = self._translate.X, self._translate.Y
        corner = self.PlanContent.TranslatePoint(Point(x0 * s + tx, y0 * s + ty), self.SkeletonBody)
        block = self.SkeletonEmpty
        block.HorizontalAlignment = HorizontalAlignment.Left
        block.VerticalAlignment = VerticalAlignment.Top
        block.Margin = Thickness(corner.X, corner.Y, 0, 0)
        block.Width = (x1 - x0) * s
        block.Height = (y1 - y0) * s

    # ── мітки на вимогу: створюються для клітинок у вікні, коли план досить близько ──
    def _queue_visible_tags(self):
        if self._tag_pumping or not self._tags_wanted():
            return
        if self._tag_queue or self._next_tag_cell() is not None:
            self._tag_pumping = True
            self._next_tag_slice()

    def _next_tag_cell(self):
        if PX_PER_M * self._scale.ScaleX < TAG_LOD_PX_PER_M * TAG_PREFETCH_K:
            return None
        for info in self._iso_cells:
            if info["shown"] and not info.get("tags_queued"):
                return info
        return None

    def _next_tag_slice(self):
        self.Dispatcher.BeginInvoke(DispatcherPriority.ApplicationIdle, Action(self._pump_tags))

    def _pump_tags(self):
        queue = self._tag_queue
        if not self._tags_wanted():                         # вимкнули / пішла перевірка чи оновлення - стоп
            self._tag_pumping = False
            return
        if self._glass_timer is not None:                   # план саме рухають - продовжимо після зупинки
            self._later(GLASS_PAUSE_MS, self._next_tag_slice)
            return
        cell = getattr(self, "_tag_cell", None)
        if queue and cell is not None and not cell["shown"] and self._next_tag_cell() is not None:
            cell["tags_queued"] = False                     # клітинку відсунули з вікна - спершу ті, що у вікні
            del queue[:]
        started = time.time()
        while time.time() - started < TAG_SLICE_MS / 1000.0:
            if not queue:
                cell = self._next_tag_cell()
                if cell is None:
                    break
                cell["tags_queued"] = True
                self._tag_cell = cell
                queue.extend(r for r in cell["recs"] if r.get("pending"))
                continue
            self._make_tag(queue.pop())
        if queue or self._next_tag_cell() is not None:
            self._next_tag_slice()
        else:
            self._tag_pumping = False
            self._glass_dirty()

    def _make_tag(self, rec):
        if not rec.get("pending"):
            return
        rec["pending"] = False
        style = rec["style"]
        if style[4] is None:
            return
        data = self._add_tag(rec["cell"], rec["outline"], rec["min_x"], rec["max_y"], style[4], style[2])
        rec["label"] = data
        path = rec["path"]                                  # ізоляція / готовність: як у самої кімнати
        data["point"].Opacity = path.Opacity
        data["point"].IsHitTestVisible = path.IsHitTestVisible

    def _cull_cells(self, force=False):
        cells = self._iso_cells
        viewport = self.PlanViewport
        w, h = viewport.ActualWidth, viewport.ActualHeight
        if not cells or w <= 0 or h <= 0:
            return
        s = self._scale.ScaleX
        tx, ty = self._translate.X, self._translate.Y
        mx, my = w * CULL_MARGIN, h * CULL_MARGIN
        left, top = (-mx - tx) / s, (-my - ty) / s
        right, bottom = (w + mx - tx) / s, (h + my - ty) / s
        for info in cells:
            box = info.get("box")
            if box is None:
                continue
            x, y, cw, ch = box
            inside = x < right and x + cw > left and y < bottom and y + ch > top
            if inside != info["shown"] or force:
                info["shown"] = inside
                info["cell"].Visibility = Visibility.Visible if inside else Visibility.Collapsed

    def _apply_lod(self, force=False):
        px_per_m = PX_PER_M * self._scale.ScaleX
        hidden = self._lod_hidden
        if hidden and px_per_m > TAG_LOD_PX_PER_M * 1.15:
            hidden = False
        elif not hidden and px_per_m < TAG_LOD_PX_PER_M:
            hidden = True
        if hidden == self._lod_hidden and not force:
            return
        self._lod_hidden = hidden
        visibility = self._vis("filled") if self._tags_shown() else Visibility.Collapsed
        for point in self._tag_points:
            point.Visibility = visibility

    def _update_grid(self):
        base = GRID_STEP_M * PX_PER_M * self._scale.ScaleX
        tile = base * GRID_MULTIPLIERS[-1]
        for multiplier in GRID_MULTIPLIERS:
            if base * multiplier >= GRID_MIN_PX:
                tile = base * multiplier
                break
        if self._grid_tile is None or abs(tile - self._grid_tile) > 0.01:
            geometry = WpfGeometry.Parse(
                u"M0.5,0 L0.5,{0:.2f} M0,0.5 L{0:.2f},0.5".format(tile))
            brush = DrawingBrush(GeometryDrawing(None, self._grid_pen, geometry))
            brush.TileMode = TileMode.Tile
            brush.Stretch = Stretch.None
            brush.ViewboxUnits = BrushMappingMode.Absolute
            brush.ViewportUnits = BrushMappingMode.Absolute
            brush.Viewbox = Rect(0, 0, tile, tile)
            self.PlanGrid.Fill = brush
            self._grid_brush = brush
            self._grid_tile = tile
        self._grid_brush.Viewport = Rect(self._translate.X, self._translate.Y, tile, tile)
        if self.EmptyState.Visibility == Visibility.Visible:
            self._update_empty_frame()                      # лінії й хрестики - однакові при будь-якому масштабі

    # ── точкові зміни після оновлення ──────────────────────────
    def _apply_changes(self):
        for _ in self._apply_changes_steps():
            pass

    def _apply_changes_steps(self):
        for rec in list(self._shape_recs):
            yield
            if rec["tag"][1] != 0:                        # лінки не перечитувались
                continue
            style = self._shape_style(rec["row"], rec["tag"])
            if style is None:
                continue
            old = rec["style"]
            if (style[0] is old[0] and style[2] is old[2]
                    and style[3] == old[3] and style[4] == old[4]):
                continue                                  # нічого не змінилось — не чіпаємо
            self._restyle(rec, style)

    def _restyle(self, rec, style):
        self._glass_dirty(REFRESH_ANIM_MS + GLASS_SNAP_MS)   # знімок - коли дограє анімація кольору
        fill, fill_sel, line, layer, text = style
        old_layer = rec["style"][3]
        path, tag = rec["path"], rec["tag"]
        pick = lambda: fill_sel if tag in self._selected else fill
        self._animate_brush(path, WpfPath.FillProperty, pick(), pick)
        self._animate_brush(path, WpfPath.StrokeProperty, line)
        drawn = self._paths_by_tag.get(tag, [])          # для вибору — нові пензлі
        for i, item in enumerate(drawn):
            if item[0] is path:
                drawn[i] = (path, fill, fill_sel)
        if layer != old_layer:                            # заповнені ⇄ незаповнені
            self._layers[old_layer] = [p for p in self._layers[old_layer] if p is not path]
            self._layers[layer].append(path)
            path.Visibility = self._vis(layer)
        data = rec["label"]
        if text is None:
            if data is not None:                          # значення стерли - мітка зникає
                self._remove_tag(data)
                rec["label"] = None
        elif data is None:                                # кімната була порожня - мітки ще немає
            if not rec.get("pending"):                    # мітку створить фонова черга, не зараз
                rec["pending"] = True
                self._tag_queue.append(rec)
                if not self._tag_pumping and self._tags_wanted():
                    self._tag_pumping = True
                    self._next_tag_slice()
        else:
            self._retext_tag(data, text, line)
        rec["style"] = style

    def _remove_tag(self, data):
        point = data["point"]
        data["cell"].Children.Remove(point)
        self._tag_items = [d for d in self._tag_items if d is not data]
        self._tag_points = [p for p in self._tag_points if p is not point]
        self._layers["filled"] = [p for p in self._layers["filled"] if p is not point]

    def _retext_tag(self, data, text, line):
        data["text"] = text
        data["brush"] = line
        self._animate_brush(data["pill"], Border.BackgroundProperty, line)
        if data["block"] is not None:                    # плашку з текстом зберемо заново при наведенні
            data["pill"].Child = None
            data["block"] = None
            data["width"] = None
        label = data["label"]                            # текст у режимі «Деталі»
        if label is not None:
            label.Text = text
            self._animate_brush(label, TextBlock.ForegroundProperty, line)

    # ── кольори унікальних значень ─────────────────────────────
    def _row_values(self, row):
        kind, key = row
        if kind == "param":
            values = set()
            for info in self._room_lookup.values():
                state, value = info["params"].get(key, (MISSING, u""))
                if value and state in (FILLED, WRONG_GUID):
                    values.add(value)
        else:
            values = set(area_value_key(info) for info in self._area_lookup.values()
                         if info["scheme"] == key)
        return sorted(values, key=natural_key)

    def _color_brushes(self, index):
        if index not in self._color_cache:
            self._color_cache[index] = tinted_brushes(unique_color(index),
                                                      VALUE_FILL_ALPHA, VALUE_SELECT_ALPHA)
        return self._color_cache[index]

    def _coef_colors(self, info):
        status = info["coef_check"]["status"]
        if status == CHECK_WRONG:
            return self._check_brushes["bad"]
        if status == CHECK_OK:
            return self._check_brushes["ok"]
        return None

    def _value_colors(self, row, value):
        palette = self._palette.get(row)
        if palette is None:
            palette = {}
            for v in self._row_values(row):
                palette[v] = self._next_color
                self._next_color += 1
            self._palette[row] = palette
        index = palette.get(value)
        if index is None and value:
            index = palette[value] = self._next_color
            self._next_color += 1
        return self._color_brushes(index) if index is not None else None

    # ── фігури ─────────────────────────────────────────────────
    def _vis(self, layer):
        return Visibility.Visible if self._show[layer] else Visibility.Collapsed

    def _add_walls(self, parent, geometry):
        walls = WpfPath()
        walls.Data = geometry
        walls.Fill = self._brush["wall"]
        walls.IsHitTestVisible = False
        walls.Visibility = self._vis("walls")
        self._layers["walls"].append(walls)
        parent.Children.Add(walls)

    def _add_shape(self, parent, geometry, fill, fill_sel, line, tag, layer):
        path = WpfPath()
        inner = self._inner_shape(geometry)
        if inner is not None:                               # рамка по зсунутому контуру - без маски
            path.Data = inner
            path.StrokeThickness = ROOM_STROKE_PX
            path.StrokeLineJoin = PenLineJoin.Miter
        else:                                               # кімната замала - як раніше, з обрізкою
            path.Data = geometry
            path.StrokeThickness = ROOM_STROKE_PX * 2.0
            path.Clip = geometry
        path.Fill = fill_sel if tag in self._selected else fill
        path.Stroke = line
        path.Tag = tag
        path.Visibility = self._vis(layer)
        self._layers[layer].append(path)
        self._paths_by_tag.setdefault(tag, []).append((path, fill, fill_sel))
        parent.Children.Add(path)
        return path

    def _inner_shape(self, geometry):
        cache = self._inset_cache
        if geometry in cache:
            return cache[geometry]
        try:
            inner = inset_geometry(geometry, ROOM_STROKE_PX / 2.0)
        except Exception:
            inner = None
        cache[geometry] = inner
        return inner

    # ── мітки: точка → плашка ──────────────────────────────────
    def _add_tag(self, cell, outline, min_x, max_y, text, text_brush):
        if "anchor" not in outline:
            outline["anchor"] = label_point(outline["loops"])
        ax, ay = outline["anchor"]
        point = Canvas()
        point.RenderTransform = self._tag_scale
        Canvas.SetLeft(point, (ax - min_x) * PX_PER_M)
        Canvas.SetTop(point, (max_y - ay) * PX_PER_M)

        pill = Border()
        pill.Width = pill.Height = TAG_DOT_PX
        pill.CornerRadius = CornerRadius(TAG_PILL_H / 2.0)
        pill.Background = text_brush
        pill.ClipToBounds = True
        pill.HorizontalAlignment = HorizontalAlignment.Center
        pill.VerticalAlignment = VerticalAlignment.Center

        hit = WpfGrid()
        hit.Background = self._brush["transparent"]
        hit.Children.Add(pill)
        hit.Tag = {"text": text, "brush": text_brush, "pill": pill, "block": None,
                   "point": point, "cell": cell, "width": None, "open": False}
        self._place_hit(hit, TAG_HIT_PX, TAG_HIT_PX)
        hit.MouseEnter += self._tag_enter
        hit.MouseLeave += self._tag_leave

        point.Children.Add(hit)
        cell.Children.Add(point)
        point.Visibility = self._vis("filled") if self._tags_shown() else Visibility.Collapsed
        self._tag_points.append(point)
        self._layers["filled"].append(point)
        data = hit.Tag                                      # місце під текст рахується лише для «Деталей»
        data.update({"hit": hit, "anchor": (ax, ay), "box": outline.get("label_box"), "outline": outline,
                     "label": None})
        self._tag_items.append(data)
        if self._details_on:
            self._apply_detail(data, self._scale.ScaleX)
        return data

    def _refresh_tag_labels(self, sender=None, args=None):
        self._details_timer.Stop()
        scale = self._scale.ScaleX
        for data in self._tag_items:
            self._apply_detail(data, scale)

    def _apply_detail(self, data, scale):
        data["hit"].Visibility = Visibility.Collapsed       # точок немає - лише текст
        if not self._details_on:
            if data["label"] is not None:
                data["label"].Visibility = Visibility.Collapsed
            return
        if data["box"] is None:                             # місце під текст - лише коли «Деталі» увімкнено
            outline = data["outline"]
            if "label_box" not in outline:
                ax, ay = data["anchor"]
                outline["label_box"] = label_room(outline["loops"], ax, ay)
            data["box"] = outline["label_box"]
        box_w, box_h = data["box"]
        k = PX_PER_M * scale  # метри → пікселі екрана
        pad = DETAIL_TAG_LINE_PX / 2.0
        text_w = box_w * k - 2 * pad
        lines = int((box_h * k - 2 * pad) // DETAIL_TAG_LINE_PX)
        show = self._details_on and lines >= 1 and text_w >= DETAIL_TAG_MIN_W_PX
        label = data["label"]
        if not show:
            if label is not None:
                label.Visibility = Visibility.Collapsed
            return
        if label is None:
            label = TextBlock()
            label.Text = data["text"]
            label.FontFamily = self.FontFamily
            label.FontSize = DETAIL_TAG_FONT_PX
            label.LineHeight = DETAIL_TAG_LINE_PX
            label.LineStackingStrategy = LineStackingStrategy.BlockLineHeight
            label.Foreground = data["brush"]
            label.TextAlignment = TextAlignment.Center
            label.TextWrapping = TextWrapping.Wrap
            label.TextTrimming = TextTrimming.CharacterEllipsis
            label.IsHitTestVisible = False
            data["point"].Children.Add(label)
            data["label"] = label
        max_h = lines * DETAIL_TAG_LINE_PX
        label.Width = text_w
        label.MaxHeight = max_h
        label.Measure(Size(text_w, max_h))
        height = min(label.DesiredSize.Height, max_h)
        Canvas.SetLeft(label, -text_w / 2.0)
        Canvas.SetTop(label, -height / 2.0)
        label.Visibility = Visibility.Visible
        data["hit"].Visibility = Visibility.Collapsed

    def _place_hit(self, hit, width, height):
        hit.Width = width
        hit.Height = height
        Canvas.SetLeft(hit, -width / 2.0)
        Canvas.SetTop(hit, -height / 2.0)

    def _tag_enter(self, sender, args):
        data = sender.Tag
        if data["block"] is None:
            block = TextBlock()
            block.Text = data["text"]
            block.FontFamily = self.FontFamily
            block.FontSize = TAG_FONT_PX
            block.LineHeight = TAG_TEXT_H
            block.LineStackingStrategy = LineStackingStrategy.BlockLineHeight
            block.Height = TAG_TEXT_H
            block.Foreground = self._brush["tag"]
            block.HorizontalAlignment = HorizontalAlignment.Center
            block.VerticalAlignment = VerticalAlignment.Center
            block.IsHitTestVisible = False
            block.Opacity = 0.0
            block.Measure(Size(Double.PositiveInfinity, Double.PositiveInfinity))
            block.Width = Math.Ceiling(block.DesiredSize.Width) + 1.0
            data["pill"].Child = block
            data["block"] = block
            data["width"] = block.Width + 2.0 * TAG_PAD_PX
        data["open"] = True
        self._place_hit(sender, max(data["width"], TAG_HIT_PX), TAG_PILL_H)
        WpfPanel.SetZIndex(data["cell"], 1)
        WpfPanel.SetZIndex(data["point"], 1)
        self._animate(data["pill"], data["block"], data["width"], TAG_PILL_H, 1.0)

    def _tag_leave(self, sender, args):
        data = sender.Tag
        data["open"] = False

        def collapsed(s, e):
            if not data["open"]:
                self._place_hit(sender, TAG_HIT_PX, TAG_HIT_PX)
                WpfPanel.SetZIndex(data["cell"], 0)
                WpfPanel.SetZIndex(data["point"], 0)

        self._animate(data["pill"], data["block"], TAG_DOT_PX, TAG_DOT_PX, 0.0, collapsed)

    def _shape_style(self, row, tag):
        kind, key = row
        if kind == "param":
            info = self._room_lookup.get(tag)
            state, value = (info["params"].get(key, (MISSING, u"")) if info is not None
                            else (MISSING, u""))
            if state == WRONG_GUID and value:
                state = FILLED
            cacheable = key != COEF_AREA_PARAM              # колір залежить лише від значення
            if cacheable:
                cached = self._style_cache.get((key, state, value))
                if cached is not None:
                    return cached
            colors = None
            if state == FILLED:
                colors = self._coef_colors(info) if key == COEF_AREA_PARAM else self._value_colors(row, value)
            layer = "filled" if state == FILLED else "empty"
            if colors is None:
                style = (self._brush["room_empty"], self._brush["room_empty_sel"],
                         self._brush["room_stroke"], layer, None)
            else:
                style = tuple(colors) + (layer, value)
            if cacheable:
                self._style_cache[(key, state, value)] = style
            return style
        info = self._area_lookup.get(tag)
        if info is None or info["scheme"] != key:
            return None
        colors = self._value_colors(row, area_value_key(info))
        if colors is None:
            colors = (self._brush["area"], self._brush["area_sel"], self._brush["area_stroke"])
        text = u"{} · {:.2f} м²".format(area_key(info), info["area_m2"])
        return tuple(colors) + ("filled", text)

    def _draw_cell(self, cell, index, column, row):
        plan = column["plan"]
        min_x, min_y, max_x, max_y = column["bbox"]
        if row[0] == "param":
            items = [(("room", index, rid), room, column["room_shapes"][rid])
                     for rid, room in plan["rooms"].items()]
        else:
            items = [(("area", index, aid), area, column["area_shapes"][aid])
                     for aid, area in plan["areas"].items()]
        prof = self._prof
        recs = []
        for tag, outline, geometry in items:
            t0 = time.time()
            style = self._shape_style(row, tag)
            if prof is not None:
                prof.add(u"стилі", t0)
            if style is None:
                continue
            fill, fill_sel, line, layer, text = style
            t0 = time.time()
            path = self._add_shape(cell, geometry, fill, fill_sel, line, tag, layer)
            if prof is not None:
                prof.add(u"фігури кімнат", t0)
            rec = {"tag": tag, "row": row, "cell": cell, "outline": outline,
                   "min_x": min_x, "max_y": max_y, "path": path, "style": style, "label": None}
            recs.append(rec)
            self._shape_recs.append(rec)
            yield                                           # кожна фігура - окремий крок для Dispatcher
        if row[0] != "param" and not recs:
            return
        if column["walls"] is not None:
            t0 = time.time()
            self._add_walls(cell, column["walls"])
            if prof is not None:
                prof.add(u"стіни", t0)
        for rec in recs:
            rec["pending"] = True

    # чіпи-фільтри: фіолетовий = показано
    def _toggle_layer(self, chip, layer):
        self._show[layer] = not self._show[layer]
        chip.Tag = u"on" if self._show[layer] else None
        visibility = self._vis(layer)
        for element in self._layers[layer]:
            element.Visibility = visibility
        if layer == "filled":                               # точки міток - за своїми правилами
            self._apply_lod(force=True)
        self._restart_menu_timer()

    def _draw_detail_shape(self, items):
        canvas = self.DetailShape
        canvas.Children.Clear()
        outlines = []
        for tag, info in items:
            geometry = self.model["entries"][tag[1]]["geometry"]
            outlines.append(geometry["rooms" if tag[0] == "room" else "areas"].get(tag[2]))
        same = (all(o is not None for o in outlines) and
                len(set(outline_signature(o["loops"]) for o in outlines)) == 1)
        canvas.Visibility = Visibility.Visible if same else Visibility.Collapsed
        self.DetailMultiIcon.Visibility = Visibility.Collapsed if same else Visibility.Visible
        if not same:
            return
        outline = outlines[0]
        size = self.DetailTop.Height - 2 * DETAIL_SHAPE_PAD_PX
        if not size > 0:
            return
        min_x, min_y, max_x, max_y = loops_bbox(outline["loops"])
        width, height = max(max_x - min_x, 1e-6), max(max_y - min_y, 1e-6)
        scale = min(size / width, size / height)
        path = WpfPath()
        path.Data = WpfGeometry.Parse(u"F0 " + svg_path(outline["loops"], scale, min_x, max_y))
        path.Fill = self._brush["detail_shape"]
        path.Stroke = self._brush["detail_shape_line"]
        path.StrokeThickness = 1.0
        Canvas.SetLeft(path, (size - width * scale) / 2.0)
        Canvas.SetTop(path, (size - height * scale) / 2.0)
        path.Opacity = 0.0
        canvas.Children.Add(path)
        self._tween(path, UIElement.OpacityProperty, 1.0, DETAIL_ANIM_MS)

    # ── підказки: шар усередині вікна, стрілка - на середину краю кнопки ──
    def _style_tooltips(self):
        self._tips = {}
        for el in (self.WriteButton, self.RefreshButton, self.OrientButton, self.FitButton,
                   self.TepCheckButton, self.PdfButton,
                   self.WallsChip, self.EmptyChip, self.FilledChip, self.DetailsButton,
                   self.CheckAllButton, self.CheckHostButton,
                   self.DetailDot, self.HelpButton, self.TourButton):
            content = el.ToolTip
            if content is None:
                continue
            side = TIP_SIDES.get(ToolTipService.GetPlacement(el), "bottom")
            el.ToolTip = None
            self._tips[el] = (content, side)
        self._tip_target = None
        self._tip_suppressed = None
        self._tip_timer = DispatcherTimer()
        self._tip_timer.Interval = TimeSpan.FromMilliseconds(TIP_DELAY_MS)
        self._tip_timer.Tick += self._tip_show
        self.PreviewMouseMove += self._tip_track
        self.PreviewMouseDown += self._tip_press
        self.MouseLeave += self._tip_away

    def _shape_card(self, parts):
        card, frame = parts["card"], parts["frame"]
        w, h = card.ActualWidth, card.ActualHeight
        if w <= 0 or h <= 0:
            return
        t = parts["t"]
        m = EXPORT_DOT_INSET + EXPORT_DOT_D / 2.0
        cx, cy = w - m, m                                   # центр кружечка в координатах картки
        R = EXPORT_DOT_D / 2.0 + EXPORT_NOTCH_GAP
        s = EXPORT_NOTCH_SHOULDER
        parts["shape"].Data = notched_geometry(0.5, 0.5, w - 1.0, h - 1.0, EXPORT_CARD_RADIUS,
                                               cx, cy, R, s, t)
        fw, fh = frame.ActualWidth, frame.ActualHeight
        if fw > 0 and fh > 0:
            off = frame.TranslatePoint(Point(0, 0), card)
            frame.Clip = notched_geometry(0.0, 0.0, fw, fh, 4.0, cx - off.X, cy - off.Y,
                                          R + EXPORT_CARD_PAD, s, t)

    def _render_card(self, index, animate=False):
        size = self._preview_size()
        key = (index, round(size[0], 1), round(size[1], 1))
        if key not in self._exp_bitmaps:
            self._exp_bitmaps[key] = self._preview_bitmap(self._exp_layouts[index], size)
        image = self._exp_cards[index]["image"]
        image.Source = self._exp_bitmaps[key]
        height = EXPORT_PREVIEW_W * size[1] / size[0]
        if animate and image.ActualHeight > 0:
            self._anim(image, FrameworkElement.HeightProperty, height, EXPORT_CARD_GROW_MS)
        else:
            image.BeginAnimation(FrameworkElement.HeightProperty, None)
            image.Height = height

    def _style_card(self, index, animate=True):
        parts = self._exp_cards[index]
        on = index in self._exp_selected
        line = self._brush["accent"] if on else self._brush["border"]
        scale = parts["mark"].RenderTransform
        check = parts["check"]
        size = 1.0 if on else EXPORT_DOT_FROM
        ink = 0.0 if on else parts["dash"]                  # 0 - галочка намальована повністю
        if not animate:
            parts["shape"].Stroke = line
            scale.ScaleX = scale.ScaleY = size
            check.StrokeDashOffset = ink
            parts["t"] = 1.0 if on else 0.0
            self._shape_card(parts)
            return
        parts["seq"] += 1
        seq = parts["seq"]
        back = not on                                       # зворотна анімація - з прискоренням

        def shape():                                        # виріз + кружечок з точки / у точку + рамка
            self._animate_brush(parts["shape"], WpfPath.StrokeProperty, line)
            self._morph_card(parts, 1.0 if on else 0.0, ease_in=back)
            self._anim(scale, ScaleTransform.ScaleXProperty, size, EXPORT_DOT_MS, back)
            self._anim(scale, ScaleTransform.ScaleYProperty, size, EXPORT_DOT_MS, back)

        def draw():                                         # галочка домальовується / стирається
            self._anim(check, WpfPath.StrokeDashOffsetProperty, ink, EXPORT_CHECK_MS, back)

        def after(ms, action):                              # якщо тим часом клікнули ще раз - не виконувати
            self._later(ms, lambda: action() if parts["seq"] == seq else None)

        if on:                                              # виріз і кружечок → потім галочка
            shape()
            after(EXPORT_DOT_MS, draw)
        else:                                               # навпаки: галочка → потім кружечок і виріз
            draw()
            after(EXPORT_CHECK_MS, shape)

    # ── Навігація: зум, рух, вибір ──────────────────────────────

    # ── продуктивність: малюємо лише видиме; здалеку - без дрібних міток ──
    def _view_changed(self, force=False):
        self._cull_cells(force)
        self._apply_lod(force)
        self._queue_visible_tags()

    # ── зум і «Вмістити» ────────────────────────────────────────
    def _set_zoom(self, scale):
        self._scale.ScaleX = self._scale.ScaleY = scale
        self._tag_scale.ScaleX = self._tag_scale.ScaleY = 1.0 / scale
        if self._details_on:
            self._details_timer.Stop()
            self._details_timer.Start()

    def _fit_area(self):
        viewport = self.PlanViewport
        left = self.LeftPanel.TranslatePoint(Point(self.LeftPanel.ActualWidth, 0), viewport).X
        top = self.ToolsPanel.TranslatePoint(Point(0, self.ToolsPanel.ActualHeight), viewport).Y
        bottom = self.InfoPanel.TranslatePoint(Point(0, 0), viewport).Y
        left += FIT_MARGIN_PX
        top += FIT_MARGIN_PX
        bottom -= FIT_MARGIN_PX
        right = viewport.ActualWidth - FIT_MARGIN_PX
        return left, top, right - left, bottom - top

    def fit_plans(self):
        content_w = self.PlanCanvas.Width
        content_h = self.PlanCanvas.Height
        left, top, area_w, area_h = self._fit_area()
        if not (content_w > 0 and content_h > 0):
            if self.EmptyState.Visibility == Visibility.Visible:    # нічого не розкладено - назад до «Почніть перевірку»
                self._set_zoom(1.0)
                self._translate.X = self._translate.Y = 0.0
                self._place_empty()
                self._update_grid()
                self._view_changed()
            return
        if not (area_w > 0 and area_h > 0):
            return
        scale = min(area_w / content_w, area_h / content_h)
        self._set_zoom(scale)
        self._translate.X = left + (area_w - content_w * scale) / 2.0
        self._translate.Y = top + (area_h - content_h * scale) / 2.0
        self._update_grid()
        self._view_changed()

    def FitButton_Click(self, sender, args):
        self._tour_event(u"fit")
        self.fit_plans()
        self._restart_menu_timer()

    def Plan_MouseWheel(self, sender, args):
        old = self._scale.ScaleX
        new = old * (ZOOM_STEP if args.Delta > 0 else 1.0 / ZOOM_STEP)
        new = max(ZOOM_MIN, min(ZOOM_MAX, new))
        factor = new / old
        point = args.GetPosition(self.PlanViewport)
        self._translate.X = point.X - (point.X - self._translate.X) * factor
        self._translate.Y = point.Y - (point.Y - self._translate.Y) * factor
        self._set_zoom(new)
        self._update_grid()
        self._view_changed()
        args.Handled = True
        self._glass_pause()
        self._tour_event(u"zoom")

    def OrientButton_Click(self, sender, args):
        self._tour_event(u"orient")
        self._levels_vertical = not self._levels_vertical
        self._layout_run_mode = "grow"
        self._fit_on_layout = True  # вмістити одразу - плашка росте вже до нового кадру
        self._rebuild_plans()
        self._restart_menu_timer()

    # ── вибір ───────────────────────────────────────────────────
    def _set_selection(self, tags):
        self._glass_dirty()
        t0 = time.time()
        old = set(self._selected)
        new = set(tags)
        for tag in old - new:                               # перефарбовуємо лише ті, чий стан змінився
            for path, fill, fill_sel in self._paths_by_tag.get(tag, []):
                path.Fill = fill
        for tag in new - old:
            for path, fill, fill_sel in self._paths_by_tag.get(tag, []):
                path.Fill = fill_sel
        self._selected = list(tags)
        t1 = time.time()
        self._refresh_info()
        if PROFILE_UI:
            print(u"Вибір: фарбування {:.0f} мс, картка й панель {:.0f} мс, змінено {} кімнат".format(
                (t1 - t0) * 1000.0, (time.time() - t1) * 1000.0, len(old ^ new)))

    # ── миша: зсув колесом, вибір лівою кнопкою ────────────────
    def _modifier_mode(self):
        mods = Keyboard.Modifiers
        if (mods & ModifierKeys.Shift) == ModifierKeys.Shift:
            return "remove"
        if (mods & ModifierKeys.Control) == ModifierKeys.Control:
            return "add"
        return "replace"

    def Plan_MouseDown(self, sender, args):
        if self._help_open:
            self._toggle_help(False)
        if args.ChangedButton == MouseButton.Middle:
            self._mouse_mode = "pan"
            self._drag_origin = (self._translate.X, self._translate.Y)
            self.PlanViewport.Cursor = Cursors.SizeAll
        elif args.ChangedButton == MouseButton.Left:
            self._mouse_mode = "box"
            self._pressed_source = args.OriginalSource
        else:
            return
        self._drag_start = args.GetPosition(self.PlanViewport)
        self._dragged = False
        self.PlanViewport.CaptureMouse()
        args.Handled = True

    def Plan_MouseMove(self, sender, args):
        if self._mouse_mode is None:
            # над яким параметром курсор - підсвітити в табличці; лише коли змінилась фігура чи картка
            key = (args.OriginalSource, self._detail_is_open, id(self._detail_names))
            if key != self._hover_key:
                self._hover_key = key
                self._plan_hover(args.OriginalSource)
            return
        point = args.GetPosition(self.PlanViewport)
        dx = point.X - self._drag_start.X
        dy = point.Y - self._drag_start.Y
        if not self._dragged and abs(dx) + abs(dy) > DRAG_THRESHOLD_PX:
            self._dragged = True
        if not self._dragged:
            return
        if self._mouse_mode == "pan":
            self._translate.X = self._drag_origin[0] + dx
            self._translate.Y = self._drag_origin[1] + dy
            self._update_grid()
            self._view_changed()
            self._glass_pause()
        else:
            box = Rect(self._drag_start, point)
            Canvas.SetLeft(self.SelectionBox, box.X)
            Canvas.SetTop(self.SelectionBox, box.Y)
            self.SelectionBox.Width = box.Width
            self.SelectionBox.Height = box.Height
            self.SelectionBox.Visibility = Visibility.Visible

    def Plan_MouseUp(self, sender, args):
        mode = self._mouse_mode
        if mode is None:
            return
        if (mode == "pan") != (args.ChangedButton == MouseButton.Middle):
            return                                   # відпустили не ту кнопку, якою почали
        self._mouse_mode = None
        self.PlanViewport.ReleaseMouseCapture()
        self.PlanViewport.Cursor = None
        if mode == "pan" and self._dragged:
            self._tour_event(u"pan")
        if mode == "box":
            if self._dragged:
                self.SelectionBox.Visibility = Visibility.Collapsed
                self._select_box(Rect(self._drag_start, args.GetPosition(self.PlanViewport)),
                                 self._modifier_mode())
            else:
                self._select(self._pressed_source, self._modifier_mode())
        self._drag_start = None

    def _select(self, source, mode="replace"):
        tag = getattr(source, "Tag", None)
        if isinstance(source, WpfPath) and isinstance(tag, tuple):
            tags = self._combine([tag], mode)
        elif tag is not None:
            return                               # клік по точці-мітці - вибір не чіпаємо
        elif mode == "replace" and self._selected:
            tags = []                            # клік по порожньому місцю - зняти вибір
        else:
            return
        self._set_selection(tags)
        if isinstance(source, WpfPath) and isinstance(tag, tuple):
            self._tour_event(u"ctrl" if mode == "add" else u"pick")

    def _select_box(self, box, mode):
        t0 = time.time()
        try:
            area = self.PlanCanvas.TransformToVisual(self.PlanViewport).Inverse.TransformBounds(box)
        except Exception:
            return
        hits, seen = [], set()
        for rec in self._shape_recs:
            tag = rec["tag"]
            if tag in seen:
                continue
            bounds = rec.get("bounds")
            if bounds is None:                              # межі фігури на полотні плану
                b = rec["path"].Data.Bounds
                cell = rec["cell"]
                bounds = Rect(Canvas.GetLeft(cell) + b.X, Canvas.GetTop(cell) + b.Y, b.Width, b.Height)
                rec["bounds"] = bounds
            if not area.Contains(bounds):
                continue
            path = rec["path"]
            if not path.IsVisible or not path.IsHitTestVisible:   # схована шаром, ізоляцією або за вікном
                continue
            seen.add(tag)
            hits.append(tag)
        if PROFILE_UI:
            print(u"Вибір рамкою: {:.0f} мс, фігур {}, влучило {}".format(
                (time.time() - t0) * 1000.0, len(self._shape_recs), len(hits)))
        tags = self._combine(hits, mode)
        if tags != self._selected:
            self._set_selection(tags)
        if hits:
            self._tour_event(u"box")

    # ── нижня панель + детальний блок ──────────────────────────
    def _selected_items(self):
        items = []
        for tag in self._selected:
            lookup = self._room_lookup if tag[0] == "room" else self._area_lookup
            info = lookup.get(tag)
            if info is not None:
                items.append((tag, info))
        return items

    def Plan_MouseLeave(self, sender, args):
        self._plan_hover(None)

    def _plan_row_at(self, source):
        node, steps = source, 0
        while node is not None and steps < 8:
            item = self._cell_rows.get(node)
            if item is not None:
                return item
            try:
                node = VisualTreeHelper.GetParent(node)
            except Exception:                               # не візуальний елемент (напр. текст)
                return None
            steps += 1
        return None

    def _plan_hover(self, source):
        index = None
        if source is not None and self._detail_is_open and self.DetailTable.Visibility == Visibility.Visible:
            item = self._plan_row_at(source)
            names = self._detail_names or []
            if item is not None and item[0] == "param" and item[1] in names:
                index = names.index(item[1])
        if index == self._detail_hl_row:
            return
        if index is None and not self._detail_hl_from_plan:
            return                                          # плашку поставила табличка - не чіпаємо
        self._detail_hl_from_plan = index is not None
        self._detail_glide(index)

    # ── меню правою кнопкою по плану ────────────────────────────
    def Plan_RightUp(self, sender, args):
        if self._mouse_mode is not None:
            return
        self._open_plan_menu()
        args.Handled = True

    def _selection_risks(self):
        tags = [tag for tag, info in self._selected_items() if tag[0] == "room"]
        return selection_risks(self._room_lookup, self._edits, tags)

    # ── Скло панелей ────────────────────────────────────────────

    def _add_glass(self, host, blur, radius):
        if GLASS_LIVE:                                          # живе розмиття полотна під панеллю
            brush = VisualBrush(self.PlanViewport)
            brush.ViewboxUnits = BrushMappingMode.Absolute
            brush.Stretch = Stretch.Fill
            RenderOptions.SetCachingHint(brush, CachingHint.Cache)
            blur.Fill = brush
            try:
                blur.Effect.RenderingBias = RenderingBias.Performance
            except Exception:
                pass
        else:                                                   # шматок готового розмитого знімка
            brush = ImageBrush()
            brush.ViewboxUnits = BrushMappingMode.Absolute
            brush.Stretch = Stretch.Fill
            blur.Effect = None                                  # розмиття вже «запечене» в знімок
            blur.Margin = Thickness(0)                          # запас під живе розмиття не потрібен
            blur.Fill = self.FindResource("TableBackgroundBrush")   # поки знімка ще немає
        self._glass.append((host, blur, brush, radius))
        host.SizeChanged += self._update_glass

    def _glass_pause(self):
        if not self._glass:
            return
        if self._glass_timer is None:
            if not GLASS_LIVE:                              # живе скло (відеокарта) - розмиття не вимикаємо
                still = self.FindResource("TableBackgroundBrush")
                for host, blur, brush, radius in self._glass:
                    blur.Fill = still
            timer = DispatcherTimer()
            timer.Interval = TimeSpan.FromMilliseconds(GLASS_PAUSE_MS)
            timer.Tick += self._glass_resume
            self._glass_timer = timer
        self._glass_timer.Stop()
        self._glass_timer.Start()                           # кожен рух відкладає повернення

    def _glass_resume(self, sender, args):
        self._glass_timer.Stop()
        self._glass_timer = None
        if GLASS_LIVE:
            for host, blur, brush, radius in self._glass:
                blur.Fill = brush
        self._update_glass()                                # для знімка: новий прийде сам, до того темне тло

    def _update_glass(self, sender=None, args=None):
        for host, blur, brush, radius in self._glass:
            if blur.ActualWidth <= 0 or host.ActualWidth <= 0:
                continue
            origin = blur.TranslatePoint(Point(0, 0), self.PlanViewport)
            brush.Viewbox = Rect(origin.X, origin.Y, blur.ActualWidth, blur.ActualHeight)
            host.Clip = RectangleGeometry(Rect(0, 0, host.ActualWidth, host.ActualHeight),
                                          radius, radius)
        self._glass_dirty()

    def _glass_dirty(self, wait=GLASS_SNAP_MS):
        if GLASS_LIVE or not self._glass:
            return
        timer = getattr(self, "_snap_timer", None)
        if timer is None:
            timer = DispatcherTimer()
            timer.Tick += self._snap_tick
            self._snap_timer = timer
        timer.Stop()
        timer.Interval = TimeSpan.FromMilliseconds(wait)
        timer.Start()

    def _snap_tick(self, sender, args):
        self._snap_timer.Stop()
        if self._glass_timer is not None:                   # план ще рухають - знімемо після зупинки
            return
        self._snap_glass()

    def _snap_glass(self):
        view = self.PlanViewport
        w, h = view.ActualWidth, view.ActualHeight
        if w <= 0 or h <= 0:
            return
        s = GLASS_SNAP_SCALE
        pw, ph, dpi = max(1, int(w * s)), max(1, int(h * s)), 96.0 * s   # такий dpi: картинка = w x h у DIP
        shot = RenderTargetBitmap(pw, ph, dpi, dpi, PixelFormats.Pbgra32)
        drawing = DrawingVisual()
        ctx = drawing.RenderOpen()
        ctx.DrawRectangle(VisualBrush(view), None, Rect(0, 0, w, h))
        ctx.Close()
        shot.Render(drawing)

        image = WpfImage()
        image.Source = shot
        image.Stretch = Stretch.Fill
        blur = BlurEffect()
        blur.Radius = GLASS_SNAP_BLUR
        blur.KernelType = KernelType.Gaussian
        image.Effect = blur
        back = WpfGrid()                                    # тло під краями - щоб розмиття не темніло в прозорість
        back.Background = self.FindResource("TableBackgroundBrush")
        back.Children.Add(image)
        back.Measure(Size(w, h))
        back.Arrange(Rect(0, 0, w, h))
        frosted = RenderTargetBitmap(pw, ph, dpi, dpi, PixelFormats.Pbgra32)
        frosted.Render(back)
        frosted.Freeze()
        for host, rect, brush, radius in self._glass:
            brush.ImageSource = frosted
            rect.Fill = brush

    # ── Картка деталей і редагування ────────────────────────────

    # ── режим «Деталі»: текст замість точки, де вміщується ─────
    def DetailsButton_Click(self, sender, args):
        self._tour_event(u"details")
        self._details_on = not self._details_on
        self.DetailsButton.Tag = u"on" if self._details_on else None
        self._refresh_tag_labels()
        self._tags_update()                                 # текст створюється лише коли увімкнено
        self._restart_menu_timer()

    def _tags_wanted(self):
        return self._details_on and not self._tep_check and not self._refreshing

    def _tags_shown(self):
        return self._tags_wanted() and not self._lod_hidden

    def _tags_update(self):
        self._apply_lod(force=True)
        self._queue_visible_tags()

    def _refresh_info(self):
        items = self._selected_items()
        if not self.checked_keys("files"):
            self.InfoText.Text = INFO_NO_FILES
        elif not items:
            self._set_rich(self.InfoText, INFO_HINT)
        else:
            files = []
            levels = []
            for tag, info in items:
                title = self.model["entries"][tag[1]]["title"]
                if title not in files:
                    files.append(title)
                if info["level"] not in levels:
                    levels.append(info["level"])
            self.InfoText.Text = u"{}   ·   {}".format(u", ".join(files), u", ".join(levels))
        if items:
            self._collapse_timer.Stop()
            if self._detail_is_open:
                self._resize_detail(lambda: self._fill_detail(items))
            else:
                self._fill_detail(items)
            self._open_detail()
        else:
            self._collapse_timer.Stop()
            self._collapse_timer.Start()

    def _resize_detail(self, fill):
        panel = self.DetailPanel
        old_h = panel.ActualHeight
        panel.BeginAnimation(FrameworkElement.HeightProperty, None)
        panel.Height = old_h
        fill()
        card = panel.Children[1]
        card.Measure(Size(panel.ActualWidth, Double.PositiveInfinity))
        new_h = min(card.DesiredSize.Height, self.DetailArea.ActualHeight)
        if abs(new_h - old_h) < 1.0:
            panel.Height = Double.NaN
            return
        ease = CubicEase()
        ease.EasingMode = EasingMode.EaseOut
        anim = DoubleAnimation(old_h, new_h, Duration(TimeSpan.FromMilliseconds(DETAIL_RESIZE_MS)))
        anim.EasingFunction = ease

        def done(s, e):
            panel.BeginAnimation(FrameworkElement.HeightProperty, None)
            panel.Height = Double.NaN
            self._update_glass()

        anim.Completed += done
        panel.BeginAnimation(FrameworkElement.HeightProperty, anim)

    def _collapse_tick(self, sender, args):
        self._collapse_timer.Stop()
        if not self._selected:
            self._close_detail()

    def _detail_rows(self, items):
        return detail_rows(items, self._extras["params"])

    def _fill_detail(self, items):
        if items:
            self._tour_event(u"select")
        infos = [info for tag, info in items]
        kinds = set(tag[0] for tag, info in items)
        mixed = len(kinds) > 1
        kind = DETAIL_MIXED if mixed else DETAIL_KIND[kinds.pop()]
        if len(items) > 1:
            kind = u"{} ×{}".format(kind, len(items))
        self._scramble_number.set(common_value(i["number"] or u"-" for i in infos))
        self._scramble_name.set(common_value(i["name"] or u"-" for i in infos))
        self._scramble_area.set(common_value(u"{:.2f} м²".format(i["area_m2"]) for i in infos))
        self.DetailKind.Text = kind
        self._draw_detail_shape(items)
        # кімнати й області разом - рамка таблиці стає коротким повідомленням
        self._show_mixed_story(mixed)
        if not mixed:
            self._set_detail_rows(self._detail_rows(items))

    def _show_mixed_story(self, mixed):
        story = self.DetailMixedText
        table = self.DetailTable
        dock = story.Child
        icon, text = dock.Children[0], dock.Children[1]
        if self._mixed_text is None:
            self._mixed_text = text.Text                    # текст повідомлення - з XAML
        self._mixed_token = None
        if not mixed:
            story.BeginAnimation(FrameworkElement.HeightProperty, None)
            story.Height = Double.NaN
            story.Visibility = Visibility.Collapsed
            table.Visibility = Visibility.Visible
            return
        if story.Visibility == Visibility.Visible:
            return                                          # повідомлення вже на місці
        start_h = table.ActualHeight if table.Visibility == Visibility.Visible else 0.0
        width = table.ActualWidth or story.ActualWidth
        table.Visibility = Visibility.Collapsed
        story.Visibility = Visibility.Visible
        story.BeginAnimation(FrameworkElement.HeightProperty, None)
        story.Height = Double.NaN
        text.Text = self._mixed_text                        # кінцева висота - з усім текстом
        story.Measure(Size(width, Double.PositiveInfinity))
        end_h = story.DesiredSize.Height
        text.Text = u""
        icon.Opacity = 0.0
        fill = SolidColorBrush(WpfColor.FromArgb(0, 255, 255, 255))
        story.Background = fill
        if not (start_h > 0) or not motion_on():
            start_h = end_h
        _anim_to(story, FrameworkElement.HeightProperty, start_h, end_h, 0, MIXED_RESIZE_MS)
        paint = ColorAnimation(ColorConverter.ConvertFromString(MIXED_FILL),
                               Duration(TimeSpan.FromMilliseconds(motion_ms(MIXED_FILL_MS))))
        paint.BeginTime = TimeSpan.FromMilliseconds(motion_ms(MIXED_RESIZE_MS))
        fill.BeginAnimation(SolidColorBrush.ColorProperty, paint)
        token = object()
        self._mixed_token = token

        def write():
            if self._mixed_token is not token:
                return                                      # тим часом вибір змінився
            story.BeginAnimation(FrameworkElement.HeightProperty, None)
            story.Height = Double.NaN                       # далі висота - за текстом
            self._tween(icon, UIElement.OpacityProperty, 1.0, MIXED_FILL_MS)
            TextMorph(text).set(self._mixed_text)           # причина «пишеться»

        self._later(int(motion_ms(MIXED_RESIZE_MS + MIXED_FILL_MS)) + 1, write)

    def _set_detail_rows(self, rows):
        names = [name for name, value in rows]
        grid = self.DetailParams
        if names != self._detail_names:          # інший набір рядків - перебудувати
            grid.Children.Clear()
            grid.RowDefinitions.Clear()
            grid.ColumnDefinitions.Clear()
            grid.ColumnDefinitions.Add(ColumnDefinition(Width=GridLength.Auto))
            grid.ColumnDefinitions.Add(ColumnDefinition(Width=GridLength(1, GridUnitType.Star)))
            self._detail_values = {}
            self._detail_cells = {}
            for icon in self._detail_warn.values():         # старі ⚠ - з реєстру підказок
                self._tips.pop(icon, None)
                self._warn_tips.discard(icon)
            self._detail_warn = {}
            last = len(names) - 1
            pad = Thickness(DETAIL_CELL_PAD_X, DETAIL_CELL_PAD_Y, DETAIL_CELL_PAD_X, DETAIL_CELL_PAD_Y)
            radius = DETAIL_TABLE_RADIUS - 1.0
            for row, name in enumerate(names):
                grid.RowDefinitions.Add(RowDefinition(Height=GridLength.Auto))
                line = 0 if row == last else 1             # лінія між рядками, крім останнього

                # ліва клітинка: назва параметра на приглушеному фоні
                head = Border()
                head.Background = self._brush["detail_head"]
                head.BorderBrush = self._brush["detail_grid"]
                head.BorderThickness = Thickness(0, 0, 1, line)
                head.Padding = pad
                head.CornerRadius = CornerRadius(radius if row == 0 else 0, 0, 0,
                                                 radius if row == last else 0)
                label = TextBlock()
                label.Text = name
                label.FontSize = DETAIL_FONT_PX
                label.FontWeight = FontWeights.Medium
                label.Foreground = self._brush["detail_head_text"]
                label.TextWrapping = TextWrapping.Wrap
                label.MaxWidth = DETAIL_LABEL_MAX_W
                label.VerticalAlignment = VerticalAlignment.Center
                head.Child = label
                WpfGrid.SetRow(head, row)
                grid.Children.Add(head)

                # права клітинка: значення; для станів - точка; якщо можна змінити - стрілки ↕
                cell = Border()
                cell.Background = self._brush["transparent"]
                cell.BorderBrush = self._brush["detail_grid"]
                cell.BorderThickness = Thickness(0, 0, 0, line)
                cell.CornerRadius = CornerRadius(0, radius if row == 0 else 0,
                                                 radius if row == last else 0, 0)
                cell.Padding = pad
                dock = DockPanel()
                chevron = WpfPath()
                chevron.Data = WpfGeometry.Parse(EDIT_CHEVRON)
                chevron.Stroke = self._brush["detail_label"]
                chevron.StrokeThickness = 1.1
                chevron.StrokeStartLineCap = chevron.StrokeEndLineCap = PenLineCap.Round
                chevron.StrokeLineJoin = PenLineJoin.Round
                chevron.Margin = Thickness(6, 0, 0, 0)
                chevron.VerticalAlignment = VerticalAlignment.Center
                chevron.Visibility = Visibility.Collapsed
                DockPanel.SetDock(chevron, Dock.Right)
                dock.Children.Add(chevron)
                warn = self._risk_icon()
                DockPanel.SetDock(warn, Dock.Right)
                dock.Children.Add(warn)
                self._detail_warn[name] = warn
                dot = WpfEllipse()
                dot.Width = dot.Height = DETAIL_DOT_PX
                dot.Margin = Thickness(0, 0, 6, 0)
                dot.VerticalAlignment = VerticalAlignment.Center
                dot.Visibility = Visibility.Collapsed
                DockPanel.SetDock(dot, Dock.Left)
                dock.Children.Add(dot)
                value = TextBlock()
                value.FontSize = DETAIL_FONT_PX
                value.Foreground = self._brush["detail_value"]
                value.TextWrapping = TextWrapping.Wrap
                value.VerticalAlignment = VerticalAlignment.Center
                dock.Children.Add(value)
                cell.Child = dock
                self._hook_edit_cell(cell, chevron)
                WpfGrid.SetRow(cell, row)
                WpfGrid.SetColumn(cell, 1)
                grid.Children.Add(cell)
                self._detail_values[name] = TextMorph(value)
                self._detail_cells[name] = (dot, value, chevron, cell)
            self._detail_names = names
            self._detail_hl_row = None  # табличку перебудовано - плашка ні під чим
            self._detail_glide(None)
        risks, total = self._selection_risks() if self._tep_check else ({}, 0)
        for name, value in rows:
            self._show_risk(name, risks.get(name), total)
            dot, text, chevron, cell = self._detail_cells[name]
            # редагування: лише кімнати активного файлу
            targets = self._edit_targets(name)
            self._detail_hl_row = None
            chevron.Visibility = Visibility.Visible if targets else Visibility.Collapsed
            cell.Cursor = Cursors.Hand if targets else Cursors.Arrow
            cell.Tag = name if targets else None
            was = [self._edits[(t, name)] for t in targets if (t, name) in self._edits]
            tone = DETAIL_TONES.get(value)
            if tone is None:
                dot.Visibility = Visibility.Collapsed
                text.Foreground = self._brush["detail_value"]
            else:
                dot.Fill = self._tone_brush(tone[0])
                dot.Visibility = Visibility.Visible
                text.Foreground = self._tone_brush(tone[1])
            if was:                                         # змінене - текст значення фіолетовий
                text.Foreground = self._brush["accent"]
                shown = set((v or STATE_TEXT.get(s, u"")) for s, v in was)
                cell.ToolTip = EDIT_TIP_WAS.format(shown.pop()) if len(shown) == 1 else EDIT_TIP
            else:
                cell.ToolTip = None
            self._detail_values[name].set(value)        # після кольору - нові букви вже потрібного кольору

    def DetailTable_MouseMove(self, sender, args):
        self._detail_hl_from_plan = False
        grid = self.DetailParams
        rows = grid.RowDefinitions
        y = args.GetPosition(grid).Y
        for i in range(rows.Count):
            top = rows[i].Offset
            if top <= y < top + rows[i].ActualHeight:
                if i != self._detail_hl_row:
                    self._detail_glide(i)
                return

    def DetailTable_MouseLeave(self, sender, args):
        self._detail_glide(None)

    def _detail_glide(self, row):
        plate = self.DetailHoverPlate
        self._detail_hl_row = row
        if row is None:
            _tween_at(plate, UIElement.OpacityProperty, 0.0, MENU_HL_MS)
            return
        grid = self.DetailParams
        rows = grid.RowDefinitions
        if row >= rows.Count:
            return
        origin = grid.TranslatePoint(Point(0.0, 0.0), plate.Parent)
        y = origin.Y + rows[row].Offset + 3.0               # 3 px відступу всередині рядка
        h = max(rows[row].ActualHeight - 6.0, 0.0)
        plate.Width = max(grid.ActualWidth - 6.0, 0.0)
        Canvas.SetLeft(plate, origin.X + 3.0)
        move = plate.RenderTransform
        if plate.Opacity < 0.01:                            # з нічого - з'являється на місці
            move.BeginAnimation(TranslateTransform.YProperty, None)
            move.Y = y
            plate.BeginAnimation(FrameworkElement.HeightProperty, None)
            plate.Height = h
        else:                                               # далі - їде від того місця, де є
            _tween_at(move, TranslateTransform.YProperty, y, MENU_HL_MS)
            _tween_at(plate, FrameworkElement.HeightProperty, h, MENU_HL_MS)
        _tween_at(plate, UIElement.OpacityProperty, 1.0, MENU_HL_MS)

    # ── редагування параметрів кімнат (поки без запису в Revit) ──
    def _edit_targets(self, pname):
        if pname == COEF_AREA_PARAM:                        # колір = перевірка розрахунку
            return []
        items = self._selected_items()
        if not items or any(tag[0] != "room" or tag[1] != 0 for tag, info in items):
            return []                                       # лише кімнати активного файлу
        return [tag for tag, info in items
                if info["params"].get(pname, (MISSING, u""))[0] != MISSING]

    def _edit_values(self, pname):
        return edit_values(self._room_lookup, self._edits, pname)

    def _hook_edit_cell(self, cell, chevron):
        def enter(s, e):
            if s.Tag:
                chevron.Stroke = self._brush["accent"]

        def leave(s, e):
            chevron.Stroke = self._brush["detail_label"]

        cell.MouseEnter += enter
        cell.MouseLeave += leave
        cell.MouseLeftButtonUp += self._open_value_picker

    def _open_value_picker(self, sender, args):
        pname = sender.Tag
        if not pname:
            return
        targets = self._edit_targets(pname)
        if not targets:
            return
        row_key = ("param", pname)
        now = set()
        for t in targets:
            state, value = self._room_lookup[t]["params"][pname]
            now.add(value if value and state in (FILLED, WRONG_GUID) else u"")
        current = now.pop() if len(now) == 1 else None      # None - у кімнатах різні значення
        values = self._edit_values(pname)
        empty_colors = (self._brush["room_empty"], self._brush["room_empty_sel"], self._brush["room_stroke"])

        popup = Popup()
        popup.PlacementTarget = sender
        popup.Placement = PlacementMode.Bottom
        popup.VerticalOffset = 4
        popup.StaysOpen = False
        popup.AllowsTransparency = True
        box = Border()
        box.Background = self._tone_brush(u"#1E1E21")
        box.BorderBrush = self._brush["detail_grid"]
        box.BorderThickness = Thickness(1)
        box.CornerRadius = CornerRadius(8)
        box.Padding = Thickness(6)
        box.Width = max(sender.ActualWidth, EDIT_PICKER_MIN_W)
        box.RenderTransformOrigin = Point(0.5, 0.0)
        box.RenderTransform = ScaleTransform(EXPORT_SELECT_FROM, EXPORT_SELECT_FROM)
        box.Opacity = 0.0
        stack = StackPanel()

        field = WpfGrid()                                   # пошук / нове значення
        search = TextBox()
        search.Style = self.FindResource("SearchBox")
        hint = TextBlock()
        hint.Text = EDIT_PICKER_HINT
        hint.FontSize = 11
        hint.Margin = Thickness(11, 0, 0, 0)
        hint.Foreground = self._brush["detail_label"]
        hint.VerticalAlignment = VerticalAlignment.Center
        hint.IsHitTestVisible = False
        field.Children.Add(search)
        field.Children.Add(hint)
        stack.Children.Add(field)

        scroll = ScrollViewer()
        scroll.MaxHeight = EDIT_PICKER_MAX_H
        scroll.Margin = Thickness(0, 6, 0, 0)
        scroll.VerticalScrollBarVisibility = ScrollBarVisibility.Auto
        items = StackPanel()
        scroll.Content = items
        stack.Children.Add(scroll)
        box.Child = stack
        popup.Child = box
        state = {"first": None}

        def choose(value):
            self._close_value_picker(popup, box)
            if current is not None and value == current:
                return
            self._apply_edit(pname, value)

        def picker(value):
            return lambda: choose(value)

        def rebuild():
            text = (search.Text or u"").strip()
            low = text.lower()
            hint.Visibility = Visibility.Collapsed if search.Text else Visibility.Visible
            items.Children.Clear()
            entries = []
            if text and not any(v.lower() == low for v in values):
                entries.append((text, EDIT_NEW_VALUE.format(text), None, False))
            for v in values:
                if not low or low in v.lower():
                    entries.append((v, v, self._value_colors(row_key, v), v == current))
            empty = STATE_TEXT[EMPTY]
            if not low or low in empty:
                entries.append((u"", empty, empty_colors, current == u""))
            for value, label, colors, ticked in entries:
                items.Children.Add(self._picker_row(label, colors, ticked, picker(value)))
            state["first"] = entries[0][0] if entries else None

        def keys(s, e):
            if e.Key == Key.Enter and state["first"] is not None:
                choose(state["first"])
                e.Handled = True
            elif e.Key == Key.Escape:
                self._close_value_picker(popup, box)
                e.Handled = True

        search.TextChanged += lambda s, e: rebuild()
        search.PreviewKeyDown += keys
        rebuild()
        popup.IsOpen = True
        self._tween(box, UIElement.OpacityProperty, 1.0, EDIT_PICKER_MS)
        self._tween(box.RenderTransform, ScaleTransform.ScaleXProperty, 1.0, EDIT_PICKER_MS)
        self._tween(box.RenderTransform, ScaleTransform.ScaleYProperty, 1.0, EDIT_PICKER_MS)
        self._later(20, lambda: search.Focus())
        args.Handled = True

    def _close_value_picker(self, popup, box):
        if not popup.IsOpen:
            return
        self._tween(box.RenderTransform, ScaleTransform.ScaleXProperty, EXPORT_SELECT_FROM, EXPORT_SELECT_CLOSE_MS)
        self._tween(box.RenderTransform, ScaleTransform.ScaleYProperty, EXPORT_SELECT_FROM, EXPORT_SELECT_CLOSE_MS)
        self._tween(box, UIElement.OpacityProperty, 0.0, EXPORT_SELECT_CLOSE_MS,
                    lambda s, e: setattr(popup, "IsOpen", False))

    def _apply_edit(self, pname, value):
        row = ("param", pname)
        self._tour_event(u"edit")
        changed = apply_edit(self._room_lookup, self._edits, self._edit_targets(pname), pname, value)
        if not changed:
            return
        for rec in self._shape_recs:                        # плавно перефарбувати лише ці кімнати
            if rec["row"] == row and rec["tag"] in changed:
                style = self._shape_style(row, rec["tag"])
                if style is not None:
                    self._restyle(rec, style)
        self._exp_cache = None                              # прев'ю експорту застаріли
        self._exp_version += 1
        self._fill_detail(self._selected_items())
        if self._isolated or self._tep_check:  # ізоляція підлаштовується під нові зміни
            self._set_isolation(True)
        self._update_write_button()

    def _risk_icon(self):
        icon = Viewbox()
        icon.Width = icon.Height = TEP_WARN_ICON_PX
        icon.Margin = Thickness(6, 0, 2, 0)
        icon.VerticalAlignment = VerticalAlignment.Center
        icon.Cursor = Cursors.Help
        icon.Visibility = Visibility.Collapsed
        icon.Opacity = 0.0
        canvas = Canvas()
        canvas.Width = canvas.Height = 24
        canvas.Background = self._brush["transparent"]
        for data in TEP_WARN_ICON:
            path = WpfPath()
            path.Data = WpfGeometry.Parse(data)
            path.Stroke = self._tone_brush(TEP_WARN_TEXT)
            path.StrokeThickness = 2.0
            path.StrokeStartLineCap = path.StrokeEndLineCap = PenLineCap.Round
            path.StrokeLineJoin = PenLineJoin.Round
            canvas.Children.Add(path)
        icon.Child = canvas
        return icon

    def _risk_content(self, bucket, total):
        panel = StackPanel()
        brush = self._tone_brush(TEP_WARN_TEXT)
        for title, texts in risk_lines(bucket, total):
            head = TextBlock()
            head.Text = title
            head.FontWeight = FontWeights.SemiBold
            head.Foreground = brush
            head.Margin = Thickness(0, 6 if panel.Children.Count else 0, 0, 0)
            panel.Children.Add(head)
            for text in texts:
                line = TextBlock()
                line.Text = text
                line.Foreground = brush
                line.TextWrapping = TextWrapping.Wrap
                line.Margin = Thickness(0, 2, 0, 0)
                panel.Children.Add(line)
        return panel

    def _show_risk(self, name, bucket, total):
        icon = self._detail_warn.get(name)
        if icon is None:
            return
        if bucket:
            self._tips[icon] = (self._risk_content(bucket, total), u"top")
            self._warn_tips.add(icon)
            icon.Tag = u"on"
            if icon.Visibility != Visibility.Visible:
                icon.Opacity = 0.0
                icon.Visibility = Visibility.Visible
            self._tween(icon, UIElement.OpacityProperty, 1.0, ISO_ANIM_MS)
            return
        self._tips.pop(icon, None)
        self._warn_tips.discard(icon)
        icon.Tag = None
        if icon.Visibility != Visibility.Visible:
            return

        def hidden(s, e):
            if icon.Tag != u"on":                           # поки гасла, її не показали знову
                icon.Visibility = Visibility.Collapsed

        self._tween(icon, UIElement.OpacityProperty, 0.0, ISO_ANIM_MS, hidden)

    def _info_icon(self):
        box = WpfGrid()
        box.Width = box.Height = 14
        box.Background = self._brush["transparent"]
        box.Cursor = Cursors.Help
        box.VerticalAlignment = VerticalAlignment.Center
        ring = WpfEllipse()
        ring.Stroke = self._tone_brush(u"#8A8A92")
        ring.StrokeThickness = 1.2
        box.Children.Add(ring)
        letter = TextBlock()
        letter.Text = u"i"
        letter.FontSize = 9
        letter.FontWeight = FontWeights.Bold
        letter.Foreground = self._tone_brush(u"#8A8A92")
        letter.HorizontalAlignment = HorizontalAlignment.Center
        letter.VerticalAlignment = VerticalAlignment.Center
        box.Children.Add(letter)
        return box

    def _after_bulk_edit(self, snapshot, isolate, then=None):
        self._update_write_button()
        self._bulk_busy = True
        changed = {}
        for tag, pname, origin, current in snapshot:
            changed.setdefault(pname, set()).add(tag)
        # 1) кольори - з анімацією (ізоляцію поки не чіпаємо: перефарбування видно на тих самих кімнатах)
        for rec in self._shape_recs:
            row = rec["row"]
            if row[0] == "param" and rec["tag"] in changed.get(row[1], ()):
                style = self._shape_style(row, rec["tag"])
                if style is not None:
                    self._restyle(rec, style)
        self._exp_cache = None
        self._exp_version += 1
        if self._selected:
            self._fill_detail(self._selected_items())

        def finish():
            self._bulk_busy = False
            if then is not None:
                then()

        def step_isolation():
            # 2) решта планів плавно повертається (або ховається, якщо ізоляцію відновлюємо)
            if isolate or self._isolated:
                self._set_isolation(isolate)
                self._later(ISO_ANIM_MS + SEQ_GAP_MS, finish)
            else:
                finish()

        self._later(REFRESH_ANIM_MS + SEQ_GAP_MS, step_isolation)

    def _open_detail(self):
        if self._detail_is_open:
            return
        self._detail_is_open = True
        panel = self.DetailPanel
        panel.Visibility = Visibility.Visible
        self._set_detail_origin()
        scale = panel.RenderTransform
        self._tween(scale, ScaleTransform.ScaleXProperty, 1.0, DETAIL_ANIM_MS)
        self._tween(scale, ScaleTransform.ScaleYProperty, 1.0, DETAIL_ANIM_MS,
                    lambda s, e: self._update_glass())
        self._tween(panel, UIElement.OpacityProperty, 1.0, DETAIL_ANIM_MS)
        self._tween(self.DetailDot, UIElement.OpacityProperty, 0.0, DETAIL_ANIM_MS / 2)

    def _close_detail(self):
        if not self._detail_is_open:
            return
        self._detail_is_open = False
        panel = self.DetailPanel
        self._set_detail_origin()

        def closed(s, e):
            if not self._detail_is_open:
                panel.Visibility = Visibility.Collapsed

        scale = panel.RenderTransform
        self._tween(scale, ScaleTransform.ScaleXProperty, 0.0, DETAIL_ANIM_MS)
        self._tween(scale, ScaleTransform.ScaleYProperty, 0.0, DETAIL_ANIM_MS, closed)
        self._tween(panel, UIElement.OpacityProperty, 0.0, DETAIL_ANIM_MS)
        self._tween(self.DetailDot, UIElement.OpacityProperty, 1.0, DETAIL_ANIM_MS)

    def _set_detail_origin(self):
        panel = self.DetailPanel
        self.UpdateLayout()
        if panel.ActualWidth <= 0 or panel.ActualHeight <= 0:
            return
        ref = self.PlanViewport
        dot = self.DetailDot.TranslatePoint(
            Point(self.DetailDot.ActualWidth / 2.0, self.DetailDot.ActualHeight / 2.0), ref)
        # рахуємо через DetailArea: у самої панелі масштаб 0, тому її TranslatePoint бреше
        area = self.DetailArea.TranslatePoint(Point(0, 0), ref)
        panel_top = area.Y + self.DetailArea.ActualHeight - panel.ActualHeight
        panel.RenderTransformOrigin = Point((dot.X - area.X) / panel.ActualWidth,
                                            (dot.Y - panel_top) / panel.ActualHeight)

    # ── розширення картки за лівий край ────────────────────────
    def DetailResize_Down(self, sender, args):
        self._resize_start = (args.GetPosition(self.PlanViewport).X, self._detail_width)
        sender.CaptureMouse()
        args.Handled = True

    def DetailResize_Move(self, sender, args):
        if self._resize_start is None:
            return
        start_x, start_w = self._resize_start
        x = args.GetPosition(self.PlanViewport).X
        left_edge = self.LeftPanel.Margin.Left + self.LeftPanel.ActualWidth
        max_w = self.PlanViewport.ActualWidth - left_edge - FIT_MARGIN_PX - 12
        self._detail_width = max(DETAIL_MIN_W_PX, min(max_w, start_w + (start_x - x)))
        self._layout_overlays()

    def DetailResize_Up(self, sender, args):
        if self._resize_start is None:
            return
        self._resize_start = None
        sender.ReleaseMouseCapture()
        args.Handled = True

    # ── Меню плану, ізоляція, відкат ────────────────────────────

    def _build_iso_depth(self):
        side = self.EmptyState.FindResource("IsoSideBrush")
        stroke = wpf_brush(ISO_EDGE_STROKE)
        sx, sy = ISO_DEPTH
        tan = Math.Tan(Math.PI * ISO_SKEW_Y / 180.0)
        dx = sx / ISO_SCALE_X  # екранний зсув → локальний (до Scale + Skew)
        dy = sy - tan * sx
        for card in (self.IsoBack, self.IsoMid, self.IsoFront):
            for step in range(1, ISO_STEPS + 1):
                t = float(step) / ISO_STEPS
                edge = Border()
                edge.CornerRadius = CornerRadius(ISO_RADIUS)
                edge.Background = side
                if step == ISO_STEPS:  # найдальший шар - з контуром
                    edge.BorderThickness = Thickness(1.0)
                    edge.BorderBrush = stroke
                edge.RenderTransform = TranslateTransform(dx * t, dy * t)
                card.Children.Insert(0, edge)

    # ── меню фільтрів «…» ──────────────────────────────────────
    def MenuButton_Click(self, sender, args):
        if self._menu_open:
            self._close_menu()
        else:
            self._open_menu()

    def _open_menu(self):
        self._menu_open = True
        self._tour_event(u"menu")
        self.MenuButton.Tag = u"on"
        self.MenuChips.Visibility = Visibility.Visible
        self._tween(self._menu_spin, RotateTransform.AngleProperty, 90.0, MENU_ANIM_MS)
        last = len(self._menu_chips) - 1
        for i, chip in enumerate(self._menu_chips):
            done = (lambda s, e: self._update_glass()) if i == last else None
            self._animate_chip(chip, True, i * MENU_STAGGER_MS, done)
        self._restart_menu_timer()

    def _close_menu(self):
        self._menu_open = False
        self._menu_timer.Stop()
        self.MenuButton.Tag = None
        self._tween(self._menu_spin, RotateTransform.AngleProperty, 0.0, MENU_ANIM_MS)

        def closed(s, e):
            if not self._menu_open:          # поки згортали, меню не відкрили знову
                self.MenuChips.Visibility = Visibility.Collapsed

        chips = list(reversed(self._menu_chips))   # ховаються знизу вгору
        for i, chip in enumerate(chips):
            self._animate_chip(chip, False, i * MENU_STAGGER_MS,
                               closed if i == len(chips) - 1 else None)

    def _animate_chip(self, chip, show, delay_ms, done=None):
        group = chip.RenderTransform
        if not isinstance(group, TransformGroup):
            group = TransformGroup()
            group.Children.Add(ScaleTransform(0.6, 0.6))
            group.Children.Add(TranslateTransform(0.0, -MENU_SHIFT_PX))
            chip.RenderTransform = group
            chip.RenderTransformOrigin = Point(1.0, 0.5)
            chip.Opacity = 0.0
        scale, shift = group.Children[0], group.Children[1]
        ease = CubicEase()
        ease.EasingMode = EasingMode.EaseOut if show else EasingMode.EaseIn

        def anim(to):
            a = DoubleAnimation(to, Duration(TimeSpan.FromMilliseconds(MENU_ANIM_MS)))
            a.BeginTime = TimeSpan.FromMilliseconds(delay_ms)
            a.EasingFunction = ease
            return a

        size = 1.0 if show else 0.6
        scale.BeginAnimation(ScaleTransform.ScaleXProperty, anim(size))
        scale.BeginAnimation(ScaleTransform.ScaleYProperty, anim(size))
        shift.BeginAnimation(TranslateTransform.YProperty, anim(0.0 if show else -MENU_SHIFT_PX))
        fade = anim(1.0 if show else 0.0)
        if done is not None:
            fade.Completed += done
        chip.BeginAnimation(UIElement.OpacityProperty, fade)

    # автозгортання: 4 с без дій; поки курсор над меню - не згортаємо
    def _restart_menu_timer(self):
        self._menu_timer.Stop()
        if self._menu_open and not self.MenuHost.IsMouseOver and self._tour is None:
            self._menu_timer.Start()

    def _menu_tick(self, sender, args):
        self._menu_timer.Stop()
        if self._menu_open:
            self._close_menu()

    def Menu_MouseEnter(self, sender, args):
        self._menu_timer.Stop()

    def Menu_MouseLeave(self, sender, args):
        self._restart_menu_timer()

    def WallsChip_Click(self, sender, args):
        self._tour_event(u"walls")
        self._toggle_layer(sender, "walls")

    def EmptyChip_Click(self, sender, args):
        self._tour_event(u"empty")
        self._toggle_layer(sender, "empty")

    def FilledChip_Click(self, sender, args):
        self._tour_event(u"filled")
        self._toggle_layer(sender, "filled")

    def _open_plan_menu(self):
        self._tour_event(u"planmenu")
        count = len(self._edits)
        popup = Popup()
        popup.PlacementTarget = self.PlanViewport
        popup.Placement = PlacementMode.MousePoint
        popup.StaysOpen = False
        popup.AllowsTransparency = True
        box = Border()
        box.Background = self._tone_brush(u"#1E1E21")
        box.BorderBrush = self._brush["detail_grid"]
        box.BorderThickness = Thickness(1)
        box.CornerRadius = CornerRadius(8)
        box.Padding = Thickness(4)
        box.MinWidth = PLAN_MENU_W
        box.Margin = Thickness(0, 0, 12, 12)                # місце для тіні
        shadow = DropShadowEffect()
        shadow.BlurRadius = 16
        shadow.ShadowDepth = 4
        shadow.Direction = 270
        shadow.Opacity = 0.35
        box.Effect = shadow
        box.RenderTransformOrigin = Point(0.0, 0.0)         # росте від курсора
        box.RenderTransform = ScaleTransform(PLAN_MENU_FROM, PLAN_MENU_FROM)
        box.Opacity = 0.0

        body = WpfGrid()
        highlight = Border()                                # одна плашка, що їде за курсором
        highlight.CornerRadius = CornerRadius(6)
        highlight.Background = self._tone_brush(MENU_HL_COLOR)
        highlight.VerticalAlignment = VerticalAlignment.Top
        highlight.IsHitTestVisible = False
        highlight.Opacity = 0.0
        highlight.Height = 0.0
        highlight.RenderTransform = TranslateTransform()
        stack = StackPanel()
        body.Children.Add(highlight)
        body.Children.Add(stack)

        rows = []                                           # (рядок, до якої прозорості заходить)
        head = self._menu_head(count)
        stack.Children.Add(head)
        rows.append((head, 1.0))
        line = Rectangle()
        line.Height = 1
        line.Fill = self._brush["detail_grid"]
        line.Margin = Thickness(-4, 4, -4, 4)
        stack.Children.Add(line)
        rows.append((line, 1.0))

        def glide(row):
            y = row.TranslatePoint(Point(0.0, 0.0), stack).Y
            h = row.ActualHeight
            move = highlight.RenderTransform
            if highlight.Opacity < 0.01:                    # з нічого - з'являється на місці
                move.BeginAnimation(TranslateTransform.YProperty, None)
                move.Y = y
                highlight.BeginAnimation(FrameworkElement.HeightProperty, None)
                highlight.Height = h
            else:                                           # далі - їде від того місця, де є
                _tween_at(move, TranslateTransform.YProperty, y, MENU_HL_MS)
                _tween_at(highlight, FrameworkElement.HeightProperty, h, MENU_HL_MS)
            _tween_at(highlight, UIElement.OpacityProperty, 1.0, MENU_HL_MS)

        state = {"busy": False}

        def close():
            self._close_plan_menu(popup, box)

        def isolate(item):
            if state["busy"]:
                return
            state["busy"] = True
            on = not self._isolated
            self._menu_check(item["tick"], on)              # галочка малюється / стирається
            self._set_isolation(on)
            self._later(MENU_HOLD_MS, close)                # меню тримається, щоб зміну було видно

        def revert(item):
            close()
            self._revert_edits()

        enabled = count > 0
        for item in (self._menu_item(ISO_ICON, PLAN_MENU_ISOLATE, enabled, isolate, glide,
                                     checked=self._isolated),
                     self._menu_item(REVERT_ICON, PLAN_MENU_REVERT, enabled, revert, glide)):
            stack.Children.Add(item["row"])
            rows.append((item["row"], 1.0 if enabled else 0.5))

        box.Child = body
        popup.Child = box
        popup.IsOpen = True
        _tween_at(box, UIElement.OpacityProperty, 1.0, PLAN_MENU_FADE_MS)
        _tween_at(box.RenderTransform, ScaleTransform.ScaleXProperty, 1.0, PLAN_MENU_MS)
        _tween_at(box.RenderTransform, ScaleTransform.ScaleYProperty, 1.0, PLAN_MENU_MS)
        self._menu_stagger(rows)

    def _menu_head(self, count):
        head = StackPanel()
        head.Orientation = Orientation.Horizontal
        head.Margin = Thickness(8, 4, 8, 4)
        text = TextBlock()
        text.Text = PLAN_MENU_HEAD.format(count) if count else PLAN_MENU_NONE
        text.FontSize = 11
        text.FontWeight = FontWeights.Medium
        text.Foreground = self._brush["detail_label"]
        text.VerticalAlignment = VerticalAlignment.Center
        head.Children.Add(text)
        info = Canvas()
        info.Width = info.Height = 12
        info.Margin = Thickness(6, 0, 0, 0)
        info.VerticalAlignment = VerticalAlignment.Center
        info.Background = self._brush["transparent"]        # щоб наведення ловилось по всьому колу
        info.Cursor = Cursors.Help
        ring = WpfEllipse()
        ring.Width = ring.Height = 12
        ring.Stroke = self._brush["detail_label"]
        ring.StrokeThickness = 1
        mark = WpfPath()
        mark.Data = WpfGeometry.Parse(INFO_ICON)
        mark.Stroke = self._brush["detail_label"]
        mark.StrokeThickness = 1.2
        mark.StrokeStartLineCap = mark.StrokeEndLineCap = PenLineCap.Round
        info.Children.Add(ring)
        info.Children.Add(mark)
        fit_icon(info, 12.0)
        tip = WpfToolTip()                                  # меню - окреме вікно: стиль підказки беремо явно
        tip.Style = self.FindResource(clr.GetClrType(WpfToolTip))
        tip.Content = PLAN_MENU_INFO
        tip.PlacementTarget = info                          # від іконки, а не від курсора
        tip.Placement = PlacementMode.Custom
        tip.CustomPopupPlacementCallback = CustomPopupPlacementCallback(self._tip_above)
        tip.Tag = u"top"                                    # стрілка - знизу, до іконки
        info.ToolTip = tip
        ToolTipService.SetInitialShowDelay(info, 150)

        def hover(on):
            brush = self._brush["accent"] if on else self._brush["detail_label"]
            ring.Stroke = mark.Stroke = brush

        info.MouseEnter += lambda s, e: hover(True)
        info.MouseLeave += lambda s, e: hover(False)
        head.Children.Add(info)
        return head

    def _menu_item(self, icon_data, label, enabled, action, glide, checked=None):
        row = Border()
        row.CornerRadius = CornerRadius(6)
        row.Padding = Thickness(8, 6, 8, 6)
        row.Background = self._brush["transparent"]         # фон дає плашка під пунктами
        dock = DockPanel()
        mark = Canvas()
        mark.Width = mark.Height = 14
        fit_icon(mark, 14.0)
        mark.Margin = Thickness(12, 0, 0, 0)
        mark.VerticalAlignment = VerticalAlignment.Center
        DockPanel.SetDock(mark, Dock.Right)
        tick = None
        if checked is not None:
            tick = WpfPath()
            tick.Data = WpfGeometry.Parse(EDIT_TICK)
            tick.Stroke = self._brush["accent"]
            tick.StrokeThickness = EXPORT_TICK_PX
            tick.StrokeStartLineCap = tick.StrokeEndLineCap = PenLineCap.Round
            tick.StrokeDashCap = PenLineCap.Round
            tick.StrokeLineJoin = PenLineJoin.Round
            dash = EXPORT_TICK_LEN / EXPORT_TICK_PX + 1.0
            dashes = DoubleCollection()
            dashes.Add(dash)
            dashes.Add(dash)
            tick.StrokeDashArray = dashes
            tick.Tag = dash
            tick.StrokeDashOffset = 0.0 if checked else dash   # при відкритті - як є, без анімації
            tick.Opacity = 1.0 if checked else 0.0
            mark.Children.Add(tick)
        dock.Children.Add(mark)
        holder = Canvas()
        holder.Width = holder.Height = 16
        holder.Margin = Thickness(0, 0, 8, 0)
        holder.VerticalAlignment = VerticalAlignment.Center
        icon = WpfPath()
        icon.Data = WpfGeometry.Parse(icon_data)
        icon.Stroke = self._tone_brush(u"#E4E4E7")
        icon.StrokeThickness = 1.3
        icon.StrokeStartLineCap = icon.StrokeEndLineCap = PenLineCap.Round
        icon.StrokeLineJoin = PenLineJoin.Round
        holder.Children.Add(icon)
        DockPanel.SetDock(holder, Dock.Left)
        dock.Children.Add(holder)
        text = TextBlock()
        text.Text = label
        text.FontSize = 12
        text.Foreground = self._brush["white"]
        text.VerticalAlignment = VerticalAlignment.Center
        dock.Children.Add(text)
        row.Child = dock
        item = {"row": row, "tick": tick}
        if enabled:
            row.Cursor = Cursors.Hand
            row.MouseEnter += lambda s, e: glide(row)
            row.MouseLeftButtonUp += lambda s, e: action(item)
        return item

    def _menu_check(self, tick, on):
        if tick is None:
            return
        _tween_at(tick, Shape.StrokeDashOffsetProperty, 0.0 if on else tick.Tag, MENU_CHECK_MS)
        _tween_at(tick, UIElement.OpacityProperty, 1.0 if on else 0.0, MENU_CHECK_MS)

    def _menu_stagger(self, rows):
        n = len(rows)
        step = MENU_ROW_STAGGER_MS * (math.sqrt(10.0 / n) if n > 10 else 1.0)
        for i, (row, opacity) in enumerate(rows):
            delay = i * step
            row.Opacity = 0.0
            row.RenderTransform = TranslateTransform(MENU_ROW_SHIFT, 0.0)
            blur = _swap_blur(MENU_ROW_BLUR)
            row.Effect = blur
            _tween_at(row, UIElement.OpacityProperty, opacity, MENU_ROW_MS, delay)
            _tween_at(row.RenderTransform, TranslateTransform.XProperty, 0.0, MENU_ROW_MS, delay)
            _tween_at(blur, BlurEffect.RadiusProperty, 0.0, MENU_ROW_MS, delay,
                      done=self._drop_effect(row))

    def _drop_effect(self, element):
        return lambda s, e: setattr(element, "Effect", None)

    def _close_plan_menu(self, popup, box):
        if not popup.IsOpen:
            return
        box.IsHitTestVisible = False
        _tween_at(box.RenderTransform, ScaleTransform.ScaleXProperty, PLAN_MENU_FROM, PLAN_MENU_MS)
        _tween_at(box.RenderTransform, ScaleTransform.ScaleYProperty, PLAN_MENU_FROM, PLAN_MENU_MS)
        _tween_at(box, UIElement.OpacityProperty, 0.0, PLAN_MENU_MS,
                  done=lambda s, e: setattr(popup, "IsOpen", False))

    def _focus_pairs(self):
        if not (self._isolated or self._tep_check):
            return None
        pairs = set(self._edits) if self._isolated else set()
        if self._tep_check:
            pairs |= self._tep_pairs()
        if not pairs and not self._isolated:
            return None                                     # помилок немає - нічого не гасимо
        return pairs

    # ── ізоляція: лишаються тільки змінені кімнати в змінених параметрах ──
    def _set_isolation(self, on, animate=True):
        self._isolated = bool(on and self._edits)           # змін немає - ізолювати нічого
        if self._isolated:
            self._tour_event(u"isolate")
        self._apply_isolation(animate)

    def _apply_isolation(self, animate=True):
        for _ in self._isolation_steps(animate):
            pass

    def _isolation_steps(self, animate=True):
        edited = self._focus_pairs()
        on = edited is not None
        edited = edited or set()
        if self._ready_open:
            self._fill_readiness()
        ms = motion_ms(ISO_ANIM_MS) if animate else 0
        tags_live = self._tags_shown()                      # мітки сховані - їм анімація не потрібна
        anims = {}

        def fade(element, show, live):
            target = 1.0 if show else 0.0
            if live and ms:
                if not element.HasAnimatedProperties and abs(element.Opacity - target) < 0.01:
                    return                                  # уже так - анімація не потрібна
                anim = anims.get(target)
                if anim is None:                            # одна анімація на всі елементи
                    anim = anims[target] = DoubleAnimation(target, Duration(TimeSpan.FromMilliseconds(ms)))
                    anim.EasingFunction = ui_ease()
                    anim.Freeze()
                element.BeginAnimation(UIElement.OpacityProperty, anim)
            else:
                element.BeginAnimation(UIElement.OpacityProperty, None)
                element.Opacity = target

        shown = {}
        for info in self._iso_cells:
            item = info["item"]
            keep = (not on) or (item[0] == "param" and
                                any((rec["tag"], item[1]) in edited for rec in info["recs"]))
            shown[id(info)] = keep
            cell = info["cell"]
            live = info["shown"]                            # поза вікном - без анімації
            was = cell.Opacity > 0.01 or cell.HasAnimatedProperties
            fade(cell, keep, live)
            cell.IsHitTestVisible = keep
            if keep:                                        # клітинка гасне - її вміст гасне разом із нею
                inner = live and was                        # клітинка лише з'являється - кімнати одразу
                for rec in info["recs"]:
                    show = (not on) or (item[0] == "param" and (rec["tag"], item[1]) in edited)
                    fade(rec["path"], show, inner)
                    rec["path"].IsHitTestVisible = show
                    data = rec["label"]
                    if data is not None:
                        fade(data["point"], show, inner and tags_live)
                        data["point"].IsHitTestVisible = show
            yield
        for block, cells in self._iso_labels:
            fade(block, any(shown.get(id(c)) for c in cells), True)

    # ── повернути всі зміни: значення й кольори - як у Revit (з можливістю відмінити) ──
    def _revert_edits(self):
        if not self._edits or getattr(self, "_bulk_busy", False):
            return
        snapshot = []                                       # (кімната, параметр, як у Revit, як було змінено)
        for (tag, pname), origin in self._edits.items():
            info = self._room_lookup.get(tag)
            if info is not None:
                snapshot.append((tag, pname, origin, info["params"].get(pname, origin)))
        was_isolated = self._isolated
        for tag, pname, origin, current in snapshot:
            self._room_lookup[tag]["params"][pname] = origin
        self._edits = {}

        def toast():
            self._show_toast(u"done", REVERT_TOAST, REVERT_TOAST_TEXT.format(len(snapshot)),
                             ms=REVERT_TOAST_MS,
                             action=(REVERT_UNDO, lambda: self._undo_revert(snapshot, was_isolated)))

        self._after_bulk_edit(snapshot, isolate=False, then=toast)
        self._tour_event(u"revert")

    def _undo_revert(self, snapshot, was_isolated):
        if getattr(self, "_bulk_busy", False):
            return
        for tag, pname, origin, current in snapshot:
            info = self._room_lookup.get(tag)
            if info is None:
                continue
            info["params"][pname] = current
            if current != origin:
                self._edits[(tag, pname)] = origin
        self._after_bulk_edit(snapshot, isolate=was_isolated,
                              then=lambda: self._show_toast(u"done", UNDO_TOAST,
                                                            UNDO_TOAST_TEXT.format(len(snapshot)),
                                                            ms=UNDO_TOAST_MS))

    # ── Готовність до генерації ТЕП ─────────────────────────────

    # ── ⚠ готовність до «Згенерувати ТЕП» ──────────────────────
    def TepCheckButton_Click(self, sender, args):
        if self.model is None:
            return
        self._tip_hide()
        self._toggle_tep()

    def _toggle_tep(self, done=None):
        self._tep_check = not self._tep_check
        self.TepCheckButton.Tag = u"on" if self._tep_check else None
        if self._tep_check:
            self._tour_event(u"tep_on")
        self._show_ready_chevron(self._tep_check)
        if not self._tep_check:
            self._close_ready()
        if self._tep_check:
            self._tags_update()                             # мітки зникають ще до розрахунку - йому легше

        def finish():
            if not self._tep_check:
                self._tags_update()                         # перевірку вимкнули - мітки повертаються після всього

        if done is None:
            self._apply_isolation()
            finish()
        else:
            self._run_steps(self._isolation_steps(), lambda: (finish(), done()), lambda ex: (finish(), done()))
        if self._selected:
            self._fill_detail(self._selected_items())
        if self._tep_check and self._ready_files() and not self._tep_pairs():
            self._show_toast(u"done", TEP_OK_TOAST, TEP_OK_TOAST_TEXT, ms=EXPORT_TOAST_MS)

    def _tep_majority(self):
        return tep_majority(self._room_lookup)

    def _tep_risks(self, tag, majority):
        return tep_risks(self._room_lookup, self._edits, tag, majority)

    def _tep_pairs(self):
        return tep_pairs(self._room_lookup, self._edits, self._ready_files())

    def _ready_files(self):
        return set(self.checked_keys("files"))              # нічого не позначено - нічого й не рахуємо

    def _ready_files_changed(self):
        if self._tep_check:
            self._apply_isolation()                         # перерахувати підсвітку на плані й звіт

    # ── «Технічна готовність»: стрілка біля кнопки і звіт ──────
    def _show_ready_chevron(self, show):
        box = self.TepChevronBox
        shown, hidden = getattr(self, "_chevron_w", (READY_CHEVRON_W, 0.0))
        box.IsHitTestVisible = show                         # схована - не клікається
        self._tween(box, FrameworkElement.WidthProperty, shown if show else hidden, READY_ANIM_MS)
        self._tween(box, UIElement.OpacityProperty, 1.0 if show else 0.0, READY_ANIM_MS)

    def TepChevron_Down(self, sender, args):
        args.Handled = True                                 # не вмикати / вимикати саму перевірку
        self._tip_hide()
        if self._ready_open:
            self._close_ready()
        else:
            self._open_ready()

    def _ready_brush(self, tone):
        dark, light = READY_COLORS[tone]
        brush = LinearGradientBrush()
        brush.MappingMode = BrushMappingMode.Absolute
        brush.SpreadMethod = GradientSpreadMethod.Repeat
        brush.StartPoint = Point(0, 0)
        brush.EndPoint = Point(READY_STRIPE_PX, READY_STRIPE_PX)
        for color, offset in ((dark, 0.0), (dark, 0.5), (light, 0.5), (light, 1.0)):
            brush.GradientStops.Add(GradientStop(ColorConverter.ConvertFromString(color), offset))
        shift = TranslateTransform(0.0, 0.0)
        brush.Transform = shift
        if motion_on():                                     # зсув на 2 смуги по X = рівно один період по діагоналі
            run = DoubleAnimation(0.0, READY_STRIPE_PX * 2, Duration(TimeSpan.FromMilliseconds(READY_STRIPE_MS)))
            run.RepeatBehavior = RepeatBehavior.Forever
            shift.BeginAnimation(TranslateTransform.XProperty, run)
        return brush

    def _readiness(self):
        return analyze_readiness(self.model["entries"], self._room_lookup, self._edits, self._ready_files())

    # ── плашка: геометрія, поява, живе оновлення ───────────────
    def _ready_geometry(self):
        btn = self.TepCheckButton
        x0 = self.WriteButton.TranslatePoint(Point(0, 0), btn).X
        x1 = self.PdfButton.TranslatePoint(Point(self.PdfButton.ActualWidth, 0), btn).X
        return btn.ActualWidth, btn.ActualHeight, x0, x1

    def _ready_merge(self, on):
        btn = self.TepCheckButton
        bd = btn.Template.FindName("Bd", btn)
        if on:
            if self._tep_bg is None:
                self._tep_bg = btn.Background
            btn.Background = self._tone_brush(READY_PANEL_BG)
            bd.BorderThickness = Thickness(1, 1, 1, 0)
            bd.CornerRadius = CornerRadius(4, 4, 0, 0)
        else:
            if self._tep_bg is not None:
                btn.Background = self._tep_bg
            bd.BorderThickness = Thickness(1)
            bd.CornerRadius = CornerRadius(4)

    def _ready_natural_h(self):
        content = self.ReadyContent
        content.Measure(Size(content.Width, float("inf")))
        return content.DesiredSize.Height

    def _ready_content_sized(self, sender, args):
        if not self._ready_sizing:                          # поза анімацією контур одразу за вмістом
            sizer = self.ReadySizer
            sizer.BeginAnimation(FrameworkElement.HeightProperty, None)
            sizer.Height = self.ReadyContent.ActualHeight + READY_GAP

    def _ready_layout(self, sender=None, args=None, depth=None):
        if self.ReadyLayer.Visibility != Visibility.Visible:
            return None
        bw, bh, x0, x1 = self._ready_geometry()
        width = x1 - x0
        top = bh + READY_GAP
        content = self.ReadyContent
        content.Width = width
        Canvas.SetLeft(content, x0)
        Canvas.SetTop(content, top)
        if depth is None:
            depth = self.ReadySizer.ActualHeight
        p = min(1.0, max(0.0, self.ReadySpread.ActualWidth / READY_SPREAD_UNITS))
        lx, rx = 0.5, bw - 0.5                              # боки кнопки
        sl = (lx - (x0 + 0.5)) * p                          # наскільки розійшлась уліво / вправо
        sr = ((x1 - 0.5) - rx) * p
        left, right = lx - sl, rx + sr
        t = top + 0.5
        b = bh + max(depth, 0.0) - 0.5
        rb = max(0.0, min(READY_RADIUS, (right - left) / 2.0, (b - bh) / 2.0))

        def corners(spread):                                # спершу кут плашки, потім спряження
            outer = min(READY_RADIUS, spread)
            return outer, min(READY_FILLET, max(0.0, spread - outer))

        rtl, ffl = corners(sl)
        rtr, ffr = corners(sr)
        n = lambda v: u"{:.2f}".format(v)
        parts = [u"M{} {}".format(n(lx), n(bh - 1))]

        def line(x, y):
            parts.append(u"L{} {}".format(n(x), n(y)))

        def arc(r, x, y, sweep):
            if r > 0.05:
                parts.append(u"A{0} {0} 0 0 {1} {2} {3}".format(n(r), sweep, n(x), n(y)))
            else:
                line(x, y)

        if sl > 0.05:
            line(lx, t - ffl)
            arc(ffl, lx - ffl, t, 1)                        # спряження з кнопкою (увігнуте)
            line(left + rtl, t)
            arc(rtl, left, t + rtl, 0)                      # верхній кут плашки
        line(left, b - rb)
        arc(rb, left + rb, b, 0)
        line(right - rb, b)
        arc(rb, right, b - rb, 0)
        if sr > 0.05:
            line(right, t + rtr)
            arc(rtr, right - rtr, t, 0)
            line(rx + ffr, t)
            arc(ffr, rx, t - ffr, 1)
        line(rx, bh - 1)
        edge = u" ".join(parts)
        self.ReadyEdge.Data = WpfGeometry.Parse(edge)
        self.ReadyBody.Data = WpfGeometry.Parse(edge + u" Z")
        content.Clip = RectangleGeometry(Rect(left - x0, 0, max(0.0, right - left), max(0.0, b - top)))
        return bw, bh, x0, x1

    def _open_ready(self):
        if self._menu_open:
            self._close_menu()
        self._ready_open = True
        self._tour_event(u"ready_open")
        layer = self.ReadyLayer
        layer.Visibility = Visibility.Visible
        layer.RenderTransform = None
        layer.Opacity = 1.0
        self._ready_merge(True)
        bw, bh, x0, x1 = self._ready_geometry()
        self.ReadyContent.Width = x1 - x0
        grown = READY_GROW_H_MS + READY_GROW_W_MS                  # коли фігура вже повного розміру
        self._fill_readiness(first=True, delay=grown + READY_TEXT_MS // 2)
        full = self._ready_natural_h() + READY_GAP
        sizer, spread = self.ReadySizer, self.ReadySpread
        sizer.BeginAnimation(FrameworkElement.HeightProperty, None)
        spread.BeginAnimation(FrameworkElement.WidthProperty, None)
        sizer.Height = 0.0
        spread.Width = 0.0
        self._ready_sizing = True
        self.ReadyContent.Opacity = 0.0
        self._ready_layout(depth=0.0)

        def done(s, e):
            self._ready_sizing = False
            self._ready_content_sized(None, None)

        # 1) боки кнопки ростуть униз; 2) розходяться в боки - кути й спряження; 3) текст
        _tween_at(sizer, FrameworkElement.HeightProperty, full, READY_GROW_H_MS)
        _tween_at(spread, FrameworkElement.WidthProperty, READY_SPREAD_UNITS, READY_GROW_W_MS,
                  delay=READY_GROW_H_MS, done=done, mode=EasingMode.EaseInOut)
        _tween_at(self.ReadyContent, UIElement.OpacityProperty, 1.0, READY_TEXT_MS, delay=grown)
        self._tween(self._chevron_spin, RotateTransform.AngleProperty, 180.0, READY_ANIM_MS)

    def _close_ready(self):
        if not self._ready_open:
            return
        self._ready_open = False
        layer = self.ReadyLayer

        def hidden(sender, e):
            if not self._ready_open:                        # поки ховалась, її не відкрили знову
                layer.Visibility = Visibility.Collapsed
                layer.Opacity = 0.0
                self.ReadyFill.Background = None            # смуги зупиняються разом із пензлями
                self.ReadyFillEdit.Background = None
                self._ready_tone = None
                self._ready_sizing = False
                self._ready_merge(False)

        text_ms = READY_CLOSE_MS // 2
        side_ms = READY_CLOSE_MS * 3 // 4
        self._ready_sizing = True
        self._tween(self.ReadyContent, UIElement.OpacityProperty, 0.0, text_ms)
        # навпаки: спряження й кути зникають, фігура сходиться до кнопки, потім підіймається
        _tween_at(self.ReadySpread, FrameworkElement.WidthProperty, 0.0, side_ms, delay=text_ms,
                  mode=EasingMode.EaseInOut)
        _tween_at(self.ReadySizer, FrameworkElement.HeightProperty, 0.0, side_ms,
                  delay=text_ms + side_ms, done=hidden)
        self._tween(self._chevron_spin, RotateTransform.AngleProperty, 0.0, READY_ANIM_MS)

    def _ready_baseline(self):
        if not self._edits:
            return {}
        saved = self._edits
        restored = []
        for (tag, pname), origin in saved.items():
            info = self._room_lookup.get(tag)
            if info is not None:
                restored.append((info, pname, info["params"].get(pname)))
                info["params"][pname] = origin
        self._edits = {}
        try:
            return self._readiness()["counts"]
        finally:
            for info, pname, current in restored:
                info["params"][pname] = current
            self._edits = saved

    def _fill_readiness(self, first=False, delay=0):
        data = self._readiness()
        percent = data["percent"]
        tone = u"done" if percent >= 100 else (u"crash" if data["crash"] else u"work")
        if tone != self._ready_tone or self.ReadyFill.Background is None:
            self.ReadyFill.Background = self._ready_brush(tone)
            self._ready_tone = tone
        if self.ReadyFillEdit.Background is None:
            self.ReadyFillEdit.Background = self._ready_brush(u"edit")
        bw, bh, x0, x1 = self._ready_geometry()
        bar_w = max(0.0, x1 - x0 - 2 * READY_PAD)
        bar = self.ReadyBar
        bar.Width = bar_w
        bar.Clip = RectangleGeometry(Rect(0, 0, bar_w, bar.Height), 4, 4)
        ms = READY_FILL_MS if first else READY_ANIM_MS
        for fill, share in ((self.ReadyFill, data["base"]), (self.ReadyFillEdit, data["edit"])):
            if first:
                fill.BeginAnimation(FrameworkElement.WidthProperty, None)
                fill.Width = 0.0
            _tween_at(fill, FrameworkElement.WidthProperty, bar_w * share, ms, delay=delay)
        text = u"{}%".format(percent)
        if first or self._ready_pct is None:
            self.ReadyPercent.Text = u"0%"                  # перетече до значення разом зі шкалою
            self.ReadySummary.Text = data["summary"]
            self._ready_pct = TextMorph(self.ReadyPercent)
            self._ready_sum = TextMorph(self.ReadySummary)
            morph = self._ready_pct
            if delay:
                self._later(delay, lambda: morph.set(text))
            else:
                morph.set(text)
        else:
            self._ready_pct.set(text)
            self._ready_sum.set(data["summary"])
        self._sync_ready_list(self._ready_entries(data, self._ready_baseline()), animate=not first)

    def _tip_outline(self, intro, groups, outro=u"", extra=u""):
        panel = StackPanel()

        def line(text, bold=False, color=None, margin=(0, 0, 0, 0)):
            block = TextBlock()
            block.Text = text
            block.TextWrapping = TextWrapping.Wrap
            if bold:
                block.FontWeight = FontWeights.SemiBold
            block.Foreground = self._tone_brush(color or TIP_TEXT_COLOR)
            block.Margin = Thickness(*margin)
            panel.Children.Add(block)

        line(intro)
        for title, subs in groups:
            line(title, bold=True, margin=(0, 8, 0, 0))
            for sub in subs:
                line(u"·  " + sub, margin=(10, 2, 0, 0))
        if outro:
            line(outro, margin=(0, 8, 0, 0))
        if extra:
            line(extra, margin=(0, 8, 0, 0))
        return panel

    def _ready_entries(self, data, baseline):
        if data.get("empty"):
            return []                                       # файлів не обрано - лише підказка над шкалою
        counts, details = data["counts"], data["details"]
        entries = []
        problems = False
        for kind, title, color, keys in READY_GROUPS:
            keys = [k for k in keys if counts.get(k)]
            if not keys:
                continue
            problems = problems or kind != READY_INFO
            entries.append({"id": u"h:" + kind, "type": u"head", "text": title, "color": color})
            for key in keys:
                tip = READY_RECS[key] + (u"\n\n" + details[key] if details.get(key) else u"")
                if key == u"routing":                       # довгий перелік - змістом, а не суцільним текстом
                    tip = self._tip_outline(READY_ROUTING_INTRO, routing_outline(), READY_ROUTING_OUTRO,
                                            details.get(key, u""))
                entries.append({"id": key, "type": u"row", "text": READY_LABELS[key], "color": color,
                                "count": u"{} {}".format(counts[key], READY_UNITS[key]), "tip": tip})
        if not problems:
            entries.insert(0, {"id": u"ok", "type": u"head", "text": READY_ALL_OK, "color": READY_OK_COLOR})
        fixed = [k for kind, title, color, keys in READY_GROUPS if kind != READY_INFO
                 for k in keys if baseline.get(k) and not counts.get(k)]
        if fixed:
            entries.append({"id": u"h:fixed", "type": u"head", "text": READY_FIXED_TITLE, "color": READY_FIXED_COLOR})
            for key in fixed:
                entries.append({"id": key, "type": u"row", "text": READY_LABELS[key], "color": READY_FIXED_COLOR,
                                "count": u"{} {}".format(baseline[key], READY_UNITS[key]), "tip": READY_FIXED_TIP})
        return entries

    def _ready_make(self, entry, hidden):
        brush = SolidColorBrush(ColorConverter.ConvertFromString(entry["color"]))   # власний - щоб перефарбовувати
        item = {"type": entry["type"], "color": entry["color"], "brush": brush}
        if entry["type"] == u"head":
            el = TextBlock()
            el.Text = entry["text"]
            el.FontSize = 11 if entry["id"] == u"ok" else 10
            el.FontWeight = FontWeights.SemiBold
            el.Foreground = brush
            el.TextWrapping = TextWrapping.Wrap
            el.Margin = Thickness(0, 10, 0, 2)
        else:
            el = DockPanel()
            el.Margin = Thickness(0, 3, 0, 3)
            info = self._info_icon()
            DockPanel.SetDock(info, Dock.Right)
            el.Children.Add(info)
            number = TextBlock()
            number.FontSize = 11
            number.Foreground = self._tone_brush(u"#B0B0B5")
            number.Margin = Thickness(8, 0, 8, 0)
            number.VerticalAlignment = VerticalAlignment.Center
            DockPanel.SetDock(number, Dock.Right)
            el.Children.Add(number)
            dot = WpfEllipse()
            dot.Width = dot.Height = 6
            dot.Fill = brush
            dot.Margin = Thickness(0, 0, 8, 0)
            dot.VerticalAlignment = VerticalAlignment.Center
            DockPanel.SetDock(dot, Dock.Left)
            el.Children.Add(dot)
            label = TextBlock()
            label.FontSize = 11
            label.Foreground = self._tone_brush(u"#E6E6EA")
            label.TextTrimming = TextTrimming.CharacterEllipsis
            label.VerticalAlignment = VerticalAlignment.Center
            el.Children.Add(label)
            if not hidden:
                label.Text = entry["text"]
                number.Text = entry["count"]
            item.update({"info": info, "label": TextMorph(label), "num": TextMorph(number)})
            self._tips[info] = (entry["tip"], u"left")
        el.RenderTransform = TranslateTransform(0.0, 0.0)
        el.Opacity = 0.0 if hidden else 1.0
        item["el"] = el
        return item

    def _sync_ready_list(self, entries, animate):
        panel = self.ReadyList
        items = self._ready_items
        wanted = [e["id"] for e in entries]
        if not animate or not motion_on():                  # відкриття - одразу готовий список
            for item in items.values():
                if "info" in item:
                    self._tips.pop(item["info"], None)
            self._ready_items = items = {}
            panel.Children.Clear()
            for e in entries:
                items[e["id"]] = self._ready_make(e, hidden=False)
                panel.Children.Add(items[e["id"]]["el"])
            return

        removed = [i for i in items if i not in wanted]
        fresh, recolor = [], []
        for e in entries:
            item = items.get(e["id"])
            if item is None:
                items[e["id"]] = item = self._ready_make(e, hidden=True)
                fresh.append((item, e))
                continue
            if item["color"] != e["color"]:
                recolor.append(item)
                item["color"] = e["color"]
                fade = ColorAnimation(ColorConverter.ConvertFromString(e["color"]),
                                      Duration(TimeSpan.FromMilliseconds(motion_ms(READY_RECOLOR_MS))))
                item["brush"].BeginAnimation(SolidColorBrush.ColorProperty, fade)
            if item["type"] == u"row":
                item["num"].set(e["count"])
                self._tips[item["info"]] = (e["tip"], u"left")
            elif item["el"].Text != e["text"]:
                item["el"].Text = e["text"]
        for i in removed:
            self._tween(items[i]["el"], UIElement.OpacityProperty, 0.0, READY_RECOLOR_MS)
        current = list(panel.Children)
        same = len(current) == len(wanted) and all(c == items[i]["el"] for c, i in zip(current, wanted))
        if same and not (fresh or removed or recolor):
            return                                          # змінились лише числа - їх уже перетекло

        def reflow():
            old_y = {}
            for i in wanted:
                el = items[i]["el"]
                if el.Parent == panel:
                    old_y[i] = el.TranslatePoint(Point(0, 0), panel).Y
            for i in removed:
                item = items.pop(i, None)
                if item is not None and "info" in item:
                    self._tips.pop(item["info"], None)
            self._ready_sizing = True                       # контур росте сам, а не стрибком
            panel.Children.Clear()
            for i in wanted:
                el = items[i]["el"]
                el.RenderTransform.BeginAnimation(TranslateTransform.YProperty, None)
                el.RenderTransform.Y = 0.0
                panel.Children.Add(el)
            panel.UpdateLayout()
            for i, y in old_y.items():                      # FLIP: з колишнього місця - на нове
                el = items[i]["el"]
                dy = y - el.TranslatePoint(Point(0, 0), panel).Y
                if abs(dy) > 0.5:
                    el.RenderTransform.Y = dy
                    _tween_at(el.RenderTransform, TranslateTransform.YProperty, 0.0, READY_MOVE_MS,
                              mode=EasingMode.EaseInOut)
            sizer = self.ReadySizer
            start = sizer.ActualHeight
            target = self._ready_natural_h() + READY_GAP

            def sized(s, e):
                self._ready_sizing = False
                self._ready_content_sized(None, None)

            if abs(target - start) > 0.5:
                sizer.BeginAnimation(FrameworkElement.HeightProperty, None)
                sizer.Height = start
                _tween_at(sizer, FrameworkElement.HeightProperty, target, READY_MOVE_MS,
                          done=sized, mode=EasingMode.EaseInOut)
            else:
                sized(None, None)
            if fresh:
                self._later(READY_MOVE_MS, appear)

        def appear():                                       # плашка вже доросла - дописуємо текст
            for item, e in fresh:
                self._tween(item["el"], UIElement.OpacityProperty, 1.0, READY_ANIM_MS)
                if item["type"] == u"row":
                    item["label"].set(e["text"])
                    item["num"].set(e["count"])

        if recolor or removed:
            self._later(READY_RECOLOR_MS, reflow)           # спершу точка стає фіолетовою, потім рядок їде
        else:
            reflow()

    # ── Запис у Revit ───────────────────────────────────────────

    # ── запис змін у Revit ──────────────────────────────────────
    def _update_write_button(self):
        on = bool(self._edits) and not self._writing
        self.WriteButton.IsEnabled = on
        self.WriteButton.Opacity = 1.0 if on else 0.4

    def WriteConfirm_Click(self, sender, args):
        if not self._edits or self._writing or self._tour is not None:
            return
        self._write_edits()

    def WriteOverlay_MouseDown(self, sender, args):
        if args.OriginalSource is self.WriteDim or args.OriginalSource is self.WriteOverlay:
            self._close_write_confirm()                     # клік по затемненню - як «Відмінити»

    def WriteCancel_Click(self, sender, args):
        self._close_write_confirm()

    def _reset_write_ui(self):
        dialog = self.WriteDialog
        dialog.BeginAnimation(UIElement.OpacityProperty, None)
        dialog.Opacity = 0.0
        dialog.RenderTransform.ScaleX = dialog.RenderTransform.ScaleY = 0.96
        buttons = self.WriteButtons
        buttons.BeginAnimation(UIElement.OpacityProperty, None)
        buttons.Opacity = 1.0
        buttons.IsHitTestVisible = True
        pill = self.WritePill
        pill.BeginAnimation(FrameworkElement.WidthProperty, None)
        pill.Visibility = Visibility.Collapsed
        self.WriteProgressRow.Visibility = Visibility.Visible
        self.WriteDoneRow.Visibility = Visibility.Collapsed
        for element in (self.WriteSpinner, self.WritePercent, self.WriteLabelBox,
                        self.WriteTick1, self.WriteTick2, self.WriteDoneText):
            element.BeginAnimation(UIElement.OpacityProperty, None)
            element.Opacity = 0.0
        self.WriteDim.BeginAnimation(UIElement.OpacityProperty, None)
        self.WriteDim.Opacity = 0.0

    def _write_edits(self):
        self._write_keys = list(self._edits.keys())
        self._writing = True
        self._update_write_button()
        yes, row, pill = self.WriteYesButton, self.WriteActions, self.WritePill
        full_w, h = row.ActualWidth, yes.ActualHeight
        pill.Height = h
        pill.Width = yes.ActualWidth                        # починається рівно з кнопки «Так»
        pill.Visibility = Visibility.Visible
        buttons = self.WriteButtons
        buttons.IsHitTestVisible = False
        _tween_at(buttons, UIElement.OpacityProperty, 0.0, WRITE_EXPAND_MS)
        _tween_at(pill, FrameworkElement.WidthProperty, full_w, WRITE_EXPAND_MS,
                  done=lambda s, e: self._write_run(full_w, h))

    def _write_run(self, w, h):
        frame = self.WritePillFrame
        frame.Effect = None
        frame.Fill.BeginAnimation(SolidColorBrush.ColorProperty, None)
        frame.Fill.Color = ColorConverter.ConvertFromString(u"#006D5DFB")
        r, t = frame.RadiusX, frame.StrokeThickness
        length = (2 * (w - 2 * r) + 2 * (h - 2 * r) + 2 * math.pi * r) / t + 1.0  # периметр у товщинах
        dashes = DoubleCollection()
        dashes.Add(length)
        dashes.Add(length)
        frame.StrokeDashArray = dashes
        frame.BeginAnimation(Shape.StrokeDashOffsetProperty, None)
        frame.StrokeDashOffset = length                    # рамки поки не видно
        self._write_len = length
        self._write_done = False
        self._write_progress_shown = False
        self.WriteProgressRow.Visibility = Visibility.Visible
        self.WriteDoneRow.Visibility = Visibility.Collapsed

        keys = self._write_keys

        def job(uiapp):                                     # виконується Revit-ом, коли він готовий
            try:
                written, failed = self._write_in_revit(keys)
            except Exception as ex:
                self._write_finished([], [], ex)
                return
            self._write_finished(written, failed, None)

        def start():
            self._revit_job.job = job
            self._revit_event.Raise()

        self._later(30, start)                              # дати плашці домалюватись
        self._later(WRITE_PROGRESS_AFTER_MS, self._write_show_progress)

    def _write_show_progress(self):
        if self._write_done or not self._writing:
            return                                          # уже готово - відсотки не потрібні
        self._write_progress_shown = True
        frame = self.WritePillFrame
        if motion_on():                                     # м'яке світіння і «дихання» фону
            glow = DropShadowEffect()
            glow.Color = ColorConverter.ConvertFromString(u"#6D5DFB")
            glow.ShadowDepth = 0
            glow.BlurRadius = 14
            glow.Opacity = 0.0
            frame.Effect = glow
            breathe = CubicEase()
            breathe.EasingMode = EasingMode.EaseInOut
            for target, prop, low, high in ((glow, DropShadowEffect.OpacityProperty, 0.15, 0.6),
                                            (self.WritePillBg, UIElement.OpacityProperty, 0.75, 1.0)):
                pulse = DoubleAnimation(low, high, Duration(TimeSpan.FromMilliseconds(WRITE_PULSE_MS)))
                pulse.AutoReverse = True
                pulse.RepeatBehavior = RepeatBehavior.Forever
                pulse.EasingFunction = breathe
                target.BeginAnimation(prop, pulse)

        spinner = self.WriteSpinner
        rotate, shift = spinner.RenderTransform.Children[0], spinner.RenderTransform.Children[1]
        shift.BeginAnimation(TranslateTransform.XProperty, None)
        shift.X = 0.0
        spin = DoubleAnimation(0.0, 360.0, Duration(TimeSpan.FromMilliseconds(2000)))
        spin.RepeatBehavior = RepeatBehavior.Forever
        rotate.BeginAnimation(RotateTransform.AngleProperty, spin)
        _tween_at(spinner, UIElement.OpacityProperty, 1.0, 250)
        for element, delay, ms in ((self.WritePercent, 80, 300), (self.WriteLabelBox, 150, 300)):
            move = element.RenderTransform
            move.BeginAnimation(TranslateTransform.YProperty, None)
            move.Y = 12.0
            _tween_at(move, TranslateTransform.YProperty, 0.0, ms, delay)
            _tween_at(element, UIElement.OpacityProperty, 1.0, ms, delay)
        self.WritePercent.Text = u"0 %"

        # рамка: ease-in-out до ~85%, поки Revit пише; відсоток іде за рамкою
        _tween_at(frame, Shape.StrokeDashOffsetProperty, self._write_len * (1.0 - WRITE_FAKE_TO),
                  WRITE_FAKE_MS, mode=EasingMode.EaseInOut)
        timer = DispatcherTimer()
        timer.Interval = TimeSpan.FromMilliseconds(30)
        timer.Tick += self._write_percent_tick
        self._write_timer = timer
        timer.Start()

    def _write_finished(self, written, failed, error):
        self._write_done = True
        self._writing = False
        if written:
            self._tour_event(u"written")
        for key in written:                                 # записане - вже не зміна
            self._edits.pop(key, None)
        self._update_write_button()
        if self._isolated or self._tep_check:
            self._set_isolation(self._isolated)
        if self._selected:
            self._fill_detail(self._selected_items())
        if error is not None or not written:
            self._write_close(lambda: self._write_report(written, failed, error))
            return
        if self._write_progress_shown:
            _tween_at(self.WritePillFrame, Shape.StrokeDashOffsetProperty, 0.0, WRITE_FINISH_MS,
                      done=lambda s, e: self._write_complete(written, failed))
        else:
            self._write_complete(written, failed)

    def _write_complete(self, written, failed):
        shown = self._write_progress_shown
        if getattr(self, "_write_timer", None) is not None:
            self._write_timer.Stop()
        frame = self.WritePillFrame
        bg = self.WritePillBg
        bg.BeginAnimation(UIElement.OpacityProperty, None)
        bg.Opacity = 1.0
        if shown:
            self.WritePercent.Text = u"100 %"
            glow = frame.Effect
            if glow is not None:
                glow.BeginAnimation(DropShadowEffect.OpacityProperty, None)
                _tween_at(glow, DropShadowEffect.OpacityProperty, 0.0, 250)
            spinner = self.WriteSpinner
            _tween_at(spinner.RenderTransform.Children[1], TranslateTransform.XProperty, -16.0, 250)
            _tween_at(spinner, UIElement.OpacityProperty, 0.0, 250)
            for element, delay in ((self.WritePercent, 80), (self.WriteLabelBox, 160)):
                _tween_at(element.RenderTransform, TranslateTransform.YProperty, -12.0, 250, delay)
                _tween_at(element, UIElement.OpacityProperty, 0.0, 250, delay)

        def show_done():
            self.WriteProgressRow.Visibility = Visibility.Collapsed
            self.WriteDoneRow.Visibility = Visibility.Visible
            for i, (name, length) in enumerate(WRITE_TICKS):
                tick = getattr(self, name)
                dash = length / tick.StrokeThickness + 1.0
                dashes = DoubleCollection()
                dashes.Add(dash)
                dashes.Add(dash)
                tick.StrokeDashArray = dashes
                tick.StrokeDashOffset = dash
                _tween_at(tick, Shape.StrokeDashOffsetProperty, 0.0, 300, 120 * i)
                _tween_at(tick, UIElement.OpacityProperty, 1.0, 200, 120 * i)
            text = self.WriteDoneText
            text.RenderTransform.Y = 10.0
            _tween_at(text.RenderTransform, TranslateTransform.YProperty, 0.0, 300, 150)
            _tween_at(text, UIElement.OpacityProperty, 1.0, 250, 150)
            self._later(450 + WRITE_DONE_HOLD_MS,
                        lambda: self._write_close(lambda: self._write_report(written, failed, None)))

        fill = ColorAnimation(ColorConverter.ConvertFromString(u"#6D5DFB"),
                              Duration(TimeSpan.FromMilliseconds(motion_ms(300))))
        fill.BeginTime = TimeSpan.FromMilliseconds(motion_ms(300 if shown else 0))
        fill.EasingFunction = ui_ease()
        frame.Fill.BeginAnimation(SolidColorBrush.ColorProperty, fill)
        self._later(motion_ms(450 if shown else 150) or 1, show_done)

    def WriteButton_Click(self, sender, args):
        if not self._edits or self._writing:
            return
        self._reset_write_ui()
        rooms = len(set(tag for tag, pname in self._edits))
        self.WriteYesButton.IsEnabled = self._tour is None   # у турі - лише подивитися й відмінити
        self.WriteText.Text = WRITE_TEXT.format(len(self._edits), rooms,
                                                file_steam(self.model["entries"][0]["title"]))
        overlay = self.WriteOverlay
        self.WriteButton.Opacity = 0.0                      # на знімку кнопки вже немає - вона «полетіла»
        self.WriteBackdrop.Source = self._backdrop_bitmap(overlay.Parent)
        overlay.Visibility = Visibility.Visible
        self.PlanViewport.Visibility = Visibility.Hidden    # знімок уже закриває план
        blur = self.WriteBackdrop.Effect
        blur.BeginAnimation(BlurEffect.RadiusProperty, None)
        blur.Radius = 0.0
        self._tween(blur, BlurEffect.RadiusProperty, EXPORT_BLUR_PX, MENU_ANIM_MS)
        _tween_at(self.WriteDim, UIElement.OpacityProperty, WRITE_DIM_CONFIRM, MENU_ANIM_MS)
        dialog = self.WriteDialog
        dialog.RenderTransform.ScaleX = dialog.RenderTransform.ScaleY = 1.0   # летить уже в повний розмір
        self._fly_to_dialog(self.WriteButton, dialog)

    def _hide_write_overlay(self, then=None):
        overlay, dialog = self.WriteOverlay, self.WriteDialog
        self.PlanViewport.Visibility = Visibility.Visible   # живий план повертається під знімок
        self._update_write_button()                         # кнопка - знову на панелі

        def hidden(s, e):
            overlay.Visibility = Visibility.Collapsed
            self.WriteBackdrop.Source = None
            if then is not None:
                then()

        self._tween(self.WriteBackdrop.Effect, BlurEffect.RadiusProperty, 0.0, MENU_ANIM_MS)
        _tween_at(self.WriteDim, UIElement.OpacityProperty, 0.0, MENU_ANIM_MS)
        _tween_at(dialog.RenderTransform, ScaleTransform.ScaleXProperty, 0.96, MENU_ANIM_MS)
        _tween_at(dialog.RenderTransform, ScaleTransform.ScaleYProperty, 0.96, MENU_ANIM_MS)
        _tween_at(dialog, UIElement.OpacityProperty, 0.0, MENU_ANIM_MS, done=hidden)

    def _close_write_confirm(self):
        if self.WriteOverlay.Visibility != Visibility.Visible or self._writing:
            return
        self._hide_write_overlay()
        self._tour_event(u"write_cancel")

    def _write_close(self, then=None):
        if getattr(self, "_write_timer", None) is not None:
            self._write_timer.Stop()

        def cleanup():
            self.WriteSpinner.RenderTransform.Children[0].BeginAnimation(RotateTransform.AngleProperty, None)
            self.WritePillBg.BeginAnimation(UIElement.OpacityProperty, None)
            self.WritePillFrame.Effect = None
            if then is not None:
                then()

        self._hide_write_overlay(cleanup)

    def _write_percent_tick(self, sender, args):
        value = 1.0 - self.WritePillFrame.StrokeDashOffset / self._write_len
        self.WritePercent.Text = u"{} %".format(int(round(max(0.0, min(1.0, value)) * 100)))

    def _write_report(self, written, failed, error):
        if error is not None:
            self._show_toast(u"fail", WRITE_FAIL, u"{}".format(error), ms=WRITE_FAIL_MS)
            return
        if not failed:
            return
        lines = []
        for (tag, pname), reason in failed[:3]:
            info = self._room_lookup.get(tag)
            number = info["number"] if info is not None else u"?"
            lines.append(u"{} · {}: {}".format(number, pname, reason))
        if len(failed) > 3:
            lines.append(u"…")
        text = WRITE_PARTIAL.format(len(written), len(failed), u"\n".join(lines))
        self._show_toast(u"done" if written else u"fail",
                         WRITE_DONE if written else WRITE_FAIL, text, ms=WRITE_FAIL_MS)

    def _write_in_revit(self, keys):
        doc = self.model["entries"][0]["doc"]
        written, failed = [], []
        t = Transaction(doc, WRITE_TRANSACTION)
        t.Start()
        try:
            for key in keys:
                tag, pname = key
                info = self._room_lookup.get(tag)
                if info is None:
                    failed.append((key, u"кімнату не знайдено"))
                    continue
                state, value = info["params"].get(pname, (MISSING, u""))
                reason = write_param(doc.GetElement(info["id"]), pname, value)
                if reason:
                    failed.append((key, reason))
                else:
                    written.append(key)
            if written:
                t.Commit()
            else:
                t.RollBack()
        except Exception:
            if t.HasStarted() and not t.HasEnded():
                t.RollBack()
            raise
        return written, failed

    # ── Тур програмою ───────────────────────────────────────────

    # ── тур програмою ─────────────────────────────────────────
    def TourButton_Click(self, sender, args):
        self._tip_hide()
        self._tour_choose()

    def _tour_layer_on(self):
        layer = self.TourLayer
        if layer.Visibility != Visibility.Visible:
            layer.Visibility = Visibility.Visible
            layer.Opacity = 0.0
            self._tween(layer, UIElement.OpacityProperty, 1.0, TOUR_FADE_MS)
        if not self._tour_ticking:
            self._tour_ticking = True
            self._tour_t = time.time()
            CompositionTarget.Rendering += self._tour_frame

    def _tour_show_panel(self, panel):
        panel.IsHitTestVisible = True
        panel.Visibility = Visibility.Visible
        self._tween(panel, UIElement.OpacityProperty, 1.0, TOUR_FADE_MS)
        self._tween(panel.RenderTransform, ScaleTransform.ScaleXProperty, 1.0, TOUR_FADE_MS)
        self._tween(panel.RenderTransform, ScaleTransform.ScaleYProperty, 1.0, TOUR_FADE_MS)

    def _tour_hide_panel(self, panel, ms=TOUR_FADE_MS, scale=0.96):
        def hidden(s, e):
            if panel.Opacity < 0.05:
                panel.Visibility = Visibility.Collapsed

        self._tween(panel, UIElement.OpacityProperty, 0.0, ms, hidden)
        self._tween(panel.RenderTransform, ScaleTransform.ScaleXProperty, scale, ms)
        self._tween(panel.RenderTransform, ScaleTransform.ScaleYProperty, scale, ms)

    def _tour_hide_card(self):
        self._tween(self.TourCard, UIElement.OpacityProperty, 0.0, TOUR_FADE_MS)
        self.TourArrow.Visibility = Visibility.Collapsed

    def _tour_choose(self):
        self._tour = None
        self._tour_layer_on()                               # затемнення - один раз на весь тур
        self._tour_hide_card()
        if self.TourDone.Visibility == Visibility.Visible:
            self._tour_hide_panel(self.TourDone)
        chooser = self.TourChooser
        if chooser.Visibility == Visibility.Visible and chooser.IsHitTestVisible:
            return                                          # уже відкрите
        chooser.IsHitTestVisible = True
        chooser.Visibility = Visibility.Visible
        scale = chooser.RenderTransform
        for prop in (ScaleTransform.ScaleXProperty, ScaleTransform.ScaleYProperty):
            scale.BeginAnimation(prop, None)
        scale.ScaleX = scale.ScaleY = 1.0
        self._fly_to_dialog(self.TourButton, chooser, layer=self.TourCanvas, ms=TOUR_OPEN_MS)   # росте з «*»

    def TourIntro_Click(self, sender, args):
        self._tour_start(TOUR_INTRO_KIND)

    def TourAdvanced_Click(self, sender, args):
        self._tour_start(TOUR_ADV_KIND)

    def TourSkipAll_Click(self, sender, args):
        self._tour_end()

    def TourClose_Click(self, sender, args):
        self._tour_end()

    def TourDoneMore_Click(self, sender, args):
        self._tour_when_free(lambda: self._tour_start(TOUR_ADV_KIND))   # після вступного - одразу розширений

    def TourDoneClose_Click(self, sender, args):
        self._tour_when_free(self._tour_end)

    def _tour_when_free(self, action):
        job = getattr(self, "_tour_job", None)
        if job is None or job["done"]:
            action()
            return
        if job["then"] is None:
            self._tour_busy_start()
        job["then"] = action

    def _tour_busy_start(self):
        panel = self.TourDone
        frame = getattr(self, "_tour_busy_frame", None)
        if frame is None:
            frame = self._tour_busy_frame = Rectangle()
            frame.RadiusX = frame.RadiusY = 12.0
            frame.Stroke = self.FindResource("AccentBrush")
            frame.StrokeThickness = 1.5
            frame.IsHitTestVisible = False
            frame.HorizontalAlignment = HorizontalAlignment.Center
            frame.VerticalAlignment = VerticalAlignment.Center
            self.TourLayer.Children.Add(frame)
        w, h = panel.ActualWidth, panel.ActualHeight
        r, th = frame.RadiusX, frame.StrokeThickness
        length = (2 * (w - 2 * r) + 2 * (h - 2 * r) + 2 * math.pi * r) / th + 1.0
        frame.Width, frame.Height = w, h
        frame.StrokeDashArray = DoubleCollection([length, length])
        frame.BeginAnimation(Shape.StrokeDashOffsetProperty, None)
        frame.StrokeDashOffset = length
        frame.Visibility = Visibility.Visible
        _tween_at(frame, Shape.StrokeDashOffsetProperty, length * (1.0 - WRITE_FAKE_TO), TOUR_BUSY_FAKE_MS,
                  mode=EasingMode.EaseInOut)

    def _tour_busy_end(self, action):
        frame = self._tour_busy_frame

        def go(s, e):
            frame.Visibility = Visibility.Collapsed
            action()

        _tween_at(frame, Shape.StrokeDashOffsetProperty, 0.0, TOUR_BUSY_FINISH_MS, done=go)

    def TourDim_MouseDown(self, sender, args):
        args.Handled = True                                 # повз підсвічену ділянку - не клацаємо
        if self._tour is None:
            self._tour_end()                                # клік повз віконце - закрити

    def _tour_start(self, kind):
        chooser = self.TourChooser
        if chooser.Visibility == Visibility.Visible and not chooser.IsHitTestVisible:
            return                                          # перехід у тур уже йде - повторний клік ігноруємо
        groups = TOUR_INTRO if kind == TOUR_INTRO_KIND else TOUR_ADVANCED
        self._tour = {"kind": kind, "source": groups, "steps": tour_flatten(groups, self._tour_when),
                      "groups": len(groups), "i": 0, "done": set(), "skipped": set(), "ticks": {}}
        self._tour_layer_on()
        start = None
        for panel in (self.TourChooser, self.TourDone):     # вікно вибору стискається й гасне...
            if panel.Visibility == Visibility.Visible:
                if start is None and panel.Opacity > 0.05:
                    start = panel.TranslatePoint(Point(panel.ActualWidth / 2.0, panel.ActualHeight / 2.0),
                                                 self.TourCanvas)
                panel.IsHitTestVisible = False
                self._tour_hide_panel(panel, TOUR_EXIT_MS, TOUR_EXIT_SCALE)
        card = self.TourCard                                # ...а картка з'являється на його місці й летить до кроку
        card.Visibility = Visibility.Visible
        self._tour_card_pos = None
        self._tour_rect = None
        self._tour_seen = None
        self._tour_enter = (start.X, start.Y) if start is not None else None
        self._tween(card, UIElement.OpacityProperty, 1.0, TOUR_EXIT_MS)
        self._tour_view = self._tour_view_state()           # як було до туру - повернемо після меню «…»
        self._tour_go(0)

    def _tour_view_state(self):
        return {"walls": self._show["walls"], "empty": self._show["empty"], "filled": self._show["filled"],
                "details": self._details_on, "vertical": self._levels_vertical}

    def _tour_restore_view(self):
        view = getattr(self, "_tour_view", None)
        if not view:
            return
        for layer, chip in ((u"walls", self.WallsChip), (u"empty", self.EmptyChip), (u"filled", self.FilledChip)):
            if self._show[layer] != view[layer]:
                self._toggle_layer(chip, layer)
        if self._details_on != view["details"]:
            self._details_on = view["details"]
            self.DetailsButton.Tag = u"on" if self._details_on else None
            self._refresh_tag_labels()
            self._tags_update()
        if self._levels_vertical != view["vertical"]:
            self._levels_vertical = view["vertical"]
            if self.PlanCanvas.Width > 0:
                self._rebuild_plans(self.fit_plans)

    def _tour_close(self, step, done=None):
        background = False
        for what in step.get("close") or []:
            if what == u"ready":
                self._close_ready()
            elif what == u"tep" and self._tep_check:
                background = done is not None
                self._toggle_tep(done)                      # вимикає перевірку й згортає звіт
            elif what == u"view":
                self._tour_restore_view()
            elif what == u"help" and self._help_open:
                self._toggle_help(False)
            elif what == u"menu" and self._menu_open:
                self._close_menu()
            elif what == u"export" and self.ExportOverlay.Visibility == Visibility.Visible:
                self._close_export()
            elif what == u"picker":
                self.PickerPopup.IsOpen = False
            elif what == u"write":
                self._close_write_confirm()
        if done is not None and not background:
            done()

    def _tour_finish(self):
        t = self._tour
        if t is None:
            return
        self._tour = None                                   # далі - повне затемнення без вирізу
        self._tour_hide_card()
        step = t["steps"][t["i"]]
        job = self._tour_job = {"done": False, "then": None}

        def finished():
            if job["done"]:
                return
            job["done"] = True
            self._tour_clear_selection()
            if job["then"] is not None:                     # кнопку вже натиснули - рамка добігає, і далі
                self._tour_busy_end(job["then"])

        self._later(TOUR_FADE_MS + 50, lambda: self._tour_close(step, finished))   # віконце вже на екрані
        title, text = TOUR_DONE[t["kind"]]
        self.TourDoneTitle.Text = title
        self.TourDoneText.Text = text
        intro = t["kind"] == TOUR_INTRO_KIND
        self.TourDoneMore.Visibility = Visibility.Visible if intro else Visibility.Collapsed
        self.TourDoneClose.Content = TOUR_DONE_END if intro else TOUR_DONE_OK
        self.TourDoneClose.Style = self.FindResource("EmptyButtonOutline" if intro else "EmptyButton")
        self.TourDoneClose.Margin = Thickness(0, 8 if intro else 20, 0, 0)
        tick = self.TourDoneTick                            # галочка домальовується
        tick.BeginAnimation(Shape.StrokeDashOffsetProperty, None)
        tick.StrokeDashOffset = 20.0
        _tween_at(tick, Shape.StrokeDashOffsetProperty, 0.0, 450, delay=TOUR_FADE_MS)
        self._tour_show_panel(self.TourDone)

    def _tour_end(self):
        t = self._tour
        self._tour = None
        if t is not None:
            self._tour_close(t["steps"][t["i"]])
            self._tour_clear_selection()
        layer = self.TourLayer

        def hidden(s, e):
            if self._tour is None and layer.Opacity < 0.05:
                layer.Visibility = Visibility.Collapsed
                self.TourChooser.Visibility = Visibility.Collapsed
                self.TourDone.Visibility = Visibility.Collapsed
                self.TourCard.Opacity = 0.0
                self._tour_rect = None
                if self._tour_ticking:
                    self._tour_ticking = False
                    CompositionTarget.Rendering -= self._tour_frame

        self._tween(layer, UIElement.OpacityProperty, 0.0, TOUR_FADE_MS, hidden)

    def _tour_clear_selection(self):
        if self._selected:
            self._set_selection([])

    def _tour_step(self):
        t = self._tour
        return t["steps"][t["i"]] if t else None

    def _tour_needs_action(self, step):
        return bool(step.get("wait") or step.get("tasks"))

    def _tour_satisfied(self, step):
        if step.get("done_if") == u"link_drawn" and self._link_in(self._drawn_files):
            return True
        if step.get("tasks"):
            return False
        wait = step.get("wait")
        if wait == u"plans":
            return self.PlanCanvas.Width > 0
        if wait == u"select":
            return bool(self._selected)
        if wait == u"applied":
            return self.PlanCanvas.Width > 0 and not self.ApplyButton.IsEnabled
        if wait == u"tep_on":
            return self._tep_check
        if wait == u"ready_open":
            return self._ready_open
        if wait == u"menu":
            return self._menu_open
        if wait == u"isolate":
            return self._isolated
        if wait == u"export":
            return self.ExportOverlay.Visibility == Visibility.Visible
        return False

    def _tour_go(self, i, by_click=False):
        t = self._tour
        if t is None:
            return
        first = self._tour_rect is None                     # тур щойно почався - картка вже летить сама
        old = t["steps"][t["i"]]
        t["i"] = i
        if old["group"] != t["steps"][i]["group"]:
            self._tour_close(old)  # вийшли з групи - згорнути її панелі
        self._tour_rebuild()  # умовні кроки - за тим, що є зараз
        i = t["i"]
        if self._tour_satisfied(t["steps"][i]):
            t["done"].add(i)
            t["skipped"].discard(i)
        self._tour_pretick(i)
        if first or not motion_on():
            self._tour_fill()
            return
        moving = self._tour_keys()[0] != getattr(self, "_tour_seen_key", None)
        self._tour_fill_text()                              # текст - одразу, без анімації
        self._tour_steps_list(slide=not by_click, ms=TOUR_MOVE_MS if moving else TOUR_PLATE_MS)   # разом із карткою

    def _tour_refill_later(self, i):
        t = self._tour

        def refill():
            if self._tour is t and t["i"] == i:
                self._tour_fill()

        self._later(TOUR_DONE_DELAY_MS, refill)

    def _tour_when(self, step):
        when = step.get("when")
        if not when:
            return True
        links = bool(self.model) and any(e["is_link"] for e in self.model["entries"])
        if when == u"links":
            return links
        if when == u"nolinks":
            return not links
        if when == u"export_multi":
            if self.ExportOverlay.Visibility == Visibility.Visible:
                return len(self._exp_order) > 1
            return bool(self.model) and len(self._enabled_items("files")) > 1
        return True

    def _tour_rebuild(self):
        t = self._tour
        old = t["steps"]
        key = lambda s: (s["group"], s["title"])
        steps = tour_flatten(t["source"], self._tour_when)
        if [key(s) for s in steps] == [key(s) for s in old]:
            return
        index = dict((key(s), n) for n, s in enumerate(steps))

        def remap(ids):
            return set(index[key(old[k])] for k in ids if key(old[k]) in index)

        t["done"] = remap(t["done"])
        t["skipped"] = remap(t["skipped"])
        t["ticks"] = dict((index[key(old[k])], v) for k, v in t["ticks"].items() if key(old[k]) in index)
        t["i"] = index.get(key(old[t["i"]]), min(t["i"], len(steps) - 1))
        t["steps"] = steps

    def _link_in(self, keys):
        return bool(self.model) and any(k is not None and self.model["entries"][k]["is_link"] for k in keys)

    def _tour_pretick(self, i):
        t = self._tour
        keys = [k for k, label in t["steps"][i].get("tasks") or []]
        if u"link_ticked" in keys and self._link_in(self.checked_keys("files")):
            t["ticks"].setdefault(i, set()).add(u"link_ticked")

    def TourBack_Click(self, sender, args):
        t = self._tour
        if t and t["i"] > 0:
            self._tour_go(t["i"] - 1)

    def TourNext_Click(self, sender, args):
        t = self._tour
        if t is None:
            return
        i = t["i"]
        if self._tour_needs_action(t["steps"][i]) and i not in t["done"]:
            t["skipped"].add(i)                             # дію не виконали - крок пропущено
        else:
            t["done"].add(i)
        self._tour_next(i)

    def _tour_next(self, i):
        t = self._tour
        if i + 1 < len(t["steps"]):
            self._tour_go(i + 1)
        else:
            self._tour_finish()

    def _tour_event(self, name):
        t = self._tour
        if t is None:
            return
        i = t["i"]
        step = t["steps"][i]
        if i in t["done"]:
            return
        tasks = step.get("tasks")
        if tasks:
            keys = [key for key, label in tasks]
            ticks = t["ticks"].setdefault(i, set())
            if name not in keys or name in ticks:
                return
            if step.get("ordered") and any(k not in ticks for k in keys[:keys.index(name)]):
                return                                      # дії - по черзі: спершу попередня
            ticks.add(name)
            if len(ticks) < len(keys):
                self._tour_refill_later(i)
                return
        elif step.get("wait") != name:
            return
        t["done"].add(i)                                    # далі - лише кнопкою «Далі»
        t["skipped"].discard(i)
        self._tour_refill_later(i)

    def _tour_fill(self):
        self._tour_fill_text()
        self._tour_steps_list()

    def _tour_fill_text(self):
        t = self._tour
        i = t["i"]
        step = t["steps"][i]
        last = i == len(t["steps"]) - 1
        done = i in t["done"]
        self.TourCount.Text = TOUR_STEP_OF.format(step["num"], t["groups"])
        self.TourTitle.Text = step.get("do") or step["title"]     # назва - лише зліва, тут - що зробити
        self.TourText.Text = step["text"]
        self._tour_tasks(step, t["ticks"].get(i, set()), done)
        hint = self.TourHint
        hint.Visibility = Visibility.Collapsed              # що зробити - вже в заголовку
        if self._tour_needs_action(step) and done:
            hint.Text = TOUR_HINT_NEXT
            hint.Foreground = self._tone_brush(TOUR_GREEN)
            hint.Visibility = Visibility.Visible
        elif self._tour_needs_action(step) and i in t["skipped"]:
            hint.Text = TOUR_HINT_SKIP
            hint.Foreground = self._tone_brush(TOUR_MUTED)
            hint.Visibility = Visibility.Visible
        self.TourBack.IsEnabled = i > 0
        self.TourBack.Opacity = 1.0 if i > 0 else 0.4
        waiting = self._tour_needs_action(step) and not done
        nxt = self.TourNext
        nxt.Content = TOUR_SKIP if waiting else (TOUR_FINISH if last else TOUR_NEXT)
        nxt.Style = self.FindResource("EmptyButtonOutline" if waiting else "EmptyButton")

    def _tour_tasks(self, step, ticks, done):
        panel = self.TourTasks
        panel.Children.Clear()
        tasks = step.get("tasks") or []
        panel.Visibility = Visibility.Visible if tasks else Visibility.Collapsed
        if not tasks:
            return
        oks = [done or key in ticks for key, label in tasks]
        frac = sum(oks) / float(len(tasks))
        i = self._tour["i"]
        prev = getattr(self, "_tour_task_frac", None)
        start = prev[1] if prev is not None and prev[0] == i else frac
        self._tour_task_frac = (i, frac)

        head = DockPanel()                                  # «1/3» і шкала прогресу
        head.Margin = Thickness(0, 4, 0, 8)
        count = TextBlock()
        count.Text = u"{}/{}".format(sum(oks), len(tasks))
        count.FontSize = 11
        count.FontWeight = FontWeights.SemiBold
        count.Foreground = self._tone_brush(u"#E6E6EA")
        count.Margin = Thickness(0, 0, 10, 0)
        count.VerticalAlignment = VerticalAlignment.Center
        DockPanel.SetDock(count, Dock.Left)
        head.Children.Add(count)
        track = WpfGrid()
        track.Height = TOUR_TASK_BAR_PX
        track.VerticalAlignment = VerticalAlignment.Center
        radius = CornerRadius(TOUR_TASK_BAR_PX / 2.0)
        back = Border()
        back.CornerRadius = radius
        back.Background = self._tone_brush(TOUR_LINE)
        track.Children.Add(back)
        fill = Border()
        fill.CornerRadius = radius
        fill.Background = self._tone_brush(TOUR_GREEN)
        fill.RenderTransformOrigin = Point(0.0, 0.5)
        fill.RenderTransform = ScaleTransform(start, 1.0)
        track.Children.Add(fill)
        head.Children.Add(track)
        panel.Children.Add(head)
        if start != frac:
            self._tween(fill.RenderTransform, ScaleTransform.ScaleXProperty, frac, TOUR_TASK_BAR_MS)

        current = None
        for (key, label), ok in zip(tasks, oks):            # кожна дія - окрема картка
            now = not ok and current is None
            if now:
                current = key
            row = Border()
            row.CornerRadius = CornerRadius(8)
            row.BorderThickness = Thickness(1)
            row.BorderBrush = self._tone_brush(TOUR_ORANGE if now else TOUR_LINE)
            row.Background = self._tone_brush(u"#1F1F23")
            row.Padding = Thickness(10, 8, 10, 8)
            row.Margin = Thickness(0, 0, 0, 6)
            line = DockPanel()
            icon = self._tour_indicator(ok, False, now)
            icon.VerticalAlignment = VerticalAlignment.Top
            icon.Margin = Thickness(0, 1, 8, 0)
            DockPanel.SetDock(icon, Dock.Left)
            line.Children.Add(icon)
            text = TextBlock()
            text.Text = label
            text.FontSize = 11
            text.TextWrapping = TextWrapping.Wrap
            text.VerticalAlignment = VerticalAlignment.Center
            text.Foreground = self._tone_brush(u"#878787" if ok else (u"#FFFFFF" if now else u"#E6E6EA"))
            if ok:
                text.TextDecorations = TextDecorations.Strikethrough   # виконано - закреслено
            line.Children.Add(text)
            row.Child = line
            panel.Children.Add(row)

    def _tour_steps_list(self, slide=False, ms=TOUR_PLATE_MS):
        t = self._tour
        steps = t["steps"]
        panel = self.TourSteps
        panel.Children.Clear()
        self._tour_active_row = None
        current = None
        n = 0
        while n < len(steps):
            size = steps[n]["group_size"]
            idxs = list(range(n, n + size))
            if size == 1:
                row = self._tour_row(u"{}. {}".format(steps[n]["num"], steps[n]["title"]), idxs, n, False)
                panel.Children.Add(row)
                if t["i"] == n:
                    current = row
            else:
                target = next((k for k in idxs if k not in t["done"]), n)
                panel.Children.Add(self._tour_row(u"{}. {}".format(steps[n]["group"] + 1, steps[n]["group_title"]),
                                                  idxs, target, False, head=True))
                for k in idxs:
                    row = self._tour_row(u"{} {}".format(steps[k]["num"], steps[k]["title"]), [k], k, True)
                    panel.Children.Add(row)
                    if t["i"] == k:
                        current = row
            n += size
        if current is not None:
            row, accent = self._tour_active_row, self._tour_active_accent

            def place():
                current.BringIntoView()
                if self._tour_active_row is row and row is not None:
                    self._tour_place_plate(row, accent, slide, ms)

            self.Dispatcher.BeginInvoke(DispatcherPriority.Loaded, Action(place))

    def _tour_plate(self):
        host = getattr(self, "_tour_plate_host", None)
        if host is None:
            scroll = self.TourSteps.Parent
            scroll.Content = None
            grid = WpfGrid()
            canvas = Canvas()
            canvas.IsHitTestVisible = False
            plate = Border()
            plate.CornerRadius = CornerRadius(6)
            plate.Background = self._tone_brush(u"#14FFFFFF")
            plate.Visibility = Visibility.Collapsed
            bar = Border()  # смужка зліва, як у степера
            bar.Width = 2
            bar.Height = 16
            bar.CornerRadius = CornerRadius(0, 2, 2, 0)
            bar.HorizontalAlignment = HorizontalAlignment.Left
            bar.VerticalAlignment = VerticalAlignment.Center
            plate.Child = bar
            canvas.Children.Add(plate)
            grid.Children.Add(canvas)
            grid.Children.Add(self.TourSteps)
            scroll.Content = grid
            host = self._tour_plate_host = (grid, plate, bar)
        return host

    def _tour_place_plate(self, row, accent, slide, ms=TOUR_PLATE_MS):
        grid, plate, bar = self._tour_plate()
        bar.Background = self._tone_brush(accent)
        p = row.TranslatePoint(Point(0, 0), grid)
        box = (p.X, p.Y, row.ActualWidth, row.ActualHeight)
        props = (Canvas.LeftProperty, Canvas.TopProperty, FrameworkElement.WidthProperty,
                 FrameworkElement.HeightProperty)
        if slide and plate.Visibility == Visibility.Visible and motion_on():
            for prop, to in zip(props, box):
                _tween_at(plate, prop, to, ms, mode=EasingMode.EaseInOut)
            return
        for prop in props:
            plate.BeginAnimation(prop, None)
        _place_box(plate, box)
        plate.Visibility = Visibility.Visible

    def _tour_row(self, text, idxs, go_to, sub, head=False):
        t = self._tour
        done = all(k in t["done"] for k in idxs)
        skipped = not done and all(k in t["done"] or k in t["skipped"] for k in idxs)
        inside = t["i"] in idxs
        active = inside and not head                        # підсвітка - лише в самого кроку
        accent = TOUR_GREEN if done else TOUR_ORANGE        # пройдений - зелений, навіть якщо він поточний
        row = Border()
        row.CornerRadius = CornerRadius(6)
        row.Padding = Thickness(8, 6, 6, 6)
        row.MinHeight = 30
        row.Margin = Thickness(6 if sub else 0, 0, 0, 2)
        row.Cursor = Cursors.Hand
        row.Background = self._tone_brush(u"#00000000")   # поточний - під ним плашка (_tour_plate)
        if active:
            self._tour_active_row = row
            self._tour_active_accent = accent
        grid = WpfGrid()
        dock = DockPanel()
        icon = self._tour_indicator(done, skipped, active)
        icon.VerticalAlignment = VerticalAlignment.Top
        icon.Margin = Thickness(0, 1, 8, 0)
        DockPanel.SetDock(icon, Dock.Left)
        dock.Children.Add(icon)
        label = TextBlock()
        label.Text = text
        label.FontSize = 11
        label.TextWrapping = TextWrapping.Wrap              # довга назва - у два рядки, без «…»
        label.VerticalAlignment = VerticalAlignment.Center
        label.Foreground = self._tone_brush(accent if inside else (u"#E6E6EA" if done else u"#878787"))
        dock.Children.Add(label)
        grid.Children.Add(dock)
        row.Child = grid
        row.MouseLeftButtonUp += lambda s, e: self._tour_go(go_to, by_click=True)
        if not sub:
            return row
        holder = WpfGrid()                                  # підкрок: напрямна лінія зліва, зелена - пройдено
        holder.Margin = Thickness(TOUR_GUIDE_X, 0, 0, 0)    # лінія - під центром кружечка групи
        line = Border()
        line.Width = 1
        line.HorizontalAlignment = HorizontalAlignment.Left
        line.Background = self._tone_brush(TOUR_GREEN if done else (TOUR_ORANGE if inside else TOUR_LINE))
        holder.Children.Add(line)
        holder.Children.Add(row)
        return holder

    def _tour_indicator(self, done, skipped, current):
        box = Canvas()
        box.Width = box.Height = 14
        box.VerticalAlignment = VerticalAlignment.Center
        ring = WpfEllipse()
        ring.Width = ring.Height = 12
        Canvas.SetLeft(ring, 1)
        Canvas.SetTop(ring, 1)
        ring.StrokeThickness = 1.2
        box.Children.Add(ring)
        if done or skipped:
            color = TOUR_GREEN if done else TOUR_MUTED
            ring.Stroke = self._tone_brush(color)
            ring.Fill = self._tone_brush(u"#1A4ADE80" if done else u"#00000000")
            tick = WpfPath()
            tick.Data = WpfGeometry.Parse(u"M4.3,7.2 L6.2,9 L9.8,5.2")
            tick.Stroke = self._tone_brush(color)
            tick.StrokeThickness = 1.3
            tick.StrokeStartLineCap = tick.StrokeEndLineCap = PenLineCap.Round
            tick.StrokeLineJoin = PenLineJoin.Round
            box.Children.Add(tick)
            return box
        ring.Stroke = self._tone_brush(TOUR_MUTED)
        ring.StrokeDashArray = DoubleCollection([2.0, 1.4])
        if current:                                         # помаранчева дуга, що крутиться
            arc = WpfPath()
            arc.Data = WpfGeometry.Parse(u"M7,1 A6,6 0 0 1 12.6,9.1")
            arc.Stroke = self._tone_brush(TOUR_ORANGE)
            arc.StrokeThickness = 1.4
            arc.StrokeStartLineCap = arc.StrokeEndLineCap = PenLineCap.Round
            spin = RotateTransform(0.0, 7.0, 7.0)
            arc.RenderTransform = spin
            if motion_on():
                run = DoubleAnimation(0.0, 360.0, Duration(TimeSpan.FromMilliseconds(TOUR_SPIN_MS)))
                run.RepeatBehavior = RepeatBehavior.Forever
                spin.BeginAnimation(RotateTransform.AngleProperty, run)
            box.Children.Add(arc)
        return box

    def _tour_elements(self, key):
        if u"+" in key:
            els = []
            for part in key.split(u"+"):
                els.extend(self._tour_elements(part))
            return els
        visible = lambda el: el.Visibility == Visibility.Visible
        exporting = visible(self.ExportOverlay)
        if key.startswith(u"chip:"):                        # пункт меню «…»: меню закрите - сама кнопка «…»
            return [getattr(self, key[5:])] if self._menu_open else [self.MenuButton]
        if key == u"left":
            return [self.LeftPanel]
        if key == u"canvas":                                # усе полотно
            return [self.PlanViewport]
        if key == u"tools":
            return [self.ToolsPanel]
        if key == u"info":
            return [self.InfoPanel]
        if key == u"layout":                                # сама розкладка: плани, назви поверхів і параметрів
            return self._tour_layout_elements()
        if key == u"card":
            return [self.DetailPanel] if visible(self.DetailPanel) else []
        if key == u"toast":
            card = self._toast_card
            return [card] if card is not None else [self.PlanCanvas]
        if key == u"check":                                 # поки вантажиться - сама картка «Розкладаємо…»
            if visible(self.LoadingCard) or self._layout_run is not None or self.PlanCanvas.Width > 0:
                return self._tour_layout_elements()         # плашка → межа розкладки, без стрибків
            return [self.CheckHostButton] if visible(self.EmptyState) else [self.ApplyButton]
        if key == u"plans":
            return [self.PlanViewport]
        if key == u"detail":
            return [self.DetailTable] if visible(self.DetailPanel) else [self.DetailDot]
        if key == u"write":
            return [self.WriteDialog] if visible(self.WriteOverlay) else [self.WriteButton]
        if key == u"tep":
            return [self.TepCheckButton]
        if key == u"ready":
            return [self.TepCheckButton, self.ReadyContent] if self._ready_open else [self.TepCheckButton]
        if key == u"files":
            return [self.FilesToggle, self.FilesBody]
        if key == u"params_list":
            return [self.ParamsList]
        if key == u"params_all":
            return [self.ParamsToggle, self.chk_AllParams]
        if key == u"add_param":
            return [self.AddParamButton]
        if key == u"schemes":
            return [self.SchemesToggle, self.SchemesBody]
        if key == u"apply":
            return [self.ApplyButton]
        if key == u"help":
            els = [self.HelpButton, self.TourButton, self.DetailDot]
            return els + [self.HelpPanel] if self._help_open else els
        if key == u"menu":
            return [self.MenuButton, self.MenuChips] if self._menu_open else [self.MenuButton]
        if key == u"refresh":
            return [self.RefreshButton]
        if key == u"pdf":
            return [self.PdfButton]
        if key == u"export":                                # кнопка летить у вікно - підсвітка разом із нею
            ghost = getattr(self, "_fly_ghost", None)
            if ghost is not None:
                return [ghost]
            return [self.ExportDialog] if exporting else [self.PdfButton]
        if key == u"export_mode":
            return [self.ExportModeBlock] if exporting else [self.PdfButton]
        if key == u"export_cards":
            return [self.ExportCards] if exporting else [self.PdfButton]
        if key == u"export_format":
            return ([self.ExportFormatButton, self.ExpOrient, self.ExportWidthBox, self.ExportHeightBox]
                    if exporting else [self.PdfButton])
        if key == u"export_save":
            return [self.ExportPathBox, self.ExportNames, self.ExportRunButton] if exporting else [self.PdfButton]
        return []

    def _tour_layout_elements(self):
        run = self._layout_run
        if run is not None and run["mode"] == "grow":
            card = getattr(self, "_grow_card", None)
            if card is not None:
                return [card]
            if self.LoadingCard.Visibility == Visibility.Visible:
                return [self.LoadingCard]
        elif run is None and self.LoadingCard.Visibility == Visibility.Visible:
            return [self.LoadingCard]                       # дані ще збираються
        return [self.PlanCanvas] if self.PlanCanvas.Width > 0 else [self.PlanViewport]

    def _tour_keys(self):
        t = self._tour
        step = self._tour_step()
        if step is None:
            return None, None
        done = t["i"] in t["done"]
        target = step.get("target_done") if done and step.get("target_done") else step["target"]
        accent = step.get("accent_done") if done and step.get("accent_done") else step.get("accent")
        return target, accent

    def _tour_target(self):
        return self._tour_box(self._tour_keys()[0])

    def _tour_accent(self):
        return self._tour_box(self._tour_keys()[1])

    def _tour_box(self, key):
        if not key:
            return None
        layer = self.TourLayer
        box = None                                          # (лівий, верхній, правий, нижній)
        for el in self._tour_elements(key):
            if not el.IsVisible or el.ActualWidth <= 0 or el.ActualHeight <= 0:
                continue
            r = el.TransformToVisual(layer).TransformBounds(Rect(0, 0, el.ActualWidth, el.ActualHeight))
            edges = (r.Left, r.Top, r.Right, r.Bottom)
            box = edges if box is None else (min(box[0], edges[0]), min(box[1], edges[1]),
                                             max(box[2], edges[2]), max(box[3], edges[3]))
        if box is None:
            return None
        pad = TOUR_HOLE_PAD
        edge = pad + 2.0                                    # розкладка більша за вікно - рамка по краю вікна
        left, top = max(box[0], edge), max(box[1], edge)
        right = min(box[2], layer.ActualWidth - edge)
        bottom = min(box[3], layer.ActualHeight - edge)
        if right <= left or bottom <= top:
            return None
        return Rect(left - pad, top - pad, right - left + 2 * pad, bottom - top + 2 * pad)

    def _tour_place(self, hole, side, cw, ch, w, h):
        cx = hole.X + hole.Width / 2.0
        cy = hole.Y + hole.Height / 2.0
        clamp = lambda v, lo, hi: max(lo, min(hi, v))
        spots = {
            u"bottom": (cx - cw / 2.0, hole.Bottom + TOUR_GAP),
            u"top":    (cx - cw / 2.0, hole.Top - TOUR_GAP - ch),
            u"right":  (hole.Right + TOUR_GAP, cy - ch / 2.0),
            u"left":   (hole.Left - TOUR_GAP - cw, cy - ch / 2.0),
        }
        def fits(x, y, s):
            if s in (u"top", u"bottom"):
                return TOUR_EDGE <= y and y + ch <= h - TOUR_EDGE
            return TOUR_EDGE <= x and x + cw <= w - TOUR_EDGE

        if not side.startswith(u"inside"):
            for s in [side] + [k for k in (u"bottom", u"top", u"right", u"left") if k != side]:
                x, y = spots[s]
                if fits(x, y, s):
                    return (clamp(x, TOUR_EDGE, w - cw - TOUR_EDGE), clamp(y, TOUR_EDGE, h - ch - TOUR_EDGE), s)
        if side == u"inside-left":
            x, y = hole.Left + TOUR_GAP, hole.Bottom - TOUR_GAP - ch
        else:
            x, y = cx - cw / 2.0, hole.Bottom - TOUR_GAP - ch
        return (clamp(x, TOUR_EDGE, w - cw - TOUR_EDGE), clamp(y, TOUR_EDGE, h - ch - TOUR_EDGE), None)

    def _tour_follow(self, cur, target, k):
        goal = (target.X, target.Y, target.Width, target.Height)
        return goal if cur is None else tuple(a + (b - a) * k for a, b in zip(cur, goal))

    def _tour_frame(self, sender, args):
        layer = self.TourLayer
        w, h = layer.ActualWidth, layer.ActualHeight
        if w <= 0 or h <= 0:
            return
        now = time.time()
        dt = max(0.0, now - self._tour_t)
        self._tour_t = now
        k = 1.0 - math.exp(-dt * 1000.0 / TOUR_TAU_MS) if motion_on() else 1.0
        full = RectangleGeometry(Rect(0, 0, w, h), TOUR_WIN_RADIUS, TOUR_WIN_RADIUS)
        target = self._tour_target() if self._tour is not None else None
        if target is None:
            if self._tour_sig != (w, h):
                self.TourDim.Data = full
                self.TourRing.Data = None
                self._tour_sig = (w, h)
            self._tour_rect = None
            self._tour_acc = None
            return
        key = (self._tour["i"], self._tour_keys()[0])
        if key != getattr(self, "_tour_seen", None):        # інший крок або результат дії - переліт
            enter = getattr(self, "_tour_enter", None)
            if self._tour_rect is not None and motion_on():
                self._tour_move = {"t0": now, "rect": self._tour_rect, "pos": self._tour_card_pos,
                                   "ms": TOUR_MOVE_MS}
            elif enter is not None and motion_on():         # вхід у тур: картка - з місця вікна вибору,
                card = self.TourCard                        # виріз розкривається з центру цілі
                cw = card.ActualWidth or card.Width
                ch = max(card.ActualHeight, card.MinHeight)
                self._tour_move = {"t0": now, "pos": (enter[0] - cw / 2.0, enter[1] - ch / 2.0), "ms": TOUR_ENTER_MS,
                                   "rect": (target.X + target.Width / 2.0, target.Y + target.Height / 2.0, 0.0, 0.0)}
            self._tour_enter = None
            self._tour_seen = key
            self._tour_seen_key = key[1]
        move = getattr(self, "_tour_move", None)
        e = 1.0
        if move is not None:
            p = min(1.0, (now - move["t0"]) * 1000.0 / move["ms"])
            e = 4.0 * p ** 3 if p < 0.5 else 1.0 - (2.0 - 2.0 * p) ** 3 / 2.0   # ease-in-out
            if p >= 1.0:
                self._tour_move = None
            goal = (target.X, target.Y, target.Width, target.Height)
            cur = tuple(a + (b - a) * e for a, b in zip(move["rect"], goal))
        else:
            cur = self._tour_follow(self._tour_rect, target, k)   # ціль рухається (плашка росте) - стежимо
        accent = self._tour_accent()
        acc = None
        if accent is not None:                              # акцент виростає з центру своєї кнопки
            start = getattr(self, "_tour_acc", None) or (accent.X + accent.Width / 2.0,
                                                         accent.Y + accent.Height / 2.0, 0.0, 0.0)
            acc = self._tour_follow(start, accent, k)
        self._tour_acc = acc
        sig = tuple(round(v, 1) for v in cur + (acc or ())) + (round(w), round(h))
        settled = sig == self._tour_sig
        self._tour_rect = cur
        self._tour_sig = sig
        hole_rect = Rect(cur[0], cur[1], max(0.0, cur[2]), max(0.0, cur[3]))
        if not settled:                                     # стоїть на місці - не перемальовуємо
            hole = RectangleGeometry(hole_rect, TOUR_HOLE_RADIUS, TOUR_HOLE_RADIUS)
            if acc is not None:
                ring = RectangleGeometry(Rect(acc[0], acc[1], max(0.0, acc[2]), max(0.0, acc[3])),
                                         TOUR_HOLE_RADIUS, TOUR_HOLE_RADIUS)
                hole = WpfGeometry.Combine(hole, ring, GeometryCombineMode.Union, None)
            self.TourDim.Data = WpfGeometry.Combine(full, hole, GeometryCombineMode.Exclude, None)
            self.TourRing.Data = hole
        card = self.TourCard
        cw, ch = card.ActualWidth, card.ActualHeight
        if cw <= 0:
            return
        x, y, side = self._tour_place(hole_rect, self._tour_step()["side"], cw, ch, w, h)
        pos = self._tour_card_pos
        if move is not None and move["pos"] is not None:
            pos = (move["pos"][0] + (x - move["pos"][0]) * e, move["pos"][1] + (y - move["pos"][1]) * e)
        else:
            pos = (x, y) if pos is None else (pos[0] + (x - pos[0]) * k, pos[1] + (y - pos[1]) * k)
        self._tour_card_pos = pos
        Canvas.SetLeft(card, pos[0])
        Canvas.SetTop(card, pos[1])
        self._tour_arrow(side, pos[0], pos[1], cw, ch, hole_rect)

    def _tour_arrow(self, side, x, y, cw, ch, hole):
        arrow = self.TourArrow
        if side is None:
            arrow.Visibility = Visibility.Collapsed
            return
        arrow.Visibility = Visibility.Visible
        ax = max(x + 18, min(x + cw - 18, hole.X + hole.Width / 2.0))
        ay = max(y + 18, min(y + ch - 18, hole.Y + hole.Height / 2.0))
        shapes = {
            u"bottom": (u"M0,7 L7,0 L14,7", ax - 7, y - 6),
            u"top": (u"M0,0 L7,7 L14,0", ax - 7, y + ch - 1),
            u"right": (u"M7,0 L0,7 L7,14", x - 6, ay - 7),
            u"left": (u"M0,0 L7,7 L0,14", x + cw - 1, ay - 7),
        }
        data, left, top = shapes[side]
        if arrow.Tag != side:
            arrow.Data = WpfGeometry.Parse(data)
            arrow.Tag = side
        Canvas.SetLeft(arrow, left)
        Canvas.SetTop(arrow, top)

    # ── Експорт PDF ─────────────────────────────────────────────

    # ── експорт PDF: вікно ──────────────────────────────────────
    def PdfButton_Click(self, sender, args):
        if self.model is None or self._exp_busy or self._exp_preparing or self._refreshing:
            return
        self._tip_hide()
        if self._exp_cache is not None:                    # нічого не змінилось - відкриваємо одразу
            self._open_export(self._exp_cache)
            return
        self._exp_preparing = True
        version = self._exp_version
        self.PdfButton.Tag = u"on"
        self.InfoText.Text = EXPORT_PREPARING
        self.RefreshDots.Visibility = Visibility.Visible
        cache = {"order": [], "layouts": {}, "bitmaps": {}}

        def finish():
            self._exp_preparing = False
            self.PdfButton.Tag = None
            self.RefreshDots.Visibility = Visibility.Collapsed
            self._refresh_info()

        def done():
            finish()
            if self._exp_version == version:               # поки готували, плани не змінювались
                self._exp_cache = cache
            self._open_export(cache)

        def fail(ex):
            finish()
            MessageBox.Show(EXPORT_FAIL.format(ex), u"Перевірка ТЕП")

        self._run_steps(self._export_prepare_steps(cache), done, fail)

    def _export_prepare_steps(self, cache):
        for item in self._enabled_items("files"):
            index = item.Key
            out = {}
            for _ in self._export_layout_steps(index, out):
                yield
            layout = out.get("layout")
            if layout is None:
                continue
            cache["order"].append(index)
            cache["layouts"][index] = layout
            size = self._preview_size()
            cache["bitmaps"][(index, round(size[0], 1), round(size[1], 1))] = \
                self._preview_bitmap(layout, size)
            yield

    def _open_export(self, cache):
        self._tour_event(u"export")
        token = self._exp_token = object()
        self._exp_order = list(cache["order"])
        self._exp_layouts = cache["layouts"]
        self._exp_bitmaps = cache["bitmaps"]
        self._exp_selected = set()
        self._exp_touched = set()
        self._exp_cards = {}
        self.ExportCards.Children.Clear()
        for index in self._exp_order:
            self._add_export_card(index)
            self._render_card(index)
        if self._exp_folder is None:
            self.ExportPath.Text = u""
        self._exp_names = {}
        self._exp_name_keys = None
        self._sync_export_ui(animate=False)
        self._fit_export_dialog()
        self._show_backdrop()

        for i, index in enumerate(self._exp_order):
            def pick(index=index):
                if (self._exp_token is token and index not in self._exp_selected
                        and index not in self._exp_touched):
                    self._exp_selected.add(index)
                    self._style_card(index)
                    self._update_export_status()
            self._later(EXPORT_OPEN_DELAY_MS + i * EXPORT_STAGGER_MS, pick)

    def _backdrop_bitmap(self, body):
        root = self.Content                                  # корінь вікна: у нього немає зсуву
        src = PresentationSource.FromVisual(self)
        k = src.CompositionTarget.TransformToDevice.M11 if src is not None else 1.0
        full_w = max(1, int(round(root.ActualWidth * k)))
        full_h = max(1, int(round(root.ActualHeight * k)))
        full = RenderTargetBitmap(full_w, full_h, 96.0 * k, 96.0 * k, PixelFormats.Pbgra32)
        full.Render(root)
        off = body.TranslatePoint(Point(0, 0), root)
        x = min(max(0, int(round(off.X * k))), full_w - 1)
        y = min(max(0, int(round(off.Y * k))), full_h - 1)
        cw = max(1, min(int(round(body.ActualWidth * k)), full_w - x))
        ch = max(1, min(int(round(body.ActualHeight * k)), full_h - y))
        bitmap = CroppedBitmap(full, Int32Rect(x, y, cw, ch))
        bitmap.Freeze()
        return bitmap

    def _show_backdrop(self):
        overlay = self.ExportOverlay
        self.PdfButton.Opacity = 0.0                        # на знімку кнопки вже немає - вона «полетіла»
        self.ExportBackdrop.Source = self._backdrop_bitmap(overlay.Parent)
        overlay.BeginAnimation(UIElement.OpacityProperty, None)
        overlay.Opacity = 1.0
        overlay.Visibility = Visibility.Visible
        self.PlanViewport.Visibility = Visibility.Hidden    # знімок уже закриває план
        blur = self.ExportBackdrop.Effect
        blur.BeginAnimation(BlurEffect.RadiusProperty, None)
        blur.Radius = 0.0
        self._tween(blur, BlurEffect.RadiusProperty, EXPORT_BLUR_PX, MENU_ANIM_MS)
        self._tween(self.ExportDim, UIElement.OpacityProperty, 1.0, MENU_ANIM_MS)
        self._fly_to_dialog(self.PdfButton, self.ExportDialog, PDF_ICON)

    def _fly_to_dialog(self, button, dialog, icon=None, layer=None, ms=EXPORT_FLY_MS):
        layer = layer or self.FlyLayer
        dialog.BeginAnimation(UIElement.OpacityProperty, None)
        dialog.Opacity = 0.0
        self.UpdateLayout()                                 # щоб знати, де стане вікно
        start = button.TranslatePoint(Point(0.0, 0.0), layer)
        end = dialog.TranslatePoint(Point(0.0, 0.0), layer)
        sw, sh = button.ActualWidth, button.ActualHeight
        ew, eh = dialog.ActualWidth, dialog.ActualHeight
        if ew <= 0 or eh <= 0 or sw <= 0 or not motion_on():
            _tween_at(dialog, UIElement.OpacityProperty, 1.0, MENU_ANIM_MS)
            return
        ghost = WpfGrid()
        ghost.Width, ghost.Height = sw, sh
        Canvas.SetLeft(ghost, start.X)
        Canvas.SetTop(ghost, start.Y)
        box = Rectangle()
        box.RadiusX = box.RadiusY = 4.0                     # як у кнопки
        box.Stroke = self._tone_brush(u"#55555A")
        box.StrokeThickness = 1
        fill = SolidColorBrush(ColorConverter.ConvertFromString(u"#CC181818"))   # скло кнопки
        box.Fill = fill
        ghost.Children.Add(box)
        holder = None
        if icon:
            path = WpfPath()
            path.Data = WpfGeometry.Parse(icon)
            path.Stroke = self._tone_brush(u"#A8A8B0")
            path.StrokeThickness = 1
            path.StrokeStartLineCap = path.StrokeEndLineCap = PenLineCap.Round
            path.StrokeLineJoin = PenLineJoin.Round
            holder = Canvas()
            holder.Width = holder.Height = 12
            fit_icon(holder, 12.0)                          # як іконка на кнопці
            holder.HorizontalAlignment = HorizontalAlignment.Center
            holder.VerticalAlignment = VerticalAlignment.Center
            holder.Children.Add(path)
            ghost.Children.Add(holder)
        layer.Children.Add(ghost)
        self._fly_ghost = ghost                             # за нею летить підсвітка туру

        ease = ui_ease(EasingMode.EaseInOut)              # кнопка рухається з місця на місце
        fly_ms = ms

        def fly(target, prop, to, done=None):
            animation = DoubleAnimation(to, Duration(TimeSpan.FromMilliseconds(fly_ms)))
            animation.EasingFunction = ease
            if done is not None:
                animation.Completed += done
            target.BeginAnimation(prop, animation)

        def landed(s, e):                                   # долетіла - на її місці справжнє вікно
            if getattr(self, "_fly_ghost", None) is ghost:
                self._fly_ghost = None
            if dialog.IsHitTestVisible:                     # поки летіла, вікно вже закрили (тур обрано) - не показувати
                _tween_at(dialog, UIElement.OpacityProperty, 1.0, EXPORT_FLY_FADE_MS)
            _tween_at(ghost, UIElement.OpacityProperty, 0.0, EXPORT_FLY_FADE_MS,
                      done=lambda s2, e2: layer.Children.Remove(ghost))

        fly(ghost, Canvas.LeftProperty, end.X)
        fly(ghost, Canvas.TopProperty, end.Y)
        fly(ghost, FrameworkElement.WidthProperty, ew)
        fly(box, Rectangle.RadiusXProperty, 12.0)          # кути - як у вікна
        fly(box, Rectangle.RadiusYProperty, 12.0)
        fly(ghost, FrameworkElement.HeightProperty, eh, landed)
        recolor = ColorAnimation(ColorConverter.ConvertFromString(u"#181818"),
                                 Duration(TimeSpan.FromMilliseconds(fly_ms)))
        recolor.EasingFunction = ease
        fill.BeginAnimation(SolidColorBrush.ColorProperty, recolor)
        if holder is not None:
            _tween_at(holder, UIElement.OpacityProperty, 0.0, ms * 0.45)   # іконка гасне в дорозі

    def _close_export(self):
        if self._exp_busy:
            return
        self._exp_token = None
        self.PdfButton.Opacity = 1.0
        self.FlyLayer.Children.Clear()
        self._fly_ghost = None
        overlay = self.ExportOverlay
        self.PlanViewport.Visibility = Visibility.Visible   # живий план повертається під знімок

        def hidden(s=None, e=None):
            if self._exp_token is None:
                overlay.Visibility = Visibility.Collapsed
                self.ExportBackdrop.Source = None
                self.ExportCards.Children.Clear()
                self._exp_cards = {}

        self._tween(self.ExportBackdrop.Effect, BlurEffect.RadiusProperty, 0.0, MENU_ANIM_MS)
        self._tween(self.ExportDim, UIElement.OpacityProperty, 0.0, MENU_ANIM_MS)
        self._tween(self.ExportDialog, UIElement.OpacityProperty, 0.0, MENU_ANIM_MS, hidden)

    def ExportClose_Click(self, sender, args):
        self._close_export()

    def ExportOverlay_MouseDown(self, sender, args):
        if args.OriginalSource is self.ExportOverlay:      # клік по затемненню поза вікном
            self._close_export()
            args.Handled = True

    # ── експорт PDF: права частина (тип, формат, розмір) ────────
    def _setup_export_fields(self):
        def wire(key, box, label, line, frame, numeric=True):
            self._exp_fields[key] = {"box": box, "label": label, "line": line, "frame": frame, "up": None}
            if numeric:
                box.PreviewTextInput += self._field_text_input
                DataObject.AddPastingHandler(box, self._field_paste)
                box.TextChanged += lambda s, e: self._field_changed(key)
            else:
                box.TextChanged += lambda s, e: self._path_changed()
            box.GotKeyboardFocus += lambda s, e: self._field_focus(key, True)
            box.LostKeyboardFocus += lambda s, e: self._field_focus(key, False)
            frame.MouseLeftButtonDown += lambda s, e: box.Focus() if not box.IsReadOnly else None

        wire("w", self.ExportWidth, self.ExportWidthLabel, self.ExportWidthLine, self.ExportWidthBox)
        wire("h", self.ExportHeight, self.ExportHeightLabel, self.ExportHeightLine, self.ExportHeightBox)
        wire("path", self.ExportPath, self.ExportPathLabel, self.ExportPathLine, self.ExportPathBox,
             numeric=False)
        self._exp_size_timer = DispatcherTimer()
        self._exp_size_timer.Interval = TimeSpan.FromMilliseconds(EXPORT_PREVIEW_DELAY)
        self._exp_size_timer.Tick += self._export_size_tick
        self.ExportOverlay.SizeChanged += self._fit_export_dialog
        self._sync_export_ui(animate=False)

    def _sync_export_ui(self, animate=True):
        # один файл - обирати тип немає сенсу: блок ховаємо, тип - «окремими файлами»
        single = len(self._exp_order) <= 1
        self.ExportModeBlock.Visibility = Visibility.Collapsed if single else Visibility.Visible
        self.ExportFormatTitle.Margin = Thickness(0, 0 if single else 16, 0, 8)
        if single:
            if self._exp_mode != u"separate":
                self._exp_mode_saved = self._exp_mode       # запам'ятати вибір людини
                self._exp_mode = u"separate"
        elif getattr(self, "_exp_mode_saved", None):
            self._exp_mode = self._exp_mode_saved           # файлів знову кілька - повертаємо вибір
            self._exp_mode_saved = None
        self._exp_together = self._exp_mode != u"separate"
        # тип експорту: працює як перемикач - обраний завжди один
        mode = self._exp_mode
        for choice, check, on in ((self.ExpSeparate, self.ExpSeparateCheck, mode == u"separate"),
                                  (self.ExpTogether, self.ExpTogetherCheck, mode == u"together"),
                                  (self.ExpSheet, self.ExpSheetCheck, mode == u"sheet")):
            choice.Tag = u"on" if on else None
            check.IsChecked = on
        # формат
        fmt = self._exp_format
        if fmt is None:
            self.ExportFormatText.Text = EXPORT_FORMAT_HINT
            self.ExportFormatText.Foreground = self._brush["detail_label"]
        else:
            self.ExportFormatText.Text = EXPORT_FORMAT_NAMES.get(fmt, fmt)
            self.ExportFormatText.Foreground = self._brush["white"]
        # ширина й висота: типовий формат - темніші й без редагування, власний - світліші
        locked = fmt != u"custom"
        for key in (u"w", u"h"):
            field = self._exp_fields[key]
            box = field["box"]
            box.IsReadOnly = locked
            box.Focusable = not locked
            box.Foreground = self._brush["detail_label"] if locked else self._brush["white"]
            field["frame"].Background = self._brush["field_locked" if locked else "field_open"]
            field["frame"].Cursor = Cursors.Arrow if locked else Cursors.IBeam
            self._float_label(key, animate)
        # орієнтація і шлях
        self._orient_icon(animate)
        self._update_export_path()
        self._float_label(u"path", animate)
        self._update_export_status()

    def ExportMode_Click(self, sender, args):
        if sender is self.ExpTogether:
            self._exp_mode = u"together"
        elif sender is self.ExpSheet:
            self._exp_mode = u"sheet"
        else:
            self._exp_mode = u"separate"
        self._exp_together = self._exp_mode != u"separate"   # один файл на виході
        self._sync_export_ui()
        self._tour_event(u"export_mode")

    # випадний список форматів: обраний рядок - на місці кнопки, підсвітка переїжджає
    def ExportFormat_Click(self, sender, args):
        popup = self.ExportFormatPopup
        if popup.IsOpen:
            self._close_format_list()
            return
        panel = self.ExportFormatList
        panel.Children.Clear()
        self._fmt_rows = []
        self._fmt_tick = None
        chosen = None
        for key in EXPORT_FORMATS:
            row = Border()
            row.CornerRadius = CornerRadius(6)
            row.Padding = Thickness(10, 7, 10, 7)
            row.Background = self._brush["transparent"]
            row.Cursor = Cursors.Hand
            row.Tag = key
            dock = DockPanel()
            mark = Canvas()                                 # місце під галочку - у всіх рядках однакове
            mark.Width = mark.Height = 14
            mark.Margin = Thickness(8, 0, 0, 0)
            mark.VerticalAlignment = VerticalAlignment.Center
            DockPanel.SetDock(mark, Dock.Right)
            dock.Children.Add(mark)
            if key == self._exp_format:
                chosen = row
                tick = WpfPath()
                tick.Data = WpfGeometry.Parse(EXPORT_TICK)
                tick.Stroke = self._brush["accent"]
                tick.StrokeThickness = EXPORT_TICK_PX
                tick.StrokeStartLineCap = tick.StrokeEndLineCap = PenLineCap.Round
                tick.StrokeDashCap = PenLineCap.Round
                tick.StrokeLineJoin = PenLineJoin.Round
                dash = EXPORT_TICK_LEN / EXPORT_TICK_PX + 1.0
                dashes = DoubleCollection()
                dashes.Add(dash)
                dashes.Add(dash)
                tick.StrokeDashArray = dashes
                tick.StrokeDashOffset = dash                # спочатку не видно - домальовується
                mark.Children.Add(tick)
                self._fmt_tick = tick
            if key in PAGE_SIZES:
                w, h = PAGE_SIZES[key]
                dims = TextBlock()
                dims.Text = u"{:g} × {:g}".format(w, h)
                dims.FontSize = 11
                dims.Foreground = self._brush["detail_label"]
                DockPanel.SetDock(dims, Dock.Right)
                dock.Children.Add(dims)
            name = TextBlock()
            name.Text = EXPORT_FORMAT_NAMES.get(key, key)
            name.FontSize = 12
            name.Foreground = self._brush["accent"] if key == self._exp_format else self._brush["white"]
            dock.Children.Add(name)
            row.Child = dock
            row.MouseEnter += self._format_hover
            row.MouseLeftButtonUp += self._pick_format
            panel.Children.Add(row)
            self._fmt_rows.append(row)
        self._fmt_chosen = chosen

        # обраний рядок (або перший) - точно на місці кнопки
        box = self.ExportFormatPanel
        button = self.ExportFormatButton
        box.Width = button.ActualWidth
        box.Measure(Size(box.Width, float("inf")))
        anchor = chosen or self._fmt_rows[0]
        top = box.BorderThickness.Top + box.Padding.Top + self._format_row_y(anchor)
        row_h = anchor.DesiredSize.Height
        popup.Placement = PlacementMode.Relative
        popup.HorizontalOffset = 0.0
        popup.VerticalOffset = (button.ActualHeight - row_h) / 2.0 - top
        box.RenderTransformOrigin = Point(0.5, (top + row_h / 2.0) / max(box.DesiredSize.Height, 1.0))

        # стан до появи
        self._fmt_token = None                              # скасувати закриття, якщо воно ще йде
        highlight = self.ExportFormatHighlight
        highlight.Background = self._brush["row_hover"]
        highlight.BeginAnimation(UIElement.OpacityProperty, None)
        highlight.Opacity = 0.0
        scale = box.RenderTransform
        for prop in (ScaleTransform.ScaleXProperty, ScaleTransform.ScaleYProperty):
            scale.BeginAnimation(prop, None)
        scale.ScaleX = scale.ScaleY = EXPORT_SELECT_FROM
        box.BeginAnimation(UIElement.OpacityProperty, None)
        box.Opacity = 0.0
        popup.IsOpen = True

        self._tween(box, UIElement.OpacityProperty, 1.0, EXPORT_SELECT_MS)
        self._tween(scale, ScaleTransform.ScaleXProperty, 1.0, EXPORT_SELECT_MS)
        self._tween(scale, ScaleTransform.ScaleYProperty, 1.0, EXPORT_SELECT_MS)
        if chosen is not None:
            self._format_highlight(chosen, animate=False)
            tick = self._fmt_tick
            self._later(EXPORT_TICK_DELAY_MS,
                        lambda: self._anim(tick, Shape.StrokeDashOffsetProperty, 0.0, EXPORT_TICK_DRAW_MS))

    def _format_row_y(self, row):
        y = 0.0
        for r in self._fmt_rows:
            if r is row:
                break
            y += r.DesiredSize.Height
        return y

    def _format_highlight(self, row, animate=True):
        highlight = self.ExportFormatHighlight
        move = highlight.RenderTransform
        y, h = self._format_row_y(row), row.DesiredSize.Height
        if not animate or highlight.Opacity < 0.01:
            move.BeginAnimation(TranslateTransform.YProperty, None)
            move.Y = y
            highlight.BeginAnimation(FrameworkElement.HeightProperty, None)
            highlight.Height = h
        else:
            self._tween(move, TranslateTransform.YProperty, y, EXPORT_HIGHLIGHT_MS)
            self._tween(highlight, FrameworkElement.HeightProperty, h, EXPORT_HIGHLIGHT_MS)
        self._tween(highlight, UIElement.OpacityProperty, 1.0, EXPORT_HIGHLIGHT_MS)

    def _format_hover(self, sender, args):
        self._format_highlight(sender)

    def ExportFormatList_Leave(self, sender, args):
        chosen = getattr(self, "_fmt_chosen", None)
        if chosen is not None:
            self._format_highlight(chosen)                  # повертається на обраний
        else:
            self._tween(self.ExportFormatHighlight, UIElement.OpacityProperty, 0.0, EXPORT_HIGHLIGHT_MS)

    def _close_format_list(self):
        popup = self.ExportFormatPopup
        if not popup.IsOpen:
            return
        box = self.ExportFormatPanel
        scale = box.RenderTransform
        token = object()
        self._fmt_token = token

        def closed(s, e):
            if self._fmt_token is token:                    # тим часом не відкрили знову
                popup.IsOpen = False

        self._tween(scale, ScaleTransform.ScaleXProperty, EXPORT_SELECT_FROM, EXPORT_SELECT_CLOSE_MS)
        self._tween(scale, ScaleTransform.ScaleYProperty, EXPORT_SELECT_FROM, EXPORT_SELECT_CLOSE_MS)
        self._tween(box, UIElement.OpacityProperty, 0.0, EXPORT_SELECT_CLOSE_MS, closed)

    def _pick_format(self, sender, args):
        self._close_format_list()
        key = sender.Tag
        self._exp_format = key
        if key in PAGE_SIZES:
            w, h = PAGE_SIZES[key]                          # у таблиці - альбомна орієнтація
            self._fill_fields(*((w, h) if self._exp_landscape else (h, w)))
        self._sync_export_ui()
        self._schedule_previews()
        self._tour_event(u"export_format")
        if key == u"custom":
            self.ExportWidth.Focus()

    def ExportOrient_Click(self, sender, args):
        landscape = not self._exp_landscape                 # одна кнопка - перемикає
        self._exp_landscape = landscape
        w, h = self._field_value("w"), self._field_value("h")
        if w and h and (w >= h) != landscape:               # міняємо місцями ширину й висоту
            self._fill_fields(h, w)
        self._sync_export_ui()
        self._schedule_previews()
        self._tour_event(u"export_orient")

    def _orient_icon(self, animate=True):
        long_side, short_side = EXPORT_ORIENT_ICON
        w, h = (long_side, short_side) if self._exp_landscape else (short_side, long_side)
        icon = self.ExpOrientIcon
        if animate:
            self._anim(icon, FrameworkElement.WidthProperty, w, EXPORT_ORIENT_MS)
            self._anim(icon, FrameworkElement.HeightProperty, h, EXPORT_ORIENT_MS)
        else:
            icon.BeginAnimation(FrameworkElement.WidthProperty, None)
            icon.BeginAnimation(FrameworkElement.HeightProperty, None)
            icon.Width, icon.Height = w, h

    # поля ширини й висоти
    def _fill_fields(self, w, h):
        self._exp_filling = True
        try:
            self.ExportWidth.Text = u"{:g}".format(round(w, 1))
            self.ExportHeight.Text = u"{:g}".format(round(h, 1))
        finally:
            self._exp_filling = False
        for key in self._exp_fields:
            self._float_label(key)

    def _field_value(self, key):
        text = (self._exp_fields[key]["box"].Text or u"").strip().replace(u",", u".")
        try:
            value = float(text)
        except ValueError:
            return None
        return value if 0.0 < value <= EXPORT_PAGE_MAX_MM else None

    def _field_text_input(self, sender, args):
        text = args.Text
        if text in (u",", u"."):                            # один десятковий роздільник
            if u"," in sender.Text or u"." in sender.Text:
                args.Handled = True
        elif not text.isdigit():                            # мінус і літери не пускаємо
            args.Handled = True

    def _field_paste(self, sender, args):
        text = args.DataObject.GetData(DataFormats.UnicodeText) if \
            args.DataObject.GetDataPresent(DataFormats.UnicodeText) else None
        if not text or not re.match(u"^\\d+([.,]\\d+)?$", text.strip()):
            args.CancelCommand()

    def _field_focus(self, key, on):
        field = self._exp_fields[key]
        line = field["line"].RenderTransform
        self._tween(line, ScaleTransform.ScaleXProperty, 1.0 if on else 0.0, EXPORT_FIELD_MS)
        self._float_label(key)

    def _field_changed(self, key):
        self._float_label(key)
        if self._exp_filling:
            return
        if self._exp_format == u"custom":
            w, h = self._field_value("w"), self._field_value("h")
            if w and h and (w >= h) != self._exp_landscape:    # орієнтація підлаштовується під розміри
                self._exp_landscape = w >= h
                self._orient_icon()
        self._update_export_status()
        self._schedule_previews()

    def _float_label(self, key, animate=True):
        field = self._exp_fields[key]
        box, label = field["box"], field["label"]
        focused = box.IsKeyboardFocused
        up = bool(box.Text) or focused
        label.Foreground = self._brush["accent"] if focused else self._brush["detail_label"]
        if field["up"] == up:
            return
        field["up"] = up
        group = label.RenderTransform
        scale, move = group.Children[0], group.Children[1]
        size, shift = (0.8, -9.0) if up else (1.0, 0.0)
        if animate:
            self._tween(scale, ScaleTransform.ScaleXProperty, size, EXPORT_FIELD_MS)
            self._tween(scale, ScaleTransform.ScaleYProperty, size, EXPORT_FIELD_MS)
            self._tween(move, TranslateTransform.YProperty, shift, EXPORT_FIELD_MS)
        else:
            for target, prop, value in ((scale, ScaleTransform.ScaleXProperty, size),
                                        (scale, ScaleTransform.ScaleYProperty, size),
                                        (move, TranslateTransform.YProperty, shift)):
                target.BeginAnimation(prop, None)
                target.SetValue(prop, value)

    # розмір аркуша і прев'ю
    def _page_size(self):
        if self._exp_format is None:
            return None
        w, h = self._field_value("w"), self._field_value("h")
        return (w, h) if w and h else None

    def _preview_size(self):
        size = self._page_size()
        if size is None:                                    # формат ще не обрано - прев'ю як A3
            w, h = PAGE_SIZES[EXPORT_DEFAULT_FORMAT]
            size = (w, h) if self._exp_landscape else (h, w)
        return size

    def _schedule_previews(self):
        self._exp_size_timer.Stop()
        self._exp_size_timer.Start()

    def _export_size_tick(self, sender, args):
        self._exp_size_timer.Stop()
        for index in self._exp_order:
            if index in self._exp_cards:
                self._render_card(index, animate=True)

    def _export_folder(self):
        if self._exp_folder and os.path.isdir(self._exp_folder):
            return self._exp_folder
        try:
            folder = os.path.dirname(self.model["entries"][0]["doc"].PathName or u"")
            if folder and os.path.isdir(folder):
                return folder
        except Exception:
            pass
        return Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments)

    # ── експорт PDF: збереження - папка + назви файлів (кожну можна змінити) ──
    def _update_export_path(self):
        text = (self.ExportPath.Text or u"").strip()
        folder = os.path.dirname(text) if text.lower().endswith(u".pdf") else text
        folder = folder or self._export_folder()
        if folder != text:
            self._exp_filling = True
            try:
                self.ExportPath.Text = folder
            finally:
                self._exp_filling = False
        self._build_name_list()

    def _path_changed(self):
        self._float_label(u"path")
        if not self._exp_filling:
            self._update_export_status()

    def _default_names(self, indices):
        if self._exp_together:
            return {u"*": export_file_name(self.model["entries"][0]["title"])[:-4]}
        titles = dict((i, self.model["entries"][i]["title"]) for i in indices)
        names = [export_file_name(titles[i]) for i in indices]
        result = {}
        for i, name in zip(indices, names):
            if names.count(name) > 1:                       # однакові префікси - додаємо всю назву
                name = export_file_name(titles[i], full_stem=True)
            result[i] = name[:-4]
        return result

    def _file_name(self, key, default):
        stem = _BAD_FILE_CHARS.sub(u"_", (self._exp_names.get(key) or default).strip())
        if stem.lower().endswith(u".pdf"):
            stem = stem[:-4]
        return (stem or default) + u".pdf"

    def _name_keys(self):
        indices = [i for i in self._exp_order if i in self._exp_selected]
        if not indices:
            return [], {}
        defaults = self._default_names(indices)
        keys = [u"*"] if self._exp_together else indices
        return keys, defaults

    def _build_name_list(self):
        keys, defaults = self._name_keys()
        if keys == self._exp_name_keys:
            return
        self._exp_name_keys = keys
        panel = self.ExportNames
        panel.Children.Clear()
        for key in keys:
            panel.Children.Add(self._name_row(key, self._file_name(key, defaults[key])[:-4]))

    def _name_row(self, key, name):
        row = Border()
        row.CornerRadius = CornerRadius(6)
        row.BorderThickness = Thickness(1)
        row.BorderBrush = self._brush["detail_grid"]
        row.Background = self._brush["field_open"]
        row.Padding = Thickness(10, 7, 10, 7)
        row.Margin = Thickness(0, 0, 0, 6)
        row.Cursor = Cursors.IBeam
        dock = DockPanel()
        ext = TextBlock()
        ext.Text = u".pdf"
        ext.FontSize = 12
        ext.Foreground = self._brush["detail_label"]
        ext.VerticalAlignment = VerticalAlignment.Bottom
        ext.Margin = Thickness(4, 0, 0, 1)
        DockPanel.SetDock(ext, Dock.Right)
        dock.Children.Add(ext)
        box = TextBox()
        box.Style = self.FindResource("FieldBox")
        box.FontSize = 12
        box.TextWrapping = TextWrapping.Wrap                # назву видно повністю, у кілька рядків
        box.Text = name
        box.Tag = key
        box.TextChanged += self._name_changed
        box.LostKeyboardFocus += self._name_left
        dock.Children.Add(box)
        row.Child = dock

        def focus_in(s, e):
            row.BorderBrush = self._brush["accent"]

        def focus_out(s, e):
            row.BorderBrush = self._brush["detail_grid"]

        def click(s, e):
            box.Focus()

        box.GotKeyboardFocus += focus_in
        box.LostKeyboardFocus += focus_out
        row.MouseLeftButtonDown += click
        return row

    def _name_changed(self, sender, args):
        key = sender.Tag
        keys, defaults = self._name_keys()
        text = (sender.Text or u"").strip()
        if text and text != defaults.get(key):
            self._exp_names[key] = text                     # людина перейменувала
        else:
            self._exp_names.pop(key, None)

    def _name_left(self, sender, args):
        if not (sender.Text or u"").strip():                # порожню назву повертаємо до шаблону
            keys, defaults = self._name_keys()
            sender.Text = defaults.get(sender.Tag, u"")

    def _export_target(self):
        folder = (self.ExportPath.Text or u"").strip()
        if not folder or not os.path.isdir(folder):
            self._show_toast(u"fail", EXPORT_BAD_FOLDER_TITLE, folder or u"-", ms=EXPORT_TOAST_FAIL_MS)
            return None
        self._exp_folder = folder
        return folder

    def ExportBrowse_Click(self, sender, args):
        folder = self._ask_export_target()
        if folder:
            self.ExportPath.Text = folder
            self.ExportPath.CaretIndex = len(folder)

    def _ask_export_target(self):
        text = (self.ExportPath.Text or u"").strip()
        dialog = FolderBrowserDialog()
        dialog.SelectedPath = text if os.path.isdir(text or u"") else self._export_folder()
        if dialog.ShowDialog() != DialogResult.OK:
            return None
        return dialog.SelectedPath

    # розмір вікна експорту: тягнемо за правий нижній кут
    def _fit_export_dialog(self, sender=None, args=None):
        w, h = self._exp_dialog_size
        free_w = self.ExportOverlay.ActualWidth - 80.0
        free_h = self.ExportOverlay.ActualHeight - 80.0
        if free_w > 0:
            self.ExportDialog.Width = max(min(EXPORT_DIALOG_MIN[0], free_w), min(w, free_w))
        if free_h > 0:
            self.ExportDialog.Height = max(min(EXPORT_DIALOG_MIN[1], free_h), min(h, free_h))

    def ExportGrip_Down(self, sender, args):
        dialog = self.ExportDialog
        self._exp_grip = (args.GetPosition(self.ExportOverlay), dialog.ActualWidth, dialog.ActualHeight)
        sender.CaptureMouse()
        args.Handled = True

    def ExportGrip_Move(self, sender, args):
        if self._exp_grip is None:
            return
        start, w0, h0 = self._exp_grip
        p = args.GetPosition(self.ExportOverlay)
        # вікно стоїть по центру - тягнемо обидва краї, тому зсув ×2
        self._exp_dialog_size = (max(EXPORT_DIALOG_MIN[0], w0 + 2 * (p.X - start.X)),
                                 max(EXPORT_DIALOG_MIN[1], h0 + 2 * (p.Y - start.Y)))
        self._fit_export_dialog()

    def ExportGrip_Up(self, sender, args):
        if self._exp_grip is None:
            return
        self._exp_grip = None
        sender.ReleaseMouseCapture()
        args.Handled = True

    # ── експорт PDF: розкладка одного файлу (як на екрані: поверхи, параметри, плани) ──
    def _export_layout_steps(self, index, out):
        entry = self.model["entries"][index]
        items = self._file_rows(index)
        levels = self._file_columns(index, entry["geometry"])
        yield
        if not items or not levels:
            return
        if self._levels_vertical:
            cell_w = max(lv["width"] for lv in levels)
            col_specs = [(self._item_label(it), cell_w) for it in items]
            grid_rows = [(lv["name"], lv["height"], [(lv, it) for it in items])
                         for lv in reversed(levels)]
        else:
            row_h = max(lv["height"] for lv in levels)
            col_specs = [(lv["name"], lv["width"]) for lv in levels]
            grid_rows = [(self._item_label(it), row_h, [(lv, it) for lv in levels])
                         for it in items]
        label_w = ROW_LABEL_W if EXPORT_HEADERS else 0.0
        head_h = LEVEL_TITLE_H if EXPORT_HEADERS else 0.0
        ops = []
        legend = {}                                         # рядок → {значення: (заливка, рамка)}
        if EXPORT_HEADERS:
            x = label_w
            for label, w in col_specs:
                ops.append(self._export_text(label, x, 0.0))
                x += w + PLAN_GAP_PX
        y = head_h
        for label, height, cells in grid_rows:
            if EXPORT_HEADERS:
                ops.append(self._export_text(label, 0.0, y + height / 2.0 - 8.0))
            x = label_w
            for (level, item), (_, w) in zip(cells, col_specs):
                self._export_cell(ops, x, y, index, level, item, legend)
                yield
                x += w + PLAN_GAP_PX
            y += height + PLAN_GAP_PX
        width = label_w + sum(w + PLAN_GAP_PX for _, w in col_specs) - PLAN_GAP_PX
        out["layout"] = {"title": file_steam(entry["title"]), "chip": file_kind(entry),
                         "w": max(width, 1.0), "h": max(y - PLAN_GAP_PX, 1.0), "ops": ops,
                         "legend": [(row, legend[row]) for row in items if row in legend]}

    def _export_text(self, text, x, y):
        loops, w, h = text_loops(text, 12.0)
        return (shift_loops(loops, x, y), PDF_HEADER_RGBA, None, "nz", 0.0)

    def _export_cell(self, ops, x0, y0, index, column, row, legend):
        plan = column["plan"]
        min_x, min_y, max_x, max_y = column["bbox"]

        def to_px(loops):
            return [[(x0 + (x - min_x) * PX_PER_M, y0 + (max_y - y) * PX_PER_M) for x, y in loop]
                    for loop in loops]

        if row[0] == "param":
            items = [(("room", index, rid), room) for rid, room in plan["rooms"].items()]
        else:
            items = [(("area", index, aid), area) for aid, area in plan["areas"].items()]
        drawn = []
        for tag, outline in items:
            style = self._shape_style(row, tag)
            if style is None:
                continue
            fill, fill_sel, line, layer, text = style
            drawn.append((to_px(outline["loops"]), self._rgba(fill), self._rgba(line),
                          "eo", PDF_ROOM_STROKE_MM))
            entries = legend.setdefault(row, {})            # для експлікації: що є на цьому аркуші
            key = self._legend_key(row, style)
            if key not in entries:
                entries[key] = (self._rgba(fill), self._rgba(line))
        if row[0] != "param" and not drawn:
            return
        ops.extend(drawn)
        if plan["structure"]:
            ops.append((to_px(plan["structure"]), PDF_WALL_RGBA, None, "nz", 0.0))

    def _legend_key(self, row, style):
        fill, fill_sel, line, layer, text = style
        if row[0] == "param":
            if text is None:
                return LEGEND_EMPTY
            if row[1] == COEF_AREA_PARAM:                   # площа з коефіцієнтом - колір = перевірка
                return LEGEND_COEF_OK if fill is self._check_brushes["ok"][0] else LEGEND_COEF_BAD
        return text

    def _rgba(self, brush):
        key = id(brush)
        if key not in self._rgba_cache:
            self._rgba_cache[key] = (brush, brush_rgba(brush))
        return self._rgba_cache[key][1]

    # ── експорт PDF: аркуш = назва + чіп; плани ліворуч, експлікація праворуч ──
    def _page_ops(self, layouts, size, title=None, chip=None):
        page_w, page_h = size
        m = PDF_MARGIN_MM
        many = len(layouts) > 1
        if title is None:
            title, chip = layouts[0]["title"], layouts[0]["chip"]
        groups = []
        top = m + self._page_head(groups, title, chip) + m
        legend_x = page_w - m - PDF_LEGEND_W                # експлікація: від 105 до 5 мм від правого краю
        self._page_legend(groups, layouts, legend_x, top, page_h - m)

        # плани: один файл - як є; кілька (усі на одному аркуші) - одна під одною з назвою файлу
        blocks, y, width = [], 0.0, 1.0
        for layout in layouts:
            if many:
                y += FILE_TITLE_H
            blocks.append((layout, y))
            y += layout["h"] + (PLAN_GAP_PX if many else 0.0)
            width = max(width, layout["w"])
        height = max(y - (PLAN_GAP_PX if many else 0.0), 1.0)
        avail_w = legend_x - PDF_LEGEND_GAP - m
        avail_h = page_h - top - m
        s = min(avail_w / width, avail_h / height)
        for layout, by in blocks:
            if many:
                loops, tw, th = text_loops(layout["title"], 18.0, True)
                groups.append(([(shift_loops(loops, 0.0, by - FILE_TITLE_H), PDF_TITLE_RGBA, None, "nz", 0.0)],
                               (s, m, top)))
            groups.append((layout["ops"], (s, m, top + by * s)))
        return page_w, page_h, groups

    def _page_head(self, groups, title, chip):
        m = PDF_MARGIN_MM
        loops, tw, th = text_loops(title, 100.0, True)
        s_title = PDF_TITLE_MM / 100.0
        title_h = th * s_title
        groups.append(([(loops, PDF_TITLE_RGBA, None, "nz", 0.0)], (s_title, m, m)))
        head_h = title_h
        if chip:
            c_loops, cw, ch = text_loops(chip, 100.0)
            s_chip = PDF_CHIP_MM / 100.0
            pad_x, pad_y = 1.6 / s_chip, 0.7 / s_chip
            chip_h = (ch + 2 * pad_y) * s_chip
            chip_x = m + tw * s_title + m
            chip_y = m + (title_h - chip_h) / 2.0 + pad_y * s_chip
            box = rounded_rect(-pad_x, -pad_y, cw + 2 * pad_x, ch + 2 * pad_y, (ch + 2 * pad_y) / 2.0)
            groups.append(([(box, PDF_CHIP_FILL, None, "nz", 0.0),
                            (c_loops, PDF_CHIP_TEXT, None, "nz", 0.0)],
                           (s_chip, chip_x, chip_y)))
            head_h = max(head_h, chip_h)
        return head_h

    def _page_legend(self, groups, layouts, x0, y0, y1):
        merged, order = {}, []
        for layout in layouts:
            for row, entries in layout.get("legend", []):
                if row not in merged:
                    merged[row] = {}
                    order.append(row)
                for value, colors in entries.items():
                    merged[row].setdefault(value, colors)

        cols = []                                           # кожна колонка - список (вид, текст, кольори)
        for group, kind in ((LEGEND_PARAMS, u"param"), (LEGEND_SCHEMES, u"scheme")):
            rows = [r for r in order if r[0] == kind]
            if not rows:
                continue
            col = [(u"group", group, None)]
            for row in rows:
                col.append((u"row", row[1], None))
                values = merged[row]
                keys = sorted((k for k in values if k != LEGEND_EMPTY), key=natural_key)
                if LEGEND_EMPTY in values:
                    keys.append(LEGEND_EMPTY)               # «порожньо» - завжди останнім
                for key in keys:
                    col.append((u"entry", key, values[key]))
            cols.append(col)

        sw, sh = LEGEND_SWATCH_MM

        def measure(kind, text, colors, prev):
            size, bold, gap = LEGEND_STYLE[kind]
            k = size / 100.0                                # текст будуємо в 100 px і масштабуємо в мм
            room = LEGEND_COL_MAX_MM
            if kind == u"entry":
                room -= sw + LEGEND_TEXT_GAP_MM
                text = u"– " + text
            loops, tw, th = text_loops(fit_text(text, 100.0, bold, room / k), 100.0, bold)
            loops, iw = ink_left(loops)
            if kind == u"entry":
                w, h = sw + LEGEND_TEXT_GAP_MM + iw * k, max(sh, th * k) + gap
            else:
                w, h = iw * k, th * k + gap
            before = LEGEND_BEFORE.get(kind, 0.0) if prev not in (None, u"group") else 0.0
            return {"kind": kind, "loops": loops, "k": k, "th": th,
                    "w": w, "h": h, "before": before, "colors": colors}

        title = measure(u"title", LEGEND_TITLE, None, None)
        measured = []
        for col in cols:
            prev, items = None, []
            for kind, text, colors in col:
                items.append(measure(kind, text, colors, prev))
                prev = kind
            measured.append(items)
        widths = [max(it["w"] for it in items) for items in measured]
        heights = [sum(it["before"] + it["h"] for it in items) for items in measured]

        # усе має вміститись у 100 мм по ширині й у висоту аркуша - інакше зменшуємо пропорційно
        total_w = max([title["w"], sum(widths) + LEGEND_COL_GAP_MM * max(len(widths) - 1, 0)])
        total_h = title["h"] + (max(heights) if heights else 0.0)
        f = 1.0
        if total_h > 0:
            f = min(f, (y1 - y0) / total_h)
        if total_w > 0:
            f = min(f, PDF_LEGEND_W / total_w)

        def draw(it, x, y):
            k = it["k"] * f
            if it["kind"] == u"entry":
                fill, line = it["colors"]
                bw, bh = sw * f, sh * f
                box = rounded_rect(x, y, bw, bh, 0.4 * f)
                groups.append(([(box, fill, line, "nz", PDF_ROOM_STROKE_MM)], (1.0, 0.0, 0.0)))
                ty = y + (bh - it["th"] * k) / 2.0          # тире й значення - по центру прямокутника
                groups.append(([(it["loops"], PDF_HEADER_RGBA, None, "nz", 0.0)],
                               (k, x + bw + LEGEND_TEXT_GAP_MM * f, ty)))
            else:
                groups.append(([(it["loops"], PDF_TITLE_RGBA, None, "nz", 0.0)], (k, x, y)))

        draw(title, x0, y0)
        x = x0
        for items, w in zip(measured, widths):              # колонки поруч, верх - на одному рівні
            y = y0 + title["h"] * f
            for it in items:
                y += it["before"] * f
                draw(it, x, y)
                y += it["h"] * f
            x += (w + LEGEND_COL_GAP_MM) * f                # наступна колонка - після найширшого тексту

    # ── експорт PDF: картки з прев'ю ────────────────────────────
    def _rgba_brush(self, rgba):
        if rgba not in self._rgba_brushes:
            brush = SolidColorBrush(WpfColor.FromArgb(int(round(rgba[3] * 255)), int(round(rgba[0] * 255)),
                                                      int(round(rgba[1] * 255)), int(round(rgba[2] * 255))))
            brush.Freeze()
            self._rgba_brushes[rgba] = brush
        return self._rgba_brushes[rgba]

    def _preview_bitmap(self, layout, size):
        page_w, page_h, groups = self._page_ops([layout], size)
        k = EXPORT_PREVIEW_W / page_w                     # мм → px прев'ю
        width, height = EXPORT_PREVIEW_W, EXPORT_PREVIEW_W * page_h / page_w
        visual = DrawingVisual()
        dc = visual.RenderOpen()
        dc.DrawRectangle(Brushes.White, None, Rect(0, 0, width, height))
        for ops, (s, ox, oy) in groups:
            for loops, fill, stroke, rule, stroke_mm in ops:
                if fill is None or not loops:
                    continue
                geometry = StreamGeometry()
                geometry.FillRule = FillRule.EvenOdd if rule == "eo" else FillRule.Nonzero
                ctx = geometry.Open()
                for loop in loops:
                    pts = List[Point]()
                    for x, y in loop:
                        pts.Add(Point((ox + x * s) * k, (oy + y * s) * k))
                    ctx.BeginFigure(pts[0], True, True)
                    ctx.PolyLineTo(pts, True, False)
                ctx.Close()
                geometry.Freeze()
                dc.DrawGeometry(self._rgba_brush(fill), None, geometry)
        dc.Close()
        scale = EXPORT_PREVIEW_SCALE
        bitmap = RenderTargetBitmap(int(width * scale), int(height * scale), 96.0 * scale, 96.0 * scale,
                                    PixelFormats.Pbgra32)
        bitmap.Render(visual)
        bitmap.Freeze()
        return bitmap

    def _add_export_card(self, index):
        entry = self.model["entries"][index]
        card = WpfGrid()
        card.Width = EXPORT_CARD_W
        card.Margin = Thickness(5.5, 0, 5.5, 11)
        card.Cursor = Cursors.Hand
        card.Tag = index
        card.Background = self._brush["transparent"]
        card.MouseLeftButtonUp += self._toggle_export_file

        # рамка картки з вирізом під кружечок (геометрію будуємо, коли відомий розмір)
        shape = WpfPath()
        shape.Fill = self._brush["exp_card"]
        shape.Stroke = self._brush["border"]
        shape.StrokeThickness = 1.0
        holder = Canvas()
        holder.Children.Add(shape)
        card.Children.Add(holder)

        stack = StackPanel()
        stack.Margin = Thickness(EXPORT_CARD_PAD)
        frame = Border()
        image = WpfImage()
        image.Width = EXPORT_PREVIEW_W
        image.Stretch = Stretch.UniformToFill
        frame.Child = image
        stack.Children.Add(frame)
        title = TextBlock()
        title.Text = file_steam(entry["title"])
        title.Foreground = self._brush["white"]
        title.FontSize = 12
        title.Margin = Thickness(2, 8, 2, 0)
        title.TextTrimming = TextTrimming.CharacterEllipsis
        stack.Children.Add(title)
        sub = TextBlock()
        sub.Text = file_kind(entry)
        sub.Foreground = self._brush["detail_label"]
        sub.FontSize = 11
        sub.Margin = Thickness(2, 2, 2, 2)
        stack.Children.Add(sub)
        card.Children.Add(stack)

        # кружечок з галочкою: у вирізі, повністю на картці; з'являється лише для обраних
        mark = WpfGrid()
        mark.Width = mark.Height = EXPORT_DOT_D
        mark.HorizontalAlignment = HorizontalAlignment.Right
        mark.VerticalAlignment = VerticalAlignment.Top
        mark.Margin = Thickness(0, EXPORT_DOT_INSET, EXPORT_DOT_INSET, 0)
        mark.IsHitTestVisible = False
        mark.RenderTransformOrigin = Point(0.5 + 0.5 * 0.7071, 0.5 - 0.5 * 0.7071)
        mark.RenderTransform = ScaleTransform(EXPORT_DOT_FROM, EXPORT_DOT_FROM)
        dot = WpfEllipse()
        dot.Fill = self._brush["accent"]
        mark.Children.Add(dot)
        k = EXPORT_DOT_D / 20.0
        check = WpfPath()
        check.Data = WpfGeometry.Parse(u"M{},{} L{},{} L{},{}".format(6 * k, 10.3 * k, 8.8 * k, 13 * k,
                                                                      14 * k, 7.3 * k))
        check.Stroke = self._brush["exp_notch"]
        check.StrokeThickness = 1.6
        check.StrokeStartLineCap = check.StrokeEndLineCap = PenLineCap.Round
        check.StrokeLineJoin = PenLineJoin.Round
        dash = 11.61 * k / check.StrokeThickness + 0.3
        pattern = DoubleCollection()
        pattern.Add(dash)
        pattern.Add(dash)
        check.StrokeDashArray = pattern
        check.StrokeDashCap = PenLineCap.Flat
        check.StrokeDashOffset = dash
        mark.Children.Add(check)
        card.Children.Add(mark)

        parts = {"card": card, "shape": shape, "frame": frame, "image": image, "mark": mark,
                 "check": check, "dash": dash, "t": 0.0, "anim": None, "seq": 0}
        card.SizeChanged += lambda s, e: self._shape_card(parts)
        self.ExportCards.Children.Add(card)
        self._exp_cards[index] = parts
        self._style_card(index, animate=False)

    def _scroll_changed(self, sender, args):
        scroll = args.OriginalSource
        if not isinstance(scroll, ScrollViewer) or isinstance(scroll.TemplatedParent, TextBox):
            return                                          # поля вводу - без маски
        self._scroll_fade(scroll)

    def _scroll_fade(self, sender):
        top = sender.VerticalOffset > 0.5
        bottom = sender.VerticalOffset < sender.ScrollableHeight - 0.5
        if not (top or bottom):
            sender.OpacityMask = None                       # усе вміщається - без маски
            return
        f = min(0.5, SCROLL_FADE_PX / max(sender.ActualHeight, 1.0))
        clear, solid = WpfColor.FromArgb(0, 0, 0, 0), WpfColor.FromArgb(255, 0, 0, 0)
        mask = LinearGradientBrush()
        mask.StartPoint = Point(0, 0)
        mask.EndPoint = Point(0, 1)
        mask.GradientStops.Add(GradientStop(clear if top else solid, 0.0))
        mask.GradientStops.Add(GradientStop(solid, f))
        mask.GradientStops.Add(GradientStop(solid, 1.0 - f))
        mask.GradientStops.Add(GradientStop(clear if bottom else solid, 1.0))
        sender.OpacityMask = mask

    def _morph_card(self, parts, target, ease_in=False):
        if parts["anim"] is not None:
            CompositionTarget.Rendering -= parts["anim"]
        start = parts["t"]
        t0 = time.time()

        def frame(sender, args):
            k = min(1.0, (time.time() - t0) * 1000.0 / EXPORT_NOTCH_MS)
            curve = k ** 3 if ease_in else 1.0 - (1.0 - k) ** 3
            parts["t"] = start + (target - start) * curve
            self._shape_card(parts)
            if k >= 1.0:
                CompositionTarget.Rendering -= frame
                parts["anim"] = None

        parts["anim"] = frame
        CompositionTarget.Rendering += frame

    def _toggle_export_file(self, sender, args):
        if self._exp_busy:
            return
        index = sender.Tag
        self._exp_touched.add(index)                        # людина вже вирішила сама - автовибір не чіпає
        if index in self._exp_selected:
            self._exp_selected.discard(index)
        else:
            self._exp_selected.add(index)
        self._style_card(index)
        self._update_export_status()
        args.Handled = True
        self._tour_event(u"export_card")

    def _update_export_status(self):
        total = len(self._exp_order)
        chosen = len([i for i in self._exp_order if i in self._exp_selected])
        self.ExportCount.Text = EXPORT_COUNT.format(chosen, total) if total else EXPORT_NOTHING
        self._build_name_list()
        if self._exp_busy:
            return
        has_path = bool((self.ExportPath.Text or u"").strip())
        self.ExportRunButton.IsEnabled = chosen > 0 and self._page_size() is not None and has_path

    # ── експорт PDF: запис ──────────────────────────────────────
    def _export_jobs(self, folder, indices):
        defaults = self._default_names(indices)
        if self._exp_together:
            return [(os.path.join(folder, self._file_name(u"*", defaults[u"*"])), indices)]
        jobs, used = [], set()
        for i in indices:
            name = self._file_name(i, defaults[i])
            stem, n = name[:-4], 2
            while name.lower() in used:                     # однакові назви - додаємо (2), (3)…
                name = u"{} ({}).pdf".format(stem, n)
                n += 1
            used.add(name.lower())
            jobs.append((os.path.join(folder, name), [i]))
        return jobs

    def _export_steps(self, jobs, size, progress=None):
        pages = float(sum(len(indices) for path, indices in jobs)) or 1.0
        total = pages * (1.0 + PDF_SAVE_SHARE)              # запис важить як ¼ сторінки
        done = 0.0
        sheet = self._exp_mode == u"sheet"
        for path, indices in jobs:
            pdf = PdfDoc()
            if sheet:                                       # усі розкладки - на одному аркуші
                sheets = [([self._exp_layouts[i] for i in indices],
                           EXPORT_SHEET_TITLE, EXPORT_SHEET_CHIP.format(len(indices)))]
            else:
                sheets = [([self._exp_layouts[i]], None, None) for i in indices]
            for layouts, title, chip in sheets:
                w, h, groups = self._page_ops(layouts, size, title, chip)
                weight = float(len(layouts))
                for part in pdf.add_page_steps(w, h, groups):
                    if progress:
                        progress((done + part * weight) / total)
                    yield
                done += weight
            share = PDF_SAVE_SHARE * len(indices)
            for part in pdf.save_steps(path):
                if progress:
                    progress((done + part * share) / total)
                yield
            done += share

    def ExportRun_Click(self, sender, args):
        if self._exp_busy:
            return
        indices = [i for i in self._exp_order if i in self._exp_selected]
        size = self._page_size()
        if not indices or size is None:
            self._update_export_status()
            return
        target = self._export_target()                      # шлях - з поля
        if not target:
            return
        jobs = self._export_jobs(target, indices)
        self._exp_busy = True
        self.ExportRunButton.IsEnabled = False
        names = [os.path.basename(p) for p, _ in jobs]
        what = names[0] if len(names) == 1 else EXPORT_TOAST_FILES.format(len(names))
        self._show_toast(u"busy", EXPORT_TOAST_BUSY.format(0), what)
        shown = [0]

        def progress(share):
            pct = min(99, int(share * 100))                 # 100 % - це вже «збережено»
            if pct != shown[0]:
                shown[0] = pct
                self._toast_update(EXPORT_TOAST_BUSY.format(pct))

        def done():
            self._exp_busy = False
            self._update_export_status()                    # вікно експорту не закриваємо
            where = jobs[0][0] if len(jobs) == 1 else os.path.dirname(jobs[0][0])
            text = names[0] if len(names) == 1 else EXPORT_TOAST_IN.format(
                len(names), os.path.basename(where) or where)
            self._toast_finish(u"done", EXPORT_TOAST_DONE, text,
                               ms=EXPORT_TOAST_MS if self._tour is None else TOUR_TOAST_MS,
                               action=(EXPORT_TOAST_OPEN, lambda: self._open_in_explorer(where)))
            self._tour_event(u"exported")

        def fail(ex):
            self._exp_busy = False
            self._update_export_status()
            self._toast_finish(u"fail", EXPORT_TOAST_FAIL, u"{}".format(ex), ms=EXPORT_TOAST_FAIL_MS)

        # запис - після того, як сповіщення виїхало (інакше перші кадри смикаються)
        self._later(TOAST_ANIM_MS, lambda: self._run_steps(
            self._export_steps(jobs, size, progress), done, fail))

    def _open_in_explorer(self, path):
        try:
            if os.path.isfile(path):
                Process.Start(u"explorer.exe", u'/select,"{}"'.format(path))
            else:
                Process.Start(u"explorer.exe", u'"{}"'.format(path))
        except Exception:
            pass

    # ── Довідка, підказки, сповіщення ───────────────────────────

    # ── клавіші-плашки (Kbd) ───────────────────────────────────
    def _kbd(self, text):
        border = Border()
        border.Style = self.FindResource("Kbd")
        block = TextBlock()
        block.Text = text
        border.Child = block
        return border

    def _set_rich(self, block, parts):
        block.Inlines.Clear()
        for part in parts:
            if isinstance(part, tuple):
                ui = InlineUIContainer(self._kbd(part[1]))
                ui.BaselineAlignment = BaselineAlignment.Center
                block.Inlines.Add(ui)
            else:
                block.Inlines.Add(Run(part))

    # ── довідка F1 ──────────────────────────────────────────────
    def _build_help(self):
        rows = self.HelpRows
        rows.Children.Clear()
        last = len(SHORTCUTS) - 1
        for i, (label, keys) in enumerate(SHORTCUTS):
            row = Border()
            row.Padding = Thickness(0, 10, 0, 10)
            if i < last:
                row.BorderBrush = self._brush["help_line"]
                row.BorderThickness = Thickness(0, 0, 0, 1)
            line = DockPanel()
            group = StackPanel()
            group.Orientation = Orientation.Horizontal
            DockPanel.SetDock(group, Dock.Right)
            for j, key in enumerate(keys):
                kbd = self._kbd(key)
                if j:
                    kbd.Margin = Thickness(4, 0, 0, 0)
                group.Children.Add(kbd)
            line.Children.Add(group)
            text = TextBlock()
            text.Text = label
            text.FontSize = DETAIL_FONT_PX
            text.Foreground = self._brush["detail_label"]
            text.VerticalAlignment = VerticalAlignment.Center
            line.Children.Add(text)
            row.Child = line
            rows.Children.Add(row)

    def HelpButton_Click(self, sender, args):
        self._toggle_help()

    def _toggle_help(self, show=None):
        show = (not self._help_open) if show is None else show
        if show == self._help_open:
            return
        self._help_open = show
        if show:
            self._tour_event(u"help")
        panel = self.HelpPanel
        self.HelpButton.Tag = u"on" if show else None
        if show:
            panel.Visibility = Visibility.Visible

        def done(s, e):
            if self._help_open:
                self._update_glass()
            else:
                panel.Visibility = Visibility.Collapsed

        self._tween(panel.RenderTransform, TranslateTransform.YProperty,
                    0.0 if show else MENU_SHIFT_PX, MENU_ANIM_MS)
        self._tween(panel, UIElement.OpacityProperty, 1.0 if show else 0.0, MENU_ANIM_MS, done)

    def _tip_above(self, popup_size, target_size, offset):
        x = (target_size.Width - popup_size.Width) / 2.0
        place = CustomPopupPlacement(Point(x, -popup_size.Height - 2.0), PopupPrimaryAxis.Horizontal)
        return Array[CustomPopupPlacement]([place])
        return Array[CustomPopupPlacement]([place])

    def _tip_hit(self, point):
        for el in self._tips:
            if not el.IsVisible or el.ActualWidth <= 0 or el.Opacity < 0.05:
                continue
            b = el.TransformToVisual(self).TransformBounds(Rect(0, 0, el.ActualWidth, el.ActualHeight))
            if b.Contains(point):
                return el
        return None

    def _tip_track(self, sender, args):
        if (self.ExportOverlay.Visibility == Visibility.Visible
                or self.WriteOverlay.Visibility == Visibility.Visible):
            if self._tip_target is not None:
                self._tip_target = None
                self._tip_hide()
            return
        hit = self._tip_hit(args.GetPosition(self))
        if hit is self._tip_target:
            return
        self._tip_target = hit
        self._tip_hide()
        if hit is not None and hit is not self._tip_suppressed:
            self._tip_timer.Start()
        if hit is None:
            self._tip_suppressed = None

    def _tip_press(self, sender, args):
        self._tip_suppressed = self._tip_target          # після кліку не показувати знову, поки не відведуть курсор
        self._tip_hide()

    def _tip_away(self, sender, args):
        self._tip_target = None
        self._tip_suppressed = None
        self._tip_hide()

    def _tip_hide(self):
        self._tip_timer.Stop()
        box = self.TipBox
        box.BeginAnimation(UIElement.OpacityProperty, None)
        box.Opacity = 0.0
        box.Visibility = Visibility.Collapsed

    def _tip_xy(self, r, w, h, side, gap):
        if side == "top":
            return r.X + (r.Width - w) / 2.0, r.Top - h - gap
        if side == "left":
            return r.Left - w - gap, r.Y + (r.Height - h) / 2.0
        if side == "right":
            return r.Right + gap, r.Y + (r.Height - h) / 2.0
        return r.X + (r.Width - w) / 2.0, r.Bottom + gap

    def _tip_show(self, sender=None, args=None):
        self._tip_timer.Stop()
        el = self._tip_target
        if el is None or el not in self._tips:
            return
        content, side = self._tips[el]
        if self._restore_bounds is not None and el in (self.DetailDot, self.HelpButton):
            side = "left"                                   # на весь екран - ліворуч
        box = self.TipBox
        box.Content = content
        box.Tag = side
        box.Visibility = Visibility.Visible
        box.ApplyTemplate()
        arrow = box.Template.FindName("Arrow", box)
        if arrow is not None:
            arrow.RenderTransform = TranslateTransform(0.0, 0.0)
        bd = box.Template.FindName("Bd", box)
        if bd is not None:                                  # ⚠ у картці - бурштинова підказка, решта - як була
            warn = el in self._warn_tips
            if warn:
                self._tour_event(u"risk_tip")
            bd.Background = self._tone_brush(TEP_WARN_BG) if warn else self.FindResource("TooltipBrush")
            bd.BorderBrush = self._tone_brush(TEP_WARN_LINE) if warn else self.FindResource("AccentBrush")
            if arrow is not None:
                arrow.Fill = bd.Background
                arrow.Stroke = bd.BorderBrush
        self.UpdateLayout()
        layer = self.TipLayer
        w, h = box.ActualWidth, box.ActualHeight
        r = el.TransformToVisual(layer).TransformBounds(Rect(0, 0, el.ActualWidth, el.ActualHeight))
        want_x, want_y = self._tip_xy(r, w, h, side, TIP_GAP_PX)
        # у межах вікна; якщо підсунули - стрілку назад, щоб кінчик лишався на кнопці
        pad = 4.0
        x = min(max(want_x, pad), layer.ActualWidth - w - pad)
        y = min(max(want_y, pad), layer.ActualHeight - h - pad)
        if arrow is not None:
            if side in ("top", "bottom"):
                limit = w / 2.0 - 12.0
                arrow.RenderTransform = TranslateTransform(max(-limit, min(limit, want_x - x)), 0.0)
            else:
                limit = h / 2.0 - 10.0
                arrow.RenderTransform = TranslateTransform(0.0, max(-limit, min(limit, want_y - y)))
        Canvas.SetLeft(box, x)
        Canvas.SetTop(box, y)
        self._tween(box, UIElement.OpacityProperty, 1.0, TIP_FADE_MS)

    # ── сповіщення (toast) у правому нижньому куті вікна ────────
    def _show_toast(self, kind, title, text, ms=None, action=None):
        self._hide_toast()
        card, parts = self._toast_new(title, text)
        self._toast_card = card
        self._toast_parts = parts
        card.Opacity = 0.0
        self.ToastLayer.Children.Add(card)
        self._tween(card, UIElement.OpacityProperty, 1.0, TOAST_ANIM_MS)
        self._tween(card.RenderTransform, TranslateTransform.YProperty, 0.0, TOAST_ANIM_MS)
        if kind == u"busy":
            spin = DoubleAnimation(0.0, 360.0, Duration(TimeSpan.FromMilliseconds(TOAST_SPIN_MS)))
            spin.RepeatBehavior = RepeatBehavior.Forever
            parts["rot"].BeginAnimation(RotateTransform.AngleProperty, spin)
        else:
            self._toast_finish(kind, title, text, ms, action, grow=False)

    def _toast_new(self, title, text):
        card = Border()
        card.Width = TOAST_W
        card.CornerRadius = CornerRadius(TOAST_RADIUS)
        card.BorderThickness = Thickness(1)
        card.Background = self._tone_brush(TOAST_BG)
        card.BorderBrush = self._tone_brush(TOAST_BORDER)
        shadow = DropShadowEffect()
        shadow.BlurRadius = 24
        shadow.ShadowDepth = 6
        shadow.Direction = 270
        shadow.Opacity = 0.35
        card.Effect = shadow
        card.RenderTransform = TranslateTransform(0.0, TOAST_SHIFT_PX)

        root = WpfGrid()                                    # обрізаємо по заокругленню - для лінії внизу
        clip = RectangleGeometry()
        clip.RadiusX = clip.RadiusY = TOAST_RADIUS - 1.0

        def clip_to(s, e):
            clip.Rect = Rect(0.0, 0.0, root.ActualWidth, root.ActualHeight)

        root.SizeChanged += clip_to
        root.Clip = clip

        row = DockPanel()
        row.Margin = Thickness(16, 14, 16, 16)
        d = TOAST_ICON_D
        icon = WpfGrid()
        icon.Width = icon.Height = d
        icon.Margin = Thickness(0, 0, 12, 0)
        icon.VerticalAlignment = VerticalAlignment.Top
        DockPanel.SetDock(icon, Dock.Left)

        fill = WpfEllipse()                                 # заливка - росте з середини
        fill.RenderTransform = ScaleTransform(0.0, 0.0, d / 2.0, d / 2.0)
        icon.Children.Add(fill)

        ring = WpfEllipse()                                 # дуга спінера → повне коло
        ring.Stroke = SolidColorBrush(ColorConverter.ConvertFromString(TOAST_RING_IDLE))
        ring.StrokeThickness = TOAST_RING_PX
        ring.StrokeDashCap = PenLineCap.Round
        length = math.pi * (d - TOAST_RING_PX) / TOAST_RING_PX     # довжина кола в товщинах лінії
        dashes = DoubleCollection()
        dashes.Add(length)
        dashes.Add(length)
        ring.StrokeDashArray = dashes
        ring.StrokeDashOffset = length * (1.0 - TOAST_ARC)          # видно TOAST_ARC кола
        rot = RotateTransform(0.0, d / 2.0, d / 2.0)
        ring.RenderTransform = rot
        icon.Children.Add(ring)

        mark = WpfPath()                                    # галочка / знак оклику
        mark.Stroke = self._tone_brush(TOAST_MARK_COLOR)
        mark.StrokeThickness = TOAST_MARK_PX
        mark.StrokeStartLineCap = mark.StrokeEndLineCap = PenLineCap.Round
        mark.StrokeDashCap = PenLineCap.Round
        mark.StrokeLineJoin = PenLineJoin.Round
        icon.Children.Add(mark)
        row.Children.Add(icon)

        texts = StackPanel()
        texts.ClipToBounds = True
        head = TextBlock()
        head.Text = title
        head.FontSize = 13
        head.FontWeight = FontWeights.SemiBold
        head.Foreground = self._tone_brush(u"#FFFFFF")
        texts.Children.Add(head)
        body = TextBlock()
        body.Text = text
        body.FontSize = 12
        body.Margin = Thickness(0, 3, 0, 0)
        body.TextWrapping = TextWrapping.Wrap
        body.Foreground = self._tone_brush(u"#A1A1AA")
        texts.Children.Add(body)
        extra = Border()                                    # місце для кнопки «Відкрити папку»
        extra.Visibility = Visibility.Collapsed
        texts.Children.Add(extra)
        row.Children.Add(texts)
        root.Children.Add(row)

        line = Border()                                     # лінія відліку по нижній грані
        line.Height = TOAST_LINE_PX
        line.VerticalAlignment = VerticalAlignment.Bottom
        line.Background = self._tone_brush(TOAST_LINE_COLOR)
        line.RenderTransformOrigin = Point(0.0, 0.5)
        line.RenderTransform = ScaleTransform(1.0, 1.0)
        line.Visibility = Visibility.Collapsed
        root.Children.Add(line)

        card.Child = root
        parts = {"ring": ring, "rot": rot, "fill": fill, "mark": mark, "texts": texts,
                 "head": head, "body": body, "extra": extra, "line": line, "final": False}
        return card, parts

    def _toast_update(self, title=None, text=None):
        parts = getattr(self, "_toast_parts", None)
        if self._toast_card is None or not parts or parts["final"]:
            return
        if title is not None:
            parts["head"].Text = title
        if text is not None:
            parts["body"].Text = text

    def _toast_finish(self, kind, title, text, ms=None, action=None, grow=True):
        card = self._toast_card
        parts = getattr(self, "_toast_parts", None)
        if card is None or not parts or parts["final"]:
            self._show_toast(kind, title, text, ms, action)
            return
        parts["final"] = True
        ring = parts["ring"]
        if grow:
            close = DoubleAnimation(0.0, Duration(TimeSpan.FromMilliseconds(TOAST_CLOSE_MS)))
            ease = CubicEase()
            ease.EasingMode = EasingMode.EaseInOut
            close.EasingFunction = ease

            def closed(s, e):
                parts["rot"].BeginAnimation(RotateTransform.AngleProperty, None)
                self._toast_fill(parts, kind)

            close.Completed += closed
            ring.BeginAnimation(Shape.StrokeDashOffsetProperty, close)
        else:
            ring.StrokeDashOffset = 0.0
            self._toast_fill(parts, kind)
        self._toast_grow(parts, card, title, text, action, grow)
        if ms:
            line = parts["line"]
            line.Visibility = Visibility.Visible
            run = DoubleAnimation(1.0, 0.0, Duration(TimeSpan.FromMilliseconds(ms)))
            run.Completed += lambda s, e: self._hide_toast(card)
            line.RenderTransform.BeginAnimation(ScaleTransform.ScaleXProperty, run)

    def _toast_fill(self, parts, kind):
        tone = TOAST_TONES[kind]
        fill, ring, mark = parts["fill"], parts["ring"], parts["mark"]
        fill.Fill = self._tone_brush(tone)
        recolor = ColorAnimation(ColorConverter.ConvertFromString(tone),
                                 Duration(TimeSpan.FromMilliseconds(TOAST_FILL_MS / 2)))
        ring.Stroke.BeginAnimation(SolidColorBrush.ColorProperty, recolor)
        pop = BackEase()                                    # трохи «перелітає» і повертається
        pop.EasingMode = EasingMode.EaseOut
        pop.Amplitude = TOAST_FILL_POP
        for prop in (ScaleTransform.ScaleXProperty, ScaleTransform.ScaleYProperty):
            grow = DoubleAnimation(1.0, Duration(TimeSpan.FromMilliseconds(TOAST_FILL_MS)))
            grow.EasingFunction = pop
            fill.RenderTransform.BeginAnimation(prop, grow)

        data, length = TOAST_MARKS[kind]                    # знак малюється від початку до кінця
        mark.Data = WpfGeometry.Parse(data)
        dash = length / TOAST_MARK_PX + 1.0
        dashes = DoubleCollection()
        dashes.Add(dash)
        dashes.Add(dash)
        mark.StrokeDashArray = dashes
        mark.StrokeDashOffset = dash
        self._later(int(TOAST_FILL_MS * 0.55),
                    lambda: self._anim(mark, Shape.StrokeDashOffsetProperty, 0.0, TOAST_CHECK_MS))

    def _toast_grow(self, parts, card, title, text, action, grow):
        texts, head, body, extra = parts["texts"], parts["head"], parts["body"], parts["extra"]
        h0 = texts.ActualHeight
        head.Text = title
        body.Text = text
        if action is not None:
            extra.Child = self._toast_action(card, action)
            extra.Visibility = Visibility.Visible
        if not grow or h0 <= 0:
            return
        texts.BeginAnimation(FrameworkElement.HeightProperty, None)
        texts.Height = float("nan")
        texts.Measure(Size(texts.ActualWidth, float("inf")))
        h1 = texts.DesiredSize.Height                       # висота з новим текстом і кнопкою
        texts.Height = h0

        def grown(s, e):
            texts.BeginAnimation(FrameworkElement.HeightProperty, None)
            texts.Height = float("nan")

        self._tween(texts, FrameworkElement.HeightProperty, h1, TOAST_GROW_MS, grown)
        for part in (head, body, extra):
            part.Opacity = 0.0
            self._tween(part, UIElement.OpacityProperty, 1.0, TOAST_GROW_MS)

    def _toast_action(self, card, action):
        label, handler = action
        button = Border()
        button.Margin = Thickness(0, 10, 0, 0)
        button.HorizontalAlignment = HorizontalAlignment.Left
        button.CornerRadius = CornerRadius(6)
        button.Padding = Thickness(12, 5, 12, 5)
        button.Background = self._tone_brush(TOAST_ACTION_BG)
        button.Cursor = Cursors.Hand
        caption = TextBlock()
        caption.Text = label
        caption.FontSize = 12
        caption.FontWeight = FontWeights.Normal
        caption.Foreground = self._tone_brush(TOAST_ACTION_TEXT)
        button.Child = caption
        button.MouseEnter += lambda s, e: setattr(s, "Background", self._tone_brush(TOAST_ACTION_HOVER))
        button.MouseLeave += lambda s, e: setattr(s, "Background", self._tone_brush(TOAST_ACTION_BG))

        def clicked(s, e):
            self._hide_toast(card)
            handler()

        button.MouseLeftButtonUp += clicked
        return button

    def _hide_toast(self, card=None):
        card = card or self._toast_card
        layer = self.ToastLayer
        if card is None or not layer.Children.Contains(card):
            return
        if card is self._toast_card:
            self._toast_card = None
            self._toast_parts = None
        self._tween(card.RenderTransform, TranslateTransform.YProperty, TOAST_SHIFT_PX, TOAST_ANIM_MS)
        def removed(s, e):
            layer.Children.Remove(card)
            if layer.Children.Count == 0:                   # плашка зникла і нової немає
                self._tour_event(u"toast_gone")

        self._tween(card, UIElement.OpacityProperty, 0.0, TOAST_ANIM_MS, removed)

    # ── Спільні анімації та пензлі ──────────────────────────────

    def _animate_brush(self, target, prop, new_brush, final=None):
        old = target.GetValue(prop)
        old_color = getattr(old, "Color", None)
        end = final if final is not None else (lambda: new_brush)
        if old_color is None or old_color == new_brush.Color:
            target.SetValue(prop, end())
            return
        live = SolidColorBrush(old_color)
        target.SetValue(prop, live)
        anim = ColorAnimation(new_brush.Color, Duration(TimeSpan.FromMilliseconds(motion_ms(REFRESH_ANIM_MS))))
        anim.EasingFunction = ui_ease()

        def done(s, e):
            if target.GetValue(prop) is live:            # поки анімувалось, ніхто не змінив
                target.SetValue(prop, end())

        anim.Completed += done
        live.BeginAnimation(SolidColorBrush.ColorProperty, anim)

    def _animate(self, pill, block, width, height, opacity, done=None):
        duration = Duration(TimeSpan.FromMilliseconds(motion_ms(TAG_ANIM_MS)))
        ease = ui_ease(EasingMode.EaseInOut)              # плашка мітки розгортається / згортається
        for prop, to in ((Border.WidthProperty, width), (Border.HeightProperty, height)):
            animation = DoubleAnimation(to, duration)
            animation.EasingFunction = ease
            if done is not None and prop is Border.HeightProperty:
                animation.Completed += done
            pill.BeginAnimation(prop, animation)
        # текст: з'являється трохи пізніше, зникає трохи раніше за плашку
        fade = DoubleAnimation(opacity, Duration(TimeSpan.FromMilliseconds(TAG_ANIM_MS * 0.6)))
        if opacity > 0:
            fade.BeginTime = TimeSpan.FromMilliseconds(TAG_ANIM_MS * 0.4)
        block.BeginAnimation(TextBlock.OpacityProperty, fade)

    # ── вибір ───────────────────────────────────────────────────
    def _combine(self, tags, mode):
        if mode == "replace":
            return list(tags)
        if mode == "add":
            return self._selected + [t for t in tags if t not in self._selected]
        return [t for t in self._selected if t not in tags]

    def _tone_brush(self, color):
        key = u"tone " + color
        if key not in self._brush:
            self._brush[key] = wpf_brush(color)
        return self._brush[key]

    # ── відкриття / закриття блоку ─────────────────────────────
    def _tween(self, target, prop, to, ms, done=None):
        animation = DoubleAnimation(to, Duration(TimeSpan.FromMilliseconds(motion_ms(ms))))
        animation.EasingFunction = ui_ease()
        if done is not None:
            animation.Completed += done
        target.BeginAnimation(prop, animation)

    def _anim(self, target, prop, to, ms, ease_in=False):
        animation = DoubleAnimation(to, Duration(TimeSpan.FromMilliseconds(motion_ms(ms))))
        animation.EasingFunction = ui_ease(EasingMode.EaseInOut if ease_in else EasingMode.EaseOut)
        target.BeginAnimation(prop, animation)


# ════════════════════════════════════════════════════════════
# 08. ЗАПУСК (діагностика й головний блок)
# ════════════════════════════════════════════════════════════

if DEBUG_STALLS:
    import types
    _stall = {"depth": 0}

    def _timed(name, fn):
        def wrapper(*args, **kwargs):
            _stall["depth"] += 1
            t0 = time.time()
            try:
                return fn(*args, **kwargs)
            finally:
                _stall["depth"] -= 1
                ms = (time.time() - t0) * 1000.0
                if ms >= STALL_METHOD_MS:
                    print(u"{}{} - {:.0f} мс".format(u"    " * _stall["depth"], name, ms))
        wrapper.__name__ = fn.__name__
        return wrapper

    for _name, _fn in list(TepWindow.__dict__.items()):
        if isinstance(_fn, types.FunctionType) and not _name.startswith("__"):
            setattr(TepWindow, _name, _timed(_name, _fn))

if DEBUG_REPORT:
    from pyrevit import script
    output = script.get_output()
    print_report(run_analysis(doc, EXTRA_PARAMS, EXTRA_AREA_PARAMS), REPORT_OPTIONS)
else:
    if DEBUG_STALLS and PROBE_BARE:
        probe_bare()                                        # вікно ТЕП не відкриваємо
    else:
        if DEBUG_LAG:
            lag_calls, lag_busy = trace_lag(TepWindow)     # обгортаємо до створення вікна
        if USE_GPU:
            from System.Windows.Interop import RenderMode
            old_render_mode = RenderOptions.ProcessRenderMode
            RenderOptions.ProcessRenderMode = RenderMode.Default   # Revit вимикає відеокарту для WPF - вмикаємо для нашого вікна
        window = TepWindow(os.path.join(os.path.dirname(__file__), XAML_FILE))
        if USE_GPU:
            def restore_render_mode(sender, args):
                RenderOptions.ProcessRenderMode = old_render_mode   # вікно закрили - повертаємо, як було в Revit
            window.Closed += restore_render_mode
        window.Show()
        if DEBUG_RENDER_INFO:
            from System.Windows.Media import RenderCapability
            src = PresentationSource.FromVisual(window)
            print(u"WPF: рівень відеокарти {}, режим процесу {}, режим вікна {}".format(
                RenderCapability.Tier >> 16, RenderOptions.ProcessRenderMode,
                src.CompositionTarget.RenderMode if src is not None else None))
        if DEBUG_LAYERS:
            arm_probe_key(window)
        if DEBUG_LAG:
            watch_lag(window, lag_calls, lag_busy)
        if DEBUG_STALLS:
            probe_render(window)