# This file is placed in the Public Domain.
# pylint: disable=C0103


"engine"


import unittest


from nixt.defines import Engine, Message


buffer = []


def hello(message):
    "demo function."
    message.reply(message.text)
    message.ready()


class TestHandler(unittest.TestCase):

    "unittest to test the callback engine"

    hdl = Engine()

    def setUp(self):
        "setup engine."
        self.hdl.register("hello", hello)
        self.hdl.start()

    def shutDown(self):
        "shutdown engine."
        self.hdl.stop()

    def test_callback(self):
        "test callback dispatching."
        msg = Message()
        msg.kind = "hello"
        msg.text = "hello"
        self.hdl.handle(msg)
        msg.wait()
        self.assertTrue("hello" in msg.result)

    def test_set(self):
        "test whether loop handles a message."
        msg = Message()
        msg.kind = "hello"
        msg.text = "hello"
        self.hdl.put(msg)
        msg.wait()
        self.assertTrue(msg.isready())

    def test_loop2(self):
        "test whether result is being set."    
        msg = Message()
        msg.kind = "hello"
        msg.text = "hello bot"
        self.hdl.put(msg)
        msg.wait()
        self.assertTrue("hello bot" in msg.result)

    def test_put(self):
        "test push/get from queue."
        hdl = Engine()
        msg = Message()
        msg.kind = "hello"
        hdl.put(msg)
        (res,)  = hdl.queue.get()
        print(res)
        self.assertTrue(res is msg)

    def test_register(self):
        "test callback register."
        self.hdl.register("hlo", hello)
        self.assertTrue(hello in self.hdl.cbs.values())

    def test_start(self):
        "test engine start."
        hdl = Engine()
        hdl.start()
        self.assertTrue(hdl.running.is_set())

    def test_stop(self):
        "test engine stop."
        self.hdl.stop()
        self.assertTrue(not self.hdl.running.is_set())
