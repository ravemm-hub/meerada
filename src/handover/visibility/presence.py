"""Presence — is the business on the pages the engines actually read for its question?

For one question the engines cite a small set of pages (the retrieval set). ``presence``
fetches those pages once, looks for the business on each (its name, its domain, its phone),
and returns, ordered by how often each page is cited, where it is present and where it is
missing. The missing pages with the most weight are what to fix first — a list specific
to this business and this question, not generic advice. Google Maps search links are not
fetched: the recorded Maps snapshot answers that one.

    report = presence(business, aliases, domain, phone, answers, snapshot, fetch)
"""

# ruff: noqa: E501

from __future__ import annotations

import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from html import unescape
from typing import Any
from urllib.parse import urlparse

from handover.visibility.audit import Fetch, http_get
from handover.visibility.compare import same_business
from handover.visibility.extract import normalize, source_family
from handover.visibility.google import GoogleSnapshot
from handover.visibility.names import distinctive

MAX_PAGES = 12
_TAG = re.compile(r"<[^>]+>")
_SCRIPT = re.compile(r"<(script|style|noscript)[^>]*>.*?</\1>", re.I | re.S)
_WS = re.compile(r"\s+")
_DIGITS = re.compile(r"\D")

OWN_SITE_STANDARD = (
    "A competitor's own site is what the engines read here — that is the bar for yours: a plain-text page "
    "that answers this exact question (services, city, prices, how to book), in the language of the question."
)
OWNER_ACTION = {
    "google.com": "Google Business Profile: English name and description, exact category, same phone and address as your site.",
    "yelp.com": "Claim the free Yelp listing and complete every field — Yelp feeds all three engines.",
    "tripadvisor.com": "Register in Tripadvisor's Owner Centre; keep name and address identical to Google.",
    "tripadvisor.co.uk": "Register in Tripadvisor's Owner Centre; keep name and address identical to Google.",
    "zocdoc.com": "List the practice on Zocdoc — the engines read it for New York healthcare.",
    "easy.co.il": "Claim the easy.co.il listing (owner SMS) and complete hours, services, photos.",
    "timeout.com": "Editorial list: Meerada pitches the facts; you can send press material to the editor.",
    "secrettelaviv.com": "Editorial list: Meerada pitches the facts; a public post with photos helps.",
    "atly.com": "Community map: ask customers who use Atly to save your place.",
    "instagram.com": "Put the English business name, city and phone in the bio; engines read it as a page.",
    "reddit.com": "Real threads only: answer questions in your field under your own name; never astroturf.",
    "linkedin.com": "Complete the company page in English: services, city, website, phone.",
}


@dataclass
class PagePresence:
    url: str
    host: str
    weight: int
    present: bool | None  # None: the page could not be fetched
    evidence: str = ""
    action: str = ""


@dataclass
class PresenceReport:
    business: str
    query_id: str
    google_maps_rank: int | None
    pages: list[PagePresence] = field(default_factory=list)

    @property
    def present_on(self) -> int:
        return sum(1 for p in self.pages if p.present)

    @property
    def missing(self) -> list[PagePresence]:
        return [p for p in self.pages if p.present is False]

    def fix_first(self, n: int = 3) -> list[PagePresence]:
        """The missing pages that weigh most, one entry per kind of fix (all competitor
        sites collapse into one: the bar for your own site)."""
        out: list[PagePresence] = []
        seen: set[str] = set()
        for p in self.missing:
            key = p.action if p.action == OWN_SITE_STANDARD else p.url
            if key in seen:
                continue
            seen.add(key)
            out.append(p)
            if len(out) >= n:
                break
        return out

    def as_dict(self) -> dict[str, Any]:
        return {
            "business": self.business,
            "query_id": self.query_id,
            "google_maps_rank": self.google_maps_rank,
            "present_on": self.present_on,
            "checked": sum(1 for p in self.pages if p.present is not None),
            "pages": [asdict(p) for p in self.pages],
            "fix_first": [asdict(p) for p in self.fix_first()],
        }


def retrieval_set(answers: list[Any], limit: int = MAX_PAGES) -> list[tuple[str, str, int]]:
    """The pages the engines cited for these answers: (url, host, citations), most cited
    first. Google Maps search links are left out (the snapshot covers Maps)."""
    counts: Counter[str] = Counter()
    for a in answers:
        if a.error:
            continue
        for c in a.citations:
            if "google." in c and "/maps/" in c:
                continue
            counts[c.split("#")[0]] += 1
    out = []
    for url, n in counts.most_common(limit):
        host = (
            urlparse(url if "://" in url else f"https://{url}").netloc.lower().removeprefix("www.")
        )
        if host:
            out.append((url, host, n))
    return out


def page_text(html: str) -> str:
    return _WS.sub(" ", unescape(_TAG.sub(" ", _SCRIPT.sub(" ", html)))).lower()


def mentions(text: str, names: list[str], domain: str = "", phone: str = "") -> str:
    """Why we say the business is on the page: the alias found, the domain, or the phone."""
    low = text
    for n in names:
        key = normalize(n)
        words = distinctive(key)
        if not words:
            continue  # a generic name ("Fertility Center") proves nothing by itself
        if key in normalize(low):
            return f"name: {n}"
        if len(words) >= 2 and all(w in low for w in words):
            return f"name words: {' '.join(sorted(words))}"
    d = (
        domain.lower()
        .removeprefix("https://")
        .removeprefix("http://")
        .removeprefix("www.")
        .split("/")[0]
    )
    if d and d in low:
        return f"domain: {d}"
    digits = _DIGITS.sub("", phone)
    if len(digits) >= 7 and digits[-7:] in _DIGITS.sub("", low):
        return "phone"
    return ""


def fetch_texts(
    urls: list[str], fetch: Fetch = http_get, workers: int = 8
) -> dict[str, str | None]:
    """Page text per URL, None when the page could not be read."""

    def one(url: str) -> tuple[str, str | None]:
        try:
            status, _h, html = fetch(url)
        except Exception:
            return url, None
        return url, page_text(html) if status < 400 and html else None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one, urls))


def presence(
    business: str,
    aliases: list[str],
    domain: str,
    phone: str,
    answers: list[Any],
    snapshot: GoogleSnapshot | None,
    fetch: Fetch = http_get,
    texts: dict[str, str | None] | None = None,
    query_id: str = "",
) -> PresenceReport:
    names = [business, *aliases]
    rank = None
    if snapshot is not None:
        rank = next(
            (g.rank for g in snapshot.results if any(same_business(n, g.name) for n in names)), None
        )
    pages = retrieval_set(answers)
    texts = texts if texts is not None else fetch_texts([u for u, _, _ in pages], fetch)
    report = PresenceReport(business=business, query_id=query_id, google_maps_rank=rank)
    for url, host, weight in pages:
        text = texts.get(url)
        if text is None:
            report.pages.append(PagePresence(url, host, weight, None, "page could not be read"))
            continue
        why = mentions(text, names, domain, phone)
        if why:
            action = ""
        elif host in OWNER_ACTION:
            action = OWNER_ACTION[host]
        elif source_family(url) == "Business sites":
            action = OWN_SITE_STANDARD
        else:
            action = f"Get a factual mention on {host}: same name, phone and address as on Google."
        report.pages.append(PagePresence(url, host, weight, bool(why), why, action))
    return report
