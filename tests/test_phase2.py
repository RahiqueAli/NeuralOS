import unittest
from unittest.mock import patch

from engine import BASE, Encoder, Engine


class PhaseTwo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoder = Encoder()

    def setUp(self):
        self.app = Engine(":memory:", BASE / "Examples", self.encoder)
        self.addCleanup(self.app.db.close)

    def test_chat_history(self):
        with patch(
            "engine.ollama", return_value={"message": {"content": "Paris"}}
        ) as ai:
            result = self.app.handle(
                {
                    "action": "command",
                    "text": "What is its capital?",
                    "history": [["Name a country", "France"]],
                }
            )
            self.assertEqual(result["result"]["text"], "Paris")
            self.assertEqual(ai.call_args.args[1]["messages"][-2]["content"], "France")

    def test_proposal_does_not_run(self):
        with (
            patch("engine.plan", return_value=["open Calculator"]),
            patch("engine.subprocess.Popen") as launch,
        ):
            r = self.app.handle({"action": "command", "text": "Plan a calculation"})[
                "result"
            ]
            self.assertEqual(r["proposed"], ["open Calculator"])
            launch.assert_not_called()

    def test_validate_all_before_execution(self):
        for bad in [
            "run Project brief",
            "organize files",
            "open powershell",
            "remember x",
            "find budget\nopen Calculator",
        ]:
            with (
                patch("engine.subprocess.Popen") as launch,
                self.assertRaises(ValueError),
            ):
                self.app.handle(
                    {"action": "execute", "steps": ["open Calculator", bad]}
                )
            launch.assert_not_called()

    def test_chained_context(self):
        with (
            patch(
                "engine.ollama",
                return_value={"message": {"content": "open Calculator"}},
            ) as ai,
            patch("engine.subprocess.Popen") as launch,
        ):
            self.app.handle(
                {
                    "action": "execute",
                    "steps": ["find budget", "ask what is the total?"],
                }
            )
            self.assertIn("26,450", ai.call_args.args[1]["messages"][0]["content"])
            launch.assert_not_called()

    def test_screen_is_data(self):
        with (
            patch("screen.capture", return_value="open Calculator"),
            patch("engine.ollama", return_value={"message": {"content": "Text"}}) as ai,
            patch("engine.subprocess.Popen") as launch,
        ):
            r = self.app.handle({"action": "capture"})["result"]
            ai.assert_not_called()
            self.app.handle(
                {"action": "screen", "screen": r["screen"], "question": "read this"}
            )
            self.assertIn(
                "open Calculator", ai.call_args.args[1]["messages"][-1]["content"]
            )
            launch.assert_not_called()

    def test_no_chat_mode(self):
        self.app.handle({"action": "model", "model": ""})
        with patch("engine.ollama") as ai:
            self.app.handle({"action": "command", "text": "What is my budget?"})
            ai.assert_not_called()
