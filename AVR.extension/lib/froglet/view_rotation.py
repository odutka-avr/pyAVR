# -*- coding: utf-8 -*-
"""Turn a plan view so that the direction most of the footprints' sides run in
is vertical (90 degrees) on screen.

Revit has no "rotate view" call: a plan view is turned by its Orientation
(Project North / True North) together with the project's Angle to True North
("Rotate True North"). So: the direction the most side length goes in is found,
the view's Orientation is set to True North, and the project's Angle to True
North is set so that this direction comes out vertical. The coordinates of the
project base point do not change, only the angle.
"""

import math
import traceback

import apartment_group_placement as agp

from Autodesk.Revit.DB import BuiltInParameter, ProjectPosition, XYZ

_ALREADY_DEG = 0.05             # a view this close to the wanted angle is left alone


def _log(message):
    agp._log(u"[VIEW ROTATION] " + message)


def _normalize(angle):
    """Angle in (-pi, pi]."""
    while angle > math.pi:
        angle -= 2.0 * math.pi
    while angle <= -math.pi:
        angle += 2.0 * math.pi
    return angle


def dominant_direction_rad(polygons):
    """Direction (radians, in [0, pi), counter-clockwise from +X of the project)
    most side length of `polygons` ([[(x, y), ...], ...] feet) runs in, or None.
    Opposite directions count as the same one. Decided by the backend
    (core/orientation.py)."""
    import backend_api

    return (backend_api.dominant_direction_rad(polygons))


def _displayed_angle(location):
    """Angle (radians, counter-clockwise on screen) the project's +X axis has in
    a True North view. A True North view turns the project the OPPOSITE way to
    the project-to-shared-coordinates transform (it brings True North up, so it
    undoes that rotation) - measured on a real project: an Angle that the
    transform reports as -78 degrees turned the view by +78 degrees. Hence the
    minus."""
    transform = location.GetTotalTransform()
    return -math.atan2(transform.BasisX.Y, transform.BasisX.X)


def _set_angle(location, angle):
    """Set the project's Angle to True North, keeping the coordinates of the
    project origin as they are."""
    current = location.GetProjectPosition(XYZ.Zero)
    location.SetProjectPosition(
        XYZ.Zero, ProjectPosition(current.EastWest, current.NorthSouth, current.Elevation, angle)
    )


def _set_true_north_orientation(document, view):
    """The view's Orientation -> True North. When the view's template controls
    that parameter (it is read-only on the view then), it is set on the
    template itself - so every view of that template shows True North - or, if
    that cannot be done, taken out of what the template controls."""
    from Autodesk.Revit.DB import ElementId, View

    def _set_on(element):
        parameter = element.get_Parameter(BuiltInParameter.PLAN_VIEW_NORTH)
        if parameter is None or parameter.IsReadOnly:
            return False
        if parameter.AsInteger() != 1:
            parameter.Set(1)        # True North
        return True

    if _set_on(view):
        return True

    template = None
    try:
        if view.ViewTemplateId != ElementId.InvalidElementId:
            template = document.GetElement(view.ViewTemplateId)
    except Exception:
        template = None

    if isinstance(template, View):
        try:
            if _set_on(template):
                _log(u"орієнтацію («Orientation») виду задано True North у шаблоні «{}».".format(template.Name))
                return True
        except Exception:
            pass
        try:
            # Stop the template from controlling Orientation, then set it on the view.
            parameter_id = ElementId(BuiltInParameter.PLAN_VIEW_NORTH)
            not_controlled = template.GetNonControlledParameterIds()
            if parameter_id not in list(not_controlled):
                not_controlled.Add(parameter_id)
                template.SetNonControlledParameterIds(not_controlled)
            if _set_on(view):
                _log(u"шаблон «{}» більше не керує орієнтацією виду; задано True North.".format(template.Name))
                return True
        except Exception:
            _log(u"орієнтацію шаблону не змінено: {}".format(traceback.format_exc()))

    _log(u"орієнтацію виду («Orientation») змінити не вдалося - поворот не буде видно.")
    return False


def view_screen_angle(document, view):
    """How much `view` is turned on the screen (radians, counter-clockwise): the project's Angle to True North in a True North
    view, nothing in a Project North one. The scheme of the window is turned the same way."""
    try:
        orientation = view.get_Parameter(BuiltInParameter.PLAN_VIEW_NORTH)
        if orientation is not None and orientation.AsInteger() == 1:
            return _displayed_angle(document.ActiveProjectLocation)
    except Exception:
        pass
    return 0.0


def already_vertical(document, view, direction):
    """True if `direction` (the main side direction) already shows vertically
    in `view`. (Opposite directions are the same direction.)"""
    try:
        orientation = view.get_Parameter(BuiltInParameter.PLAN_VIEW_NORTH)
        true_north_now = orientation is not None and orientation.AsInteger() == 1
        shown_now = direction + (_displayed_angle(document.ActiveProjectLocation) if true_north_now else 0.0)
        return abs(_normalize(2.0 * (shown_now - math.pi / 2.0))) / 2.0 < math.radians(_ALREADY_DEG)
    except Exception:
        return False


def apply_rotation(document, view, direction):
    """Turn `view` so that `direction` (radians, the main side direction of the
    footprints) shows vertically: the view's Orientation -> True North and the
    project's Angle to True North set to match. Must run inside an open
    Transaction. Returns (angle set, error in radians)."""
    # Wanted: this direction at 90 degrees in the (True North) view.
    wanted_x_axis = math.pi / 2.0 - direction
    location = document.ActiveProjectLocation

    # Which way the project's Angle turns the view: measured, not assumed.
    _set_angle(location, 0.0)
    base = _displayed_angle(location)
    _set_angle(location, 0.3)
    sense = 1.0 if _normalize(_displayed_angle(location) - base) > 0 else -1.0

    angle = _normalize(sense * _normalize(wanted_x_axis - base))
    _set_angle(location, angle)
    reached = _displayed_angle(location)

    _set_true_north_orientation(document, view)

    error = abs(_normalize(reached + direction - math.pi / 2.0))
    _log(u"основний напрямок сторін плям {:.2f}° - вид повернуто, кут до True North {:.2f}° "
         u"(похибка {:.2f}°).".format(math.degrees(direction), math.degrees(angle), math.degrees(error)))
    return angle, error


def rotate_view(document, view, direction):
    """Turn `view` so that `direction` shows vertically.

    The turn is the project's Angle to True North, which every True North plan shares: the angle is set exactly for
    THIS plan, now and every time it is opened again (`rotate_on_entry`); the other plans get their own when they are
    opened. A plan that already stands right is left alone. Must run inside an open Transaction. Returns "same" or
    "rotated"."""
    if already_vertical(document, view, direction):
        return "same"
    apply_rotation(document, view, direction)
    return "rotated"


def rotate_on_entry(document, view, direction, roofs):
    """Turn the plan being opened to its own `direction`, then fit its crop to `roofs` in the turned axes. A plan that
    stands right already is left alone. Runs in an API context; opens the transactions itself. Returns "same" or
    "rotated"."""
    from Autodesk.Revit.DB import Transaction

    import floor_plan_creation

    if already_vertical(document, view, direction):
        return "same"
    transaction = Transaction(document, u"Froglet: поворот виду")
    transaction.Start()
    try:
        state = rotate_view(document, view, direction)
        document.Regenerate()
        transaction.Commit()
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    if state == "rotated" and roofs:
        floor_plan_creation.fit_crop_after_rotation(document, view, roofs)
    return state


_CROP_OFFSET_FT = 3000.0 / 304.8      # the crop is the footprints' extents grown by 3000 mm

