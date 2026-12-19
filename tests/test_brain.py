import unittest
from unittest.mock import patch

from engine import BASE, Engine, Encoder


class BrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoder = Encoder()

    def setUp(self):
        self.app = Engine(":memory:", BASE / "Examples", self.encoder)
        self.addCleanup(self.app.db.close)

    def brain(self, **args):
        return self.app.handle(dict(action="brain", **args))["result"]

    def test_goal_memory_and_delete(self):
        self.app.handle(dict(action="command", text="Remember my budget for studio rent"))
        g = self.brain(op="add", kind="Goal", body="Plan my budget for studio rent")
        i = g["selected"]
        self.assertTrue(any(g["nodes"][b]["kind"] == "Memory" for a,b,_ in g["links"] if a == i))
        self.brain(op="delete", key=g["nodes"][i]["key"])
        self.assertFalse(any(n["kind"] == "Goal" for n in self.brain()["nodes"]))
        self.assertTrue(self.app.state()["facts"])

    def test_tracked_source(self):
        self.app.handle(dict(action="rewind", op="new", question="Release date?", paths=["Launch notes.md"]))
        g = self.brain()
        self.assertTrue(any(g["nodes"][b]["label"]=="Launch notes.md" and reason=="Tracked source"
                            for a,b,reason in g["links"]))

    def test_ask_scope(self):
        g = self.brain(op="add", kind="Idea", body="Try a pottery class")
        i = g["selected"]
        with patch("brain.completion", return_value="OK") as model:
            self.brain(op="ask", items=[[i,"Idea",g["nodes"][i]["key"]]], question="What next?")
            prompt = model.call_args.args[1][1]["content"]
            self.assertIn("pottery", prompt)
            self.assertNotIn("Atlas", prompt)
            with self.assertRaises(ValueError):
                self.brain(op="ask", items=[[i,"Idea",-1]], question="What next?")
