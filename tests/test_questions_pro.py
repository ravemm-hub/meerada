"""The international professional-services question set."""

from __future__ import annotations

from handover.visibility.questions import BY_ID, INTENT_LABELS, QUESTIONS
from handover.visibility.questions_pro import PRO, PRO_CITIES, pro_rows


def test_pro_set_covers_every_city_and_vertical_once() -> None:
    rows = pro_rows()
    assert len(rows) == len(PRO_CITIES) * len(PRO) == 80
    assert len({r[0] for r in rows}) == 80
    assert rows[8][:4] == ("ldn-immigration", "London", "UK", "immigration")
    assert rows[8][4].startswith("I'm looking for an immigration law firm in London")


def test_pro_questions_are_in_the_lab_and_labelled() -> None:
    pro = [q for q in QUESTIONS if q.intent == "pro"]
    assert len(pro) == 80 and len(BY_ID) == len(QUESTIONS)
    assert INTENT_LABELS["pro"] == "Professional services"
    assert QUESTIONS[0].intent == "pro"  # interleaved first: the first rounds sample it
    assert BY_ID["syd-exec"].city == "Sydney" and BY_ID["syd-exec"].country == "AU"
