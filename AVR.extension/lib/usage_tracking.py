
# -*- coding: utf-8 -*-
"""
pyAVR Usage Tracking
Backend-independent usage event collection.

Events:
    click     - button execution started
    execution - button execution completed or failed

Compatibility:
    IronPython 2.7 / CPython 3
"""

import os
import io
import sys
import json
import uuid
import time
import socket
import getpass
import threading
from pyrevit import script


from datetime import datetime


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

APP_NAME = "pyAVR"

# Local event storage
LOCAL_APPDATA = os.environ.get(
    "LOCALAPPDATA",
    os.path.expanduser("~")
)

STORAGE_DIR = os.path.join(
    LOCAL_APPDATA,
    APP_NAME,
    "UsageTracking"
)

# Include full central path in event data?
COLLECT_CENTRAL_PATH = True

# Internal execution registry
_ACTIVE_EVENTS = {}
_LOCK = threading.Lock()


logger = script.get_logger()
logger.info("pyAVR Usage Tracking module initialized.")
logger.debug("Tracking storage directory: {}".format(STORAGE_DIR))


# ---------------------------------------------------------
# GENERAL HELPERS
# ---------------------------------------------------------

def _utc_timestamp():
    return datetime.utcnow().strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _windows_username():
    return (
        os.environ.get("USERNAME")
        or getpass.getuser()
        or "unknown"
    )


def _revit_username():
    try:
        return __revit__.Application.Username
    except Exception:
        return None


def _get_revit_version():
    try:
        return __revit__.Application.VersionNumber
    except Exception:
        return None


# ---------------------------------------------------------
# MODEL IDENTIFICATION
# ---------------------------------------------------------

def _get_model_context(doc):

    logger.debug("Collecting Revit model context.")

    data = {
        "project_number": None,
        "model_name": None,
        "model_path": None,
        "central_path": None,
        "model_type": "unknown",
        "is_workshared": False,
        "is_detached": False,
        "is_cloud": False
    }

    if doc is None:
        return data

    try:
        data["model_name"] = doc.Title
        data["model_path"] = doc.PathName or None

        project_info = doc.ProjectInformation

        data["project_number"] = (
            project_info.Number or None
        )

        data["is_workshared"] = bool(
            doc.IsWorkshared
        )

        data["is_detached"] = bool(
            doc.IsDetached
        )

        data["is_cloud"] = bool(
            doc.IsModelInCloud
        )

    except Exception:
        pass

    # Classify model
    if data["is_detached"]:

        data["model_type"] = (
            "detached_cloud"
            if data["is_cloud"]
            else "detached"
        )

    elif data["is_cloud"]:

        data["model_type"] = (
            "cloud_workshared"
            if data["is_workshared"]
            else "cloud"
        )

    elif not data["is_workshared"]:

        data["model_type"] = "standalone"

    else:

        # Workshared local or central model
        try:
            from Autodesk.Revit.DB import ModelPathUtils

            central_model_path = (
                doc.GetWorksharingCentralModelPath()
            )

            central_path = (
                ModelPathUtils
                .ConvertModelPathToUserVisiblePath(
                    central_model_path
                )
            )

            data["central_path"] = central_path

            current_path = data["model_path"]

            if current_path and central_path:

                current_normalized = (
                    os.path.normcase(
                        os.path.normpath(current_path)
                    )
                )

                central_normalized = (
                    os.path.normcase(
                        os.path.normpath(central_path)
                    )
                )

                if current_normalized == central_normalized:
                    data["model_type"] = "central"
                else:
                    data["model_type"] = "local"

            else:
                data["model_type"] = "workshared_unknown"

        except Exception as ex:
            data["model_type"] = "workshared_unknown"
            logger.warning(
                "Could not collect complete model context: {}".format(ex)
            )

    if not COLLECT_CENTRAL_PATH:
        data["central_path"] = None

    logger.debug(
        "Model context collected. Type: {}, Name: {}".format(
            data["model_type"],
            data["model_name"]
        )
    )

    return data


# ---------------------------------------------------------
# EVENT STORAGE
# ---------------------------------------------------------

def _get_storage_path():

    if not os.path.exists(STORAGE_DIR):
        try:
            os.makedirs(STORAGE_DIR)
        except OSError:
            if not os.path.exists(STORAGE_DIR):
                raise

    date_string = datetime.utcnow().strftime(
        "%Y%m%d"
    )

    username = _windows_username()

    filename = "events_{0}_{1}.jsonl".format(
        date_string,
        username
    )

    return os.path.join(
        STORAGE_DIR,
        filename
    )


def _save_event(event):
    """Append one JSON event to local JSONL storage."""

    try:
        payload = json.dumps(
            event,
            ensure_ascii=True,
            separators=(",", ":")
        )

        path = _get_storage_path()

        with _LOCK:
            with open(path, "ab") as file_handle:
                file_handle.write(
                    payload.encode("utf-8") + b"\n"
                )

        logger.debug(
            "Usage event saved: {} | Type: {} | File: {}".format(
                event.get("event_id"),
                event.get("event_type"),
                path
            )
        )

    except Exception as ex:
        logger.error(
            "Failed to save usage event {}: {}".format(
                event.get("event_id"),
                ex
            )
        )


# ---------------------------------------------------------
# TRACKING API
# ---------------------------------------------------------

def track_click(button_id, button_name=None):
    """
    Record a button click and return its event ID.

    Call at the beginning of script.py.
    """

    event_id = str(uuid.uuid4())
    start_time = time.time()

    try:
        doc = __revit__.ActiveUIDocument.Document
    except Exception:
        doc = None

    model_data = _get_model_context(doc)

    event = {
        "event_id": event_id,
        "event_type": "click",
        "timestamp_utc": _utc_timestamp(),

        "button_id": button_id,
        "button_name": button_name or button_id,

        "user": {
            "windows_username": _windows_username(),
            "revit_username": _revit_username()
        },

        "machine_name": socket.gethostname(),

        "revit_version": _get_revit_version(),

        "model": model_data
    }

    try:
        with _LOCK:
            _ACTIVE_EVENTS[event_id] = {
                "start_time": start_time
            }

        _save_event(event)

    except Exception:
        pass

    return event_id



# ==============================================================================
# ==============================================================================
#                           FOR FUTURE POSSIBLE USE
# ==============================================================================
# ==============================================================================


def track_result(event_id, status, error=None):
    """
    Record execution result.

    status: success / failed / cancelled
    """

    try:
        with _LOCK:
            event_data = _ACTIVE_EVENTS.pop(
                event_id,
                None
            )

        if event_data is None:
            return

        duration = round(
            time.time() - event_data["start_time"],
            3
        )

        event = {
            "event_id": event_id,
            "event_type": "execution",
            "timestamp_utc": _utc_timestamp(),

            "status": status,
            "duration_seconds": duration,

            "error_type": (
                type(error).__name__
                if error is not None
                else None
            )
        }

        _save_event(event)

    except Exception:
        pass
