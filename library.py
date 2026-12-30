"""Document index and preview-only plans. Only the chosen folder is scanned."""

import asyncio
import os
import re
import stat
from pathlib import Path

TYPES = {".txt", ".md", ".csv", ".docx", ".pdf"}
CATEGORIES = {
    "Finance": "Money, household budget, bills, invoices, receipts and expenses",
    "Travel": "Travel, tourism, trips, hotel bookings, vacation itinerary",
    "Work": "Business reports, team meeting notes, project planning and tasks",
    "Health": "Health, exercise, fitness, gym workout and wellness",
    "Recipes": "Food, recipes, ingredients, cooking and meals",
    "Study": "Education, exam preparation, homework, coursework, learning and study notes",
}


def plain(path):
    # Do not traverse junctions, symlinks or online-only placeholders.
    try:
        s = path.lstat()
        hidden_link_or_offline = 0x2 | 0x400 | 0x1000
        return not (
            stat.S_ISLNK(s.st_mode)
            or getattr(s, "st_file_attributes", 0) & hidden_link_or_offline
        )
    except OSError:
        return False


def fingerprint(path):
    s = path.stat()
    return f"{s.st_size}:{s.st_mtime_ns}:{s.st_ino}"


def chunk_spans(body, strategy="fixed", size=800, overlap=80):
    """Offsets use the whitespace-normalized text returned by extract."""
    if not 0 <= overlap < size:
        raise ValueError("Overlap must be smaller than the chunk.")
    if strategy == "fixed":
        for start in range(0, max(1, len(body)), size - overlap):
            yield start, body[start:start + size]
        return
    if strategy != "sentence":
        raise ValueError("Unknown chunk strategy.")
    boundaries = [m.end() for m in re.finditer(r"(?<=[.!?।])\s+", body)]
    start = 0
    while len(body) - start > size:
        end = max((b for b in boundaries if start < b <= start + size), default=None)
        yield start, body[start:end or start + size]
        start = end or start + size - overlap
    yield start, body[start:]


def document_pages(path, page_limit=None):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import pymupdf
        with pymupdf.open(path) as pdf:
            for page in pdf:
                if page_limit and page.number >= page_limit:
                    break
                text = page.get_text()
                if not text.strip() and page.get_images():
                    from PIL import Image
                    from screen import recognize
                    scale = min(2.5, 2400 / max(page.rect.width, page.rect.height, 1))
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB)
                    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    text = asyncio.run(recognize(image))
                yield page.number + 1, text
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


INDEX_LIMIT = 36000
PAGE_LIMIT = 60


def extract(path, limit=INDEX_LIMIT):
    pieces = []
    count = 0
    for _, text in document_pages(path, PAGE_LIMIT):
        part = " ".join(text.replace("\0", " ").split())
        if part:
            pieces.append(part)
            count += len(part) + 1
            if count >= limit:
                break
    return " ".join(pieces)[:limit]


