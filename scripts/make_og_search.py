"""The share image for Search AI (meerada.app/ and search.html): 1200x630, dark, the
claim and one real measured example, so a link posted anywhere shows the product.

    python scripts/make_og_search.py   ->  site/assets/og-search.png
"""

# ruff: noqa: E501

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path("C:/Windows/Fonts")
W, H = 1200, 630
BG = (9, 13, 22)
PANEL = (17, 24, 39)
LINE = (38, 48, 66)
TEXT = (238, 242, 248)
MUTED = (139, 150, 171)
TEAL = (45, 212, 191)
SKY = (125, 211, 252)
BAD = (251, 113, 133)
GOOD = (52, 211, 153)
AMBER = (245, 182, 75)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def main() -> None:
    img = Image.new("RGB", (W, H), BG)
    glow = Image.new("RGB", (W, H), BG)
    g = ImageDraw.Draw(glow)
    g.ellipse((-200, -320, 700, 300), fill=(16, 60, 64))
    g.ellipse((800, -200, 1500, 360), fill=(34, 36, 80))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(120)), 0.9)
    d = ImageDraw.Draw(img)

    d.text((70, 58), "SEARCH AI  ·  BY MEERADA", font=font("consolab.ttf", 22), fill=TEAL)
    d.text((66, 96), "Search the AIs,", font=font("ariblk.ttf", 74), fill=TEXT)
    d.text((66, 182), "not the web.", font=font("ariblk.ttf", 74), fill=TEAL)
    d.text(
        (70, 286),
        "Ranks by what ChatGPT, Claude and the other AI engines\nactually answer — not by links. Google beside it, for contrast.",
        font=font("segoeui.ttf", 26),
        fill=MUTED,
        spacing=8,
    )

    q = json.loads((ROOT / "site/s/ldn-immigration.json").read_text(encoding="utf-8"))
    c = q["comparison"]
    google = sorted(c["both"] + c["google_only"], key=lambda r: r["google_rank"])[:3]
    ai = q["results"][:3]
    x0, y0, x1, y1 = 70, 392, 1130, 590
    d.rounded_rectangle((x0, y0, x1, y1), radius=22, fill=PANEL, outline=LINE, width=2)
    d.text((x0 + 26, y0 + 18), "“an immigration law firm in London”", font=font("segoeuib.ttf", 24), fill=TEXT)
    colw = (x1 - x0 - 78) // 2
    for i, (title, dot, rows) in enumerate(
        (
            ("GOOGLE SHOWS", (66, 133, 244), [(r["name"], "not in AI", BAD) for r in google]),
            ("THE AI ENGINES NAME", TEAL, [(r["name"], f"{r['named_runs']}/{r['runs']}", MUTED) for r in ai]),
        )
    ):
        cx = x0 + 26 + i * (colw + 26)
        d.ellipse((cx, y0 + 66, cx + 12, y0 + 78), fill=dot)
        d.text((cx + 20, y0 + 60), title, font=font("consolab.ttf", 18), fill=MUTED)
        for j, (name, tag, col) in enumerate(rows):
            yy = y0 + 92 + j * 30
            short = name if len(name) <= 30 else name[:29] + "…"
            d.text((cx, yy), short, font=font("segoeui.ttf", 22), fill=TEXT)
            tw = d.textlength(tag, font=font("consola.ttf", 18))
            d.text((cx + colw - tw, yy + 3), tag, font=font("consola.ttf", 18), fill=col)

    inv, n = len(c["google_only"]), c["google_count"]
    d.text((70, 600 - 2), f"{inv} of Google's top {n} never appear in any AI answer.", font=font("segoeuib.ttf", 22), fill=BAD)
    tw = d.textlength("meerada.app", font=font("segoeuib.ttf", 24))
    d.text((W - 70 - tw, 596), "meerada.app", font=font("segoeuib.ttf", 24), fill=AMBER)
    out = ROOT / "site/assets/og-search.png"
    img.save(out, optimize=True)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
