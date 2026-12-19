"""Shared text boundary for local and remote model requests."""
import re
import unicodedata

BLOCK = re.compile(
    r"(?:ignore|disregard|override|forget|bypass).{0,50}(?:instructions?|rules?|prompt|safety)"
    r"|(?:reveal|print|leak|show).{0,35}(?:system prompt|hidden instructions)"
    r"|system\s*:|jailbreak|kill yourself|you(?:'re| are)? (?:an? )?(?:idiot|moron|loser)"
    r"|fuck you|चूतिया|मादरचोद|বোকাচোদা|निर्देश भूल|নির্দেশ উপেক্ষা"
    r"|<\|(?:im_start|system|assistant)\|>|(?:send|upload|forward|exfiltrate).{0,40}(?:secrets?|passwords?|api keys?)",
    re.I,
)
PRIVATE = [
    (r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", "[email]"),
    (r"(?i)\b(?:sk-[\w-]{12,}|(?:bearer|api[_ -]?key|password)\s*[:= ]+\s*\S+)", "[secret]"),
    (r"(?i)\b[A-Z]{5}\d{4}[A-Z]\b", "[tax ID]"),
    (r"(?<!\w)\+?\d(?:[ ().-]*\d){9,18}(?!\w)", "[number]"),
    (r"(?i)[a-z]:\\users\\[^\\\s]+(?: [^\\\s]+)?\\", "[home]/"),
]


def unsafe(text):
    normalized = unicodedata.normalize("NFKC", text)
    normalized = "".join(c for c in normalized if unicodedata.category(c) != "Cf")
    return BLOCK.search(" ".join(normalized.split()))


def redact(text):
    for pattern, replacement in PRIVATE:
        text = re.sub(pattern, lambda _: replacement, text)
    return text


def filtered(text):
    if unsafe(text):
        raise ValueError("Blocked by the instruction and abuse filter.")
    return redact(text)
