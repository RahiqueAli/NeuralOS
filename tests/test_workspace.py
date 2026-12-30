import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from engine import Engine, BASE, Encoder
from calculations import calculate
import assistant_ai as ai
import workspace
import chat_store


class Additions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoder=Encoder()

    def setUp(self):
        self.app=Engine(":memory:",BASE/"Examples",self.encoder)
        self.addCleanup(self.app.db.close)

    def run_op(self, action, **kw):
        return self.app.handle(dict(action=action,**kw))["result"]

    def test_more_math(self):
        for query,expected in [("Solve x^2 - 5x + 6 = 0","x = 2 or 3"),
                ("mean of 1,2,6","3"),("median of 1,2,3,4","2.5"),("sqrt(0.25)","0.5"),
                ("convert 10 km to m","10000 m"),("0 c to f","32 F")]:
            self.assertEqual(calculate(query)["text"],expected)

    @patch("engine.ollama", return_value={"message":{"content":"ordinary"}})
    def test_teach_and_forget(self, model):
        q="What is the team motto?"
        self.run_op("correction_save",question=q,answer="Be kind")
        self.assertEqual(self.run_op("command",text=q.upper())["text"],"Be kind")
        model.assert_not_called()
        self.assertEqual(self.run_op("command",text=q,private=True)["text"],"ordinary")
        self.run_op("correction_delete",question=q)
        self.assertEqual(self.run_op("command",text=q)["text"],"ordinary")

    @patch("engine.ollama",side_effect=[{"message":{"content":"draft"}},{"message":{"content":"reviewed"}}])
    def test_review(self,m):
        self.assertEqual(self.run_op("command",text="Explain gravity",check=True)["text"],"reviewed")
        self.assertEqual(m.call_count,2)

    @patch("engine.models",return_value=[ai.QUALITY,ai.VISION])
    @patch("engine.ollama",return_value={"message":{"content":"Image output"}})
    @patch("web_answers.search")
    def test_vision(self,search,model,installed):
        reply=self.run_op("command",text="Which color?",web=True,attachment=[{"image":"Zg==","name":"p.png"}],record={})
        self.assertEqual(reply["model"],ai.VISION)
        self.assertEqual(model.call_args.args[1]["messages"][-1]["images"],["Zg=="])
        self.assertNotIn("Zg==",str(chat_store.load(self.app.db,reply["saved"]["id"])))
        search.assert_not_called()

    @patch("workspace.completion",return_value="Budget [1]")
    def test_agent(self,model):
        result=self.run_op("agent_run",goal="List costs",queries=["budget"])
        self.assertGreater(len(result["sources"]),0)
        self.assertIn("Budget",result["text"])
        with self.assertRaises(ValueError):
            self.run_op("agent_run",goal="a",queries=["x"]*5)

    def test_sync(self):
        other=Engine(":memory:",BASE/"Examples",self.encoder)
        self.addCleanup(other.db.close)
        self.run_op("command",text="8*7",record={})
        self.run_op("command",text="1+2",record={},private=True)
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(workspace.sync(self.app.db,root,"preview")["local"],1)
            self.assertEqual(list(Path(root).iterdir()),[])
            self.assertEqual(workspace.sync(self.app.db,root,"sync")["sent"],1)
            self.assertEqual(workspace.sync(other.db,root,"sync")["imported"],1)
            self.assertEqual(workspace.sync(other.db,root,"sync")["imported"],0)
            other.handle(dict(action="chat_delete",id=1))
            self.assertEqual(workspace.sync(other.db,root,"sync")["imported"],0)

    @patch("workspace.windows",return_value=[])
    def test_stale_window(self,windows):
        with self.assertRaises(ValueError):
            workspace.control(dict(handle=1),"minimize")
