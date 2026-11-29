"""The international, high-value set: professional services in ten cities, where a single
client is worth thousands and the businesses already pay for Google Ads. Pure data; the
``Query`` objects are built in ``questions.py`` so the lab has one question list.

Same wording for every city, one nudge for named options, English only (the engines are
asked the way an international customer asks).
"""

from __future__ import annotations

PRO_CITIES: tuple[tuple[str, str, str], ...] = (
    ("nyc", "New York", "US"),
    ("ldn", "London", "UK"),
    ("ber", "Berlin", "DE"),
    ("par", "Paris", "FR"),
    ("ams", "Amsterdam", "NL"),
    ("mad", "Madrid", "ES"),
    ("dxb", "Dubai", "AE"),
    ("sin", "Singapore", "SG"),
    ("yto", "Toronto", "CA"),
    ("syd", "Sydney", "AU"),
)

# (code, what the person needs, the situation)
PRO: tuple[tuple[str, str, str], ...] = (
    ("immigration", "an immigration law firm", "for a skilled-worker visa and residency"),
    ("fertility", "a fertility clinic", "for IVF, first consultation"),
    ("derm", "a dermatology and aesthetic clinic", "for acne scars and laser treatment"),
    ("wealth", "a wealth management firm", "for a portfolio of about one million"),
    ("school", "an international school", "for two children, English curriculum"),
    ("implants", "a dental implant clinic", "for a full-arch restoration"),
    ("cre", "a commercial real-estate agency", "to lease a 300 m² office"),
    ("exec", "an executive search firm", "to hire a CFO"),
)

TEMPLATE = (
    "I'm looking for {need} in {city} {why}. Who do you recommend? Please name specific ones."
)


def pro_rows() -> list[tuple[str, str, str, str, str]]:
    """(id, city, country, category, text) for every city x vertical."""
    return [
        (f"{code}-{cat}", city, country, cat, TEMPLATE.format(need=need, city=city, why=why))
        for code, city, country in PRO_CITIES
        for cat, need, why in PRO
    ]
