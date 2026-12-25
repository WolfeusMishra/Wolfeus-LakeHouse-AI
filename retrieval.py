"""Retrieve public text for Lyra. Only the current search query leaves the server."""
import html
import os
import re
from urllib.parse import quote, urlsplit

import requests


def resolve_topic(history):
    """Resolve a correction or a short follow-up without sending chat history to search."""
    question = history[-1]["content"].strip()
    correction = re.search(
        r"\b(?:i mean|i meant|i was referring to|i'm talking about)\s+([^.!?\n]+)",
        question, re.I
    )
    if correction:
        return "Tell me about " + correction.group(1).strip(" ,")
    if re.fullmatch(r"(?:yes|yeah|right|correct|please do|tell me (?:more|about (?:it|them|that|the))|"
                    r"explain (?:it|that|them)|more details)[,.!? ]*", question, re.I):
        for turn in reversed(history[:-1]):
            if turn["role"] != "user":
                continue
            prior = turn["content"].strip()
            if re.fullmatch(r"(?:yes|yeah|right|correct|please do)[,.!? ]*", prior, re.I):
                continue
            if re.search(r"\b(?:i mean|i meant|i was referring to|i'm talking about)\b", prior, re.I):
                return resolve_topic([turn])
            if re.match(r"^(?:tell me about|find out about|look up|explain|what (?:is|are))\b", prior, re.I):
                return prior
            break
    return question


def search_query(question):
    text = question.strip().rstrip("?.!")
    if re.match(r"^(?:hi|hello|hey|thanks|thank you|goodbye|ok|okay|yes|no)[.! ]*$", text, re.I):
        return ""
    if re.match(r"^(?:write|rewrite|summarize|translate|draft|imagine|compose|give an example)\b", text, re.I):
        return ""
    if re.match(r"^(?:what|who|where|when|why|how|which|is|are|can|does|do|explain|define|search|look up|find out about|tell me about|(?:the )?capital (?:city )?of)\b", text, re.I) or question.endswith("?"):
        topic = re.sub(
            r"^(?:what (?:is|are)|who (?:is|was)|tell me about|define|explain|search for|look up|find out about)\s+(?:an?\s+|the\s+)?",
            "", text, flags=re.I,
        )
        if re.search(r"\b(?:my|mine|our|we|i|me|you|your|lyra|remember|earlier|said|told)\b", topic, re.I):
            return ""
        return topic[:250]
    return ""


def topic_reference(query):
    """A local, attributed reference for the business meaning of GCC."""
    if not re.fullmatch(r"global (?:capacity|capability) cent(?:re|er)s?(?: \(gccs?\))?", query, re.I):
        return None
    return {
        "title": "Confederation of Indian Industry · Global Capacity Centres",
        "url": "https://ciiblog.in/global-capacity-centres-driving-transformation-for-multinationals/",
        "text": (
            "A global capacity centre is a team a multinational sets up in another country "
            "to work on its own products and business operations. For example, a company "
            "might have a centre in India that builds software, manages cloud systems and "
            "develops AI tools for teams around the world."
        ),
    }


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
    if not re.match(r"^(?:(?:what|who|where|when) (?:is|are|was|were)|(?:the )?capital (?:city )?of)\b", question, re.I):
        return None
    words = set(re.findall(r"\w+", question.casefold()))
    terms = words - {"what", "who", "where", "when", "is", "are", "was", "were", "the", "a", "an", "of", "in", "on", "for"}
    if not terms or len(terms) > 6:
        return None
    candidates = []
    for source in sources:
        for sentence in re.split(r"(?<=[.!?])\s+", source["text"]):
            if not sentence.endswith((".", "!", "?")):
                continue
            words = set(re.findall(r"\w+", sentence.casefold()))
            if terms <= words and len(words - terms) >= 3:
                candidates.append(sentence)
    if "capital" in terms:
        for sentence in candidates:
            if re.search(r"\bcapital(?: city)? (?:of|is)\b", sentence, re.I):
                return sentence
        for sentence in candidates:
            if re.search(r"\bcapital city [A-Z]", sentence):
                return sentence
    return candidates[0] if candidates else None
