"""Public search snippets for Assistant questions. No chat history leaves the device."""
from datetime import datetime
import re
import json
import html
import urllib.request
import ast
import operator
import socket
import ipaddress
import http.client
import ssl
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit
import xml.etree.ElementTree as ET
from guardrails import filtered, unsafe


def clock_answer(question):
    q = re.sub(r"[’'?!.,]", "", question.lower()).strip()
    q = re.sub(r"^(?:please )?(?:tell me |give me |can you tell me |what is |whats |what )?", "", q)
    if re.fullmatch(r"(?:the )?(?:todays date|date today|current date|day is it(?: today)?|date is it(?: today)?|today date|date|time(?: is it)?(?: now)?|current time)", q):
        now = datetime.now().astimezone()
        text = now.strftime("%I:%M %p %Z") if "time" in q else now.strftime("%A, %d %B %Y")
        return {"text": text, "chat": True, "model": "Device clock"}


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "NeuralOS/1.0 (desktop reference assistant)"})
    with urllib.request.urlopen(request, timeout=8) as response:
        return response.read(512000)


def calculate(question):
    expression = re.sub(r"(?i)^(?:what(?:'s| is)|calculate|evaluate)\s+", "", question.strip()).rstrip("?").strip()
    expression = expression.replace("×","*").replace("÷","/").replace("^","**")
    if len(expression)>120 or not re.fullmatch(r"[0-9+*/%(). \-]+",expression):
        return None
    operations = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul,
                  ast.Div:operator.truediv, ast.Pow:operator.pow, ast.Mod:operator.mod}
    def value(node):
        if isinstance(node,ast.Constant) and type(node.value) in (float,int):
            result = node.value
        elif isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):
            result = value(node.operand) * (-1 if isinstance(node.op,ast.USub) else 1)
        elif isinstance(node,ast.BinOp) and type(node.op) in operations:
            a,b = value(node.left),value(node.right)
            if isinstance(node.op,ast.Pow) and abs(b)>100:
                raise ValueError("Exponent exceeds calculator limit.")
            result = operations[type(node.op)](a,b)
        else:
            raise ValueError("Unsupported arithmetic expression.")
        if isinstance(result,complex) or abs(result)>1e100:
            raise ValueError("Result exceeds calculator limit.")
        return result
    try:
        result = value(ast.parse(expression,mode="eval").body)
    except SyntaxError:
        return None
    except ArithmeticError as exc:
        raise ValueError("Arithmetic error: " + str(exc)) from exc
    return dict(text=str(result),chat=True,model="Calculator")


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
    except (OSError, ValueError, ET.ParseError):
        pass
    for source in sources:
        try:
            content = read_article(source["url"], query)
        except (OSError,ValueError,http.client.HTTPException):
            content = None
        if content:
            source["quote"],source["published"] = content
            source["read"] = True
    sources = [source for source in sources if source.get("read")]
    if not sources:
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
        except (ValueError, OSError):
            pass
    if not sources:
        raise ValueError("Web lookup returned no usable sources. Check your connection or switch off Web to ask the local model.")
    return sources