class Library:
    def __init__(self, db, encoder, example):
        self.db, self.encoder, self.example = db, encoder, example
        self.plan = []
        self.categories = encoder.encode(list(CATEGORIES.values()))
        self.db.executescript("""
        create table if not exists folder(path text);
        create table if not exists index_format(version integer);
        create table if not exists chunks(path text, stamp text, body text, vec blob);
        create table if not exists moves(root text, src text, dst text, stamp text);
        """)
        row = db.execute("select path from folder").fetchone()
        self.root = Path(row[0]) if row else example
        self.notice = ""
        if not row:
            self.scan(example)

    def check(self, rel):
        path = self.root / rel
        if (
            not self.root.is_dir()
            or not plain(self.root)
            or self.root.resolve() != self.root
            or not path.resolve().is_relative_to(self.root)
            or ".." in Path(rel).parts
            or Path(rel).is_absolute()
            or path.suffix.lower() not in TYPES
        ):
            raise ValueError("This file is outside the selected folder.")
        for part in [path, *path.parents]:
            if part == self.root:
                break
            if part.exists() and not plain(part):
                raise ValueError("Linked or hidden files are skipped.")
        return path

    def scan(self, root):
        if str(root).startswith("\\\\") or not root.is_dir() or not plain(root):
            raise ValueError(
                "Select a local folder that is available on this computer."
            )
        root = root.resolve()
        if root == Path(root.anchor):
            raise ValueError("Choose a smaller folder, not a whole drive.")
        changed, seen, skipped, limited = [], set(), 0, False
        known = (
            {r[0]: r[1] for r in self.db.execute("select path,stamp from chunks")}
            if root == self.root and self.db.execute("select 1 from index_format where version=2").fetchone()
            else {}
        )
        for folder, dirs, files in os.walk(root):
            base = Path(folder)
            dirs[:] = sorted(
                d
                for d in dirs
                if not d.startswith(".")
                and d.lower()
                not in {"node_modules", "runtime", "target", "__pycache__", ".git"}
                and plain(base / d)
            )
            if len(base.relative_to(root).parts) >= 4:
                dirs.clear()
            for name in sorted(files):
                path = base / name
                if path.suffix.lower() not in TYPES or name.startswith((".", "~")):
                    continue
                if len(seen) >= 200:
                    limited = True
                    break
                try:
                    if not plain(path) or path.stat().st_size > 12_000_000:
                        skipped += 1
                        continue
                    rel = str(path.relative_to(root))
                    stamp = fingerprint(path)
                    if known.get(rel) != stamp:
                        body = extract(path)
                        if not body:
                            skipped += 1
                            continue
                        changed.extend((rel, stamp, part) for _, part in chunk_spans(body))
                    seen.add(rel)
                except Exception:  # noqa: BLE001 - isolate malformed files across document parsers.
                    skipped += 1
            if limited:
                break
        embeddings = self.encoder.encode(
            [Path(k).stem + " " + b for k, _, b in changed]
        )
        with self.db:
            self.db.execute("delete from folder")
            self.db.execute("insert into folder values(?)", (str(root),))
            self.db.execute("delete from index_format")
            self.db.execute("insert into index_format values(2)")
            if root != self.root or not known:
                self.db.execute("delete from chunks")
            else:
                drop = (set(known) - seen) | {c[0] for c in changed}
                self.db.executemany(
                    "delete from chunks where path=?", [(k,) for k in drop]
                )
            self.db.executemany(
                "insert into chunks values(?,?,?,?)",
                [(*c, v.tobytes()) for c, v in zip(changed, embeddings)],
            )
        self.root, self.plan = root, []
        self.notice = (
            f"Skipped {skipped} unreadable or oversized files. " if skipped else ""
        ) + ("Showing the first 200 documents." if limited else "")
        return f"Indexed {len(seen)} documents."

    def files(self):
        return [
            r[0]
            for r in self.db.execute(
                "select distinct path from chunks order by path collate nocase"
            )
        ]

    def search(self, query):
        from vectors import np

        rows = self.db.execute("select * from chunks").fetchall()
        matches = {}
        # A short query can be more similar to a topic than a long passage.
        topic = None
        if len(query.split()) <= 3:
            affinity = self.categories @ self.encoder.encode([query])[0]
            if affinity.max() > 0.28:
                topic = self.categories[int(affinity.argmax())]
        for score, row in self.encoder.rank(query, rows):
            name = row["path"]
            exact = query.casefold() in (name + " " + row["body"]).casefold()
            best = float(score) + (0.55 if exact else 0)
            if topic is not None and score > 0.11:
                related = float(topic @ np.frombuffer(row["vec"], np.float32))
                best += max(0.0, related - 0.19) * 0.85
            if best >= 0.21 and best > matches.get(name, {}).get("rank", 0):
                matches[name] = {
                    "path": name,
                    "excerpt": row["body"][max(0, row["body"].casefold().find(query.casefold()) - 80):][:240],
                    "rank": best,
                }
        return sorted(matches.values(), key=lambda item: -item["rank"])[:6]

    def prepare(self, undo=False):
        self.plan = []
        if undo:
            self.plan = [
                {"src": r[0], "dst": r[1], "stamp": r[2]}
                for r in self.db.execute(
                    "select dst,src,stamp from moves where root=?", (str(self.root),)
                )
            ]
        else:
            from vectors import np

            categories = self.categories
            seen = set()
            for row in self.db.execute("select * from chunks"):
                name = row["path"]
                if name in seen or Path(name).parent != Path("."):
                    continue
                seen.add(name)
                scores = categories @ np.frombuffer(row["vec"], np.float32)
                if scores.max() < 0.24:
                    continue
                target = Path(list(CATEGORIES)[int(scores.argmax())]) / name
                if os.path.lexists(self.root / target):
                    continue
                self.plan.append(
                    {"src": name, "dst": str(target), "stamp": row["stamp"]}
                )
        self.undo = undo
        return self.plan

    def apply(self, selection):
        entries = [m for m in self.plan if m["src"] in selection]
        if not entries:
            raise ValueError("Preview the moves again before applying.")
        for entry in entries:
            src, dst = self.check(entry["src"]), self.check(entry["dst"])
            if (
                not src.is_file()
                or fingerprint(src) != entry["stamp"]
                or os.path.lexists(dst)
                or dst.parent.exists()
                and not dst.parent.is_dir()
            ):
                raise ValueError(
                    "Files changed or a destination exists. Refresh and preview again."
                )
        done = 0
        for entry in entries:
            src, dst = self.check(entry["src"]), self.check(entry["dst"])
            dst.parent.mkdir(exist_ok=True)
            if os.path.lexists(dst):
                raise ValueError("Destination exists. Refresh and preview again.")
            src.rename(dst)  # Windows refuses an existing destination.
            with self.db:
                if self.undo:
                    self.db.execute(
                        "delete from moves where root=? and dst=? and stamp=?",
                        (str(self.root), entry["src"], entry["stamp"]),
                    )
                else:
                    if done == 0:
                        self.db.execute(
                            "delete from moves where root=?", (str(self.root),)
                        )
                    self.db.execute(
                        "insert into moves values(?,?,?,?)",
                        (str(self.root), entry["src"], entry["dst"], fingerprint(dst)),
                    )
            done += 1
        self.scan(self.root)
        return f"Moved {done} file{'s' if done != 1 else ''}."
