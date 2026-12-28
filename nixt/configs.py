# This file is placed in the Public Domain.


"one config to rule them all"


__status__ = "ok"


from .objects import Methods


class Config(type):

    "config meta class"

    def __getattr__(cls, key):
        if key in dir(cls):
            return super().__getattribute__(key)
        return ""

    def __str__(cls):
        return str(Methods.skip(cls))


class Cfg(metaclass=Config):

    "inheritable config"


class Main(metaclass=Config):

    "main config"

    all = False
    level = ""
    mods = ""
    name = Methods.pkgname(Config)
    otxt = ""
    path = ""
    readline = False
    wait = False


def __dir__():
    return (
        'Cfg',
        'Config',
        'Main'
    )
