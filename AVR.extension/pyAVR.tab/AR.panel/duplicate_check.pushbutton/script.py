# -*- coding: utf-8 -*-

# ════════════════════════════════════════════════════════════
# 01. IMPORTS
# ════════════════════════════════════════════════════════════
from Autodesk.Revit.DB import *
from Autodesk.Revit.UI import (TaskDialog, TaskDialogCommandLinkId, TaskDialogCommonButtons,
                               TaskDialogResult)
import json
import math
import random
import re
import time
from Autodesk.Revit.UI import IExternalEventHandler, ExternalEvent
import clr
clr.AddReference("PresentationCore")
clr.AddReference("PresentationFramework")
clr.AddReference("WindowsBase")
import os
from System import TimeSpan
from System.Collections.Generic import List
from System.Windows import (Window, Visibility, Thickness, CornerRadius, VerticalAlignment, HorizontalAlignment,
                            TextWrapping, TextTrimming, TextAlignment, FontWeights, GridLength, SystemParameters,
                            Point, Rect, Size as WpfSize, Duration, UIElement, FrameworkElement)
from System.Windows.Controls import (Border, Canvas, ColumnDefinition, RowDefinition, DockPanel, Dock,
                                     Grid as WpfGrid, Panel as WpfPanel, Image as WpfImage, Orientation,
                                     StackPanel, TextBlock, TextBox, Button, ScrollViewer, WrapPanel, Viewport3D,
                                     ScrollChangedEventHandler)
from System.Windows.Input import Cursors, Key, Keyboard
from System.Windows.Interop import WindowInteropHelper
from System.Windows.Shapes import Path as WpfPath, Ellipse as WpfEllipse, Rectangle as WpfRectangle, Shape
from System.Windows.Media import (SolidColorBrush, ColorConverter, Color as WpfColor, RenderOptions, Stretch,
                                  Geometry as WpfGeometry, StreamGeometry, SweepDirection, DoubleCollection,
                                  PenLineCap, PenLineJoin, ScaleTransform, TranslateTransform, RotateTransform,
                                  RectangleGeometry, CompositionTarget,
                                  BitmapScalingMode, GeometryGroup, LinearGradientBrush, GradientStop,
                                  RadialGradientBrush, GradientStopCollection, BrushMappingMode, Colors, PixelFormats)
from System.Windows.Media.Animation import DoubleAnimation, ColorAnimation, CubicEase, QuinticEase, SineEase, EasingMode, RepeatBehavior
from System.Windows.Media.Imaging import RenderTargetBitmap
from System.Windows.Media.Effects import BlurEffect
from System.Windows.Media.Media3D import (Point3D, Vector3D, Point3DCollection, MeshGeometry3D, GeometryModel3D,
                                          Model3DGroup, ModelVisual3D, DiffuseMaterial, AmbientLight,
                                          OrthographicCamera)
from System.Windows.Threading import DispatcherTimer
from pyrevit.framework import wpf
from pyrevit import script


# ════════════════════════════════════════════════════════════
# 02. БІБЛІОТЕКИ ТА ЗАПАСНІ КОПІЇ
# ════════════════════════════════════════════════════════════
try:
    from value_conversion import convert_feet_to_m as to_meters
    LIB_STATUS = u"lib/ розширення"
except ImportError:
    LIB_STATUS = u"вбудовані копії"

    def to_meters(value_internal):
        return value_internal * 0.3048


# ════════════════════════════════════════════════════════════
# 03. НАЛАШТУВАННЯ (режими роботи)
# ════════════════════════════════════════════════════════════
DEBUG_REPORT = False                # True - звіт у вікні pyRevit; False - вікно програми
LEGACY_DIALOG = False               # True - замість вікна старий діалог зі скрипта Dynamo (тимчасово)
REPORT_OPTIONS = {
    "categories": True,             # блок 2: скільки елементів зібрано
    "excluded":   True,             # блок 2: що не перевіряємо і чому
    "elements":   False,            # блок 2: усі дані по кожному елементу (для малої моделі)
    "warnings":   True,             # блок 3: групи з попереджень Revit
    "exact":      True,             # блок 4: точні копії
    "overlap":    True,             # блоки 5-6: накладання за геометрією
    "merged":     True,             # блок 7: скільки попереджень підтверджено блоками 4 і 6
    "deletion":   True,             # блок 8: пропозиція і чи можна видаляти - колонки в таблицях
}

# ── Точні копії (блок 4): наскільки можуть відрізнятися ──
EXACT_TOL_MM    = 1.0               # координати й габарит, мм
EXACT_ANGLE_DEG = 0.1               # поворот, градуси

# ── Накладання (блоки 5-6) ──
OVERLAP_CATEGORIES = [              # що з чим порівнюємо (назви - як у CATEGORIES_TO_CHECK)
    [u"Стіни"],
    [u"Перекриття", u"Фундаменти"],   # плита фундаменту під перекриттям - теж накладання
    [u"Балки"],
    [u"Несучі колони", u"Архітектурні колони"],
]
OVERLAP_FULL_RATIO   = 0.95         # спільний об'єм / об'єм меншого елемента: від цього - «повне»
OVERLAP_MIN_M3       = 0.001        # менше (1 літр) - дотик, а не накладання
OVERLAP_PARALLEL_DEG = 1.0          # стіни під більшим кутом - з'єднання, а не копії
LINE_CATEGORIES = [                 # лінії: шукаємо ті, що лежать одна на одній (об'єму в них немає)
    [u"Лінії моделі"],
    [u"Розділювачі приміщень"],
]
LINE_MIN_MM = 10.0                  # спільна ділянка коротша - лінії лише торкаються кінцями

# ── Показ і видалення (блок 8) ──
CHECK_VIEW_NAME     = u"Д_3D_Перевірка на дублікати"
CHECK_VIEW_TEMPLATE = u"AVR_Д_3D"
SECTION_MARGIN_MM   = 1000.0        # секційний бокс - на стільки ширший за елементи в усі боки
DEBUG_SHOW_IDS      = []            # тест: показати ці Id у виді перевірки, напр. [5921541, 5921547]
DEBUG_DELETE_IDS    = []            # тест: видалити ці Id (лише ті, що є в знахідках)

# ── Вікно ──
XAML_FILE = u"DuplicateWindow.xaml"
USE_GPU   = True                    # як у ТЕП: Revit малює WPF процесором - для нашого вікна вмикаємо відеокарту

# ── Що перевіряємо (зайве - закоментувати) ──
CATEGORIES_TO_CHECK = [
    (BuiltInCategory.OST_Walls,               u"Стіни"),
    (BuiltInCategory.OST_Floors,              u"Перекриття"),
    (BuiltInCategory.OST_StructuralColumns,   u"Несучі колони"),
    (BuiltInCategory.OST_Columns,             u"Архітектурні колони"),
    (BuiltInCategory.OST_StructuralFraming,   u"Балки"),
    (BuiltInCategory.OST_Doors,               u"Двері"),
    (BuiltInCategory.OST_Windows,             u"Вікна"),
    (BuiltInCategory.OST_GenericModel,        u"Узагальнені моделі"),
    (BuiltInCategory.OST_Furniture,           u"Меблі"),
    (BuiltInCategory.OST_MechanicalEquipment, u"Механічне обладнання"),
    (BuiltInCategory.OST_PlumbingFixtures,    u"Сантехніка"),
    (BuiltInCategory.OST_LightingFixtures,    u"Світильники"),
    (BuiltInCategory.OST_SpecialityEquipment, u"Спеціальне обладнання"),
    (BuiltInCategory.OST_StructuralFoundation, u"Фундаменти"),
    (BuiltInCategory.OST_Lines,               u"Лінії моделі"),
    (BuiltInCategory.OST_RoomSeparationLines, u"Розділювачі приміщень"),
]

# ── Попередження Revit: які типи беремо ──
KIND_IDENTICAL = u"identical"
KIND_OVERLAP   = u"overlap"
KINDS_TO_CHECK = [KIND_IDENTICAL, KIND_OVERLAP]   # прибрати KIND_OVERLAP - часткові накладання не чіпаємо
DEBUG_IDS = []                                    # Id елементів, чиї картки показати повністю, напр. [6189866, 6642414]
REPORT_MAX_ROWS = 300                             # довші таблиці обрізаємо: вікно pyRevit на них гальмує


# ════════════════════════════════════════════════════════════
# 04. ГЛОБАЛЬНІ ЗМІННІ
# ════════════════════════════════════════════════════════════
doc    = __revit__.ActiveUIDocument.Document
output = None


# ════════════════════════════════════════════════════════════
# 05. КОНСТАНТИ
# ════════════════════════════════════════════════════════════

# ── Елементи ────────────────────────────────────────────────
LOC_POINT = u"point"                # меблі, двері, колони
LOC_CURVE = u"curve"                # стіни, балки
LOC_NONE  = u"none"                 # перекриття: місце визначаємо за габаритом і геометрією
LEVEL_PARAMS = [                    # якщо в елемента немає LevelId (напр. балки)
    BuiltInParameter.INSTANCE_REFERENCE_LEVEL_PARAM,
    BuiltInParameter.FAMILY_LEVEL_PARAM,
    BuiltInParameter.INSTANCE_SCHEDULE_ONLY_LEVEL_PARAM,
]
MAIN_MODEL = u"Main model"
MM_PER_FT  = 304.8
M3_PER_FT3 = 0.0283168466
GEOMETRY_OPTIONS = Options()
FLIP_PROPS = ("HandFlipped", "FacingFlipped", "Mirrored", "Flipped")   # віддзеркалення: двері, вікна, стіни
NO_VALUE   = u"-"

# ── Чому елемент не перевіряємо ─────────────────────────────
EXCL_NESTED   = u"вкладений в інше сімейство - перевіряємо батьківське"
EXCL_VIEW     = u"лінія виду (детальна) - не модель"
EXCL_STACKED  = u"частина складеної стіни - перевіряємо всю стіну"
EXCL_NO_BOX   = u"немає геометрії в моделі"
EXCL_CATEGORY = u"категорії немає в CATEGORIES_TO_CHECK"

# ── Знахідки: звідки і наскільки впевнені ───────────────────
SRC_WARNING   = u"Попередження Revit"
SRC_EXACT     = u"Точні копії"
MSG_EXACT_POINT = u"Той самий тип, точка, поворот і габарит"
MSG_EXACT_CURVE = u"Той самий тип, лінія розташування і габарит"
MSG_OTHER_HOST  = u" / хости різні"
MSG_WARNED      = u" / є попередження Revit"
SRC_OVERLAP     = u"Накладання"
MSG_FULL        = u"Повне накладання: {:.0f}% меншого елемента, {:.3f} м³"
MSG_PART        = u"Часткове накладання: {:.0f}% меншого елемента, {:.3f} м³"
MSG_SAME_SHAPE  = u"Той самий тип і однакова геометрія, {:.3f} м³"
MSG_MIRRORED    = u" / віддзеркалений"
MSG_LINE_SAME   = u"Лінії збігаються, {:.3f} м"
MSG_LINE_FULL   = u"Лінія повністю лежить на іншій: {:.3f} м"
MSG_LINE_PART   = u"Лінії частково лежать одна на одній: {:.0f}% коротшої, {:.3f} м"
TRUST_EXACT   = u"exact"            # можна видаляти (з'явиться у блоках 4 і 6)
TRUST_OVERLAP = u"overlap"          # лише перегляд (блок 6)
TRUST_SUSPECT = u"suspect"          # лише попередження
TRUST_LABEL = {
    TRUST_EXACT:   u"Точний дублікат",
    TRUST_OVERLAP: u"Накладання",
    TRUST_SUSPECT: u"Підозра",
}

# ── Попередження Revit ──────────────────────────────────────
WARN_IDENTICAL_TEXT = u"there are identical instances in the same place"
WARN_OVERLAP_RE     = re.compile(u"highlighted [a-z]+ overlap")
KIND_LABEL = {
    KIND_IDENTICAL: u"Однакові в одному місці",
    KIND_OVERLAP:   u"Накладаються",
}

# ── Який елемент лишається ──────────────────────────────────
KEEP_OLDEST = u"oldest"             # найменший Id (у Dynamo: IN[0] = True)
KEEP_NEWEST = u"newest"             # найбільший Id (у Dynamo: IN[0] = False)
KEEP_LABEL = {
    KEEP_OLDEST: u"Залишити найстаріші",
    KEEP_NEWEST: u"Залишити найновіші",
}

# ── Чому елемент не видаляємо ───────────────────────────────
SKIP_LEVEL      = u"це рівень - разом з ним зникло б усе, що на ньому стоїть"
SKIP_NESTED     = u"вкладений в інше сімейство - окремо не видаляється"
SKIP_OWNED      = u"зайнятий іншим користувачем"
SKIP_LOCKED     = u"Revit не дозволяє видалити"
SKIP_HOSTS_KEPT = u"разом з ним зник би елемент, який треба залишити"

# ── Запис у Revit ───────────────────────────────────────────
DELETE_TRANSACTION = u"AVR: видалення дублікатів"

# ── Показ і видалення (блок 8) ──────────────────────────────
SHOW_TRANSACTION = u"AVR: вид перевірки дублікатів"
KEEP_HINT     = u"лишити"
DELETE_OK     = u"можна"
WARN_IN_GROUP = u"у групі Revit «{}» - зміниться лише цей екземпляр групи"
WARN_HOSTED   = u"разом зникнуть розміщені в ньому елементи: {}"
WARN_HOSTED_COPIES = u"разом зникнуть розміщені в ньому елементи: {} (з них з точною копією: {})"
GONE          = u"елемента вже немає в моделі"
NO_TEMPLATE   = u"Шаблон виду «{}» не знайдено - вид без шаблону"
ERR_ALL       = u"«{}»: позначено всі елементи групи - один має лишитися"
NOT_FOUND     = u"цього елемента немає серед знахідок"

# ── Вікно ───────────────────────────────────────────────────
JOB_NAME        = u"AVR: Видалення дублікатів"
UI_COLOR_TEXT   = u"#FFFFFF"
UI_COLOR_BUTTON = u"#A8A8B0"        # назви кнопок
UI_COLOR_MUTED  = u"#878787"
UI_COLOR_ACCENT = u"#6D5DFB"
UI_COLOR_CARD   = u"#181818"
UI_COLOR_BORDER = u"#55555A"
UI_COLOR_GRID   = u"#2C2C30"        # лінії таблички - як в інформаційній картці ТЕП
UI_COLOR_HEAD   = u"#0FFFFFFF"      # сіра заливка клітинок з назвою та Id
UI_COLOR_PLAQUE = u"#33E5484D"      # «Буде видалено»: червона, щоб не плутати з фіолетовим вибором
UI_COLOR_DANGER = u"#E5484D"
UI_COLOR_DANGER_TEXT = u"#FF6B70"   # текст плашки: світліший червоний, щоб читався на темному
UI_SOURCES = [                      # групи карток - у такому порядку; назва - у заголовку й у фільтрі
    (SRC_EXACT,   u"Точні дублікати"),
    (SRC_WARNING, u"Попередження Revit"),
    (SRC_OVERLAP, u"Накладання"),
]
UI_HIDDEN_SOURCES = [SRC_OVERLAP]   # вимкнено у фільтрі, коли вікно відкривається
UI_WARNING_TITLES = {               # яке саме попередження - окрема група карток
    KIND_LABEL[KIND_IDENTICAL]: u"Попередження Revit: однакові елементи в одному місці",
    KIND_LABEL[KIND_OVERLAP]:   u"Попередження Revit: елементи накладаються",
}
UI_INFO_READY   = u"Клік по картці - обрати її для видалення. Плашку «Буде видалено» можна перетягнути або клікнути, щоб перенести на інший елемент."
UI_INFO_BUSY    = u"Revit працює…"
UI_INFO_SHOWN   = u"Показано у виді «{}»: {} ел."
UI_INFO_DELETED = u"Видалено: {} / разом з ними: {} / не вдалося: {} / пропущено: {}. Скасувати - Ctrl+Z у Revit."
UI_LOAD_ERROR   = u"Не вдалося перевірити модель:\n{}"
UI_INFO_ERROR   = u"Помилка: {}"
UI_CONFIRM_TITLE  = u"Видалити елементів: {}?"
UI_CONFIRM_HOSTED = u"Разом зникнуть розміщені в них елементи (двері, вікна тощо): {}."
UI_CONFIRM_GROUP  = u"З них у групах Revit: {}."
UI_ERASE_TEXT   = u"Файл «{}», елементів: {}."
UI_ERASE_STAGES = (u"Видалення в Revit", u"Перевірка моделі")
UI_ERASE_DONE   = u"Видалено: {}"
UI_ERASE_NONE   = u"нічого не видалено, не вдалося: {}, пропущено: {}"

UI_SHOW         = u"Показати"
UI_PLAQUE       = u"Буде видалено"
UI_IN_GROUP     = u"Група Revit: «{}»"
UI_METER_TITLE  = u"Усього проблем"
UI_METER_FIXED  = u"виправлено: {} з {}"
UI_METER_NONE   = u"ще нічого не виправлено"
UI_METER_SHARE  = u"{} шт., {} %"
UI_TIP_PICK     = u"Обрати за типом проблеми"
UI_TIP_FILTER   = u"Фільтр"
UI_TIP_REFRESH  = u"Оновити"
UI_WARNED       = u"Є попередження Revit"
UI_PHASE        = u"створено: {}, {}"
UI_PHASE_GONE   = u"знесено: {}"
UI_PHASE_STAYS  = u"не знесено"
UI_PHASE_DIFF   = u"Фази різні: можливо, потрібно задати знесення, а не видаляти"
UI_EMPTY        = u"Дублікатів не знайдено"
UI_EMPTY_SEARCH = u"Нічого не знайдено за «{}»"
UI_LINKS_RED    = u"Червоним - те, що зникне при видаленні"
UI_LINKS_MORE   = u"ще {}"
UI_INFO_FREE    = u"видалення не зачепить інших елементів"
UI_INFO_LOCKED  = u"видалити не можна: {}"
UI_NO_PICTURE   = u"Немає зображення"
UI_CANT_DELETE  = u"Елемент {} не можна видалити: {}"
UI_THICKNESS    = u"{:.0f} мм"

# ── Вікно: картка (розміри й анімація - як у виборі файлів для PDF у ТЕП) ──
CARD_W           = 320.0
CARD_RADIUS      = 8.0
CARD_PAD         = 7.0
CARD_GAP         = 12.0
CARD_COLUMNS     = 3                # більше елементів у знахідці - наступний ряд таблички
CARD_BATCH       = 8                # стільки карток будуємо за один крок, щоб вікно не завмирало
PICTURE_H        = 140.0
PLAQUE_H         = 24.0
DOT_D            = 20.0             # кружечок з галочкою у вирізі картки
DOT_INSET        = 1.0
NOTCH_GAP        = 4.0
NOTCH_SHOULDER   = 6.0
NOTCH_MS         = 200
CHECK_MS         = 180
PLAQUE_MS        = 200
MENU_GROW_H_MS   = 240              # «Правила» й «Фільтр» - як «Готовність» у ТЕП: 1) вікно росте з кнопки вниз
MENU_GROW_W_MS   = 260              #    2) розходиться в боки; 3) проявляється вміст
MENU_TEXT_MS     = 220
MENU_CLOSE_MS    = 200
MENU_GAP         = 12.0             # від кнопки до верху вікна
MENU_RADIUS      = 10.0
MENU_FILLET      = 6.0              # увігнуті заокруглення там, де вікно сходиться з кнопкою
MENU_SPREAD      = 1000.0
MENU_W           = 340.0
MENU_BG          = u"#1E1E21"
SEEK_SHUT        = 34.0             # пошук: коло, що стає полем
SEEK_OPEN        = 240.0
SEEK_SPRING      = (0.112, 0.66)    # жорсткість і затухання за кадр (1/60 с)
SEEK_PRESS_MS    = 90               # спершу стискається, потім розкривається
SEEK_LEAN        = (110.0, 4.5)     # тягнеться до курсора: з якої відстані й найбільше на скільки px
SEEK_BUSY_MS     = 340
SCROLL_FADE_PX   = 24.0             # край списку плавно зникає там, де є що прокрутити
SCROLL_FADE_TOP  = 84.0             # картки зверху: довше затемнення, під плашкою групи
TABLE_RADIUS     = 8.0
DROP_MS          = 150              # поява місця, куди можна покласти плашку
SECTION_H        = 48.0             # висота рядка із заголовком групи
SCROLL_MS        = 450              # прокрутка до початку групи
SECTION_STICK_PX = 12.0             # на такому шляху рядок з лінією стає плашкою
TAG_MS           = 250              # фільтр: тег переїжджає між групами (Animated Tags)
TIP_DELAY_MS     = 400              # підказка: затримка, поява, відступ - як у ТЕП
TIP_FADE_MS      = 120
TIP_GAP_PX       = 4.0
TIP_MAX_W        = 320.0
WARN_COLOR       = u"#F5A524"       # точка в чіпі «Є попередження Revit»
WARN_DOT         = 14.0             # точка виростає у знак оклику (Dot Morph)
WARN_DOT_FROM    = 0.36
WARN_MS          = 260
LINK_NODE        = (108.0, 56.0)    # схема залежностей: вузол, відступи між вузлами й рівнями
LINK_GAP         = 10.0
LINK_LEVEL       = 36.0
LINK_CHILDREN    = 4                # більше залежних - вузол «ще N»
LINK_DRAW_MS     = 450
LINK_ICON        = u"M11,8.2 V11 M6.4,13.4 V11 H15.6 V13.4 M9.7,6.6 A1.3,1.3 0 1 1 12.3,6.6 A1.3,1.3 0 1 1 9.7,6.6 M5.1,14.9 A1.3,1.3 0 1 1 7.7,14.9 A1.3,1.3 0 1 1 5.1,14.9 M14.3,14.9 A1.3,1.3 0 1 1 16.9,14.9 A1.3,1.3 0 1 1 14.3,14.9"
TRASH_W          = 44.0             # смітник: згорнутий і з кнопками «так / ні»
TRASH_OPEN_W     = 154.0
TRASH_MS         = 220
TRASH_LID        = (-24.0, -1.2, -1.6)      # відкрита кришка: кут, зсув по X та Y (сітка іконки 12×12)
TRASH_DONE_MS    = 1600             # скільки показуємо «окей»
ICON_STROKE      = 1.3333           # одна товщина для всіх іконок: 1 у сітці 12×12, збільшеній до 16 px (правило ТЕП)
LIGHT_COLOR      = (255, 70, 95)    # світло на краю смітника (Specular Button), червоне
LIGHT_TURN_S     = 5.0              # одне коло навколо смітника, с
LIGHT_SIZE       = (10.0, 34.0)     # довжина відблиску і згасання, градуси навколо кнопки
LIGHT_BACK       = 0.45             # слабший відблиск навпроти
SKELETON_MIN_S   = 4.0              # скелетон (як у ТЕП): показуємо не менше, рахуючи від появи вікна
SKELETON_FADE_MS = 300
SKELETON_START_DELAY_MS = 250
SKELETON_PULSE   = (1000, 0.5)      # пів періоду, мс, і найменша яскравість
SKELETON_PART_S  = 0.06             # стільки Revit рахує за раз; далі вікно встигає перемалюватися
GLITCH_SPEED     = 1.0              # назва вікна (Glitch Text, slices): більше число - повільніше
GLITCH_POWER     = 0.5              # як часто й далеко смикається, 0..1
GLITCH_OFFSET    = 7.0              # зсув смуг, px
GLITCH_STOPS     = [(20, 50), (10, 60), (15, 55), (25, 35), (30, 40), (40, 20), (10, 60), (15, 55), (25, 35), (30, 40),
                    (20, 50), (10, 60), (15, 55), (25, 35), (30, 40), (40, 20), (20, 50), (10, 60), (15, 55), (25, 35), (30, 40)]
METER_COLORS     = {                # лічильник проблем (Context Meter): фіолетовий, помаранчевий і зелений із заливок ТЕП
    SRC_EXACT:   u"#6D5DFB",
    SRC_WARNING: u"#F97316",
    SRC_OVERLAP: u"#0ED9B3",
}
METER_EMPTY      = u"#2E2E33"       # уже виправлене
METER_SEGMENTS   = 48
METER_RING       = 44.0             # діаметр кола з поділками
METER_INNER      = (15.0, 13.0)     # внутрішній край поділки: звичайної і підсвіченої
METER_W          = (52.0, 494.0)    # коло і розгорнутий
METER_BY_FILTER  = [SRC_OVERLAP]    # ці типи коло рахує лише тоді, коли вони ввімкнені у фільтрі
METER_MS         = 360
SPOT_COLOR       = (109, 93, 251)   # край карток біля курсора (Chroma Grid), фіолетовий
SPOT_RADIUS      = 260.0
SPOT_SOFT        = 0.6              # 0 - чітке коло, 1 - м'яке сяйво
SPOT_FOLLOW      = 0.45             # як плавно йде за курсором
SPOT_FADE        = 0.6              # згасання, коли курсор вийшов, с
ERASE_MS         = (450, 450, 350)  # рамка-прогрес: до видалення, до перевірки, до кінця
ERASE_TO         = (0.35, 0.7, 1.0)
ERASE_HOLD_MS    = 900
ERASE_BLUR_PX    = 14.0
ERASE_DIM        = 0.6
DRAG_START_PX    = 4.0              # менший рух миші - це клік, а не перетягування
GROUP_ICON = [                      # іконка «у групі» 16×16: рамка, кути, два елементи
    (u"M4.4,2.2 H11.6 M4.4,13.8 H11.6 M2.2,4.4 V11.6 M13.8,4.4 V11.6", True),
    (u"M0.7,0.7 H3.7 V3.7 H0.7 Z M12.3,0.7 H15.3 V3.7 H12.3 Z M0.7,12.3 H3.7 V15.3 H0.7 Z M12.3,12.3 H15.3 V15.3 H12.3 Z", False),
    (u"M5,5 H9 V9 H5 Z M9,7 H11 V11 H7 V9", False),
]

