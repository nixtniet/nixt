# This file is placed in the Public Domain.


"path to object cache"


import json
import os
import time
import types


from .configs import Main
from .encoder import JSON
from .loggers import Log
from .objects import Data, Dicts, Methods
from .threads import Task, Threads
from .utility import Event, Path, Paths, RLock, Utils, datetime


logger = Log(__name__)


class DecodeError(Exception):

    "could not parse to JSON"


class MissingPath(Exception):

    "don't know where to write"


class Cache:

    "path object cache"

    paths = {}

    @classmethod
    def add(cls, path, obj):
        "put object into cache."
        if not isinstance(obj, (dict, types.MappingProxyType)):
            raise TypeError(type(obj))
        cls.paths[path] = obj

    @classmethod
    def delete(cls, path):
        "remove path from cached."
        if cls.paths.get(path, False):
            del cls.paths[path]

    @classmethod
    def get(cls, path):
        "get object from cache."
        return cls.paths.get(path, None)

    @classmethod
    def sync(cls, path, obj):
        "update cached object."
        try:
            cls.paths[path].update(obj)
        except (KeyError, AttributeError):
            cls.add(path, obj)


class Disk:

    "read/write disk"

    fetch = []
    lock = RLock()
    times = {}

    @classmethod
    def cdir(cls, path):
        "create directory."
        if Paths.e(path):
            return
        with cls.lock:
            pth = Path(path)
            if not Paths.e(pth.parent):
                pth.parent.mkdir(parents=True, exist_ok=True)

    @classmethod
    def ident(cls, clz):
        "return ident string for object."
        return Paths.j(Methods.fqn(clz), *str(datetime.now(tz=None)).split())

    @classmethod
    def mtime(cls, path):
        "see whether file has changed."
        mtime = os.stat(path).st_mtime
        if mtime > cls.times.get(path, 0):
            cls.times[path] = mtime
            return True
        return False

    @classmethod
    def read(cls, path, force=False):
        "read object from path."
        with cls.lock:
            pth = Workdir.path(path)
            if force or cls.mtime(pth):
                logger.debug("reads %s %s", path, cls.size(pth))
                with open(pth, encoding="utf-8") as fpt:
                    try:
                        Cache.sync(path, JSON.load(fpt))
                    except json.JSONDecodeError as ex:
                        raise DecodeError(Utils.strip(path)) from ex
            else:
                logger.debug("cache %s", path)
            return Cache.get(path)

    @classmethod
    def size(cls, path):
        "see whether file has changed."
        return os.stat(path).st_size

    @classmethod
    def skel(cls):
        "create directories."
        assert Workdir.wdr
        if not Paths.e(Workdir.wdr):
            Disk.cdir(Workdir.wdr)
        path = Paths.a(Workdir.wdr)
        for wpth in ["config", "logs", "mods", "store"]:
            pth = Path(Paths.j(path, wpth))
            pth.mkdir(parents=True, exist_ok=True)

    @classmethod
    def update(cls, path):
        "update cache with file."
        Cache.sync(path, Disk.read(path, True))

    @classmethod
    def write(cls, dct,  path):
        "write object to disk."
        pth = Workdir.path(path)
        with cls.lock:
            with open(pth, "w", encoding="utf-8") as fpt:
                JSON.dump(dct, fpt, indent=4)
            Cache.sync(path, dct)
        logger.debug("write %s %s", path, cls.size(pth))


class Locater:

    "find objects"

    lock = RLock()
    times = {}

    @classmethod
    def attrs(cls, kind):
        "show attributes for kind of objects."
        _pth, obj = cls.first(kind)
        if obj:
            return obj.keys()
        return []

    @classmethod
    def count(cls, kind):
        "count kinds of objects."
        return len(list(cls.find(kind)))

    @classmethod
    def find(cls, kind, selector=None, removed=False, matching=False):
        "locate objects by matching atributes."
        if selector is None:
            selector = {}
        path = Workdir.path(cls.long(kind))
        for pth in cls.fns(path):
            if Task.block.is_set():
                break
            dct = Disk.read(pth)
            if not removed and Dicts.deleted(dct):
                continue
            if selector and not Dicts.search(dct, selector, matching):
                continue
            yield (pth, dct)

    @classmethod
    def first(cls, kind, selector=None):
        "return first object of a kind."
        result = sorted(
                        cls.find(kind, selector),
                        key=lambda x: cls.fntime(x[0])
                       )
        if result:
            return result[0]
        return (None, None)

    @classmethod
    def fns(cls, path):
        "file names by kind of object."
        for rootdir, dirs, _files in os.walk(path, topdown=True):
            for dname in dirs:
                if dname.count("-") != 2:
                    continue
                ddd = Paths.j(rootdir, dname)
                for fll in os.listdir(ddd):
                    yield cls.strip(Paths.j(ddd, fll))

    @classmethod
    def fntime(cls, daystr):
        "time from path."
        datestr = " ".join(daystr.split(os.sep)[-2:])
        datestr = datestr.replace("_", " ")
        if "." in datestr:
            datestr, rest = datestr.rsplit(".", 1)
        else:
            rest = ""
        timd = time.mktime(time.strptime(datestr, "%Y-%m-%d %H:%M:%S"))
        if rest:
            try:
                timd += float("." + rest)
            except ValueError:
                pass
        return float(timd)

    @classmethod
    def kinds(cls):
        "show kind on objects on disk."
        assert Workdir.wdr
        path = Paths.j(Workdir.wdr, "store")
        if not Paths.e(path):
            Disk.skel()
        return os.listdir(path)

    @classmethod
    def last(cls, kind, selector=None):
        "last saved version."
        result = sorted(
            cls.find(kind, selector),
            key=lambda x: cls.fntime(x[0])
        )
        if result:
            return result[-1]
        return (None, None)

    @classmethod
    def long(cls, name):
        "expand to fqn."
        if "." in name:
            return name
        split = name.rsplit(".", maxsplit=1)[-1].lower()
        res = name
        for names in cls.kinds():
            if split == names.split(".")[-1].lower():
                res = names
                break
        return res

    @classmethod
    def objects(cls, kind, selector=None, removed=False, matching=False):
        "return objects by matching atributes."
        yield from [x[1] for x in cls.find(
            kind,
            selector,
            removed,
            matching
        )]

    @classmethod
    def remove(cls, path):
        "remove path from cache."
        Cache.delete(path)

    @classmethod
    def strip(cls, path):
        "strip filename from path."
        return path.rsplit('store', maxsplit=1)[-1][1:]


