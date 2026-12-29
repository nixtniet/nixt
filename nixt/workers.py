# This file is placed in the Public Domain.


"workers work"


import os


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

    "multiple runners"

    workers = []
    lock = RLock()
    max = os.cpu_count() or 1
    nrcpu = 1
    nrlast = 0

    @classmethod
    def add(cls, worker):
        "add a worker."
        cls.workers.append(worker)

    @classmethod
    def busy(cls):
        "see if pool is busy."
        for worker in cls.workers:
            if worker.queue.qsize():
                return True
        return False

    @classmethod
    def clean(cls):
        "stop waiting workers."
        if cls.busy():
            return
        has = []
        for worker in cls.workers:
            if worker.empty():
                worker.stop()
                has.append(worker)
        for worker in has:
            cls.workers.remove(worker)

    @classmethod
    def init(cls, nrs, clz):
        "initialze a number of workers."
        for _nr in range(nrs):
            worker = clz()
            nrz = len(cls.workers)
            worker.start(name=f"{Methods.clsname(worker)}{nrz}")
            cls.add(worker)

    @classmethod
    def put(cls, *args):
        "push job to a worker."
        with cls.lock:
            clz, *arg = args
            if len(cls.workers) < cls.max:
                cls.init(1, clz)
            if cls.nrlast-1 >= len(cls.workers)-1:
                cls.nrlast = 0
            clt = cls.workers[cls.nrlast-1]
            clt.put(*arg)
            cls.nrlast += 1


def __dir__():
    return (
        'Worker',
        'Workers'
    )