# ── Вікно: зображення на картці ──
PIC_LAYERS = u"layers"              # стіна, перекриття - «пиріг»
PIC_LINE   = u"line"                # лінія - колір, товщина і штрих
PIC_SHAPE  = u"shape"               # сімейство - геометрія в ізометрії
PIC_NONE   = u"none"
LAYER_MIN_PX = 3.0                  # тонкі шари (плівка, фарба) теж мають бути видимі
PAPER        = u"#C9C9CE"           # фон картинки
FACE         = u"#E6E6EA"           # грані (Hidden Line): трохи світліші за фон
INK          = u"#1A1A1A"           # ребра
INK_PX       = 0.7                  # тонкі лінії - як Thin Lines у Revit
HATCH_INK    = u"#6E6E74"           # штриховка матеріалу
HATCH_PX     = 0.45
HATCH_PX_PER_MM = 3.0               # штриховка на папері (drafting): мм -> px
WALL_SAMPLE_MM  = 1000.0            # шматок стіни на картинці: довжина й висота; товщина - справжня
HATCH_MODEL_PX  = 0.1               # штриховка моделі на «пирозі»: мм -> px
HATCH_MIN_PX    = 3.0               # густіша злилася б у пляму - розріджуємо
HATCH_MAX       = 5000              # не більше штрихів на одну картинку
CUT_CATEGORIES  = [u"Несучі колони", u"Архітектурні колони", u"Балки"]    # торець показуємо як розріз
PICTURE_SCALE = 3                   # малюємо втричі більшим і зменшуємо - рівні лінії
SHAPE_TRIES = [                     # (деталізація, точність сітки, найбільше трикутників, чи можна показати частину)
    (ViewDetailLevel.Medium, 0.3, 8000, False),
    (ViewDetailLevel.Fine,   0.3, 8000, False),
    (ViewDetailLevel.Coarse, 0.3, 8000, False),
    (ViewDetailLevel.Medium, 0.0, 40000, True),     # дуже складне сімейство: спершу найбільші тіла
    (ViewDetailLevel.Fine,   0.0, 40000, True),
]
MESH_EDGE_COS = 0.866               # імпортована сітка: ребро - там, де злам більший за 30°
SHAPE_BIAS_PX = 0.8                 # ребро трохи ближче до глядача, ніж його грані
PX_PER_MM    = 3.78                 # штрих лінії: мм на папері -> px

# ── Правила: який елемент видаляти (вище - важливіше) ──
RULE_SIZE, RULE_GROUP, RULE_NEW, RULE_OLD, RULE_HOSTED, RULE_MIRROR = "size", "group", "new", "old", "hosted", "mirror"
RULES = [                           # порядок за замовчуванням; людина міняє його у вікні
    (RULE_SIZE,   u"Видаляти менший"),
    (RULE_GROUP,  u"Видаляти той, що не в групі"),
    (RULE_NEW,    u"Видаляти новіший (більший Id)"),
    (RULE_OLD,    u"Видаляти старіший (менший Id)"),
    (RULE_HOSTED, u"Видаляти той, з яким зникне менше елементів"),
    (RULE_MIRROR, u"Видаляти віддзеркалений"),
]
RULE_LINE     = "line"             # розділювач: правила під ним не діють
RULES_FILE    = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "AVR_Duplicates", "rules.json")
RULE_STEP     = 38.0                # висота рядка разом з відступом
RULE_LINE_H   = 26.0
UI_RULE_LINE  = u"нижче не діють"
RULE_FADED    = 0.45
UI_MIRRORED   = u"віддзеркалений"
UI_FLIPPED    = u"розвернутий (Flip)"

# ── Діалог і звіт ───────────────────────────────────────────
COLOR_OK   = u"#3FA34D"
COLOR_WARN = u"#E8A33D"
COLOR_ERR  = u"#E52320"
TITLE        = u"Робота з дублікатами"
ASK_TEXT     = u"Знайдено попереджень про дублікати: {}"
ASK_CONTENT  = u"Який елемент залишити в кожній групі?"
ASK_OPTION   = u"Буде видалено: {}. Разом з ними зникнуть розміщені в них сімейства: {}. Пропущено: {}."
NONE_TEXT    = u"Дублікатів не знайдено"
NOT_ENGLISH  = (u"Мова Revit - {}. Дублікати шукаються за англійським текстом попереджень, "
                u"тому результат може бути неповним. Запустіть Revit англійською.")
ROLLED_BACK  = u"Revit скасував видалення - модель не змінено"


# ════════════════════════════════════════════════════════════
# 06. ФУНКЦІЇ
# ════════════════════════════════════════════════════════════


# ── Revit Data: елементи та їх Id ───────────────────────────


def id_value(element_id):
    if hasattr(element_id, "Value"):                        # Revit 2024+; у 2026 IntegerValue вже немає
        return element_id.Value
    return element_id.IntegerValue


def is_valid_id(element_id):
    return element_id is not None and id_value(element_id) > 0


def fmt_point(point):
    return u"; ".join(u"{:.3f}".format(to_meters(v)) for v in point)


def count_by(items, key):
    counts = {}
    for item in items:
        counts[item[key]] = counts.get(item[key], 0) + 1
    return counts


def element_name(element):
    parts = []
    symbol = getattr(element, "Symbol", None)
    if symbol is not None:
        parts.append(symbol.FamilyName)
    try:
        parts.append(element.Name)
    except Exception:
        pass
    return u": ".join(p for p in parts if p)


def element_info(document, element_id):
    element = document.GetElement(element_id)
    category = element.Category if element is not None else None
    level = document.GetElement(element.LevelId) if element is not None else None
    return {
        "id":       element_id,
        "category": category.Name if category is not None else u"-",
        "name":     element_name(element) if element is not None else u"-",
        "level":    level.Name if level is not None else u"-",
    }


def hosted_ids(element):
    found = element.GetDependentElements(ElementClassFilter(FamilyInstance))
    own = id_value(element.Id)
    return set(id_value(i) for i in found if id_value(i) != own)


def is_english_revit(document):
    return document.Application.Language.ToString().startswith("English")


# ── Revit Data: картка елемента для перевірки ───────────────


def element_level(document, element):
    level = document.GetElement(element.LevelId)
    if level is not None:
        return level.Name
    for bip in LEVEL_PARAMS:
        param = element.get_Parameter(bip)
        if param is not None and is_valid_id(param.AsElementId()):
            level = document.GetElement(param.AsElementId())
            if level is not None:
                return level.Name
    return NO_VALUE


def xyz_tuple(xyz):
    return (xyz.X, xyz.Y, xyz.Z)


def element_location(element):
    location = element.Location
    if isinstance(location, LocationPoint):
        try:
            rotation = location.Rotation
        except Exception:                                   # деякі сімейства не мають повороту
            rotation = None
        return {"kind": LOC_POINT, "points": [xyz_tuple(location.Point)], "rotation": rotation}
    if isinstance(location, LocationCurve):
        curve = location.Curve
        points = [xyz_tuple(curve.GetEndPoint(i)) for i in (0, 1)] if curve.IsBound else []
        return {"kind": LOC_CURVE, "points": points, "rotation": None, "straight": isinstance(curve, Line)}
    return {"kind": LOC_NONE, "points": [], "rotation": None}


def element_box(element):
    box = element.get_BoundingBox(None)
    if box is None:
        return None
    return xyz_tuple(box.Min), xyz_tuple(box.Max)


def element_phases(element, phase_order):
    created = phase_order.get(id_value(element.CreatedPhaseId))
    demolished = phase_order.get(id_value(element.DemolishedPhaseId))
    return created, demolished                              # номери фаз; demolished = None - не знесений


def exclude_reason(element, box):
    if getattr(element, "ViewSpecific", False):
        return EXCL_VIEW                                    # детальні лінії потрапляють у ту саму категорію
    if getattr(element, "SuperComponent", None) is not None:
        return EXCL_NESTED
    if getattr(element, "IsStackedWallMember", False):
        return EXCL_STACKED
    if box is None:
        return EXCL_NO_BOX
    return None


def element_flip(element):
    flips = []
    for name in FLIP_PROPS:
        try:
            flips.append(getattr(element, name, None))
        except Exception:                                   # властивість є, але Revit не дав її прочитати
            flips.append(None)
    return tuple(flips)


def element_parent(element):
    parent = getattr(element, "SuperComponent", None)
    return id_value(parent.Id) if parent is not None else None


def group_name(document, element):
    if not is_valid_id(element.GroupId):
        return None
    group = document.GetElement(element.GroupId)
    return group.Name if group is not None else NO_VALUE


def element_card(document, element, category, phase_order):
    box = element_box(element)
    option = element.DesignOption
    host = getattr(element, "Host", None)
    return {
        "id":       element.Id,
        "value":    id_value(element.Id),
        "category": category,
        "name":     element_name(element),
        "type_id":  id_value(element.GetTypeId()),
        "level":    element_level(document, element),
        "location": element_location(element),
        "box":      box,
        "host_id":  id_value(host.Id) if host is not None else None,
        "phases":   element_phases(element, phase_order),
        "option":   option.Name if option is not None else MAIN_MODEL,
        "option_id": id_value(option.Id) if option is not None else None,
        "in_group": is_valid_id(element.GroupId),
        "group":    group_name(document, element),
        "flip":     element_flip(element),
        "parent_id": element_parent(element),
        "width":    element.Width if isinstance(element, Wall) else None,
        "excluded": exclude_reason(element, box),
    }


# ── Revit Data: збір моделі ─────────────────────────────────


def collect_phases(document):
    return dict((id_value(phase.Id), index) for index, phase in enumerate(document.Phases))


def collect_category(document, category):
    collector = FilteredElementCollector(document)
    collector = collector.OfCategory(category)
    collector = collector.WhereElementIsNotElementType()
    return list(collector.ToElements())


def collect_elements(document, phase_order, infos, failed):  # частинами: після кожного елемента - пауза (yield)
    for category, label in CATEGORIES_TO_CHECK:
        for element in collect_category(document, category):
            try:
                infos.append(element_card(document, element, label, phase_order))
            except Exception as ex:                         # один зіпсований елемент не зриває перевірку
                failed.append({"id": element.Id, "category": label, "error": u"{}".format(ex)})
            yield


# ── Duplicates: пошук і план видалення (модель не змінюється) ──


def warning_kind(description):
    text = (description or u"").lower()
    if WARN_IDENTICAL_TEXT in text:
        return KIND_IDENTICAL
    if WARN_OVERLAP_RE.search(text):
        return KIND_OVERLAP
    return None


def collect_groups(document, kinds=KINDS_TO_CHECK):
    groups = []
    for warning in document.GetWarnings():
        if warning.GetSeverity() != FailureSeverity.Warning:
            continue
        kind = warning_kind(warning.GetDescriptionText())
        if kind not in kinds:
            continue
        ids = sorted(warning.GetFailingElements(), key=id_value)
        if len(ids) < 2:
            continue
        groups.append({"kind": kind, "ids": ids})
    return groups


def skip_reason(document, element):
    if isinstance(element, Level):
        return SKIP_LEVEL
    if getattr(element, "SuperComponent", None) is not None:
        return SKIP_NESTED
    if document.IsWorkshared:
        status = WorksharingUtils.GetCheckoutStatus(document, element.Id)
        if status == CheckoutStatus.OwnedByOtherUser:
            return SKIP_OWNED
    if not DocumentValidation.CanDeleteElement(document, element.Id):
        return SKIP_LOCKED
    return None


def build_plan(document, groups, keep_mode):
    candidates, partners = {}, {}
    for group in groups:
        ids = group["ids"]
        if keep_mode == KEEP_OLDEST:
            kept, extra = ids[0], ids[1:]
        else:
            kept, extra = ids[-1], ids[:-1]
        for element_id in extra:
            candidates[id_value(element_id)] = element_id
            partners.setdefault(id_value(element_id), (kept, group["kind"]))
    in_groups = set(id_value(i) for g in groups for i in g["ids"])
    keepers = in_groups - set(candidates)                   # лишаються за всіма попередженнями

    delete, skipped, hosted = [], [], set()
    for value in sorted(candidates):
        element = document.GetElement(candidates[value])
        if element is None:
            continue
        info = element_info(document, candidates[value])
        info["kept_id"], info["kind"] = partners[value]
        reason = skip_reason(document, element)
        if reason == SKIP_NESTED and id_value(element.SuperComponent.Id) in candidates:
            continue                                        # видалиться разом із батьківським сімейством
        inside = hosted_ids(element) if reason is None else set()
        if inside & keepers:
            reason = SKIP_HOSTS_KEPT
        if reason is not None:
            info["reason"] = reason
            skipped.append(info)
            continue
        hosted |= inside
        delete.append(info)
    return {
        "keep_mode": keep_mode,
        "groups":    groups,
        "delete":    delete,
        "skipped":   skipped,
        "hosted":    hosted - set(candidates),              # двері, вікна тощо, які самі не дублікати
    }


# ── Revit Warnings: попередження з картками елементів ───────


def outside_card(document, element_id, phase_order):
    element = document.GetElement(element_id)
    if element is None:
        return None
    category = element.Category.Name if element.Category is not None else NO_VALUE
    card = element_card(document, element, category, phase_order)
    card["excluded"] = EXCL_CATEGORY
    return card


def collect_warnings(document, cards, phase_order):
    lookup = dict((card["value"], card) for card in cards)
    warnings = []
    for group in collect_groups(document):
        items = []
        for element_id in group["ids"]:
            card = lookup.get(id_value(element_id)) or outside_card(document, element_id, phase_order)
            if card is not None:
                items.append(card)
        if len(items) > 1:
            warnings.append({"kind": group["kind"], "items": items})
    return warnings


# ── Analysis: збір і висновки ───────────────────────────────


def collect_model(document, model):                         # частинами; результат - у словнику model
    started = time.time()
    phase_order = collect_phases(document)
    infos, failed = [], []
    for _ in collect_elements(document, phase_order, infos, failed):
        yield
    model.update({
        "title":    document.Title,
        "language": document.Application.Language.ToString(),
        "english":  is_english_revit(document),
        "elements": infos,
        "failed":   failed,
        "warnings": collect_warnings(document, infos, phase_order),
        "collect_seconds": time.time() - started,
    })
    yield


def make_finding(source, trust, message, items):
    return {
        "source":  source,
        "trust":   trust,
        "message": message,
        "items":   items,                                   # від найстарішого Id до найновішого
    }


def check_warnings(warnings):
    return [make_finding(SRC_WARNING, TRUST_SUSPECT, KIND_LABEL[w["kind"]], w["items"]) for w in warnings]


# ── Duplicates: точні копії (блок 4) ────────────────────────


def exact_key(card):
    return (card["category"], card["type_id"], card["option_id"], card["flip"], card["location"]["kind"])


def anchor_points(card):
    points = card["location"]["points"]
    if card["location"]["kind"] == LOC_CURVE:
        return sorted(points)                               # стіна, намальована у зворотний бік, - та сама
    return list(points)


