"""Public search snippets for Assistant questions. No chat history leaves the device."""
from datetime import datetime, timezone, timedelta
import re
import json
import html
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from calculations import calculate
import socket
import ipaddress
import http.client
import ssl
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit
import xml.etree.ElementTree as ET
from guardrails import filtered, unsafe, redact
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def router():
    import numpy as np
    with np.load(Path(__file__).parent / "models" / "live.npz") as data:
        return data["weight"], data["center"]


def auto_search(encoder, question):
    # Only short, standalone public questions are eligible for automatic lookup.
    if (len(question)>320 or "\n" in question or redact(question)!=question
            or re.search(r"(?i)\b(my|mine|our|me|private|confidential|password|attached|account|secret|this file)\b|[@\\]",question)):
        return False
    if needs_live_data(question):
        return True
    weight, center = router()
    return float((encoder.encode([question])[0]-center) @ weight) > 0.5


def weather(question):
    match = re.fullmatch(
        r"(?i)(?:(?:what(?:'s| is)|how(?:'s| is)|show) (?:the )?)?(?:current )?"
        r"(?:weather|temperature) (?:in|for|at) ([^\d?!,]{2,65}?)(?: right now| now| today)?[?!.]*",
        question.strip())
    if not match or re.search(r"(?i)\b(tomorrow|yesterday|week|forecast|tonight|and|or)\b",match[1]):
        return
    city = match[1].strip()
    geo = "https://geocoding-api.open-meteo.com/v1/search?" + urlencode(dict(name=city,count=1,language="en"))
    places = json.loads(fetch(geo)).get("results",[])
    if not places:
        return
    place = places[0]
    url = "https://api.open-meteo.com/v1/forecast?" + urlencode(dict(
        latitude=place["latitude"], longitude=place["longitude"], timezone="auto",
        current="temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m"))
    data = json.loads(fetch(url))
    c = data["current"]
    when = datetime.fromisoformat(c["time"])
    zone = timezone(timedelta(seconds=data["utc_offset_seconds"]))
    age = (datetime.now(zone)-when.replace(tzinfo=zone)).total_seconds()
    if not -1800 < age < 7200:
        return
    name = ", ".join(dict.fromkeys(place[k] for k in ("name","admin1","country") if place.get(k)))
    quote = (f"{name} · {c['temperature_2m']} °C (feels like {c['apparent_temperature']} °C). "
             f"Humidity {c['relative_humidity_2m']}%, wind {c['wind_speed_10m']} km/h. "
             f"Estimate for {when:%d %b %Y, %H:%M} {data['timezone']}.")
    return dict(text=quote+" [1]",model="Open-Meteo",chat=True,
                webSources=[dict(title="Open-Meteo · Current weather",url=url,quote=quote)])


def headlines(question):
    from email.utils import parsedate_to_datetime
    if not re.search(r"(?i)\b(?:news|headlines)\b",question):
        return
    term = re.sub(r"(?i)\b(?:what|is|show|the|today|latest|give|news|headlines|in|about|on|for|breaking)\b",
                  " ", filtered(question)).strip(" ?.!")
    params = dict(hl="en-IN",gl="IN",ceid="IN:en")
    path = "https://news.google.com/rss"
    if term:
        params["q"] = term+" when:2d"
        path += "/search"
    feed = ET.fromstring(fetch(path+"?"+urlencode(params)))
    rows = []
    for item in feed.findall("./channel/item"):
        title = item.findtext("title","")
        url = item.findtext("link","")
        if not title or unsafe(title) or not url.startswith("https://"):
            continue
        stamp = parsedate_to_datetime(item.findtext("pubDate",""))
        if not timedelta(0) <= datetime.now(timezone.utc)-stamp <= timedelta(days=2):
            continue
        rows.append(dict(title=filtered(item.findtext("source") or "Google News"),
                         url=url,quote=filtered(title),published=stamp.astimezone().strftime("%d %b %H:%M")))
        if len(rows)==5:
            break
    if rows:
        return dict(chat=True,model="Google News",webSources=rows,
                    text="Recent headlines\n\n"+"\n\n".join(
                    f"- {row['quote']} [{i}] · {row['published']}" for i,row in enumerate(rows,1)))


def clock_answer(question):
    q = re.sub(r"[’'?!.,]", "", question.lower()).strip()
    q = re.sub(r"^(?:please )?(?:tell me |give me |can you tell me |what is |whats |what )?", "", q)
    if re.fullmatch(r"(?:the )?(?:todays date|date today|current date|day is it(?: today)?|date is it(?: today)?|today date|date|time(?: is it)?(?: now)?|current time)", q):
        now = datetime.now().astimezone()
        text = now.strftime("%I:%M %p %Z") if "time" in q else now.strftime("%A, %d %B %Y")
        return {"text": text, "chat": True, "model": "Device clock"}


