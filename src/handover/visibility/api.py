"""Live search API — mounted on the hosted app (app.meerada.app):

    GET  /api/search?q=…   what the AI engines show for any question
    GET  /api/audit?url=…  entity audit v0 for a business site

Known lab questions answer from the published state (fetched from meerada.app and
refreshed hourly); anything else runs live on the engines whose keys the server has,
under a hard daily cap and a per-IP allowance, and is cached in memory for a week.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from difflib import SequenceMatcher
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from handover.replay.budget import DailyBudget
from handover.visibility.audit import audit
from handover.visibility.compare import compare
from handover.visibility.consensus import rank
from handover.visibility.engines import Engine, engines_from_env
from handover.visibility.google import PLACES_EST_USD, GoogleSnapshot, load_snapshot, places_search
from handover.visibility.presence import fetch_texts, presence, retrieval_set
from handover.visibility.questions import QUESTIONS
from handover.visibility.questions import Query as LabQuery
from handover.visibility.run import ask_one
from handover.visibility.state import Answer, State

STATE_URL = os.environ.get("MEERADA_STATE_URL", "https://meerada.app/visibility_state.json")
PAGES_URL = os.environ.get("MEERADA_PAGES_URL", "https://meerada.app")
LIVE_ENGINES = os.environ.get(
    "MEERADA_SEARCH_ENGINES", "chatgpt,chatgpt5,claude,gemini,perplexity,grok,mistral"
)
CACHE_TTL = 7 * 24 * 3600
_WORD = re.compile(r"[\w\u0590-\u05FF]+")
FREE_LIVE_PER_IP = int(os.environ.get("MEERADA_SEARCH_FREE_PER_IP", "3"))
ALLOWED_ORIGINS = ["https://meerada.app", "https://www.meerada.app", "http://localhost:8766"]


def normalize(q: str) -> str:
    return re.sub(r"\s+", " ", q.strip().lower())[:200]


def match_question(q: str) -> LabQuery | None:
    """The measured question closest to ``q``: exact id, a near-identical text, or a
    question whose city/category/text covers most of the query's words."""
    for lq in QUESTIONS:
        if q == lq.id or q == lq.text.lower():
            return lq
    qt = {t for t in _WORD.findall(q) if len(t) > 2}
    best, best_score = None, 0.0
    for lq in QUESTIONS:
        hay = set(_WORD.findall(f"{lq.text} {lq.city} {lq.category}".lower()))
        overlap = len(qt & hay) / len(qt) if qt else 0.0
        ratio = SequenceMatcher(None, q, lq.text.lower()).ratio()
        score = max(overlap, ratio)
        if score > best_score:
            best, best_score = lq, score
    return best if best is not None and best_score >= 0.6 else None