def close_points(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def same_rotation(a, b, tol):
    if a is None or b is None:
        return a is None and b is None
    diff = abs(a - b) % (2 * math.pi)
    return min(diff, 2 * math.pi - diff) <= tol


def phases_overlap(a, b):
    (created_a, demolished_a), (created_b, demolished_b) = a, b
    if created_a is None or created_b is None:
        return True                                         # фази невідомі - вважаємо, що співіснують
    end_a = demolished_a if demolished_a is not None else float("inf")
    end_b = demolished_b if demolished_b is not None else float("inf")
    return max(created_a, created_b) < min(end_a, end_b)    # знесений і новий на його місці - не дублікат


def is_exact_pair(a, b, anchors, tol, angle):
    points_a, points_b = anchors[a["value"]], anchors[b["value"]]
    return (len(points_a) == len(points_b)
            and all(close_points(p, q, tol) for p, q in zip(points_a, points_b))
            and same_rotation(a["location"]["rotation"], b["location"]["rotation"], angle)
            and close_points(a["box"][0], b["box"][0], tol)
            and close_points(a["box"][1], b["box"][1], tol)
            and phases_overlap(a["phases"], b["phases"]))


def join_pairs(cards, pairs):
    parent = dict((card["value"], card["value"]) for card in cards)

    def root(value):
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    for a, b in pairs:
        parent[root(a["value"])] = root(b["value"])
    groups = {}
    for card in cards:
        groups.setdefault(root(card["value"]), []).append(card)
    return [sorted(g, key=lambda c: c["value"]) for g in groups.values() if len(g) > 1]


def find_exact(cards, tol, angle):
    buckets, anchors = {}, {}
    for card in cards:
        if card["location"]["kind"] == LOC_NONE or not card["location"]["points"]:
            continue                                        # перекриття тощо - у блоці 6, за геометрією
        anchors[card["value"]] = anchor_points(card)
        buckets.setdefault(exact_key(card), []).append(card)
    groups = []
    for bucket in buckets.values():
        if len(bucket) < 2:
            continue
        bucket.sort(key=lambda c: anchors[c["value"]][0][0])
        pairs = []
        for i, a in enumerate(bucket):
            x = anchors[a["value"]][0][0]
            for b in bucket[i + 1:]:
                if anchors[b["value"]][0][0] - x > tol:
                    break                                   # далі по X - лише дальші елементи
                if is_exact_pair(a, b, anchors, tol, angle):
                    pairs.append((a, b))
        groups.extend(join_pairs(bucket, pairs))
    return groups


def check_exact(cards):
    tol = EXACT_TOL_MM / MM_PER_FT
    angle = math.radians(EXACT_ANGLE_DEG)
    groups = find_exact(cards, tol, angle)
    hosts = {}
    for group in groups:
        for card in group:
            hosts[card["value"]] = group[0]["value"]        # стіна і її точна копія - «той самий» хост
    findings = []
    for group in groups:
        message = MSG_EXACT_CURVE if group[0]["location"]["kind"] == LOC_CURVE else MSG_EXACT_POINT
        if len(set(hosts.get(c["host_id"], c["host_id"]) for c in group)) > 1:
            message += MSG_OTHER_HOST                       # для блоку 8: з хостом зникне і цей елемент
        findings.append(make_finding(SRC_EXACT, TRUST_EXACT, message, group))
    return sorted(findings, key=lambda f: f["items"][0]["value"])


# ── Duplicates: накладання - швидкий відбір пар (блок 5) ────


def overlap_group(card):
    for index, labels in enumerate(OVERLAP_CATEGORIES):
        if card["category"] in labels:
            return index
    return None


def boxes_overlap(a, b, tol):
    (a_min, a_max), (b_min, b_max) = a["box"], b["box"]
    return all(min(a_max[i], b_max[i]) - max(a_min[i], b_min[i]) > tol for i in range(3))


def can_coexist(a, b):
    if a["option_id"] is not None and b["option_id"] is not None and a["option_id"] != b["option_id"]:
        return False                                        # різні варіанти не бувають одночасно
    return phases_overlap(a["phases"], b["phases"])


def walls_side_by_side(a, b, tol, angle):
    if a["width"] is None or b["width"] is None:
        return True                                         # не стіни - вирішить геометрія
    if not (a["location"].get("straight") and b["location"].get("straight")):
        return True                                         # криві стіни - вирішить геометрія
    if len(a["location"]["points"]) != 2 or len(b["location"]["points"]) != 2:
        return True
    (p, q), (r, t) = a["location"]["points"], b["location"]["points"]
    ux, uy, vx, vy = q[0] - p[0], q[1] - p[1], t[0] - r[0], t[1] - r[1]
    len_a, len_b = math.hypot(ux, uy), math.hypot(vx, vy)
    if len_a < tol or len_b < tol:
        return True
    if abs(ux * vy - uy * vx) / (len_a * len_b) > math.sin(angle):
        return False                                        # під кутом - кут або Т-з'єднання
    mx, my = (r[0] + t[0]) / 2.0 - p[0], (r[1] + t[1]) / 2.0 - p[1]
    distance = abs(ux * my - uy * mx) / len_a               # між осями стін
    return distance < (a["width"] + b["width"]) / 2.0 - tol  # товщини заходять одна в одну


def find_candidates(cards, same, tol, angle):
    buckets = {}
    for card in cards:
        group = overlap_group(card)
        if group is not None:
            buckets.setdefault(group, []).append(card)
    pairs = []
    for bucket in buckets.values():
        bucket.sort(key=lambda c: c["box"][0][0])
        for i, a in enumerate(bucket):
            for b in bucket[i + 1:]:
                if b["box"][0][0] > a["box"][1][0] - tol:
                    break                                   # далі по X габарити вже не перетинаються
                root = same.get(a["value"])
                if root is not None and root == same.get(b["value"]):
                    continue                                # уже точна копія (блок 4)
                if boxes_overlap(a, b, tol) and can_coexist(a, b) and walls_side_by_side(a, b, tol, angle):
                    pairs.append((a, b))
    return pairs


# ── Duplicates: накладання - точна геометрія (блок 6) ───────


def element_solids(element):
    solids = []
    stack = list(element.get_Geometry(GEOMETRY_OPTIONS) or [])
    while stack:
        item = stack.pop()
        if isinstance(item, Solid):
            if item.Volume > 0:
                solids.append(item)
        elif isinstance(item, GeometryInstance):
            stack.extend(item.GetInstanceGeometry())        # сімейства: геометрія всередині екземпляра
    return solids


def intersection_volume(solids_a, solids_b):
    total = 0.0
    for solid_a in solids_a:
        for solid_b in solids_b:
            common = BooleanOperationsUtils.ExecuteBooleanOperation(solid_a, solid_b,
                                                                    BooleanOperationsType.Intersect)
            if common is not None:
                total += common.Volume
    return total


def check_overlap(document, cards, exact, findings, stats):  # частинами: після кожної пари - пауза
    tol = EXACT_TOL_MM / MM_PER_FT
    same = {}
    for finding in exact:
        for card in finding["items"]:
            same[card["value"]] = finding["items"][0]["value"]
    pairs = find_candidates(cards, same, tol, math.radians(OVERLAP_PARALLEL_DEG))
    solids = {}
    stats.update({"candidates": len(pairs), "failed": 0})
    for a, b in pairs:
        yield
        try:
            for card in (a, b):
                if card["value"] not in solids:
                    solids[card["value"]] = element_solids(document.GetElement(card["id"]))
            solids_a, solids_b = solids[a["value"]], solids[b["value"]]
            volumes = sorted([sum(s.Volume for s in solids_a), sum(s.Volume for s in solids_b)])
            smaller, larger = volumes
            common = intersection_volume(solids_a, solids_b)
        except Exception:                                   # геометрію, яку Revit не зміг перетнути, пропускаємо
            stats["failed"] += 1
            continue
        if smaller <= 0 or common * M3_PER_FT3 < OVERLAP_MIN_M3:
            continue                                        # дотик або з'єднання - спільного об'єму немає
        ratio = min(common / smaller, 1.0)
        items = sorted([a, b], key=lambda c: c["value"])
        if a["type_id"] == b["type_id"] and common / larger >= OVERLAP_FULL_RATIO:
            message = MSG_SAME_SHAPE.format(common * M3_PER_FT3)    # обидва цілком один в одному
            if a["flip"] != b["flip"]:
                message += MSG_MIRRORED
            finding = make_finding(SRC_EXACT, TRUST_EXACT, message, items)
        else:
            template = MSG_FULL if ratio >= OVERLAP_FULL_RATIO else MSG_PART
            finding = make_finding(SRC_OVERLAP, TRUST_OVERLAP, template.format(ratio * 100, common * M3_PER_FT3),
                                   items)
        finding["ratio"] = ratio
        findings.append(finding)
    findings.sort(key=lambda f: (-round(f["ratio"], 2), f["items"][0]["value"]))   # спершу повні


# ── Duplicates: лінії, що лежать одна на одній (блок 6) ─────


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def line_group(card):
    for index, labels in enumerate(LINE_CATEGORIES):
        if card["category"] in labels:
            return index
    return None


def lines_overlap(a, b, tol, angle):
    if not (a["location"].get("straight") and b["location"].get("straight")):
        return None                                         # дуги поки не порівнюємо
    if len(a["location"]["points"]) != 2 or len(b["location"]["points"]) != 2:
        return None
    (p, q), (r, t) = a["location"]["points"], b["location"]["points"]
    u, v = sub(q, p), sub(t, r)
    len_a, len_b = norm(u), norm(v)
    if len_a < tol or len_b < tol:
        return None
    if norm(cross(u, v)) / (len_a * len_b) > math.sin(angle):
        return None                                         # не паралельні
    if any(norm(cross(sub(point, p), u)) / len_a > tol for point in (r, t)):
        return None                                         # паралельні, але не на одній прямій
    along = [sum(x * y for x, y in zip(sub(point, p), u)) / len_a for point in (r, t)]
    common = min(len_a, max(along)) - max(0.0, min(along))
    return common, min(len_a, len_b), max(len_a, len_b)


def check_lines(cards, exact):
    tol = EXACT_TOL_MM / MM_PER_FT
    angle = math.radians(OVERLAP_PARALLEL_DEG)
    same = {}
    for finding in exact:
        for card in finding["items"]:
            same[card["value"]] = finding["items"][0]["value"]
    buckets = {}
    for card in cards:
        group = line_group(card)
        if group is not None:
            buckets.setdefault(group, []).append(card)
    findings = []
    for bucket in buckets.values():
        bucket.sort(key=lambda c: c["box"][0][0])
        for i, a in enumerate(bucket):
            for b in bucket[i + 1:]:
                if b["box"][0][0] > a["box"][1][0] + tol:
                    break
                root = same.get(a["value"])
                if root is not None and root == same.get(b["value"]):
                    continue                                # уже точна копія (блок 4)
                if not can_coexist(a, b):
                    continue
                found = lines_overlap(a, b, tol, angle)
                if found is None or found[0] * MM_PER_FT < LINE_MIN_MM:
                    continue
                common, shorter, longer = found
                ratio = min(common / shorter, 1.0)
                items = sorted([a, b], key=lambda c: c["value"])
                length = to_meters(common)
                if common / longer >= OVERLAP_FULL_RATIO:
                    finding = make_finding(SRC_EXACT, TRUST_EXACT, MSG_LINE_SAME.format(length), items)
                elif ratio >= OVERLAP_FULL_RATIO:
                    finding = make_finding(SRC_OVERLAP, TRUST_OVERLAP, MSG_LINE_FULL.format(length), items)
                else:
                    finding = make_finding(SRC_OVERLAP, TRUST_OVERLAP,
                                           MSG_LINE_PART.format(ratio * 100, length), items)
                finding["ratio"] = ratio
                findings.append(finding)
    return findings


# ── Analysis: зведення знахідок (блок 7) ────────────────────


def mark_warned(finding):
    if not finding["message"].endswith(MSG_WARNED):
        finding["message"] += MSG_WARNED


def merge_findings(warnings, exact, overlaps):
    pairs = dict((frozenset(c["value"] for c in f["items"]), f) for f in overlaps)
    owner = {}
    for finding in exact:
        for card in finding["items"]:
            owner[card["value"]] = finding
    kept, confirmed = [], 0
    for warning in warnings:
        owners = set(id(owner.get(c["parent_id"] or c["value"])) for c in warning["items"])
        found = owner.get(warning["items"][0]["parent_id"] or warning["items"][0]["value"])
        if found is not None and len(owners) == 1:          # усі елементи попередження - в одній точній групі
            confirmed += 1
            mark_warned(found)
            continue
        overlap = pairs.get(frozenset(c["parent_id"] or c["value"] for c in warning["items"]))
        if overlap is not None:                             # та сама пара, що й у блоці 6
            confirmed += 1
            mark_warned(overlap)
            continue
        kept.append(warning)
    return kept, confirmed


def analyze_model(model, document):                         # частинами; document - для геометрії блоку 6
    started = time.time()
    model["to_check"] = [i for i in model["elements"] if i["excluded"] is None]
    model["excluded"] = [i for i in model["elements"] if i["excluded"] is not None]
    exact = check_exact(model["to_check"])
    yield
    overlaps, model["overlap_stats"] = [], {}
    for _ in check_overlap(document, model["to_check"], exact, overlaps, model["overlap_stats"]):
        yield
    overlaps += check_lines(model["to_check"], exact)                  # лінії - без геометрії Revit
    overlaps.sort(key=lambda f: (-round(f["ratio"], 2), f["items"][0]["value"]))
    exact += [f for f in overlaps if f["source"] == SRC_EXACT]          # копії, знайдені лише за геометрією
    overlaps = [f for f in overlaps if f["source"] != SRC_EXACT]
    warnings, model["confirmed"] = merge_findings(check_warnings(model["warnings"]), exact, overlaps)
    model["findings"] = warnings + exact + overlaps
    yield
    for _ in add_deletion_info(document, model["findings"]):
        yield
    model["analyze_seconds"] = time.time() - started


def analysis_steps(document, model):
    for _ in collect_model(document, model):
        yield
    for _ in analyze_model(model, document):
        yield


def run_analysis(document):                                 # усе одразу, без пауз
    model = {}
    for _ in analysis_steps(document, model):
        pass
    return model


# ── Запис у Revit: видалення ────────────────────────────────


def delete_ids(document, element_ids):
    ids = List[ElementId]()
    for element_id in element_ids:
        ids.Add(element_id)
    step = SubTransaction(document)
    step.Start()
    try:
        deleted = set(id_value(i) for i in document.Delete(ids))
        step.Commit()
        return deleted, None
    except Exception as ex:
        step.RollBack()
        return set(), u"{}".format(ex)


def delete_duplicates(document, plan):
    items = plan["delete"]
    result = {"committed": False, "deleted": [], "failed": [], "extra": 0}
    if not items:
        return result
    failed = []
    t = Transaction(document, DELETE_TRANSACTION)
    t.Start()
    try:
        gone, error = delete_ids(document, [i["id"] for i in items])
        if error is not None:                               # один елемент зірвав усе - видаляємо по одному
            for info in items:
                if id_value(info["id"]) in gone:
                    continue
                removed, error = delete_ids(document, [info["id"]])
                gone |= removed
                if error is not None:
                    failed.append(dict(info, reason=error))
        if gone:
            status = t.Commit()
        else:
            status = t.RollBack()
    except Exception:
        if t.HasStarted() and not t.HasEnded():
            t.RollBack()
        raise
    result["failed"] = failed
    if status == TransactionStatus.Committed:
        result["committed"] = True
        result["deleted"] = [i for i in items if id_value(i["id"]) in gone]
        result["extra"] = len(gone) - len(result["deleted"])
    return result


# ── Reports: текстовий звіт ─────────────────────────────────


def colored(text, color):
    return u'<span style="color:{}">{}</span>'.format(color, text)


def print_items(items, title, last_column, last_value, clickable):
    if not items:
        return
    rows = []
    for info in items[:REPORT_MAX_ROWS]:
        own_id = output.linkify(info["id"]) if clickable else info["id"].ToString()
        rows.append([own_id, info["category"], info["name"], info["level"],
                     KIND_LABEL[info["kind"]], last_value(info)])
    output.print_table(
        table_data=rows,
        columns=[u"Id", u"Категорія", u"Назва", u"Рівень", u"Попередження", last_column],
        title=u"{} - {}".format(title, len(items)),
    )
    if len(items) > REPORT_MAX_ROWS:
        output.print_md(u"_Показано перші {} з {}_".format(REPORT_MAX_ROWS, len(items)))


def kept_cell(document, info):
    if document.GetElement(info["kept_id"]) is None:        # теж видалений - за іншим попередженням
        return info["kept_id"].ToString()
    return output.linkify(info["kept_id"])


def print_report(document, plan, result):
    output.print_md(u"# {}".format(TITLE))
    output.print_md(u"{} / попереджень: {}".format(KEEP_LABEL[plan["keep_mode"]], len(plan["groups"])))
    if result["committed"]:
        output.print_md(colored(u"✓ Видалено дублікатів: {}".format(len(result["deleted"])), COLOR_OK))
        if result["extra"]:
            output.print_md(colored(u"⚠ Разом з ними Revit видалив залежних елементів: {}".format(
                result["extra"]), COLOR_WARN))
    elif plan["delete"]:
        output.print_md(colored(u"✗ {}".format(ROLLED_BACK), COLOR_ERR))
    print_items(result["deleted"], u"Видалено", u"Залишився",
                lambda info: kept_cell(document, info), False)
    print_items(plan["skipped"], u"Пропущено", u"Чому", lambda info: info["reason"], True)
    print_items(result["failed"], u"Не вдалося видалити", u"Чому", lambda info: info["reason"], True)


# ── Deletion: що лишити і що можна видаляти (блок 8) ────────


def card_size(card):
    low, high = card["box"] or ((0, 0, 0), (0, 0, 0))
    return norm(sub(high, low))


def is_mirrored(card):
    flips = dict(zip(FLIP_PROPS, card["flip"]))
    return bool(flips.get("Mirrored") or flips.get("Flipped"))


def rule_choice(rule, cards, rows):
    """Кого лишити за одним правилом. Усі однакові - правило нічого не вирішує."""
    if rule == RULE_SIZE:
        largest = max(card_size(card) for card in cards)
        return [card for card in cards if card_size(card) >= largest * 0.99]
    if rule == RULE_GROUP:
        return [card for card in cards if card["in_group"]]
    if rule == RULE_NEW:
        return [min(cards, key=lambda card: card["value"])]
    if rule == RULE_OLD:
        return [max(cards, key=lambda card: card["value"])]
    if rule == RULE_HOSTED:                                 # двері й вікна без копії: лишаємо той, де їх більше
        most = max(rows[card["value"]]["unique"] for card in cards)
        return [card for card in cards if rows[card["value"]]["unique"] == most]
    return [card for card in cards if not is_mirrored(card)]


def recommend(finding, rules):
    cards = finding["items"]
    for rule in rules[:rules.index(RULE_LINE)]:             # наступне правило - лише серед тих, кого не розрізнило це
        cards = rule_choice(rule, cards, finding["rows"]) or cards
    return cards[0]["value"]


def apply_rules(findings, rules):
    for finding in findings:
        keep = recommend(finding, rules)
        for value, row in finding["rows"].items():
            row["keep"] = value == keep


def valid_rules(rules):                                     # невідомі - геть, нові - у кінець
    known = [rule for rule, _ in RULES]
    chosen = [rule for rule in rules if rule in known or rule == RULE_LINE]
    chosen += [rule for rule in known if rule not in chosen]
    if RULE_LINE not in chosen:                             # після «новіший / старіший» решта вже нічого не вирішує
        chosen.insert(min(chosen.index(RULE_NEW), chosen.index(RULE_OLD)) + 1, RULE_LINE)
    return chosen


def rule_height(rule):
    return RULE_LINE_H if rule == RULE_LINE else RULE_STEP


def rule_tops(rules):                                       # верх кожного рядка списку
    tops, y = [], 0.0
    for rule in rules:
        tops.append(y)
        y += rule_height(rule)
    return tops


def rule_slot(y, others):                                   # місце рядка, який тягнуть, серед решти
    return len([top for top, rule in zip(rule_tops(others), others) if top + rule_height(rule) / 2.0 <= y])


def load_rules():
    try:
        with open(RULES_FILE) as stream:
            return valid_rules(json.load(stream))
    except Exception:                                       # файлу ще немає або він пошкоджений
        return valid_rules([])


def save_rules(rules):
    folder = os.path.dirname(RULES_FILE)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    with open(RULES_FILE, "w") as stream:
        json.dump(rules, stream)


def deletion_rows(document, finding, copies):
    items = finding["items"]
    own = set(card["value"] for card in items)
    rows = []
    for card in items:
        element = document.GetElement(card["id"])
        reason = GONE if element is None else skip_reason(document, element)
        warnings, hosted = [], set()
        if element is not None and reason is None:
            if card["in_group"]:
                warnings.append(WARN_IN_GROUP.format(card["group"]))
            hosted = hosted_ids(element) - own
            if hosted:
                with_copy = len(hosted & copies)                # двері-копія в стіні-копії - зайві й так
                warnings.append(WARN_HOSTED_COPIES.format(len(hosted), with_copy) if with_copy
                                else WARN_HOSTED.format(len(hosted)))
        rows.append({"card": card, "keep": False, "can_delete": reason is None,
                     "reason": reason, "warnings": warnings, "hosted": hosted,
                     "unique": len(hosted - copies)})
    return rows


def add_deletion_info(document, findings):                  # частинами
    copies = set(c["value"] for f in findings if f["trust"] == TRUST_EXACT for c in f["items"])
    for finding in findings:
        finding["rows"] = dict((row["card"]["value"], row) for row in deletion_rows(document, finding, copies))
        yield
    apply_rules(findings, valid_rules([]))                  # вікно потім застосує порядок, який обрала людина


def deletion_cell(finding, card):
    row = finding.get("rows", {}).get(card["value"])
    if row is None:
        return NO_VALUE
    if not row["can_delete"]:
        return u"ні: " + row["reason"]
    return u"; ".join([DELETE_OK] + row["warnings"])


def delete_selected(document, findings, values):
    wanted = set(values)
    for finding in findings:
        if finding["items"] and all(c["value"] in wanted for c in finding["items"]):
            return None, ERR_ALL.format(finding["message"])
    rows = {}
    for finding in findings:
        rows.update(finding.get("rows", {}))
    infos, skipped = [], []
    for value in sorted(wanted):
        row = rows.get(value)
        if row is None:
            skipped.append((value, NOT_FOUND))
        elif not row["can_delete"]:
            skipped.append((value, row["reason"]))
        else:
            infos.append({"id": row["card"]["id"]})
    result = delete_duplicates(document, {"delete": infos})
    result["skipped"] = skipped
    return result, None


# ── Revit View: показ елементів у виді перевірки (блок 8) ───


def find_view(document, name, template=False):
    for view in FilteredElementCollector(document).OfClass(View3D):
        if view.IsTemplate == template and view.Name == name:
            return view
    if template:                                            # шаблон може бути створений з іншого типу виду
        for view in FilteredElementCollector(document).OfClass(View):
            if view.IsTemplate and view.Name == name:
                return view
    return None


def check_view(document):
    view = find_view(document, CHECK_VIEW_NAME)
    if view is None:
        family = [t for t in FilteredElementCollector(document).OfClass(ViewFamilyType)
                  if t.ViewFamily == ViewFamily.ThreeDimensional][0]
        view = View3D.CreateIsometric(document, family.Id)
        view.Name = CHECK_VIEW_NAME
    return view


def elements_box(document, element_ids, margin):
    boxes = [document.GetElement(i).get_BoundingBox(None) for i in element_ids if document.GetElement(i) is not None]
    boxes = [b for b in boxes if b is not None]
    if not boxes:
        return None
    box = BoundingBoxXYZ()
    box.Min = XYZ(min(b.Min.X for b in boxes) - margin, min(b.Min.Y for b in boxes) - margin,
                  min(b.Min.Z for b in boxes) - margin)
    box.Max = XYZ(max(b.Max.X for b in boxes) + margin, max(b.Max.Y for b in boxes) + margin,
                  max(b.Max.Z for b in boxes) + margin)
    return box


def show_elements(uidoc, element_ids):
    document = uidoc.Document
    ids = List[ElementId]()
    for element_id in element_ids:
        ids.Add(element_id)
    note = None
    t = Transaction(document, SHOW_TRANSACTION)
    t.Start()
    try:
        view = check_view(document)
        template = find_view(document, CHECK_VIEW_TEMPLATE, template=True)
        if template is not None:
            view.ViewTemplateId = template.Id
        else:
            note = NO_TEMPLATE.format(CHECK_VIEW_TEMPLATE)
        box = elements_box(document, element_ids, SECTION_MARGIN_MM / MM_PER_FT)
        if box is not None:
            view.IsSectionBoxActive = True
            view.SetSectionBox(box)
        view.IsolateElementsTemporary(ids)                  # знімається кнопкою «Reset» у Revit
        t.Commit()
    except Exception:
        if t.HasStarted() and not t.HasEnded():
            t.RollBack()
        raise
    uidoc.ActiveView = view                                 # вид можна міняти лише поза транзакцією
    uidoc.Selection.SetElementIds(ids)
    uidoc.ShowElements(ids)
    return view, note


# ── Pictures: дані для зображень на картках (потрібен Revit) ──


def rgb(color, default):
    if color is None or not color.IsValid:
        return default
    return (int(color.Red), int(color.Green), int(color.Blue))


def fill_pattern(document, material, side, known):
    """Штриховка матеріалу: side - "Surface" (зовні) або "Cut" (у розрізі). None - матеріал без штриховки."""
    if material is None:
        return None
    key = (id_value(material.Id), side)
    if key not in known:
        known[key] = None
        for layer in ("Foreground", "Background"):
            element = document.GetElement(getattr(material, side + layer + "PatternId"))
            if element is None:
                continue
            pattern = element.GetFillPattern()
            if pattern.IsSolidFill:
                color = rgb(getattr(material, side + layer + "PatternColor"), (128, 128, 128))
                known[key] = {"solid": sum(color) / 765.0, "grids": [], "model": False}
            else:
                grids = [{"angle": grid.Angle, "origin": (grid.Origin.U, grid.Origin.V), "offset": grid.Offset,
                          "shift": grid.Shift, "dashes": [float(d) for d in grid.GetSegments()]}
                         for grid in pattern.GetFillGrids()]
                known[key] = {"solid": None, "grids": grids, "model": pattern.Target == FillPatternTarget.Model}
            break
    return known[key]


def category_material(element):
    return element.Category.Material if element.Category is not None else None


def type_layers(document, element, element_type, known):
    get_structure = getattr(element_type, "GetCompoundStructure", None)
    structure = get_structure() if get_structure is not None else None
    if structure is None:                                   # навісна чи складена стіна
        return []
    layers = []
    for layer in structure.GetLayers():                     # стіна: ззовні всередину; перекриття: згори вниз
        material = document.GetElement(layer.MaterialId) or category_material(element)
        layers.append({"width": layer.Width * MM_PER_FT, "cut": fill_pattern(document, material, "Cut", known),
                       "surface": fill_pattern(document, material, "Surface", known)})
    return layers


def line_picture(document, element):
    style = getattr(element, "LineStyle", None)
    if style is None:
        return {"kind": PIC_NONE}
    category = style.GraphicsStyleCategory
    pattern = document.GetElement(category.GetLinePatternId(GraphicsStyleType.Projection))
    dashes = []
    if pattern is not None:                                 # None - суцільна лінія
        for segment in pattern.GetLinePattern().GetSegments():
            dashes.append(segment.Length * MM_PER_FT)       # штрих, пропуск, штрих, пропуск…
    return {"kind": PIC_LINE, "color": rgb(category.LineColor, (0, 0, 0)), "dashes": dashes}


def shape_parts(element, options):
    """Тіла, сітки (імпорт) і лінії елемента; сімейство - у власних осях, щоб ракурс був однаковий."""
    solids, meshes, curves = [], [], []
    stack = [(item, True) for item in element.get_Geometry(options) or []]
    while stack:
        item, top = stack.pop()
        if isinstance(item, Solid):
            if item.Faces.Size > 0:
                solids.append(item)
        elif isinstance(item, Mesh):
            meshes.append(item)
        elif isinstance(item, GeometryInstance):
            inner = item.GetSymbolGeometry() if top else item.GetInstanceGeometry()
            stack.extend((part, False) for part in inner or [])
        elif isinstance(item, Curve):
            if item.IsBound:
                curves.append([xyz_tuple(point) for point in item.Tessellate()])
            elif item.IsCyclic:                             # повне коло чи еліпс
                curves.append([xyz_tuple(item.Evaluate(item.Period * i / 48.0, False)) for i in range(49)])
        elif isinstance(item, PolyLine):
            curves.append([xyz_tuple(point) for point in item.GetCoordinates()])
    return solids, meshes, [curve for curve in curves if len(curve) > 1]


def detail_options(detail):
    options = Options()
    options.DetailLevel = detail
    return options


def mesh_corners(mesh):
    corners = []
    for index in range(mesh.NumTriangles):
        triangle = mesh.get_Triangle(index)
        corners.append(tuple(int(triangle.get_Index(k)) for k in range(3)))
    return corners


def face_axes(normal):
    """Осі площини грані: на стінках - горизонталь і вгору, на горизонтальних - X і Y."""
    if abs(normal[2]) > 0.99:
        return (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    length = math.sqrt(normal[0] ** 2 + normal[1] ** 2)
    u = (-normal[1] / length, normal[0] / length, 0.0)
    return u, cross(normal, u)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def element_shape(document, element, attempt, category, known):
    """Грані, ребра і штриховка в координатах картинки. None - немає геометрії або вона заскладна."""
    detail, quality, limit, partly = attempt
    triangles, lines, hatches, count = {}, [], [], 0        # triangles: тон суцільної заливки -> трикутники
    solids, meshes, curves = shape_parts(element, detail_options(detail))
    if not solids and not meshes:
        return None
    if partly:
        solids.sort(key=lambda solid: -solid.SurfaceArea)
    corners = [xyz_tuple(point) for solid in solids for edge in solid.Edges for point in edge.Tessellate()]
    axis = 2
    if corners:
        size = [max(p[i] for p in corners) - min(p[i] for p in corners) for i in range(3)]
        axis = size.index(max(size))                        # уздовж чого витягнуті колона чи балка
    for mesh in meshes:                                     # імпортована геометрія: ребра шукаємо самі
        count += mesh.NumTriangles
        if count > limit:
            if partly:
                break
            return None
        points, corners = weld([xyz_tuple(vertex) for vertex in mesh.Vertices], mesh_corners(mesh))
        flat = [project(point) for point in points]
        triangles.setdefault(None, []).extend(tuple(flat[i] for i in corner) for corner in corners)
        lines.extend((flat[a], flat[b]) for a, b in mesh_edges(points, corners))
    for solid in solids:
        if count > limit:
            break
        for face in solid.Faces:
            mesh = face.Triangulate(quality)
            if mesh is None:
                continue
            count += mesh.NumTriangles
            if count > limit and not partly:
                return None
            points = [project(xyz_tuple(vertex)) for vertex in mesh.Vertices]
            corners = mesh_corners(mesh)
            solid_tone = None
            if not isinstance(face, PlanarFace):            # циліндр: контур там, де грань відвертається
                lines.extend((points[a], points[b]) for a, b in silhouette(points, corners))
            else:
                normal = xyz_tuple(face.FaceNormal)
                end = category in CUT_CATEGORIES and abs(normal[axis]) > 0.99
                if project(normal)[2] > 0.01:               # грань дивиться на глядача
                    try:
                        material = document.GetElement(face.MaterialElementId) or category_material(element)
                        pattern = fill_pattern(document, material, "Cut" if end else "Surface", known)
                        if pattern is not None and pattern["grids"]:
                            hatches.append(face_hatch(face, normal, pattern))
                        elif pattern is not None:
                            solid_tone = pattern["solid"]
                    except Exception:                       # грань без штриховки, але фігура лишається
                        pass
            triangles.setdefault(solid_tone, []).extend(tuple(points[i] for i in corner) for corner in corners)
        for edge in solid.Edges:
            points = [project(xyz_tuple(point)) for point in edge.Tessellate()]
            lines.extend(zip(points, points[1:]))
    if not triangles and not lines:
        return None
    return {"kind": PIC_SHAPE, "triangles": triangles, "lines": lines, "hatches": hatches}


def level_plan(document, element):                          # план поверху: символьні лінії видно лише на ньому
    for view in FilteredElementCollector(document).OfClass(ViewPlan):
        if not view.IsTemplate and view.GenLevel is not None and view.GenLevel.Id == element.LevelId:
            return view
    return None


def element_lines(document, element):
    """2D-сімейство: лише лінії. Плоске малюємо, як на плані, інакше - в ізометрії."""
    attempts = [detail_options(ViewDetailLevel.Fine)]
    view = level_plan(document, element)
    if view is not None:
        options = Options()
        options.View = view
        attempts.append(options)
    options = detail_options(ViewDetailLevel.Fine)
    options.IncludeNonVisibleObjects = True
    attempts.append(options)
    for options in attempts:
        curves = shape_parts(element, options)[2]
        if curves:
            heights = [point[2] for curve in curves for point in curve]
            flat = max(heights) - min(heights) < 0.01
            lines = []
            for curve in curves:
                points = [(p[0], p[1], 0.0) if flat else project(p) for p in curve]
                lines.extend(zip(points, points[1:]))
            return {"kind": PIC_SHAPE, "triangles": {}, "lines": lines, "hatches": []}
    return None


def face_hatch(face, normal, pattern):
    u, v = face_axes(normal)
    loops, height = [], 0.0
    for curves in face.GetEdgesAsCurveLoops():
        points = []
        for curve in curves:
            points.extend(xyz_tuple(point) for point in list(curve.Tessellate())[:-1])
        loops.append([(dot(point, u), dot(point, v)) for point in points])
        height = dot(points[0], normal)
    return {"loops": loops, "pattern": pattern, "u": project(u), "v": project(v),
            "origin": project(tuple(n * height for n in normal))}


def element_picture(document, element, category, known):
    if hasattr(element, "LineStyle"):
        return line_picture(document, element)
    element_type = document.GetElement(element.GetTypeId())
    if element_type is None:
        return {"kind": PIC_NONE}
    layers = type_layers(document, element, element_type, known)
    if layers:
        return {"kind": PIC_LAYERS, "layers": layers, "vertical": isinstance(element, Wall)}
    for attempt in SHAPE_TRIES:
        shape = element_shape(document, element, attempt, category, known)
        if shape is not None:
            return shape
    return element_lines(document, element) or {"kind": PIC_NONE}


def picture_key(element):
    style = getattr(element, "LineStyle", None)             # лінії типу не мають - розрізняємо за стилем
    if style is not None:
        return (u"line", id_value(style.Id))
    return (u"type", id_value(element.GetTypeId()))


def collect_pictures(document, findings, pictures):         # частинами; pictures - уже готові зображення
    patterns = {}
    for finding in findings:
        yield
        for card in finding["items"]:
            element = document.GetElement(card["id"])
            if element is None:
                continue
            key = picture_key(element)
            if key not in pictures:                         # одне зображення на тип
                try:
                    pictures[key] = element_picture(document, element, card["category"], patterns)
                except Exception:
                    pictures[key] = {"kind": PIC_NONE}      # без зображення картка все одно корисна
            card["picture"] = key


def collect_nodes(document, model):
    """Категорії хостів і залежних елементів для схеми: Id -> назва."""
    known = dict((card["value"], card["category"]) for card in model["elements"])
    nodes = {}

    def add(element):
        value = id_value(element.Id)
        name = element.Category.Name if element.Category is not None else NO_VALUE
        nodes[value] = known.get(value, name)

    for finding in model["findings"]:
        for card in finding["items"]:
            nodes[card["value"]] = card["category"]
            element = document.GetElement(card["id"])
            if element is None:
                continue
            host = getattr(element, "Host", None)
            if host is not None and not isinstance(host, Level):    # рівень - не хост, без нього елемент не зникне
                add(host)
            if finding["rows"][card["value"]]["hosted"]:
                for element_id in element.GetDependentElements(ElementClassFilter(FamilyInstance)):
                    add(document.GetElement(element_id))
    return nodes


def window_steps(document, model, known=None):              # known - готові зображення (після видалення не малюємо знову)
    for _ in analysis_steps(document, model):
        yield
    model["pictures"] = dict(known or {})
    for _ in collect_pictures(document, model["findings"], model["pictures"]):
        yield
    model["nodes"] = collect_nodes(document, model)
    model["phases"] = [phase.Name for phase in document.Phases]


def analyze_for_window(document, known=None):               # «Оновити» і після видалення: усе одразу
    model = {}
    for _ in window_steps(document, model, known):
        pass
    return model


# ── Cards: логіка картки (без WPF) ──────────────────────────


def finding_key(finding):
    return (finding["source"], finding["message"]) + tuple(sorted(card["value"] for card in finding["items"]))


def is_shared(finding):
    if finding["source"] == SRC_OVERLAP:                    # накладання: назва й поверх - у табличці
        return False
    return (len(set(c["name"] for c in finding["items"])) == 1 and
            len(set(c["level"] for c in finding["items"])) == 1)


def section_title(finding):
    if finding["source"] == SRC_WARNING:
        return UI_WARNING_TITLES.get(finding["message"], finding["message"])
    return dict(UI_SOURCES)[finding["source"]]


def link_trees(finding, nodes):
    """Схема залежностей: [(хост, [залежні])]. Стіна - зі своїми дверима; двері - під стіною, в якій стоять."""
    trees = []
    for card in finding["items"]:
        hosted = finding["rows"][card["value"]]["hosted"]
        if hosted:
            trees.append((card["value"], sorted(hosted)))
        elif card["host_id"] in nodes:
            same = [children for host, children in trees if host == card["host_id"]]
            if same:
                same[0].append(card["value"])
            else:
                trees.append((card["host_id"], [card["value"]]))
    return trees


def link_path(x0, y0, x1, y1):                              # від хоста вниз, заокруглений поворот, до залежного
    dx = x1 - x0
    if abs(dx) < 1.0:
        return u"M{:.1f},{:.1f} V{:.1f}".format(x0, y0, y1)
    middle, r = (y0 + y1) / 2.0, min(8.0, abs(dx) / 2.0)
    side = r if dx > 0 else -r
    return u"M{0:.1f},{1:.1f} V{2:.1f} Q{0:.1f},{3:.1f} {4:.1f},{3:.1f} H{5:.1f} Q{6:.1f},{3:.1f} {6:.1f},{7:.1f} V{8:.1f}".format(
        x0, y0, middle - r, middle, x0 + side, x1 - side, x1, middle + r, y1)


def menu_outline(button_w, button_h, x0, x1, depth, spread):
    """Контур вікна, що росте з кнопки (координати - від її кута): (контур, ліва межа, права, низ)."""
    top = button_h + MENU_GAP + 0.5
    lx, rx = 0.5, button_w - 0.5
    sl, sr = max(0.0, (lx - (x0 + 0.5)) * spread), max(0.0, ((x1 - 0.5) - rx) * spread)
    left, right, bottom = lx - sl, rx + sr, button_h + max(depth, 0.0) - 0.5
    rb = max(0.0, min(MENU_RADIUS, (right - left) / 2.0, (bottom - button_h) / 2.0))

    def corners(size):                                      # спершу кут вікна, потім спряження з кнопкою
        outer = min(MENU_RADIUS, size)
        return outer, min(MENU_FILLET, max(0.0, size - outer))

    parts = [u"M{:.2f} {:.2f}".format(lx, button_h - 1)]

    def line(x, y):
        parts.append(u"L{:.2f} {:.2f}".format(x, y))

    def arc(r, x, y, sweep):
        if r > 0.05:
            parts.append(u"A{0:.2f} {0:.2f} 0 0 {1} {2:.2f} {3:.2f}".format(r, sweep, x, y))
        else:
            line(x, y)

    if sl > 0.05:
        outer, fillet = corners(sl)
        line(lx, top - fillet)
        arc(fillet, lx - fillet, top, 1)
        line(left + outer, top)
        arc(outer, left, top + outer, 0)
    line(left, bottom - rb)
    arc(rb, left + rb, bottom, 0)
    line(right - rb, bottom)
    arc(rb, right, bottom - rb, 0)
    if sr > 0.05:
        outer, fillet = corners(sr)
        line(right, top + outer)
        arc(outer, right - outer, top, 0)
        line(rx + fillet, top)
        arc(fillet, rx, top - fillet, 1)
    line(rx, button_h - 1)
    return u" ".join(parts), left, right, bottom


def phase_line(card, names):
    created, demolished = card["phases"]
    if created is None:
        return []
    end = UI_PHASE_STAYS if demolished is None else UI_PHASE_GONE.format(names[demolished])
    return [UI_PHASE.format(names[created], end)]


def info_lines(finding, card):
    """Що станеться, якщо видалити цей елемент (для підказки на картці)."""
    row = finding.get("rows", {}).get(card["value"])
    flips = dict(zip(FLIP_PROPS, card["flip"]))
    lines = [text for name, text in (("Mirrored", UI_MIRRORED), ("Flipped", UI_FLIPPED)) if flips.get(name)]
    if row is None:
        return lines + [UI_INFO_LOCKED.format(NOT_FOUND)]
    if not row["can_delete"]:
        return lines + [UI_INFO_LOCKED.format(row["reason"])]
    return lines + (row["warnings"] or [UI_INFO_FREE])


def group_sections(findings):
    """Картки за типом проблеми: [(заголовок, знахідки)] у порядку UI_SOURCES."""
    sections = []
    for source, _ in UI_SOURCES:
        titles = []
        for finding in findings:
            if finding["source"] == source and section_title(finding) not in titles:
                titles.append(section_title(finding))
        for title in titles:
            sections.append((title, [f for f in findings if f["source"] == source and section_title(f) == title]))
    return sections


def header_place(top, height):
    """Де стоїть заголовок групи: (y, наскільки він уже плашка 0..1). top - верх групи відносно видимої частини."""
    if top >= 0.0:
        return top, 0.0
    return min(0.0, top + height - SECTION_H), min(1.0, -top / SECTION_STICK_PX)   # наступна група витісняє вгору


def can_delete(finding, value):
    row = finding.get("rows", {}).get(value)
    return row is not None and row["can_delete"]


def default_keep(finding):
    values = [card["value"] for card in finding["items"]]
    locked = [value for value in values if not can_delete(finding, value)]
    if locked:
        return locked[0]                                    # його й так не видалити
    return [value for value in values if finding["rows"][value]["keep"]][0]


def marked_values(finding, keep):
    return [c["value"] for c in finding["items"] if c["value"] != keep and can_delete(finding, c["value"])]


def layer_sizes(widths, total_px):
    whole = sum(widths) or 1.0
    sizes = [max(LAYER_MIN_PX, width / whole * total_px) for width in widths]
    scale = total_px / sum(sizes)
    return [size * scale for size in sizes]


def hatch_unit(pattern, model_px):                          # px на фут штриховки
    unit = MM_PER_FT * (model_px if pattern["model"] else HATCH_PX_PER_MM)
    steps = [abs(grid["offset"]) * unit for grid in pattern["grids"] if abs(grid["offset"]) > 1e-9]
    return unit * max(1.0, HATCH_MIN_PX / min(steps)) if steps else unit


def hatch_lines(pattern, loops, unit, limit):
    """Штрихи всередині контуру (px): кожна сітка - паралельні лінії, обрізані контуром і розбиті на штрихи."""
    found = []
    for grid in pattern["grids"]:
        step = grid["offset"] * unit
        if abs(step) < 1e-6:
            continue
        d = (math.cos(grid["angle"]), math.sin(grid["angle"]))
        n = (-d[1], d[0])
        ox, oy = grid["origin"][0] * unit, grid["origin"][1] * unit
        local = [[((x - ox) * d[0] + (y - oy) * d[1], (x - ox) * n[0] + (y - oy) * n[1]) for x, y in loop]
                 for loop in loops]                         # уздовж лінії, поперек
        across = sorted(point[1] / step for loop in local for point in loop)
        dashes = [abs(value) * unit for value in grid["dashes"]]
        period = sum(dashes)
        for k in range(int(math.ceil(across[0])), int(math.floor(across[-1])) + 1):
            level, start = k * step, k * grid["shift"] * unit
            cuts = []
            for loop in local:
                for a, b in zip(loop, loop[1:] + loop[:1]):
                    if (a[1] <= level) != (b[1] <= level):
                        cuts.append(a[0] + (b[0] - a[0]) * (level - a[1]) / (b[1] - a[1]))
            cuts.sort()
            for t0, t1 in zip(cuts[::2], cuts[1::2]):
                pieces = [(t0, t1)]
                if period > 0.5:                            # штрих, пропуск, штрих, пропуск…
                    pieces, t = [], start + math.floor((t0 - start) / period) * period
                    while t < t1 and len(pieces) < limit:
                        for index, length in enumerate(dashes):
                            if index % 2 == 0:
                                low, high = max(t, t0), min(t + max(length, 0.6), t1)
                                if high > low:
                                    pieces.append((low, high))
                            t += length
                for low, high in pieces:
                    found.append(((ox + low * d[0] + level * n[0], oy + low * d[1] + level * n[1]),
                                  (ox + high * d[0] + level * n[0], oy + high * d[1] + level * n[1])))
                if len(found) >= limit:
                    return found
    return found


def solid_color(tone):                                      # суцільна заливка: темна - сіра, щоб було видно ребра
    value = int(round(130 + 100 * tone))
    return u"#{0:02X}{0:02X}{0:02X}".format(value)


def poly(points):
    return u"M" + u" L".join(u"{:.2f},{:.2f}".format(x, y) for x, y in points) + u" Z"


def pie_face(corner, u, v, size_u, size_v, pattern, model_px=HATCH_MODEL_PX):
    """Грань «пирога»: паралелограм від corner уздовж u та v (px картинки на px грані) зі штриховкою."""
    def place(a, b):
        return (corner[0] + a * u[0] + b * v[0], corner[1] + a * u[1] + b * v[1])

    plan = [(0.0, 0.0), (size_u, 0.0), (size_u, size_v), (0.0, size_v)]
    hatch = []
    if pattern is not None and pattern["grids"]:
        hatch = [(place(*a), place(*b)) for a, b in
                 hatch_lines(pattern, [plan], hatch_unit(pattern, model_px), HATCH_MAX)]
    return {"outline": [place(a, b) for a, b in plan], "hatch": hatch,
            "tone": pattern["solid"] if pattern is not None else None}


def layer_faces(layers, vertical, width, height):
    """«Пиріг» в об'ємі. Стіна: спереду екстер'єр, збоку розріз шарів. Перекриття: зверху поверхня, спереду розріз."""
    middle = height * 0.565                                 # нижче за чіп і значок (i)
    right, up = (1.0, 0.0), (0.0, -1.0)
    faces = []
    if vertical:                                            # спереду екстер'єр, шари йдуть углиб
        back = (0.82, -0.57)
        whole = sum(layer["width"] for layer in layers)     # 1000 × 1000 мм і справжня товщина - в одному масштабі
        scale = min(height * 0.62 / (WALL_SAMPLE_MM - whole * back[1]), (width - 24.0) / (WALL_SAMPLE_MM + whole * back[0]))
        body_w = body_h = WALL_SAMPLE_MM * scale
        deep = whole * scale
        x, bottom = (width - body_w - deep * back[0]) / 2.0, middle - 3.0 + (body_h - deep * back[1]) / 2.0
        faces.append(pie_face((x, bottom), right, up, body_w, body_h, layers[0]["surface"], scale))
        gone = 0.0
        for layer, size in zip(layers, layer_sizes([layer["width"] for layer in layers], deep)):
            shift_x, shift_y = back[0] * gone, back[1] * gone
            faces.append(pie_face((x + shift_x, bottom - body_h + shift_y), right, back, body_w, size, None))
            faces.append(pie_face((x + body_w + shift_x, bottom + shift_y), back, up, size, body_h, layer["cut"]))
            gone += size
        return faces
    dx = min(width * 0.2, 62.0)
    body_w, body_h, dy = min(width * 0.6, 180.0), height * 0.32, height * 0.24
    deep = math.sqrt(dx * dx + dy * dy)
    back = (dx / deep, -dy / deep)
    x, y = (width - body_w - dx) / 2.0, middle - (body_h + dy) / 2.0 + dy
    faces.append(pie_face((x, y), right, back, body_w, deep, layers[0]["surface"]))
    for layer, size in zip(layers, layer_sizes([layer["width"] for layer in layers], body_h)):
        y += size
        faces.append(pie_face((x, y), right, up, body_w, size, layer["cut"]))
        faces.append(pie_face((x + body_w, y), back, up, deep, size, None))
    return faces


def project(point):
    """Ізометрія спереду-зліва-зверху: (праворуч, вгору, до глядача)."""
    x, y, z = point
    return ((x - y) * 0.70711, (x + y) * 0.40825 + z * 0.81650, (z - x - y) * 0.57735)


def silhouette(points, corners):
    """Ребра сітки, де одна сторона дивиться на глядача, а друга - від нього."""
    sides = {}
    for corner in corners:
        a, b, c = (points[i] for i in corner)
        front = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0
        for i, j in ((0, 1), (1, 2), (2, 0)):
            key = tuple(sorted((corner[i], corner[j])))
            sides.setdefault(key, set()).add(front)
    return [key for key, fronts in sides.items() if len(fronts) == 2]


def weld(points, corners):
    """Склеює однакові вершини: в імпорті сусідні трикутники часто мають власні."""
    index, unique, new = {}, [], []
    for point in points:
        key = tuple(round(value, 4) for value in point)
        if key not in index:
            index[key] = len(unique)
            unique.append(point)
        new.append(index[key])
    return unique, [tuple(new[i] for i in corner) for corner in corners if len(set(new[i] for i in corner)) == 3]


def mesh_edges(points, corners):
    """Видимі ребра сітки: край, злам або контур відносно глядача."""
    sides = {}
    for corner in corners:
        a, b, c = (points[i] for i in corner)
        normal = cross(sub(b, a), sub(c, a))
        length = norm(normal)
        if length < 1e-12:
            continue
        normal = tuple(value / length for value in normal)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            sides.setdefault(tuple(sorted((corner[i], corner[j]))), []).append(normal)
    edges = []
    for key, normals in sides.items():
        if len(normals) != 2 or dot(normals[0], normals[1]) < MESH_EDGE_COS or \
                (project(normals[0])[2] > 0) != (project(normals[1])[2] > 0):
            edges.append(key)
    return edges


def fit_shape(shape, width, height):
    """Вписує фігуру в картинку: точки в px, центр кадру - (0, 0). Штриховку рахуємо вже в px."""
    points = [point for part in shape["triangles"].values() for triangle in part for point in triangle]
    points += [point for line in shape["lines"] for point in line]
    low = [min(point[i] for point in points) for i in range(3)]
    high = [max(point[i] for point in points) for i in range(3)]
    scale = min(width / max(high[0] - low[0], 1e-6), height / max(high[1] - low[1], 1e-6))
    middle = [(low[i] + high[i]) / 2.0 for i in range(3)]

    def place(point):
        return tuple((point[i] - middle[i]) * scale for i in range(3))

    triangles = dict((tone, [tuple(place(p) for p in triangle) for triangle in part])
                     for tone, part in shape["triangles"].items())
    hatch = []
    for face in shape["hatches"]:
        loops = [[(u * scale, v * scale) for u, v in loop] for loop in face["loops"]]
        origin, u, v = place(face["origin"]), face["u"], face["v"]
        unit = hatch_unit(face["pattern"], scale / MM_PER_FT)   # штриховка моделі - у масштабі самої фігури
        for ends in hatch_lines(face["pattern"], loops, unit, HATCH_MAX - len(hatch)):
            hatch.append(tuple(tuple(origin[i] + a * u[i] + b * v[i] for i in range(3)) for a, b in ends))
        if len(hatch) >= HATCH_MAX:
            break
    return triangles, [(place(a), place(b)) for a, b in shape["lines"]], hatch, (high[2] - low[2]) * scale


def ribbon(a, b, width, bias):
    """Лінія як смужка з двох трикутників, повернута до глядача."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.sqrt(dx * dx + dy * dy)
    if length < 1e-6:                                       # ребро дивиться прямо на глядача
        return []
    ux, uy = dx / length * width / 2.0, dy / length * width / 2.0
    a1, a2 = (a[0] - ux - uy, a[1] - uy + ux, a[2] + bias), (a[0] - ux + uy, a[1] - uy - ux, a[2] + bias)
    b1, b2 = (b[0] + ux - uy, b[1] + uy + ux, b[2] + bias), (b[0] + ux + uy, b[1] + uy - ux, b[2] + bias)
    return [(a1, a2, b1), (b1, a2, b2)]


# ── UI Helpers: форма картки з вирізом і рух (з ТЕП) ────────


def resample(pts, n):
    acc = [0.0]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        acc.append(acc[-1] + math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2))
    total = acc[-1] or 1.0
    out, j = [], 0
    for i in range(n):
        target = total * i / (n - 1.0)
        while j < len(acc) - 2 and acc[j + 1] < target:
            j += 1
        k = min(max((target - acc[j]) / ((acc[j + 1] - acc[j]) or 1.0), 0.0), 1.0)
        (xa, ya), (xb, yb) = pts[j], pts[j + 1]
        out.append((xa + (xb - xa) * k, ya + (yb - ya) * k))
    return out


def quad(p0, c, p1, steps):
    return [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * c[0] + u * u * p1[0],
             (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * c[1] + u * u * p1[1])
            for u in (i / float(steps) for i in range(steps + 1))]


def notched_corner(x0, y0, w, h, r, cx, cy, R, s, t, n=64):
    x1 = x0 + w
    ax = cx - math.sqrt(max(R * R - (cy - y0) ** 2, 0.0))
    by = cy + math.sqrt(max(R * R - (x1 - cx) ** 2, 0.0))
    start, end = (ax - s, y0), (x1, by + s)
    plain = [start, (x1 - r, y0)]
    plain += [(x1 - r + r * math.sin(a), y0 + r - r * math.cos(a))
              for a in (math.pi / 2 * i / 16.0 for i in range(1, 16))]
    plain += [(x1, y0 + r), end]
    if t <= 0.0:
        return resample(plain, n)
    ta = math.atan2(y0 - cy, ax - cx)
    tb = math.atan2(by - cy, x1 - cx)
    sweep = (ta - tb) % (2 * math.pi)
    d = min(s / R, sweep / 4.0)
    a1, a2 = ta - d, ta - sweep + d                         # дуга йде проти годинникової
    p1 = (cx + R * math.cos(a1), cy + R * math.sin(a1))
    p2 = (cx + R * math.cos(a2), cy + R * math.sin(a2))
    notch = quad(start, (ax, y0), p1, 8)
    notch += [(cx + R * math.cos(a1 + (a2 - a1) * i / 32.0), cy + R * math.sin(a1 + (a2 - a1) * i / 32.0))
              for i in range(1, 32)]
    notch += quad(p2, (x1, by), end, 8)
    a, b = resample(plain, n), resample(notch, n)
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
    ctx.ArcTo(Point(x1 - r, y1), WpfSize(r, r), 0.0, False, SweepDirection.Clockwise, True, True)
    ctx.LineTo(Point(x0 + r, y1), True, True)
    ctx.ArcTo(Point(x0, y1 - r), WpfSize(r, r), 0.0, False, SweepDirection.Clockwise, True, True)
    ctx.LineTo(Point(x0, y0 + r), True, True)
    ctx.ArcTo(Point(x0 + r, y0), WpfSize(r, r), 0.0, False, SweepDirection.Clockwise, True, True)
    ctx.Close()
    geo.Freeze()
    return geo


def glitch_band(u):                                         # спокійний рух смуги між опорними положеннями
    place = max(0.0, min(1.0, u)) * (len(GLITCH_STOPS) - 1)
    index = min(len(GLITCH_STOPS) - 2, int(place))
    part = place - index
    (t0, b0), (t1, b1) = GLITCH_STOPS[index], GLITCH_STOPS[index + 1]
    return t0 + (t1 - t0) * part, 100.0 - (b0 + (b1 - b0) * part)      # верх і низ смуги, % висоти


def glitch_swing(clock, period):
    phase = (clock / period) % 2.0
    return 1.0 - phase if phase < 1.0 else phase - 1.0


def glitch_jolt(now):                                       # різкий ривок: тонкі смуги далеко вбік
    def side():
        return random.choice((-1.0, 1.0))

    a, b = random.random() * 80.0, random.random() * 85.0
    length = 0.07 * math.sqrt(GLITCH_SPEED / 0.5)
    return {"until": now + length * random.randint(1, 3),
            "a": (a, a + 5.0 + random.random() * 22.0), "b": (b, b + 3.0 + random.random() * 14.0),
            "ax": side() * (1.3 + random.random() * 1.5), "bx": side() * (1.1 + random.random() * 1.2)}


def cut_bands(whole, cuts):                                 # смуги whole без смуг cuts
    parts = [whole]
    for top, bottom in cuts:
        left = []
        for start, end in parts:
            left.extend([(start, min(end, top)), (max(start, bottom), end)])
        parts = [(start, end) for start, end in left if end - start > 0.01]
    return parts


def meter_owners(counts, limit, segments):
    """Чия кожна поділка кола: номер типу або None - уже виправлене."""
    ends, total = [], 0
    for count in counts:
        total += count
        ends.append(total / float(max(limit, 1)))
    owners = []
    for index in range(segments):
        place = (index + 0.5) / segments
        owners.append(next((k for k, end in enumerate(ends) if end > place), None))
    return owners


def meter_tick(index, segments, size, inner):               # риска на колі від краю до inner
    angle = 2.0 * math.pi * index / segments
    x, y, middle = math.sin(angle), -math.cos(angle), size / 2.0
    outer = middle - 2.0
    return u"M{:.2f},{:.2f} L{:.2f},{:.2f}".format(middle + x * outer, middle + y * outer,
                                                   middle + x * inner, middle + y * inner)


def rim_point(position, half_x, half_y, r):
    """Місце на контурі кнопки (0..1) -> точка від центру, y вгору."""
    inner_x, inner_y, arc = half_x - r, half_y - r, math.pi / 2.0 * r
    quarter = inner_x + inner_y + arc
    s, sign_x, sign_y = (position % 1.0) * 4 * quarter, 1, 1
    if s > 3 * quarter:
        s, sign_y = 4 * quarter - s, -1
    elif s > 2 * quarter:
        s, sign_x, sign_y = s - 2 * quarter, -1, -1
    elif s > quarter:
        s, sign_x = 2 * quarter - s, -1
    if s <= inner_y:
        x, y = half_x, s
    elif s <= inner_y + arc:
        angle = (s - inner_y) / max(r, 0.0001)
        x, y = inner_x + math.cos(angle) * r, inner_y + math.sin(angle) * r
    else:
        x, y = inner_x - (s - inner_y - arc), half_y
    return x * sign_x, y * sign_y


def spot_brush(color, radius, core):
    """Кругле світло в px елемента: усередині core - повне, далі плавно згасає."""
    stops = GradientStopCollection()
    for index in range(9):
        t = index / 8.0
        u = max(0.0, min(1.0, (t - core) / max(1.0 - core, 0.0001)))
        alpha = 1.0 - u * u * u * (u * (u * 6.0 - 15.0) + 10.0)
        stops.Add(GradientStop(WpfColor.FromArgb(int(255 * alpha), *color), t))
    light = RadialGradientBrush(stops)
    light.MappingMode = BrushMappingMode.Absolute
    light.RadiusX = light.RadiusY = radius
    light.Opacity = 0.0
    return light


def motion_ms(ms):
    return ms if SystemParameters.ClientAreaAnimation else 0    # анімації вимкнено у Windows - одразу результат


def tween(target, prop, to, ms, ease_in=False, done=None, delay=0):
    animation = DoubleAnimation(float(to), Duration(TimeSpan.FromMilliseconds(motion_ms(ms))))
    if delay:
        animation.BeginTime = TimeSpan.FromMilliseconds(motion_ms(delay))
    ease = CubicEase() if ease_in else QuinticEase()
    ease.EasingMode = EasingMode.EaseInOut if ease_in else EasingMode.EaseOut
    animation.EasingFunction = ease
    if done is not None:
        animation.Completed += done
    target.BeginAnimation(prop, animation)


def set_shift(transform, x, y):
    transform.BeginAnimation(TranslateTransform.XProperty, None)    # інакше анімація тримає старе значення
    transform.BeginAnimation(TranslateTransform.YProperty, None)
    transform.X, transform.Y = x, y


def mesh_model(triangles, color):
    points = Point3DCollection()
    for triangle in triangles:
        for x, y, z in triangle:
            points.Add(Point3D(x, y, z))
    mesh = MeshGeometry3D()
    mesh.Positions = points                                 # без індексів: кожні три точки - трикутник
    material = DiffuseMaterial(brush(color))
    model = GeometryModel3D(mesh, material)
    model.BackMaterial = material
    return model


def shape_bitmap(data, width, height):
    """Hidden Line: грані закривають дальні ребра - це робить буфер глибини WPF."""
    triangles, lines, hatch, depth = fit_shape(data, width - 24.0, height - 44.0)
    group = Model3DGroup()
    group.Children.Add(AmbientLight(Colors.White))          # рівне світло: без тіней, як у Hidden Line
    for tone, part in triangles.items():
        group.Children.Add(mesh_model(part, FACE if tone is None else solid_color(tone)))
    for ends, ink, thickness, bias in ((hatch, HATCH_INK, HATCH_PX, SHAPE_BIAS_PX / 2.0),
                                       (lines, INK, INK_PX, SHAPE_BIAS_PX)):
        strips = []
        for a, b in ends:
            strips.extend(ribbon(a, b, thickness, bias))
        if strips:
            group.Children.Add(mesh_model(strips, ink))
    visual = ModelVisual3D()
    visual.Content = group
    camera = OrthographicCamera(Point3D(0.0, 9.0, depth / 2.0 + 20.0), Vector3D(0.0, 0.0, -1.0),
                                Vector3D(0.0, 1.0, 0.0), float(width))     # 9 px: фігура трохи нижче за чіп
    camera.NearPlaneDistance = 1.0
    camera.FarPlaneDistance = depth + 60.0
    view = Viewport3D()
    view.Camera = camera
    view.Children.Add(visual)
    size = WpfSize(width * PICTURE_SCALE, height * PICTURE_SCALE)
    view.Width, view.Height = size.Width, size.Height
    view.Measure(size)
    view.Arrange(Rect(0, 0, size.Width, size.Height))
    view.UpdateLayout()
    bitmap = RenderTargetBitmap(int(size.Width), int(size.Height), 96.0, 96.0, PixelFormats.Pbgra32)
    bitmap.Render(view)
    bitmap.Freeze()
    return bitmap


# ── Reports: звіт перевірки ─────────────────────────────────


def print_rows(rows, columns, title):
    if not rows:
        return
    shown = [[u"{}".format(cell).replace(u"|", u"&#124;") for cell in row] for row in rows[:REPORT_MAX_ROWS]]
    output.print_table(table_data=shown, columns=columns, title=title)
    if len(rows) > REPORT_MAX_ROWS:
        output.print_md(u"_Показано перші {} рядків з {}_".format(REPORT_MAX_ROWS, len(rows)))


def print_categories(model):
    total = count_by(model["elements"], "category")
    checked = count_by(model["to_check"], "category")
    failed = count_by(model["failed"], "category")
    rows = []
    for _, label in CATEGORIES_TO_CHECK:
        rows.append([label, total.get(label, 0) + failed.get(label, 0), checked.get(label, 0)])
    rows.append([u"Разом", sum(r[1] for r in rows), sum(r[2] for r in rows)])
    print_rows(rows, [u"Категорія", u"У моделі", u"Перевіряємо"], u"Блок 2. Зібрані елементи")


def print_excluded(model):
    rows = [[reason, count] for reason, count in sorted(count_by(model["excluded"], "excluded").items())]
    print_rows(rows, [u"Причина", u"Елементів"], u"Блок 2. Не перевіряємо")
    rows = [[output.linkify(f["id"]), f["category"], f["error"]] for f in model["failed"]]
    print_rows(rows, [u"Id", u"Категорія", u"Помилка"], u"Блок 2. Не вдалося прочитати")


def print_elements(cards, title=u"Блок 2. Дані елементів"):
    rows = []
    for info in cards:
        location, box = info["location"], info["box"]
        rotation = location["rotation"]
        created, demolished = info["phases"]
        rows.append([
            output.linkify(info["id"]), info["category"], info["name"], info["level"],
            u" → ".join(fmt_point(p) for p in location["points"]) or NO_VALUE,
            NO_VALUE if rotation is None else u"{:.1f}°".format(rotation * 57.29578),
            NO_VALUE if box is None else u" → ".join(fmt_point(p) for p in box),
            u"{} / {}".format(NO_VALUE if created is None else created + 1,
                              NO_VALUE if demolished is None else demolished + 1),
            info["option"], u"так" if info["in_group"] else u"ні", info["excluded"] or NO_VALUE,
            info["type_id"], info["host_id"] or NO_VALUE,
            u", ".join(u"{}".format(f) for f in info["flip"] if f is not None) or NO_VALUE,
        ])
    print_rows(rows, [u"Id", u"Категорія", u"Назва", u"Рівень", u"Місце, м", u"Поворот", u"Габарит, м",
                      u"Фаза: створено / знесено", u"Варіант", u"У групі", u"Не перевіряємо",
                      u"Id типу", u"Хост", u"Віддзеркалення"],
               title)


def print_findings(findings, title):
    if not findings:
        output.print_md(colored(u"✓ {}: нічого не знайдено".format(title), COLOR_OK))
        return
    rows = []
    for number, finding in enumerate(findings, 1):
        for info in finding["items"]:
            row = finding.get("rows", {}).get(info["value"])
            rows.append([number, finding["message"], TRUST_LABEL[finding["trust"]], output.linkify(info["id"]),
                         info["category"], info["name"], info["level"],
                         u"так" if info["in_group"] else u"ні", info["excluded"] or NO_VALUE,
                         KEEP_HINT if row is not None and row["keep"] else NO_VALUE,
                         deletion_cell(finding, info)])
    print_rows(rows, [u"№", u"Що збіглося", u"Довіра", u"Id", u"Категорія", u"Назва", u"Рівень",
                      u"У групі", u"Не перевіряємо", u"Пропозиція", u"Видалення"],
               u"{} - груп: {}".format(title, len(findings)))


def print_check_report(model, options):
    output.print_md(u"# {}".format(TITLE))
    output.print_md(u"**{}** / збір: {:.1f} с / аналіз: {:.1f} с / одиниці: {}".format(
        model["title"], model["collect_seconds"], model["analyze_seconds"], LIB_STATUS))
    if not model["english"]:
        output.print_md(colored(u"⚠ {}".format(NOT_ENGLISH.format(model["language"])), COLOR_WARN))
    if model["failed"]:
        output.print_md(colored(u"✗ Не вдалося прочитати елементів: {}".format(len(model["failed"])), COLOR_ERR))
    if options["categories"]:
        print_categories(model)
    if options["excluded"]:
        print_excluded(model)
    if options["elements"]:
        print_elements(model["elements"])
    if DEBUG_IDS:
        wanted = set(DEBUG_IDS)
        print_elements([c for c in model["elements"] if c["value"] in wanted], u"Діагностика: картки елементів")
    if options["merged"]:
        output.print_md(u"**Блок 7.** Попереджень Revit, підтверджених блоками 4 і 6: {} - "
                        u"вони показані лише там".format(model["confirmed"]))
    if options["warnings"]:
        print_findings([f for f in model["findings"] if f["source"] == SRC_WARNING], u"Блок 3. " + SRC_WARNING + u" (не підтверджені)")
    if options["exact"]:
        print_findings([f for f in model["findings"] if f["source"] == SRC_EXACT], u"Блок 4. " + SRC_EXACT)
    if options["overlap"]:
        stats = model["overlap_stats"]
        output.print_md(u"**Блок 5.** Пар-кандидатів за габаритами: {} / **блок 6:** не вдалося перетнути "
                        u"геометрію: {}".format(stats["candidates"], stats["failed"]))
        print_findings([f for f in model["findings"] if f["source"] == SRC_OVERLAP], u"Блок 6. " + SRC_OVERLAP)


# ── Діалог: тимчасова заміна вікна ──────────────────────────


def ask_plan(plans, count, note):
    dialog = TaskDialog(TITLE)
    dialog.MainInstruction = ASK_TEXT.format(count)
    dialog.MainContent = u"\n\n".join(p for p in (ASK_CONTENT, note) if p)
    links = (TaskDialogCommandLinkId.CommandLink1, TaskDialogCommandLinkId.CommandLink2)
    for link, plan in zip(links, plans):
        dialog.AddCommandLink(link, KEEP_LABEL[plan["keep_mode"]], ASK_OPTION.format(
            len(plan["delete"]), len(plan["hosted"]), len(plan["skipped"])))
    dialog.CommonButtons = TaskDialogCommonButtons.Cancel
    answer = dialog.Show()
    if answer == TaskDialogResult.CommandLink1:
        return plans[0]
    if answer == TaskDialogResult.CommandLink2:
        return plans[1]
    return None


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
        return JOB_NAME


BRUSHES = {}


def brush(color):
    if color not in BRUSHES:
        BRUSHES[color] = SolidColorBrush(ColorConverter.ConvertFromString(color))
        BRUSHES[color].Freeze()                             # спільний для всіх карток
    return BRUSHES[color]


class FilterTag(object):                                    # тег фільтра: кнопка і де вона зараз

    def __init__(self, button, order, on, shown_panel, hidden_panel, group):
        self.button = button
        self.order = order
        self.group = group                                  # усі теги цієї ж групи
        self.on = on
        self.shown_panel = shown_panel
        self.hidden_panel = hidden_panel


class DuplicateWindow(Window):

    # ── Вікно: створення, заголовок, кнопки ─────────────────────

    def __init__(self, xaml_file):
        wpf.LoadComponent(self, xaml_file)
        try:
            WindowInteropHelper(self).Owner = __revit__.MainWindowHandle
        except Exception:
            pass
        self.model = None
        self._revit_job = RevitJob()
        self._revit_event = ExternalEvent.Create(self._revit_job)
        self._restore_bounds = None
        self._source_tags = {}                              # джерело -> FilterTag
        self._category_tags = {}                            # категорія -> FilterTag
        self._pick_tags = []                                # групи карток: тег для кожної
        self._sections = []                                 # групи карток за типом проблеми
        self._tip_target = None                             # іконка, над якою стоїть курсор
        self._tip_timer = DispatcherTimer()
        self._tip_timer.Interval = TimeSpan.FromMilliseconds(TIP_DELAY_MS)
        self._tip_timer.Tick += self._tip_show
        self._cards = []                                    # картки вікна (parts), у порядку знахідок
        self._selected = set()                              # ключі обраних карток
        self._keep = {}                                     # ключ картки -> елемент без плашки (переніс людина)
        self._images = {}                                   # тип -> готове зображення WPF
        self._pies = {}                                     # готові контури «пирогів»
        self._timers = set()
        self._build_timer = None
        self._menus = [self._menu(self.RulesButton, "Rules"), self._menu(self.FilterButton, "Filter"),
                       self._menu(self.PickButton, "Pick")]
        for button, text in ((self.PickButton, UI_TIP_PICK), (self.FilterButton, UI_TIP_FILTER),
                             (self.RefreshButton, UI_TIP_REFRESH)):
            self._bind_tip(button, text)
        self._scrolling = None                              # плавне прокручування до групи
        self._seek = {"open": False, "at": SEEK_SHUT, "speed": 0.0, "to": SEEK_SHUT, "frame": None, "typed": 0}
        self.PreviewMouseDown += self._menu_outside
        self.PreviewMouseMove += self._seek_lean
        self._light = {"on": False, "spot": 0.4, "press": 0.0, "frame": None, "t": 0.0}
        self._light_key = spot_brush(LIGHT_COLOR, 20.0, LIGHT_SIZE[0] / sum(LIGHT_SIZE))
        self._light_back = spot_brush(LIGHT_COLOR, 20.0, LIGHT_SIZE[0] / sum(LIGHT_SIZE))
        self.LightKey.Stroke = self._light_key
        self.LightBack.Stroke = self._light_back
        self._glitch = {"on": False, "frame": None, "clock": 0.0, "t": 0.0, "next": 0.0, "jolt": None}
        self._meter = {"open": False, "limit": 0, "limits": {}, "state": None, "ticks": [], "rows": [], "owners": [], "data": [], "hover": None}
        self._build_meter()
        self._spot = {"x": 0.0, "y": 0.0, "to": (0.0, 0.0), "power": 0.0, "target": 0.0, "frame": None, "t": 0.0,
                      "places": None, "lit": []}
        self.PreviewMouseMove += self._mouse_light
        self.MouseLeave += self._mouse_gone
        self.PreviewKeyDown += self._menu_escape
        self.SizeChanged += lambda sender, args: self._close_menus(True)
        self._rules = load_rules()                          # порядок правил, який лишила людина
        self._rule_rows = []
        self._busy = False
        self._confirming = False                            # відкрито «так / ні» біля смітника
        self.AddHandler(ScrollViewer.ScrollChangedEvent, ScrollChangedEventHandler(self._scroll_changed))
        self._load = {"model": {}, "steps": None, "started": 0.0}
        self._closed = False
        self.Closed += self._on_closed
        self.Body.Visibility = self.Header.Visibility = Visibility.Hidden      # під скелетоном: місце є, фокуса немає
        self.SkeletonList.SizeChanged += self._place_skeleton
        self.ContentRendered += self._start_loading         # перевірка - після того, як вікно вже видно

    def Window_Loaded(self, sender, args):
        self.InfoText.Text = UI_INFO_READY

    def TitleBar_MouseLeftButtonDown(self, sender, args):
        if args.ClickCount == 2:
            self.TitleBar_Maximize(None, None)
        elif self._restore_bounds is None:
            self.DragMove()

    def TitleBar_Minimize(self, sender, args):
        from System.Windows import WindowState
        self.WindowState = WindowState.Minimized

    def TitleBar_Maximize(self, sender, args):
        if self._restore_bounds is not None:                # повернути звичайний розмір
            self.Left, self.Top, self.Width, self.Height = self._restore_bounds
            self._restore_bounds = None
            return
        self._restore_bounds = (self.Left, self.Top, self.Width, self.Height)
        area = SystemParameters.WorkArea                    # робоча область головного монітора
        self.Left, self.Top, self.Width, self.Height = area.X, area.Y, area.Width, area.Height

    def TitleBar_Close(self, sender, args):
        self.Close()

    # ── Скелетон і поетапне завантаження (як у ТЕП) ─────────────

    def _start_loading(self, sender, args):
        self.ContentRendered -= self._start_loading
        self._load["started"] = time.time()
        if motion_ms(1):
            half, low = SKELETON_PULSE
            pulse = DoubleAnimation(1.0, low, Duration(TimeSpan.FromMilliseconds(half)))
            pulse.AutoReverse = True
            pulse.RepeatBehavior = RepeatBehavior.Forever
            ease = SineEase()
            ease.EasingMode = EasingMode.EaseInOut
            pulse.EasingFunction = ease
            self.SkeletonPulse.BeginAnimation(UIElement.OpacityProperty, pulse)
        self._later(SKELETON_START_DELAY_MS, self._next_load_part)

    def _place_skeleton(self, sender, args):                # стільки ж карток у ряду, скільки буде справжніх
        step = CARD_W + CARD_GAP
        self.SkeletonCards.Width = max(1, int(self.SkeletonList.ActualWidth / step)) * step

    def _next_load_part(self):
        if not self._closed:
            self._revit_job.job = self._load_part
            self._revit_event.Raise()

    def _load_part(self, uiapp):                            # виконує Revit; між частинами скелетон пульсує
        if self._closed:
            return
        load, until = self._load, time.time() + SKELETON_PART_S
        try:
            if load["steps"] is None:
                load["steps"] = window_steps(uiapp.ActiveUIDocument.Document, load["model"])
            while time.time() < until:
                next(load["steps"])
        except StopIteration:
            self._load_model(load["model"])
            wait = SKELETON_MIN_S - (time.time() - load["started"])
            self._later(max(0.0, wait) * 1000.0, self._hide_skeleton)
            return
        except Exception as ex:
            TaskDialog.Show(TITLE, UI_LOAD_ERROR.format(ex))
            self.Close()
            return
        self._later(1, self._next_load_part)

    def _hide_skeleton(self):
        self.Body.Visibility = self.Header.Visibility = Visibility.Visible

        def hidden(sender, args):
            self.SkeletonLayer.Visibility = Visibility.Collapsed
            self.SkeletonPulse.BeginAnimation(UIElement.OpacityProperty, None)

        self.SkeletonLayer.IsHitTestVisible = False
        tween(self.SkeletonLayer, UIElement.OpacityProperty, 0.0, SKELETON_FADE_MS, done=hidden)

    def _on_closed(self, sender, args):                     # закрили під час завантаження - далі не рахуємо
        self._closed = True

    # ── Дані: завантаження і фільтр ─────────────────────────────

    def _load_model(self, model):
        self.model = model
        self._images = dict((key, image) for key, image in self._images.items()
                            if model["pictures"].get(key[0]) is image[0])   # змінилися лише ті, що перечитані
        keys = set(finding_key(f) for f in model["findings"])
        self._selected &= keys                              # після «Оновити» вибір і плашки лишаються
        self._keep = dict((key, value) for key, value in self._keep.items() if key in keys)
        hidden = set(name for tags in (self._source_tags, self._category_tags)
                     for name, tag in tags.items() if not tag.on)
        if not self._source_tags:                           # перше відкриття
            hidden = set(UI_HIDDEN_SOURCES)
        categories = {}
        for finding in model["findings"]:
            for category in set(c["category"] for c in finding["items"]):
                categories[category] = categories.get(category, 0) + 1
        order = sorted(categories, key=lambda c: (-categories[c], c))
        self._source_tags = self._fill_tags(UI_SOURCES, hidden, self.SourceShown, self.SourceHidden)
        apply_rules(model["findings"], self._rules)
        self._category_tags = self._fill_tags([(c, c) for c in order], hidden, self.CategoryShown, self.CategoryHidden)
        self._build_cards()

    # ── Фільтр: теги переїжджають між «показано» і «приховано» (Animated Tags) ──

    def _fill_tags(self, names, hidden, shown_panel, hidden_panel):
        tags = self._make_tags([(label, name not in hidden) for name, label in names], shown_panel, hidden_panel,
                               "TagButton", lambda tag: self._switch_tags([tag], not tag.on))
        return dict((name, tag) for (name, _), tag in zip(names, tags))

    def _make_tags(self, labels, shown_panel, hidden_panel, style, click):
        shown_panel.Children.Clear()
        hidden_panel.Children.Clear()
        tags = []
        for order, (label, on) in enumerate(labels):
            button = Button()
            button.Style = self.FindResource(style)
            button.Content = label
            button.RenderTransform = TranslateTransform(0.0, 0.0)
            button.Tag = u"on" if on else None
            (shown_panel if on else hidden_panel).Children.Add(button)
            tag = FilterTag(button, order, on, shown_panel, hidden_panel, tags)
            button.Click += self._tag_clicker(tag, click)
            tags.append(tag)
        return tags

    def _tag_clicker(self, tag, click):
        return lambda sender, args: click(tag)

    def _place_tag(self, tag):
        tag.button.Tag = u"on" if tag.on else None
        if tag.on:
            tag.shown_panel.Children.Add(tag.button)        # обраний - у кінець рамки
            return
        place = len([t for t in tag.group if not t.on and t.order < tag.order])
        tag.hidden_panel.Children.Insert(min(place, tag.hidden_panel.Children.Count), tag.button)

    def _all_tags(self):
        return list(self._source_tags.values()) + list(self._category_tags.values())

    def _switch_tags(self, tags, on):
        self._fly_tags([(tag, on) for tag in tags], self.FilterBody, [t.button for t in self._all_tags()] +
                       [self.CategoryTitle, self.CategoryBox, self.FilterResetButton])
        self._later(motion_ms(TAG_MS), self._apply_filter)  # картки - після руху, щоб він був плавним

    def _fly_tags(self, changes, root, movers):
        before = [(item, item.TranslatePoint(Point(0, 0), root)) for item in movers]
        for tag, on in changes:
            if tag.on != on:
                (tag.shown_panel if tag.on else tag.hidden_panel).Children.Remove(tag.button)
                tag.on = on
                self._place_tag(tag)
        for item in movers:                                 # нові місця міряємо без старого зсуву
            if not isinstance(item.RenderTransform, TranslateTransform):
                item.RenderTransform = TranslateTransform(0.0, 0.0)
            set_shift(item.RenderTransform, 0.0, 0.0)
        root.UpdateLayout()
        for item, old in before:                            # починаємо зі старого місця і їдемо на нове
            new = item.TranslatePoint(Point(0, 0), root)
            if abs(old.X - new.X) + abs(old.Y - new.Y) < 0.5:
                continue
            set_shift(item.RenderTransform, old.X - new.X, old.Y - new.Y)
            tween(item.RenderTransform, TranslateTransform.XProperty, 0.0, TAG_MS)
            tween(item.RenderTransform, TranslateTransform.YProperty, 0.0, TAG_MS)

    # ── Вибір: тег обирає всі картки свого типу проблеми ────────

    def PickButton_Click(self, sender, args):
        self._toggle_menu(self._menus[2])

    def _fill_picks(self):
        self._pick_tags = self._make_tags([(section["title"], False) for section in self._sections],
                                          self.PickShown, self.PickHidden, "PickTag", self._pick)

    def _section_keys(self, section):                       # лише те, що зараз видно
        return [finding_key(f) for f in section["findings"] if self._is_visible(f)]

    def _pick(self, tag):
        if self._busy:
            return
        section = self._sections[tag.order]
        source = self._source_tags[section["findings"][0]["source"]]
        if tag.on:
            self._select(self._selected - set(self._section_keys(section)))
            return
        if not source.on:                                   # тип приховано у фільтрі - спершу показуємо
            self._switch_tags([source], True)
            self._apply_filter()
        self._select(self._selected | set(self._section_keys(section)))

    def PickReset_Click(self, sender, args):
        if not self._busy:
            self._select(set())

    def _select(self, keys):
        changed = self._selected ^ keys
        self._selected = keys
        for parts in self._cards:
            if parts["key"] in changed:
                self._style_card(parts, self._on_screen(parts))
        self._update_state()

    def _sync_picks(self):                                  # картку зняли вручну - тег повертається до необраних
        changes = []
        for tag, section in zip(self._pick_tags, self._sections):
            keys = self._section_keys(section)
            on = bool(keys) and self._selected.issuperset(keys)
            if on != tag.on:
                changes.append((tag, on))
        if changes:
            self._fly_tags(changes, self.PickList, [t.button for t in self._pick_tags] + [self.PickResetButton])

    def _is_visible(self, finding):
        if not self._source_tags[finding["source"]].on:
            return False
        if not any(self._category_tags[c["category"]].on for c in finding["items"]):
            return False
        query = (self.SearchBox.Text or u"").strip().lower()
        return not query or any(query in u"{}".format(c["value"]) or query in (c["name"] or u"").lower()
                                for c in finding["items"])

    def _apply_filter(self):                                # картки не перебудовуємо - лише ховаємо зайві
        for parts in self._cards:
            parts["visible"] = self._is_visible(parts["finding"])
            parts["card"].Visibility = Visibility.Visible if parts["visible"] else Visibility.Collapsed
        for section in self._sections:
            section["visible"] = any(self._is_visible(f) for f in section["findings"])
            section["panel"].Visibility = Visibility.Visible if section["visible"] else Visibility.Collapsed
            section["header"].Visibility = section["panel"].Visibility
        self._fill_meter()
        self._later(0, self._spot_moved)
        self._later(0, self._place_headers)                 # після того, як WPF перерахує розміри
        self._update_state()

    def Search_TextChanged(self, sender, args):
        self.SearchHint.Visibility = Visibility.Collapsed if self.SearchBox.Text else Visibility.Visible
        self._apply_filter()
        self.SeekLens.Stroke = brush(UI_COLOR_TEXT)         # лінза світлішає на час набору
        self._seek["typed"] += 1
        typed = self._seek["typed"]

        def rest():
            if self._seek["typed"] == typed:
                self.SeekLens.Stroke = brush(UI_COLOR_BUTTON)

        self._later(SEEK_BUSY_MS, rest)

    # ── Пошук: коло стає полем (один об'єкт, стан - його ширина) ──

    def Seek_Click(self, sender, args):
        if self._seek["open"]:
            return
        self._seek["open"] = True
        self._seek_press(0.92)

        def grow():                                         # стиснулося - тепер розкривається, курсор одразу в полі
            self._seek_press(1.0)
            self._seek_to(True)
            self.SearchBox.Focus()

        self._later(motion_ms(SEEK_PRESS_MS), grow)

    def _seek_press(self, size):
        scale, shift = self.SeekBox.RenderTransform.Children[0], self.SeekBox.RenderTransform.Children[1]
        tween(scale, ScaleTransform.ScaleXProperty, size, SEEK_PRESS_MS)
        tween(scale, ScaleTransform.ScaleYProperty, size, SEEK_PRESS_MS)
        shift.X = shift.Y = 0.0

    def _seek_to(self, on):
        self._seek["open"] = on
        self._seek["to"] = SEEK_OPEN if on else SEEK_SHUT
        self.SearchBox.IsHitTestVisible = on
        self.SeekHit.Visibility = Visibility.Collapsed if on else Visibility.Visible
        if not motion_ms(1):
            self._seek_width(self._seek["to"])
            return
        if self._seek["frame"] is not None:
            return                                          # пружина вже рухається - просто нова ціль
        clock = {"t": time.time()}

        def frame(sender, args):
            now, seek = time.time(), self._seek
            step = max(0.0, min(2.5, (now - clock["t"]) * 60.0))
            clock["t"] = now
            seek["speed"] = (seek["speed"] + (seek["to"] - seek["at"]) * SEEK_SPRING[0] * step) * SEEK_SPRING[1] ** step
            width = seek["at"] + seek["speed"] * step
            if abs(seek["to"] - width) < 0.1 and abs(seek["speed"]) < 0.1:
                CompositionTarget.Rendering -= frame
                seek["frame"], seek["speed"], width = None, 0.0, seek["to"]
            self._seek_width(width)

        self._seek["frame"] = frame
        CompositionTarget.Rendering += frame

    def _seek_width(self, width):
        self._seek["at"] = width
        self.SeekBox.Width = max(SEEK_SHUT, width)
        part = (width - SEEK_SHUT) / (SEEK_OPEN - SEEK_SHUT)
        say = max(0.0, min(1.0, (part - 0.55) / 0.45))      # текст - в останній третині, коли йому вже є місце
        self.SearchBox.Opacity = say
        self.SearchHint.Opacity = say

    def Search_Away(self, sender, args):                    # порожнє поле згортається, з текстом - лишається
        if self._seek["open"] and not (self.SearchBox.Text or u"").strip():
            self._seek_to(False)

    def Search_Key(self, sender, args):
        if args.Key == Key.Escape:
            args.Handled = True
            self.SearchBox.Text = u""
            self._seek_to(False)
            Keyboard.ClearFocus()

    def _seek_lean(self, sender, args):
        if self._seek["open"] or not motion_ms(1):
            return
        shift = self.SeekBox.RenderTransform.Children[1]
        point = args.GetPosition(self.SeekBox)
        dx = point.X + shift.X - SEEK_SHUT / 2.0            # від місця спокою, а не від зсунутого кола
        dy = point.Y + shift.Y - SEEK_SHUT / 2.0
        far = math.sqrt(dx * dx + dy * dy)
        pull = (1.0 - far / SEEK_LEAN[0]) ** 1.4 * SEEK_LEAN[1] if 1.0 < far < SEEK_LEAN[0] else 0.0
        shift.X = dx / far * pull if pull else 0.0
        shift.Y = dy / far * pull if pull else 0.0

    def CheckAllButton_Click(self, sender, args):
        if not self.model["findings"]:                      # дублікатів не було - перечитуємо модель
            self.RefreshButton_Click(None, None)
            return
        if self.SearchBox.Text:
            self.SearchBox.Text = u""
        self._seek_to(False)
        self.FilterReset_Click(None, None)

    def FilterReset_Click(self, sender, args):
        self._switch_tags([tag for tag in self._all_tags() if not tag.on], True)

    # ── «Правила» й «Фільтр»: вікно виростає зі своєї кнопки (з ТЕП, «Готовність») ──

    def _menu(self, button, name):
        menu = {"button": button, "open": False, "sizing": False, "box": None}
        for key, part in (("host", "Menu"), ("sizer", "Sizer"), ("spread", "Spread"), ("body", "Shape"), ("edge", "Edge"),
                          ("content", "Panel"), ("scroll", "Scroll")):
            menu[key] = getattr(self, name + part)
        menu["sizer"].SizeChanged += lambda sender, args: self._menu_layout(menu)
        menu["spread"].SizeChanged += lambda sender, args: self._menu_layout(menu)
        menu["content"].SizeChanged += lambda sender, args: self._menu_resized(menu)
        return menu

    def FilterButton_Click(self, sender, args):
        self._toggle_menu(self._menus[1])

    def _toggle_menu(self, menu):
        if menu["open"]:
            self._close_menu(menu)
        else:
            self._open_menu(menu)

    def _open_menu(self, menu):
        button, layer, content = menu["button"], self.MenuLayer, menu["content"]
        corner = button.TranslatePoint(Point(0, 0), layer)
        right = self.RefreshButton.TranslatePoint(Point(self.RefreshButton.ActualWidth, 0), button).X
        x1 = max(right, button.ActualWidth)
        x0 = min(x1 - MENU_W, 0.0)
        menu["box"] = (button.ActualWidth, button.ActualHeight, x0, x1)
        menu["open"] = menu["sizing"] = True
        Canvas.SetLeft(menu["host"], corner.X)
        Canvas.SetTop(menu["host"], corner.Y)
        top = button.ActualHeight + MENU_GAP
        content.Width = x1 - x0
        content.MaxHeight = max(120.0, layer.ActualHeight - corner.Y - top - 24.0)     # вище за вікно - прокрутка
        Canvas.SetLeft(content, x0)
        Canvas.SetTop(content, top)
        menu["host"].Visibility = Visibility.Visible
        frame = button.Template.FindName("Bd", button)      # низ кнопки відкривається у вікно
        if frame is not None:
            frame.BorderThickness = Thickness(1, 1, 1, 0)
            frame.CornerRadius = CornerRadius(4, 4, 0, 0)
            frame.BorderBrush = brush(UI_COLOR_BORDER)
            frame.Background = brush(MENU_BG)
        for item, prop in ((menu["sizer"], FrameworkElement.HeightProperty), (menu["spread"], FrameworkElement.WidthProperty),
                           (content, UIElement.OpacityProperty)):
            item.BeginAnimation(prop, None)
        menu["sizer"].Height = menu["spread"].Width = content.Opacity = 0.0
        content.Measure(WpfSize(x1 - x0, float("inf")))
        self._menu_layout(menu)

        def done(sender, args):
            menu["sizing"] = False
            self._menu_resized(menu)

        tween(menu["sizer"], FrameworkElement.HeightProperty, content.DesiredSize.Height + MENU_GAP, MENU_GROW_H_MS)
        tween(menu["spread"], FrameworkElement.WidthProperty, MENU_SPREAD, MENU_GROW_W_MS, True, done, MENU_GROW_H_MS)
        tween(content, UIElement.OpacityProperty, 1.0, MENU_TEXT_MS, delay=MENU_GROW_H_MS + MENU_GROW_W_MS)

    def _menu_resized(self, menu):                          # теги переїхали - вікно плавно росте чи меншає
        if menu["open"] and not menu["sizing"]:
            tween(menu["sizer"], FrameworkElement.HeightProperty, menu["content"].ActualHeight + MENU_GAP, TAG_MS)

    def _menu_layout(self, menu):
        if menu["box"] is None:
            return
        button_w, button_h, x0, x1 = menu["box"]
        spread = max(0.0, min(1.0, menu["spread"].ActualWidth / MENU_SPREAD))
        edge, left, right, bottom = menu_outline(button_w, button_h, x0, x1, menu["sizer"].ActualHeight, spread)
        menu["edge"].Data = WpfGeometry.Parse(edge)
        menu["body"].Data = WpfGeometry.Parse(edge + u" Z")
        menu["content"].Clip = RectangleGeometry(Rect(left - x0, 0, max(0.0, right - left),
                                                      max(0.0, bottom - button_h - MENU_GAP)))

    def _close_menu(self, menu, at_once=False):
        if not menu["open"]:
            return
        menu["open"], menu["sizing"] = False, True

        def hidden(sender=None, args=None):
            if menu["open"]:                                # поки ховалось, його відкрили знову
                return
            menu["host"].Visibility = Visibility.Collapsed
            button = menu["button"]
            frame = button.Template.FindName("Bd", button)
            if frame is not None:                           # кнопка - знову звичайна
                for prop in (Border.BorderThicknessProperty, Border.CornerRadiusProperty, Border.BorderBrushProperty,
                             Border.BackgroundProperty):
                    frame.ClearValue(prop)

        if at_once:
            hidden()
            return
        text, side = MENU_CLOSE_MS // 2, MENU_CLOSE_MS * 3 // 4
        tween(menu["content"], UIElement.OpacityProperty, 0.0, text)
        tween(menu["spread"], FrameworkElement.WidthProperty, 0.0, side, True, delay=text)
        tween(menu["sizer"], FrameworkElement.HeightProperty, 0.0, side, done=hidden, delay=text + side)

    def _close_menus(self, at_once=False):
        for menu in self._menus:
            self._close_menu(menu, at_once)

    def _menu_outside(self, sender, args):                  # клік повз вікно й повз його кнопку
        self._tip_hide()
        for menu in self._menus:
            if not menu["open"]:
                continue
            inside = False
            for item in (menu["content"], menu["button"]):
                point = args.GetPosition(item)
                inside = inside or (0 <= point.X <= item.ActualWidth and 0 <= point.Y <= item.ActualHeight)
            if not inside:
                self._close_menu(menu)
        point = args.GetPosition(self.Meter)
        if self._meter["open"] and not (0 <= point.X <= self.Meter.ActualWidth and 0 <= point.Y <= self.Meter.ActualHeight):
            self._open_meter(False)

    def _menu_escape(self, sender, args):
        if args.Key == Key.Escape:
            self._close_menus()
            self._open_meter(False)

    # ── Назва вікна: «глюк», поки на ній курсор (Glitch Text) ───

    def Title_Enter(self, sender, args):
        glitch = self._glitch
        glitch["on"] = True
        self.GlitchBase.Foreground = brush(UI_COLOR_ACCENT)
        if glitch["frame"] is None and motion_ms(1):
            glitch["t"] = glitch["next"] = time.time()
            glitch["frame"] = self._glitch_frame
            self.GlitchA.Visibility = self.GlitchB.Visibility = Visibility.Visible
            CompositionTarget.Rendering += glitch["frame"]

    def Title_Leave(self, sender, args):
        glitch = self._glitch
        glitch["on"] = False
        self.GlitchBase.Foreground = brush(UI_COLOR_TEXT)
        if glitch["frame"] is not None:
            CompositionTarget.Rendering -= glitch["frame"]
            glitch["frame"] = glitch["jolt"] = None
        self.GlitchBase.Clip = None
        self.GlitchA.Visibility = self.GlitchB.Visibility = Visibility.Collapsed

    def _glitch_frame(self, sender, args):
        glitch, now = self._glitch, time.time()
        glitch["clock"] += min(0.1, now - glitch["t"])
        glitch["t"] = now
        if now >= glitch["next"]:
            if glitch["jolt"] is not None and now >= glitch["jolt"]["until"]:
                glitch["jolt"] = None
            if glitch["jolt"] is None and random.random() < GLITCH_POWER * GLITCH_POWER * 0.35:
                glitch["jolt"] = glitch_jolt(now)
            glitch["next"] = now + 0.07 * math.sqrt(GLITCH_SPEED / 0.5) * (0.7 + random.random() * 0.6)
        reach = GLITCH_OFFSET * (0.4 + 1.2 * GLITCH_POWER)
        a = glitch_band(glitch_swing(glitch["clock"], 3.0 * GLITCH_SPEED))
        b = glitch_band(glitch_swing(glitch["clock"], 2.0 * GLITCH_SPEED))
        ax, bx = reach, -reach
        jolt = glitch["jolt"]
        if jolt is not None and now < jolt["until"]:
            a, b, ax, bx = jolt["a"], jolt["b"], reach * jolt["ax"], reach * jolt["bx"]
        self.GlitchBase.Clip = self._glitch_clip(cut_bands((0.0, 100.0), [a, b]))   # звідси смуги «вирізані»
        self.GlitchA.Clip = self._glitch_clip([a])
        self.GlitchB.Clip = self._glitch_clip(cut_bands(b, [a]))
        self.GlitchA.RenderTransform.X, self.GlitchB.RenderTransform.X = ax, bx
        self.GlitchShadowA.RenderTransform.X, self.GlitchShadowB.RenderTransform.X = -ax / 2.0, -bx / 2.0

    def _glitch_clip(self, bands):
        width, height = self.GlitchBase.ActualWidth, self.GlitchBase.ActualHeight
        group = GeometryGroup()
        for top, bottom in bands:
            group.Children.Add(RectangleGeometry(Rect(-40.0, height * max(top, 0.0) / 100.0, width + 80.0,
                                                      height * max(0.0, min(bottom, 100.0) - max(top, 0.0)) / 100.0)))
        return group

    # ── Лічильник проблем: коло біля назви, росте праворуч (Context Meter) ──

    def _build_meter(self):
        for index in range(METER_SEGMENTS):
            tick = WpfPath()
            tick.StrokeThickness = 2.0
            tick.StrokeStartLineCap = tick.StrokeEndLineCap = PenLineCap.Round
            self._meter["ticks"].append(tick)
            self.MeterRing.Children.Add(tick)
        for source, label in UI_SOURCES:
            self._meter["rows"].append(self._meter_row(source, label))

    def _meter_row(self, source, label):
        border = Border()
        border.Height = 16
        border.CornerRadius = CornerRadius(5)
        border.Padding = Thickness(8, 0, 8, 0)
        border.Background = brush(u"#00000000")
        border.Cursor = Cursors.Hand
        grid = WpfGrid()
        for width in (17, 134, 66, None):
            column = ColumnDefinition()
            if width is not None:
                column.Width = GridLength(width)
            grid.ColumnDefinitions.Add(column)
        dot = Border()
        dot.Width = dot.Height = 9
        dot.CornerRadius = CornerRadius(3)
        dot.Background = brush(METER_COLORS[source])
        dot.HorizontalAlignment = HorizontalAlignment.Left
        track = Border()
        track.Width, track.Height = 60, 5
        track.CornerRadius = CornerRadius(2.5)
        track.Background = brush(METER_EMPTY)
        track.HorizontalAlignment = HorizontalAlignment.Left
        fill = Border()
        fill.Width, fill.Height = 0, 5
        fill.CornerRadius = CornerRadius(2.5)
        fill.Background = brush(METER_COLORS[source])
        fill.HorizontalAlignment = HorizontalAlignment.Left
        track.Child = fill
        count = self._text(u"0", 11)
        count.HorizontalAlignment = HorizontalAlignment.Right
        for index, item in enumerate((dot, self._text(label, 11, UI_COLOR_BUTTON), track, count)):
            WpfGrid.SetColumn(item, index)
            grid.Children.Add(item)
        border.Child = grid
        row = {"source": source, "label": label, "border": border, "fill": fill, "count": count}
        border.MouseEnter += lambda sender, args: self._light_meter(row)
        border.MouseLeftButtonUp += lambda sender, args: self._show_source(source)
        self.MeterRows.Children.Add(border)
        return row

    def _fill_meter(self):                                  # межа кола - скільки проблем було, коли вікно відкрили
        meter, limits = self._meter, self._meter["limits"]
        counts = count_by(self.model["findings"], "source")
        shown = []
        for row in meter["rows"]:
            source = row["source"]
            limits[source] = max(limits.get(source, 0), counts.get(source, 0))
            shown.append(source not in METER_BY_FILTER or self._source_tags[source].on)
        state = [(on, counts.get(row["source"], 0), limits[row["source"]]) for on, row in zip(shown, meter["rows"])]
        if state == meter["state"]:
            return
        meter["state"] = state
        meter["data"] = [count if on else 0 for on, count, limit in state]
        meter["limit"] = sum(limit for on, count, limit in state if on)
        meter["owners"] = meter_owners(meter["data"], meter["limit"], METER_SEGMENTS)
        for row, on in zip(meter["rows"], shown):
            row["border"].Visibility = Visibility.Visible if on else Visibility.Collapsed
        for row, count in zip(meter["rows"], meter["data"]):
            row["count"].Text = u"{}".format(count)
        self._light_meter(None)
        if meter["open"]:
            self._grow_bars(True)

    def _grow_bars(self, on):
        meter = self._meter
        for index, (row, count) in enumerate(zip(meter["rows"], meter["data"])):
            width = 60.0 * count / max(meter["limit"], 1) if on else 0.0
            tween(row["fill"], FrameworkElement.WidthProperty, width, METER_MS, delay=16 * index if on else 0)

    def _light_meter(self, chosen):                         # рядок під курсором - його частина кола яскрава
        meter, total = self._meter, sum(self._meter["data"])
        meter["hover"] = chosen
        for index, tick in enumerate(meter["ticks"]):
            owner = meter["owners"][index] if meter["owners"] else None
            row = meter["rows"][owner] if owner is not None else None
            lit = chosen is not None and row is chosen
            tick.Data = WpfGeometry.Parse(meter_tick(index, METER_SEGMENTS, METER_RING, METER_INNER[lit]))
            tick.Stroke = brush(METER_COLORS[row["source"]] if row is not None else METER_EMPTY)
            tween(tick, UIElement.OpacityProperty, 1.0 if chosen is None or lit else 0.24, METER_MS // 2)
        for row in meter["rows"]:
            row["border"].Background = brush(UI_COLOR_HEAD if row is chosen else u"#00000000")
        if chosen is None:
            fixed = meter["limit"] - total
            self.MeterValue.Text = u"{}".format(total)
            self.MeterTitle.Text = UI_METER_TITLE
            self.MeterNote.Text = UI_METER_FIXED.format(fixed, meter["limit"]) if fixed else UI_METER_NONE
            return
        count = meter["data"][meter["rows"].index(chosen)]
        share = int(round(100.0 * count / max(total, 1)))
        self.MeterValue.Text = u"{}".format(count)
        self.MeterTitle.Text = chosen["label"]
        self.MeterNote.Text = UI_METER_SHARE.format(count, share)

    def MeterRows_Leave(self, sender, args):
        self._light_meter(None)

    def Meter_Click(self, sender, args):
        self._open_meter(not self._meter["open"])

    def _open_meter(self, on):
        if on == self._meter["open"]:
            return
        self._meter["open"] = on
        left = self.Meter.TranslatePoint(Point(0, 0), self.RootBorder).X
        room = max(METER_W[0], self.RootBorder.ActualWidth - left - 24.0)      # вузьке вікно - не ширше за край
        tween(self.Meter, FrameworkElement.WidthProperty, min(METER_W[1], room) if on else METER_W[0], METER_MS)
        tween(self.MeterBody, UIElement.OpacityProperty, 1.0 if on else 0.0, METER_MS // 2,
              delay=METER_MS // 3 if on else 0)
        self.MeterBody.IsHitTestVisible = on
        self._grow_bars(on)
        if not on:
            self._light_meter(None)

    def _show_source(self, source):                         # клік по типу - до його карток
        sections = [section for section in self._sections if section["findings"][0]["source"] == source]
        if not sections or self._busy:
            return
        if not self._source_tags[source].on:                # прихований у фільтрі - показуємо
            self._switch_tags([self._source_tags[source]], True)
            self._apply_filter()
        self._later(30, lambda: self._scroll_to(sections[0]))   # після того, як картки стануть на місця

    # ── Правила: порядок перетягуванням, плашки переїжджають самі ──

    def RulesButton_Click(self, sender, args):
        if not self._rule_rows:
            self._build_rules()
        self._toggle_menu(self._menus[0])

    def _build_rules(self):
        labels = dict(RULES)
        self.RulesCanvas.Height = sum(rule_height(rule) for rule in self._rules)
        for rule in self._rules:
            row = self._rule_divider() if rule == RULE_LINE else self._rule_row(rule, labels[rule])
            row["shift"] = TranslateTransform(0.0, 0.0)
            row["border"].Width = self.RulesCanvas.Width
            row["border"].RenderTransform = row["shift"]
            self._rule_rows.append(row)
            self.RulesCanvas.Children.Add(row["border"])
            if rule != RULE_LINE:
                self._bind_rule(row)
        for row, top in zip(self._rule_rows, rule_tops(self._rules)):
            row["shift"].Y = top
        self._fade_rules()

    def _rule_row(self, rule, text):
        border = Border()
        border.Height = RULE_STEP - 6.0
        border.CornerRadius = CornerRadius(6)
        border.Background = brush(UI_COLOR_CARD)
        border.BorderBrush = brush(UI_COLOR_BORDER)
        border.BorderThickness = Thickness(1)
        border.Padding = Thickness(10, 0, 10, 0)
        border.Cursor = Cursors.SizeNS
        line = StackPanel()
        line.Orientation = Orientation.Horizontal
        grip = WpfPath()
        grip.Data = WpfGeometry.Parse(u"M3,4.5 H13 M3,8 H13 M3,11.5 H13")
        grip.Width = grip.Height = 16
        grip.Stroke = brush(UI_COLOR_MUTED)
        grip.StrokeThickness = ICON_STROKE
        grip.VerticalAlignment = VerticalAlignment.Center
        line.Children.Add(grip)
        label = self._text(text, 11, UI_COLOR_BUTTON)
        label.Margin = Thickness(8, 0, 0, 0)
        line.Children.Add(label)
        border.Child = line
        return {"rule": rule, "border": border, "line": line}

    def _rule_divider(self):                                # лінія: правило, яке її перетнуло, перестає діяти
        grid = WpfGrid()
        grid.Height = RULE_LINE_H - 6.0
        stroke = Border()
        stroke.Height = 1
        stroke.Background = brush(UI_COLOR_BORDER)
        stroke.VerticalAlignment = VerticalAlignment.Center
        grid.Children.Add(stroke)
        back = Border()
        back.Background = brush(u"#1E1E21")
        back.Padding = Thickness(10, 0, 10, 0)
        back.HorizontalAlignment = HorizontalAlignment.Center
        back.Child = self._text(UI_RULE_LINE, 10, UI_COLOR_MUTED)
        grid.Children.Add(back)
        return {"rule": RULE_LINE, "border": grid, "line": grid}

    def _fade_rules(self):
        below = False
        for row in self._rule_rows:
            if row["rule"] == RULE_LINE:
                below = True
                continue
            tween(row["line"], UIElement.OpacityProperty, RULE_FADED if below else 1.0, PLAQUE_MS)

    def _bind_rule(self, row):
        border, drag = row["border"], {"from": None}

        def down(sender, args):
            args.Handled = True
            if self._busy:
                return
            drag["from"] = args.GetPosition(self.RulesCanvas).Y - row["shift"].Y
            WpfPanel.SetZIndex(border, 1)
            border.BorderBrush = brush(UI_COLOR_BUTTON)
            border.CaptureMouse()

        def move(sender, args):
            if drag["from"] is None:
                return
            y = max(0.0, min(self.RulesCanvas.Height - RULE_STEP,
                             args.GetPosition(self.RulesCanvas).Y - drag["from"]))
            set_shift(row["shift"], 0.0, y)
            others = [other for other in self._rule_rows if other is not row]
            index = rule_slot(y, [other["rule"] for other in others])
            if index != self._rule_rows.index(row):         # сусідні правила й лінія розступаються
                self._rule_rows = others[:index] + [row] + others[index:]
                self._settle_rules(row)
                self._fade_rules()

        def finish():
            if drag["from"] is None:
                return
            drag["from"] = None
            WpfPanel.SetZIndex(border, 0)
            border.BorderBrush = brush(UI_COLOR_BORDER)
            self._settle_rules()
            self._rules_changed()

        def up(sender, args):
            args.Handled = True
            finish()
            border.ReleaseMouseCapture()

        border.MouseLeftButtonDown += down
        border.MouseMove += move
        border.MouseLeftButtonUp += up
        border.LostMouseCapture += lambda sender, args: finish()

    def _settle_rules(self, dragged=None):                  # усі рядки - на свої місця, крім того, який тягнуть
        for row, top in zip(self._rule_rows, rule_tops([row["rule"] for row in self._rule_rows])):
            if row is not dragged:
                tween(row["shift"], TranslateTransform.YProperty, top, PLAQUE_MS)

    def _rules_changed(self):
        rules = [row["rule"] for row in self._rule_rows]
        if rules == self._rules:
            return
        self._rules = rules
        try:
            save_rules(rules)
        except Exception:                                   # не записалося - порядок діє до закриття вікна
            pass
        before = [(parts, self._keep_of(parts)) for parts in self._cards]
        apply_rules(self.model["findings"], rules)
        for parts, old in before:
            keep = self._keep_of(parts)                     # перенесене вручну тут не змінюється
            if keep != old:
                self._fly_plaque(parts, keep, old)
        self._update_state()

    def _on_screen(self, parts):
        if not parts["visible"]:
            return False
        y = parts["card"].TranslatePoint(Point(0, 0), self.FindingsScroll).Y
        return -parts["card"].ActualHeight < y < self.FindingsScroll.ViewportHeight

    # ── Прокрутка: м'які краї (з ТЕП) ───────────────────────────

    def _scroll_changed(self, sender, args):
        scroll = args.OriginalSource
        if not isinstance(scroll, ScrollViewer) or isinstance(scroll.TemplatedParent, TextBox):
            return                                          # поля вводу - без маски
        if scroll == self.FindingsScroll:
            self._tip_hide()
            self._place_headers()
            if args.ExtentHeightChange or args.ViewportWidthChange or args.ViewportHeightChange:
                self._spot["places"] = None                 # картки перекомпонувалися
            self._spot_wake()
        top = scroll.VerticalOffset > 0.5
        bottom = scroll.VerticalOffset < scroll.ScrollableHeight - 0.5
        if not (top or bottom):
            scroll.OpacityMask = None                       # усе вміщається
            return
        size = max(scroll.ActualHeight, 1.0)
        edge = min(0.5, SCROLL_FADE_PX / size)
        head = edge
        if scroll == self.FindingsScroll:                   # наростає з прокруткою, щоб не з'являлося стрибком
            head = min(0.5, min(SCROLL_FADE_TOP, scroll.VerticalOffset) / size)
        clear, solid = WpfColor.FromArgb(0, 0, 0, 0), WpfColor.FromArgb(255, 0, 0, 0)
        mask = LinearGradientBrush()
        mask.StartPoint = Point(0, 0)
        mask.EndPoint = Point(0, 1)
        if top:
            mask.GradientStops.Add(GradientStop(clear, 0.0))
            mask.GradientStops.Add(GradientStop(WpfColor.FromArgb(70, 0, 0, 0), head * 0.55))   # спершу майже темно
        mask.GradientStops.Add(GradientStop(solid, head if top else 0.0))
        mask.GradientStops.Add(GradientStop(solid, 1.0 - edge))
        mask.GradientStops.Add(GradientStop(clear if bottom else solid, 1.0))
        scroll.OpacityMask = mask

    # ── Групи карток: заголовок лишається зверху, наступний його витісняє ──

    def _build_sections(self):
        self.FindingsList.Children.Clear()
        self.HeaderLayer.Children.Clear()
        self._sections = []
        for title, findings in group_sections(self.model["findings"]):
            panel = StackPanel()
            space = Border()                                # місце під заголовок: сам він - в окремому шарі
            space.Height = SECTION_H
            wrap = WrapPanel()
            wrap.HorizontalAlignment = HorizontalAlignment.Center
            panel.Children.Add(space)
            panel.Children.Add(wrap)
            self.FindingsList.Children.Add(panel)

            header = WpfGrid()
            header.Height = SECTION_H
            line = Border()
            line.Height = 1
            line.VerticalAlignment = VerticalAlignment.Center
            line.Background = brush(UI_COLOR_BORDER)
            pill = WpfGrid()
            pill.Height = 28
            pill.HorizontalAlignment = HorizontalAlignment.Center
            pill.VerticalAlignment = VerticalAlignment.Center
            back = Border()                                 # перериває лінію під текстом
            back.Background = self.FindResource("WindowBackgroundBrush")
            back.CornerRadius = CornerRadius(10)
            plate = Border()                                # плашка: проявляється, коли заголовок став зверху
            plate.Background = self.FindResource("GlassTintBrush")     # як інформаційна панель знизу
            plate.BorderBrush = self.FindResource("TableBorderBrush")
            plate.BorderThickness = Thickness(1)
            plate.CornerRadius = CornerRadius(10)
            plate.Opacity = 0.0
            text = self._text(title, 12, UI_COLOR_BUTTON)
            text.Margin = Thickness(16, 0, 16, 0)
            for child in (back, plate, text):
                pill.Children.Add(child)
            header.Children.Add(line)
            header.Children.Add(pill)
            self.HeaderLayer.Children.Add(header)
            self._sections.append({"title": title, "findings": findings, "panel": panel, "wrap": wrap,
                                   "header": header, "line": line, "plate": plate, "visible": True})
            self._bind_header(self._sections[-1], pill, line, text)
        self._fill_picks()

    def _bind_header(self, section, pill, line, text):      # клік по заголовку - до початку групи
        line.IsHitTestVisible = False
        pill.Background = brush(u"#00000000")
        pill.Cursor = Cursors.Hand
        pill.MouseEnter += lambda sender, args: setattr(text, "Foreground", brush(UI_COLOR_TEXT))
        pill.MouseLeave += lambda sender, args: setattr(text, "Foreground", brush(UI_COLOR_BUTTON))
        pill.MouseLeftButtonUp += lambda sender, args: self._scroll_to(section)

    def Header_Wheel(self, sender, args):                   # колесо над плашкою теж гортає список
        self._stop_scrolling()
        self.FindingsScroll.ScrollToVerticalOffset(self.FindingsScroll.VerticalOffset - args.Delta)

    def Findings_Wheel(self, sender, args):
        self._stop_scrolling()

    def _stop_scrolling(self):
        if self._scrolling is not None:
            CompositionTarget.Rendering -= self._scrolling
            self._scrolling = None

    def _scroll_to(self, section):
        self._stop_scrolling()
        scroll = self.FindingsScroll
        start = scroll.VerticalOffset
        end = min(section["panel"].TranslatePoint(Point(0, 0), self.FindingsList).Y, scroll.ScrollableHeight)
        t0, length = time.time(), max(1.0, motion_ms(SCROLL_MS))

        def frame(sender, args):
            k = min(1.0, (time.time() - t0) * 1000.0 / length)
            scroll.ScrollToVerticalOffset(start + (end - start) * (1.0 - (1.0 - k) ** 4))
            if k >= 1.0:
                self._stop_scrolling()

        self._scrolling = frame
        CompositionTarget.Rendering += frame

    def _place_headers(self):
        scroll = self.FindingsScroll
        width, height = scroll.ViewportWidth, scroll.ViewportHeight
        if width <= 0 or height <= 0:
            return
        step = CARD_W + CARD_GAP
        columns = max(1, int(width / step))
        for section in self._sections:
            if not section["visible"]:
                continue
            section["wrap"].Width = columns * step          # однакова сітка в усіх групах
            top = section["panel"].TranslatePoint(Point(0, 0), self.FindingsList).Y - scroll.VerticalOffset
            y, stuck = header_place(top, section["panel"].ActualHeight)
            header = section["header"]
            header.Width = width
            Canvas.SetTop(header, y)
            header.Opacity = max(0.0, min(1.0, (height - y) / SECTION_H))   # знизу з'являється плавно
            section["line"].Opacity = 1.0 - stuck
            section["plate"].Opacity = stuck

    # ── Підказка іконки групи: шар усередині вікна зі стрілкою (з ТЕП) ──

    def _bind_tip(self, element, content):
        def enter(sender, args):
            self._tip_hide()
            self._tip_target = (element, content)
            self._tip_timer.Start()

        def leave(sender, args):
            self._tip_hide()

        element.MouseEnter += enter
        element.MouseLeave += leave

    def _tip_hide(self):
        self._tip_timer.Stop()
        self._tip_target = None
        self.TipBox.BeginAnimation(UIElement.OpacityProperty, None)
        self.TipBox.Opacity = 0.0
        self.TipBox.Visibility = Visibility.Collapsed

    def _tip_show(self, sender=None, args=None):
        self._tip_timer.Stop()
        if self._tip_target is None:
            return
        element, content = self._tip_target
        box, layer = self.TipBox, self.TipLayer
        box.Content = content() if callable(content) else content
        box.Tag = u"top"
        box.Visibility = Visibility.Visible
        box.ApplyTemplate()
        frame = box.Template.FindName("Bd", box)
        if frame is not None:                               # схема залежностей ширша за текст
            frame.MaxWidth = 800.0 if getattr(box.Content, "Tag", None) == u"wide" else TIP_MAX_W
        self.UpdateLayout()
        w, h = box.ActualWidth, box.ActualHeight
        r = element.TransformToVisual(layer).TransformBounds(Rect(0, 0, element.ActualWidth, element.ActualHeight))
        want_x, want_y = r.X + (r.Width - w) / 2.0, r.Top - h - TIP_GAP_PX
        pad = 4.0                                           # у межах вікна; стрілка лишається на іконці
        if want_y < pad:                                    # зверху не вміщається - показуємо знизу
            box.Tag = u"bottom"
            want_y = r.Bottom + TIP_GAP_PX
        x = min(max(want_x, pad), layer.ActualWidth - w - pad)
        y = want_y
        arrow = box.Template.FindName("Arrow", box)
        if arrow is not None:
            limit = w / 2.0 - 12.0
            arrow.RenderTransform = TranslateTransform(max(-limit, min(limit, want_x - x)), 0.0)
        Canvas.SetLeft(box, x)
        Canvas.SetTop(box, y)
        tween(box, UIElement.OpacityProperty, 1.0, TIP_FADE_MS)

    # ── Картки: побудова ────────────────────────────────────────

    def _build_cards(self):
        if self._build_timer is not None:
            self._build_timer.Stop()
        offset = self.FindingsScroll.VerticalOffset
        self._tip_hide()
        self._build_sections()
        self._cards = []
        self._spot["places"], self._spot["lit"] = None, []
        queue = [(section, f) for section in self._sections for f in section["findings"]]

        def step(sender=None, args=None):
            for section, finding in queue[:CARD_BATCH]:
                parts = self._finding_card(finding)
                self._cards.append(parts)
                section["wrap"].Children.Add(parts["card"])
            del queue[:CARD_BATCH]
            self._apply_filter()
            if not queue:
                timer.Stop()
                if offset:
                    self.FindingsScroll.ScrollToVerticalOffset(offset)

        timer = DispatcherTimer()
        timer.Interval = TimeSpan.FromMilliseconds(10)
        timer.Tick += step
        self._build_timer = timer
        timer.Start()
        step()                                              # перші картки - одразу

    def _text(self, value, size=11, color=UI_COLOR_TEXT, bold=False):
        block = TextBlock()
        block.Text = u"{}".format(value)
        block.FontSize = size
        block.Foreground = brush(color)
        block.TextTrimming = TextTrimming.CharacterEllipsis
        block.VerticalAlignment = VerticalAlignment.Center
        if bold:
            block.FontWeight = FontWeights.SemiBold
        return block

    def _finding_card(self, finding):
        key = finding_key(finding)
        shared = is_shared(finding)
        card = WpfGrid()
        card.Width = CARD_W
        card.Margin = Thickness(CARD_GAP / 2, 0, CARD_GAP / 2, CARD_GAP)
        card.Cursor = Cursors.Hand
        card.Background = brush(u"#00000000")

        shape = WpfPath()                                   # рамка з вирізом: геометрію будуємо, коли відомий розмір
        shape.Fill = brush(UI_COLOR_CARD)
        shape.Stroke = brush(UI_COLOR_BORDER)
        shape.StrokeThickness = 1.0
        holder = Canvas()
        ray = spot_brush(SPOT_COLOR, SPOT_RADIUS, 1.0 - SPOT_SOFT)
        rim = WpfPath()                                     # край, що світиться біля курсора
        rim.Stroke = ray
        rim.StrokeThickness = 1.5
        for layer in (shape, rim):
            holder.Children.Add(layer)
        card.Children.Add(holder)

        body = DockPanel()
        body.Margin = Thickness(CARD_PAD)
        show = Button()
        show.Style = self.FindResource("EmptyButton")
        show.Content = UI_SHOW
        show.Margin = Thickness(0, 8, 0, 0)
        show.Tag = finding
        show.Click += self._show_finding
        DockPanel.SetDock(show, Dock.Bottom)
        body.Children.Add(show)
        stack = StackPanel()
        parts = {}
        frame = self._picture_frame(finding, parts)
        stack.Children.Add(frame)
        if shared:
            title = self._text(finding["items"][0]["name"], 14, UI_COLOR_TEXT, True)
            title.Margin = Thickness(3, 10, 3, 0)
            title.TextWrapping = TextWrapping.Wrap          # назва - вся; ряд карток стає по найвищій
            stack.Children.Add(title)
            level = self._text(finding["items"][0]["level"], 11, UI_COLOR_MUTED)
            level.Margin = Thickness(3, 3, 3, 0)
            stack.Children.Add(level)
        card.Children.Add(body)
        mark, check, dash = self._check_mark()
        card.Children.Add(mark)

        parts.update({"ray": ray, "rim": rim})
        parts.update({"card": card, "shape": shape, "frame": frame, "mark": mark, "check": check, "dash": dash,
                 "t": 0.0, "anim": None, "seq": 0, "finding": finding, "key": key, "visible": True, "cells": {}})
        table = self._elements_table(parts, shared)
        DockPanel.SetDock(table, Dock.Bottom)               # таблички в ряду карток - на одному рівні
        body.Children.Add(table)
        body.Children.Add(stack)
        card.SizeChanged += lambda s, e: self._shape_card(parts)
        card.MouseLeftButtonUp += lambda s, e: self._toggle_card(parts)
        self._style_plaques(parts)
        self._style_card(parts, animate=False)
        return parts

    def _check_mark(self):                                  # кружечок з галочкою - як у виборі файлів ТЕП
        mark = WpfGrid()
        mark.Width = mark.Height = DOT_D
        mark.HorizontalAlignment = HorizontalAlignment.Right
        mark.VerticalAlignment = VerticalAlignment.Top
        mark.Margin = Thickness(0, DOT_INSET, DOT_INSET, 0)
        mark.IsHitTestVisible = False
        mark.RenderTransformOrigin = Point(0.5 + 0.5 * 0.7071, 0.5 - 0.5 * 0.7071)
        mark.RenderTransform = ScaleTransform(0.0, 0.0)
        dot = WpfEllipse()
        dot.Fill = brush(UI_COLOR_ACCENT)
        mark.Children.Add(dot)
        check = WpfPath()
        check.Data = WpfGeometry.Parse(u"M6,10.3 L8.8,13 L14,7.3")
        check.Stroke = brush(u"#FFFFFF")
        check.StrokeThickness = 1.6
        check.StrokeStartLineCap = check.StrokeEndLineCap = PenLineCap.Round
        check.StrokeLineJoin = PenLineJoin.Round
        dash = 11.61 / check.StrokeThickness + 0.3
        pattern = DoubleCollection()
        pattern.Add(dash)
        pattern.Add(dash)
        check.StrokeDashArray = pattern
        check.StrokeDashCap = PenLineCap.Flat
        check.StrokeDashOffset = dash
        mark.Children.Add(check)
        return mark, check, dash

    # ── Картки: зображення ──────────────────────────────────────

    def _picture_frame(self, finding, parts):
        frame = WpfGrid()
        frame.Height = PICTURE_H
        frame.Background = brush(PAPER)
        keys = []
        for card in finding["items"]:
            if card.get("picture") not in keys:
                keys.append(card.get("picture"))
        keys = keys[:CARD_COLUMNS]                          # різні типи - зображення поруч, як колонки таблички
        width = (CARD_W - 2 * CARD_PAD) / len(keys)
        for index, key in enumerate(keys):
            column = ColumnDefinition()
            frame.ColumnDefinitions.Add(column)
            picture = self._picture(key, width)
            WpfGrid.SetColumn(picture, index)
            frame.Children.Add(picture)
        categories = []
        for card in finding["items"]:
            if card["category"] not in categories:
                categories.append(card["category"])
        pill = Border()                                     # тип сімейства - у стилі плашки групи
        pill.CornerRadius = CornerRadius(10)
        pill.Background = brush(UI_COLOR_CARD)
        pill.BorderBrush = brush(UI_COLOR_BORDER)
        pill.BorderThickness = Thickness(1)
        pill.Padding = Thickness(10, 0, 10, 0)
        pill.Height = 22
        pill.Margin = Thickness(8, 8, 60, 0)
        pill.HorizontalAlignment = HorizontalAlignment.Left
        pill.VerticalAlignment = VerticalAlignment.Top
        pill.Child = self._text(u" / ".join(categories), 11, UI_COLOR_BUTTON)
        WpfGrid.SetColumnSpan(pill, len(keys))
        frame.Children.Add(pill)
        column = StackPanel()                               # (i) і під нею - залежності
        column.Margin = Thickness(0, 8, 8, 0)
        column.HorizontalAlignment = HorizontalAlignment.Right
        column.VerticalAlignment = VerticalAlignment.Top
        column.RenderTransform = TranslateTransform(0.0, 0.0)
        column.Children.Add(self._round_icon(u"M11,10.2 V15.5 M11,6.9 V7", lambda: self._info_content(finding)))
        trees = link_trees(finding, self.model["nodes"])
        if trees:
            links = self._round_icon(LINK_ICON, lambda: self._links_content(parts, trees))
            links.Margin = Thickness(0, 6, 0, 0)
            column.Children.Add(links)
        WpfGrid.SetColumnSpan(column, len(keys))
        frame.Children.Add(column)
        parts["info"] = column.RenderTransform
        return frame

    def _round_icon(self, data, content):
        icon = WpfGrid()
        icon.Width = icon.Height = 22
        ring = WpfEllipse()
        ring.Fill = brush(UI_COLOR_CARD)
        ring.Stroke = brush(UI_COLOR_BORDER)
        ring.StrokeThickness = 1.0
        icon.Children.Add(ring)
        sign = WpfPath()
        sign.Data = WpfGeometry.Parse(data)
        sign.Stroke = brush(UI_COLOR_BUTTON)
        sign.StrokeThickness = ICON_STROKE
        sign.StrokeStartLineCap = sign.StrokeEndLineCap = PenLineCap.Round
        sign.StrokeLineJoin = PenLineJoin.Round
        icon.Children.Add(sign)
        self._bind_tip(icon, content)
        return icon

    def _info_content(self, finding):
        """Що збіглося → чіп попередження → для кожного Id: клавіша, фаза (якщо різні) і на що вплине видалення."""
        message, warned = finding["message"], finding["source"] == SRC_WARNING
        if message.endswith(MSG_WARNED):
            message, warned = message[:-len(MSG_WARNED)], True
        stack = StackPanel()
        stack.Children.Add(self._info_text(message, UI_COLOR_BUTTON, 0))
        if warned:
            stack.Children.Add(self._warned_chip())
        differ = len(set(card["phases"] for card in finding["items"])) > 1
        for card in finding["items"]:
            row = DockPanel()
            row.Margin = Thickness(0, 12, 0, 0)
            row.Children.Add(self._kbd(card["value"]))
            if differ:
                for line in phase_line(card, self.model["phases"]):
                    phase = self._info_text(line, UI_COLOR_BUTTON, 0)
                    phase.Margin = Thickness(8, 0, 0, 0)
                    row.Children.Add(phase)
            stack.Children.Add(row)
            for line in info_lines(finding, card):
                stack.Children.Add(self._info_text(line, UI_COLOR_BUTTON, 5))
        if differ:
            stack.Children.Add(self._info_text(UI_PHASE_DIFF, UI_COLOR_DANGER_TEXT, 12))
        return stack

    def _kbd(self, value):
        border = Border()
        border.Style = self.FindResource("Kbd")
        border.VerticalAlignment = VerticalAlignment.Top
        border.HorizontalAlignment = HorizontalAlignment.Left
        text = TextBlock()
        text.Text = u"{}".format(value)
        text.TextWrapping = TextWrapping.NoWrap
        border.Child = text
        return border

    def _warned_chip(self):                                 # точка → знак оклику, щойно підказка з'явилася
        chip = Border()
        chip.CornerRadius = CornerRadius(11)
        chip.Height = 22
        chip.Background = brush(UI_COLOR_HEAD)
        chip.BorderBrush = brush(UI_COLOR_BORDER)
        chip.BorderThickness = Thickness(1)
        chip.Padding = Thickness(4, 0, 10, 0)
        chip.Margin = Thickness(0, 8, 0, 0)
        chip.HorizontalAlignment = HorizontalAlignment.Left
        dot = WpfGrid()
        dot.Width = dot.Height = WARN_DOT
        dot.Margin = Thickness(0, 0, 6, 0)
        dot.RenderTransformOrigin = Point(0.5, 0.5)
        size = ScaleTransform(WARN_DOT_FROM, WARN_DOT_FROM)
        dot.RenderTransform = size
        circle = WpfEllipse()
        circle.Fill = brush(WARN_COLOR)
        dot.Children.Add(circle)
        sign = WpfPath()
        sign.Data = WpfGeometry.Parse(u"M7,3.6 V7.6 M7,10.1 V10.2")
        sign.Stroke = brush(u"#18181B")
        sign.StrokeThickness = ICON_STROKE
        sign.StrokeStartLineCap = sign.StrokeEndLineCap = PenLineCap.Round
        sign.Opacity = 0.0
        dot.Children.Add(sign)
        line = StackPanel()
        line.Orientation = Orientation.Horizontal
        line.Children.Add(dot)
        text = self._text(UI_WARNED, 11, UI_COLOR_BUTTON)
        text.TextWrapping = TextWrapping.NoWrap
        line.Children.Add(text)
        chip.Child = line
        for prop in (ScaleTransform.ScaleXProperty, ScaleTransform.ScaleYProperty):
            tween(size, prop, 1.0, WARN_MS, delay=TIP_FADE_MS)
        tween(sign, UIElement.OpacityProperty, 1.0, WARN_MS, delay=TIP_FADE_MS + WARN_MS // 2)
        return chip

    # ── Схема залежностей: хост згори, від нього лінії до залежних ──

    def _links_content(self, parts, trees):
        marked = set(self._marked_of(parts))
        stack = StackPanel()
        stack.Tag = u"wide"
        row = WrapPanel()
        row.MaxWidth = 760
        limit = LINK_CHILDREN if len(trees) == 1 else LINK_CHILDREN - 1
        for host, children in trees:
            row.Children.Add(self._link_tree(host, children, marked, limit))
        stack.Children.Add(row)
        if any(host in marked or marked & set(children) for host, children in trees):
            note = self._info_text(UI_LINKS_RED, UI_COLOR_MUTED, 4)
            note.HorizontalAlignment = HorizontalAlignment.Center
            stack.Children.Add(note)
        return stack

    def _link_tree(self, host, children, marked, limit):
        node_w, node_h = LINK_NODE
        shown = children if len(children) <= limit else children[:limit - 1]
        count = len(shown) + (1 if len(shown) < len(children) else 0)
        canvas = Canvas()
        canvas.Width = count * node_w + (count - 1) * LINK_GAP
        canvas.Height = 2 * node_h + LINK_LEVEL
        canvas.Margin = Thickness(10, 6, 10, 6)
        middle, below = canvas.Width / 2.0, node_h + LINK_LEVEL
        for index in range(count):
            left = index * (node_w + LINK_GAP)
            value = shown[index] if index < len(shown) else None
            gone = host in marked or value in marked        # разом зі стіною зникає все, що в ній
            self._link_line(canvas, link_path(middle, node_h, left + node_w / 2.0, below), gone, index)
            title = (self.model["nodes"].get(value, NO_VALUE) if value is not None
                     else UI_LINKS_MORE.format(len(children) - len(shown)))
            self._link_node(canvas, left, below, title, value, gone)
        self._link_node(canvas, middle - node_w / 2.0, 0.0, self.model["nodes"].get(host, NO_VALUE), host, host in marked)
        return canvas

    def _link_line(self, canvas, data, gone, index):
        geometry = WpfGeometry.Parse(data)
        for color, moving in ((UI_COLOR_BORDER, False), (UI_COLOR_DANGER if gone else UI_COLOR_ACCENT, True)):
            line = WpfPath()
            line.Data = geometry
            line.Stroke = brush(color)
            line.StrokeThickness = ICON_STROKE
            canvas.Children.Add(line)
            if moving:                                      # колір перетікає від хоста до залежного
                bounds = geometry.Bounds
                self._hide_stroke(line, (bounds.Width + bounds.Height) / line.StrokeThickness + 1.0)
                tween(line, Shape.StrokeDashOffsetProperty, 0.0, LINK_DRAW_MS, True, delay=TIP_FADE_MS + 60 * index)

    def _link_node(self, canvas, x, y, title, value, gone):
        node = Border()
        node.Width, node.Height = LINK_NODE
        node.CornerRadius = CornerRadius(10)
        node.Background = brush(u"#121214")
        node.BorderBrush = brush(UI_COLOR_DANGER if gone else UI_COLOR_GRID)
        node.BorderThickness = Thickness(1)
        stack = StackPanel()
        stack.VerticalAlignment = VerticalAlignment.Center
        chip = Border()                                     # тип - чіпом, під ним Id
        chip.CornerRadius = CornerRadius(9)
        chip.Background = brush(UI_COLOR_HEAD)
        chip.BorderBrush = brush(UI_COLOR_BORDER)
        chip.BorderThickness = Thickness(1)
        chip.Padding = Thickness(8, 0, 8, 0)
        chip.Height = 20
        chip.MaxWidth = LINK_NODE[0] - 12.0
        chip.HorizontalAlignment = HorizontalAlignment.Center
        label = self._text(title, 10, UI_COLOR_BUTTON)
        label.TextWrapping = TextWrapping.NoWrap
        chip.Child = label
        stack.Children.Add(chip)
        if value is not None:
            number = self._text(value, 11)
            number.TextWrapping = TextWrapping.NoWrap
            number.HorizontalAlignment = HorizontalAlignment.Center
            number.Margin = Thickness(0, 5, 0, 0)
            stack.Children.Add(number)
        node.Child = stack
        Canvas.SetLeft(node, x)
        Canvas.SetTop(node, y)
        canvas.Children.Add(node)

    def _info_text(self, value, color, gap):
        block = self._text(value, 11, color)
        block.TextWrapping = TextWrapping.Wrap
        block.Margin = Thickness(0, gap, 0, 0)
        return block

    def _picture(self, key, width):
        data = self.model["pictures"].get(key, {"kind": PIC_NONE})
        if data["kind"] == PIC_LAYERS:
            return self._layers_picture(data, width)
        if data["kind"] == PIC_LINE:
            return self._line_picture(data, width)
        if data["kind"] == PIC_SHAPE:
            try:
                source = self._image_source(key, data, width)
            except Exception:                               # картка без зображення краща, ніж вікно з помилкою
                source = None
            image = WpfImage()
            image.Source = source
            image.Stretch = Stretch.Uniform
            RenderOptions.SetBitmapScalingMode(image, BitmapScalingMode.HighQuality)
            return image
        text = self._text(UI_NO_PICTURE, 11, UI_COLOR_MUTED)
        text.HorizontalAlignment = HorizontalAlignment.Center
        return text

    def _image_source(self, key, data, width):              # одне зображення на тип і ширину
        name = (key, int(width))
        if name not in self._images:
            self._images[name] = (data, shape_bitmap(data, width, PICTURE_H))
        return self._images[name][1]

    def _layer_shapes(self, data, width):                   # однакові для всіх карток цього типу
        name = (id(data), int(width))
        if name not in self._pies:
            shapes = []
            for face in layer_faces(data["layers"], data["vertical"], width, PICTURE_H):
                outline = WpfGeometry.Parse(poly(face["outline"]))
                outline.Freeze()
                hatch = None
                if face["hatch"]:
                    hatch = WpfGeometry.Parse(u" ".join(u"M{:.2f},{:.2f} L{:.2f},{:.2f}".format(a[0], a[1], b[0], b[1])
                                                        for a, b in face["hatch"]))
                    hatch.Freeze()
                shapes.append((outline, hatch, FACE if face["tone"] is None else solid_color(face["tone"])))
            self._pies[name] = (data, shapes)               # data тримаємо, щоб id не повторився
        return self._pies[name][1]

    def _layers_picture(self, data, width):
        canvas = Canvas()
        for outline, hatch, fill in self._layer_shapes(data, width):
            for geometry, ink, thickness in ((outline, INK, INK_PX), (hatch, HATCH_INK, HATCH_PX)):
                if geometry is None:
                    continue
                path = WpfPath()
                path.Data = geometry
                path.Stroke = brush(ink)
                path.StrokeThickness = thickness
                path.StrokeLineJoin = PenLineJoin.Round
                if geometry is outline:
                    path.Fill = brush(fill)
                canvas.Children.Add(path)
        total = self._text(UI_THICKNESS.format(sum(layer["width"] for layer in data["layers"])), 10, u"#3A3A40")
        total.HorizontalAlignment = HorizontalAlignment.Right
        total.VerticalAlignment = VerticalAlignment.Bottom
        total.Margin = Thickness(0, 0, 8, 6)
        grid = WpfGrid()
        grid.Children.Add(canvas)
        grid.Children.Add(total)
        return grid

    def _line_picture(self, data, width):
        line = WpfPath()
        line.Data = WpfGeometry.Parse(u"M{:.1f},{:.1f} H{:.1f}".format(width * 0.15, PICTURE_H / 2.0, width * 0.85))
        line.Stroke = SolidColorBrush(WpfColor.FromRgb(*data["color"]))
        line.StrokeThickness = 1.0                          # тонкі лінії: вага стилю не показується
        if data["dashes"]:
            pattern = DoubleCollection()
            for mm in data["dashes"]:
                pattern.Add(max(1.0, mm * PX_PER_MM / line.StrokeThickness))
            line.StrokeDashArray = pattern
        return line

    # ── Картки: табличка елементів ──────────────────────────────

    def _elements_table(self, parts, shared):               # стиль - як в інформаційній картці ТЕП
        items = parts["finding"]["items"]
        columns = min(len(items), CARD_COLUMNS)
        frame = Border()
        frame.Margin = Thickness(0, 10, 0, 0)
        frame.CornerRadius = CornerRadius(TABLE_RADIUS)
        frame.BorderBrush = brush(UI_COLOR_GRID)
        frame.BorderThickness = Thickness(1)
        table = WpfGrid()
        for _ in range(columns):
            table.ColumnDefinitions.Add(ColumnDefinition())     # однакова ширина
        for index, info in enumerate(items):
            first, column = index // columns * (2 if shared else 4), index % columns
            if column == 0:                                 # накладання: назва, поверх, Id, плашка; інакше Id, плашка
                for _ in range(2 if shared else 4):
                    line = RowDefinition()
                    line.Height = GridLength.Auto           # рядок - по найвищій назві
                    table.RowDefinitions.Add(line)
            corners = CornerRadius(0)
            if shared and first == 0:                       # сіра клітинка - у куті заокругленої рамки
                inner = TABLE_RADIUS - 1.0
                corners = CornerRadius(inner if column == 0 else 0, inner if column == columns - 1 else 0, 0, 0)
            self._element_column(parts, info, shared, corners, table, first, column)
        frame.Child = table
        return frame

    def _table_box(self, content, head, corners=None):      # клітинка з лінією знизу; head - сіра заливка
        box = Border()
        if head:
            box.Background = brush(UI_COLOR_HEAD)
        box.BorderBrush = brush(UI_COLOR_GRID)
        box.BorderThickness = Thickness(0, 0, 0, 1)
        box.Padding = Thickness(8, 5, 8, 5)
        if corners is not None:
            box.CornerRadius = corners
        content.HorizontalAlignment = HorizontalAlignment.Center
        content.VerticalAlignment = VerticalAlignment.Center
        box.Child = content
        return box

    def _element_column(self, parts, info, shared, corners, table, first, column):
        value = info["value"]

        def place(element, row):
            WpfGrid.SetRow(element, first + row)
            WpfGrid.SetColumn(element, column)
            table.Children.Add(element)

        cell = Border()                                     # підкладка колонки: риска зліва і зона для плашки
        cell.Background = brush(u"#00000000")
        cell.BorderBrush = brush(UI_COLOR_GRID)
        cell.BorderThickness = Thickness(1 if column else 0, 1 if first else 0, 0, 0)
        WpfGrid.SetRowSpan(cell, 2 if shared else 4)
        place(cell, 0)
        row = 0
        if not shared:                                      # накладання: назва й поверх - окремі рядки, по центру
            name = self._text(info["name"], 11, UI_COLOR_TEXT, True)
            name.TextWrapping = TextWrapping.Wrap
            name.TextAlignment = TextAlignment.Center
            place(self._table_box(name, False), 0)
            level = self._text(info["level"], 11, UI_COLOR_MUTED)
            level.TextWrapping = TextWrapping.Wrap
            level.TextAlignment = TextAlignment.Center
            place(self._table_box(level, False), 1)
            row = 2
        head = StackPanel()
        head.Orientation = Orientation.Horizontal
        head.Height = 16
        if info["in_group"]:                                # іконка групи - перед Id
            head.Children.Add(self._group_icon(info["group"]))
        head.Children.Add(self._text(value, 12))
        place(self._table_box(head, True, corners), row)

        slot = WpfGrid()                                    # місце для плашки
        slot.Height = PLAQUE_H
        slot.Margin = Thickness(6)
        slot.Background = brush(u"#00000000")
        drop = WpfRectangle()                               # куди можна покласти плашку: видно під час перетягування
        drop.RadiusX = drop.RadiusY = 4.0
        drop.Fill = self.FindResource("TableBackgroundBrush")   # заливка й сірий контур - як у полі пошуку
        drop.Stroke = self.FindResource("TableBorderBrush")
        drop.StrokeThickness = 1.0
        pattern = DoubleCollection()
        pattern.Add(4.0)
        pattern.Add(3.0)
        drop.StrokeDashArray = pattern
        drop.Opacity = 0.0
        drop.IsHitTestVisible = False
        slot.Children.Add(drop)
        plaque = Border()
        plaque.CornerRadius = CornerRadius(4)
        plaque.Background = brush(UI_COLOR_PLAQUE)
        plaque.BorderBrush = brush(UI_COLOR_DANGER)
        plaque.BorderThickness = Thickness(1)
        plaque.Cursor = Cursors.SizeAll
        shift = TranslateTransform(0.0, 0.0)
        plaque.RenderTransform = shift
        label = self._text(UI_PLAQUE, 11 if len(parts["finding"]["items"]) < 3 else 9, UI_COLOR_DANGER_TEXT)
        label.HorizontalAlignment = HorizontalAlignment.Center
        plaque.Child = label
        slot.Children.Add(plaque)
        place(slot, row + 1)
        parts["cells"][value] = {"cell": cell, "slot": slot, "plaque": plaque, "shift": shift, "drop": drop}
        self._bind_plaque(parts, value)

    def _group_icon(self, name):
        icon = WpfGrid()
        icon.Width = icon.Height = 16
        icon.Margin = Thickness(0, 0, 6, 0)
        icon.Background = brush(u"#00000000")
        self._bind_tip(icon, UI_IN_GROUP.format(name))
        for data, dashed in GROUP_ICON:
            path = WpfPath()
            path.Data = WpfGeometry.Parse(data)
            path.Stroke = brush(u"#A8A8B0")
            path.StrokeThickness = ICON_STROKE
            if dashed:
                pattern = DoubleCollection()
                pattern.Add(1.5)
                pattern.Add(1.5)
                path.StrokeDashArray = pattern
            icon.Children.Add(path)
        return icon

    # ── Картки: вибір (виріз → кружечок → галочка) ──────────────

    def _toggle_card(self, parts):
        if self._busy:
            return
        if parts["key"] in self._selected:
            self._selected.discard(parts["key"])
        else:
            self._selected.add(parts["key"])
        self._style_card(parts)
        self._update_state()

    def _shape_card(self, parts):
        card, frame = parts["card"], parts["frame"]
        w, h = card.ActualWidth, card.ActualHeight
        if w <= 0 or h <= 0:
            return
        m = DOT_INSET + DOT_D / 2.0
        cx, cy = w - m, m                                   # центр кружечка в координатах картки
        R = DOT_D / 2.0 + NOTCH_GAP
        outline = notched_geometry(0.5, 0.5, w - 1.0, h - 1.0, CARD_RADIUS,
                                   cx, cy, R, NOTCH_SHOULDER, parts["t"])
        parts["shape"].Data = parts["rim"].Data = outline
        parts["info"].Y = 22.0 * parts["t"]                 # (i) і залежності опускаються під галочку
        fw, fh = frame.ActualWidth, frame.ActualHeight
        if fw > 0 and fh > 0:                               # зображення обрізаємо тим самим вирізом
            frame.Clip = notched_geometry(0.0, 0.0, fw, fh, 4.0, cx - CARD_PAD, cy - CARD_PAD,
                                          R + CARD_PAD, NOTCH_SHOULDER, parts["t"])

    def _morph_card(self, parts, target, ease_in):
        if parts["anim"] is not None:
            CompositionTarget.Rendering -= parts["anim"]
        start, t0 = parts["t"], time.time()
        length = max(1.0, motion_ms(NOTCH_MS))

        def frame(sender, args):
            k = min(1.0, (time.time() - t0) * 1000.0 / length)
            curve = k ** 3 if ease_in else 1.0 - (1.0 - k) ** 3
            parts["t"] = start + (target - start) * curve
            self._shape_card(parts)
            if k >= 1.0:
                CompositionTarget.Rendering -= frame
                parts["anim"] = None

        parts["anim"] = frame
        CompositionTarget.Rendering += frame

    def _animate_stroke(self, shape, color):
        live = SolidColorBrush(shape.Stroke.Color)
        shape.Stroke = live
        live.BeginAnimation(SolidColorBrush.ColorProperty, ColorAnimation(
            ColorConverter.ConvertFromString(color), Duration(TimeSpan.FromMilliseconds(motion_ms(NOTCH_MS)))))

    def _style_card(self, parts, animate=True):
        on = parts["key"] in self._selected
        line = UI_COLOR_ACCENT if on else UI_COLOR_BORDER
        scale, check = parts["mark"].RenderTransform, parts["check"]
        size = 1.0 if on else 0.0
        ink = 0.0 if on else parts["dash"]                  # 0 - галочка намальована повністю
        if not animate:
            parts["shape"].Stroke = brush(line)
            scale.ScaleX = scale.ScaleY = size
            check.StrokeDashOffset = ink
            parts["t"] = size
            self._shape_card(parts)
            return
        parts["seq"] += 1
        seq, back = parts["seq"], not on

        def shape():
            self._animate_stroke(parts["shape"], line)
            self._morph_card(parts, size, back)
            tween(scale, ScaleTransform.ScaleXProperty, size, NOTCH_MS, back)
            tween(scale, ScaleTransform.ScaleYProperty, size, NOTCH_MS, back)

        def draw():
            tween(check, WpfPath.StrokeDashOffsetProperty, ink, CHECK_MS, back)

        def after(ms, action):                              # якщо тим часом клікнули ще раз - не виконувати
            self._later(motion_ms(ms), lambda: action() if parts["seq"] == seq else None)

        if on:                                              # виріз і кружечок → потім галочка
            shape()
            after(NOTCH_MS, draw)
        else:                                               # навпаки
            draw()
            after(CHECK_MS, shape)

    def _later(self, ms, action):
        timer = DispatcherTimer()
        timer.Interval = TimeSpan.FromMilliseconds(ms)

        def tick(s, e):
            timer.Stop()
            self._timers.discard(timer)
            action()

        timer.Tick += tick
        self._timers.add(timer)                             # посилання, щоб таймер не зібрав збирач сміття
        timer.Start()

    # ── Плашка «Буде видалено»: перетягування і клік ────────────

    def _keep_of(self, parts):
        return self._keep.get(parts["key"], default_keep(parts["finding"]))

    def _marked_of(self, parts):
        return marked_values(parts["finding"], self._keep_of(parts))

    def _style_plaques(self, parts):
        marked = self._marked_of(parts)
        for value, item in parts["cells"].items():
            item["plaque"].Visibility = Visibility.Visible if value in marked else Visibility.Collapsed

    def _bind_plaque(self, parts, value):
        item = parts["cells"][value]
        plaque, slot = item["plaque"], item["slot"]
        drag = {"start": None, "moved": False}

        def down(sender, args):
            args.Handled = True
            if self._busy:
                return
            drag["start"], drag["moved"] = args.GetPosition(parts["card"]), False
            WpfPanel.SetZIndex(item["slot"], 1)             # плашка їде поверх сусідніх колонок
            plaque.CaptureMouse()

        def move(sender, args):
            if drag["start"] is None:
                return
            point = args.GetPosition(parts["card"])
            dx, dy = point.X - drag["start"].X, point.Y - drag["start"].Y
            if drag["moved"] or abs(dx) + abs(dy) > DRAG_START_PX:
                if not drag["moved"]:
                    self._show_drop(parts, True)            # показати, куди можна перенести
                drag["moved"] = True
                set_shift(item["shift"], dx, dy)

        def up(sender, args):
            args.Handled = True                             # інакше клік обере ще й картку
            if drag["start"] is None:
                return
            drag["start"] = None
            plaque.ReleaseMouseCapture()
            if drag["moved"]:
                self._show_drop(parts, False)
            target = self._keep_of(parts)                   # клік - плашка переїжджає на елемент, що лишався
            if drag["moved"]:
                target = self._cell_under(parts, args)
            if target != self._keep_of(parts) or not self._move_plaque(parts, value, target):
                self._plaque_home(item)

        def lost(sender, args):                             # миша «втрачена» (Alt+Tab) - повертаємо на місце
            if drag["start"] is not None:
                drag["start"] = None
                self._show_drop(parts, False)
                self._plaque_home(item)

        def slot_up(sender, args):                          # клік по порожньому місцю - плашка приїжджає сюди
            args.Handled = True
            marked = self._marked_of(parts)
            if marked and value == self._keep_of(parts) and not self._busy:
                order = [c["value"] for c in parts["finding"]["items"]]
                source = min(marked, key=lambda v: abs(order.index(v) - order.index(value)))
                self._move_plaque(parts, source, value)

        plaque.MouseLeftButtonDown += down
        plaque.MouseMove += move
        plaque.MouseLeftButtonUp += up
        plaque.LostMouseCapture += lost
        slot.MouseLeftButtonUp += slot_up

    def _show_drop(self, parts, on):
        for value, item in parts["cells"].items():
            free = on and value == self._keep_of(parts) and can_delete(parts["finding"], value)
            tween(item["drop"], UIElement.OpacityProperty, 1.0 if free else 0.0, DROP_MS)

    def _cell_under(self, parts, args):
        for value, item in parts["cells"].items():
            point, cell = args.GetPosition(item["cell"]), item["cell"]
            if 0 <= point.X <= cell.ActualWidth and 0 <= point.Y <= cell.ActualHeight:
                return value
        return None

    def _plaque_home(self, item):
        def done(sender, args):
            WpfPanel.SetZIndex(item["slot"], 0)

        tween(item["shift"], TranslateTransform.XProperty, 0.0, PLAQUE_MS)
        tween(item["shift"], TranslateTransform.YProperty, 0.0, PLAQUE_MS, done=done)

    def _move_plaque(self, parts, source, target):
        """source тепер лишається, target - буде видалено. False - target видалити не можна."""
        finding = parts["finding"]
        if not can_delete(finding, target):
            row = finding.get("rows", {}).get(target)
            self.InfoText.Text = UI_CANT_DELETE.format(target, row["reason"] if row is not None else NOT_FOUND)
            return False
        self._keep[parts["key"]] = source
        self._fly_plaque(parts, source, target)
        self._update_state()
        return True

    def _fly_plaque(self, parts, source, target):           # плашка їде з source на target; _keep_of уже новий
        old, new = parts["cells"][source], parts["cells"][target]
        if not self._on_screen(parts):
            self._style_plaques(parts)
            return
        origin = old["slot"].TranslatePoint(Point(old["shift"].X, old["shift"].Y), new["slot"])
        set_shift(old["shift"], 0.0, 0.0)
        WpfPanel.SetZIndex(old["slot"], 0)
        self._style_plaques(parts)
        set_shift(new["shift"], origin.X, origin.Y)         # починаємо там, де плашка була
        WpfPanel.SetZIndex(new["slot"], 1)
        self._plaque_home(new)

    # ── Стан вікна: підсумок і кнопки ───────────────────────────

    def _to_delete(self):                                   # лише обрані картки, які зараз видно
        values = set()
        for parts in self._cards:
            if parts["visible"] and parts["key"] in self._selected:
                values.update(self._marked_of(parts))
        return values

    def _update_state(self):
        self._sync_picks()
        shown = any(self._is_visible(finding) for finding in self.model["findings"])
        query = (self.SearchBox.Text or u"").strip()
        text = UI_EMPTY if not self.model["findings"] else UI_EMPTY_SEARCH.format(query) if query else u""
        self.EmptyText.Text = text                          # усе вимкнено у фільтрі - лише кнопка
        self.EmptyText.Visibility = Visibility.Visible if text else Visibility.Collapsed
        self.EmptyState.Visibility = Visibility.Collapsed if shown else Visibility.Visible
        self._update_buttons()

    def _update_buttons(self):
        count = len(self._to_delete())
        self.DeleteButton.IsEnabled = count > 0 and not self._busy
        self._light_switch(count > 0 and not self._busy)
        if self._confirming and not self._busy:             # поки плашка відкрита, вибір міг змінитися
            if count:
                self.InfoText.Text = self._confirm_text(self._to_delete())
            else:
                self._open_confirm(False)
        self.RefreshButton.IsEnabled = not self._busy

    # ── Revit: показ, видалення, оновлення (через ExternalEvent) ──

    def _run_in_revit(self, job):
        self._busy = True
        self._update_buttons()
        self.InfoText.Text = UI_INFO_BUSY

        def wrapped(uiapp):
            try:
                job(uiapp)
            except Exception as ex:
                self.InfoText.Text = UI_INFO_ERROR.format(ex)
            finally:
                self._busy = False
                self._update_buttons()

        self._revit_job.job = wrapped
        self._revit_event.Raise()

    def _ids_of(self, values):
        ids = {}                                            # беремо готові ElementId з карток - без конструктора
        for finding in self.model["findings"]:
            for card in finding["items"]:
                ids[card["value"]] = card["id"]
        return [ids[value] for value in values if value in ids]

    def _show(self, values):
        values = sorted(values)

        def job(uiapp):
            view, note = show_elements(uiapp.ActiveUIDocument, self._ids_of(values))
            text = UI_INFO_SHOWN.format(view.Name, len(values))
            self.InfoText.Text = text + (u" / " + note if note else u"")

        self._run_in_revit(job)

    def _show_finding(self, sender, args):
        self._show([c["value"] for c in sender.Tag["items"]])

    def RefreshButton_Click(self, sender, args):
        def job(uiapp):
            self._load_model(analyze_for_window(uiapp.ActiveUIDocument.Document))
            self.InfoText.Text = UI_INFO_READY

        self._run_in_revit(job)

    # ── Світло на краю смітника: біжить по колу, поки є що видаляти ──

    def _light_switch(self, on):
        light = self._light
        if on == light["on"]:
            return
        light["on"] = on
        tween(self.DeleteLight, UIElement.OpacityProperty, 1.0 if on else 0.0, TRASH_MS)
        if on:
            light["press"] = 1.0                            # перша обрана картка - спалах
            self._light_wake()

    def DeleteButton_Press(self, sender, args):
        self._light["press"] = 1.0
        self._light_wake()

    def _mouse_light(self, sender, args):
        scroll = self.FindingsScroll
        point = args.GetPosition(scroll)
        inside = 0 <= point.X <= scroll.ViewportWidth and 0 <= point.Y <= scroll.ViewportHeight
        self._spot_aim(point if inside and not any(menu["open"] for menu in self._menus) else None)

    def _mouse_gone(self, sender, args):
        self._spot_aim(None)

    def _light_wake(self):
        light = self._light
        if light["on"] and light["frame"] is None:
            light["t"] = time.time()
            light["frame"] = self._light_frame
            CompositionTarget.Rendering += light["frame"]

    def _light_frame(self, sender, args):
        light, now = self._light, time.time()
        step = min(0.05, now - light["t"])
        light["t"] = now
        light["press"] *= math.exp(-step * 5.0)
        if motion_ms(1):                                    # місце - частка кола, тож з розширенням плашки біг не збивається
            light["spot"] = (light["spot"] - step / LIGHT_TURN_S) % 1.0
        self._light_draw(self.DeleteBox.ActualWidth / 2.0, self.DeleteBox.ActualHeight / 2.0)
        if not light["on"]:
            CompositionTarget.Rendering -= light["frame"]
            light["frame"] = None

    def _light_draw(self, half_x, half_y):
        if half_x <= 0 or half_y <= 0:
            return
        light, r = self._light, min(10.0, half_x, half_y)
        around = 4.0 * (half_x + half_y - 2.0 * r) + 2.0 * math.pi * r
        reach = max(12.0, (sum(LIGHT_SIZE) / 360.0 + light["press"] * 0.06) * around)
        for ray, shift, share in ((self._light_key, 0.0, 1.0), (self._light_back, 0.5, LIGHT_BACK)):
            x, y = rim_point(light["spot"] + shift, half_x, half_y, r)
            ray.Center = ray.GradientOrigin = Point(half_x + x, half_y - y)
            ray.RadiusX = ray.RadiusY = reach
            ray.Opacity = min(1.0, share + light["press"] * 0.5)

    # ── Край карток світиться біля курсора ──────────────────────

    def _spot_aim(self, point):                             # None - курсор вийшов, сяйво згасає
        spot = self._spot
        if point is None:
            if spot["target"] == 0.0:
                return
            spot["target"] = 0.0
        else:
            spot["to"] = (point.X, point.Y)
            if spot["power"] < 0.02:                        # з'являється одразу під курсором
                spot["x"], spot["y"] = spot["to"]
            spot["target"] = 1.0
        self._spot_wake()

    def _spot_wake(self):
        spot = self._spot
        if spot["frame"] is None and (spot["target"] > 0.0 or spot["power"] > 0.0):
            spot["t"] = time.time()
            spot["frame"] = self._spot_frame
            CompositionTarget.Rendering += spot["frame"]

    def _spot_frame(self, sender, args):
        spot, now = self._spot, time.time()
        step = min(0.05, now - spot["t"]) if motion_ms(1) else 10.0
        spot["t"] = now
        follow = 1.0 - math.exp(-step / max(0.01, SPOT_FOLLOW * 0.32))
        spot["x"] += (spot["to"][0] - spot["x"]) * follow
        spot["y"] += (spot["to"][1] - spot["y"]) * follow
        span = 0.1 if spot["target"] > spot["power"] else SPOT_FADE * 0.35
        spot["power"] += (spot["target"] - spot["power"]) * (1.0 - math.exp(-step / span))
        settled = (abs(spot["to"][0] - spot["x"]) < 0.3 and abs(spot["to"][1] - spot["y"]) < 0.3
                   and abs(spot["target"] - spot["power"]) < 0.004)
        if settled:
            spot["power"] = spot["target"]
            CompositionTarget.Rendering -= spot["frame"]
            spot["frame"] = None
        self._spot_draw()

    def _spot_draw(self):
        spot = self._spot
        if spot["places"] is None:                          # місця карток у списку міряємо раз, а не щокадру
            spot["places"] = []
            for parts in self._cards:
                if parts["visible"]:
                    corner = parts["card"].TranslatePoint(Point(0, 0), self.FindingsList)
                    spot["places"].append((parts, corner.X, corner.Y, parts["card"].ActualWidth, parts["card"].ActualHeight))
        x, y = spot["x"] + self.FindingsScroll.HorizontalOffset, spot["y"] + self.FindingsScroll.VerticalOffset
        lit = []
        if spot["power"] > 0.0:
            for parts, left, top, width, height in spot["places"]:
                dx = max(left - x, 0.0, x - left - width)
                dy = max(top - y, 0.0, y - top - height)
                if dx * dx + dy * dy < SPOT_RADIUS * SPOT_RADIUS:
                    lit.append(parts)
                    place = Point(x - left, y - top)
                    parts["ray"].Center = parts["ray"].GradientOrigin = place
                    parts["ray"].Opacity = spot["power"]
        for parts in spot["lit"]:
            if parts not in lit:
                parts["ray"].Opacity = 0.0
        spot["lit"] = lit

    def _spot_moved(self):                                  # список прокрутили чи перебудували
        self._spot["places"] = None
        self._spot_wake()

    # ── Смітник: кришка → «так / ні» → попап видалення → «окей» ──

    def _move_lid(self, on):
        angle, x, y = TRASH_LID if on else (0.0, 0.0, 0.0)
        turn, shift = self.TrashLid.RenderTransform.Children[0], self.TrashLid.RenderTransform.Children[1]
        tween(turn, RotateTransform.AngleProperty, angle, TRASH_MS)
        tween(shift, TranslateTransform.XProperty, x, TRASH_MS)
        tween(shift, TranslateTransform.YProperty, y, TRASH_MS)

    def DeleteButton_Enter(self, sender, args):
        self._move_lid(True)

    def DeleteButton_Leave(self, sender, args):
        if not self._confirming:
            self._move_lid(False)

    def _open_confirm(self, on):
        self._confirming = on
        self._move_lid(on)
        tween(self.DeleteBox, FrameworkElement.WidthProperty, TRASH_OPEN_W if on else TRASH_W, TRASH_MS)
        tween(self.DeletePanel, UIElement.OpacityProperty, 1.0 if on else 0.0, TRASH_MS)
        self.DeletePanel.IsHitTestVisible = on
        self.InfoText.Text = self._confirm_text(self._to_delete()) if on else UI_INFO_READY

    def DeleteButton_Click(self, sender, args):
        self._open_confirm(not self._confirming)

    def DeleteNo_Click(self, sender, args):
        self._open_confirm(False)

    def DeleteYes_Click(self, sender, args):
        values = sorted(self._to_delete())
        if self._busy or not values:
            return
        text = self._confirm_text(values, False)
        self._open_confirm(False)
        self._erase(values, text)

    def _show_ok(self):                                     # смітник на мить стає галочкою
        tween(self.TrashIcon, UIElement.OpacityProperty, 0.0, TRASH_MS)
        tween(self.TrashDone, UIElement.OpacityProperty, 1.0, TRASH_MS)

        def back():
            tween(self.TrashIcon, UIElement.OpacityProperty, 1.0, TRASH_MS)
            tween(self.TrashDone, UIElement.OpacityProperty, 0.0, TRASH_MS)

        self._later(TRASH_DONE_MS, back)

    def _confirm_text(self, values, ask=True):              # що ще зачепить видалення
        values = set(values)
        hosted, grouped = set(), set()
        for finding in self.model["findings"]:
            for card in finding["items"]:
                if card["value"] in values:
                    hosted |= finding["rows"][card["value"]]["hosted"]
                    if card["in_group"]:
                        grouped.add(card["value"])
        hosted -= values
        lines = [UI_CONFIRM_TITLE.format(len(values))] if ask else []
        if hosted:
            lines.append(UI_CONFIRM_HOSTED.format(len(hosted)))
        if grouped:
            lines.append(UI_CONFIRM_GROUP.format(len(grouped)))
        return u" ".join(lines)

    # ── Попап видалення: рамка-прогрес іде між кроками, самі кроки виконує Revit ──

    def _erase(self, values, note):
        findings = self.model["findings"]
        self._busy = True
        self._update_buttons()
        self.InfoText.Text = UI_INFO_BUSY
        self._erase_open(u" ".join([UI_ERASE_TEXT.format(self.model["title"], len(values)), note]).strip())
        state = {}

        def delete(uiapp):
            result, error = delete_selected(uiapp.ActiveUIDocument.Document, findings, values)
            if error is None and not result["deleted"]:
                error = UI_ERASE_NONE.format(len(result["failed"]), len(result["skipped"]))
            if error is not None:
                self._erase_close(lambda: self._erase_failed(error))
                return
            state["result"] = result
            self.EraseStage.Text = UI_ERASE_STAGES[1]
            self._erase_step(1, lambda: self._erase_job(check))

        def check(uiapp):
            state["model"] = analyze_for_window(uiapp.ActiveUIDocument.Document, self.model["pictures"])
            self._erase_step(2, lambda: self._erase_done(state["result"], finish))

        def finish():
            result = state["result"]
            self._busy = False
            self._load_model(state["model"])
            self.InfoText.Text = UI_INFO_DELETED.format(len(result["deleted"]), result["extra"],
                                                        len(result["failed"]), len(result["skipped"]))
            self._show_ok()

        self._later(motion_ms(TRASH_MS), lambda: self._erase_step(0, lambda: self._erase_job(delete)))

    def _erase_job(self, job):
        def wrapped(uiapp):
            try:
                job(uiapp)
            except Exception as ex:
                message = u"{}".format(ex)
                self._erase_close(lambda: self._erase_failed(message))

        self._revit_job.job = wrapped
        self._revit_event.Raise()

    def _erase_failed(self, error):
        self._busy = False
        self._update_buttons()
        self.InfoText.Text = UI_INFO_ERROR.format(error)

    def _erase_open(self, text):
        root, overlay, frame = self.RootBorder, self.EraseOverlay, self.EraseFrame
        snapshot = RenderTargetBitmap(max(1, int(root.ActualWidth)), max(1, int(root.ActualHeight)), 96.0, 96.0,
                                      PixelFormats.Pbgra32)     # знімок вікна під попапом - його й розмиваємо
        snapshot.Render(root)
        self.EraseBackdrop.Source = snapshot
        overlay.Clip = RectangleGeometry(Rect(0, 0, root.ActualWidth, root.ActualHeight), 14.0, 14.0)
        self.EraseText.Text = text
        self.EraseStage.Text = UI_ERASE_STAGES[0]
        self.ErasePercent.Text = u"0 %"
        for element, opacity in ((self.EraseProgressRow, 1.0), (self.EraseDoneRow, 0.0)):
            element.BeginAnimation(UIElement.OpacityProperty, None)
            element.Opacity = opacity
        frame.Fill.BeginAnimation(SolidColorBrush.ColorProperty, None)
        width, height, radius, stroke = 358.0, 34.0, frame.RadiusX, frame.StrokeThickness
        self._erase_len = (2 * (width + height - 4 * radius) + 2 * math.pi * radius) / stroke + 1.0   # периметр у товщинах
        self._hide_stroke(frame, self._erase_len)
        overlay.Visibility = Visibility.Visible
        tween(self.EraseBackdrop.Effect, BlurEffect.RadiusProperty, ERASE_BLUR_PX, TRASH_MS)
        tween(self.EraseDim, UIElement.OpacityProperty, ERASE_DIM, TRASH_MS)
        tween(self.EraseDialog, UIElement.OpacityProperty, 1.0, TRASH_MS)
        for prop in (ScaleTransform.ScaleXProperty, ScaleTransform.ScaleYProperty):
            tween(self.EraseDialog.RenderTransform, prop, 1.0, TRASH_MS)
        spin = DoubleAnimation(0.0, 360.0, Duration(TimeSpan.FromMilliseconds(2000)))
        spin.RepeatBehavior = RepeatBehavior.Forever
        self.EraseSpinner.RenderTransform.BeginAnimation(RotateTransform.AngleProperty, spin)
        self._erase_timer = DispatcherTimer()               # відсоток іде за рамкою
        self._erase_timer.Interval = TimeSpan.FromMilliseconds(30)
        self._erase_timer.Tick += self._erase_percent
        self._erase_timer.Start()

    def _hide_stroke(self, shape, length):                  # контур є, але ще не намальований
        dashes = DoubleCollection()
        dashes.Add(length)
        dashes.Add(length)
        shape.StrokeDashArray = dashes
        shape.BeginAnimation(Shape.StrokeDashOffsetProperty, None)
        shape.StrokeDashOffset = length

    def _erase_percent(self, sender, args):
        value = 1.0 - self.EraseFrame.StrokeDashOffset / self._erase_len
        self.ErasePercent.Text = u"{} %".format(int(round(max(0.0, min(1.0, value)) * 100)))

    def _erase_step(self, step, then):
        tween(self.EraseFrame, Shape.StrokeDashOffsetProperty, self._erase_len * (1.0 - ERASE_TO[step]), ERASE_MS[step],
              ease_in=True, done=lambda sender, args: then())

    def _erase_done(self, result, then):
        self._erase_timer.Stop()
        self.EraseDoneText.Text = UI_ERASE_DONE.format(len(result["deleted"]))
        self.EraseFrame.Fill.BeginAnimation(SolidColorBrush.ColorProperty, ColorAnimation(
            ColorConverter.ConvertFromString(UI_COLOR_ACCENT), Duration(TimeSpan.FromMilliseconds(motion_ms(300)))))
        tween(self.EraseProgressRow, UIElement.OpacityProperty, 0.0, 200)
        tween(self.EraseDoneRow, UIElement.OpacityProperty, 1.0, 250, delay=200)
        for index, (tick, length) in enumerate(((self.EraseTick1, 17.0), (self.EraseTick2, 14.0))):
            self._hide_stroke(tick, length / tick.StrokeThickness + 1.0)
            tween(tick, Shape.StrokeDashOffsetProperty, 0.0, 300, delay=300 + 120 * index)
        self._later(motion_ms(700) + ERASE_HOLD_MS, lambda: self._erase_close(then))

    def _erase_close(self, then):
        self._erase_timer.Stop()

        def hidden(sender, args):
            self.EraseOverlay.Visibility = Visibility.Collapsed
            self.EraseBackdrop.Source = None
            self.EraseSpinner.RenderTransform.BeginAnimation(RotateTransform.AngleProperty, None)
            then()

        tween(self.EraseBackdrop.Effect, BlurEffect.RadiusProperty, 0.0, TRASH_MS)
        tween(self.EraseDim, UIElement.OpacityProperty, 0.0, TRASH_MS)
        for prop in (ScaleTransform.ScaleXProperty, ScaleTransform.ScaleYProperty):
            tween(self.EraseDialog.RenderTransform, prop, 0.96, TRASH_MS)
        tween(self.EraseDialog, UIElement.OpacityProperty, 0.0, TRASH_MS, done=hidden)


# ════════════════════════════════════════════════════════════
# 08. ЗАПУСК (головний блок)
# ════════════════════════════════════════════════════════════


def main():
    global output
    note = u"" if is_english_revit(doc) else NOT_ENGLISH.format(doc.Application.Language.ToString())
    groups = collect_groups(doc)
    if not groups:
        TaskDialog.Show(TITLE, u"\n\n".join(p for p in (NONE_TEXT, note) if p))
        return
    plans = [build_plan(doc, groups, mode) for mode in (KEEP_OLDEST, KEEP_NEWEST)]
    plan = ask_plan(plans, len(groups), note)
    if plan is None:
        return
    result = delete_duplicates(doc, plan)
    output = script.get_output()
    print_report(doc, plan, result)


def open_window():
    if USE_GPU:
        from System.Windows.Interop import RenderMode
        old_render_mode = RenderOptions.ProcessRenderMode
        RenderOptions.ProcessRenderMode = RenderMode.Default   # Revit вимикає відеокарту для WPF - вмикаємо для вікна
    window = DuplicateWindow(os.path.join(os.path.dirname(__file__), XAML_FILE))
    if USE_GPU:
        def restore_render_mode(sender, args):
            RenderOptions.ProcessRenderMode = old_render_mode   # вікно закрили - повертаємо, як було в Revit
        window.Closed += restore_render_mode
    window.Show()


if __name__ == "__main__":
    if DEBUG_REPORT:
        output = script.get_output()
        model = run_analysis(doc)
        print_check_report(model, REPORT_OPTIONS)
        if DEBUG_SHOW_IDS:
            shown, note = show_elements(__revit__.ActiveUIDocument, [ElementId(v) for v in DEBUG_SHOW_IDS])
            output.print_md(u"**Блок 8.** Показано у виді «{}»{}".format(shown.Name, u" / " + note if note else u""))
        if DEBUG_DELETE_IDS:
            deleted, error = delete_selected(doc, model["findings"], DEBUG_DELETE_IDS)
            if error is not None:
                output.print_md(colored(u"✗ Блок 8. {}".format(error), COLOR_ERR))
            else:
                output.print_md(u"**Блок 8.** Видалено: {} / залежних: {} / не вдалося: {} / пропущено: {}".format(
                    len(deleted["deleted"]), deleted["extra"], len(deleted["failed"]), len(deleted["skipped"])))
                for value, reason in deleted["skipped"]:
                    output.print_md(u"- {}: {}".format(value, reason))
    elif LEGACY_DIALOG:
        main()
    else:
        open_window()