def needs_live_data(question):
    if re.match(r"(?:explain|define|how (?:do|does)|why (?:is|are)|what is (?:a|an))\s", question, re.I):
        return False
    return bool(re.search(
        r"\b(?:latest|currently|right now|breaking news|today['’]?s|tomorrow['’]?s|"
        r"weather (?:in|at|for|today|tomorrow|now)|weather[?!.]?$|forecast (?:for|in)|live (?:score|price|results?)|stock price|exchange rate|"
        r"current (?:price|rate|president|prime minister|ceo|score|news|version)|"
        r"(?:news|score|price|rate|happening|playing|won) today)\b", question, re.I))


def supported_reply(reply, sources):
    """Check references and numbers. This does not prove semantic entailment."""
    refs = {int(n) for n in re.findall(r"\[(\d{1,5})\]", reply)}
    if not refs or min(refs) < 1 or max(refs) > len(sources):
        return False
    evidence = " ".join(sources[i-1]["quote"] for i in refs)
    body = re.sub(r"\[\d+\]", "", reply)
    def numbers(s):
        return set(re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)))
    return numbers(body) <= numbers(evidence) and not re.search(r"https?://", body, re.I)


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "NeuralOS/1.0 (desktop reference assistant)"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.read(512000)


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paragraphs = []
        self.current = None
        self.date = ""

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "p":
            self.current = []
        if tag == "meta" and attr.get("property") == "article:published_time":
            self.date = (attr.get("content") or "")[:10]

    def handle_data(self, text):
        if self.current is not None:
            self.current.append(text)

    def handle_endtag(self, tag):
        if tag == "p" and self.current is not None:
            self.paragraphs.append(" ".join("".join(self.current).split()))
            self.current = None


def read_article(url, query):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.username or parts.port not in (None,443):
        return None
    host = parts.hostname
    address = socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)[0][4][0]
    if not ipaddress.ip_address(address).is_global:
        return None
    conn = http.client.HTTPSConnection(host, timeout=4)
    try:
        # Pin the checked address while authenticating the original hostname.
        with socket.create_connection((address,443),timeout=4) as raw:
            conn.sock = ssl.create_default_context().wrap_socket(raw,server_hostname=host)
            conn.request("GET", (parts.path or "/") + ("?"+parts.query if parts.query else ""),
                         headers={"User-Agent":"NeuralOS/1.0","Accept-Encoding":"identity"})
            response = conn.getresponse()
            if response.status != 200 or "html" not in response.getheader("Content-Type",""):
                return None
            article = Article()
            article.feed(response.read(500000).decode("utf8","replace"))
    finally:
        conn.close()
    terms = set(re.findall(r"\w{3,}",query.casefold())) - {"what","the","are","who","how","tell","does"}
    choices = [(len(terms.intersection(re.findall(r"\w+",p.casefold()))),p) for p in article.paragraphs
               if len(p)>40 and not unsafe(p)]
    if choices:
        overlap, paragraph = max(choices,key=lambda x:x[0])
        if overlap:
            return filtered(paragraph[:900]), article.date


def search(question, retry=False):
    query = filtered(question)[:500]
    if retry:
        query = re.sub(r"(?i)^(?:please |tell me |what (?:is|are) |who (?:is|was) |explain )+", "", query).strip(" ?!")
        query += " official source"
    sources = []
    try:
        xml = ET.fromstring(fetch("https://www.bing.com/search?" + urlencode({"format":"rss","q":query})))
        for item in xml.findall("./channel/item"):
            url = item.findtext("link", "")
            text = html.unescape(re.sub(r"<[^>]+>", " ", item.findtext("description", ""))).strip()
            if urlsplit(url).scheme in ("https","http") and text and not unsafe(text):
                sources.append({"url":url, "title":filtered(item.findtext("title") or urlsplit(url).hostname),
                                "quote":filtered(text[:700])})
            if len(sources) == 4:
                break
    except (OSError, ValueError, ET.ParseError, http.client.HTTPException):
        pass
    def enrich(source):
        try:
            content = read_article(source["url"], query)
        except (OSError,ValueError,http.client.HTTPException, UnicodeError):
            content = None
        if content:
            source["quote"],source["published"] = content
            source["read"] = True
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(enrich, sources))
    sources = [source for source in sources if source.get("read")]
    if not sources and not needs_live_data(question):
        term = re.sub(r"(?i)^(?:what (?:is|are)|who (?:is|was)|explain|define)\s+", "", query).strip(" ?.!")
        params = dict(action="query", generator="search", gsrsearch=term, gsrlimit=2,
                      prop="extracts", exintro=1, explaintext=1, exsentences=3, format="json")
        try:
            pages = json.loads(fetch("https://en.wikipedia.org/w/api.php?" + urlencode(params)))
            for page in pages.get("query", {}).get("pages", {}).values():
                excerpt = page.get("extract", "")
                if excerpt and not unsafe(excerpt):
                    sources.append(dict(read=True,url="https://en.wikipedia.org/?curid="+str(page["pageid"]),
                                        title=filtered(page["title"]), quote=filtered(excerpt[:700])))
        except (ValueError, OSError, http.client.HTTPException, KeyError, TypeError):
            pass
    if not sources:
        raise ValueError("Web lookup returned no usable sources. Check your connection or switch off Web to ask the local model.")
    return sources
