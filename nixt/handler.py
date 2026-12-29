# This file is placed in the Public Domain.


"message handler"


import _thread


from .loggers import Log
from .threads import Threads
from .utility import Event, Queue, Utils


logger = Log(__name__)


class Handler:

    "keep looping"

    def __init__(self):
        self.queue = Queue()
        self.running = Event()
        self.done = Event()

    def after(self, msg):
        "called after callback."

    def empty(self):
        "see if handler's queue is empty."
        return self.queue.qsize() == 0

    def handle(self, msg):
        "override this."

    def loop(self):
        "callback loop."
        while self.running.is_set():
            self.poll()
            args = self.queue.get()
            if args is None:
                self.queue.task_done()
                break
            msg = args[0]
            msg.orig = repr(self)
            self.handle(msg)
            self.after(msg)
            self.queue.task_done()
        self.done.set()

    def poll(self):
        "create arguments and put them on the queue."

    def put(self, *args):
        "put msg on queue."
        self.queue.put(args)

    def start(self, **kwargs):
        "start callback loop."
        logger.debug("start %s", Utils.clsname(self))
        self.done.clear()
        self.running.set()
        Threads.start(self.loop, **kwargs)

    def stop(self):
        "stop xallback loop."
        if not self.running.is_set():
            return
        logger.debug("stop %s", Utils.clsname(self))
        self.running.clear()
        self.queue.put(None)
        self.done.wait()

    def wait(self):
        "wait for all msgs to finish."
        try:
            self.queue.join()
        except (KeyboardInterrupt, EOFError):
            _thread.interrupt_main()


class Engine(Handler):

    "callback engine"

    def __init__(self):
        super().__init__()
        self.cbs = {}

    def handle(self, msg):
        "run callback function with msg."
        func = self.cbs.get(msg.kind, None)
        if not func:
            msg.ready()
            return
        name = msg.text and msg.text.split()[0]
        msg.thread(Threads.start(func, msg, name=name))

    def register(self, kind, callback):
        "register callback."
        self.cbs[kind] = callback


def __dir__():
    return (
        'Engine',
        'Handler'
    )
