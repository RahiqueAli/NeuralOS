"""Answers that do not need a hosted model."""
import re
from collections import Counter
from urllib.parse import urlencode
import json
from web_answers import fetch
from guardrails import redact


def reply(text, model="NeuralOS"):
    return dict(text=text, chat=True, model=model)


def passages(question, files):
    words = set(re.findall(r"\w{4,}", question.lower()))
    rows = []
    for file in files[:4]:
        for line in re.split(r"(?<=[.!?])\s+|\n+", file["text"][:24000]):
            if line.strip():
                score = len(words.intersection(re.findall(r"\w+", line.lower())))
                rows.append((score, file["name"], line.strip()[:600]))
    rows.sort(key=lambda row: -row[0])
    if not rows:
        return reply("I couldn't find readable text. Try a plain text file.")
    label = "Closest passages" if rows[0][0] else "Opening passages · no exact keyword match"
    best = [row for row in rows if row[0]] or rows
    return reply(label+"\n\n"+"\n\n".join(f"**{name}** — {line}" for _,name,line in best[:3]),"Document search")


def quick(q, p):
    if p.get("attachment"):
        return passages(q,p["attachment"])
    if re.fullmatch(r"(?i)(hi|hello|hey|help|who are you|what can you do)[!.? ]*",q):
        return reply("Hi! I’m NeuralOS. Ask about a topic, check the weather, solve an equation or attach notes. Choose **Qwen** in the model menu for writing and coding.")
    if re.match(r"(?i)^summari[sz]e\s*:",q):
        body=q.split(":",1)[1].strip()
        sentences=re.split(r"(?<=[.!?])\s+|\n+",body)
        tokens=lambda s: re.findall(r"\w{4,}",s.lower())
        weights=Counter(tokens(body))
        def rank(i):
            terms=tokens(sentences[i])
            return sum(weights[t] for t in set(terms))/max(1,len(terms))**0.5
        ids=sorted(range(len(sentences)),key=rank,reverse=True)[:3]
        return reply("\n".join("- "+sentences[i] for i in sorted(ids)) if body else "Paste the text after **Summarize:**","Key sentences")
    if not p.get("web") or p.get("private"):
        return reply("Web lookup is off. Select **Qwen** in the model menu for general questions without web search, or paste notes after **Summarize:**.")
    if p.get("web")=="auto" and (len(q)>200 or "\n" in q or redact(q)!=q or
        re.match(r"(?i)^(write|draft|create|generate|compose|debug|rewrite|translate|code|brainstorm)\b",q)):
        return reply("Choose **Qwen 2.5** from the model menu, then use **Retry** for a generated answer. This prompt was skipped by automatic topic search.")
    term=re.sub(r"(?i)^(?:what (?:is|are)|who (?:is|was)|explain|define|tell me about|how (?:does|do))\s+", "",q).strip(" ?!.")
    term=re.sub(r"(?i)\s+(?:work|in simple terms|in detail)$","",term)
    term=redact(term)[:200]
    params=dict(action="query",generator="search",gsrsearch=term,gsrlimit=4,
                prop="extracts",exintro=1,explaintext=1,exlimit=4,format="json")
    try:
        data=json.loads(fetch("https://en.wikipedia.org/w/api.php?"+urlencode(params)))
        pages=sorted(data.get("query",{}).get("pages",{}).values(),key=lambda x:x["index"])
        for page in pages:
            body=page.get("extract","").strip()
            if not body: continue
            limit={"Brief":320,"Detailed":2400}.get(p.get("style"),1100)
            excerpt=body[:limit]
            if len(body)>limit: excerpt=excerpt.rsplit(" ",1)[0]+"…"
            url="https://en.wikipedia.org/?curid="+str(page["pageid"])
            return reply(f"**Closest reference · {page['title']}**\n\n{excerpt}\n\n[Wikipedia · CC BY-SA]({url})","Reference search")
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return reply("I couldn't verify a matching article. Try a short topic name or choose **Qwen** for an original answer. For example, use Qwen for writing, reasoning and code.")
