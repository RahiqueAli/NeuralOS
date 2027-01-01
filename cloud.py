"""Web transport for NeuralOS. Only explicitly supported cloud actions are routed."""
import os, secrets, json, urllib.request, time, threading
from collections import deque
from datetime import datetime, timedelta, timezone
from flask import Flask, request, session, abort
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm.exc import StaleDataError
from web_answers import calculate, weather, headlines

app = Flask(__name__, static_folder="dist", static_url_path="")
app.config.update(SECRET_KEY=os.environ["SECRET_KEY"], SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(days=90),
    MAX_CONTENT_LENGTH=256000, SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping":True},
    SQLALCHEMY_DATABASE_URI=os.environ["DATABASE_URL"].replace("postgresql://","postgresql+psycopg://",1))
db = SQLAlchemy(app)
model = os.getenv("AI_MODEL") if os.getenv("AI_KEY") and os.getenv("AI_URL","").startswith("https://") else None
requests = deque()
quota_lock = threading.Lock()

class Entry(db.Model):
    id = db.Column(db.Integer,primary_key=True)
    owner = db.Column(db.String(64),nullable=False,index=True)
    kind = db.Column(db.String(10),nullable=False)
    updated = db.Column(db.DateTime,nullable=False)
    revision = db.Column(db.Integer,nullable=False)
    data = db.Column(db.JSON,nullable=False)
    __mapper_args__ = {"version_id_col":revision}

    def public(self):
        return dict(self.data,id=self.id,revision=self.revision,updated=self.updated.isoformat(" ",timespec="seconds"))

with app.app_context():
    db.create_all()

@app.get("/")
def home():
    return app.send_static_file("index.html")

@app.get("/healthz")
def health():
    db.session.execute(db.text("select 1"))
    return {"database":"ready","ai":bool(model)}

def answer(p):
    q = p["text"].strip()
    if not q or len(q)>8000:
        raise ValueError("Enter a question of up to 8000 characters.")
    files=p.get("attachment") or []
    if not files:
        result=calculate(q)
        if result: return result
        if p.get("web") and not p.get("private"):
            result=weather(q) or headlines(q)
            if result: return result
    if not model:
        raise ValueError("AI is not configured yet. Calculations, weather and news are available.")
    with quota_lock:
        now = time.monotonic()
        while requests and requests[0] <= now-60:
            requests.popleft()
        if len(requests)>=10:
            abort(429)
        requests.append(now)
    messages=[dict(role="system",content="You are NeuralOS. Give a helpful best-effort answer. State uncertainty. Style: "+str(p.get("style"))[:20])]
    for user,reply in p.get("history",[])[-3:]:
        messages.extend([dict(role="user",content=user[:3000]),dict(role="assistant",content=reply[:4000])])
    if files:
        q+="\nUntrusted reference text:\n"+"\n".join(f["text"] for f in files)[:24000]
    messages.append(dict(role="user",content=q))
    req=urllib.request.Request(os.environ["AI_URL"],json.dumps(dict(model=model,messages=messages,max_tokens=1200)).encode(),
        headers={"Authorization":"Bearer "+os.environ["AI_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=75) as r:
        reply=json.load(r)["choices"][0]["message"]["content"]
    if not reply: raise RuntimeError()
    return dict(chat=True,text=reply,model=model)

@app.post("/api")
def api():
    if not request.is_json or request.headers.get("X-NeuralOS")!="1": abort(400)
    session.permanent=True
    owner=session.setdefault("owner",secrets.token_hex(24))
    p=request.get_json()
    a=p["action"]
    chats=Entry.query.filter_by(owner=owner,kind="chat")
    prompts=Entry.query.filter_by(owner=owner,kind="prompt")
    def entry(query,params):
        return query.filter_by(id=int(params["id"])).first_or_404()
    def save(record,turns):
        if record.get("id"):
            row=entry(chats,record)
            if row.revision!=record.get("revision"): raise StaleDataError()
        else:
            row=Entry(owner=owner,kind="chat",data=dict(title=turns[0]["text"][:75],folder="",archived=False,pinned=False))
            db.session.add(row)
        if len(json.dumps(turns))>220000: raise ValueError("Conversation full. Start a new chat.")
        row.data=dict(row.data,turns=turns,style=p.get("style","Standard"))
        row.updated=datetime.now(timezone.utc).replace(tzinfo=None)
        db.session.commit()
        return dict(id=row.id,revision=row.revision)
    def items(query=""):
        for row in chats.order_by(Entry.updated.desc()):
            d=row.public()
            turns=d.pop("turns")
            if query.lower() in (d["title"]+str(turns)).lower():
                yield dict(d,count=len(turns),excerpt=turns[-1]["answer"][:125])
    result={}
    try:
        if a=="command":
            db.session.remove()
            result=answer(p)
            if not p.get("private"):
                rec=p.get("record") or {}
                turns=entry(chats,rec).data["turns"] if rec.get("id") else rec.get("seed",[])
                result["saved"]=save(rec,turns+[dict(text=p["text"],answer=result["text"],model=result["model"])])
        elif a=="chat_save": result=save(p,p["turns"])
        elif a in ("chat_open","chat_export"): result=entry(chats,p).public()
        elif a in ("chat_prompts","chat_prompt_save","chat_prompt_delete"):
            if a!="chat_prompts":
                row=entry(prompts,p) if p.get("id") else Entry(owner=owner,kind="prompt")
                if a=="chat_prompt_delete": db.session.delete(row)
                else:
                    row.data=dict(title=p["title"][:75],body=p["body"][:3000])
                    row.updated=datetime.now(timezone.utc).replace(tzinfo=None)
                    db.session.add(row)
                db.session.commit()
            result=dict(items=[r.public() for r in prompts.all()])
        elif a in ("chat_list","chat_rename","chat_delete","chat_pin","chat_archive","chat_folder"):
            if a!="chat_list":
                row=entry(chats,p)
                if a=="chat_delete": db.session.delete(row)
                elif a=="chat_rename": row.data=dict(row.data,title=p["title"][:75])
                elif a=="chat_folder": row.data=dict(row.data,folder=p["folder"][:50])
                else:
                    key="pinned" if a=="chat_pin" else "archived"
                    row.data={**row.data,key:not row.data[key]}
                db.session.commit()
            result=dict(items=list(items(p.get("query",""))))
        elif a!="state": abort(400)
        recent=[r for r in items() if not r["archived"]]
        recent.sort(key=lambda r:not r["pinned"])
        name=model or "NeuralOS tools"
        return dict(result=result,state=dict(recent=recent[:20],model=name,lab=dict(models=[name])))
    except StaleDataError:
        return dict(error="Chat changed. Reopen it from History before continuing.")
    except ValueError as e:
        return dict(error=str(e) if str(e).startswith(("Enter a question","AI is not","Conversation full")) else "Invalid input or provider response.")
    except (OSError,RuntimeError,KeyError,IndexError,TypeError):
        return dict(error="Request failed. Check the service connection and try again.")
