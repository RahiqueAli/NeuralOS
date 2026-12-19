"""Train a rank-eight LoRA update to the frozen MiniLM retrieval projection."""
from vectors import Encoder, np
from pathlib import Path

PAIRS = """
When do I sit the test?|The examination starts on Monday.
Paper kab hai?|The exam date is Friday.
परीक्षा कब है|The exam timetable lists Thursday.
পরীক্ষা কবে|The examination is next week.
Fees kitni hai?|Tuition costs 4000 rupees.
ফি কত|Registration fees are Rs 200.
कितनी फीस है|The fee is 800 INR.
Which chapters should I study?|The syllabus covers waves and optics.
Syllabus mein kya hai?|Course topics include probability.
Where is the practical?|The laboratory venue is room 15.
How much attendance do I need?|Minimum attendance is seventy percent.
What is the last day to apply?|The application deadline is tomorrow.
Can I borrow books?|The library lending period is ten days.
What did they ask last year?|Previous paper question one concerns matrices.
When is the homework due?|Assignment submission closes in June.
How many points is the paper worth?|The test carries fifty marks.
""".strip().splitlines()


def train():
    questions, passages = zip(*(pair.split("|") for pair in PAIRS))
    encoder = Encoder()
    queries = encoder.encode(list(questions))
    documents = encoder.encode(list(passages))
    a = np.random.default_rng(5).normal(0, .04, (384, 8))
    b = np.zeros((8, 384))
    for _ in range(120):
        logits = (queries + queries @ a @ b) @ documents.T * 12
        probs = np.exp(logits - logits.max(axis=1, keepdims=True))
        probs /= probs.sum(axis=1, keepdims=True)
        gradient = queries.T @ (probs - np.eye(len(queries))) @ documents * 12 / len(queries)
        a, b = a - .25 * gradient @ b.T, b - .25 * a.T @ gradient
    print("Training cross entropy", -np.log(probs.diagonal()).mean())
    np.savez(Path(__file__).with_name("models") / "college.npz", a=a, b=b)


if __name__ == "__main__":
    train()
