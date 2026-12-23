# This file is placed in the Public Domain.


"program your own commands"


import inspect


from .brokers import Fleet
from .handler import Command
from .objects import Methods


class Commands:

    "command dispatch"

    cmds = {}
    names = {}

    @classmethod
    def add(cls, *funcs):
        "register a command."
        for func in funcs:
            name = Methods.funcname(func)
            cls.cmds[name] = func

    @classmethod
    def cmd(cls, txt):
        "parse single line to command and run it."
        msg = Command()
        msg.text = txt
        cls.command(msg)
        return msg.result

    @classmethod
    def command(cls, msg):
        "command callback."
        if not msg.parse():
            msg.ready()
            return
        func = cls.cmds.get(msg.cmd, False)
        if func:
            func(msg)
            Fleet.display(msg)
        msg.ready()

    @classmethod
    def scan(cls, mod, skip=False):
        "scan module for commands."
        result = []
        for nme, func in inspect.getmembers(mod, inspect.isfunction):
            if "cb_" in nme:
                continue
            if 'msg' in inspect.signature(func).parameters:
                if not skip:
                    cls.add(func)
                result.append(func)
        return result

    @classmethod
    def scanner(cls, pkg):
        "scan all modules."
        for name in dir(pkg):
            mod = getattr(pkg, name)
            cls.scan(mod)


class Parser:

    "parsing for commands"

    @classmethod
    def init(cls, obj, text, clean=False):
        "set default values."
        data = {
            "args": [],
            "cmd": "",
            "gets": {},
            "index": None,
            "init": "",
            "mod": "",
            "opts": "",
            "otxt": text,
            "rest": "",
            "silent": {},
            "sets": {},
            "text": text
        }
        for k, v in data.items():
            if not clean:
                setattr(obj, k, data.get(k, v) or v)
            else:
                setattr(obj, k, v)

    @classmethod
    def parse(cls, obj, text=None, clean=False):
        "parse text for command and arguments."
        if text is None:
            text = obj.text
        cls.init(obj, text, clean)
        args = []
        nr = -1
        for spli in text.split():
            if spli.startswith("--"):
                obj.opts += f",{spli[2:]}"
                continue
            if spli.startswith("-"):
                try:
                    obj.index = int(spli[1:])
                except ValueError:
                    obj.opts += spli[1:]
                continue
            if "-=" in spli:
                key, value = spli.split("-=", maxsplit=1)
                Methods.typed(obj.silent, key, value)
                Methods.typed(obj.gets, key, value)
                continue
            if "==" in spli:
                key, value = spli.split("==", maxsplit=1)
                Methods.typed(obj.gets, key, value)
                continue
            if "=" in spli:
                key, value = spli.split("=", maxsplit=1)
                Methods.typed(obj.sets, key, value)
                continue
            nr += 1
            if nr == 0:
                obj.cmd = spli
                continue
            args.append(spli)
        if args:
            obj.args = args
            obj.rest = " ".join(obj.args)
            obj.text = obj.cmd + " " + obj.rest
        if "v" in obj.opts:
            obj.verbose = True
        if "t" in obj.opts:
            obj.threaded = True


def __dir__():
    return (
        'Commands',
        'Parser'
    )
