"""Build the Knæeksperten logo SVGs (mark + outlined wordmark) in three colourways.

python tools/make_logo.py
-> prototype/assets/logo/{mark,logo}-{warm,ink,light}.svg and prototype/favicon.svg

Mark: redrawn from the original knaeeksperten.dk PNG (same geometry, 512 grid).
Wordmark: DM Sans (SIL OFL 1.1, tools/fonts) converted to outlines, so it renders identically everywhere.
"""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "prototype" / "assets" / "logo"
FONT = ROOT / "tools" / "fonts" / "DMSans.ttf"

MARK = '''<g fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="M47 463 L275 92" stroke="{a}" stroke-width="86"/>
    <path d="M312 48 L401 276 L230 452" stroke="{b}" stroke-width="86"/>
  </g>
  <circle cx="182" cy="262" r="53" fill="{a2}" stroke="{ring}" stroke-width="9"/>
  <circle cx="401" cy="276" r="53" fill="{b2}" stroke="{ring}" stroke-width="9"/>'''

VARIANTS = {
    "warm":  dict(a="#b0512b", a2="#8c3d1f", b="#8a9a5b", b2="#6b7a44", ring="#f2e9dd", ink="#2b2019", muted="#8b786a", dot="#b0512b"),
    "ink":   dict(a="#2b2019", a2="#2b2019", b="#8b786a", b2="#5a4a3e", ring="#f2e9dd", ink="#2b2019", muted="#8b786a", dot="#2b2019"),
    "light": dict(a="#e8a47f", a2="#d27a52", b="#c3cc9d", b2="#a2ad74", ring="#2b2019", ink="#f8f1e7", muted="#cbb9a8", dot="#e8a47f"),
}

SIZE = 250          # font size in the 512-high logo grid
TRACK = -6          # letter spacing
BASELINE = 345


def instance(wght):
    f = TTFont(FONT)
    axes = {a.axisTag: a for a in f["fvar"].axes}
    loc = {"wght": wght}
    if "opsz" in axes:
        loc["opsz"] = min(max(32, axes["opsz"].minValue), axes["opsz"].maxValue)
    return instantiateVariableFont(f, loc)


def text_paths(font, text, x):
    """Return (svg path d, new x) for text starting at x on the baseline."""
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    upm = font["head"].unitsPerEm
    s = SIZE / upm
    ds = []
    for ch in text:
        name = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        gs[name].draw(TransformPen(pen, (s, 0, 0, -s, x, BASELINE)))
        ds.append(pen.getCommands())
        x += gs[name].width * s + TRACK
    return " ".join(d for d in ds if d), x


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    semibold, bold, regular = instance(600), instance(700), instance(400)
    x0 = 560
    d_kn, x = text_paths(semibold, "knæ", x0)
    d_dot, x = text_paths(bold, "·", x + 8)
    d_ek, x_end = text_paths(regular, "eksperten", x + 8)
    width = int(x_end + 20)

    for name, c in VARIANTS.items():
        mark = MARK.format(**c)
        (OUT / f"mark-{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="Knæeksperten">\n  {mark}\n</svg>\n', encoding="utf-8")
        (OUT / f"logo-{name}.svg").write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 512" role="img" aria-label="Knæeksperten">
  {mark}
  <path fill="{c['ink']}" d="{d_kn}"/>
  <path fill="{c['dot']}" d="{d_dot}"/>
  <path fill="{c['muted']}" d="{d_ek}"/>
</svg>
''', encoding="utf-8")
    (ROOT / "prototype" / "favicon.svg").write_text((OUT / "mark-warm.svg").read_text(encoding="utf-8"), encoding="utf-8")
    print("logo width", width)


if __name__ == "__main__":
    main()
