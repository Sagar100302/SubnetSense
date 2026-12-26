"""Exercise the full local HTTP interface on an ephemeral port."""
import unittest
from threading import Thread
from http.server import HTTPServer
from urllib.request import urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
from app import Handler,Tutor
from ontology import Bank

class HTTPTests(unittest.TestCase):
    def setUp(self):
        Handler.tutor=Tutor(Bank())
        self.server=HTTPServer(("127.0.0.1",0),Handler)
        self.worker=Thread(target=self.server.serve_forever,daemon=True);self.worker.start()
        self.url=f"http://127.0.0.1:{self.server.server_port}/"
    def tearDown(self):
        self.server.shutdown();self.worker.join();self.server.server_close()
    def req(self,phrase,**data):
        with urlopen(self.url, data=urlencode(data).encode() if data else None,timeout=5) as r:
            self.assertEqual(r.status,200); self.assertIn(phrase,r.read().decode())
    def test_session(self):
        self.req("Diagnostic check")
        self.req("Incorrect despite high confidence",action="answer",item="P0",choice=0,confidence="high")
        self.req("Reinforcement practice",action="advance")
        self.req("Correct answer:",action="answer",item="P1",choice=1,confidence="high")
        self.req("Network membership",action="advance")
        self.req("Correct and very sure",action="answer",item="M0",choice=0,confidence="high")
        self.req("Extension challenge",action="advance")
        self.req("Correct answer:",action="answer",item="M2",choice=1,confidence="high")
        self.req("Usable host capacity",action="advance")
        self.req("Correct but not fully confident",action="answer",item="C0",choice=1,confidence="medium")
        self.req("Reinforcement practice",action="advance")
        self.req("Correct answer:",action="answer",item="C1",choice=0,confidence="high")
        self.req("Session complete",action="advance")
        self.req("Diagnostic check",action="reset")
    def test_invalid_action(self):
        with self.assertRaises(HTTPError) as ctx:
            self.req("",action="answer",item="M0",choice=0,confidence="high")
        self.assertEqual(ctx.exception.code,400)
        self.assertEqual(len(Handler.tutor.history),0)
if __name__=="__main__":unittest.main(verbosity=2)
