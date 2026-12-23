# -*- coding: utf-8 -*-
"""The coloured lines of the corridor (МЗК) walls are no longer drawn (the user does not want them in the plan). What is left
here takes away the ones an earlier version drew: Froglet's own detail lines, Comments = «Froglet: коридор».
"""

import traceback

import apartment_group_placement as agp

from Autodesk.Revit.DB import BuiltInCategory, BuiltInParameter, FilteredElementCollector, Transaction

TAG = u"Froglet: коридор"


def _log(text):
    agp._log(u"[CORRIDOR] " + text)


def _old_lines(document):
    ids = []
    for element in FilteredElementCollector(document).OfCategory(BuiltInCategory.OST_Lines).WhereElementIsNotElementType():
        try:
            parameter = element.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
            if parameter is not None and parameter.AsString() == TAG:
                ids.append(element.Id)
        except Exception:
            continue
    return ids


def remove(document):
    """Delete the corridor lines drawn earlier, in every view. Opens its own transaction when there is something to delete.
    Returns how many went. Never raises."""
    try:
        ids = _old_lines(document)
        if not ids:
            return 0
        own = not document.IsModifiable
        transaction = Transaction(document, u"Froglet: прибрати лінії коридору") if own else None
        if own:
            transaction.Start()
        removed = 0
        try:
            for element_id in ids:
                try:
                    document.Delete(element_id)
                    removed += 1
                except Exception:
                    continue
            if own:
                transaction.Commit()
        except Exception:
            if own and transaction.HasStarted() and not transaction.HasEnded():
                transaction.RollBack()
            raise
        _log(u"старих ліній коридору видалено: {}.".format(removed))
        return removed
    except Exception:
        _log(u"лінії коридору не видалено: {}".format(traceback.format_exc()))
        return 0
