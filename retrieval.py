"""Retrieve public text for Lyra. Only the current search query leaves the server."""
import html
import os
import re
from urllib.parse import quote, urlsplit

import requests


def search_query(question):
    text = question.strip().rstrip("?.!")
    if re.match(r"^(?:hi|hello|hey|thanks|thank you|goodbye|ok|okay|yes|no)[.! ]*$", text, re.I):
        return ""
    if re.search(r"\b(?:my|mine|our|we|i|me|you|your|lyra|remember|earlier|said|told)\b", text, re.I):
        return ""
    if re.match(r"^(?:write|rewrite|summarize|translate|draft|imagine|compose|give an example)\b", text, re.I):
        return ""
    if re.match(r"^(?:what|who|where|when|why|how|which|is|are|can|does|do|explain|define|search|look up|tell me about)\b", text, re.I) or question.endswith("?"):
        return re.sub(r"^(?:what (?:is|are)|who (?:is|was)|tell me about|define|explain|search for|look up)\s+(?:an?\s+|the\s+)?", "", text, flags=re.I)[:250]
    return ""


def clean(text):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", text)).split())[:650]


def search(query):
    key = os.getenv("BRAVE_SEARCH_API_KEY")
    headers = {"User-Agent": "WolfeusLyra/1.0 (https://github.com/WolfeusMishra/Wolfeus-LakeHouse-AI)"}
    if key:
        headers["X-Subscription-Token"] = key
        response = requests.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": query, "count": 3, "text_decorations": "false"},
            headers=headers, timeout=(3, 6), allow_redirects=False
        )
        response.raise_for_status()
        hits = response.json().get("web", {}).get("results", [])
        return [{"title": clean(hit["title"]), "url": hit["url"], "text": clean(hit["description"])}
                for hit in hits if urlsplit(hit.get("url", "")).scheme in {"http", "https"}
                and hit.get("title") and hit.get("description")][:3]
    response = requests.get(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "query", "format": "json", "formatversion": 2, "generator": "search",
                "gsrsearch": query, "gsrnamespace": 0, "gsrlimit": 3, "prop": "extracts",
                "exintro": 1, "explaintext": 1, "exchars": 650, "exlimit": 3},
        headers=headers, timeout=(3, 6)
    )
    response.raise_for_status()
    pages = response.json().get("query", {}).get("pages", [])
    return [{"title": page["title"], "url": "https://en.wikipedia.org/wiki/" + quote(page["title"].replace(" ", "_")),
             "text": clean(page["extract"])}
            for page in sorted(pages, key=lambda item: item.get("index", 0)) if page.get("extract")][:3]


def direct_evidence(question, sources):
    """Prefer a sentence that names the subject and requested fact for short lookups."""
    if not re.match(r"^(?:what|who|where|when) (?:is|are|was|were)\b", question, re.I):
        return None
    words = set(re.findall(r"\w+", question.casefold()))
    terms = words - {"what", "who", "where", "when", "is", "are", "was", "were", "the", "a", "an", "of", "in", "on", "for"}
    if not terms or len(terms) > 6:
        return None
    for source in sources:
        for sentence in re.split(r"(?<=[.!?])\s+", source["text"]):
            if not sentence.endswith((".", "!", "?")):
                continue
            words = set(re.findall(r"\w+", sentence.casefold()))
            if terms <= words and len(words - terms) >= 3:
                return sentence
    return None
