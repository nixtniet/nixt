# This file is placed in the Public Domain.


"clientele"


__status__ = "ok"


from .brokers import Broker
from .display import Display, Output
from .handler import Engine


class Buffered(Engine, Output):

    "buffered output"

    def __init__(self):
        Engine.__init__(self)
        Output.__init__(self)
        Broker.add(self)

    def raw(self, text):
        "raw output."
        raise NotImplementedError

    def start(self, **kwargs):
        "start output loop."
        Engine.start(self, **kwargs)
        Output.start(self, **kwargs)

    def stop(self):
        "stop output loop."
        Engine.stop(self)
        Output.stop(self)


class Client(Engine, Display):

    "display with coupled handler"

    def __init__(self):
        Engine.__init__(self)
        Display.__init__(self)
        Broker.add(self)

    def raw(self, text):
        "raw output."
        raise NotImplementedError


def __dir__():
    return (
        'Buffered',
        'Client'
    )
