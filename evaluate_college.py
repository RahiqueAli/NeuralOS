"""Synthetic college benchmark. Keep answers and documents separate from training."""
import sqlite3
import time
import statistics
from pathlib import Path
from vectors import Encoder
from college import initialize, answer, research
from library import chunk_spans

CASES = """
Calculus|The calculus exam is on 12 March in Hall A.|When is the calculus exam?|Calculus paper kab hai?|12 March
Physics|Physics practicals start at 9 AM in Lab B.|Where are physics practicals?|When do physics practicals start?|Lab B
Library|Library loans last 14 days for undergraduates.|How long are undergraduate library loans?|Library books kitne din milte hain?|14 days
Registration|Registration closes on 8 June.|What is the registration deadline?|Registration कब बंद होगा?|8 June
Chemistry|The chemistry test carries 60 marks.|How many marks is the chemistry test?|Chemistry পরীক্ষা কত নম্বরের?|60 marks
Attendance|Minimum attendance is 75 percent for all courses.|What attendance is required?|Attendance kitni chahiye?|75 percent
Scholarship|The scholarship application requires an income certificate.|Which certificate is needed for a scholarship?|What should I attach for the scholarship?|income certificate
Networks|The networks syllabus includes TCP and routing.|What topics are in networks?|Networks syllabus mein kya hai?|TCP
Hostel|The hostel deposit is Rs 3500.|What is the hostel deposit?|Hostel deposit কত?|3500
Economics|The economics paper has five compulsory questions.|How many questions are compulsory in economics?|Economics compulsory question count?|five
Projects|Submit projects to Room 21 by Friday.|Where do I submit projects?|Which room collects projects?|Room 21
History|Last year's history paper asked about the Salt March.|What was asked in history last year?|Which event appeared in the previous history paper?|Salt March
Clubs|The chess club meets on Thursdays.|When does chess club meet?|Chess club ka din kya hai?|Thursdays
Tuition|Annual tuition fees are Rs 24000.|How much is annual tuition?|सालाना tuition फीस कितनी है?|24000
Transport|Campus buses depart at 5 PM.|When do campus buses leave?|Campus bus kab nikalti hai?|5 PM
Java|The Java assignment deadline is 3 April.|When is the Java assignment due?|Java assignment শেষ তারিখ কবে?|3 April
Biology|Biology lab requires safety glasses.|What should I bring to biology lab?|What eyewear is required in biology?|safety glasses
Admissions|Admissions interviews take place online.|Where are admissions interviews held?|What is the interview mode for admissions?|online
Results|Results will be released on 4 July.|When are results due?|Result kab aayega?|4 July
English|The English exam lasts two hours.|How long is the English exam?|English exam duration?|two hours
""".strip().splitlines()
UNKNOWN = [
    "Who teaches calculus?", "What is the hostel curfew?", "What is the library fine?",
    "How many marks is Java worth?", "Who drives the campus bus?", "Is there a swimming pool?",
    "What is the biology exam date?", "Who won the chess tournament?", "What is the dean's email?",
    "How much is the scholarship worth?"
]


def retrieval_report():
    encoder = Encoder()
    documents = {}
    tests = []
    for index, case in enumerate(CASES):
        _, sentence, first, second, expected = case.split("|")
        path = f"bulletin-{index // 5}.txt"
        documents[path] = (documents.get(path, "") + " " + sentence).strip()
        tests.extend((q, path, expected) for q in (first, second))
    for strategy in ("fixed", "sentence"):
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        initialize(db)
        db.execute("create table chunks(path, body, vec, start)")
        for path, body in documents.items():
            for start, part in chunk_spans(body, strategy, 110, 20):
                vec = encoder.encode([Path(path).stem + " " + part])[0]
                db.execute("insert into chunks values(?,?,?,?)", (path, part, vec.tobytes(), start))
        for rerank in (False, "vector", True):
            hits = verified = returned = 0
            for question, source, expected in tests:
                choices = research(db, encoder, question, rerank)
                if choices:
                    _, path, sentence, _, start = choices[0]
                    returned += 1
                    verified += documents[path][start:start + len(sentence)] == sentence
                    hits += path == source and expected in sentence
            print(strategy, "rerank", rerank, f"hit@1 {hits}/{len(tests)} audit {verified}/{returned}", flush=True)
        db.close()


def run():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    initialize(db)
    db.execute("create table chunks(path, body, vec)")
    encoder = Encoder()
    tests = []
    for case in CASES:
        name, body, first, second, expected = case.split("|")
        path = name + ".txt"
        vector = encoder.encode([name + " " + body])[0]
        db.execute("insert into chunks values(?,?,?)", (path, body, vector.tobytes()))
        tests.extend((question, path, expected) for question in (first, second))
    tests.extend((question, None, "") for question in UNKNOWN)
    for prompt in (0, 1):
        elapsed = []
        correct = unsupported = 0
        for question, path, expected in tests:
            start = time.perf_counter()
            result = answer(db, encoder, question, prompt)
            elapsed.append(time.perf_counter() - start)
            ok = result.get("source") == path and expected in result["text"]
            correct += ok
            unsupported += not ok and result["outcome"] == "answered"
            if not ok:
                print(question, result["text"], flush=True)
        print(f"Prompt {prompt}: accuracy {correct/len(tests):.0%}, unsupported answers/all {unsupported/len(tests):.0%}, mean {statistics.mean(elapsed):.2f}s", flush=True)


if __name__ == "__main__":
    import sys
    if "--retrieval" in sys.argv:
        retrieval_report()
    else:
        run()
