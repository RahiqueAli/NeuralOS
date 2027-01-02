"""Run separately with python -m unittest test_cloud."""
import os
import unittest
from unittest.mock import patch
import secrets
os.environ.update(DATABASE_URL="sqlite://",SECRET_KEY=secrets.token_hex())
from cloud import app

class CloudTest(unittest.TestCase):
    def test_overview(self):
        def overview(client):
            return client.post("/api",headers={"X-NeuralOS":"1"},json=dict(action="state")).json["state"]["overview"]
        self.post("library_save",kind="note",title="Draft",body="Plan")
        row=self.post("library_save",kind="task",title="Read",body="")["items"][0]
        self.assertEqual(overview(self.client),dict(note="Draft",tasks=["Read"]))
        self.assertEqual(overview(app.test_client()),dict(note=None,tasks=[]))
        self.post("library_toggle",kind="task",id=row["id"])
        self.assertEqual(overview(self.client)["tasks"],[])

    def test_rag(self):
        note=self.post("library_save",kind="note",title="Logistics",body="The automobile is parked in garage B.")["items"][0]
        query=dict(text="Where is the car?",useNotes=True)
        hit=self.post("command",**query)
        self.assertEqual(hit["retrieval"],"hybrid")
        self.assertIn("garage B",hit["sources"][0]["quote"])
        self.assertEqual(self.post("chat_open",id=hit["saved"]["id"])["turns"][0]["sources"],hit["sources"])
        self.assertEqual(self.post("retrieve",private=True,**query)["sources"],[])
        self.assertEqual(self.post("retrieve",text="Where is the car?")["sources"],[])
        other=app.test_client().post("/api",headers={"X-NeuralOS":"1"},json=dict(action="retrieve",**query))
        self.assertEqual(other.json["result"]["sources"],[])
        note.update(body="The car is parked in garage A.")
        self.post("library_save",kind="note",**note)
        self.assertIn("garage A",self.post("retrieve",**query)["text"])
        self.post("library_delete",kind="note",id=note["id"])
        self.assertEqual(self.post("retrieve",**query)["sources"],[])

    @patch.dict(os.environ,AI_KEY="test",AI_URL="https://example.invalid/chat")
    @patch("cloud.model","test")
    @patch("cloud.urllib.request.urlopen")
    def test_grounded_prompt(self,urlopen):
        import json
        urlopen.return_value.__enter__.return_value.read.return_value=json.dumps(
            {"choices":[{"message":{"content":"Friday [1]"}}]})
        files=[dict(name="schedule",text="OMIT-ME "+("trees and flowers. "*320)+"Project deadline is Friday.")]
        result=self.post("command",private=True,text="When is the project deadline?",attachment=files)
        messages=json.loads(urlopen.call_args.args[0].data)["messages"]
        self.assertIn("Friday",messages[-1]["content"])
        self.assertNotIn("OMIT-ME",messages[-1]["content"])
        self.assertIn("Friday",result["sources"][0]["quote"])
        self.assertNotIn("saved",result)

    @patch("server_model.ready",return_value=True)
    @patch("server_model.generate",return_value="Launch is Friday.")
    def test_server_generation(self,generate,ready):
        result=self.post("command",text="Draft a message",private=True)
        self.assertEqual(result["model"],"SmolLM2 135M")
        self.assertNotIn("saved",result)
        result=self.post("command",text="Launch date?",attachment=[dict(name="plan",text="Launch is Friday.")])
        self.assertEqual(generate.call_args.args[2],result["sources"])
        self.assertIn("[1]",result["text"])

    def test_workspace(self):
        for kind in ("task","note","bookmark"):
            row=self.post("library_save",kind=kind,title="Review",body="Read answer")["items"][0]
            if kind=="task":
                r=self.client.post("/api",headers={"X-NeuralOS":"1"},json=dict(action="library_toggle",kind=kind,id=row["id"])).json
                self.assertTrue(r["result"]["items"][0]["done"])
                self.assertFalse(r["state"]["counts"].get("task"))
            other=app.test_client()
            self.assertEqual(other.post("/api",headers={"X-NeuralOS":"1"},json=dict(action="library_delete",kind=kind,id=row["id"])).status_code,404)
            self.assertEqual(self.post("library_delete",kind=kind,id=row["id"])["items"],[])
    @patch("quick_answers.fetch")
    def test_tools(self,fetch):
        fetch.return_value='{"query":{"pages":{"1":{"index":1,"title":"Gravity","pageid":1,"extract":"A force."}}}}'
        result=self.post("command",text="What is gravity?",web="auto")
        self.assertIn("A force.",result["text"])
        fetch.assert_called_once()
        fetch.reset_mock()
        self.post("command",text="What is gravity?",web="auto",private=True)
        self.post("command",text="Write a short story",web="auto")
        summary=self.post("command",text="Summarize: News from school. Exam on Friday.",web="auto")
        self.assertIn("Friday",summary["text"])
        files=[dict(name="class.txt",text="Class starts at noon. Results on Monday.")]
        self.assertIn("Monday",self.post("command",text="Results?",attachment=files,web="auto")["text"])
        fetch.assert_not_called()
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
