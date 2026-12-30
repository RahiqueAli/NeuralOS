"""Explicit snapshots of typed model exchanges. Never persist executable UI actions."""
import json
import re
from pathlib import Path
from guardrails import filtered, redact
from library import TYPES, document_pages, plain, chunk_spans


def attach(path):
    path = Path(path)
    if path.suffix.lower() not in TYPES | {".png", ".jpg", ".jpeg"} or not plain(path) or not path.is_file():
        raise ValueError("Choose a local document, PNG or JPEG.")
    if path.stat().st_size > 12_000_000:
        raise ValueError("Choose a file under 12 MB.")
    if path.suffix.lower() in {".png", ".jpg", ".jpeg"}:
        import assistant_ai as ai
        if ai.VISION in ai.models():
            from PIL import Image, ImageOps
            import base64, io
            with Image.open(path) as source:
                if source.width * source.height > 40_000_000:
                    raise ValueError("Select an image under 40 megapixels.")
                image = ImageOps.exif_transpose(source)
                image.thumbnail((896,896))
                output = io.BytesIO()
                image.convert("RGB").save(output,format="JPEG",quality=92)
                return {"name":filtered(path.name),"image":base64.b64encode(output.getvalue()).decode("ascii")}
    pages = []
    offsets = []
    start = 0
    for number, text in document_pages(path):
        content = filtered(" ".join(text.split()))
        if content:
            offsets.append([start, number])
            pages.append(content)
            start += len(content) + 1
    body = "\n".join(pages)
    if not body:
        raise ValueError("No readable text. Scanned documents need OCR first.")
    return {"name": filtered(path.name), "body": body, "pages": offsets}


def passages(encoder, attachment, query):
    if isinstance(attachment, list):
        if not 1 <= len(attachment) <= 4:
            raise ValueError("Attach one to four files.")
        # Give every file a place in the context, even if one repeats the search term.
        ranked = [passages(encoder, doc, query) for doc in attachment]
        return [group[i] for i in range(3) for group in ranked if i < len(group)][:4]
    body = filtered(attachment["body"])
    name = filtered(attachment["name"][:250])
    pages = attachment.get("pages") or [[0,None]]
    parts = []
    words = set(re.findall(r"\w+",query.casefold()))
    for i, (offset, number) in enumerate(pages):
        end = pages[i+1][0]-1 if i+1<len(pages) else len(body)
        for start, part in chunk_spans(body[offset:end], size=500, overlap=70):
            overlap = len(words.intersection(re.findall(r"\w+",part.casefold())))
            parts.append((overlap, offset+start, number, part))
    parts.sort(key=lambda x:-x[0])
    parts = parts[:100]
    embeddings = encoder.encode([query] + [part[3] for part in parts])
    scores = embeddings[1:] @ embeddings[0]
    best = sorted(range(len(parts)), key=lambda i: -scores[i])[:3]
    return [{"name":name,"start":parts[i][1],"page":parts[i][2],"quote":parts[i][3]} for i in best]

STYLES = {
    "Standard": "",
    "Brief": "Give the direct answer in at most three short sentences.",
    "Tutor": "Teach step by step in plain language. Work through one concrete example.",
    "Developer": "Give runnable code in a fenced block with its language, then a brief explanation and a test.",
    "Detailed": "Give a thorough structured answer. Explain assumptions, alternatives and key limitations.",
}


def initialize(db):
    db.execute("""create table if not exists conversations(
        id integer primary key autoincrement, title text not null,
        content text not null, style text not null, pinned integer default 0,
        revision integer default 1, updated text default current_timestamp)""")
    columns = {row[1] for row in db.execute("pragma table_info(conversations)")}
    with db:
        if "archived" not in columns:
            db.execute("alter table conversations add column archived integer not null default 0")
        if "folder" not in columns:
            db.execute("alter table conversations add column folder text not null default ''")
        db.execute("""create table if not exists prompts(
            id integer primary key autoincrement, title text not null, body text not null)""")


def recent(db):
    return [dict(row) for row in db.execute("""
        select id,title,pinned from conversations where archived=0
        order by pinned desc, updated desc, id desc limit 40""")]


def record(db, request, reply):
    """Continue one thread. Never turn retrieved files or tool results into history."""
    cursor = request["record"]
    if cursor.get("id") is not None:
        turns = load(db, cursor["id"])["turns"]
    else:
        turns = list(cursor.get("seed", []))
    turns.append(dict(text=request["text"].strip(), answer=reply["text"], model=reply["model"], variants=reply.get("variants")))
    saved = save(db, dict(id=cursor.get("id"), revision=cursor.get("revision"),
                          turns=turns, style=request.get("style", "Standard")))
    return {key:saved[key] for key in ("id", "revision")}


def load(db, chat_id):
    row = db.execute("select * from conversations where id=?", (chat_id,)).fetchone()
    if row is None:
        raise ValueError("This chat has been deleted.")
    item = dict(row)
    item["turns"] = json.loads(item.pop("content"))
    return item


