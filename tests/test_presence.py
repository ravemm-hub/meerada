"""Presence on the pages the engines cite — fake pages, no network."""

# ruff: noqa: E501

from __future__ import annotations

from datetime import UTC, datetime

from handover.visibility.google import GoogleResult, GoogleSnapshot
from handover.visibility.presence import mentions, presence, retrieval_set
from handover.visibility.state import Answer

PAGES = {
    "https://www.timeout.com/london/yoga": "The best yoga studios in London: Triyoga, Fold Yoga London in Hackney, MoreYoga and more.",
    "https://www.yelp.com/search?find=yoga": "Yelp results: Triyoga, Oca London, Yogahome.",
    "https://bestinbritain.org/yoga": "Best in Britain picks: Triyoga Camden, Yogarise Peckham.",
    "https://www.triyoga.co.uk/classes": "Triyoga classes in Camden, Soho and Chelsea.",
    "https://moreyoga.co.uk/studios": "MoreYoga studios across London.",
    "https://www.google.com/maps/search/yoga+london": "",
}


def _answer(cites: list[str]) -> Answer:
    return Answer(
        engine="chatgpt",
        model="m",
        query_id="ldn-yoga",
        asked_at=datetime(2026, 11, 29, tzinfo=UTC),
        text="",
        citations=cites,
        names=["Triyoga"],
        name_keys=["triyoga"],
    )


ANSWERS = [
    _answer(
        [
            "https://www.timeout.com/london/yoga",
            "https://www.yelp.com/search?find=yoga",
            "https://www.google.com/maps/search/yoga+london",
        ]
    ),
    _answer(["https://www.timeout.com/london/yoga", "https://bestinbritain.org/yoga"]),
    _answer(
        [
            "https://www.timeout.com/london/yoga#list",
            "https://www.triyoga.co.uk/classes",
            "https://moreyoga.co.uk/studios",
        ]
    ),
]


def _fetch(url: str) -> tuple[int, dict[str, str], str]:
    if url not in PAGES:
        raise OSError("no such page")
    return 200, {}, "<html><body><p>" + PAGES[url] + "</p><script>x=1</script></body></html>"


def test_retrieval_set_counts_citations_and_skips_maps_links() -> None:
    rs = retrieval_set(ANSWERS)
    assert rs[0] == ("https://www.timeout.com/london/yoga", "timeout.com", 3)
    assert [h for _, h, _ in rs] == [
        "timeout.com",
        "yelp.com",
        "bestinbritain.org",
        "triyoga.co.uk",
        "moreyoga.co.uk",
    ]


def test_mentions_by_name_words_domain_or_phone() -> None:
    assert (
        mentions("the best yoga: fold yoga london in hackney", ["Fold Yoga London"])
        == "name: Fold Yoga London"
    )
    assert (
        mentions(
            "visit foldyoga.co.uk for classes", ["Fold Yoga London"], "https://www.foldyoga.co.uk/"
        )
        == "domain: foldyoga.co.uk"
    )
    assert (
        mentions("call us on 020 7946 0321", ["Fold Yoga London"], "", "+44 20 7946 0321")
        == "phone"
    )
    assert mentions("triyoga and moreyoga", ["Fold Yoga London"]) == ""


def test_presence_report_orders_missing_pages_by_weight() -> None:
    snap = GoogleSnapshot(
        query_id="ldn-yoga",
        query="yoga studio London",
        locale="en-IL",
        read_at="2026-11-25",
        results=[GoogleResult(rank=1, name="Fold Yoga London", rating=4.9, reviews=120)],
    )
    fold = presence(
        "Fold Yoga London",
        ["Fold Yoga"],
        "foldyoga.co.uk",
        "",
        ANSWERS,
        snap,
        _fetch,
        query_id="ldn-yoga",
    )
    assert fold.google_maps_rank == 1 and fold.present_on == 1
    assert [p.host for p in fold.missing] == [
        "yelp.com",
        "bestinbritain.org",
        "triyoga.co.uk",
        "moreyoga.co.uk",
    ]
    assert fold.fix_first()[0].action.startswith("Claim the free Yelp listing")
    assert [p.host for p in fold.fix_first()] == ["yelp.com", "bestinbritain.org", "triyoga.co.uk"]
    assert fold.fix_first()[2].action.startswith("A competitor's own site")
    d = fold.as_dict()
    assert (
        d["checked"] == 5
        and d["fix_first"][0]["host"] == "yelp.com"
        and d["pages"][0]["evidence"] == "name: Fold Yoga London"
    )
    nobody = presence("Nobody Yoga", [], "", "", ANSWERS, None, _fetch)
    assert nobody.google_maps_rank is None and nobody.present_on == 0 and len(nobody.missing) == 5
    broken = presence(
        "Fold Yoga London", [], "", "", [_answer(["https://gone.example/x"])], None, _fetch
    )
    assert broken.pages[0].present is None and broken.as_dict()["checked"] == 0
