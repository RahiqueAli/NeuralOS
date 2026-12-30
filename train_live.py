"""Train and evaluate the web-routing classifier on synthetic, non-user requests."""
from pathlib import Path
from vectors import Encoder, np

CURRENT = """
Is it raining in Delhi?
Will it snow tomorrow in Boston?
What's the temperature in London?
How hot is Chennai now?
Is the bridge closed today?
What's happening around the world?
Which team is winning the game?
What's the final cricket result tonight?
Who won the match yesterday?
Show the newest football standings
Which films are playing in theaters this week?
What's on at the cinema tonight?
Did the new iPhone launch yet?
What just happened in technology?
Who is leading the election?
Who is the president of France now?
What version of Python was just released?
Is the train running on time?
Are flights delayed at Heathrow?
Which stores are open now?
What's trending in India?
How much is a dollar worth in rupees?
What is the price of gold in Mumbai?
How is the market doing this morning?
How much is bitcoin trading for?
Which company leads the market this quarter?
New developments in AI this month
What's in today's headlines?
Has the conference started yet?
Is the service down right now?
What are this week's new releases?
When is the next space launch?
Aaj ka mausam kaisa hai
India ka match ka score kya hai
आज का मौसम कैसा है
আজকের খবর কি
""".strip().splitlines()

STABLE = """
Explain how weather works
What makes snow white?
What is climate change?
Describe the seasons in India
Explain how a stock market works
Write a function that converts currencies
How do elections work?
What is the capital of France?
What is the tallest mountain?
Why is the sky blue?
Explain the rules of cricket
Tell me about the invention of football
Who won the world cup in 1998?
How do airplanes fly?
What are good movies for a family?
Write a poem about winter
Teach me Python
Explain machine learning
Compare Java and Python
Read this document
Summarize my messages
What's in my calendar today?
Help me plan my day
Write a letter to my friend
What should I learn next?
Tell me a joke
Hello how are you?
What did I ask earlier?
How do I edit photos?
Calculate 21 percent of 90
Why is gold used in electronics?
What is a computer server?
How do I get to the settings?
Mujhe maths samjhao
भारत की राजधानी क्या है
বাংলা ভাষায় লিখুন
""".strip().splitlines()

CHECK = [
    ("Is it currently sunny in Kolkata?",1), ("Who won last night's basketball game?",1),
    ("Are there any delays at Gatwick?",1), ("How many yen does a euro buy?",1),
    ("Which songs are topping the charts this week?",1), ("Is the metro open this evening?",1),
    ("What's going on in the news?",1), ("Has the next Android update arrived yet?",1),
    ("How does rain form?",0), ("Give me a SQL exercise",0), ("What is inflation?",0),
    ("Explain the history of tennis",0), ("How can I study for exams?",0),
    ("Write a story set on the moon",0), ("What is photosynthesis?",0), ("What is my name?",0)
]

if __name__ == "__main__":
    encoder = Encoder()
    x = encoder.encode(CURRENT + STABLE).astype(float)
    y = np.array([1]*len(CURRENT)+[0]*len(STABLE))
    w = np.zeros(x.shape[1])
    center = x.mean(axis=0)
    x -= center
    for _ in range(500):
        prob = 1 / (1 + np.exp(-(x @ w)))
        w -= 4 * (x.T @ (prob-y) / len(y) + .002*w)
    t = encoder.encode([q for q,_ in CHECK])
    scores = (t-center) @ w
    for (q,label),score in zip(CHECK,scores):
        print(round(score,2),label,q)
    print("Correct:",sum((scores>0.5)==[y for _,y in CHECK]),"/",len(CHECK))
    np.savez(Path(__file__).parent/"models"/"live.npz", weight=w, center=center)
