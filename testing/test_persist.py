# This file is placed in the Public Domain.


"persist tests"


import unittest


from nixt.defines import Dicts, Disk, Main, Locater, Paths, State, Workdir
from nixt.persist import Cache


Workdir.wdr = '.test'


class TestCache(unittest.TestCase):

    "cache unittests"

    def test_construct(self):
        "test cache construction."
        cache = Cache()
        self.assertTrue(type(cache), Cache)


class TestDisk(unittest.TestCase):

    "disk unittests"

    def test_construct(self):
        "test disl construction."
        disk = Disk()
        self.assertTrue(type(disk), Disk)

    def test_loadcfg(self):
        "test loading from disk."
        Main.a = "b"
        path = Paths.j("config", "main")
        Disk.write(Dicts.skip(vars(Main)), path)
        cfg = Disk.read(path)
        self.assertEqual(cfg.get("a", None), "b")

    def test_save(self):
        "test saving to disk."
        obj = {}
        path = Paths.j("config", "main")
        print(path)
        Disk.write(obj, path)
        self.assertTrue(Paths.e(Workdir.path(path)))

    def test_writecfg(self):
        "test writing config to disk."
        Main.a = "b"
        path = Paths.j("config", "main")
        Disk.write(Dicts.skip(vars(Main)), path)
        self.assertTrue(Paths.e(Workdir.path(path)))


class TestState(unittest.TestCase):

    "state tests"

    def test_construct(self):
        "test state contruction."
        state = State()
        self.assertTrue(type(state), State)

    def test_dump(self):
        "test dumping of state."
        state = State()
        state.test = "testing"
        state.dump()
        obj = Disk.read(state.fnm)
        self.assertEqual(obj.get("test", ""), "testing")

    def test_load(self):
        "test loading of state."
        state = State()
        state.test = "testing"
        state.dump()
        state.test = "nope"
        state.load()
        self.assertEqual(state.test, "testing")


class TestLocater(unittest.TestCase):

    "locater unittests"

    def test_construct(self):
        "test locater construction."
        locater = Locater()
        self.assertTrue(type(locater), Locater)


class TestWorkdir(unittest.TestCase):

    "workdir unittests"

    def test_construct(self):
        "test workdir construction."
        workdir = Workdir()
        self.assertTrue(type(workdir), Workdir)
