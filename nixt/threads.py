# This file is placed in the Public Domain.


"non-blocking"


import time
import traceback
import _thread


from .objects import Methods
from .utility import Event, Log, Queue, RLock, Thread


logger = Log(__name__)


class Errors:

    "error management"

    @classmethod
    def format(cls, exc):
        "format an exception."
        return traceback.format_exception(type(exc), exc, exc.__traceback__)

    @classmethod
    def throw(cls, exc):
        "log the exception and interrupt main loop."
        logger.exception(exc)
        _thread.interrupt_main()


class Task(Thread):

    "unit of work"

    block = Event()
    lock = RLock()

    def __init__(self, func, *args, **kwargs):
        super().__init__(
            None,
            self.run,
            None,
            (),
            daemon=kwargs.get("daemon",True)
        )
        self.name = kwargs.get("name", Methods.getname(func))
        self.queue = Queue()
        self.result = None
        self.sleep = 0.0
        self.starttime = time.time()
        self.state = {}
        self.queue.put((func, args))

    def __iter__(self):
        return self

    def __next__(self):
        yield from dir(self)

    def join(self, timeout=None):
        "join thread and return result."
        try:
            super().join(timeout or None)
            return self.result
        except Exception as ex:
            self.block.set()
            Errors.throw(ex)

    def run(self):
        "run function."
        if self.block.is_set():
            return
        func, args = self.queue.get()
        try:
            self.result = func(*args)
        except Exception as ex:
            if self.block.is_set():
                return
            self.block.set()
            Errors.throw(ex)


class Repeater:

    "repeat at interval"

    running = Event()
    stopped = Event()
    todo = {}

    @classmethod
    def add(cls, sleeptime, func, *args, **kwargs):
        "add a repeater."
        slp = str(sleeptime)
        if slp not in cls.todo:
            cls.todo[slp] = []
        cls.todo[slp].append((func, args, kwargs))

    @classmethod
    def loop(cls):
        "repeater loop."
        counter = 0
        while cls.running.is_set():
            time.sleep(1.0)
            counter += 1
            for sleeptime, arguments in cls.todo.items():
                slept = int(sleeptime)
                if counter % slept != 0:
                    continue
                for func, args, kwargs in arguments:
                    Threads.start(func, *args, **kwargs)
        cls.stopped.set()

    @classmethod
    def start(cls):
        "start callback loop."
        if cls.running.is_set():
            return
        cls.stopped.clear()
        cls.running.set()
        Threads.start(cls.loop, name="Repeater")

    @classmethod
    def stop(cls):
        "stop loop."
        cls.running.clear()

    @classmethod
    def wait(cls):
        "wait for loop to stop."
        cls.stopped.wait()


class Threads:

    "start a task"

    lock = RLock()

    @classmethod
    def start(cls, func, *args, **kwargs):
        "start a new thread running function with arguments."
        with cls.lock:
            while True:
                try:
                    task = Task(func, *args, **kwargs)
                    task.start()
                    return task
                except RuntimeError:
                    time.sleep(0.1)

def __dir__():
    return (
        'Errors',
        'Repeater',
        'Task',
        'Threads'
    )
