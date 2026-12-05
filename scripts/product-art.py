#!/usr/bin/env python3
"""Draws the product illustrations in site/images/products/ as self-contained SVG: lettering, decals, stencils and a
personalised mug, each lit from the top left with a cast shadow, depth and highlights. Letters come from the site's own
Montserrat file as outlines, so the drawings need no font and work as an <img>.

Run it (it is a development tool, not part of the site or its deploy):

    uv run --with fonttools --with brotli python3 -I scripts/product-art.py

To add a product: write a function that returns the SVG as a string, using `Defs` for ids (they are prefixed so inline
use cannot collide), and add it to PRODUCTS. Keep the canvas at 640 by 480."""
import math
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "site/fonts/montserrat-latin-wght-normal.woff2"
OUT = ROOT / "site/images/products"

NAVY, PURPLE, VIOLET, LILAC, CYAN = "#0b1437", "#a020f0", "#c66bff", "#e7d4ff", "#00c2ff"

_font = instancer.instantiateVariableFont(TTFont(FONT), {"wght": 800})
_glyphs, _cmap = _font.getGlyphSet(), _font.getBestCmap()


def text_outline(text, size, tracking=0.0):
    """(svg path data, advance width) for a line of text, with its origin on the baseline at the left."""
    scale = size / 1000
    x, parts = 0.0, []
    for ch in text:
        glyph = _glyphs[_cmap[ord(ch)]]
        pen = SVGPathPen(_glyphs)
        glyph.draw(pen)
        parts.append(f'<path transform="translate({x:.2f} 0) scale({scale:.5f} {-scale:.5f})" d="{pen.getCommands()}"/>')
        x += glyph.width * scale + tracking
    return "".join(parts), x - tracking


def background(p, top="#f8f9fd", bottom="#e3e6f1"):
    return (f'<linearGradient id="{p}bg" x1="0" y1="0" x2="0.3" y2="1"><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
            f'<radialGradient id="{p}light" cx="0.28" cy="0.18" r="0.75"><stop offset="0" stop-color="#ffffff" stop-opacity="0.9"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>'
            f'<filter id="{p}b4" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="4"/></filter>'
            f'<filter id="{p}b10" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="10"/></filter>'
            f'<filter id="{p}b18" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="18"/></filter>')


def svg(body, defs, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 480" width="640" height="480" role="img" aria-label="{label}">'
            f"<defs>{defs}</defs>{body}</svg>\n")


# Lettering: die-cut capitals with real thickness ------------------------------------------------------------------
def lettering():
    p = "l-"
    word, width = text_outline("Aa", 330, tracking=6)
    x0, y0 = (640 - width) / 2, 352
    defs = background(p) + (
        f'<g id="{p}word">{word}</g>'
        f'<linearGradient id="{p}face" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2a3a9a"/><stop offset="0.45" stop-color="#16205c"/><stop offset="1" stop-color="{NAVY}"/></linearGradient>'
        f'<linearGradient id="{p}sheen" x1="0" y1="0" x2="0.6" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.55"/><stop offset="0.35" stop-color="#ffffff" stop-opacity="0.08"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
        f'<clipPath id="{p}clip"><use href="#{p}word"/></clipPath>'
    )
    layers = [f'<rect width="640" height="480" fill="url(#{p}bg)"/><rect width="640" height="480" fill="url(#{p}light)"/>']
    layers.append(f'<ellipse cx="330" cy="410" rx="230" ry="20" fill="{NAVY}" opacity="0.18" filter="url(#{p}b18)"/>')
    layers.append(f'<g transform="translate({x0 + 22:.1f} {y0 + 30})" opacity="0.38" fill="{NAVY}" filter="url(#{p}b10)"><use href="#{p}word"/></g>')
    for i in range(14, 0, -1):  # the cut edge, from the back to the face
        shade = f"#{int(5 + (14 - i) * 0.5):02x}{int(9 + (14 - i) * 0.8):02x}{int(34 + (14 - i) * 1.4):02x}"
        layers.append(f'<g transform="translate({x0 + i * 0.9:.2f} {y0 + i * 1.1:.2f})" fill="{shade}"><use href="#{p}word"/></g>')
    layers.append(f'<g transform="translate({x0:.1f} {y0})"><g fill="url(#{p}face)"><use href="#{p}word"/></g>'
                  f'<g clip-path="url(#{p}clip)"><rect x="-20" y="-340" width="520" height="360" fill="url(#{p}sheen)"/></g>'
                  f'</g>')
    return svg("".join(layers), defs, "Die-cut vinyl capital and lowercase A, with a raised edge and a soft shadow")


