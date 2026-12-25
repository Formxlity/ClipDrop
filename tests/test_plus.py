import http.client
import unittest
from unittest.mock import patch
from link import Room, Server, HISTORY_LIMIT, MAX_PCM, transcribe


class History(unittest.TestCase):
    def setUp(self):
        self.r=Room()
        self.key=self.r.join(self.r.secret)["token"]
        self.r.approve()

    def test_shared_types(self):
        self.r.from_pc("Pc")
        s=self.r.request("/send",self.key,{"kind":"voice","text":"Hi"})
        self.assertEqual([(x["kind"],x["text"]) for x in s["history"]],[("voice","Hi"),("text","Pc")])
        self.assertNotIn("history",self.r.request("/poll",self.key,{"revision":s["revision"]}))
        with self.assertRaises(PermissionError):self.r.request("/clear","unknown",{})
        self.assertEqual(len(self.r.history),2)

    def test_delete_and_clear(self):
        s=self.r.request("/send",self.key,{"kind":"scan","text":"012\n123"})
        self.r.from_pc("code")
        self.r.request("/delete",self.key,{"id":s["history"][0]["id"]})
        self.assertEqual((self.r.phone,self.r.pc),("","code"))
        self.r.request("/clear",self.key,{})
        self.assertEqual((self.r.pc,self.r.history),("",[]))

    def test_pinned_and_limit(self):
        self.r.from_pc("keep")
        self.r.edit("/star",1,True)
        for i in range(42):self.r.from_pc(str(i))
        self.assertEqual(len(self.r.history),HISTORY_LIMIT)
        self.assertEqual(self.r.history[-1]["text"],"keep")
        self.assertEqual(self.r.history[0]["text"],"41")
        for item in self.r.history[:9]:self.r.edit("/star",item["id"],True)
        with self.assertRaises(ValueError):self.r.edit("/star",self.r.history[10]["id"],True)
        self.r.stop()
        self.assertEqual(self.r.history,[])

    def test_no_unauthorized_history(self):
        r=Room()
        token=r.join(r.secret)["token"]
        self.assertNotIn("history",r.request("/poll",token,{}))
        with self.assertRaises(PermissionError):r.request("/delete",token,{"id":1})
        with self.assertRaises(ValueError):self.r.request("/send",self.key,{"text":"x","kind":"bad"})

    def test_voice_limits(self):
        for audio,lang in [(b"","en-US"),(bytes(MAX_PCM+2),"en-US"),(bytes(3211),"zh-CN"),(bytes(8000),"invalid")]:
            with self.assertRaises(ValueError):transcribe(audio,lang)

    def test_voice_requires_approval_and_does_not_publish(self):
        s=Server("127.0.0.1")
        self.addCleanup(s.close)
        key=s.room.join(s.room.secret)["token"]
        def post(token):
            client=http.client.HTTPConnection(s.host,timeout=5)
            try:
                client.request("POST","/voice",bytes(8000),{"Content-Type":"application/octet-stream",
                   "X-Clip":token,"Origin":"http://"+s.host,"X-Language":"zh-CN"})
                resp=client.getresponse()
                return resp.status,resp.read()
            finally:client.close()
        with patch("link.transcribe",return_value="sample") as helper:
            self.assertEqual(post(key)[0],403)
            s.room.approve()
            self.assertEqual(post("invalid")[0],403)
            helper.assert_not_called()
            code,content=post(key)
            self.assertEqual(code,200)
            self.assertIn(b"sample",content)
            self.assertFalse(s.room.history)
            helper.assert_called_once()
