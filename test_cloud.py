"""Run separately with python -m unittest test_cloud."""
import os
import unittest
import secrets
os.environ.update(DATABASE_URL="sqlite://",SECRET_KEY=secrets.token_hex())
from cloud import app

class CloudTest(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()

    def post(self, action, **kwargs):
        response=self.client.post("/api",headers={"X-NeuralOS":"1"},json=dict(action=action,**kwargs))
        self.assertEqual(response.status_code,200)
        self.assertNotIn("error",response.json)
        return response.json["result"]

    def test_history(self):
        r=self.post("command",text="3+4",record={})
        self.assertEqual(r["text"],"7")
        key=r["saved"]["id"]
        self.post("command",text="7*2",record=r["saved"])
        self.assertEqual(len(self.post("chat_open",id=key)["turns"]),2)
        self.post("chat_rename",id=key,title="Arithmetic")
        self.post("chat_pin",id=key)
        self.assertTrue(self.post("chat_list",query="Arith")["items"][0]["pinned"])
        self.assertEqual(self.post("chat_delete",id=key)["items"],[])

    def test_privacy(self):
        self.post("command",text="5+2",private=True)
        self.assertFalse(self.post("chat_list")["items"])
        self.post("command",text="7+9")
        self.client=app.test_client()
        self.assertFalse(self.post("chat_list")["items"])

    def test_prompts(self):
        entry=self.post("chat_prompt_save",title="Explain",body="Explain this")["items"][0]
        self.assertEqual(self.post("chat_prompt_delete",id=entry["id"])["items"],[])

    def test_import_and_search(self):
        turns=[dict(text="First",answer="Old needle"),dict(text="Last",answer="Later")]
        imported=self.post("chat_import",title="Archive",turns=turns)
        item=self.post("chat_list",query="NEEDLE")["items"][0]
        self.assertEqual((item["matchIndex"],item["excerpt"],item["folder"]),(0,"Old needle","Imports"))
        self.assertEqual(self.post("chat_list",query="Imported")["items"],[])
        self.assertEqual(self.post("chat_open",id=imported["id"])["turns"][1]["answer"],"Later")

    def test_bad_import(self):
        r=self.client.post("/api",headers={"X-NeuralOS":"1"},json=dict(action="chat_import",turns=[{"text":1}]))
        self.assertIn("error",r.json)
        self.assertFalse(self.post("chat_list")["items"])