class SearchService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state: State | None = None
        self._state_at = 0.0
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._ip_live: dict[str, tuple[str, int]] = {}  # ip -> (day, count)
        self._google: dict[str, tuple[float, GoogleSnapshot | None]] = {}
        self._texts: dict[str, tuple[float, str | None]] = {}  # cited page text, a day
        self.budget = DailyBudget(Decimal(os.environ.get("MEERADA_SEARCH_DAILY_USD", "5")))
        self.engines: list[Engine] = []
        self.skipped: dict[str, str] = {}
        names = [n.strip() for n in LIVE_ENGINES.split(",") if n.strip()]
        self.engines, self.skipped = engines_from_env(names)

    # ---- lab state -------------------------------------------------------------
    def state(self) -> State:
        with self._lock:
            if self._state is None or time.time() - self._state_at > 3600:
                try:
                    with urllib.request.urlopen(STATE_URL, timeout=30) as resp:
                        raw = json.loads(resp.read().decode())
                    self._state = State.model_validate(raw)
                    self._state_at = time.time()
                except Exception:
                    if self._state is None:
                        self._state = State()
            return self._state

    def lab_match(self, q: str) -> LabQuery | None:
        return match_question(q)

    def lab_result(self, lq: LabQuery) -> dict[str, Any] | None:
        answers = [a for a in self.state().answers if a.query_id == lq.id and not a.error]
        if not answers:
            return None
        ranking = rank(answers)
        snap = load_snapshot(lq.id) or self.published_snapshot(lq.id)
        return {
            "source": "lab",
            "query": lq.text,
            "matched": lq.id,
            "city": lq.city,
            "category": lq.category,
            "intent": lq.intent,
            **ranking,
            "google": snap.model_dump() if snap else None,
            "comparison": compare(ranking, snap),
        }

    def published_snapshot(self, query_id: str) -> GoogleSnapshot | None:
        """The Google side as published in the question's page JSON on meerada.app — the
        hosted image ships without ``data/``, the pages are the record. Cached an hour."""
        hit = self._google.get(query_id)
        if hit and time.time() - hit[0] < 3600:
            return hit[1]
        snap: GoogleSnapshot | None = None
        try:
            with urllib.request.urlopen(f"{PAGES_URL}/s/{query_id}.json", timeout=15) as resp:
                raw = json.loads(resp.read().decode()).get("google")
            snap = GoogleSnapshot.model_validate(raw) if raw else None
        except Exception:  # no page, no Google column; nothing to report
            pass
        self._google[query_id] = (time.time(), snap)
        return snap

    def google_live(self, q: str, lang: str) -> GoogleSnapshot | None:
        """Google's list for a live question, when the server has a Places-enabled key."""
        key = os.environ.get("GOOGLE_API_KEY", "")
        if not key or not self.budget.can_spend(PLACES_EST_USD):
            return None
        try:
            snap = places_search(q, key, lang)
        except Exception:  # a 403 on a key without Places is not an outage
            return None
        self.budget.record(PLACES_EST_USD)
        return snap

    def presence_for(self, q: str, business: str, website: str, phone: str) -> dict[str, Any]:
        """Where the business is, and is not, among the pages the engines cite for the
        measured question closest to ``q``. Page texts are cached for a day."""
        lq = self.lab_match(normalize(q))
        if lq is None:
            return {"source": "unavailable", "reason": "not a measured question yet"}
        answers = [a for a in self.state().answers if a.query_id == lq.id and not a.error]
        urls = [u for u, _, _ in retrieval_set(answers)]
        now = time.time()
        stale = [u for u in urls if u not in self._texts or now - self._texts[u][0] > 86400]
        if stale:
            for u, t in fetch_texts(stale).items():
                self._texts[u] = (now, t)
        texts = {u: self._texts[u][1] for u in urls if u in self._texts}
        snap = load_snapshot(lq.id) or self.published_snapshot(lq.id)
        report = presence(business, [], website, phone, answers, snap, texts=texts, query_id=lq.id)
        return {"source": "lab", "matched": lq.id, "query": lq.text, **report.as_dict()}

    # ---- live -------------------------------------------------------------------
    def _allow_live(self, ip: str) -> bool:
        day = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        d, n = self._ip_live.get(ip, (day, 0))
        if d != day:
            n = 0
        if n >= FREE_LIVE_PER_IP:
            return False
        self._ip_live[ip] = (day, n + 1)
        return True

    def live(self, q: str, ip: str) -> dict[str, Any]:
        if not self.engines:
            return {
                "source": "unavailable",
                "reason": "no engine keys on this server",
                "skipped": self.skipped,
            }
        if not self._allow_live(ip):
            return {
                "source": "unavailable",
                "reason": f"free live searches used for today ({FREE_LIVE_PER_IP}); "
                "known questions are always free",
            }
        est = sum((e.estimate_usd for e in self.engines), Decimal("0"))
        if not self.budget.can_spend(est):
            return {
                "source": "unavailable",
                "reason": "today's measurement budget is spent; try tomorrow",
            }
        now = datetime.now(tz=UTC)
        lq = LabQuery(
            id="live",
            city="",
            country="",
            lang="he" if re.search(r"[֐-׿]", q) else "en",
            category="",
            text=q,
            intent="live",
        )
        with ThreadPoolExecutor(max_workers=len(self.engines)) as pool:
            answers: list[Answer] = list(pool.map(lambda e: ask_one(e, lq, now), self.engines))
        self.budget.record(sum((Decimal(a.cost_usd) for a in answers if not a.error), Decimal("0")))
        ranking = rank(answers)
        snap = self.google_live(q, lq.lang)
        return {
            "source": "live",
            "query": q,
            "asked_at": now.isoformat(),
            "errors": {a.engine: a.error[:120] for a in answers if a.error},
            **ranking,
            "google": snap.model_dump() if snap else None,
            "comparison": compare(ranking, snap),
        }

    def search(self, q: str, ip: str) -> dict[str, Any]:
        nq = normalize(q)
        if not nq:
            raise HTTPException(400, "empty query")
        lq = self.lab_match(nq)
        if lq is not None:
            result = self.lab_result(lq)
            if result:
                return result
        hit = self._cache.get(nq)
        if hit and time.time() - hit[0] < CACHE_TTL:
            return {**hit[1], "source": "cache"}
        result = self.live(nq, ip)
        if result.get("source") == "live":
            self._cache[nq] = (time.time(), result)
        return result


def mount_search(app: FastAPI, service: SearchService | None = None) -> SearchService:
    svc = service or SearchService()
    router = APIRouter(prefix="/api")

    @router.get("/search")
    def search(
        request: Request, q: str = Query(..., min_length=2, max_length=200)
    ) -> dict[str, Any]:
        ip = request.headers.get(
            "x-forwarded-for", request.client.host if request.client else "?"
        ).split(",")[0]
        return svc.search(q, ip)

    @router.get("/audit")
    def audit_route(
        url: str = Query(..., min_length=4, max_length=300), name: str = ""
    ) -> dict[str, Any]:
        if not re.match(r"^(https?://)?[\w.-]+\.[a-z]{2,}", url, re.I):
            raise HTTPException(400, "not a site")
        return audit(url, name).as_dict()

    @router.get("/presence")
    def presence_route(
        q: str = Query(..., min_length=2, max_length=200),
        business: str = Query(..., min_length=1, max_length=120),
        website: str = "",
        phone: str = "",
    ) -> dict[str, Any]:
        return svc.presence_for(q, business, website, phone)

    @router.get("/status")
    def status() -> dict[str, Any]:
        return {
            "engines": [e.name for e in svc.engines],
            "skipped": svc.skipped,
            "budget_left_usd": str(svc.budget.remaining()),
            "lab_answers": len(svc.state().answers),
        }

    app.include_router(router)
    app.add_middleware(
        CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET"], allow_headers=["*"]
    )
    return svc
