import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from calculations import calculate
from engine import BASE, Engine, Encoder
from web_answers import supported_reply


class AnswerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoder = Encoder()

    def setUp(self):
        self.app = Engine(":memory:", BASE/"Examples", self.encoder)
        self.addCleanup(self.app.db.close)

    def ask(self, text, **options):
        return self.app.handle(dict(action="command", text=text, **options))["result"]

    def test_exact_math(self):
        for question, expected in [
            ("What is 0.1 + 0.2?", "0.3"), ("(137 + 48) × 6", "1110"),
            ("15% of 420", "63"), ("Increase 100 by 25%", "125"),
            ("1/3 + 1/6", "0.5"), ("3^4", "81"), ("1/3", "1/3"),
            ("5 divided by 4", "1.25"), ("-2^2", "-4"),
            ("Solve 2x+5=13", "x = 4"), ("3(x-2)=x+8", "x = 7"),
            ("1/0", "Division by zero is undefined."), ("x+4=x+5", "No solution."),
        ]:
            with self.subTest(question=question):
                self.assertEqual(calculate(question)["text"].splitlines()[0], expected)
        self.assertIsNone(calculate("What is gravity?"))
        self.assertIn("exponent", calculate("2^99999")["text"])

    @patch("web_answers.search")
    @patch("engine.ollama")
    def test_word_problems_are_local(self, model, search):
        q = ("A notebook and a pen cost 110 rupees in total. The notebook costs "
             "100 rupees more than the pen. How much does the pen cost?")
        self.assertIn("pen costs 5 rupees", self.ask(q, web=True)["text"])
        q = "A bat and a ball cost $1.10. The ball costs $1 less than the bat. How much does the bat cost?"
        self.assertIn("bat costs $1.05", self.ask(q)["text"])
        model.assert_not_called()
        search.assert_not_called()

    @patch("web_answers.search", side_effect=ValueError("Offline"))
    @patch("engine.ollama", return_value={"message": {"content": "Paris"}})
    def test_web_failure(self, model, search):
        r = self.ask("What is the capital of France?", web=True)
        self.assertIn("local knowledge", r["notice"])
        self.assertEqual(r["text"], "Paris")
        with patch("web_answers.headlines",return_value=None):
            self.assertTrue(self.ask("Latest news?", web=True)["unverified"])
        self.assertTrue(self.ask("Current stock price?", private=True, web=True)["unverified"])
        self.assertEqual(search.call_count, 2)
        self.assertEqual(model.call_count,3)

    def test_reference_checks(self):
        evidence = [{"quote": "Meet at Room 42."}]
        for bad in ("Room 42", "Room 42 [2]", "Room 41 [1]", "See https://example.org [1]"):
            self.assertFalse(supported_reply(bad, evidence))
        self.assertTrue(supported_reply("Room 42 [1]", evidence))

    @patch("web_answers.search")
    @patch("engine.ollama", return_value={"message": {"content": "Room 66 [1]"}})
    def test_attachment_rejects_invented_number(self, model, search):
        r = self.ask("Where is the workshop?", web=True, stream=True,
                     attachment=dict(name="notice.txt",body="The workshop is in Room 42."))
        self.assertTrue(r["unverified"])
        self.assertNotIn("66",r["text"])
        self.assertFalse(model.call_args.args[1]["stream"])
        search.assert_not_called()

    def test_long_file_and_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"agenda.txt"
            path.write_text("Practice sessions are optional. "*200 + "The final venue is Coral Auditorium.")
            self.app.lib.scan(path.parent)
            self.assertIn("Coral Auditorium", self.app.lib.search("Coral Auditorium")[0]["excerpt"])
            self.app.lib.scan(path.parent)
            self.assertEqual(self.app.lib.files(), ["agenda.txt"])

    def test_scanned_pdf(self):
        import pymupdf
        from chat_store import attach
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"notice.pdf"
            with pymupdf.open() as pdf:
                for _ in range(7):
                    pdf.new_page().insert_text((50, 50), "Contents")
                pdf.new_page().insert_image(pymupdf.Rect(10,10,110,110),
                                            stream=pdf[0].get_pixmap().tobytes("png"))
                pdf.save(file)
            with patch("screen.recognize", return_value="Campus opens Monday."):
                result = attach(file)
                self.assertIn("Monday", result["body"])
                self.assertEqual(result["pages"][-1][1], 8)

    @patch("web_answers.weather", return_value={"chat":True,"model":"weather","text":"26 degrees"})
    @patch("web_answers.search")
    @patch("engine.ollama", return_value={"message":{"content":"A quote [1]"}})
    def test_live_and_private_modes(self, model, search, weather):
        question = "What is the weather in Delhi?"
        self.assertEqual(self.ask(question, web="auto")["model"], "weather")
        self.assertTrue(self.ask(question, private=True, web="auto")["unverified"])
        self.assertTrue(self.ask(question, web=False)["unverified"])
        self.ask(question, web="auto", attachment=[dict(name="a.txt",body="A quote")])
        self.ask("Remember I prefer tea",web="auto")
        self.ask("What is my phone number?",web="auto")
        weather.assert_called_once()
        search.assert_not_called()

    @patch("web_answers.search")
    @patch("engine.ollama", return_value={"message":{"content":"One [1] and two [2]"}})
    def test_multiple_files(self, model, search):
        docs = [dict(name="a.txt",body="One"),dict(name="b.txt",body="Two")]
        result = self.ask("Compare the files",web=True,attachment=docs)
        self.assertEqual([r["name"] for r in result["sources"]],["a.txt","b.txt"])
        self.assertIn("b.txt",model.call_args.args[1]["messages"][0]["content"])
        search.assert_not_called()
        with self.assertRaises(ValueError):
            self.ask("compare files", attachment=docs*3)
        with self.assertRaises(ValueError):
            self.app.handle(dict(action="chat_context",path="../secret.txt"))

    @patch("web_answers.search")
    @patch("engine.models", return_value=["first","second"])
    @patch("engine.ollama", side_effect=[{"message":{"content":"Alpha"}},{"message":{"content":"Beta"}}])
    def test_compare_is_chat_only(self, model, installed, search):
        self.app.set_option("model","first")
        with patch("engine.subprocess.Popen") as launch:
            reply = self.ask("Open Calculator",compare="second",web=True,record={})
            launch.assert_not_called()
        self.assertEqual([c.args[1]["model"] for c in model.call_args_list],["first","second"])
        search.assert_not_called()
        loaded = self.app.handle(dict(action="chat_open",id=reply["saved"]["id"]))["result"]
        self.assertEqual([v["text"] for v in loaded["turns"][0]["variants"]],["Alpha","Beta"])
        with self.assertRaises(ValueError):
            self.ask("Hello",compare="first")

    def test_trained_router(self):
        from web_answers import auto_search
        self.assertTrue(auto_search(self.encoder,"Are there any delays at Gatwick?"))
        self.assertFalse(auto_search(self.encoder,"My personal flight delays at Gatwick"))
        self.assertFalse(auto_search(self.encoder,"Who is the author of this file?"))
        self.assertFalse(auto_search(self.encoder,"Explain photosynthesis"))
