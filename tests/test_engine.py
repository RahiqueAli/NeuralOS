import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import BASE, Encoder, Engine


class LocalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoder = Encoder()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.sample = root / "Examples"
        shutil.copytree(BASE / "Examples", self.sample)
        self.dbfile = root / "test.sqlite"
        self.start()

    def start(self):
        self.w = Engine(self.dbfile, self.sample, self.encoder)
        self.addCleanup(self.w.db.close)

    def command(self, text):
        return self.w.handle({"action": "command", "text": text})["result"]

    def test_meaning(self):
        for phrase, name in [
            ("beach vacation", "Coastal"),
            ("money", "Studio"),
            ("holiday", "Coastal"),
            ("dinner ideas", "Red lentil"),
        ]:
            self.assertIn(name, self.command("Find " + phrase)["hits"][0]["path"])

    def test_persistence(self):
        self.command("Remember I like to study in the mornings")
        self.w.save_flow("Start work", ["Find budget", "Recall study time"])
        self.w.db.close()
        self.start()
        result = self.command("Run Start work")["steps"]
        self.assertIn("Studio", result[0]["hits"][0]["path"])
        self.assertIn("mornings", result[1]["notes"][0])
        self.w.handle({"action": "forget", "id": 1})
        self.assertFalse(self.w.state()["facts"])

    @patch("engine.models", return_value=["local-test"])
    @patch("engine.ollama", return_value={"message": {"content": "First point. Extra detail."}})
    def test_chat_memory(self, chat, models):
        self.w.set_option("model", "local-test")
        self.command("I prefer detailed replies")
        self.assertFalse(self.w.state()["facts"])
        self.w.handle({"action": "autoMemory", "enabled": True})
        self.command("I prefer short replies.")
        self.w.db.close()
        self.start()
        self.command("Explain photosynthesis")
        self.assertIn("short replies", chat.call_args.args[1]["messages"][0]["content"])
        summary, preference = self.w.state()["facts"]
        self.assertIn("First point.", summary["body"])
        self.assertNotIn("Extra detail", summary["body"])
        self.w.handle({"action": "forget", "id": preference["id"]})
        self.w.handle({"action": "autoMemory", "enabled": False})
        self.command("Explain gravity")
        self.assertNotIn("short replies", chat.call_args.args[1]["messages"][0]["content"])
        self.assertEqual(self.w.state()["facts"], [summary])

    def test_move_and_undo(self):
        before = self.w.state()["files"]
        plan = self.command("Organize files")["plan"]
        self.assertEqual(len(plan), 6)
        self.assertEqual(self.w.state()["files"], before)
        self.w.lib.apply([plan[0]["src"]])
        self.assertTrue((self.sample / plan[0]["dst"]).is_file())
        self.w.db.close()
        self.start()
        undo = self.w.lib.prepare(True)
        self.w.lib.apply([entry["src"] for entry in undo])
        self.assertEqual(before, self.w.state()["files"])

    def test_conflict(self):
        move = self.w.lib.prepare()[0]
        dst = self.sample / move["dst"]
        dst.parent.mkdir(exist_ok=True)
        dst.write_text("Keep me")
        with self.assertRaises(ValueError):
            self.w.lib.apply([move["src"]])
        self.assertEqual(dst.read_text(), "Keep me")

    def test_stale_preview(self):
        move = self.w.lib.prepare()[0]
        (self.sample / move["src"]).write_text("Changed")
        with self.assertRaises(ValueError):
            self.w.lib.apply([move["src"]])

    def test_launch(self):
        with patch("engine.subprocess.Popen") as run:
            self.command("Please launch calculator.")
            self.assertEqual(run.call_count, 1)
            self.assertTrue(run.call_args.args[0][0].endswith("calc.exe"))
            with self.assertRaises(ValueError):
                self.command("open Calculator & arbitrary command")
            self.assertEqual(run.call_count, 1)

    def test_folder_switch(self):
        other = self.sample.parent / "Second"
        other.mkdir()
        (other / "test.txt").write_text("Hello world")
        self.w.lib.scan(other)
        self.assertEqual(self.w.state()["files"], ["test.txt"])
        self.assertEqual(self.w.lib.search("beach vacation"), [])
        with self.assertRaises(ValueError):
            self.w.lib.check("../Examples/Coastal getaway.md")

    def test_ollama_context(self):
        self.command("Remember I prefer morning meetings")
        self.w.set_option("model", "local-test")
        with (
            patch("engine.models", return_value=["local-test"]),
            patch("engine.ollama") as api,
        ):
            api.return_value = {"message": {"content": "Schedule in the morning."}}
            self.assertIn(
                "morning", self.command("Ask about my meeting preferences")["text"]
            )
            self.assertIn(
                "morning meetings", api.call_args.args[1]["messages"][0]["content"]
            )

    def test_invalid_workflow(self):
        with self.assertRaises(ValueError):
            self.w.save_flow("Loop", ["Run Loop"])
        with self.assertRaises(ValueError):
            self.w.save_flow("Unreviewed", ["Organize files"])


if __name__ == "__main__":
    unittest.main()
