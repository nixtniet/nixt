# This file is placed in the Public Domain.


"workers work"


import os


from .configs import Main
from .handler import Handler
from .objects import Methods
from .utility import RLock


class Worker(Handler):

    "run jobs"

    def run(self, *args, **kwargs):
        "running."

    def loop(self):
        "loop to handle fetch jobs."
        while self.running.is_set():
            job = self.queue.get()
            if job is None:
                self.queue.task_done()
                break
            self.run(*job)
            self.queue.task_done()
        self.done.set()

    def put(self, *args):
        "put arguments on the queue."
        self.queue.put(args)

    def wait(self):
        "skip wait."


class Workers:

    "multiple workers"

    lock = RLock()
    max = Main.nrcpu or os.cpu_count() or 1
    nrcpu = 1
    nrlast = 0
    workers = []

    @classmethod
    def add(cls, worker):
        "add a worker."
        cls.workers.append(worker)

    @classmethod
    def busy(cls):
        "see if pool is busy."
        return any(worker.queue.qsize() for worker in cls.workers)

    @classmethod
    def clean(cls):
        "stop wiorkers."
        with cls.lock:
            for worker in cls.workers:
                if worker.queue.qsize() == 0:
                    worker.stop()
                    cls.delete(worker)

    @classmethod
    def delete(cls, worker):
        "remove worker."
        with cls.lock:
            cls.workers.remove(worker)

    @classmethod
    def first(cls):
        "return first idle worker."
        with cls.lock:
            cls.nrlast += 1
            if cls.nrlast-1 >= len(cls.workers)-1:
                cls.nrlast = 0
            return cls.workers[cls.nrlast-1]

    @classmethod
    def notbusy(cls):
        "see if pool is busy."
        with cls.lock:
            return all(worker.queue.qsize() != 0 for worker in cls.workers)

    @classmethod
    def init(cls, nrs, clz):
        "initialze a number of workers."
        for _x in range(nrs):
            worker = clz()
            worker.start(name=f"{Methods.clsname(worker)}{cls.nrlast}")
            cls.add(worker)

    @classmethod
    def put(cls, *args):
        "push job to a worker."
        with cls.lock:
            if len(cls.workers) < cls.max:
                cls.init(1, args[0])
            worker = cls.first()
            worker.put(*args[1:])


def __dir__():
    return (
        'Worker',
        'Workers'
    )