def search(db, query):
    query = query.strip().casefold()
    matches = []
    for row in db.execute("select * from conversations order by pinned desc, updated desc, id desc"):
        item = dict(row)
        turns = json.loads(item.pop("content"))
        sample = turns[-1]["text"]
        if query and query not in item["title"].casefold():
            sample = next((value for turn in turns for value in (turn["text"], turn["answer"])
                           if query in value.casefold()), None)
            if sample is None:
                continue
        start = max(0, sample.casefold().find(query) - 40)
        matches.append(dict(item, excerpt=sample[start:start + 140], count=len(turns)))
    return matches


def save(db, p):
    turns = []
    for turn in p["turns"]:
        turns.append({"text": redact(turn["text"]), "answer": redact(turn["answer"]),
                      "model": turn.get("model", "")})
        if turn.get("variants"):
            turns[-1]["variants"] = [dict(model=redact(v["model"]),text=redact(v["text"]))
                                      for v in turn["variants"][:2]]
    if not turns or p["style"] not in STYLES:
        raise ValueError("Save a conversation with at least one answer.")
    content = json.dumps(turns, ensure_ascii=False)
    chat_id = p.get("id")
    with db:
        if chat_id is None:
            title = " ".join(turns[0]["text"].split())[:75] or "New chat"
            chat_id = db.execute("insert into conversations(title,content,style) values(?,?,?)",
                                 (title, content, p["style"])).lastrowid
        else:
            changed = db.execute("""update conversations set content=?,style=?,updated=current_timestamp,
                                  revision=revision+1 where id=? and revision=?""",
                                 (content, p["style"], chat_id, p["revision"]))
            if not changed.rowcount:
                raise ValueError("Saved chat changed in another window. Save a copy or reopen it.")
    return load(db, chat_id)


def export_markdown(item):
    import tkinter as tk
    from tkinter.filedialog import asksaveasfilename
    window = tk.Tk()
    window.withdraw()
    window.attributes("-topmost", True)
    try:
        path = asksaveasfilename(parent=window, title="Export conversation as Markdown",
                                 initialfile=f"chat-{item['id']}.md", defaultextension=".md",
                                 filetypes=[("Markdown", "*.md")], confirmoverwrite=True)
    finally:
        window.destroy()
    if not path:
        return False
    target = Path(path)
    if target.suffix.lower() != ".md":
        raise ValueError("Choose a Markdown (.md) file.")
    parts = ["# " + item["title"]]
    for turn in item["turns"]:
        parts.extend(["## You", turn["text"], "## NeuralOS", turn["answer"]])
    target.write_text("\n\n".join(parts) + "\n", encoding="utf8")
    return True


def handle(db, p):
    action = p["action"]
    if action in ("chat_prompts", "chat_prompt_save", "chat_prompt_delete"):
        with db:
            if action == "chat_prompt_save":
                title, body = p["title"].strip(), p["body"].strip()
                if not 0 < len(title) <= 75 or not 0 < len(body) <= 3000:
                    raise ValueError("Enter a title and prompt of up to 3,000 characters.")
                if p.get("id") is None:
                    db.execute("insert into prompts(title,body) values(?,?)", (title,body))
                else:
                    db.execute("update prompts set title=?,body=? where id=?", (title,body,p["id"]))
            elif action == "chat_prompt_delete":
                db.execute("delete from prompts where id=?", (p["id"],))
        return {"items":[dict(row) for row in db.execute("select * from prompts order by id desc")]}
    if action == "chat_attach":
        import tkinter as tk
        from tkinter.filedialog import askopenfilenames
        window = tk.Tk()
        window.withdraw()
        window.attributes("-topmost", True)
        try:
            paths = askopenfilenames(parent=window, title="Attach up to four files",
                                   filetypes=[("Documents and images", "*.txt *.md *.csv *.pdf *.docx *.png *.jpg *.jpeg")])
        finally:
            window.destroy()
        if len(paths) > min(4,p.get("remaining",4)):
            raise ValueError("Attach up to four files in total.")
        return {"files":[attach(path) for path in paths]}
    if action == "chat_list":
        return {"items": search(db, p.get("query", ""))}
    if action == "chat_save":
        return save(db, p)
    item = load(db, p["id"])
    if action == "chat_open":
        return item
    if action == "chat_export":
        return {"exported": export_markdown(item)}
    with db:
        if action == "chat_folder":
            folder = " ".join(p["folder"].split())
            if len(folder) > 50:
                raise ValueError("Keep folder names to 50 characters.")
            db.execute("update conversations set folder=? where id=?", (redact(folder), item["id"]))
        elif action == "chat_archive":
            db.execute("update conversations set archived=1-archived where id=?", (item["id"],))
        elif action == "chat_pin":
            db.execute("update conversations set pinned=1-pinned where id=?", (item["id"],))
        elif action == "chat_rename":
            title = redact(p["title"].strip())[:100]
            if not title:
                raise ValueError("Enter a title.")
            db.execute("update conversations set title=? where id=?", (title, item["id"]))
        elif action == "chat_delete":
            db.execute("delete from conversations where id=?", (item["id"],))
        else:
            raise ValueError("Unknown chat action.")
    return {"items": search(db, p.get("query", ""))}
