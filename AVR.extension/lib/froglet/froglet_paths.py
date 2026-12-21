# -*- coding: utf-8 -*-
"""Where the plugin's own files are: the folder of the Froglet button (ui.xaml, the icons) and the footprint picker.

The plugin lives in "<extension>\\<any>.tab\\<any>.panel\\Froglet.pushbutton" and its modules in a lib folder somewhere
above that. The tab and the panel are called differently in the plugins ("Froglet.tab" / "Froglet розробка.tab") and
in an extension that Froglet is built into ("pyAVR.tab\\AR-Conception.panel"), and the modules may sit in a sub-folder
of lib ("lib\\froglet"). So nothing here relies on those names: from the folder of the modules the way up is walked
until a tab with a panel that holds "Froglet.pushbutton\\ui.xaml" is found.
"""

import os

BUNDLE_NAME = u"Froglet.pushbutton"
PICKER_NAME = u"Вибір плями квартири._impl"
_LEVELS = 4                                  # (lib\\froglet -> lib -> the extension: two steps up are enough, a few spare)


def _folders(parent, suffix):
    try:
        names = sorted(os.listdir(parent))
    except OSError:
        return []
    return [os.path.join(parent, name) for name in names
            if name.lower().endswith(suffix) and os.path.isdir(os.path.join(parent, name))]


def find_bundle_dir(lib_dir):
    """The folder of the Froglet button (the one that holds ui.xaml), or None."""
    folder = os.path.abspath(lib_dir)
    for _step in range(_LEVELS):
        for tab in _folders(folder, u".tab"):
            for panel in _folders(tab, u".panel"):
                candidate = os.path.join(panel, BUNDLE_NAME)
                if os.path.isfile(os.path.join(candidate, u"ui.xaml")):
                    return candidate
        parent = os.path.dirname(folder)
        if parent == folder:
            break
        folder = parent
    return None


def bundle_dir(lib_dir):
    """find_bundle_dir, or - when it is nowhere - where the release plugin keeps it (so a missing file is reported
    by its path, as before)."""
    return find_bundle_dir(lib_dir) or os.path.join(
        os.path.dirname(os.path.abspath(lib_dir)), u"Froglet.tab", u"Вибір планування.panel", BUNDLE_NAME)


def picker_script(lib_dir):
    """The footprint picker's script: in its own folder of the button's panel."""
    return os.path.join(os.path.dirname(bundle_dir(lib_dir)), PICKER_NAME, u"script.py")
