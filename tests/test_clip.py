import http.client
import json
import unittest

from link import Room, Server, MAX, validate
from sync import Sync


class FakeClip:
    def __init__(self):
        self.text, self.n, self.reads = "old", 1, 0

    def sequence(self):
        return self.n

    def write(self, value):
        self.n += 1
        self.text = value

    def read(self):
        self.reads += 1
        return self.text


class Logic(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.r = Room(lambda:self.now)
        self.key = self.r.secret
        self.session = self.r.join(self.key)["token"]
        self.cb = FakeClip()
        self.sync = Sync(self.r,self.cb,lambda s: None)

    def req(self,cmd,text=""):
        return self.r.request("/"+cmd,self.session,{"text":text})

    def test_approval(self):
        with self.assertRaises(PermissionError):
            self.r.join(self.key)
        with self.assertRaises(PermissionError):
            self.req("send","before confirmation")
        self.assertFalse(self.r.from_pc("before"))
        self.assertFalse(self.req("poll")["approved"])
        self.assertTrue(self.r.approve())
        self.assertFalse(self.r.approve())

    def test_limits(self):
        for t in ("", " ", None, 1, "a\0b", "好"*6000):
            with self.assertRaises(ValueError):
                validate(t)
        self.assertEqual(validate("a"*MAX), "a"*MAX)

    def test_manual(self):
        self.r.approve()
        self.cb.write("not sent")
        self.req("send","manual")
        self.sync.tick()
        self.assertEqual(self.cb.reads,0)
        self.assertEqual(self.cb.text,"not sent")
        self.assertEqual(self.req("poll")["pc"],"")
        self.sync.send()
        self.assertEqual(self.req("poll")["pc"],"not sent")
        self.sync.enable(True)
        self.sync.tick()
        self.assertEqual(self.cb.text,"not sent")

    def test_sync(self):
        self.r.approve()
        self.assertTrue(self.sync.enable(True))
        self.sync.tick()
        self.assertEqual(self.cb.reads,0)
        self.cb.write("天气好 ☀️\n😊")
        self.sync.tick()
        self.assertEqual(self.req("poll")["pc"],"天气好 ☀️\n😊")
        self.req("send","来自手机")
        self.sync.tick()
        self.assertEqual(self.cb.text,"来自手机")
        self.assertEqual(self.req("poll")["pc"],"天气好 ☀️\n😊")
        self.sync.enable(False)
        self.cb.write("ignored")
        self.sync.tick()
        self.assertNotEqual(self.req("poll")["pc"],"ignored")

    def test_receive_only(self):
        self.r.approve()
        self.sync.enable(True,receive_only=True)
        self.cb.write("private")
        self.req("away")
        self.now+=12
        self.sync.tick()
        self.assertTrue(self.req("poll")["receive"])
        self.assertEqual(self.cb.reads,0)
        self.assertFalse(self.req("poll")["pc"])
        self.req("send","00123")
        self.sync.tick()
        self.assertEqual(self.cb.text,"00123")
        self.assertEqual(self.cb.reads,0)
        self.now+=600
        self.req("send","expired")
        self.sync.tick()
        self.assertEqual(self.cb.text,"00123")

    def test_away(self):
        self.r.approve()
        self.sync.enable(True)
        self.req("away")
        self.cb.write("hidden")
        self.sync.tick()
        self.assertFalse(self.req("poll")["live"])
        self.assertFalse(self.req("poll")["pc"])
        self.sync.enable(True)
        self.now+=6
        self.assertFalse(self.req("poll")["live"])

    def test_timeouts(self):
        self.r.approve()
        self.sync.enable(True)
        for i in range(601):
            self.now+=1
            self.req("poll")
        self.assertFalse(self.r.state()["live"])
        self.r.from_pc("消失")
        self.now+=1200
        self.assertTrue(self.r.state()["closed"])
        self.assertFalse(self.r.pc)
        with self.assertRaises(PermissionError):
            self.req("poll")

    def test_join_expiry(self):
        self.now+=301
        self.assertFalse(self.r.approve())
        self.assertTrue(self.r.closed)

    def test_inferred_public_network(self):
        for addr in ["0.0.0.0","8.8.8.8"]:
            with self.assertRaises(ValueError):
                Server(addr)


class LocalHTTP(unittest.TestCase):
    def setUp(self):
        self.s=Server("127.0.0.1")
        self.addCleanup(self.s.close)

    def post(self,path,token,text="",origin=None,host=None):
        client=http.client.HTTPConnection(self.s.host,timeout=4)
        try:
            client.request("POST",path,json.dumps({"text":text}),{
                "Host":host or self.s.host, "Origin":origin or "http://"+self.s.host,
                "X-Clip":token,"Content-Type":"application/json"})
            response=client.getresponse()
            return response.status,json.loads(response.read())
        finally:
            client.close()

    def test_round_trip(self):
        secret=self.s.room.secret
        self.assertEqual(self.post("/join",secret,origin="http://elsewhere.local")[0],403)
        self.assertEqual(self.post("/join",secret,host="example.org")[0],403)
        result=self.post("/join",secret)
        self.assertEqual(result[0],200)
        token=result[1]["token"]
        self.assertEqual(self.post("/join",secret)[0],403)
        self.assertEqual(self.post("/send",token,"unapproved")[0],403)
        self.s.room.approve()
        self.assertEqual(self.post("/send",token,"手机发来消息")[0],200)
        self.assertEqual(self.s.room.phone,"手机发来消息")
        self.s.room.from_pc("你好 👋\nPC")
        self.assertEqual(self.post("/poll",token)[1]["pc"],"你好 👋\nPC")
        self.assertEqual(self.post("/poll","wrong")[0],403)
        self.assertEqual(self.post("/bye",token)[0],200)
        self.assertEqual(self.post("/poll",token)[0],403)
        self.assertEqual(self.s.room.phone,"")