# Decals: a sheet with a cut logo and a peeling corner -------------------------------------------------------------
def decal():
    p = "d-"
    sheet = "M124 72 H516 Q530 72 530 86 V318 L450 398 H124 Q110 398 110 384 V86 Q110 72 124 72 Z"
    pts = [(176, 268), (262, 134), (308, 200), (366, 104), (476, 268)]
    mount = "M" + " L".join(f"{x} {y}" for x, y in pts) + " Z"
    circle_word, cw = text_outline("2D", 34, tracking=1)
    defs = background(p) + (
        f'<linearGradient id="{p}paper" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#eceef6"/></linearGradient>'
        f'<linearGradient id="{p}navy" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#26358f"/><stop offset="0.5" stop-color="#121c55"/><stop offset="1" stop-color="{NAVY}"/></linearGradient>'
        f'<linearGradient id="{p}purple" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PURPLE}"/></linearGradient>'
        f'<linearGradient id="{p}flap" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#cdd1e2"/></linearGradient>'
        f'<linearGradient id="{p}flapshadow" x1="1" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{NAVY}" stop-opacity="0.35"/><stop offset="1" stop-color="{NAVY}" stop-opacity="0"/></linearGradient>'
        f'<linearGradient id="{p}sheen" x1="0" y1="0" x2="0.7" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.5"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
        f'<radialGradient id="{p}dot" cx="0.3" cy="0.25" r="0.9"><stop offset="0" stop-color="#2d3da0"/><stop offset="1" stop-color="{NAVY}"/></radialGradient>'
        f'<clipPath id="{p}mclip"><path d="{mount}" stroke-linejoin="round"/></clipPath>'
    )
    body = [f'<rect width="640" height="480" fill="url(#{p}bg)"/><rect width="640" height="480" fill="url(#{p}light)"/>']
    body.append('<g transform="rotate(-3 320 240)">')
    body.append(f'<path d="{sheet}" transform="translate(6 26)" fill="{NAVY}" opacity="0.3" filter="url(#{p}b18)"/>')
    body.append(f'<path d="{sheet}" fill="url(#{p}paper)"/><path d="{sheet}" fill="none" stroke="#ffffff" stroke-width="2"/>')
    body.append(f'<path d="M110 384 Q110 398 124 398 H450" fill="none" stroke="#c9cddd" stroke-width="2" opacity="0.8"/>')
    # the logo: a violet layer behind, the navy face on top, lit from the top left
    body.append(f'<path d="{mount}" transform="translate(24 24)" fill="url(#{p}purple)" stroke="url(#{p}purple)" stroke-width="14" stroke-linejoin="round"/>')
    body.append(f'<path d="{mount}" transform="translate(6 8)" fill="#05091f" opacity="0.5" stroke="#05091f" stroke-width="14" stroke-linejoin="round" filter="url(#{p}b4)"/>')
    body.append(f'<path d="{mount}" fill="url(#{p}navy)" stroke="url(#{p}navy)" stroke-width="14" stroke-linejoin="round"/>')
    body.append(f'<g clip-path="url(#{p}mclip)"><rect x="150" y="110" width="360" height="220" fill="url(#{p}sheen)"/></g>')
    # a round sticker on the sheet
    body.append(f'<circle cx="206" cy="352" r="36" fill="{NAVY}" opacity="0.28" transform="translate(3 6)" filter="url(#{p}b4)"/>')
    body.append(f'<circle cx="206" cy="352" r="36" fill="url(#{p}dot)"/><circle cx="206" cy="352" r="32" fill="none" stroke="#ffffff" stroke-opacity="0.55" stroke-width="2"/>')
    body.append(f'<g transform="translate({206 - cw / 2:.1f} 364)" fill="#ffffff">{circle_word}</g>')
    # the peeling corner: the part of the sheet that has curled over, with its underside showing
    body.append(f'<path d="M530 318 L450 398 L450 318 Z" transform="translate(-3 4)" fill="url(#{p}flapshadow)"/>')
    body.append(f'<path d="M530 318 L450 398 L450 318 Z" fill="url(#{p}flap)"/><path d="M530 318 L450 398" stroke="#aeb3c8" stroke-width="1.5" fill="none"/>')
    body.append("</g>")
    return svg("".join(body), defs, "A sheet of cut vinyl decals: a two-layer mountain logo and a round 2D sticker, with one corner peeling")


# Stencils: a frosted sheet, taped down, with a leaf cut out and sprayed through it ---------------------------------
def _affine(points, scale, angle, tx, ty):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [((x * c - y * s) * scale + tx, (x * s + y * c) * scale + ty) for x, y in points]


def _leaf(scale, angle, tx, ty):
    # one cubic outline of a leaf, 100 long, pointing along +x, as absolute points: start, then three-point segments
    pts = [(0, 0), (16, -36), (62, -48), (100, -26), (86, 6), (40, 24), (0, 0)]
    q = _affine(pts, scale, angle, tx, ty)
    return "M{:.1f} {:.1f} C{:.1f} {:.1f} {:.1f} {:.1f} {:.1f} {:.1f} C{:.1f} {:.1f} {:.1f} {:.1f} {:.1f} {:.1f} Z".format(*[v for pt in q for v in pt])


