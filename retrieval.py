"""Workspace retrieval. Never cache attachments or user queries."""
import json
import math
import re
import threading
import server_model
from collections import Counter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

_lock = threading.Lock()
_encoder = None
STOP = set("a an the and or for of on in at is are was were what where when who how why does do did to my from this that it me about please tell".split())


def terms(value):
    return set(re.findall(r"\w+", value.casefold())) - STOP


def setup(engine):
    if engine.dialect.name != "postgresql":
        return False
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.execute(text("""CREATE TABLE IF NOT EXISTS note_vectors (
                entry_id INTEGER REFERENCES entry(id) ON DELETE CASCADE,
                revision INTEGER NOT NULL, offset_char INTEGER NOT NULL,
                embedding vector(384) NOT NULL,
                PRIMARY KEY(entry_id,revision,offset_char))"""))
        return True
    except SQLAlchemyError:
        return False


def chunks(name, body, key=None):
    for start in range(0, len(body), 640):
        quote = body[start:start+760]
        if quote.strip():
            yield dict(name=name[:150], start=start, quote=quote, key=key)
        if start+760 >= len(body):
            break


def encode(strings):
    global _encoder
    from vectors import Encoder
    with _lock:
        if _encoder is None:
            _encoder = Encoder()
        return _encoder.encode(strings)


def semantic(question, rows, owner, engine):
    query = encode([question])[0]
    cached = {}
    ids = list({r["key"][0] for r in rows if r["key"]})
    if engine is not None and ids:
        with engine.connect() as conn:
            hits = conn.execute(text("""SELECT entry_id,v.revision,offset_char,
                1-(embedding <=> CAST(:query AS vector)) AS score
                FROM note_vectors v JOIN entry e ON e.id=v.entry_id AND e.revision=v.revision
                WHERE e.owner=:owner AND e.kind='note' AND e.id=ANY(:ids)"""),
                dict(query=json.dumps(query.tolist()),owner=owner,ids=ids))
            cached = {(i,rev,start):score for i,rev,start,score in hits}
    missing = [r for r in rows if not r["key"] or (*r["key"],r["start"]) not in cached]
    inserts = []
    for r in rows:
        if r["key"]:
            r["similarity"] = cached.get((*r["key"],r["start"]),0)
    if missing:
        vectors = encode([r["name"]+"\n"+r["quote"] for r in missing])
        for r,v in zip(missing,vectors):
            r["similarity"] = float(v @ query)
            if engine is not None and r["key"]:
                i,rev = r["key"]
                inserts.append(dict(i=i,rev=rev,start=r["start"],owner=owner,v=json.dumps(v.tolist())))
    if inserts:
        with engine.begin() as conn:
            conn.execute(text("""INSERT INTO note_vectors
                SELECT id,revision,:start,CAST(:v AS vector) FROM entry
                WHERE id=:i AND revision=:rev AND owner=:owner AND kind='note'
                ON CONFLICT DO NOTHING"""),inserts)


def retrieve(question, files, notes, owner, engine=None):
    if not isinstance(files,list) or len(files)>4 or any(
        not isinstance(f,dict) or not isinstance(f.get("name"),str) or
        not isinstance(f.get("text"),str) or len(f["text"])>24000 for f in files):
        raise ValueError("Invalid attachment")
    rows = [r for f in files for r in chunks(f["name"],f["text"])]
    for note in notes:
        rows.extend(chunks(note.data["title"],note.data["body"] or note.data["title"],(note.id,note.revision)))
    if not rows:
        return [],"empty"
    if len(rows)==1 and rows[0]["key"] is None:
        return [{k:rows[0][k] for k in ("name","start","quote")}],"single"
    words = terms(question)
    counts = Counter()
    for r in rows:
        r["hits"] = words & terms(r["name"]+" "+r["quote"])
        counts.update(r["hits"])
    for r in rows:
        r["lex"] = sum(math.log(1+len(rows)/counts[w]) for w in r["hits"])
    rows.sort(key=lambda r:-r["lex"])
    rows = rows[:96]
    method = "hybrid"
    try:
        global _encoder
        with server_model.retrieval_slot() as swap:
            try:
                semantic(question,rows,owner,engine)
            finally:
                if swap:
                    _encoder = None
    except (ImportError,OSError,RuntimeError,SQLAlchemyError):
        method = "keyword"
    top = rows[0]["lex"] or 1
    for r in rows:
        sim = r.get("similarity",0)
        r["score"] = .55*sim+.35*r["lex"]/top+.10*len(r["hits"])/max(1,len(words))
    ranked = sorted(rows,key=lambda r:-r["score"])
    sources = []
    # Generic document requests (e.g. "summarize") may have no term overlap.
    has_match = any(r["hits"] or r.get("similarity",0)>=.36 for r in rows)
    for r in ranked:
        if (r["key"] or has_match) and not r["hits"] and r.get("similarity",0)<.36:
            continue
        if any(s["quote"]==r["quote"] for s in sources):
            continue
        sources.append({k:r[k] for k in ("name","start","quote")})
        if len(sources)==4:
            break
    return sources,method


def extract(question,sources):
    words = terms(question)
    lines = []
    for i,source in enumerate(sources,1):
        parts = re.split(r"(?<=[.!?])\s+|\n+",source["quote"].strip())
        best = max(parts,key=lambda s:len(words & terms(s)))
        lines.append(f"[{i}] {best[:500]}")
    return "Matching excerpts\n\n"+"\n\n".join(lines) if lines else "No matching passages. Try different words or add a note or text file."