class State(Data):

    "state of wisdom"

    def __init__(self):
        super().__init__()
        self.fnm = ""
        self.__lock__ = RLock()

    def dump(self):
        "dump state to disk."
        with self.__lock__:
            if not self.fnm:
                self.fnm, _x = Locater.first(Methods.fqn(self))
            if not self.fnm:
                self.fnm = Disk.ident(self)
            Disk.write(Methods.skip(self), self.fnm)

    def load(self):
        "load from disk."
        with self.__lock__:
            _path, dct = Locater.first(Methods.fqn(self))
            if dct:
                Methods.update(self, Dicts.skip(dct))


class Watcher:

    "look, there is change"

    cbs = {}
    objs = {}
    sleep  = 1.0
    running = Event()
    stopped = Event()
    times = {}

    @classmethod
    def add(cls, path, callback):
        "add callback."
        pth = Workdir.path(path)
        if not Paths.e(pth):
            return
        cls.cbs[pth] = callback
        cls.times[pth] = os.stat(pth).st_mtime

    @classmethod
    def loop(cls):
        "loop select."
        while cls.running.is_set():
            for path, obj in cls.cbs.items():
                mtime = os.stat(path).st_mtime
                if mtime > cls.times[path]:
                    if isinstance(obj, (types.FunctionType, types.MethodType)):
                        obj(path)
                    else:
                        Methods.update(obj, Disk.read(path, True))
                cls.times[path] = mtime
            time.sleep(cls.sleep)
        cls.stopped.set()

    @classmethod
    def start(cls, **kwargs):
        "start callback loop."
        if cls.running.is_set():
            return
        cls.running.set()
        kwargs["name"] = "Watcher"
        Threads.start(cls.loop, **kwargs)

    @classmethod
    def stop(cls):
        "stop callback loop."
        cls.running.clear()

    @classmethod
    def wait(cls):
        "wait for monitor to stop."
        cls.stopped.wait()


class Workdir:

    "the store everything directory"

    paths = ["config", "store"]
    wdr = ""

    @classmethod
    def cfgdir(cls, name):
        "return path to config file."
        return Paths.j(cls.wdr, "config", name)

    @classmethod
    def configure(cls, wdr=None):
        "configure storage path."
        cls.wdr = wdr or Main.wdr or cls.wdr or cls.home(Main.name)
        Disk.skel()

    @classmethod
    def home(cls, name):
        "return home working directory."
        return Paths.x(f"~/.{name}")

    @classmethod
    def logdir(cls, path=""):
        "return directory to logs."
        assert cls.wdr
        return Paths.j(cls.wdr, "logs", path)

    @classmethod
    def moddir(cls):
        "return modules directory."
        assert cls.wdr
        return Paths.j(cls.wdr, "mods")

    @classmethod
    def path(cls, pth):
        "return join from workdir."
        if pth and pth.split(os.sep)[0] not in cls.paths:
            pth = Paths.j(cls.wdr, "store", pth)
        else:
            pth = Paths.j(cls.wdr, pth)
        Disk.cdir(pth)
        return pth

    @classmethod
    def pid(cls, name):
        "write pid to file."
        assert cls.wdr
        filename = Paths.j(cls.wdr, f"{name}.pid")
        if Paths.e(filename):
            os.unlink(filename)
        path2 = Path(filename)
        path2.parent.mkdir(parents=True, exist_ok=True)
        with open(filename, "w", encoding="utf-8") as fds:
            fds.write(str(os.getpid()))


def __dir__():
    return (
        'Disk',
        'Locater',
        'State',
        'Watcher',
        'Workdir'
    )