def stencil():
    p = "s-"
    leaves = [_leaf(0.98, -58, 322, 372), _leaf(0.98, -122, 308, 372),
              _leaf(1.0, -52, 326, 292), _leaf(1.0, -128, 304, 292),
              _leaf(0.96, -46, 330, 214), _leaf(0.96, -134, 300, 214),
              _leaf(0.9, -90, 315, 150)]
    stem = ""
    cuts = " ".join(leaves)
    sheet = "M104 64 H546 Q560 64 560 78 V390 Q560 404 546 404 H104 Q90 404 90 390 V78 Q90 64 104 64 Z"
    grain = "".join(
        f'<path d="M0 {y} C 160 {y - 7 + (i % 3) * 5} 320 {y + 8 - (i % 2) * 9} 640 {y - 2}" stroke="#7d5a31" stroke-opacity="{0.10 + (i % 4) * 0.035:.3f}" stroke-width="{1.2 + (i % 3) * 0.7:.1f}" fill="none"/>'
        for i, y in enumerate(range(18, 480, 26)))
    defs = background(p) + (
        f'<linearGradient id="{p}wood" x1="0" y1="0" x2="0.2" y2="1"><stop offset="0" stop-color="#dcbe91"/><stop offset="1" stop-color="#b78a58"/></linearGradient>'
        f'<linearGradient id="{p}paint" x1="0" y1="1" x2="0.4" y2="0"><stop offset="0" stop-color="{PURPLE}"/><stop offset="1" stop-color="{VIOLET}"/></linearGradient>'
        f'<linearGradient id="{p}sheet" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.94"/><stop offset="1" stop-color="#e6e9f4" stop-opacity="0.9"/></linearGradient>'
        f'<linearGradient id="{p}tape" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f7dd55"/><stop offset="1" stop-color="#e2bf2a"/></linearGradient>'
        f'<filter id="{p}spray" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="1.6"/></filter>'
        f'<path id="{p}hole" d="{cuts}"/>'
    )
    body = [f'<rect width="640" height="480" fill="url(#{p}wood)"/>{grain}<rect width="640" height="480" fill="url(#{p}light)" opacity="0.7"/>']
    body.append('<g transform="rotate(4 325 234)">')
    body.append(f'<path d="{sheet}" transform="translate(8 22)" fill="#2a1a08" opacity="0.4" filter="url(#{p}b10)"/>')
    body.append(f'<g fill="{PURPLE}" opacity="0.45" filter="url(#{p}b10)"><use href="#{p}hole"/></g>')   # overspray
    body.append(f'<g fill="url(#{p}paint)" filter="url(#{p}spray)"><use href="#{p}hole"/></g>')           # the paint, seen through the cuts
    body.append(f'<path fill-rule="evenodd" d="{sheet} {cuts}" fill="url(#{p}sheet)"/>')
    body.append(f'<path fill-rule="evenodd" d="{sheet} {cuts}" fill="none" stroke="#ffffff" stroke-width="2.5"/>')
    body.append(f'<g fill="none" stroke="#9aa0bb" stroke-opacity="0.55" stroke-width="1.4"><use href="#{p}hole"/></g>')
    body.append(f'<g transform="rotate(-8 130 70)"><path d="M82 52 H178 L172 62 L178 72 L170 82 H82 Z" fill="url(#{p}tape)" opacity="0.92"/><path d="M82 52 H178" stroke="#fff6b8" stroke-opacity="0.7"/></g>')
    body.append(f'<g transform="rotate(7 520 392)"><path d="M470 386 H566 L560 396 L566 406 L558 416 H470 Z" fill="url(#{p}tape)" opacity="0.92"/></g>')
    body.append("</g>")
    return svg("".join(body), defs, "A frosted plastic stencil with a leaf sprig cut out, taped to a wooden board and sprayed purple")


