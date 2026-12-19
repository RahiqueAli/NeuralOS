"""Explicit snapshots of typed model exchanges. Never persist executable UI actions."""
import json
import asyncio
import re
from pathlib import Path
from guardrails import filtered, redact
from library import TYPES, extract, plain, chunk_spans


def document_pages(path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import pymupdf
        with pymupdf.open(path) as pdf:
            for page in pdf:
                yield page.number + 1, page.get_text()
    elif suffix == ".docx":
        import docx
        doc = docx.Document(path)
        yield None, "\n".join([p.text for p in doc.paragraphs] +
                                [cell.text for table in doc.tables for row in table.rows for cell in row.cells])
    elif suffix in {".jpg", ".jpeg", ".png"}:
        from PIL import Image
        from screen import recognize
        with Image.open(path) as image:
            yield None, asyncio.run(recognize(image))
    else:
        yield None, path.read_text(encoding="utf-8-sig", errors="replace")


def attach(path):
    path = Path(path)
    if path.suffix.lower() not in TYPES | {".png", ".jpg", ".jpeg"} or not plain(path) or not path.is_file():
        raise ValueError("Choose a local document, PNG or JPEG.")
    if path.stat().st_size > 12_000_000:
        raise ValueError("Choose a file under 12 MB.")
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
    if action == "chat_attach":
        import tkinter as tk
        from tkinter.filedialog import askopenfilename
        window = tk.Tk()
        window.withdraw()
        window.attributes("-topmost", True)
        try:
            path = askopenfilename(parent=window, title="Attach a document to this chat",
                                   filetypes=[("Documents and images", "*.txt *.md *.csv *.pdf *.docx *.png *.jpg *.jpeg")])
        finally:
            window.destroy()
        return attach(path) if path else {}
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
        if action == "chat_pin":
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
