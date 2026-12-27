# This file is placed in the Public Domain.
# pylint: disable=unused-import
# ruff: file-ignore[unused-import]


"usefulness"


import os
import time
import uuid


from datetime  import datetime
from pathlib   import Path
from queue     import Queue
from threading import Event, RLock, Thread


class Paths:

    "os.path"

    a = os.path.abspath
    d = os.path.dirname
    e = os.path.exists
    f = os.path.isfile
    i = os.path.isdir
    j = os.path.join
    n = os.path.normpath
    x = os.path.expanduser


class Utils:

    "useful functions"

    @staticmethod
    def clsname(obj):
        "class name of an object."
        if isinstance(obj, type):
            return obj.__name__
        if "__self__" in dir(obj):
            return obj.__self__.__class__.__name__
        return obj.__class__.__name__

    @staticmethod
    def home(name):
        "return home working directory."
        return Paths.x(f"~/.{name}")

    @staticmethod
    def listdir(path, ignore=""):
        "list modules in a directory."
        return [
            x[:-3] for x in os.listdir(path)
            if x.endswith(".py") and
            not x.startswith("__") and
            x[:-3] not in Utils.spl(ignore)
        ]

    @staticmethod
    def shortid():
        "return a shortid."
        return str(uuid.uuid4())[:8]

    @staticmethod
    def source(module):
        "return the source of a module."
        if module.__spec__ is None:
            return None
        if module.__spec__.loader is None:
            return None
        get = getattr(module.__spec__.loader, "get_source", None)
        if get:
            return get(module.__name__)
        return None

    @staticmethod
    def spl(text, ignore=""):
        "list from comma seperated string."
        try:
            ignores = ignore.split(",")
            result = text.split(",")
        except (TypeError, ValueError):
            result = []
        return [x for x in result if x and x not in ignores]

    @staticmethod
    def strip(path, nrchar=3):
        "strip filename from path."
        return Paths.j(*path.split(os.sep)[-nrchar:])


def __dir__():
    return (
        'Event',
        'Path',
        'Paths',
        'Queue',
        'RLock',
        'Thread',
        'Utils',
        'datetime'
    )
