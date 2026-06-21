"""Matriz de conversao: cada entrada -> cada saida, reabrindo o resultado."""
from io import BytesIO

import pytest
from fontTools.ttLib import TTFont

from app.detect import detect, EOT, OTF, TTF, WOFF, WOFF2
from app.converters import core, eot


def _reopen(blob):
    f = TTFont(BytesIO(blob))
    f.getGlyphOrder()
    return f


def test_detect_ttf(ttf_bytes):
    d = detect(ttf_bytes, "x.ttf")
    assert d.fmt == TTF and d.outline == "glyf"


def test_detect_otf(otf_bytes):
    d = detect(otf_bytes, "x.otf")
    assert d.fmt == OTF and d.outline == "cff"


def test_detect_woff_woff2_from_bytes(ttf_bytes):
    font = core.load_font(ttf_bytes, detect(ttf_bytes))
    assert detect(core.to_woff(font)).fmt == WOFF
    assert detect(core.to_woff2(font)).fmt == WOFF2
    assert detect(core.to_eot(font)).fmt == EOT


def test_ttf_source_outputs(ttf_bytes):
    font = core.load_font(ttf_bytes, detect(ttf_bytes))
    assert _reopen(core.to_woff2(font)).flavor == "woff2"
    assert _reopen(core.to_woff(font)).flavor == "woff"
    assert _reopen(core.to_ttf(font)).sfntVersion == "\x00\x01\x00\x00"
    # OTF a partir de glyf nao e suportado
    with pytest.raises(ValueError):
        core.to_otf(font)


def test_otf_source_outputs(otf_bytes):
    font = core.load_font(otf_bytes, detect(otf_bytes))
    assert _reopen(core.to_woff2(font)).flavor == "woff2"
    assert _reopen(core.to_woff(font)).flavor == "woff"
    # OTF -> OTF mantem CFF
    assert _reopen(core.to_otf(font)).sfntVersion == "OTTO"
    # OTF -> TTF via cu2qu, vira glyf
    ttf = _reopen(core.to_ttf(font))
    assert ttf.sfntVersion == "\x00\x01\x00\x00"
    assert "glyf" in ttf
    assert ttf["glyf"]["A"].numberOfContours == 1


def test_cff_to_woff_preserves_cff_flavor(otf_bytes):
    """WOFF/WOFF2 embrulham CFF sem converter outlines."""
    font = core.load_font(otf_bytes, detect(otf_bytes))
    woff = _reopen(core.to_woff(font))
    assert "CFF " in woff


def test_eot_output_roundtrip(ttf_bytes):
    font = core.load_font(ttf_bytes, detect(ttf_bytes))
    eot_bytes = core.to_eot(font)
    sfnt = eot.extract_sfnt_from_eot(eot_bytes)
    rt = _reopen(sfnt)
    assert len(rt.getGlyphOrder()) == 3
