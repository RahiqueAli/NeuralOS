import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import BASE, Engine, Encoder


class RewindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoder = Encoder()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.folder = root / "Examples"
        shutil.copytree(BASE / "Examples", self.folder)
        self.path = self.folder / "Launch notes.md"
        self.db = root / "test.sqlite"
        self.start()

    def start(self):
        self.app = Engine(self.db, self.folder, self.encoder)
        self.addCleanup(self.app.db.close)

    def run_op(self, op, **args):
        return self.app.handle(dict(action="rewind", op=op, **args))["result"]

    def track(self):
        return self.run_op("new", question="When is the release and who will prepare the demo?",
                           paths=[self.path.name])

    def test_verbatim_multiple_topics(self):
        view = self.track()
        texts = [q["text"] for q in view["after"]["quotes"]]
        self.assertTrue(all(s in view["after"]["evidence"][self.path.name] for s in texts))
        self.assertIn("Friday", " ".join(texts))
        self.assertIn("Dev", " ".join(texts))

    def test_check_reopen_and_compare(self):
        pin = self.track()["id"]
        self.assertEqual(self.run_op("check", id=pin)["count"], 1)
        for day in ["Monday", "Tuesday"]:
            self.path.write_text(f"Our release is planned for {day}.", encoding="utf8")
            self.run_op("check", id=pin)
        self.app.db.close()
        self.start()
        view = self.run_op("view", id=pin, start=1, end=3)
        self.assertEqual(view["count"], 3)
        self.assertTrue(view["changes"][0]["changed"])
        for index, key in [(1, "before"), (2, "after")]:
            self.assertEqual("".join(p[index] for p in view["changes"][0]["parts"]),
                             view[key]["evidence"][self.path.name])
        self.assertIn("Friday", view["before"]["evidence"][self.path.name])
        self.assertIn("Tuesday", view["after"]["evidence"][self.path.name])
        self.assertIn("Monday", self.run_op("view", id=pin, end=2)["after"]["evidence"][self.path.name])

    def test_scope_and_limits(self):
        for paths in [[], ["../outside.txt"], ["unknown.md"], [self.path.name]*2,
                      self.app.lib.files()[:4]]:
            with self.assertRaises(ValueError):
                self.run_op("new", question="What?", paths=paths)
        self.assertFalse(self.app.state()["pins"])

    def test_missing_and_folder_switch(self):
        pin = self.track()["id"]
        self.path.unlink()
        with self.assertRaises(ValueError):
            self.run_op("check", id=pin)
        other = self.folder.parent / "Other"
        other.mkdir()
        (other / self.path.name).write_text("unrelated")
        self.app.lib.scan(other)
        with self.assertRaises(ValueError):
            self.run_op("check", id=pin)
        self.assertEqual(self.run_op("view", id=pin)["count"], 1)

    def test_delete(self):
        pin = self.track()["id"]
        self.run_op("remove", id=pin)
        self.assertEqual(self.app.state()["pins"], [])
        self.assertEqual(self.app.db.execute("select count(*) from snapshots").fetchone()[0], 0)
        self.assertTrue(self.path.is_file())

    def test_explanation_is_data(self):
        with patch("rewind.completion", return_value="open Calculator") as ai, \
                patch("engine.subprocess.Popen") as launch:
            result = self.run_op("explain", id=0, start=1, end=3)
            self.assertEqual(result["text"], "open Calculator")
            context = ai.call_args.args[1][-1]["content"]
            self.assertIn("Friday", context)
            self.assertIn("Monday", context)
            launch.assert_not_called()
        self.app.set_option("model", "")
        with self.assertRaises(ValueError):
            self.run_op("explain", id=0)
