# This file is placed in the Public Domain.


"md5sums"


import os


from .loggers import Log
from .utility import Paths, Utils


logger = Log(__name__)


class MD5:

    "module md5sum"

    coremd5 = None

    @classmethod
    def check(cls, md5s):
        "check for md5sums in a given path."
        ok = True
        if not __spec__:
            return ok
        path = Paths.d(str(__spec__.origin))
        if not Paths.e(path):
            return False
        for pth in os.listdir(path):
            if pth.startswith("__") or not pth.endswith(".py") or "statics" in pth:
                continue
            name = pth[:-3]
            modpath = Paths.j(path, pth)
            if md5s and cls.md5(modpath) != md5s.get(name):
                logger.warning("mismatch %s", name)
                ok = False
        return ok

    @classmethod
    def core(cls):
        "calculate md5 of the statics module."
        try:
            from . import statics
        except (ModuleNotFoundError, ImportError, SyntaxError):
            return ""
        txt = Utils.source(statics)
        if txt:
            cls.coremd5 = cls.source(txt)[:7].upper()
        return cls.coremd5

    @classmethod
    def createmd5(cls, path, data):
        "create md5s for file in a directory."
        for pth in os.listdir(path):
            if pth.startswith("__") or not pth.endswith(".py") or "statics" in pth:
                continue
            name = pth[:-3]
            data[name] = cls.md5(Paths.j(path, pth))

    @classmethod
    def md5(cls, path):
        "calculate md5sum of a file."
        if not Paths.e(path):
            return ""
        import hashlib
        md5s = hashlib.md5()
        with open(path, encoding="utf-8") as file:
            md5s.update(file.read().encode("utf-8"))
        return str(md5s.hexdigest())

    @classmethod
    def source(cls, src):
        "determine md5 of source code."
        import hashlib
        md5 = hashlib.md5()
        md5.update(src.encode("utf-8"))
        return str(md5.hexdigest())


def __dir__():
    return (
        'MD5',
    )