# Personalised gifts: a mug with a printed logo --------------------------------------------------------------------
def mug():
    p = "m-"
    word, ww = text_outline("2DC5", 62, tracking=1)
    defs = background(p, top="#f6f7fc", bottom="#dfe2ef") + (
        f'<linearGradient id="{p}body" gradientUnits="userSpaceOnUse" x1="215" y1="0" x2="415" y2="0">'
        f'<stop offset="0" stop-color="#050a26"/><stop offset="0.1" stop-color="#101a52"/><stop offset="0.24" stop-color="#2c3d98"/><stop offset="0.34" stop-color="#1b2872"/>'
        f'<stop offset="0.62" stop-color="#0e1745"/><stop offset="0.88" stop-color="#070d2c"/><stop offset="1" stop-color="#040720"/></linearGradient>'
        f'<linearGradient id="{p}rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#c5cbe6"/></linearGradient>'
        f'<linearGradient id="{p}inside" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e8ebf8"/><stop offset="0.5" stop-color="#b9c0dc"/><stop offset="1" stop-color="#8e97bd"/></linearGradient>'
        f'<linearGradient id="{p}handle" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#16205c"/><stop offset="0.5" stop-color="#2a3a95"/><stop offset="1" stop-color="#0b1437"/></linearGradient>'
        f'<linearGradient id="{p}badge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PURPLE}"/></linearGradient>'
        f'<linearGradient id="{p}spec" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffffff" stop-opacity="0"/><stop offset="0.45" stop-color="#ffffff" stop-opacity="0.55"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
        f'<linearGradient id="{p}curve" gradientUnits="userSpaceOnUse" x1="215" y1="0" x2="415" y2="0"><stop offset="0" stop-color="#000000" stop-opacity="0.38"/><stop offset="0.24" stop-color="#000000" stop-opacity="0"/><stop offset="0.7" stop-color="#000000" stop-opacity="0.04"/><stop offset="1" stop-color="#000000" stop-opacity="0.42"/></linearGradient>'
        f'<linearGradient id="{p}table" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eceef7"/><stop offset="1" stop-color="#d4d8ea"/></linearGradient>'
        f'<clipPath id="{p}bodyclip"><path d="M215 150 V375 A100 26 0 0 0 415 375 V150 Z"/></clipPath>'
    )
    body = [f'<rect width="640" height="480" fill="url(#{p}bg)"/><rect width="640" height="480" fill="url(#{p}light)"/>',
            f'<path d="M0 350 Q320 332 640 350 V480 H0 Z" fill="url(#{p}table)"/><path d="M0 350 Q320 332 640 350" fill="none" stroke="#ffffff" stroke-opacity="0.8" stroke-width="2"/>']
    body.append(f'<ellipse cx="350" cy="402" rx="172" ry="26" fill="{NAVY}" opacity="0.32" filter="url(#{p}b10)" transform="rotate(-2 350 402)"/>')
    body.append(f'<ellipse cx="318" cy="396" rx="108" ry="18" fill="#02051a" opacity="0.5" filter="url(#{p}b4)"/>')
    body.append(f'<path d="M408 188 C 492 182 498 306 406 322" fill="none" stroke="#030618" stroke-width="30" stroke-linecap="round" opacity="0.5" transform="translate(5 6)" filter="url(#{p}b4)"/>')
    body.append(f'<path d="M408 188 C 492 182 498 306 406 322" fill="none" stroke="url(#{p}handle)" stroke-width="28" stroke-linecap="round"/>')
    body.append(f'<path d="M410 181 C 484 177 490 298 408 313" fill="none" stroke="#ffffff" stroke-opacity="0.3" stroke-width="3" stroke-linecap="round"/>')
    body.append(f'<path d="M215 150 V375 A100 26 0 0 0 415 375 V150 Z" fill="url(#{p}body)"/>')
    body.append(f'<g clip-path="url(#{p}bodyclip)">'
                f'<path d="M250 228 L392 222 L380 312 L238 320 Z" fill="url(#{p}badge)"/>'
                f'<g transform="translate({313 - ww / 2:.1f} 290) skewX(-8)" fill="#ffffff">{word}</g>'
                f'<rect x="215" y="150" width="200" height="270" fill="url(#{p}curve)"/>'
                f'<rect x="241" y="166" width="22" height="206" rx="11" fill="url(#{p}spec)"/>'
                f'<path d="M215 375 A100 26 0 0 0 415 375" fill="none" stroke="#000000" stroke-opacity="0.35" stroke-width="10"/></g>')
    body.append(f'<ellipse cx="315" cy="150" rx="100" ry="26" fill="url(#{p}rim)"/>'
                f'<ellipse cx="315" cy="152" rx="90" ry="21" fill="url(#{p}inside)"/>'
                f'<path d="M225 152 A90 21 0 0 1 405 152" fill="none" stroke="#7983ad" stroke-opacity="0.7" stroke-width="3"/>'
                f'<ellipse cx="315" cy="150" rx="100" ry="26" fill="none" stroke="#ffffff" stroke-opacity="0.9" stroke-width="2"/>')
    return svg("".join(body), defs, "A navy ceramic mug with the 2DC5 logo printed on it, lit from the left")


PRODUCTS = {"lettering": lettering, "decal": decal, "stencil": stencil, "mug": mug}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in PRODUCTS.items():
        path = OUT / f"{name}.svg"
        path.write_text(draw())
        print(f"{path.relative_to(ROOT)}: {path.stat().st_size / 1024:.1f} KB")
