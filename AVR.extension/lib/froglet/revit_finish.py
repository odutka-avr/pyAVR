# -*- coding: utf-8 -*-
"""Press "Finish" on Revit's options bar - the button that ends a choice of several elements (PickObjects).

The API has no call for it. It is an ordinary Windows button inside the Revit window, so it is found there by its caption
and its dialog is told it was clicked - the same message the mouse click makes. Works while Revit is not the active window."""
import ctypes

_CAPTIONS = (u"Finish", u"Готово", u"Завершить")
_WM_COMMAND = 0x0111


def _user32():
    user32 = ctypes.windll.user32
    user32.GetParent.restype = ctypes.c_void_p
    return user32


def _text(function, handle):
    buffer = ctypes.create_unicode_buffer(64)
    function(ctypes.c_void_p(handle), buffer, 64)
    return buffer.value


def find_button(main_handle, captions=_CAPTIONS):
    """The shown, enabled button of a dialog inside the window `main_handle` whose caption is one of `captions`, or None."""
    user32 = _user32()
    found = []

    def _visit(handle, _unused):
        if (_text(user32.GetClassNameW, handle) == u"Button"
                and _text(user32.GetWindowTextW, handle).replace(u"&", u"") in captions
                and user32.IsWindowVisible(ctypes.c_void_p(handle)) and user32.IsWindowEnabled(ctypes.c_void_p(handle))
                and _text(user32.GetClassNameW, user32.GetParent(ctypes.c_void_p(handle))) == u"#32770"):
            found.append(handle)
            return 0
        return 1

    callback = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(_visit)
    user32.EnumChildWindows(ctypes.c_void_p(main_handle), callback, None)
    return found[0] if found else None


def press(main_handle):
    """Click "Finish" in the Revit window `main_handle`. False when there is no such button now."""
    button = find_button(main_handle)
    if button is None:
        return False
    user32 = _user32()
    control_id = user32.GetDlgCtrlID(ctypes.c_void_p(button)) & 0xFFFF
    return bool(user32.PostMessageW(ctypes.c_void_p(user32.GetParent(ctypes.c_void_p(button))), _WM_COMMAND,
                                    ctypes.c_void_p(control_id), ctypes.c_void_p(button)))
