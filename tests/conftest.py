"""Fixtures de teste: gera fontes TTF (glyf) e OTF (CFF) minimas em memoria."""
import sys
from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

# Garante que o pacote `app` seja importavel
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

GLYPH_ORDER = [".notdef", "space", "A"]
CMAP = {0x20: "space", 0x41: "A"}
UPM = 1000
METRICS = {g: (600, 50) for g in GLYPH_ORDER}


def _draw_box(pen):
    pen.moveTo((100, 0)); pen.lineTo((100, 700))
    pen.lineTo((500, 700)); pen.lineTo((500, 0)); pen.closePath()


def _common(fb):
    fb.setupGlyphOrder(GLYPH_ORDER)
    fb.setupCharacterMap(CMAP)
    fb.setupHorizontalMetrics(METRICS)
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupOS2()
    fb.setupPost()


def _save_bytes(fb):
    from io import BytesIO
    buf = BytesIO()
    fb.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="session")
def ttf_bytes():
    fb = FontBuilder(UPM, isTTF=True)
    _common(fb)
    glyphs = {}
    for g in GLYPH_ORDER:
        p = TTGlyphPen(None)
        if g == "A":
            _draw_box(p)
        glyphs[g] = p.glyph()
    fb.setupGlyf(glyphs)
    fb.setupNameTable({
        "familyName": "TestSans", "styleName": "Regular",
        "fullName": "TestSans Regular", "version": "1.0",
        "psName": "TestSans-Regular",
    })
    fb.font["OS/2"].usWeightClass = 400
    return _save_bytes(fb)


@pytest.fixture(scope="session")
def otf_bytes():
    fb = FontBuilder(UPM, isTTF=False)
    _common(fb)
    charstrings = {}
    for g in GLYPH_ORDER:
        p = T2CharStringPen(600, None)
        if g == "A":
            _draw_box(p)
        charstrings[g] = p.getCharString()
    fb.setupCFF("TestSerif-Regular", {"FullName": "TestSerif Regular"}, charstrings, {})
    fb.setupNameTable({
        "familyName": "TestSerif", "styleName": "Regular",
        "fullName": "TestSerif Regular", "version": "1.0",
        "psName": "TestSerif-Regular",
    })
    fb.font["OS/2"].usWeightClass = 700
    return _save_bytes(fb)
